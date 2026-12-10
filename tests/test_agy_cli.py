"""Antigravity CLI (agy-cli) integration tests: identity, launch, resume, and chat sync."""
import argparse
import contextlib
import io
import json
import os
import tempfile
import time
from unittest import mock

import insights
from test_core import PinsTestCase, pins


class TestAgyCliIntegration(PinsTestCase):
    def setUp(self):
        super().setUp()
        self.agy_cli_dir = tempfile.mkdtemp(dir=self.tmp, prefix="agy-cli-")
        self.agy_desktop_dir = tempfile.mkdtemp(dir=self.tmp, prefix="agy-desktop-")
        for name, value in (
            ("AGY_CLI_DATA_DIR", self.agy_cli_dir),
            ("AGY_DESKTOP_DATA_DIRS", (self.agy_desktop_dir,)),
        ):
            patch = mock.patch.object(pins, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(pins._CHAT_PULL_SEEN.clear)

    def _write_transcript(self, root, sid, rows, filename="transcript_full.jsonl", age_seconds=300):
        logs_dir = os.path.join(root, "brain", sid, ".system_generated", "logs")
        os.makedirs(logs_dir, exist_ok=True)
        path = os.path.join(logs_dir, filename)
        with open(path, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        if age_seconds is not None:
            past = time.time() - age_seconds
            os.utime(path, (past, past))
        return path

    def test_identity_aliases_and_tool_resolution(self):
        for alias in ("agy", "agy-cli", "AGY-CLI", "antigravity", "antigravity-cli"):
            self.assertEqual(pins.norm_agent_tool(alias), "agy-cli")
            self.assertEqual(pins.base_tool(alias), "agy")
            self.assertEqual(pins._task_resume_tool({"owner_tool": alias}), "agy-cli")
            self.assertEqual(pins._launch_tool_for({}, alias), "agy-cli")
        for desktop in ("agy-desktop", "antigravity-desktop"):
            self.assertEqual(pins.norm_agent_tool(desktop), "agy-desktop")
            self.assertEqual(pins.base_tool(desktop), "agy")
            self.assertEqual(pins._task_resume_tool({"owner_tool": desktop}), "agy-cli")
            self.assertEqual(pins._launch_tool_for({"owner_tool": desktop}, None), "agy-cli")
        self.assertEqual(insights.tool_name("agy"), "agy-cli")
        self.assertEqual(insights.tool_name("antigravity-cli"), "agy-cli")
        self.assertEqual(insights.tool_name("agy-cli"), "agy-cli")
        self.assertEqual(insights.tool_name("antigravity-desktop"), "agy-desktop")

    def test_env_detection_distinguishes_cli_and_desktop(self):
        cli_env = {
            "ANTIGRAVITY_AGENT": "1",
            "ANTIGRAVITY_CONVERSATION_ID": "11111111-2222-3333-4444-555555555555",
            "ANTIGRAVITY_APP_DATA_DIR": "/Users/u/.gemini/antigravity-cli",
            "JETSKI_APP_DATA_DIR": "antigravity-cli",
        }
        with mock.patch.dict(os.environ, cli_env, clear=True):
            self.assertEqual(pins.detect_tool(), "agy-cli")
            self.assertTrue(pins._in_ai_session())
            self.assertEqual(pins._current_session_id("agy-cli"), cli_env["ANTIGRAVITY_CONVERSATION_ID"])

        # Even if only JETSKI_APP_DATA_DIR=antigravity-cli is present, keep cli surface.
        with mock.patch.dict(os.environ, {
            "ANTIGRAVITY_AGENT": "1",
            "JETSKI_APP_DATA_DIR": "antigravity-cli",
        }, clear=True):
            self.assertEqual(pins.detect_tool(), "agy-cli")

        desktop_env = {
            "ANTIGRAVITY_AGENT": "1",
            "ANTIGRAVITY_CONVERSATION_ID": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            "ANTIGRAVITY_APP_DATA_DIR": "/Users/u/.gemini/antigravity",
            "TERM": "xterm-256color",
        }
        with mock.patch.dict(os.environ, desktop_env, clear=True):
            self.assertEqual(pins.detect_tool(), "agy-desktop")
            self.assertTrue(pins._in_ai_session())
            self.assertEqual(pins._current_session_id("agy-desktop"), desktop_env["ANTIGRAVITY_CONVERSATION_ID"])

    def test_cmd_start_binds_env_session_and_enforces_one_session_gate(self):
        sid = "11111111-2222-3333-4444-555555555555"
        tid1 = self.make_task(status="backlog", worktree=self.tmp)
        tid2 = self.make_task(status="backlog", worktree=self.tmp)
        env = {
            "ANTIGRAVITY_AGENT": "1",
            "ANTIGRAVITY_CONVERSATION_ID": sid,
            "ANTIGRAVITY_APP_DATA_DIR": "/Users/u/.gemini/antigravity-cli",
        }
        with mock.patch.dict(os.environ, env, clear=False), \
                contextlib.redirect_stdout(io.StringIO()):
            pins.cmd_start(argparse.Namespace(
                id=tid1, tool=None, session=None, worktree=None, branch=None,
                repo=self.tmp, host=True, auto_worktree=False, switch=False,
                takeover=False, source_task=None))
        meta1, _ = pins.read_task(tid1)
        self.assertEqual(meta1["owner_tool"], "agy-cli")
        self.assertEqual(meta1["session_id"], sid)
        self.assertEqual(meta1["status"], "doing")

        # Same AGY session cannot bind a second task without --switch.
        with mock.patch.dict(os.environ, env, clear=False):
            with self.assertRaises(SystemExit) as cm:
                pins.cmd_start(argparse.Namespace(
                    id=tid2, tool=None, session=None, worktree=None, branch=None,
                    repo=self.tmp, host=True, auto_worktree=False, switch=False,
                    takeover=False, source_task=None))
            self.assertIn("一个会话只能持有一个任务", str(cm.exception))

            # Caller session cannot pins launch the task it already holds.
            with self.assertRaises(SystemExit) as cm2:
                pins.cmd_launch(argparse.Namespace(id=tid1, tool="agy-cli", handoff=False))
            self.assertIn("当前会话自己持有的任务", str(cm2.exception))

    def test_probe_and_spec_inherit_user_defaults(self):
        fake_bin = os.path.join(self.tmp, "bin")
        os.mkdir(fake_bin)
        agy_exe = os.path.join(fake_bin, "agy")
        with open(agy_exe, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(agy_exe, 0o755)
        spec_probe = dict(pins.AGENT_CLI_PROBES["agy-cli"], paths=())
        with mock.patch.dict(pins.AGENT_CLI_PROBES, {"agy-cli": spec_probe}), \
                mock.patch.dict(os.environ, {"PATH": fake_bin}):
            exe, searched = pins.probe_agent_cli("agy-cli")
        self.assertEqual(exe, agy_exe)
        self.assertTrue(any(row["hit"] and row["path"] == "agy" for row in searched))

        spec = pins.AGENT_TOOLS["agy-cli"]
        self.assertEqual(spec["label"], "Antigravity CLI")
        self.assertEqual(spec["flags"](self.tmp), [])
        self.assertEqual(spec["prompt"]("p-a1b2"), "/pins start p-a1b2")
        self.assertEqual(spec["prompt_flag"], "-i")
        self.assertEqual(spec["env"], {"PINS_TOOL": "agy-cli"})
        self.assertEqual(spec["runner"], "plain")
        self.assertEqual(spec["resume_args"](self.tmp, "conv-123"), (["--resume"], "conv-123"))

    def test_board_launch_execute_resume_and_switch_command_shapes(self):
        sid = "conv-agy-12345678"
        self._write_transcript(self.agy_cli_dir, sid, [
            {"source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "2026-12-09T01:00:00Z",
             "content": "<USER_REQUEST>\nhi\n</USER_REQUEST>"},
        ])
        captured = []

        def fake_term_argv(*args, **kwargs):
            captured.append((args, kwargs))
            return ["/usr/bin/true"]

        class InlineThread:
            def __init__(self, target=None, daemon=None):
                self._target = target

            def start(self):
                self._target()

        tid = self.make_task(status="doing", owner_tool="agy-cli", session_id=sid, worktree=self.tmp)
        with mock.patch.dict(pins.AGENT_TOOLS["agy-cli"], {"find_exe": lambda: "/opt/homebrew/bin/agy"}), \
                mock.patch.object(pins, "_agent_should_prepare_worktree", return_value=False), \
                mock.patch.object(pins, "_agent_term_argv", side_effect=fake_term_argv), \
                mock.patch.object(pins.threading, "Thread", InlineThread):
            # 1) Execute passes -i before prompt
            ok, msg = pins.board_launch_agent(tid, action="execute", tool="agy-cli")
            self.assertTrue(ok, msg)
            args, kwargs = captured[-1]
            self.assertEqual(args[1], "/opt/homebrew/bin/agy")
            self.assertEqual(args[2], "/pins start " + tid)
            self.assertEqual(args[3], ["-i"])
            self.assertEqual(kwargs["prompt_flag"], "-i")

            # 2) Resume passes --resume <session>
            ok, msg = pins.board_launch_agent(tid, action="resume")
            self.assertTrue(ok, msg)
            args, kwargs = captured[-1]
            self.assertEqual(args[2], sid)
            self.assertEqual(args[3], ["--resume"])
            self.assertEqual(kwargs["resume_session"], sid)

            # 3) Switch (restart from codex -> agy) passes empty flags (no dangling -i)
            meta, body = pins.read_task(tid)
            meta["owner_tool"] = "codex-cli"
            pins.write_task(meta, body)
            ok, msg = pins.board_launch_agent(tid, action="restart", tool="agy-cli")
            self.assertTrue(ok, msg)
            args, kwargs = captured[-1]
            self.assertEqual(args[2], "")
            self.assertEqual(args[3], [])
            self.assertTrue(kwargs["empty_session"])

    def test_agent_term_argv_resume_prompt_uses_prompt_flag(self):
        with mock.patch.dict(os.environ, {"PINS_AGENT_TERM": "terminal"}):
            argv = pins._agent_term_argv(
                self.tmp, "/opt/homebrew/bin/agy", "conv-123", ["--resume"],
                tag="p-abcd", env={"PINS_TOOL": "agy-cli", "PINS_RESUME_PROMPT": "fix worktree"},
                runner="plain", resume_session="conv-123", launch_id="lid-1",
                launch_action="resume", prompt_flag="-i")
        joined = " ".join(argv)
        self.assertIn("--resume conv-123 -i 'fix worktree'", joined)

    def test_local_session_record_and_path_traversal_guard(self):
        sid = "conv-local-1234"
        self.assertTrue(pins._session_missing_locally({"owner_tool": "agy-cli", "session_id": sid}))
        # Path traversal must be rejected.
        self.assertFalse(pins._local_session_record("agy-cli", "../escape"))
        self.assertEqual(pins._agy_session_path("../escape"), "")
        # Desktop transcript alone does not satisfy CLI resume record.
        self._write_transcript(self.agy_desktop_dir, sid, [])
        self.assertTrue(pins._session_missing_locally({"owner_tool": "agy-cli", "session_id": sid}))
        # CLI conversation db satisfies CLI resume record.
        conv_dir = os.path.join(self.agy_cli_dir, "conversations")
        os.makedirs(conv_dir, exist_ok=True)
        with open(os.path.join(conv_dir, sid + ".db"), "wb") as fh:
            fh.write(b"sqlite")
        self.assertFalse(pins._session_missing_locally({"owner_tool": "agy-cli", "session_id": sid}))

    def test_transcript_chat_import_and_incremental_sync(self):
        sid = "12345678-1111-2222-3333-444444444444"
        tid = self.make_task(status="doing", owner_tool="agy-cli", session_id=sid)
        # Compact file exists alongside full file; full must be preferred.
        self._write_transcript(self.agy_cli_dir, sid, [
            {"source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "2026-12-09T01:00:00Z",
             "content": "<USER_REQUEST>\ntruncated\n</USER_REQUEST>"},
        ], filename="transcript.jsonl")
        full_path = self._write_transcript(self.agy_cli_dir, sid, [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT",
             "created_at": "2026-12-09T01:00:00Z", "status": "DONE",
             "content": "<USER_REQUEST>\n实现 agy-cli 支持\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nnow\n</ADDITIONAL_METADATA>"},
            {"step_index": 1, "source": "SYSTEM_SDK", "type": "SYSTEM_MESSAGE",
             "created_at": "2026-12-09T01:00:00Z", "status": "DONE",
             "content": "system snapshot"},
            {"step_index": 2, "source": "MODEL", "type": "PLANNER_RESPONSE",
             "created_at": "2026-12-09T01:00:01Z", "status": "DONE",
             "tool_calls": [{"name": "read_file"}]},
            {"step_index": 3, "source": "MODEL", "type": "PLANNER_RESPONSE",
             "created_at": "2026-12-09T01:00:05Z", "status": "DONE",
             "tool_calls": [{"name": "edit_file"}],
             "content": "先检查 pins.py 入口。"},
            {"step_index": 4, "source": "MODEL", "type": "PLANNER_RESPONSE",
             "created_at": "2026-12-09T01:00:10Z", "status": "DONE",
             "content": "已完成实现并提交 abc1234。"},
        ], filename="transcript_full.jsonl", age_seconds=None)
        self.assertEqual(pins._agy_session_path(sid), full_path)

        # Completed turn (final PLANNER_RESPONSE without tool_calls) syncs immediately without mtime wait.
        status, stats = pins.chat_sync_task(tid, "test-initial", complete_only=True)
        self.assertEqual(status, "imported")
        self.assertEqual(stats["written"], 3)
        entries = pins.read_chat(tid)
        self.assertEqual([(e["kind"], e["text"]) for e in entries], [
            ("say", "实现 agy-cli 支持"),
            ("ack", "先检查 pins.py 入口。"),
            ("reply", "已完成实现并提交 abc1234。"),
        ])

        # In-progress turn (only USER_INPUT + tool_calls PLANNER_RESPONSE) is held back under complete_only=True.
        with open(full_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "step_index": 5, "source": "USER_EXPLICIT", "type": "USER_INPUT",
                "created_at": "2026-12-09T01:05:00Z", "status": "DONE",
                "content": "<USER_REQUEST>\n补一下单测\n</USER_REQUEST>",
            }, ensure_ascii=False) + "\n")
            fh.write(json.dumps({
                "step_index": 6, "source": "MODEL", "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-09T01:05:01Z", "status": "DONE",
                "tool_calls": [{"name": "run_command"}],
                "content": "正在跑单测。",
            }, ensure_ascii=False) + "\n")
        status2, stats2 = pins.chat_sync_task(tid, "test-open-turn", complete_only=True)
        self.assertEqual(stats2["written"], 0)
        self.assertEqual(len(pins.read_chat(tid)), 3)

        # Final PLANNER_RESPONSE without tool_calls closes the turn and commits immediately.
        with open(full_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "step_index": 7, "source": "MODEL", "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-09T01:05:04Z", "status": "DONE",
                "content": "单测已全部通过。",
            }, ensure_ascii=False) + "\n")
        status3, stats3 = pins.chat_sync_task(tid, "test-turn-done", complete_only=True)
        self.assertEqual(status3, "imported")
        self.assertEqual(stats3["written"], 3)
        self.assertEqual(pins.chat_say_count(tid), 2)

    def test_sys_load_and_worktree_session_protection_include_agy(self):
        self.assertIn("agy", pins.WORKTREE_SESSION_EXE_NAMES)
        self.assertIn("antigravity", pins.WORKTREE_SESSION_EXE_NAMES)
        ps_out = "\n".join([
            "/opt/homebrew/bin/agy --resume abc",
            "/opt/homebrew/Caskroom/antigravity-cli/1.5.25/antigravity -i /pins",
            "/Applications/Antigravity.app/Contents/MacOS/antigravity helper",
            "agy",
        ])
        fake = mock.Mock(stdout=ps_out)
        with mock.patch.object(pins.subprocess, "run", return_value=fake), \
                mock.patch.object(pins.os, "getloadavg", return_value=(1.0, 2.0, 3.0)), \
                mock.patch.object(pins, "_mem_pressure_str", return_value=""):
            line = pins._sys_load_str()
        self.assertIn("agy_procs=3", line)

    def test_board_html_contains_agy_tool_mappings(self):
        html = pins.board_html.BOARD_HTML
        self.assertIn('"agy-cli":"Antigravity CLI"', html)
        self.assertIn('b==="agy"?"agy-cli":""', html)
        self.assertIn("'agy-cli':'#4f6ef7'", html)
        self.assertTrue(os.path.isfile(pins._resource_path("assets", "cli-icons", "agy.png")))
