"""Setup acceptance contracts in disposable homes, with real files and symlinks."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import install_setup as setup
from test_core import pins


class TestSetup(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.source = self.home / "bundled.md"
        self.source.write_text("---\nname: pins\n---\nUser skill\n")

    def plan(self, env=None, **overrides):
        return setup.plan(self.home, self.source, env or {}, overrides)

    def test_preview_is_read_only_and_install_registers_all_tools(self):
        result = self.plan()
        self.assertEqual(list(self.home.iterdir()), [self.source])
        setup.apply(result)
        setup.verify(result)
        self.assertEqual(set(result["links"]), {"claude", "codex"})
        self.assertFalse((self.home / ".trae-cn").exists())
        self.assertFalse(result["shared"].is_symlink())
        for path in result["links"].values():
            self.assertEqual(Path(os.readlink(path)), result["shared"])
            self.assertEqual((path / "SKILL.md").read_bytes(), self.source.read_bytes())
        stamp = (result["shared"] / "SKILL.md").stat().st_mtime_ns
        setup.apply(self.plan())
        self.assertEqual((result["shared"] / "SKILL.md").stat().st_mtime_ns, stamp)

    def test_foreign_directories_files_and_links_are_never_overwritten(self):
        for kind in ("directory", "file", "link", "dangling"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as home:
                path = Path(home) / ".claude/skills/pins"
                path.parent.mkdir(parents=True)
                if kind == "directory":
                    path.mkdir()
                elif kind == "file":
                    path.write_text("keep")
                else:
                    path.symlink_to(self.source if kind == "link" else "/missing")
                before = setup._snapshot(path)
                result = setup.plan(Path(home), self.source, {}, {})
                self.assertTrue(result["conflicts"])
                with self.assertRaises(ValueError):
                    setup.apply(result)
                self.assertEqual(setup._snapshot(path), before)
                self.assertFalse(result["shared"].exists())

    def test_development_shared_symlink_and_user_edits_block_updates(self):
        result = self.plan()
        result["shared"].parent.mkdir(parents=True)
        result["shared"].symlink_to(self.home)
        self.assertTrue(self.plan()["conflicts"])
        result["shared"].unlink()
        setup.apply(self.plan())
        skill = result["shared"] / "SKILL.md"
        skill.write_text("personal changes")
        self.assertTrue(self.plan()["conflicts"])
        self.assertEqual(skill.read_text(), "personal changes")

    def test_owned_skill_updates_without_moving_links(self):
        result = self.plan()
        setup.apply(result)
        self.source.write_text("---\nname: pins\n---\nNext user skill\n")
        updated = self.plan()
        self.assertEqual(updated["action"], "update")
        setup.apply(updated)
        setup.verify(updated)

    def test_custom_scan_roots_and_shared_codex_root(self):
        result = self.plan(
            {"CLAUDE_CONFIG_DIR": str(self.home / "claude-alt"),
             "CODEX_HOME": str(self.home / "codex-alt")})
        self.assertEqual(result["links"]["claude"], self.home / "claude-alt/skills/pins")
        self.assertEqual(result["links"]["codex"], self.home / "codex-alt/skills/pins")
        setup.apply(result)
        setup.verify(result)
        direct = self.plan(codex=str(self.home / ".agents/skills"))
        setup.apply(direct)
        setup.verify(direct)

    def test_path_changed_after_check_is_preserved(self):
        result = self.plan()
        path = result["links"]["claude"]
        path.parent.mkdir(parents=True)
        path.write_text("arrived after check")
        with self.assertRaisesRegex(ValueError, "已变化"):
            setup.apply(result)
        self.assertEqual(path.read_text(), "arrived after check")
        self.assertFalse(result["shared"].exists())

    def test_failed_registration_rolls_back_only_new_objects(self):
        result = self.plan()
        with mock.patch.object(Path, "symlink_to", side_effect=OSError("read-only")):
            with self.assertRaises(OSError):
                setup.apply(result)
        self.assertFalse(result["shared"].exists())
        self.assertTrue(self.source.exists())

    def run_cli_handler(self, apply=False, hooks=False):
        args = argparse.Namespace(apply=apply, claude_hooks=hooks)
        with mock.patch.object(pins, "HOME", str(self.home)), \
                mock.patch.object(pins, "CLAUDE_SETTINGS_PATH", str(self.home / ".claude/settings.json")), \
                mock.patch.object(pins, "_resource_path", return_value=str(self.source)), \
                mock.patch.dict(os.environ, {"PINS_SKIP_CLAUDE_HOOK_INSTALL": "0"}), \
                contextlib.redirect_stdout(io.StringIO()):
            setup.run(pins, args)

    def test_hook_conflict_preflight_prevents_partial_skill_install(self):
        settings = self.home / ".claude/settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [
            {"command": "/development/pins.py _claude-stop-hook"}]}]}}))
        before = settings.read_bytes()
        with self.assertRaises(ValueError):
            self.run_cli_handler(apply=True, hooks=True)
        self.assertEqual(settings.read_bytes(), before)
        self.assertFalse((self.home / ".agents/skills/pins").exists())

    def test_explicit_hooks_keep_unrelated_config_and_are_idempotent(self):
        settings = self.home / ".claude/settings.json"
        settings.parent.mkdir()
        original = {"theme": "dark", "hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "echo other"}]}]}}
        settings.write_text(json.dumps(original))
        before = settings.read_bytes()
        self.run_cli_handler(hooks=True)
        self.assertEqual(settings.read_bytes(), before)
        self.run_cli_handler(apply=True, hooks=True)
        installed = json.loads(settings.read_text())
        self.assertEqual(installed["theme"], "dark")
        self.assertEqual(installed["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
        after = settings.read_bytes()
        self.run_cli_handler(apply=True, hooks=True)
        self.assertEqual(settings.read_bytes(), after)
