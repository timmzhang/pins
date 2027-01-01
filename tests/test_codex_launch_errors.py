"""Per-launch Codex stderr, failure presentation and native terminal contracts."""
import argparse
import contextlib
import fcntl
import os
import signal
import struct
import subprocess
import sys
import tempfile
import termios
from unittest import mock

from test_core import PinsTestCase, pins

ERROR = ('Error: account/read failed during TUI bootstrap: account/read failed: '
         'workspace routing discovery timed out (code -32603)\n')


class TestCodexLaunchErrors(PinsTestCase):
    def pending(self, action='execute', token='attempt'):
        return self.make_task(status='doing', owner_tool='codex-cli',
                              worktree=self.tmp, session_id='original',
                              launch_session='original', launch_state='pending',
                              launch_id=token, launch_action=action,
                              launch_tool='codex-cli')

    def test_failure_round_trip_for_new_restart_and_resume(self):
        for action in ('execute', 'restart', 'resume'):
            with self.subTest(action=action):
                tid = self.pending(action)
                capture = mock.Mock()
                capture.finish.return_value = '\x1b[31m' + ERROR + '\x1b[0m'
                if action == 'resume':
                    child = mock.Mock()
                    child.poll.return_value = 1
                    self.assertFalse(pins._settle_resume_launch(
                        tid, 'attempt', child, capture=capture))
                else:
                    pins._finish_execute_process(tid, 'attempt', 1,
                        pins._codex_launch_error(1, capture.finish(), action))
                detail = pins.board_detail(tid)
                self.assertIn('Codex', detail['launch_error'])
                self.assertIn('工作区路由发现超时', detail['launch_error'])
                self.assertIn('检查网络和代理', detail['launch_error'])
                self.assertNotIn('代理连接失败', detail['launch_error'])
                self.assertIn(ERROR.strip(), detail['launch_log'])
                self.assertNotIn('\x1b', detail['launch_log'])
                self.assertNotIn('原始错误输出', detail['launch_error'])
                self.assertEqual(detail['launch_state'], 'error')

    def test_unknown_error_and_no_output_fallback(self):
        message = pins._codex_launch_error(7, 'Error: unsupported flag\n')
        self.assertIn('退出码 7', message)
        self.assertIn('unsupported flag', message.split('\n\n')[0])
        self.assertIn('未捕获到具体错误', pins._codex_launch_error(1, ''))

    def test_successful_handshake_and_stale_failures_win_over_stderr(self):
        tid = self.pending(token='new')
        failure = pins._codex_launch_error(1, ERROR)
        pins._finish_execute_process(tid, 'old', 1, failure)
        self.assertEqual(pins.read_task(tid)[0]['launch_state'], 'pending')
        meta, body = pins.read_task(tid)
        meta['session_id'] = 'bound'
        pins.write_task(meta, body)
        pins._finish_execute_process(tid, 'new', 1, failure)
        self.assertNotIn('launch_state', pins.read_task(tid)[0])
        pins._finish_execute_process(tid, 'new', 1, failure)
        self.assertNotIn('launch_error', pins.read_task(tid)[0])

    def test_normal_exit_without_handshake_keeps_handshake_explanation(self):
        tid = self.pending()
        pins._finish_execute_process(tid, 'attempt', 0)
        self.assertIn('没有建立任务会话', pins.read_task(tid)[0]['launch_error'])

    def test_codex_resume_observes_past_known_fifteen_second_timeout(self):
        tid = self.pending('resume')
        capture = mock.Mock()
        capture.finish.return_value = ERROR
        # Simulate a process failing after the old 8-second success boundary.
        with mock.patch.object(pins, '_wait_resume_bootstrap', return_value=1) as wait:
            pins._settle_resume_launch(tid, 'attempt', mock.Mock(), capture)
        self.assertGreater(wait.call_args.args[1], 15)
        meta, body = pins.read_task(tid)
        self.assertEqual(meta['launch_state'], 'error')
        self.assertNotIn('resume · 成功', body)

    def test_capture_forwards_all_output_and_bounds_memory(self):
        with tempfile.TemporaryFile('w+b') as sink, \
                mock.patch.object(sys, 'stderr', sink):
            capture = pins._CodexStderrCapture()
            child = subprocess.Popen([sys.executable, '-c',
                'import os; os.write(2, b"x" * 50000 + b"END")'],
                stderr=capture.writer)
            child.wait(timeout=5)
            text = capture.finish()
            self.assertEqual(capture.finish(), text)  # idempotent cleanup
            self.assertLessEqual(len(text.encode()), 20000)
            self.assertTrue(text.endswith('END'))
            sink.seek(0)
            self.assertEqual(sink.read(), b'x' * 50000 + b'END')

    def test_tty_identity_resize_and_terminal_controls_are_preserved(self):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        with os.fdopen(os.dup(slave), 'wb', buffering=0) as sink, \
                mock.patch.object(sys, 'stderr', sink):
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
            previous = signal.getsignal(signal.SIGWINCH)
            capture = pins._CodexStderrCapture()
            child = subprocess.Popen([sys.executable, '-c',
                'import os; assert os.isatty(2); '
                'assert os.get_terminal_size(2).columns == 80; '
                'os.write(2, b"\\x1b[31merror\\x1b[0m\\n")'],
                stderr=capture.writer)
            self.assertEqual(child.wait(timeout=5), 0)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 40, 120, 0, 0))
            signal.raise_signal(signal.SIGWINCH)
            self.assertEqual(os.get_terminal_size(capture.writer).columns, 120)
            text = capture.finish()
            self.assertEqual(signal.getsignal(signal.SIGWINCH), previous)
            self.assertEqual(text, '\x1b[31merror\x1b[0m\n')
            self.assertEqual(os.read(master, 4096), b'\x1b[31merror\x1b[0m\r\n')

    def test_routing_retry_requires_unbound_current_launch_and_exact_bootstrap_error(self):
        tid = self.pending()
        path = os.path.join(self.tmp, 'control.sock')
        def eligible(output=ERROR, token='attempt', rc=1):
            return pins._codex_can_retry_routing(tid, token, path, rc, output)
        self.assertTrue(eligible(ERROR.replace(' during TUI bootstrap', '')))
        self.assertFalse(eligible(token='old'))
        self.assertFalse(eligible(rc=130))
        self.assertFalse(eligible(ERROR.replace('account/read', 'thread/start')))
        self.assertFalse(eligible(ERROR + 'another failure'))
        with mock.patch.object(pins, '_read_codex_controller_thread', return_value='bound'):
            self.assertFalse(eligible())
        meta, body = pins.read_task(tid)
        meta['session_id'] = 'new'
        pins.write_task(meta, body)
        self.assertFalse(eligible())

    def test_controller_uses_child_stderr_for_each_launch_action(self):
        self.run_routing_controller(recover=False)

    def test_transient_routing_timeout_reconnects_before_settlement(self):
        self.run_routing_controller(recover=True)

    def run_routing_controller(self, recover):
        # Run the real controller and real child in an isolated task store.
        fake = os.path.join(self.tmp, 'codex-fake')
        with open(fake, 'w') as handle:
            handle.write('#!' + sys.executable + '\nimport os, sys\n'
                         'if os.path.exists("retry") and ' + repr(recover) + ': sys.exit(0)\n'
                         'open("retry", "a").close()\n'
                         'sys.stderr.write(' + repr(ERROR) + ')\nsys.exit(1)\n')
        os.chmod(fake, 0o755)
        for action in ('execute', 'restart', 'resume'):
            tid = self.pending(action)
            marker = os.path.join(self.tmp, 'retry')
            if os.path.exists(marker):
                os.unlink(marker)
            def server_start(exe, socket_path, *args):
                os.makedirs(os.path.dirname(socket_path), exist_ok=True)
                open(socket_path, 'w').close()
                server = mock.Mock()
                server.poll.return_value = None
                return server
            args = argparse.Namespace(id=tid, worktree=self.tmp, launch_id='attempt',
                                      empty=action == 'restart',
                                      resume='original' if action == 'resume' else '')
            with contextlib.ExitStack() as stack:
                for name in ('_codex_sweep_stale_trust', '_finish_agent_terminal',
                             '_watch_codex_chat_turns', '_wait_and_name_codex_thread'):
                    stack.enter_context(mock.patch.object(pins, name))
                stack.enter_context(mock.patch.dict(os.environ, PINS_CODEX_SHARED='0'))
                stack.enter_context(mock.patch.object(pins, '_find_codex', return_value=fake))
                stack.enter_context(mock.patch.object(pins, '_codex_flags', return_value=[]))
                stack.enter_context(mock.patch.object(pins, '_codex_advance_resume_session',
                                                      return_value='original'))
                stack.enter_context(mock.patch.object(pins, '_start_codex_app_server',
                                                      side_effect=server_start))
                listing = stack.enter_context(mock.patch.object(pins, '_codex_list_threads', return_value=[]))
                sink = stack.enter_context(tempfile.TemporaryFile("w+", encoding="utf-8"))
                stack.enter_context(mock.patch.object(sys, 'stderr', sink))
                with self.assertRaises(SystemExit) as stopped:
                    pins.cmd_codex_run(args)
                self.assertEqual(listing.call_count, 0 if action == "execute" else 1)
                self.assertEqual(stopped.exception.code, 0 if recover else 1)
                sink.seek(0)
                output = sink.read()
                self.assertEqual(output.count('仅重试一次'), 1)
                self.assertEqual(output.count(ERROR), 1 if recover else 2)
                if recover:
                    meta, body = pins.read_task(tid)
                    if action == 'resume':
                        self.assertNotIn('launch_error', meta)
                        self.assertIn('resume · 成功', body)
                    else:
                        # Exit zero is not a substitute for the task handshake.
                        self.assertIn('没有建立', meta['launch_error'])
                    continue
                detail = pins.board_detail(tid)
                self.assertIn('工作区路由发现超时', detail['launch_error'])
                self.assertIn(ERROR.strip(), detail['launch_log'])
