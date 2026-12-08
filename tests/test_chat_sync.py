"""增量对话同步：真实文件读取边界、恢复和崩溃一致性，数据全部隔离。"""
import concurrent.futures
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock
import test_core

pins = test_core.pins


class TestIncrementalChat(test_core.PinsTestCase):
    write_rollout = test_core.TestChatSidecar.write_rollout
    rmsg = staticmethod(test_core.TestChatSidecar.rmsg)

    def setUp(self):
        super().setUp()
        self.sessions = tempfile.mkdtemp(dir=self.tmp)
        self.projects = tempfile.mkdtemp(dir=self.tmp)
        for name, value in (("CODEX_SESSIONS_DIR", self.sessions), ("CLAUDE_PROJECTS_DIR", self.projects),
                            ("TRAEX_SESSIONS_DIR", self.sessions)):
            patch = mock.patch.object(pins, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(pins._CHAT_PULL_SEEN.clear)
        self.sid = "00000000-1111-2222-3333-444444444444"
        self.tid = self.make_task(status="doing", owner_tool="codex-cli", session_id=self.sid)

    def turn(self, name, done=True):
        rows = [{"type": "turn_context", "payload": {"turn_id": name}},
                self.rmsg(name + "-1", "user", "问" + name),
                self.rmsg(name + "-2", "assistant", "说明" + name),
                self.rmsg(name + "-3", "assistant", "答" + name)]
        return rows + ([self.end(name)] if done else [])

    @staticmethod
    def end(name):
        return {"type": "event_msg", "payload": {"type": "task_complete", "turn_id": name}}

    @staticmethod
    def append(path, rows):
        data = b"".join((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in rows)
        with open(path, "ab") as fh:
            fh.write(data)
        return len(data)

    def sync(self, **kwargs):
        status, stats = pins.chat_sync_task(self.tid, **kwargs)
        self.assertIn(status, ("imported", "empty"))
        return stats

    def state(self):
        with open(pins._chat_cursor_path(self.tid)) as fh:
            return json.load(fh)

    def update(self, **kwargs):
        meta, body = pins.read_task(self.tid)
        meta.update(kwargs)
        pins.write_task(meta, body)

    def wait_for(self, predicate):
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.01)
        self.fail("rollout watcher did not persist the expected state")

    @contextlib.contextmanager
    def watcher(self):
        stop, ready = threading.Event(), threading.Event()
        thread = threading.Thread(target=pins._watch_codex_chat_turns,
                                  args=(self.tid, stop, ready, 0.01), daemon=True)
        thread.start()
        try:
            yield ready
        finally:
            stop.set()
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive(), "watcher must stop with its controller")

    def test_watcher_syncs_live_turns_without_board_note_done_or_socket(self):
        path = self.write_rollout(self.sid, self.turn("t1", done=False))
        with mock.patch.object(pins, "_ws_connect_unix", side_effect=AssertionError("no socket")), \
                mock.patch.object(pins, "chat_sync_task", wraps=pins.chat_sync_task) as sync, \
                self.watcher() as ready:
            self.wait_for(lambda: os.path.exists(pins._chat_cursor_path(self.tid)))
            self.assertFalse(pins.has_chat(self.tid))
            # 结束事件分两次写入，半行不能被消费。
            raw = (json.dumps(self.end("t1")) + "\n").encode()
            with open(path, "ab") as fh:
                fh.write(raw[:-2])
            time.sleep(0.05)
            self.assertFalse(pins.has_chat(self.tid))
            with open(path, "ab") as fh:
                fh.write(raw[-2:])
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            self.append(path, self.turn("t2", done=False))
            time.sleep(0.05)
            self.assertEqual(len(pins.read_chat(self.tid)), 3)
            aborted = self.end("t2")
            aborted["payload"]["type"] = "turn_aborted"
            self.append(path, [aborted])
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 6)
            self.assertEqual(pins.chat_say_count(self.tid), 2)
            self.assertFalse(ready.is_set())
            self.assertEqual(sync.call_count, 3)  # 基线 + 两个真实结束事件
            self.assertTrue(all(c.args[1] == "codex-rollout" for c in sync.call_args_list))

    def test_watcher_waits_for_binding_and_follows_fork(self):
        self.update(session_id="")
        with self.watcher():
            self.write_rollout(self.sid, self.turn("t1"))
            self.update(session_id=self.sid)
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            child = "00000000-1111-2222-3333-555555555555"
            self.update(session_id=child)  # 绑定先变，文件尚未出现
            time.sleep(0.05)
            self.write_rollout(child, self.turn("t2"), forked_from=self.sid)
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 6)
            self.assertEqual({e["session"] for e in pins.read_chat(self.tid)}, {self.sid, child})
        # 重开控制器用同一副本/游标补齐历史，不重复追加。
        with self.watcher():
            time.sleep(0.05)
            self.assertEqual(len(pins.read_chat(self.tid)), 6)

    def test_watcher_retries_failed_write_without_new_source_bytes(self):
        path = self.write_rollout(self.sid, self.turn("t1", done=False))
        original = pins.append_chat
        failed = threading.Event()

        def fail_once(tid, entries, **kwargs):
            if entries and not failed.is_set():
                failed.set()
                raise OSError("temporary write failure")
            return original(tid, entries, **kwargs)

        with mock.patch.object(pins, "append_chat", side_effect=fail_once), self.watcher():
            self.wait_for(lambda: os.path.exists(pins._chat_cursor_path(self.tid)))
            self.append(path, [self.end("t1")])
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            self.assertTrue(failed.is_set())

    def test_watcher_recovers_read_failure_truncation_and_replacement(self):
        path = self.write_rollout(self.sid, self.turn("t1") + [{"padding": "x" * 10000}])
        original = pins._chat_source_lines
        failed = threading.Event()

        def fail_once(*args):
            if not failed.is_set():
                failed.set()
                raise OSError("temporary read failure")
            return original(*args)

        with mock.patch.object(pins, "_chat_source_lines", side_effect=fail_once), self.watcher():
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            self.assertTrue(failed.is_set())
            # 同 inode 缩短；再原子替换成不同 inode，均应重建来源观察位置。
            self.write_rollout(self.sid, self.turn("t2"))
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 6)
            replacement = self.write_rollout(self.sid, self.turn("t3"), day="2026/09/03")
            os.replace(replacement, path)
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 9)

    def test_watcher_done_title_ignores_history_and_archived_stays_read_only(self):
        path = self.write_rollout(self.sid, self.turn("t1") + self.turn("t2", done=False))
        self.update(status="done")
        with self.watcher() as ready:
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            self.assertFalse(ready.is_set())  # 历史 t1 不能放行当前 t2 的完成标题
            self.append(path, [self.end("t2")])
            self.wait_for(ready.is_set)
            self.assertEqual(len(pins.read_chat(self.tid)), 6)
            self.append(path, self.turn("t3"))
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 9)
            self.update(status="archived")
            self.append(path, self.turn("t4"))
            time.sleep(0.05)
            self.assertEqual(len(pins.read_chat(self.tid)), 9)

    def test_watcher_separate_process_persists_without_any_fallback(self):
        path = self.write_rollout(self.sid, self.turn("t1", done=False))
        code = """
import os, sys, threading
import pins
pins.PINS_DIR = sys.argv[1]
pins.TASKS_DIR = os.path.join(pins.PINS_DIR, 'tasks')
pins.ASSETS_DIR = os.path.join(pins.PINS_DIR, 'assets')
pins.CODEX_SESSIONS_DIR = sys.argv[2]
stop, ready = threading.Event(), threading.Event()
thread = threading.Thread(target=pins._watch_codex_chat_turns,
                          args=(sys.argv[3], stop, ready, 0.02))
thread.start()
try:
    sys.stdin.readline()
finally:
    stop.set()
    thread.join(timeout=2)
    assert not thread.is_alive()
"""
        proc = subprocess.Popen([sys.executable, "-c", code, self.tmp, self.sessions, self.tid],
                                cwd=os.path.dirname(pins.__file__), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.wait_for(lambda: os.path.exists(pins._chat_cursor_path(self.tid)))
            self.assertFalse(pins.has_chat(self.tid))
            self.append(path, [self.end("t1")])
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 3)
            self.append(path, self.turn("t2"))
            self.wait_for(lambda: len(pins.read_chat(self.tid)) == 6)
            self.assertEqual(pins.chat_say_count(self.tid), 2)
        finally:
            stdout, stderr = proc.communicate("stop\n", timeout=5)
            self.assertEqual(proc.returncode, 0, stdout + stderr)

    def test_new_bytes_after_restart_and_manual_baseline(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.assertEqual(self.sync()["full_sources"], 1)
        baseline = os.path.getsize(path)
        delta = self.append(path, self.turn("t2"))
        pins._CHAT_PULL_SEEN.clear()
        with mock.patch.object(pins, "_rollout_chat_messages", wraps=pins._rollout_chat_messages) as read:
            stats = self.sync()
        self.assertEqual(read.call_args.args[1], baseline)
        self.assertEqual((stats["bytes_read"], stats["full_sources"], stats["written"]), (delta, 0, 3))
        self.assertEqual(self.sync()["bytes_read"], 0)
        stats = pins.chat_import_task(self.tid)[1]
        self.assertEqual((stats["bytes_read"], stats["full_sources"], stats["written"]), (os.path.getsize(path), 1, 0))
        self.assertEqual(self.sync()["bytes_read"], 0)

    def test_open_turn_does_not_block_later_turns(self):
        path = self.write_rollout(self.sid, self.turn("t1", done=False))
        self.assertEqual(self.sync()["written"], 0)
        self.assertFalse(os.path.exists(pins.chat_path(self.tid)))
        first = self.state()["sources"]["codex:" + self.sid]
        self.assertEqual(first["offset"], os.path.getsize(path))
        self.append(path, self.turn("t2"))
        self.assertEqual(self.sync()["written"], 3)
        self.assertEqual([e["turn"] for e in pins.read_chat(self.tid)], ["t2"] * 3)
        baseline = os.path.getsize(path)
        span = first["pending"][0]
        added = self.append(path, [self.end("t1")])
        with mock.patch.object(pins, "_rollout_chat_messages", wraps=pins._rollout_chat_messages) as read:
            stats = self.sync()
        self.assertEqual(read.call_args_list[0].args[1], baseline)
        self.assertEqual(stats["bytes_read"], added + span["end"] - span["start"])
        self.assertEqual(stats["written"], 3)
        self.assertEqual([e["kind"] for e in pins.read_chat(self.tid)[3:]], ["say", "ack", "reply"])
        self.assertEqual(self.sync()["bytes_read"], 0)

    def test_partial_utf8_and_turn_context_resume(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        self.append(path, [{"type": "turn_context", "payload": {"turn_id": "t2"}}])
        raw = (json.dumps(self.rmsg("t2-1", "user", "中文消息"), ensure_ascii=False) + "\n").encode()
        split = raw.index("中".encode()) + 1
        with open(path, "ab") as fh:
            fh.write(raw[:split])
        self.assertEqual(self.sync()["written"], 0)
        with open(path, "ab") as fh:
            fh.write(raw[split:])
        self.append(path, [self.rmsg("t2-2", "assistant", "已收到"), self.end("t2")])
        self.assertEqual(self.sync()["written"], 2)
        self.assertEqual([e["turn"] for e in pins.read_chat(self.tid)[-2:]], ["t2", "t2"])

    def test_invalid_cursor_and_deleted_sidecar_recover(self):
        self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        for payload in ("{", '{"version":1,"sources":{"codex:' + self.sid + '":42}}'):
            with open(pins._chat_cursor_path(self.tid), "w") as fh:
                fh.write(payload)
            self.assertEqual(self.sync()["full_sources"], 1)
            self.assertEqual(len(pins.read_chat(self.tid)), 3)
        state = self.state()
        state["sources"]["codex:" + self.sid] = 42
        with open(pins._chat_cursor_path(self.tid), "w") as fh:
            json.dump(state, fh)
        self.assertEqual(self.sync()["full_sources"], 1)
        os.unlink(pins._chat_cursor_path(self.tid))
        self.assertEqual(self.sync()["full_sources"], 1)
        os.unlink(pins.chat_path(self.tid))
        self.assertEqual(self.sync()["written"], 3)

    def test_replaced_truncated_and_regrown_sources(self):
        path = self.write_rollout(self.sid, self.turn("t1") + self.turn("t2"))
        self.sync()
        os.rename(path, path + ".old")
        self.write_rollout(self.sid, self.turn("t3"))
        self.assertEqual(self.sync()["full_sources"], 1)
        self.write_rollout(self.sid, self.turn("t4") + self.turn("t5"))
        self.assertEqual(self.sync()["full_sources"], 1)
        self.write_rollout(self.sid, self.turn("t6"))
        self.assertEqual(self.sync()["full_sources"], 1)
        self.assertEqual(len(pins.read_chat(self.tid)), 18)

    def test_sidecar_failure_keeps_cursor(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        before = self.state()
        self.append(path, self.turn("t2"))
        with mock.patch.object(pins, "append_chat", side_effect=OSError("disk full")):
            self.assertEqual(pins.chat_sync_task(self.tid)[0], "error")
        self.assertEqual(self.state(), before)
        self.assertEqual(self.sync()["written"], 3)

    def test_cursor_failure_replays_without_duplicates(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        self.append(path, self.turn("t2"))
        with mock.patch.object(pins, "_chat_save_cursors", side_effect=OSError("disk full")):
            self.assertEqual(pins.chat_sync_task(self.tid)[0], "error")
        self.assertEqual(len(pins.read_chat(self.tid)), 6)
        self.assertEqual(self.sync()["written"], 0)
        self.assertEqual(self.sync()["bytes_read"], 0)

    def test_image_failure_retry_and_asset_dedup(self):
        data_url = "data:image/png;base64," + test_core.base64.b64encode(test_core.TestChatSidecar.PNG).decode()
        rows = self.turn("t1")
        rows[1] = self.rmsg("t1-1", "user", "看图[Image #1]", ("image", data_url))
        self.write_rollout(self.sid, rows)
        with mock.patch.object(pins, "save_asset", return_value=(None, "disk full")):
            self.assertEqual(pins.chat_sync_task(self.tid)[0], "error")
        self.assertFalse(os.path.exists(pins._chat_cursor_path(self.tid)))
        self.assertEqual(self.sync()["new_images"], 1)
        files = os.listdir(pins.ASSETS_DIR)
        self.assertEqual(pins.chat_import_task(self.tid)[1]["new_images"], 0)
        self.assertEqual(os.listdir(pins.ASSETS_DIR), files)

    def test_fork_replay_and_independent_cursors(self):
        parent = "00000000-1111-2222-3333-000000000000"
        self.write_rollout(parent, self.turn("t1"))
        replay = self.turn("t1")
        for row in replay:
            if "timestamp" in row:
                row["timestamp"] = "fork-" + row["timestamp"]
        path = self.write_rollout(self.sid, replay + self.turn("t2"), forked_from=parent)
        self.assertEqual(self.sync()["written"], 6)
        delta = self.append(path, self.turn("t3"))
        stats = self.sync()
        self.assertEqual((stats["bytes_read"], stats["written"], stats["full_sources"]), (delta, 3, 0))
        self.assertEqual(len(self.state()["sources"]), 2)
        self.assertEqual(pins.chat_import_task(self.tid)[1]["written"], 0)

    def test_concurrent_triggers(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        self.append(path, self.turn("t2"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: pins.chat_sync_task(self.tid), range(3)))
        self.assertTrue(all(status in ("imported", "empty") for status, _ in results))
        self.assertEqual(sum(stats["written"] for _, stats in results), 3)
        self.assertEqual(len(pins.read_chat(self.tid)), 6)

    def test_done_events_read_only_browsing_and_archive_manual_import(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        for status in ("backlog", "done"):
            self.update(status=status)
            with mock.patch.object(pins, "chat_sync_task", wraps=pins.chat_sync_task) as sync:
                pins.board_chat(self.tid)
                sync.assert_not_called()
        self.assertEqual(self.sync(reason="done-turn-end")["written"], 3)
        self.append(path, self.turn("t2"))
        self.assertEqual(self.sync(reason="codex-turn")["written"], 3)
        self.update(status="archived")
        self.append(path, self.turn("t3"))
        self.assertEqual(pins.chat_sync_task(self.tid)[0], "skipped")
        self.assertEqual(pins.chat_import_task(self.tid)[1]["written"], 3)
        pins.remove_chat(self.tid)
        self.assertFalse(os.path.exists(pins._chat_cursor_path(self.tid)))

    def test_claude_stop_and_quiet_board_retry(self):
        self.update(owner_tool="claude-code-cli")
        folder = os.path.join(self.projects, "project")
        os.makedirs(folder)
        path = os.path.join(folder, self.sid + ".jsonl")
        self.append(path, [{"type": role, "timestamp": str(i), "message": {"content": text}}
                           for i, (role, text) in enumerate([("user", "问一"), ("assistant", "答一")])])
        self.assertEqual(self.sync()["written"], 0)
        self.assertEqual(self.sync(complete_only=False, reason="claude-stop")["written"], 2)
        self.append(path, [{"type": "user", "timestamp": "3", "message": {"content": "问二"}},
                           {"type": "assistant", "timestamp": "4", "message": {"content": "答二"}}])
        pins.board_chat(self.tid)
        self.assertEqual(len(pins.read_chat(self.tid)), 2)
        with mock.patch.object(pins.time, "time", return_value=time.time() + 600):
            pins.board_chat(self.tid)
        self.assertEqual(len(pins.read_chat(self.tid)), 4)

    def test_board_failure_retries_same_fingerprint(self):
        self.write_rollout(self.sid, self.turn("t1"))
        with mock.patch.object(pins, "append_chat", side_effect=OSError("retry")):
            pins.board_chat(self.tid)
        pins.board_chat(self.tid)
        self.assertEqual(len(pins.read_chat(self.tid)), 3)

    def test_detail_syncs_before_counting_without_opening_chat(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.assertFalse(pins.has_chat(self.tid))
        detail = pins.board_detail(self.tid)
        self.assertEqual((detail["turns"], detail["chat_turns"]), (1, 1))
        self.assertEqual(len(detail["chat_anchors"]), 1)
        with mock.patch.object(pins, "chat_sync_task", wraps=pins.chat_sync_task) as sync:
            self.assertEqual(pins.board_detail(self.tid)["turns"], 1)
            sync.assert_not_called()
        self.append(path, self.turn("t2") + self.turn("open", done=False))
        detail = pins.board_detail(self.tid)
        self.assertEqual((detail["turns"], detail["chat_turns"]), (2, 2))

    def test_detail_does_not_sync_inactive_tasks(self):
        self.write_rollout(self.sid, self.turn("t1"))
        for status in ("backlog", "done", "archived"):
            self.update(status=status)
            with mock.patch.object(pins, "chat_sync_task") as sync:
                self.assertEqual(pins.board_detail(self.tid)["turns"], 0)
                sync.assert_not_called()

    def test_partial_sidecar_is_repaired(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        self.append(path, self.turn("t2"))
        with open(pins.chat_path(self.tid), "ab") as fh:
            fh.write(b'{"kind":"say","text":"partial' + "中".encode()[:1])
        self.assertEqual(self.sync()["written"], 3)
        with open(pins.chat_path(self.tid)) as fh:
            self.assertEqual(len([json.loads(line) for line in fh]), 6)

    def test_dry_run_does_not_write(self):
        self.write_rollout(self.sid, self.turn("t1"))
        self.assertEqual(pins.chat_import_task(self.tid, dry_run=True)[1]["turns"], 1)
        self.assertFalse(os.path.exists(pins.chat_path(self.tid)))
        self.assertFalse(os.path.exists(pins._chat_cursor_path(self.tid)))

    def test_trae_cli_uses_same_incremental_protocol(self):
        self.update(owner_tool="trae-cli")
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        delta = self.append(path, self.turn("t2"))
        stats = self.sync()
        self.assertEqual((stats["bytes_read"], stats["full_sources"], stats["written"]), (delta, 0, 3))

    def test_multimegabyte_source_only_parses_new_round(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.append(path, [{"type": "event_msg", "payload": {"type": "tool_output", "text": "x" * 10000}}] * 1000)
        self.sync()
        old_size = os.path.getsize(path)
        delta = self.append(path, self.turn("t2"))
        stats = self.sync()
        self.assertGreater(old_size, 10_000_000)
        self.assertLess(delta, 1000)
        self.assertEqual(stats["bytes_read"], delta)
        self.assertEqual(stats["written"], 3)

    def test_switch_tool_preserves_historical_cursor(self):
        codex_path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        meta, body = pins.read_task(self.tid)
        body = pins.append_section(body, "进度日志", "- 2026-09-19 10:00:00 codex-cli: start · session=" + self.sid)
        meta.update(owner_tool="claude-code-cli", session_id="claude-00000001")
        pins.write_task(meta, body)
        folder = os.path.join(self.projects, "project")
        os.makedirs(folder)
        path = os.path.join(folder, meta["session_id"] + ".jsonl")
        self.append(path, [{"type": role, "timestamp": str(i), "message": {"content": text}}
                           for i, (role, text) in enumerate([("user", "问"), ("assistant", "答")])])
        stats = self.sync(complete_only=False)
        self.assertEqual((stats["full_sources"], stats["incremental_sources"]), (1, 1))
        self.assertEqual(stats["bytes_read"], os.path.getsize(path))
        self.assertEqual(len(self.state()["sources"]), 2)
        self.append(codex_path, self.turn("t2"))
        self.assertEqual(self.sync(complete_only=False)["written"], 3)

    def test_source_failure_does_not_advance_cursor(self):
        path = self.write_rollout(self.sid, self.turn("t1"))
        self.sync()
        before = self.state()
        self.append(path, self.turn("t2"))
        original = pins._rollout_chat_messages
        def replaced(*args):
            result = original(*args)
            with open(path, "wb") as fh:
                fh.write(b"{}\n")
            return result
        with mock.patch.object(pins, "_rollout_chat_messages", side_effect=replaced):
            self.assertEqual(pins.chat_sync_task(self.tid)[0], "error")
        self.assertEqual(self.state(), before)
        self.write_rollout(self.sid, self.turn("t2"))
        self.assertEqual(self.sync()["written"], 3)
