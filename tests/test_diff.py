"""真实临时 Git 仓库验证变更范围与阅读器授权，不触碰用户任务库。"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
import pins


class DiffReaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='pins-diff-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'repo'
        self.root.mkdir()
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.test')
        self.write('hello.txt', 'one\ntwo\nthree\n')
        self.git('add', 'hello.txt')
        self.git('commit', '-m', 'base')
        self.base = self.git('rev-parse', 'HEAD')
        self.meta = {'id': 'p-abcd', 'title': '变更测试', 'worktree': str(self.root), 'status': 'doing'}

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args], stderr=subprocess.DEVNULL).decode().strip()

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self):
        self.git('add', '--all')
        self.git('commit', '-m', 'changes')
        return self.git('rev-parse', 'HEAD')

    def record(self, head):
        self.meta['changesets'] = json.dumps([{'root': str(self.root), 'slug': 'repo', 'base': self.base, 'head': head}])

    def data(self, *args):
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            return pins.diff_data('p-abcd', *args)

    def test_exact_range_survives_later_main_commits(self):
        self.write('hello.txt', 'one\nchanged\nthree\n')
        head = self.commit()
        self.record(head)
        self.write('unrelated.txt', 'other task\n')
        self.commit()
        data = self.data()
        files = data['repos'][0]['files']
        self.assertEqual([f['path'] for f in files], ['hello.txt'])
        self.assertEqual((files[0]['added'], files[0]['removed']), (1, 1))
        self.assertEqual(data['repos'][0]['head'], head)

    def test_start_idempotent_and_reopen_preserves_history(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.write('hello.txt', 'changed\n')
        head = self.commit()
        pins._diff_capture_start(self.meta, 'doing')
        self.assertEqual(pins._diff_records(self.meta)[0]['base'], self.base)
        pins._diff_freeze(self.meta)
        self.assertEqual(pins._diff_records(self.meta)[0]['head'], head)
        pins._diff_capture_start(self.meta, 'done')
        self.assertEqual(len(pins._diff_records(self.meta)), 2)

    def test_unregistered_revision_rejected(self):
        self.record(self.base)
        with self.assertRaisesRegex(ValueError, '未登记'):
            self.data('repo', self.base + '..' + 'a'*40)
        with self.assertRaisesRegex(ValueError, '未登记'):
            self.data('other')
        with self.assertRaises(ValueError):
            pins._diff_revision(str(self.root), '--help')

    def test_rename_delete_unicode_and_binary(self):
        self.git('mv', 'hello.txt', '新 名.txt')
        (self.root / 'binary.bin').write_bytes(b'\x00\x01\x02')
        self.record(self.commit())
        files = self.data()['repos'][0]['files']
        renamed = next(f for f in files if f['status'] == 'R')
        self.assertEqual((renamed['old_path'], renamed['path']), ('hello.txt', '新 名.txt'))
        self.assertTrue(next(f for f in files if f['path'] == 'binary.bin')['binary'])
        self.git('rm', '新 名.txt')
        self.record(self.commit())
        self.assertEqual(next(f for f in self.data()['repos'][0]['files'] if f['path'] == 'hello.txt')['status'], 'D')

    def test_hidden_files_never_return_content_even_in_raw(self):
        self.write('.env', 'SECRET=do-not-disclose\n')
        self.record(self.commit())
        self.assertTrue(self.data()['repos'][0]['files'][0]['restricted'])
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            self.assertNotIn(b'SECRET', pins.diff_patch('p-abcd'))

    def test_merge_needs_explicit_scope(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.git('checkout', '-b', 'other')
        self.write('other.txt', 'unrelated\n')
        self.commit()
        self.git('checkout', 'main')
        self.write('task.txt', 'mine\n')
        self.commit()
        self.git('merge', '--no-edit', 'other')
        with self.assertRaisesRegex(ValueError, '合并提交'):
            pins._diff_freeze(self.meta)

    def test_redirect_and_invalid_paths(self):
        self.assertEqual(pins.reader_redirect_target('/diff/p-abcd', 'document'), '/view/diff/p-abcd')
        self.assertEqual(pins.reader_redirect_target('/diff/p-abcd?raw=1', 'document'), '')
        self.assertEqual(pins.reader_redirect_target('/diff/p-abcd', 'empty'), '')
        self.assertEqual(pins._diff_route('/diff/p-abcd/repo'), ('p-abcd', 'repo', ''))
        with self.assertRaises(ValueError):
            pins._diff_route('/diff/p-abcd/repo/a/b')

    def test_large_hunk_and_line_limits_are_explicit(self):
        self.write('hello.txt', ('x'*5000 + '\n')*4100)
        self.record(self.commit())
        file = self.data()['repos'][0]['files'][0]
        self.assertTrue(file['truncated'])
        self.assertLess(len(file['hunks'][0]['lines']), 100)
        self.assertTrue(any('截断' in l[3] for l in file['hunks'][0]['lines']))

    def test_ext_diff_and_textconv_are_not_executed(self):
        marker = self.root / 'executed'
        self.write('hello.txt', 'new\n')
        self.record(self.commit())
        self.git('config', 'diff.external', 'touch ' + str(marker))
        self.data()
        self.assertFalse(marker.exists())

    def test_done_scope_error_is_preserved_without_blocking_delivery(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.git('checkout', '-b', 'other')
        self.write('other.txt', 'other\n')
        self.commit()
        self.git('checkout', 'main')
        self.write('task.txt', 'mine\n')
        self.commit()
        self.git('merge', '--no-edit', 'other')
        pins._diff_freeze(self.meta, strict=False)
        self.assertIn('scope_error', pins._diff_records(self.meta)[0])
        self.assertNotIn('live', pins._diff_records(self.meta)[0])
        with self.assertRaisesRegex(ValueError, '合并提交'):
            self.data()

    def test_record_uses_full_sha_and_deduplicates(self):
        head = self.base
        args = argparse.Namespace(id='p-abcd', record=str(self.root), range=head[:8]+'..'+head[:8], replace_live=False)
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')), \
             mock.patch.object(pins, '_TaskOperationLock'), \
             mock.patch.object(pins, 'update_task'), \
             mock.patch.object(pins, '_ensure_main_board', return_value=False):
            pins.cmd_diff(args)
            pins.cmd_diff(args)
        records = pins._diff_records(self.meta)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['head'], head)

    def test_binary_size_and_raster_magic(self):
        from test_board_e2e import _solid_png
        (self.root / 'image.png').write_bytes(_solid_png(4, 4))
        self.record(self.commit())
        file = self.data()['repos'][0]['files'][0]
        self.assertEqual(file['versions'][0]['size'], 0)
        self.assertTrue(file['versions'][1]['image'].startswith('data:image/png;base64,'))

    def test_failed_delivery_does_not_freeze_live_range(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.meta['branch'] = 'main'
        writes = []
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')), \
             mock.patch.object(pins, '_codex_adopt_current_thread'), \
             mock.patch.object(pins, 'chat_sync_task'), \
             mock.patch.object(pins, '_unfinished_children', return_value=[]), \
             mock.patch.object(pins, '_claim_task_delivery', return_value=False), \
             mock.patch.object(pins, '_deliver_task_workspace', return_value=(True, False, 'dirty', None)), \
             mock.patch.object(pins, 'update_task', side_effect=lambda meta, body, **kw: writes.append(dict(meta))):
            with self.assertRaises(SystemExit):
                pins._cmd_done_locked(argparse.Namespace(id='p-abcd', summary='test', force=False))
        self.assertTrue(pins._diff_records(writes[-1])[0]['live'])
        self.assertEqual(writes[-1]['status'], 'doing')

    def test_rename_with_recreated_old_path_does_not_mix_file_hunks(self):
        self.git('mv', 'hello.txt', 'renamed.txt')
        self.write('hello.txt/new.txt', 'a completely new file\n')
        self.record(self.commit())
        files = self.data()['repos'][0]['files']
        renamed = next(f for f in files if f['status'] == 'R')
        self.assertEqual(renamed['path'], 'renamed.txt')
        self.assertEqual(renamed['added'], 0)
        self.assertEqual(renamed['removed'], 0)

    def test_record_cli_accepts_documented_argument_order(self):
        import sys
        store = Path(self.tmp.name) / 'store'
        (store / 'tasks').mkdir(parents=True)
        (store / 'tasks/p-abcd.md').write_text(
            '---\nid: p-abcd\ntitle: Test\nstatus: doing\npriority: P1\n'
            'created: 2026-09-07 10:00\n---\n## 描述\nTest\n')
        result = subprocess.run(
            [sys.executable, pins.__file__, 'diff', 'p-abcd', '--record',
             str(self.root), self.base + '..' + self.base],
            capture_output=True, text=True,
            env=dict(os.environ, PINS_DIR=str(store), PINS_NO_UI='1',
                     PINS_RUNTIME_ROOT=str(Path(self.tmp.name) / 'runtime')))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('changesets:', (store / 'tasks/p-abcd.md').read_text())
        self.assertNotIn('http://127.0.0.1:8787', result.stdout)

    def test_binary_marker_words_in_source_are_text(self):
        self.write('reader.py', 'binary = "Binary files " in text or "GIT binary patch" in text\n')
        self.record(self.commit())
        file = next(f for f in self.data()['repos'][0]['files'] if f['path'] == 'reader.py')
        self.assertFalse(file['binary'])
        self.assertTrue(file['hunks'])
        self.assertEqual(file['versions'], [])

    def test_contiguous_ranges_show_net_changes_and_keep_original_scope(self):
        self.write('hello.txt', 'intermediate\n')
        self.write('temporary.txt', 'only in the intermediate commit\n')
        middle = self.commit()
        self.write('hello.txt', 'final\n')
        (self.root / 'temporary.txt').unlink()
        head = self.commit()
        records = [dict(root=str(self.root), slug='repo', base=a, head=b)
                   for a, b in [(self.base, middle), (middle, head)]]
        self.meta['changesets'] = json.dumps(records)
        repos = self.data()['repos']
        self.assertEqual(len(repos), 1)
        self.assertEqual((repos[0]['base'], repos[0]['head']), (self.base, head))
        self.assertEqual(repos[0]['source_ranges'], [self.base+'..'+middle, middle+'..'+head])
        self.assertEqual([f['path'] for f in repos[0]['files']], ['hello.txt'])
        self.assertEqual((repos[0]['stat']['added'], repos[0]['stat']['removed']), (1, 3))
        self.assertEqual(pins._diff_records(self.meta), records)
        # Raw patch and the reader describe the same cumulative result.
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            raw = pins.diff_patch('p-abcd')
        self.assertEqual(raw.count(b'diff --git'), 1)
        self.assertNotIn(b'intermediate', raw)
        exact = self.data('repo', self.base+'..'+middle)['repos']
        self.assertEqual(exact[0]['head'], middle)
        self.assertEqual(len(exact[0]['files']), 2)
        # Derived display ranges do not become additional authorized URL ranges.
        with self.assertRaisesRegex(ValueError, '未登记'):
            self.data('repo', self.base+'..'+head)

    def test_disjoint_ranges_do_not_include_unregistered_gap(self):
        self.write('hello.txt', 'first task edit\n')
        first = self.commit()
        self.write('unrelated.txt', 'other task\n')
        gap = self.commit()
        self.write('hello.txt', 'second task edit\n')
        head = self.commit()
        self.meta['changesets'] = json.dumps([
            dict(root=str(self.root), slug='repo', base=self.base, head=first),
            dict(root=str(self.root), slug='repo', base=gap, head=head)])
        repos = self.data()['repos']
        self.assertEqual(len(repos), 2)
        self.assertEqual([f['path'] for r in repos for f in r['files']], ['hello.txt', 'hello.txt'])
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            raw = pins.diff_patch('p-abcd')
        self.assertNotIn(b'unrelated.txt', raw)
        self.assertEqual(raw.count(b'diff --git'), 2)

    def test_live_working_changes_include_index_worktree_and_untracked_without_writes(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.write('hello.txt', 'staged\n')
        self.git('add', 'hello.txt')
        self.write('hello.txt', 'unstaged final\n')
        self.write('new name.txt', 'untracked content\n')
        before = self.git('status', '--porcelain')
        index = (self.root / '.git/index').read_bytes()
        working = next(r for r in self.data()['repos'] if r.get('working'))
        self.assertEqual({f['path'] for f in working['files']}, {'hello.txt', 'new name.txt'})
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            patch = pins.diff_patch('p-abcd')
            expanded = next(r for r in pins.diff_data('p-abcd', context=20)['repos'] if r.get('working'))
        self.assertEqual(working['range'], expanded['range'])
        self.assertIn(b'+unstaged final', patch)
        self.assertIn(b'+untracked content', patch)
        self.assertNotIn(b'+staged\n', patch)
        self.assertEqual((self.root / '.git/index').read_bytes(), index)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.base)
        self.assertEqual(self.git('status', '--porcelain'), before)
        key = working['range']
        self.write('new name.txt', 'updated\n')
        self.assertNotEqual(next(r for r in self.data()['repos'] if r.get('working'))['range'], key)

    def test_live_working_range_is_not_added_to_fixed_urls_or_finished_tasks(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.write('hello.txt', 'draft\n')
        exact = self.data('task', self.base + '..' + self.base)
        self.assertFalse(any(r.get('working') for r in exact['repos']))
        self.meta['status'] = 'done'
        self.assertFalse(any(r.get('working') for r in self.data()['repos']))

    def test_live_working_files_keep_hidden_and_symlink_content_private(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.write('.env', 'HIDDEN_SECRET\n')
        target = self.root.parent / 'outside'
        target.write_text('OUTSIDE_SECRET\n')
        (self.root / 'outside.txt').symlink_to(target)
        self.write('.gitignore', 'ignored.txt\n')
        self.write('ignored.txt', 'IGNORED_SECRET\n')
        working = next(r for r in self.data()['repos'] if r.get('working'))
        self.assertTrue(all(f['restricted'] for f in working['files']))
        with mock.patch.object(pins, 'read_task', return_value=(self.meta, '')):
            patch = pins.diff_patch('p-abcd')
        for secret in (b'HIDDEN_SECRET', b'OUTSIDE_SECRET', b'IGNORED_SECRET'):
            self.assertNotIn(secret, patch)
        self.assertNotIn('ignored.txt', [f['path'] for f in working['files']])

    def test_live_working_binary_delete_and_rename(self):
        from test_board_e2e import _solid_png
        pins._diff_capture_start(self.meta, 'backlog')
        self.git('mv', 'hello.txt', 'renamed.txt')
        (self.root / 'image.png').write_bytes(_solid_png(4, 4))
        working = next(r for r in self.data()['repos'] if r.get('working'))
        self.assertTrue(any(f['status'] == 'R' for f in working['files']))
        image = next(f for f in working['files'] if f['path'] == 'image.png')
        self.assertTrue(image['binary'])
        self.assertTrue(image['versions'][1]['image'].startswith('data:image/png;base64,'))
        (self.root / 'renamed.txt').unlink()
        working = next(r for r in self.data()['repos'] if r.get('working'))
        self.assertTrue(any(f['status'] == 'D' for f in working['files']))

    def test_live_working_branch_mismatch_is_rejected(self):
        pins._diff_capture_start(self.meta, 'backlog')
        self.meta['branch'] = 'expected-task-branch'
        with self.assertRaisesRegex(ValueError, '分支已改变'):
            self.data()
