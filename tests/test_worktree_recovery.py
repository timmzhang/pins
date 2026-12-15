"""Worktree recovery preserves the original session and diagnostic input."""
import json
import os
from unittest import mock
from test_core import PinsTestCase, pins


class TestWorktreeRecovery(PinsTestCase):
    def test_active_recovery_sends_server_error_without_changing_status(self):
        tid = self.make_task(status='done', owner_tool='codex-cli', session_id='original',
                             worktree=self.tmp, worktree_state='blocked',
                             worktree_error='dirty: "notes"; $(touch nope)')
        with mock.patch.object(pins, '_codex_resume_existing_session', return_value=(True, True, 'active')), \
             mock.patch.object(pins, '_send_worktree_recovery') as send:
            ok, message = pins.board_launch_agent(tid, action='resume', cleanup_recovery=True)
        self.assertTrue(ok, message)
        self.assertEqual(send.call_args.args[2], 'original')
        self.assertIn('dirty: "notes"; $(touch nope)', send.call_args.args[3])
        self.assertIn('不强制删除', send.call_args.args[3])
        self.assertEqual(pins.read_task(tid)[0]['status'], 'done')

    def test_stale_error_cannot_start_recovery(self):
        tid = self.make_task(status='done', owner_tool='codex-cli', session_id='original',
                             worktree=self.tmp, worktree_state='cleaned')
        with mock.patch.object(pins, '_codex_resume_existing_session') as resume:
            ok, _ = pins.board_launch_agent(tid, action='resume', cleanup_recovery=True)
        self.assertFalse(ok)
        resume.assert_not_called()

    def test_active_delivery_failure_is_not_reported_as_success(self):
        tid = self.make_task(status='archived', owner_tool='codex-cli', session_id='original',
                             worktree=self.tmp, worktree_state='blocked', worktree_error='dirty')
        with mock.patch.object(pins, '_codex_resume_existing_session', return_value=(True, True, 'active')), \
             mock.patch.object(pins, '_send_worktree_recovery', side_effect=RuntimeError('busy')):
            ok, message = pins.board_launch_agent(tid, action='resume', cleanup_recovery=True)
        self.assertFalse(ok)
        self.assertIn('未发送', message)
        self.assertNotIn(tid, pins._LAUNCH_INFLIGHT)

    def test_rpc_only_sends_to_verified_idle_thread(self):
        replies = [json.dumps({'id': 1, 'result': {}}), json.dumps({'id': 2, 'result': {
            'thread': {'status': {'type': 'idle'}}}}), json.dumps({'id': 3, 'result': {'turn': {}}})]
        with mock.patch.object(pins, '_codex_task_controller_socket', return_value='/tmp/control.sock'), \
             mock.patch.object(pins, '_read_runtime_text', return_value='original'), \
             mock.patch.object(pins, '_ws_connect_unix') as connect, \
             mock.patch.object(pins, '_ws_send') as send, \
             mock.patch.object(pins, '_ws_recv_text', side_effect=replies):
            pins._send_worktree_recovery('p-abcd', {'owner_tool': 'codex-cli'}, 'original', 'log')
        request = json.loads(send.call_args.args[1])
        self.assertEqual(request['method'], 'turn/start')
        self.assertEqual(request['params']['threadId'], 'original')
        self.assertEqual(request['params']['input'][0]['text'], 'log')
        connect.return_value.close.assert_called_once()

    def test_busy_thread_does_not_receive_another_turn(self):
        replies = [json.dumps({'id': 1, 'result': {}}), json.dumps({'id': 2, 'result': {
            'thread': {'status': {'type': 'active'}}}})]
        with mock.patch.object(pins, '_codex_task_controller_socket', return_value='/tmp/control.sock'), \
             mock.patch.object(pins, '_read_runtime_text', return_value='original'), \
             mock.patch.object(pins, '_ws_connect_unix'), \
             mock.patch.object(pins, '_ws_send') as send, \
             mock.patch.object(pins, '_ws_recv_text', side_effect=replies):
            with self.assertRaisesRegex(RuntimeError, '正在执行'):
                pins._send_worktree_recovery('p-abcd', {'owner_tool': 'codex-cli'}, 'original', 'log')
        self.assertFalse(any(json.loads(c.args[1]).get('method') == 'turn/start' for c in send.call_args_list))

    def test_plain_resume_keeps_session_and_quotes_diagnostic(self):
        with mock.patch.dict(os.environ, {'PINS_AGENT_TERM': 'terminal'}):
            argv = pins._agent_term_argv('/tmp', '/bin/claude', 'original', ['--resume'],
                tag='p-abcd', launch_id='test', launch_action='resume', resume_session='original',
                env={'PINS_RESUME_PROMPT': 'error "quoted" $(touch nope)\nline 2'})
        self.assertIn('--resume original', str(argv))
        self.assertIn('line 2', str(argv))
