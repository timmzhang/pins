"""临时真实 Git 仓库验证冲突阅读器与逐块应用，不修改真实任务库。"""
import argparse
import io
import os
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
import pins


class ConflictReaderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pins-conflict-test-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root = self.home / 'main'
        self.root.mkdir()
        self.wt = self.home / 'main_p-abcd'
        self.git(self.root, 'init', '-b', 'main')
        self.git(self.root, 'config', 'user.name', 'Test')
        self.git(self.root, 'config', 'user.email', 'test@example.test')
        self.write(self.root, 'docs/a.txt', 'base\n' + 'context\n'*20 + 'base end\n')
        self.write(self.root, 'delete.txt', 'base\n')
        self.git(self.root, 'add', '.')
        self.git(self.root, 'commit', '-m', 'base')
        self.git(self.root, 'worktree', 'add', '-b', 'pins_p-abcd', str(self.wt))
        self.meta = {'id':'p-abcd', 'title':'冲突测试', 'status':'doing', 'branch':'pins_p-abcd', 'worktree':str(self.wt)}
        self.patchers = [mock.patch.object(pins, 'read_task', return_value=(self.meta,'')), mock.patch.object(pins, 'PINS_DIR', str(self.home/'tasks'))]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)

    def git(self, folder, *args):
        return subprocess.check_output(['git','-C',str(folder),*args],stderr=subprocess.DEVNULL).decode().strip()

    def write(self, folder, name, value):
        target=folder/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(value)

    def commit(self, folder, when=None):
        """``when`` 固定提交时间：R2「取较新的一侧」比的是 ``%ct``，同一秒提交会降级成 R0。"""
        self.git(folder,'add','--all')
        env=dict(os.environ,GIT_AUTHOR_DATE=when,GIT_COMMITTER_DATE=when) if when else None
        subprocess.check_output(['git','-C',str(folder),'commit','-m','change'],stderr=subprocess.DEVNULL,env=env)

    def conflict(self):
        self.write(self.root,'docs/a.txt','main\n'+'context\n'*20+'main end\n');self.commit(self.root)
        self.write(self.wt,'docs/a.txt','task\n'+'context\n'*20+'task end\n');self.commit(self.wt)
        return pins.conflict_data('p-abcd')

    def apply(self, data, take=None, sets=None, expect=None):
        args=argparse.Namespace(id='p-abcd',expect=expect or data['fingerprint'],take=take or [],set_lines=sets or [])
        with redirect_stdout(io.StringIO()) as out:
            pins._conflict_apply(args)
        return out.getvalue()

    def test_three_way_snapshot_is_read_only(self):
        data=self.conflict()
        f=data['files'][0]
        self.assertEqual(len(f['hunks']),2)
        self.assertEqual(f['hunks'][0]['ours'],['main'])
        self.assertEqual(f['hunks'][0]['theirs'],['task'])
        # 共同基点不出现在接口上：既没有 hunks[*].base，也没有 sides.base。
        self.assertNotIn('base',f['hunks'][0])
        self.assertNotIn('base',data['sides'])
        self.assertEqual(f['kind'],'UU')
        self.assertFalse(data['clean'])
        self.assertEqual(self.git(self.root,'status','--porcelain'),'')
        self.assertEqual(self.git(self.wt,'status','--porcelain'),'')
        self.assertIn(b'|||||||',pins.conflict_raw('p-abcd'))
        self.assertNotIn('_text',f)

    def test_partial_apply_maps_page_main_to_reverse_merge_stage_three(self):
        data=self.conflict()
        before=self.git(self.wt,'rev-parse','HEAD')
        out=self.apply(data,['docs/a.txt#1=ours'])
        text=(self.wt/'docs/a.txt').read_text()
        self.assertTrue(text.startswith('main\n'))
        self.assertIn('<<<<<<<',text)
        self.assertIn('docs/a.txt',out)
        self.assertEqual(self.git(self.wt,'rev-parse','HEAD'),before)
        self.assertEqual(self.git(self.root,'status','--porcelain'),'')
        self.assertIn('UU docs/a.txt',self.git(self.wt,'status','--porcelain'))

    def test_complete_apply_stages_only_resolved_files_without_committing(self):
        data=self.conflict()
        self.apply(data,['docs/a.txt#1=both-rev'],['docs/a.txt#2=last updated now'])
        text=(self.wt/'docs/a.txt').read_text()
        self.assertTrue(text.startswith('task\nmain\n'))
        self.assertTrue(text.endswith('last updated now\n'))
        self.assertNotIn('<<<<<<<',text)
        self.assertEqual(self.git(self.wt,'diff','--name-only','--diff-filter=U'),'')
        self.assertTrue(self.git(self.wt,'rev-parse','--verify','MERGE_HEAD'))

    def test_stale_fingerprint_rejects_even_same_tree_empty_commit(self):
        data=self.conflict()
        self.git(self.root,'commit','--allow-empty','-m','advance without content')
        newer=pins.conflict_data('p-abcd')
        self.assertNotEqual(data['fingerprint'],newer['fingerprint'])
        with self.assertRaisesRegex(ValueError,'变化'):
            self.apply(data,['docs/a.txt#1=ours'])
        self.assertEqual(self.git(self.wt,'status','--porcelain'),'')

    def test_invalid_choices_and_dirty_worktree_never_start_merge(self):
        data=self.conflict()
        for choices,sets in [(['docs/a.txt#99=ours'],[]),(['docs/a.txt#1=ours','docs/a.txt#1=theirs'],[]),(['not-conflicted#0=ours'],[]),([],['docs/a.txt#1=one\ntwo'])]:
            with self.assertRaises(ValueError):self.apply(data,choices,sets)
            self.assertEqual(self.git(self.wt,'status','--porcelain'),'')
        self.write(self.wt,'local.txt','keep me')
        with self.assertRaisesRegex(ValueError,'干净'):self.apply(data,['docs/a.txt#1=ours'])
        self.assertEqual((self.wt/'local.txt').read_text(),'keep me')

    def test_modify_delete_file_choice(self):
        self.write(self.root,'delete.txt','main changed\n');self.commit(self.root)
        self.git(self.wt,'rm','delete.txt');self.commit(self.wt)
        data=pins.conflict_data('p-abcd')
        f=data['files'][0]
        self.assertEqual(f['kind'],'UD')
        self.assertIn('delete',f['options'])
        self.assertNotIn('theirs',f['options'])
        self.apply(data,['delete.txt#0=ours'])
        self.assertEqual((self.wt/'delete.txt').read_text(),'main changed\n')
        self.assertEqual(self.git(self.wt,'diff','--name-only','--diff-filter=U'),'')

    def test_binary_has_no_content_but_supports_file_selection(self):
        for folder,value in [(self.root,b'\0main'),(self.wt,b'\0task')]:
            (folder/'b.bin').write_bytes(value);self.commit(folder)
        data=pins.conflict_data('p-abcd')
        f=data['files'][0]
        self.assertTrue(f['binary']);self.assertEqual(f['hunks'],[])
        self.assertNotIn('\0main',json.dumps(data))
        self.apply(data,['b.bin#0=theirs'])
        self.assertEqual((self.wt/'b.bin').read_bytes(),b'\0task')

    def test_hidden_file_never_exposes_bytes_or_choices(self):
        for folder,value in [(self.root,'secret main'),(self.wt,'secret task')]:
            self.write(folder,'.env',value);self.commit(folder)
        data=pins.conflict_data('p-abcd')
        self.assertTrue(data['files'][0]['restricted'])
        self.assertEqual(data['files'][0]['options'],[])
        self.assertNotIn(b'secret',pins.conflict_raw('p-abcd'))
        with self.assertRaises(ValueError):self.apply(data,['.env#0=ours'])

    def test_odd_filename_and_shell_payload_are_literal(self):
        path="docs/a #1='$(false)`.txt"
        for folder,value in [(self.root,'main\n'),(self.wt,'task\n')]:
            self.write(folder,path,value);self.commit(folder)
        data=pins.conflict_data('p-abcd')
        self.apply(data,sets=[path+'#1=$(literal)'])
        self.assertEqual((self.wt/path).read_text(),'$(literal)\n')

    def test_clean_and_scope_rejection(self):
        self.assertTrue(pins.conflict_data('p-abcd')['clean'])
        with self.assertRaisesRegex(ValueError,'消失'):pins.conflict_raw('p-abcd')
        with self.assertRaises(ValueError):pins.conflict_data('p-abcd','other')
        with self.assertRaises(ValueError):pins.conflict_data('../../bad')
        self.assertEqual(pins.reader_redirect_target('/conflict/p-abcd','document'),'/view/conflict/p-abcd')
        self.assertEqual(pins.reader_redirect_target('/conflict/p-abcd?raw=1','document'),'')

    def test_rename_conflict_keeps_git_type_and_requires_manual_handling(self):
        self.git(self.root,'mv','delete.txt','main-name.txt');self.commit(self.root)
        self.git(self.wt,'mv','delete.txt','task-name.txt');self.commit(self.wt)
        data=pins.conflict_data('p-abcd')
        self.assertFalse(data['clean'])
        self.assertTrue(any('rename' in m['kind'] for m in data['messages']))
        self.assertTrue(all(f['complex'] and not f['options'] for f in data['files']))

    def test_cli_view_and_apply_argument_contract(self):
        import os, sys
        data=self.conflict()
        store=self.home/'cli-store';(store/'tasks').mkdir(parents=True)
        (store/'tasks/p-abcd.md').write_text('---\nid: p-abcd\ntitle: conflict CLI\nstatus: doing\npriority: P1\ncreated: 2026-09-07 10:00\nbranch: pins_p-abcd\nworktree: '+str(self.wt)+'\n---\n## 描述\ntest\n')
        env=dict(os.environ,PINS_DIR=str(store),PINS_NO_UI='1',PINS_RUNTIME_ROOT=str(self.home/'runtime'),PINS_SKIP_SESSION_TITLE_SYNC='1')
        def run(*args):return subprocess.run([sys.executable,pins.__file__,'conflict',*args],env=env,text=True,capture_output=True)
        view=run('p-abcd');self.assertEqual(view.returncode,0,view.stderr)
        self.assertIn('主目录 main@',view.stdout);self.assertNotIn('http://',view.stdout)
        invalid=run('apply','p-abcd');self.assertNotEqual(invalid.returncode,0)
        applied=run('apply','p-abcd','--expect',data['fingerprint'],'--take','docs/a.txt#1=ours','--take','docs/a.txt#2=theirs')
        self.assertEqual(applied.returncode,0,applied.stderr)
        self.assertTrue((self.wt/'docs/a.txt').read_text().endswith('task end\n'))

    def test_all_take_values_match_page_sides(self):
        data=self.conflict()
        for kind,prefix in [('ours','main\n'),('theirs','task\n'),('both','main\ntask\n'),('both-rev','task\nmain\n'),('base','base\n')]:
            self.apply(data,['docs/a.txt#1='+kind,'docs/a.txt#2=base'])
            self.assertTrue((self.wt/'docs/a.txt').read_text().startswith(prefix),kind)
            self.git(self.wt,'merge','--abort')
        self.assertEqual(self.git(self.root,'status','--porcelain'),'')

    def test_long_line_is_explicitly_truncated_and_has_no_ui_choices(self):
        self.write(self.root,'delete.txt','m'*5000+'\n');self.commit(self.root)
        self.write(self.wt,'delete.txt','t'*5000+'\n');self.commit(self.wt)
        f=pins.conflict_data('p-abcd')['files'][0]
        self.assertTrue(f['truncated']);self.assertEqual(f['options'],[])
        self.assertIn('截断',f['hunks'][0]['ours'][0])

    def test_old_git_fallback_prints_no_url_and_does_not_merge(self):
        args=argparse.Namespace(action='view',id='p-abcd')
        with mock.patch.object(pins,'conflict_data',side_effect=ValueError('Git ≥ 2.38 required')), redirect_stdout(io.StringIO()) as out:
            pins.cmd_conflict(args)
        self.assertNotIn('http://',out.getvalue())
        self.assertIn('merge --abort',out.getvalue())
        self.assertEqual(self.git(self.wt,'status','--porcelain'),'')

    def test_submodule_file_choice_updates_gitlink_without_reading_blob(self):
        child=self.home/'child';child.mkdir()
        self.git(child,'init','-b','main');self.git(child,'config','user.name','Test');self.git(child,'config','user.email','test@example.test')
        self.write(child,'a.txt','base');self.commit(child);base=self.git(child,'rev-parse','HEAD')
        self.write(child,'a.txt','main');self.commit(child);main=self.git(child,'rev-parse','HEAD')
        self.git(child,'checkout','-b','other',base);self.write(child,'a.txt','task');self.commit(child);task=self.git(child,'rev-parse','HEAD')
        for folder,oid in [(self.root,main),(self.wt,task)]:
            (folder/'module').mkdir()
            self.git(folder,'update-index','--add','--cacheinfo','160000',oid,'module')
            self.git(folder,'commit','-m','gitlink')
        data=pins.conflict_data('p-abcd');f=data['files'][0]
        self.assertTrue(f['submodule']);self.assertIn('theirs',f['options'])
        self.apply(data,['module#0=theirs'])
        self.assertIn(task,self.git(self.wt,'ls-files','--stage','module'))
        self.assertEqual(self.git(self.wt,'diff','--name-only','--diff-filter=U'),'')

    def test_git_239_submodule_advice_trailer_keeps_structured_conflicts(self):
        trailer = ("Recursive merging with submodules currently only supports trivial cases.\n"
                   "Please manually handle the merging of each conflicted submodule.\n")
        raw = ("a" * 40 + "\0" + "160000 " + "b" * 40 + " 2\tmodule\0\0"
               "1\0module\0CONFLICT (contents)\0Merge conflict in module\n\0" + trailer)
        result = subprocess.CompletedProcess([], 1, raw.encode(), b"")
        with mock.patch.object(pins.subprocess, "run", return_value=result):
            tree, clean, stages, messages = pins._conflict_tree(str(self.root), "main", "task")
        self.assertEqual(tree, "a" * 40)
        self.assertFalse(clean)
        self.assertEqual(stages["module"]["2"]["mode"], "160000")
        self.assertEqual(messages[0]["paths"], ["module"])
        self.assertEqual(messages[-1]["message"], trailer.strip())
        for invalid in (raw.replace("160000", "100644", 1), raw + "\0unexpected\0",
                        raw.replace(trailer, "not a message count")):
            with self.subTest(invalid=invalid), mock.patch.object(
                    pins.subprocess, "run", return_value=subprocess.CompletedProcess(
                        [], 1, invalid.encode(), b"")):
                with self.assertRaisesRegex(ValueError, "Git 冲突消息格式无效"):
                    pins._conflict_tree(str(self.root), "main", "task")

    def test_reading_budget_is_separate_so_the_whole_file_stays_expandable(self):
        middle='context\n'*4200
        for folder,side in [(self.root,'main'),(self.wt,'task')]:
            self.write(folder,'docs/a.txt',side+'\n'+middle+'last '+side+'\n');self.commit(folder)
        f=pins.conflict_data('p-abcd')['files'][0]
        blocks=sum(len(h[s]) for h in f['hunks'] for s in ('ours','theirs'))
        view=sum(len(r.get('lines',[])) for r in f['rows'])
        self.assertLessEqual(blocks,4000);self.assertLessEqual(view,20000)
        # 冲突块的额度不该把正文挤掉：4200 行未变更正文全部随折叠区下发，整个文件能展开看完。
        self.assertFalse(f['truncated']);self.assertIn('ours',f['options'])
        folds=[r for r in f['rows'] if r['kind']=='fold']
        self.assertTrue(folds)
        self.assertTrue(all(len(r['lines'])==r['count'] for r in folds))
        self.assertEqual(sum(r['count'] for r in folds)+sum(len(r['lines']) for r in f['rows'] if r['kind']=='ctx'),4200)

    def test_reading_budget_caps_absurdly_long_files_without_disabling_choices(self):
        middle='context\n'*20100
        for folder,side in [(self.root,'main'),(self.wt,'task')]:
            self.write(folder,'docs/a.txt',side+'\n'+middle+'last '+side+'\n');self.commit(folder)
        f=pins.conflict_data('p-abcd')['files'][0]
        self.assertLessEqual(sum(len(r.get('lines',[])) for r in f['rows']),20000)
        # 折叠区装不下只报行数、不提供展开；取舍是否可信只看冲突块，所以勾选框照常可用。
        self.assertTrue(any(r['kind']=='fold' and r['count'] and not r['lines'] for r in f['rows']))
        self.assertFalse(f['truncated']);self.assertIn('ours',f['options'])

    def test_truncated_conflict_block_disables_recommendation_and_choices(self):
        self.write(self.root,'delete.txt','m'*5000+'\n');self.commit(self.root)
        self.write(self.wt,'delete.txt','t'*5000+'\n');self.commit(self.wt)
        f=pins.conflict_data('p-abcd')['files'][0]
        self.assertTrue(f['truncated'])
        self.assertEqual(f['options'],[]);self.assertEqual(f['decisions'],{})
        self.assertIsNone(f['hunks'][0]['recommend']);self.assertEqual(f['hunks'][0]['rule'],'R0')
        self.assertIn('截断',f['hunks'][0]['reason'])

    def test_display_rows_number_lines_without_the_base_section(self):
        f=self.conflict()['files'][0]
        self.assertEqual([r['kind'] for r in f['rows']],['conflict','ctx','fold','ctx','conflict'])
        # <<<<<<< / ======= / >>>>>>> 各占一行，基点段不出现也不计入行号。
        self.assertEqual(f['hunks'][0]['line'],1);self.assertEqual(f['rows'][1]['line'],6)
        self.assertEqual(f['rows'][2]['count'],14);self.assertEqual(f['hunks'][1]['line'],26)
        self.assertNotIn('|||||||',json.dumps(f,ensure_ascii=False))

    def test_recommend_r1_takes_both_when_sides_do_not_overlap(self):
        for folder,extra in [(self.root,'主目录新增一行\n'),(self.wt,'任务分支新增另一行\n')]:
            self.write(folder,'delete.txt','base\n'+extra);self.commit(folder)
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertEqual((h['recommend'],h['rule']),('both','R1'))
        self.assertIn('拼在一起不会互相覆盖',h['reason'])

    def test_recommend_r2_degrades_to_r0_when_both_sides_share_a_timestamp(self):
        stamp='2026-09-06T10:00:00'
        self.write(self.root,'delete.txt','最后更新: 2026-09-05\n');self.commit(self.root,stamp)
        self.write(self.wt,'delete.txt','最后更新: 2026-09-07\n');self.commit(self.wt,stamp)
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertIsNone(h['recommend']);self.assertEqual(h['rule'],'R0')
        self.assertIn('判断不出谁更新',h['reason'])

    def test_recommend_r2_prefers_the_side_that_touched_the_file_last(self):
        self.write(self.root,'delete.txt','最后更新: 2026-09-05\n');self.commit(self.root,'2026-09-05T09:10:00')
        self.write(self.wt,'delete.txt','最后更新: 2026-09-07\n');self.commit(self.wt,'2026-09-07T14:22:00')
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertEqual((h['recommend'],h['rule']),('incoming','R2'))
        self.assertIn('同一行的两个版本',h['reason'])

    def test_recommend_r3_takes_the_side_that_contains_the_other(self):
        # 首尾行必须不同，否则 zdiff3 会把公共前后缀提到冲突块外。
        self.write(self.root,'delete.txt','alpha\nbeta\ngamma\n');self.commit(self.root)
        self.write(self.wt,'delete.txt','beta\n');self.commit(self.wt)
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertEqual((h['recommend'],h['rule']),('current','R3'))
        self.assertIn('包含',h['reason'])

    def test_rename_rename_members_are_never_offered_hunk_choices(self):
        """两条新路径的 stage blob 是带标记的合并结果，正反向 OID 不同，取舍无法安全应用。"""
        common=''.join('说明正文 %02d\n'%i for i in range(20))
        self.write(self.root,'plan.txt','计划\n'+common);self.commit(self.root)
        self.git(self.wt,'merge','main')  # 两侧先有同一个 plan.txt，才谈得上双方各自改名
        self.git(self.root,'mv','plan.txt','plan-main.txt')
        self.write(self.root,'plan-main.txt','计划\n'+common+'主目录补的一行\n');self.commit(self.root)
        self.git(self.wt,'mv','plan.txt','plan-task.txt')
        self.write(self.wt,'plan-task.txt','计划\n'+common+'任务分支补的一行\n');self.commit(self.wt)
        data=pins.conflict_data('p-abcd')
        members={f['path']:f for f in data['files'] if f['path'].startswith('plan')}
        self.assertEqual(set(members),{'plan-main.txt','plan-task.txt','plan.txt'})
        for f in members.values():
            self.assertTrue(f['complex']);self.assertEqual(f['options'],[])
        # 正向两条新路径的 stage blob 是同一份合并结果，而不是各自那一侧的原文——
        # 这正是它在反向重现时对不上的原因。
        oids={f['path']:[v['oid'] for v in f['versions'].values()] for f in members.values() if f['versions']}
        self.assertEqual(oids['plan-main.txt'],oids['plan-task.txt'])
        with self.assertRaisesRegex(ValueError,'需要人工处理'):
            self.apply(data,['plan-main.txt#1=ours'])

    def test_recommend_r4_keeps_the_file_on_modify_delete(self):
        self.write(self.root,'delete.txt','main changed\n');self.commit(self.root)
        self.git(self.wt,'rm','delete.txt');self.commit(self.wt)
        f=pins.conflict_data('p-abcd')['files'][0]
        self.assertEqual((f['recommend'],f['rule']),('current','R4'))
        self.assertIn('删除不可逆',f['reason'])
        self.assertEqual(f['decisions']['current']['take'],'ours')
        self.assertEqual(f['decisions']['incoming'],{'take':'delete','label':'Accept incoming（接受删除）'})
        self.assertEqual(f['file_side'],'current')
        self.assertTrue(f['rows'] and f['rows'][0]['lines']==['main changed'])

    def test_recommend_r0_leaves_both_boxes_unchecked(self):
        # 两侧有交集但互不包含：R1 不成立（有一行相同），R3 也不成立。
        self.write(self.root,'delete.txt','只显示提示\n公共说明\n主目录收尾\n');self.commit(self.root)
        self.write(self.wt,'delete.txt','一律 404\n公共说明\n任务分支收尾\n');self.commit(self.wt)
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertIsNone(h['recommend']);self.assertEqual(h['rule'],'R0')
        self.assertIn('需要人工判断',h['reason'])

    def test_recommend_never_fires_when_one_side_is_emptied(self):
        self.write(self.root,'delete.txt','keep me\n');self.commit(self.root)
        self.write(self.wt,'delete.txt','\n');self.commit(self.wt)
        h=pins.conflict_data('p-abcd')['files'][0]['hunks'][0]
        self.assertIsNone(h['recommend']);self.assertIn('删空',h['reason'])
