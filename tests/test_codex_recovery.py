"""Ownership and inactivity gates for dedicated Codex server recovery."""
import contextlib
import json
import os
from pathlib import Path
import signal
import subprocess
from unittest import mock
from test_core import PinsTestCase, pins


class TestCodexRecovery(PinsTestCase):
    def setup_instance(self):
        self.instance = Path(self.tmp) / 'instance'
        self.instance.mkdir()
        self.controller = dict(pid=10001, uid=os.getuid(), started='old', exe='/pins')
        self.server = dict(pid=10002, uid=os.getuid(), started='new', exe='/codex')
        (self.instance / 'owner.json').write_text(json.dumps(dict(
            version=1, controller=self.controller, server=self.server, cwd=self.tmp)))
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.absent = stack.enter_context(mock.patch.object(pins, '_codex_process_absent', return_value=True))
        self.identity = stack.enter_context(mock.patch.object(pins, '_codex_process_identity', return_value=self.server))
        self.children = stack.enter_context(mock.patch.object(pins, '_codex_owned_children', return_value=[]))
        self.clients = stack.enter_context(mock.patch.object(pins, '_codex_server_has_clients', return_value=False))
        self.idle = stack.enter_context(mock.patch.object(pins, '_codex_server_idle', return_value=True))
        stack.enter_context(mock.patch.object(pins.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'n' + self.tmp + '\n')))
        self.stop = stack.enter_context(mock.patch.object(pins, '_stop_codex_identities', return_value=True))

    def test_idle_old_instance_can_recover_after_task_changes_tool(self):
        self.setup_instance()
        with mock.patch.object(pins, 'read_task', side_effect=AssertionError('must not use current binding')):
            self.assertTrue(pins._recover_orphan_codex_instance(str(self.instance)))
        self.stop.assert_called_once_with([self.server])

    def test_each_uncertain_or_active_condition_blocks_signals(self):
        self.setup_instance()
        for target, value in ((self.absent, False), (self.identity, dict(self.server, started='reused')),
                              (self.children, None), (self.clients, True), (self.idle, False)):
            with self.subTest(gate=target):
                original = target.return_value
                target.return_value = value
                self.assertFalse(pins._recover_orphan_codex_instance(str(self.instance)))
                self.stop.assert_not_called()
                target.return_value = original

    def test_unknown_legacy_owner_and_dry_run_never_signal(self):
        self.setup_instance()
        self.assertTrue(pins._recover_orphan_codex_instance(str(self.instance), True))
        self.stop.assert_not_called()
        (self.instance / 'owner.json').unlink()
        self.assertFalse(pins._recover_orphan_codex_instance(str(self.instance)))
        self.stop.assert_not_called()

    def test_pid_reuse_before_escalation_is_not_signalled(self):
        identity = dict(pid=1234, uid=os.getuid(), started='old', exe='/codex')
        with mock.patch.object(pins, '_codex_process_identity', side_effect=[identity, dict(identity, started='new')]), \
                mock.patch.object(pins.os, 'kill') as kill:
            self.assertTrue(pins._stop_codex_identities([identity]))
        kill.assert_called_once_with(1234, signal.SIGTERM)

    def test_loaded_running_or_unknown_thread_is_not_idle(self):
        for status in ('active', 'idle', 'systemError'):
            messages = [dict(id=1, result={}), dict(id=2, result=dict(data=['old-thread'])),
                        dict(id=3, result=dict(thread=dict(status=dict(type=status), turns=[dict(status='inProgress')])))]
            with mock.patch.object(pins, '_ws_connect_unix') as connect, \
                    mock.patch.object(pins, '_ws_send'), \
                    mock.patch.object(pins, '_ws_recv_text', side_effect=[json.dumps(m) for m in messages]):
                self.assertFalse(pins._codex_server_idle('/socket'))
                connect.return_value.close.assert_called_once()

    def test_client_inspection_errors_fail_closed(self):
        for output in ('', 'COMMAND PID FD TYPE NAME\n', 'HEADER\ncodex UNIX STREAM ->client', 'HEADER\ncodex UNIX STREAM (CONNECTED)'):
            with mock.patch.object(pins.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, output)):
                self.assertTrue(pins._codex_server_has_clients(1234))

    def test_controller_signals_reap_server_and_tui_and_restore_exit_code(self):
        import sys
        import time
        script = r'''
import argparse, json, os, subprocess, sys, time
from unittest import mock
sys.path.insert(0, sys.argv[1])
import pins
root = sys.argv[2]
os.environ['PINS_CODEX_SHARED'] = '0'
fake = os.path.join(root, 'fake-codex')
with open(fake, 'w') as f:
    f.write('#!' + sys.executable + '\nimport time\ntime.sleep(120)\n')
os.chmod(fake, 0o755)
server_pid = None
def start(exe, socket_path, *args):
    global server_pid
    os.makedirs(os.path.dirname(socket_path), exist_ok=True)
    open(socket_path, 'w').close()
    server = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])
    server_pid = server.pid
    return server
original_wait = pins._wait_for_tui_child
def wait(proc):
    with open(os.path.join(root, 'ready'), 'w') as f:
        json.dump([server_pid, proc.pid], f)
    return original_wait(proc)
with mock.patch.object(pins, '_find_codex', return_value=fake), \
     mock.patch.object(pins, '_start_codex_app_server', side_effect=start), \
     mock.patch.object(pins, '_record_codex_instance', return_value=False), \
     mock.patch.object(pins, '_codex_sweep_stale_trust'), \
     mock.patch.object(pins, '_codex_list_threads', return_value=[]), \
     mock.patch.object(pins, '_wait_and_name_codex_thread'), \
     mock.patch.object(pins, '_watch_codex_chat_turns'), \
     mock.patch.object(pins, '_codex_flags', return_value=[]), \
     mock.patch.object(pins, '_finish_agent_terminal'), \
     mock.patch.object(pins, '_wait_for_tui_child', side_effect=wait):
    pins.cmd_codex_run(argparse.Namespace(id='p-test', worktree=root,
                       launch_id='', resume=None, empty=True))
'''
        for sig in (signal.SIGHUP, signal.SIGTERM):
            with self.subTest(signal=sig):
                root = Path(self.tmp) / str(sig)
                root.mkdir()
                controller = subprocess.Popen([sys.executable, '-c', script,
                    str(Path(pins.__file__).parent), str(root)],
                    env=dict(os.environ, PINS_DIR=str(root / 'store'),
                             PINS_RUNTIME_ROOT=str(root / 'runtime')),
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                    start_new_session=True)
                children = []
                try:
                    deadline = time.monotonic() + 10
                    while not (root / 'ready').exists() and time.monotonic() < deadline:
                        if controller.poll() is not None:
                            self.fail(controller.communicate()[1].decode())
                        time.sleep(.05)
                    children = json.loads((root / 'ready').read_text())
                    os.kill(controller.pid, sig)
                    output = controller.communicate(timeout=12)[1]
                    self.assertEqual(controller.returncode, 128 + sig, output)
                    self.assertTrue(all(pins._codex_process_absent(pid) for pid in children))
                finally:
                    if controller.poll() is None:
                        controller.kill()
                        controller.wait()
                    for pid in children:
                        if not pins._codex_process_absent(pid):
                            os.kill(pid, signal.SIGKILL)

    def test_internal_socketpair_is_not_an_external_client(self):
        header = 'COMMAND PID USER FD TYPE DEVICE SIZE NODE NAME\n'
        internal = ('codex 12 user 7u unix 0xaaa 0t0 ->0xbbb\n'
                    'codex 12 user 8u unix 0xbbb 0t0 ->0xaaa\n'
                    'codex 12 user 31u unix 0xccc 0t0 /socket\n')
        for suffix, expected in (('', False), ('codex 12 user 32u unix 0xddd 0t0 ->0xeee\n', True),
                                 ('codex 12 user 33u unix 0xeee 0t0 /socket\n', True)):
            with mock.patch.object(pins.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, header + internal + suffix)):
                self.assertEqual(pins._codex_server_has_clients(12), expected)

    def test_unknown_descendants_block_orphan_but_normal_cleanup_can_own_them(self):
        uid = os.getuid()
        rows = '101 100 {} /bin/codex-code-mode-host\n102 101 {} /bin/tool\n'.format(uid, uid)
        with mock.patch.object(pins.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, rows)), \
                mock.patch.object(pins, '_codex_process_identity', side_effect=lambda pid: dict(pid=pid)):
            self.assertIsNone(pins._codex_owned_children(100))
            self.assertEqual(pins._codex_owned_children(100, strict=False), [dict(pid=101), dict(pid=102)])

    def test_known_code_host_descendants_are_retained_by_identity(self):
        uid = os.getuid()
        rows = '101 100 {} /bin/codex-code-mode-host\n102 101 {} /bin/codex-code-mode-host\n'.format(uid, uid)
        with mock.patch.object(pins.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, rows)), \
                mock.patch.object(pins, '_codex_process_identity', side_effect=lambda pid: dict(pid=pid)):
            self.assertEqual(pins._codex_owned_children(100), [dict(pid=101), dict(pid=102)])
