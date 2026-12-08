"""p-t7rs: local launch isolation, explicit handoff, and phase diagnostics."""
import argparse
import os
import time
from unittest import mock
from test_core import PinsTestCase, pins


class TestLocalLaunch(PinsTestCase):
    def test_compressed_local_codex_record_is_not_missing(self):
        day = os.path.join(self.tmp, 'sessions', '2026', '11', '03')
        os.makedirs(day)
        path = os.path.join(day, 'rollout-old-local-thread.jsonl.zst')
        # This gate checks presence, leaving decoding/validation to Codex.
        with open(path, 'wb') as handle:
            handle.write(b'compressed-fixture')
        with mock.patch.object(pins, 'CODEX_SESSIONS_DIR', os.path.join(self.tmp, 'sessions')):
            for owner in ('codex', 'codex-cli'):
                self.assertFalse(pins._session_missing_locally({
                    'owner_tool': owner, 'session_id': 'local-thread'}))
            self.assertTrue(pins._session_missing_locally({
                'owner_tool': 'codex-cli', 'session_id': 'absent-thread'}))
            self.assertEqual(pins._codex_rollout_path('local-thread'), '')
            os.remove(path)
            self.assertTrue(pins._session_missing_locally({
                'owner_tool': 'codex-cli', 'session_id': 'local-thread'}))

    def test_legacy_codex_retry_launches_cli_without_rebinding_old_session(self):
        tid = self.make_task(status='doing', owner_tool='codex',
                             session_id='old-thread', worktree=self.tmp,
                             launch_state='error', launch_tool='codex')
        with mock.patch.dict(pins.AGENT_TOOLS['codex-cli'], {
                'find_exe': lambda: '/usr/bin/true', 'prepare': None}), \
             mock.patch.object(pins.threading, 'Thread'), \
             mock.patch.object(pins, '_agent_should_prepare_worktree', return_value=False):
            ok, msg = pins.board_launch_agent(tid, action='execute', tool='codex')
        self.assertTrue(ok, msg)
        meta, _ = pins.read_task(tid)
        self.assertEqual(meta['launch_tool'], 'codex-cli')
        self.assertEqual(meta['launch_action'], 'execute')
        self.assertEqual(meta['launch_state'], 'pending')
        self.assertNotIn('launch_error', meta)
        self.assertEqual(meta['session_id'], 'old-thread')
        self.assertEqual(meta['owner_tool'], 'codex')

    def test_launch_alias_is_limited_to_legacy_codex(self):
        self.assertEqual(pins._launch_tool_for({}, 'codex'), 'codex-cli')
        self.assertEqual(pins._launch_tool_for({}, 'unsupported'), 'unsupported')
        self.assertEqual(pins._norm_launch_tool('codex-desktop'), 'codex-desktop')
        self.assertEqual(pins.norm_agent_tool('codex'), 'codex')

    def test_legacy_codex_resume_still_reports_missing_record(self):
        tid = self.make_task(status='doing', owner_tool='codex',
                             session_id='missing-thread', worktree=self.tmp)
        ok, msg = self._resume(tid, missing=True)
        self.assertFalse(ok)
        self.assertIn('本机找不到会话', msg)
        self.assertEqual(pins.read_task(tid)[0]['session_id'], 'missing-thread')

    def _resume(self, tid, missing=False):
        with mock.patch.object(pins, 'git_enabled', return_value=True), \
             mock.patch.object(pins, 'git_reconcile') as sync, \
             mock.patch.object(pins, '_prefetch_task_branch') as fetch, \
             mock.patch.object(pins, '_codex_resume_existing_session', return_value=(False, False, '')), \
             mock.patch.object(pins, '_session_missing_locally', return_value=missing), \
             mock.patch.dict(pins.AGENT_TOOLS['codex-cli'], {'find_exe': lambda: '/usr/bin/true', 'prepare': None}), \
             mock.patch.object(pins.threading, 'Thread'):
            result = pins.board_launch_agent(tid, action='resume')
        sync.assert_not_called()
        fetch.assert_not_called()
        return result

    def test_non_git_host_resumes_without_any_remote_sync(self):
        tid = self.make_task(status='doing', owner_tool='codex-cli',
                             session_id='local-thread', worktree=self.tmp)
        self.assertTrue(self._resume(tid)[0])
        self.assertEqual(pins.read_task(tid)[0]['launch_action'], 'resume')

    def test_missing_record_is_error_not_implicit_handoff(self):
        tid = self.make_task(status='doing', owner_tool='codex-cli',
                             session_id='missing-thread', worktree=self.tmp)
        ok, message = self._resume(tid, missing=True)
        self.assertFalse(ok)
        self.assertIn('--handoff', message)
        meta, body = pins.read_task(tid)
        self.assertEqual(meta['session_id'], 'missing-thread')
        self.assertEqual(meta['launch_state'], 'error')
        self.assertNotIn('board: handoff', body)
        self.assertNotIn(tid, pins._LAUNCH_INFLIGHT)

    def test_active_window_activates_without_remote_or_record_scan(self):
        tid = self.make_task(status='doing', owner_tool='codex-cli',
                             session_id='live-thread', worktree=self.tmp)
        with mock.patch.object(pins, 'git_reconcile') as sync, \
             mock.patch.object(pins, '_prefetch_task_branch') as fetch, \
             mock.patch.object(pins, '_session_missing_locally') as record, \
             mock.patch.object(pins, '_codex_resume_existing_session', return_value=(True, True, 'activated')):
            self.assertEqual(pins.board_launch_agent(tid, action='resume'), (True, 'activated'))
        sync.assert_not_called(); fetch.assert_not_called(); record.assert_not_called()
        self.assertNotIn(tid, pins._LAUNCH_INFLIGHT)

    def test_runtime_rebuild_does_not_fetch_missing_unfinished_branch(self):
        with mock.patch.object(pins.os.path, 'isdir', return_value=False), \
             mock.patch.object(pins, 'read_task', return_value=({'id': 'p-abcd', 'branch': 'repo_p-abcd'}, '')), \
             mock.patch.object(pins, '_task_branch_missing_error', return_value='local branch missing'), \
             mock.patch.object(pins, '_recreate_task_worktree') as rebuild:
            with self.assertRaisesRegex(RuntimeError, 'local branch missing'):
                pins._restore_codex_run_worktree('p-abcd', '/tmp/repo_p-abcd')
        rebuild.assert_not_called()

    def test_phase_logs_duration_on_success_and_failure(self):
        with mock.patch.object(pins, '_ui_log') as log:
            with pins._launch_phase('p-abcd', 'attempt-1', 'thread-baseline'):
                pass
            with self.assertRaises(ValueError):
                with pins._launch_phase('p-abcd', 'attempt-1', 'thread-baseline'):
                    raise ValueError('failure')
        lines = [c.args[1] for c in log.call_args_list]
        self.assertIn('outcome=ok', lines[0]); self.assertIn('outcome=error', lines[1])
        self.assertTrue(all('duration_ms=' in line and 'attempt-1' in line for line in lines))

    def test_spawn_milestone_cannot_clear_pending_or_use_stale_launch(self):
        tid = self.make_task(status='doing', launch_state='pending', launch_id='new',
                             launch_req_at=str(time.time()-1))
        with mock.patch.object(pins, '_ui_log') as log:
            pins._log_launch_milestone(tid, 'old', 'tui-spawn')
            log.assert_not_called()
            pins._log_launch_milestone(tid, 'new', 'tui-spawn')
            self.assertIn('milestone=tui-spawn', log.call_args.args[1])
        self.assertEqual(pins.read_task(tid)[0]['launch_state'], 'pending')

    def test_handoff_cli_passes_explicit_mode_and_resume(self):
        tid = self.make_task(status='doing', owner_tool='codex-cli', session_id='remote-session', worktree=self.tmp)
        with mock.patch.object(pins, '_ensure_main_board', return_value=True), \
             mock.patch.object(pins, '_main_board_post', return_value=(True, 'ok')) as post, \
             mock.patch.dict(pins.os.environ, {'CODEX_THREAD_ID': 'other-session'}):
            pins.cmd_launch(argparse.Namespace(id=tid, tool='codex-cli', handoff=True))
        payload = post.call_args.args[1]
        self.assertEqual(payload['action'], 'resume')
        self.assertIs(payload['handoff'], True)
