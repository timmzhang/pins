import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestLifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.home = self.tmp / "home dir"
        self.home.mkdir()
        self.bin = self.home / ".local/bin/pins"
        self.env = dict(HOME=str(self.home), SHELL="/bin/zsh", PATH="/usr/bin:/bin",
                        CODEX_HOME=str(self.home / "my codex"),
                        CLAUDE_CONFIG_DIR=str(self.home / "my claude"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.settings = self.home / "my claude/settings.json"
        self.settings.parent.mkdir()
        self.settings.write_text('{"theme": "dark"}')
        self.task = self.home / ".pins/tasks/example.md"
        self.task.parent.mkdir(parents=True)
        self.task.write_text("user data")

    def command(self, *args, ok=True, stdin=None, cwd=ROOT):
        proc = subprocess.run(args, input=stdin, cwd=cwd, env=self.env, text=True,
                              capture_output=True, timeout=25)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc

    def test_local_install_hooks_repeat_and_uninstall(self):
        self.command("sh", "install.sh", "--claude-hooks")
        self.command("sh", "install.sh", "--claude-hooks")
        self.assertEqual(self.bin.resolve(), ROOT / "pins.py")
        self.command("/bin/zsh", "-lc", "pins --version")
        link = self.home / "my codex/skills/pins"
        self.assertTrue((link / "SKILL.md").is_file())
        settings = json.loads(self.settings.read_text())
        self.assertEqual(len(settings["hooks"]["Stop"]), 1)
        custom = {"type": "command", "command": "my-own-hook"}
        settings["hooks"]["Stop"][0]["hooks"].append(custom)
        self.settings.write_text(json.dumps(settings))
        self.command("sh", "uninstall.sh")
        self.command("sh", "uninstall.sh")
        self.assertFalse(self.bin.is_symlink() or link.is_symlink())
        self.assertFalse((self.home / ".zshenv").exists())
        self.assertEqual(json.loads(self.settings.read_text()),
                         {"theme": "dark", "hooks": {"Stop": [{"matcher": "", "hooks": [custom]}]}})
        self.assertEqual(self.task.read_text(), "user data")

    def test_existing_entry_and_modified_skill(self):
        self.bin.parent.mkdir(parents=True)
        self.bin.write_text("another installation")
        self.command("sh", "install.sh", ok=False)
        self.assertEqual(self.bin.read_text(), "another installation")
        self.bin.unlink()
        self.command("sh", "install.sh")
        shared = self.home / ".agents/skills/pins/SKILL.md"
        shared.write_text("user edit")
        self.command("sh", "uninstall.sh", ok=False)
        self.assertEqual(shared.read_text(), "user edit")
        self.assertTrue(self.bin.is_symlink())
        shared.write_bytes((ROOT / "skills/pins/SKILL.md").read_bytes())
        self.command("sh", "uninstall.sh")
        self.assertFalse(shared.exists())

    def test_default_hooks_opt_out_and_preexisting_links(self):
        self.bin.parent.mkdir(parents=True)
        self.bin.symlink_to(ROOT / "pins.py")
        self.command("sh", "install.sh")
        self.command("python3", "-c", "import pins; assert pins._maybe_ensure_claude_global_title_hook()[0]")
        self.assertEqual(json.loads(self.settings.read_text()), {"theme": "dark"})
        self.command("sh", "uninstall.sh")
        self.assertTrue(self.bin.is_symlink())

    def test_piped_install_offline_clone_and_download_failure(self):
        remote = self.tmp / "fixture"
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.{remote}.insteadOf",
                        GIT_CONFIG_VALUE_0="https://github.com/timmzhang/pins.git")
        script = (ROOT / "install.sh").read_text()
        self.command("sh", ok=False, stdin=script)
        self.assertFalse(self.bin.exists())
        self.command("git", "init", "-q", str(remote))
        for name in ("install.sh", "uninstall.sh", "pins.py", "version.txt", "setup_lifecycle.py",
                     "install_setup.py", "browser_runtime.py", "board_html.py", "insights.py",
                     "skills/pins/SKILL.md"):
            dst = remote / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, dst)
        self.command("git", "add", ".", cwd=remote)
        self.command("git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "commit", "-qm", "fixture", cwd=remote)
        self.command("sh", "-c", 'curl -fsSL "$1" | sh', "sh", (ROOT / "install.sh").as_uri())
        clone = self.home / ".local/share/pins"
        self.assertEqual(self.bin.resolve(), clone / "pins.py")
        # Fail the final version check after an upgrade and optional hook setup.
        receipt = self.home / ".local/state/pins-installer/install.json"
        previous = receipt.read_bytes()
        shared = self.home / ".agents/skills/pins/SKILL.md"
        skill_before = shared.read_bytes()
        (clone / "skills/pins/SKILL.md").write_bytes(skill_before + b"\nupdated\n")
        cli = clone / "pins.py"
        cli.chmod(0o644)
        self.command("sh", "install.sh", "--claude-hooks", cwd=clone, ok=False)
        cli.chmod(0o755)
        self.assertEqual(shared.read_bytes(), skill_before)
        self.assertEqual(receipt.read_bytes(), previous)
        self.assertFalse(json.loads(self.settings.read_text()).get("hooks"))
        (clone / "development.txt").write_text("work in progress")
        self.command("sh", stdin=script)
        self.command("sh", "uninstall.sh", cwd=clone)
        self.assertTrue((clone / ".git").is_dir())
        self.assertEqual((clone / "development.txt").read_text(), "work in progress")
        self.assertEqual(self.task.read_text(), "user data")
