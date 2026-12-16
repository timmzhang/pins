"""No connection to the user's daemon or real task store."""
import argparse
import contextlib
import json
import os
import socket
import sys
import tempfile
from unittest import mock

from test_core import PinsTestCase, pins


class TestCodexShared(PinsTestCase):
    def setUp(self):
        super().setUp()
        self.args = argparse.Namespace(id='p-test', empty=False, resume='')
        self.env = mock.patch.dict(os.environ, PINS_CODEX_SHARED='1',
                                   PINS_CODEX_APPROVAL_POLICY='on-request')
        self.env.start()
        self.addCleanup(self.env.stop)

    def shared(self, label='one'):
        folder = tempfile.TemporaryDirectory(dir='/tmp')
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, 'control.sock')
        with mock.patch.object(pins, '_codex_writable_dirs', return_value=[self.tmp]):
            shared = pins._CodexShared(path, '/unused', self.tmp, label)
        self.addCleanup(shared.listener.close)
        return shared, path

    def result(self, session):
        return dict(cwd=self.tmp, thread=dict(id=session), approvalPolicy='on-request',
                    sandbox=dict(type='workspaceWrite', networkAccess=True,
                                 writableRoots=[self.tmp]))

    def test_shared_overrides_are_scoped_to_thread_requests(self):
        shared, _ = self.shared()
        for method in ('thread/start', 'thread/resume', 'thread/fork'):
            m = dict(method=method, params=dict(config={'model': 'keep'}))
            self.assertTrue(shared._prepare(m))
            params = m['params']
            self.assertEqual(params['cwd'], self.tmp)
            self.assertEqual(params['sandbox'], 'workspace-write')
            self.assertEqual(params['approvalPolicy'], 'on-request')
            self.assertEqual(params['config']['model'], 'keep')
            self.assertTrue(params['config']['sandbox_workspace_write.network_access'])
            self.assertEqual(params['config']['sandbox_workspace_write.writable_roots'], [self.tmp])
            self.assertEqual('developerInstructions' in params, method == 'thread/start')
        self.assertFalse(shared._prepare(dict(method='thread/name/set')))
        self.assertFalse(shared._prepare(dict(method='thread/start', params=dict(ephemeral=True))))
        with self.assertRaises(ValueError):
            shared._prepare(dict(method='thread/start', params=dict(cwd='/')))

    def test_refuse_different_policy_before_binding(self):
        shared, _ = self.shared()
        for bad in (dict(cwd='/'), dict(approvalPolicy='never'), dict(sandbox={}),
                    dict(sandbox=dict(type='workspaceWrite', networkAccess=True,
                                      writableRoots=[self.tmp, '/']))):
            with self.assertRaises(ValueError):
                shared._bound({**self.result('other'), **bad})
            self.assertFalse(shared.session)

    def test_same_directory_controllers_only_bind_their_own_reply(self):
        for session in ('first', 'second'):
            shared, path = self.shared()
            tid = self.make_task(status='doing', session_id='old', owner_tool='codex-cli')
            event = mock.Mock()
            event.wait.side_effect = [False, False, True]
            shared._bound(self.result(session))
            with mock.patch.object(pins, '_codex_list_threads') as listing, \
                    mock.patch.object(pins, '_codex_set_thread_name') as name, \
                    mock.patch.object(pins, '_ui_log'):
                pins._wait_and_name_codex_thread(tid, path, self.tmp, {'old'}, event,
                                                persist_discovered=True, shared=shared)
                listing.assert_not_called()
                self.assertEqual(name.call_args.args[1], session)
            self.assertEqual(pins.read_task(tid)[0]['session_id'], session)
            self.assertEqual(pins._read_codex_controller_thread(path), session)

    def test_relay_preserves_masks_and_extended_lengths(self):
        with contextlib.ExitStack() as stack:
            a, b, c, d = [stack.enter_context(s) for s in socket.socketpair()+socket.socketpair()]
            for size in (5, 160, 4096):
                raw = json.dumps({'text': 'x' * size})
                pins._ws_send(a, raw)
                self.assertTrue(pins._codex_relay_frame(b, c, True, lambda msg: False))
                self.assertEqual(pins._ws_recv_text(d), raw)

    def test_fallback_before_tui_for_daemon_or_policy(self):
        with mock.patch.object(pins, '_probe_codex_daemon', side_effect=TimeoutError) as probe, \
                mock.patch.object(pins, '_codex_sandbox_mode') as mode, \
                mock.patch.object(pins, '_ui_log'):
            mode.return_value = 'danger-full-access'
            self.assertIsNone(pins._try_codex_shared(self.args, 'unused', self.tmp))
            probe.assert_not_called()
            mode.return_value = 'workspace-write'
            self.assertIsNone(pins._try_codex_shared(self.args, 'unused', self.tmp))
            probe.assert_called_once()
            os.environ['PINS_CODEX_SHARED'] = '0'
            self.assertIsNone(pins._try_codex_shared(self.args, 'unused', self.tmp))
            probe.assert_called_once()

    def test_shared_controller_never_owns_or_reaps_daemon(self):
        tid = self.make_task(status='doing', owner_tool='codex-cli', worktree=self.tmp,
                             launch_state='pending', launch_id='attempt')
        args = argparse.Namespace(id=tid, worktree=self.tmp, launch_id='attempt',
                                  empty=False, resume='')
        shared, _ = self.shared()
        with contextlib.ExitStack() as stack:
            for name in ('_codex_sweep_stale_trust', '_finish_agent_terminal',
                         '_watch_codex_chat_turns', '_wait_and_name_codex_thread'):
                stack.enter_context(mock.patch.object(pins, name))
            for name in ('_start_codex_app_server', '_record_codex_instance',
                         '_start_codex_reaper', '_codex_owned_children', '_codex_list_threads'):
                stack.enter_context(mock.patch.object(pins, name, side_effect=AssertionError(name)))
            stack.enter_context(mock.patch.object(pins, '_find_codex', return_value='/usr/bin/true'))
            stack.enter_context(mock.patch.object(pins, '_try_codex_shared', return_value=shared))
            stack.enter_context(mock.patch.object(pins, '_codex_flags', return_value=[]))
            stack.enter_context(mock.patch.object(sys, 'stderr', stack.enter_context(tempfile.TemporaryFile('w+'))))
            with self.assertRaises(SystemExit) as stopped:
                pins.cmd_codex_run(args)
            self.assertEqual(stopped.exception.code, 0)
            self.assertEqual(shared.listener.fileno(), -1)
            self.assertIn('没有建立', pins.read_task(tid)[0]['launch_error'])

    def test_resume_waits_for_validated_target_instead_of_process_age(self):
        shared, path = self.shared()
        shared.expected_resume = 'target'
        tid = self.make_task(status='doing', owner_tool='codex-cli', session_id='target',
                             launch_state='pending', launch_action='resume', launch_id='abc')
        with mock.patch.object(pins, '_codex_set_thread_name'), mock.patch.object(pins, '_ui_log'):
            for ready in (False, True):
                if ready:
                    shared._bound(self.result('target'))
                event = mock.Mock()
                event.wait.side_effect = [False, True]
                pins._wait_and_name_codex_thread(tid, path, self.tmp, {'target'}, event,
                                                'target', True, 'abc', shared=shared)
                self.assertEqual(pins.read_task(tid)[0].get('launch_state') == 'pending',
                                 not ready)
        other, _ = self.shared()
        other.expected_resume = 'target'
        with self.assertRaises(ValueError):
            other._bound(self.result('wrong'))
        self.assertFalse(other.session)
