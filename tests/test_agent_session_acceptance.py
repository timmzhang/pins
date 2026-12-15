"""Claude/Codex 会话绑定方案的黑盒验收。

用真实 ``pins.py`` 子进程覆盖用户能观察到的完整生命周期；所有任务、Hook
环境文件和 Codex 配置都放在临时目录，不读取或改写真实 ``~/.pins``、
``~/.claude``、``~/.codex``。
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINS_PY = os.path.join(REPO_ROOT, "pins.py")
TASK_ID_RE = re.compile(r"(p-[0-9a-z]+)")


class AgentSessionAcceptanceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pins-agent-acceptance-")
        self.env = dict(os.environ)
        self.env["PINS_DIR"] = self.tmp
        self.env["PINS_SKIP_SESSION_TITLE_SYNC"] = "1"
        self.env["PINS_SKIP_CLAUDE_HOOK_INSTALL"] = "1"
        for name in (
                "CLAUDE_CODE", "CLAUDECODE", "CODEX", "CODEX_SANDBOX",
                "CODEX_THREAD_ID", "PINS_TOOL", "PINS_TASK_ID", "PINS_LAUNCH_ID",
                "PINS_CLAUDE_SESSION_ID", "CLAUDE_ENV_FILE",
                "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID",
                "ANTIGRAVITY_APP_DATA_DIR", "JETSKI_APP_DATA_DIR"):
            self.env.pop(name, None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_pins(self, *args, env=None, stdin="", check=True):
        child_env = dict(self.env)
        for name, value in (env or {}).items():
            if value is None:
                child_env.pop(name, None)
            else:
                child_env[name] = value
        result = subprocess.run(
            [sys.executable, PINS_PY, *args],
            input=stdin, env=child_env, capture_output=True, text=True,
            timeout=20,
        )
        if check and result.returncode != 0:
            self.fail(
                "pins {} exited {}\nstdout:\n{}\nstderr:\n{}".format(
                    " ".join(args), result.returncode,
                    result.stdout, result.stderr))
        return result

    def create_task(self, title="验收会话绑定"):
        result = self.run_pins("backlog", title)
        match = TASK_ID_RE.search(result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return match.group(1)

    def task_text(self, task_id):
        with open(os.path.join(self.tmp, "tasks", task_id + ".md"),
                  encoding="utf-8") as fh:
            return fh.read()

    def start_claude(self, task_id, session_id, *extra, check=True):
        return self.run_pins(
            "start", task_id, "--tool", "claude-code-cli", *extra,
            env={"PINS_CLAUDE_SESSION_ID": session_id}, check=check)

    def title_hook(self, session_id, prompt):
        result = self.run_pins(
            "_claude-title-hook", "--auto",
            stdin=json.dumps({"session_id": session_id, "prompt": prompt}),
        )
        return json.loads(result.stdout)

    def test_new_session_binds_without_legacy_runtime_files(self):
        task_id = self.create_task()

        result = self.start_claude(task_id, "session-a")

        self.assertIn("bind=session-a", result.stdout)
        task = self.task_text(task_id)
        self.assertIn("status: doing", task)
        self.assertIn("owner_tool: claude-code-cli", task)
        self.assertIn("session_id: session-a", task)
        for legacy in (
                "claude-hook-context", "claude-hook-sessions",
                "claude-title-hook.lock"):
            self.assertFalse(os.path.exists(os.path.join(self.tmp, legacy)))

    def test_unmanaged_old_session_fails_without_changing_task(self):
        task_id = self.create_task()

        result = self.run_pins(
            "start", task_id, "--tool", "claude-code-cli", check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不能可靠绑定任务", result.stderr)
        task = self.task_text(task_id)
        self.assertIn("status: backlog", task)
        self.assertNotIn("session_id:", task)

    def test_takeover_is_explicit_and_blocks_old_session(self):
        task_id = self.create_task()
        self.start_claude(task_id, "session-a")

        refused = self.start_claude(
            task_id, "session-b", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--takeover", refused.stderr)
        self.assertIn("session_id: session-a", self.task_text(task_id))

        accepted = self.start_claude(
            task_id, "session-b", "--takeover")
        self.assertIn("已接管旧 Claude 会话 session-a", accepted.stdout)
        task = self.task_text(task_id)
        self.assertIn("session_id: session-b", task)
        self.assertIn("接管旧会话=session-a", task)

        old_hook = self.title_hook("session-a", "请继续执行 task-a")
        self.assertEqual(old_hook["decision"], "block")
        self.assertIn("已不再拥有它", old_hook["reason"])

    def test_same_session_resume_does_not_trigger_takeover(self):
        task_id = self.create_task()
        self.start_claude(task_id, "session-a")

        resumed = self.start_claude(task_id, "session-a")

        self.assertEqual(resumed.returncode, 0)
        self.assertNotIn("已接管旧 Claude 会话", resumed.stdout)
        hook = self.title_hook("session-a", "继续执行")
        self.assertNotIn("decision", hook)
        self.assertIn("hookSpecificOutput", hook)
        self.assertIn("session_id: session-a", self.task_text(task_id))

    def test_session_start_reinjects_bound_task_identity(self):
        task_id = self.create_task()
        self.start_claude(task_id, "session-a")
        env_file = os.path.join(self.tmp, "claude-session.env")

        self.run_pins(
            "_claude-session-env-hook",
            env={"CLAUDE_ENV_FILE": env_file},
            stdin=json.dumps({
                "session_id": "session-a",
                "source": "resume",
            }),
        )

        with open(env_file, encoding="utf-8") as fh:
            exports = fh.read()
        self.assertIn("export PINS_CLAUDE_SESSION_ID=session-a", exports)
        self.assertIn("export PINS_TASK_ID={}".format(task_id), exports)

        fresh_env = os.path.join(self.tmp, "claude-fresh.env")
        self.run_pins(
            "_claude-session-env-hook",
            env={"CLAUDE_ENV_FILE": fresh_env},
            stdin=json.dumps({"session_id": "session-new"}),
        )
        with open(fresh_env, encoding="utf-8") as fh:
            fresh_exports = fh.read()
        self.assertIn("export PINS_CLAUDE_SESSION_ID=session-new", fresh_exports)
        self.assertNotIn("PINS_TASK_ID", fresh_exports)

    def test_managed_codex_to_claude_switch_binds_on_session_start(self):
        task_id = self.create_task("跨工具切换验收")
        self.run_pins(
            "start", task_id, "--tool", "codex-cli", "--session", "codex-old")
        task_path = os.path.join(self.tmp, "tasks", task_id + ".md")
        with open(task_path, encoding="utf-8") as fh:
            task = fh.read()
        task = task.replace(
            "session_id: codex-old\n",
            "session_id: codex-old\n"
            "launch_state: pending\n"
            "launch_tool: claude-code-cli\n"
            "launch_action: restart\n"
            "launch_at: 2026-08-12 11:00:00\n"
            "launch_id: launch-current\n"
            "launch_session: codex-old\n",
        )
        with open(task_path, "w", encoding="utf-8") as fh:
            fh.write(task)
        env_file = os.path.join(self.tmp, "claude-switch.env")

        self.run_pins(
            "_claude-session-env-hook",
            env={
                "CLAUDE_ENV_FILE": env_file,
                "PINS_TASK_ID": task_id,
                "PINS_LAUNCH_ID": "launch-current",
            },
            stdin=json.dumps({
                "session_id": "claude-new",
                "source": "startup",
            }),
        )

        task = self.task_text(task_id)
        self.assertIn("owner_tool: claude-code-cli", task)
        self.assertIn("session_id: claude-new", task)
        self.assertNotIn("launch_state:", task)
        self.assertNotIn("launch_id:", task)
        self.assertIn(
            "claude-code-cli: switch · 成功 · session=claude-new", task)
        self.assertNotIn("switch · 成功 · session=codex-old", task)
        with open(env_file, encoding="utf-8") as fh:
            exports = fh.read()
        self.assertIn("export PINS_CLAUDE_SESSION_ID=claude-new", exports)
        self.assertIn("export PINS_TASK_ID={}".format(task_id), exports)

    def test_codex_trust_lock_serializes_real_processes(self):
        config = os.path.join(self.tmp, "codex", "config.toml")
        gate = os.path.join(self.tmp, "codex-workers.go")
        ready_dir = os.path.join(self.tmp, "ready")
        os.makedirs(ready_dir)
        repeated_worktree = os.path.join(self.tmp, "repo_p-same")
        worktrees = [repeated_worktree] * 8 + [
            os.path.join(self.tmp, "repo_p-u{:03d}".format(i))
            for i in range(4)
        ]
        worker = """
import os
import sys
import time

sys.path.insert(0, sys.argv[1])
import pins

pins.CODEX_CONFIG = sys.argv[2]
# This test isolates file locking from the per-repository permission lookup.
pins._repository_permission = lambda path, capability: path == sys.argv[5] and capability == "codex_trust"
open(sys.argv[4], "w").close()
while not os.path.exists(sys.argv[3]):
    time.sleep(0.001)
pins._codex_ensure_trust(sys.argv[5])
"""
        processes = []
        try:
            for index, worktree in enumerate(worktrees):
                ready = os.path.join(ready_dir, str(index))
                processes.append(subprocess.Popen(
                    [sys.executable, "-c", worker, REPO_ROOT, config, gate,
                     ready, worktree],
                    env=self.env, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=True,
                ))

            deadline = time.time() + 20
            while len(os.listdir(ready_dir)) != len(processes):
                if time.time() >= deadline:
                    self.fail("Codex trust workers did not become ready")
                time.sleep(0.01)
            with open(gate, "w", encoding="utf-8"):
                pass

            failures = []
            for process in processes:
                stdout, stderr = process.communicate(timeout=20)
                if process.returncode != 0:
                    failures.append((process.returncode, stdout, stderr))
            self.assertEqual(failures, [])
        finally:
            for process in processes:
                if process.poll() is None:
                    process.terminate()
                    process.communicate(timeout=5)

        with open(config, encoding="utf-8") as fh:
            text = fh.read()
        repeated_header = '[projects."{}"]'.format(repeated_worktree)
        self.assertEqual(text.count(repeated_header), 1)
        for worktree in set(worktrees):
            self.assertIn('[projects."{}"]'.format(worktree), text)
        self.assertTrue(os.path.isfile(config + ".pins.lock"))


if __name__ == "__main__":
    unittest.main()
