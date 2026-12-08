"""Source hook commands and preservation of unrelated settings."""
import shlex
from unittest import mock
from test_core import PinsTestCase, pins


class TestPersistentHooks(PinsTestCase):
    def test_source_hook_keeps_main_checkout_and_quotes_arguments(self):
        with mock.patch.object(pins, "_claude_title_hook_script_path",
                                  return_value="/repo's main/pins.py"):
            command = pins._persistent_hook_command("_claude-title-hook", "p-test")
        self.assertEqual(shlex.split(command),
                         [pins.sys.executable, "/repo's main/pins.py", "_claude-title-hook", "p-test"])

    def test_duplicate_hooks_keep_other_commands_and_event_metadata(self):
        other = {"type": "command", "command": "unrelated", "timeout": 7}
        entries = [{"matcher": "startup", "custom": 1, "hooks": [
            {"command": "/old _claude-stop-hook"}, other,
            {"command": "/older _claude-stop-hook"}]}]
        result = pins._replace_pins_claude_hook(entries, "_claude-stop-hook", "/stable _claude-stop-hook")
        self.assertEqual(result[0], {"matcher": "startup", "custom": 1, "hooks": [other]})
        self.assertEqual(len(result), 2)
        self.assertEqual(result, pins._replace_pins_claude_hook(
            result, "_claude-stop-hook", "/stable _claude-stop-hook"))

    def test_isolated_store_skips_automatic_hook_install(self):
        with mock.patch.object(pins, "_ensure_claude_global_title_hook",
                               side_effect=AssertionError("must not install")):
            self.assertEqual(pins._maybe_ensure_claude_global_title_hook(), (True, ""))

    def test_agent_probe_accepts_path_entry_without_fixed_location_checks(self):
        for key in pins.AGENT_CLI_PROBES:
            with self.subTest(key=key), \
                    mock.patch.object(pins.os, "get_exec_path", return_value=["/custom/tools"]), \
                    mock.patch.object(pins.os.path, "isfile", return_value=True), \
                    mock.patch.object(pins.os, "access", return_value=True), \
                    mock.patch.object(pins.os.path, "exists", side_effect=AssertionError("PATH wins")):
                executable, searched = pins.probe_agent_cli(key)
            self.assertEqual(executable, "/custom/tools/" + pins.AGENT_CLI_PROBES[key]["names"][0])
            self.assertEqual(searched[0]["where"], "PATH")
