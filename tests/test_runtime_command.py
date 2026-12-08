"""Source Pins self-launch contracts."""
import json
import os
import re
import shlex
import subprocess
import sys
from contextlib import contextmanager
from unittest import mock

from test_core import PinsTestCase, pins


class TestRuntimeCommand(PinsTestCase):
    @contextmanager
    def runtime(self):
        script = "/missing checkout/pins.py"
        with mock.patch.object(pins, "_runtime_script_path", return_value=script):
            yield [sys.executable, script]

    def test_source_script_override_and_argument_boundaries(self):
        with self.runtime() as prefix:
            args = ("_agent-run", "a b", "a'b", 'a"b', "$(echo unsafe)", "")
            self.assertEqual(pins._runtime_command(*args), prefix + list(args))
            self.assertEqual(pins._runtime_command(*args, script="/main/pins.py"),
                             [prefix[0], "/main/pins.py", *args])

    def test_daemon_and_sweep_launch_from_source(self):
        with self.runtime() as prefix, \
                mock.patch.object(pins.subprocess, "Popen") as popen:
            pins._spawn_daemon(23456, script="/main/pins.py")
            expected = [prefix[0], "/main/pins.py"]
            self.assertEqual(popen.call_args.args[0],
                             expected + ["_serve", "--port", "23456"])
            self.assertTrue(popen.call_args.kwargs["start_new_session"])
            self.assertEqual(popen.call_args.kwargs["stdin"], subprocess.DEVNULL)
            self.assertTrue(pins._spawn_async_worktree_sweep())
            self.assertEqual(popen.call_args.args[0],
                             prefix + ["_sweep-worktrees-async"])
            self.assertTrue(popen.call_args.kwargs["start_new_session"])

    def test_title_waiters_launch_from_source(self):
        rollout = os.path.join(self.tmp, "rollout.jsonl")
        with open(rollout, "w") as handle:
            handle.write("{}\n")
        with self.runtime() as prefix, \
                mock.patch.object(pins.subprocess, "Popen") as popen, \
                mock.patch.object(pins, "HOME", self.tmp), \
                mock.patch.object(pins, "PINS_DIR", os.path.join(self.tmp, ".pins")), \
                mock.patch.object(pins, "_claude_done_title_fallback_seconds", return_value=90), \
                mock.patch.object(pins, "_codex_rollout_path", return_value=rollout), \
                mock.patch.object(pins, "_codex_current_turn_id", return_value="turn-1"), \
                mock.patch.object(pins, "_ui_log"):
            pins._spawn_claude_done_title_fallback("p-test", "session-1")
            self.assertEqual(popen.call_args.args[0], prefix + [
                "_claude-done-title-wait", "p-test", "--session", "session-1",
                "--delay", "90"])
            for brand in ("codex", "trae-cli"):
                ok, error = pins._defer_rollout_done_title(
                    "p-test", {"session_id": "session-1"}, brand=brand,
                    managed_fallback=True)
                self.assertTrue(ok, error)
                self.assertEqual(popen.call_args.args[0], prefix + [
                    "_codex-done-title-wait", "p-test", "--session", "session-1",
                    "--rollout", rollout, "--offset", "3", "--turn-id", "turn-1",
                    "--brand", brand, "--managed-fallback"])
                options = popen.call_args.kwargs
                self.assertTrue(options["start_new_session"])
                self.assertEqual(options["env"]["PINS_DIR"], pins.PINS_DIR)
                self.assertNotIn("PINS_CODEX_SOCKET", options["env"])

    def test_terminal_controllers_preserve_argv_from_source(self):
        # Decode AppleScript and shell quoting without opening a real terminal.
        wt = "/tmp/work tree's $(literal)"
        agent = "/opt/agent's bin/cli"
        prompt = 'quotes \' " and $(literal)'
        for terminal in ("terminal", "ghostty"):
            for runner in ("codex", "traex", "plain"):
                with self.subTest(terminal=terminal, runner=runner), \
                        self.runtime() as prefix, \
                        mock.patch.dict(os.environ, {"PINS_AGENT_TERM": terminal}):
                    argv = pins._agent_term_argv(
                        wt, agent, prompt, ["--flag", "a b"], tag="p-test",
                        runner=runner, launch_id="launch-1",
                        resume_session="session-1", launch_action="resume")
                    if terminal == "terminal":
                        shell = json.loads(argv[-1].split("do script ", 1)[1])
                    else:
                        match = re.search(r'command:("(?:\\.|[^"\\])*")', argv[-1])
                        outer = json.loads(match.group(1))
                        shell = shlex.split(outer)[2]
                    tokens = shlex.split(shell)
                    command = tokens[tokens.index("exec") + 1:]
                    if runner == "plain":
                        expected = ["_agent-run", "--worktree", wt, "--launch-id",
                                    "launch-1", "--action", "resume", "p-test",
                                    agent, "--flag", "a b", prompt]
                    else:
                        expected = ["_" + runner + "-run", "p-test", "--worktree", wt,
                                    "--launch-id", "launch-1", "--resume", "session-1"]
                    self.assertEqual(command, prefix + expected)

    def test_source_command_runs_from_unrelated_directory(self):
        # Execute the real source CLI in a temporary cwd and task store.
        result = subprocess.run(
            pins._runtime_command("--help"), cwd=self.tmp,
            env=dict(os.environ, PINS_DIR=self.tmp, PINS_NO_UI="1"),
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("start", result.stdout)

    def test_terminal_launch_injects_pins_dir_only_for_non_default_store(self):
        # 默认 ~/.pins 不注入：否则会话里的 `pins ui --isolate` 会把它当成显式
        # 指定的数据目录而跳过隔离，`pins ui` 也会被带离主看板数据（p-un33）。
        home = os.path.join(self.tmp, "home")
        cases = ((os.path.join(home, ".pins"), False),
                 (os.path.join(self.tmp, "isolate-store"), True))
        for store, injected in cases:
            with self.subTest(store=store), \
                    mock.patch.object(pins, "HOME", home), \
                    mock.patch.object(pins, "PINS_DIR", store), \
                    mock.patch.dict(os.environ, {"PINS_AGENT_TERM": "terminal"}):
                argv = pins._agent_term_argv(self.tmp, sys.executable, "p", [])
                shell = json.loads(argv[-1].split("do script ", 1)[1])
                self.assertEqual("PINS_DIR=" in shell, injected, shell)

    def test_terminal_launch_keeps_selected_data_and_config_directories(self):
        # A GUI terminal has its own environment, not the board daemon's.
        # Execute the generated shell with a foreign HOME to test that boundary.
        selected = {
            "HOME": self.tmp + "/user's home",
            "CODEX_HOME": self.tmp + "/codex config",
            "CLAUDE_CONFIG_DIR": self.tmp + "/claude config",
            "TRAE_HOME": self.tmp + "/trae config",
            "TRAECLI_HOME": self.tmp + "/trae cli",
            "PINS_RUNTIME_ROOT": self.tmp + "/runtime",
        }
        script = "import os,json; print(json.dumps(dict(os.environ)))"
        for terminal in ("terminal", "ghostty"):
            with self.subTest(terminal=terminal), mock.patch.dict(
                    os.environ, dict(selected, PINS_AGENT_TERM=terminal,
                                     CODEX_THREAD_ID="parent-must-not-forward",
                                     PINS_CODEX_SOCKET="parent.sock")):
                argv = pins._agent_term_argv(
                    self.tmp, sys.executable, script, ["-c"],
                    env={"PINS_TOOL": "codex-cli"})
                if terminal == "terminal":
                    shell = json.loads(argv[-1].split("do script ", 1)[1])
                else:
                    match = re.search(r'command:("(?:\\.|[^"\\])*")', argv[-1])
                    shell = shlex.split(json.loads(match.group(1)))[2]
                result = subprocess.run(
                    ["/bin/sh", "-c", shell], cwd=self.tmp,
                    env={"HOME": self.tmp + "/foreign", "PATH": "/usr/bin:/bin"},
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads(result.stdout)
                for name, value in selected.items():
                    self.assertEqual(actual.get(name), value, name)
                self.assertEqual(actual.get("PINS_DIR"), pins.PINS_DIR)
                self.assertEqual(actual.get("PINS_TOOL"), "codex-cli")
                self.assertNotIn("CODEX_THREAD_ID", actual)
                self.assertNotIn("PINS_CODEX_SOCKET", actual)
