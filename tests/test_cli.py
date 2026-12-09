"""
黑盒 CLI 测试：真实 `python3 pins.py <args>` 子进程调用，覆盖 argparse 接线
和端到端的命令行为。每条用例通过 PINS_DIR 指向独立临时目录隔离，绝不触碰
真实 ~/.pins（同 SKILL.md 里 `pins ui --isolate` 的隔离原则）。
不涉及 --auto-worktree（真实创建/合并 git worktree）与看板 HTTP 服务，
那两块规模和风险都更大，留给后续单独的子任务补测试。
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINS_PY = os.path.join(REPO_ROOT, "pins.py")
ID_RE = re.compile(r"(p-[0-9a-z]+)")


class PinsCliTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pins-cli-test-")
        # 子进程的本机运行时资源（worktree 锁等）同样关进本用例的临时目录，
        # 否则每条黑盒命令都会往真实 $TMPDIR 里留下 0 字节锁文件。
        self.runtime_root = tempfile.mkdtemp(prefix="pins-cli-rt-")
        self.env = dict(os.environ)
        self.env["PINS_DIR"] = self.tmp
        self.env["PINS_RUNTIME_ROOT"] = self.runtime_root
        self.env.pop("CLAUDE_CODE", None)
        self.env.pop("CLAUDECODE", None)
        self.env.pop("CODEX", None)
        self.env.pop("CODEX_SANDBOX", None)
        self.env.pop("CODEX_THREAD_ID", None)
        self.env.pop("PINS_TOOL", None)
        self.env.pop("ANTIGRAVITY_AGENT", None)
        self.env.pop("ANTIGRAVITY_CONVERSATION_ID", None)
        self.env.pop("ANTIGRAVITY_APP_DATA_DIR", None)
        self.env.pop("JETSKI_APP_DATA_DIR", None)
        # 新 Claude 会话由 SessionStart hook 通过 CLAUDE_ENV_FILE 注入；黑盒测试
        # 直接提供等价结果，避免把旧版无注入会话当作正常启动路径。
        self.env["PINS_CLAUDE_SESSION_ID"] = "cli-test-session"
        # 黑盒用例使用虚构 thread id，不应连接用户真实 Codex
        # app-server；标题同步本身由 test_core 的协议级用例覆盖。
        self.env["PINS_SKIP_SESSION_TITLE_SYNC"] = "1"

    def tearDown(self):
        shutil.rmtree(self.runtime_root, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_pins(self, *args, check=True, cwd=None):
        result = subprocess.run(
            [sys.executable, PINS_PY, *args],
            stdin=subprocess.DEVNULL,
            env=self.env, capture_output=True, text=True, timeout=20, cwd=cwd,
        )
        if check and result.returncode != 0:
            self.fail("`pins {}` exited {}\nstdout:\n{}\nstderr:\n{}".format(
                " ".join(args), result.returncode, result.stdout, result.stderr))
        return result

    def first_id(self, text):
        m = ID_RE.search(text)
        self.assertIsNotNone(m, "no task id found in: {}".format(text))
        return m.group(1)

    def read_task_file(self, tid):
        with open(os.path.join(self.tmp, "tasks", tid + ".md"), encoding="utf-8") as fh:
            return fh.read()


class TestCreateCommands(PinsCliTestCase):
    def test_setup_preview_apply_and_conflict(self):
        self.env["HOME"] = self.tmp
        self.env["CODEX_HOME"] = os.path.join(self.tmp, ".codex")
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.tmp, ".claude")
        self.env["PINS_CLAUDE_SETTINGS"] = os.path.join(self.tmp, ".claude/settings.json")
        preview = self.run_pins("setup")
        self.assertIn("仅检查，未写入", preview.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, ".agents")))
        self.run_pins("setup", "--apply")
        shared = os.path.realpath(os.path.join(self.tmp, ".agents/skills/pins"))
        for tool in (".claude", ".codex"):
            self.assertEqual(os.path.realpath(os.path.join(self.tmp, tool, "skills/pins")), shared)
        self.assertFalse(os.path.exists(self.env["PINS_CLAUDE_SETTINGS"]))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tasks")))
        with open(os.path.join(shared, "SKILL.md"), "a") as stream:
            stream.write("personal changes")
        conflict = self.run_pins("setup", "--apply", check=False)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn("保留", conflict.stderr)

    def test_version_from_unrelated_working_directory(self):
        with open(os.path.join(REPO_ROOT, "version.txt")) as version_file:
            expected = version_file.read().strip()
        result = self.run_pins("--version", cwd=self.tmp)
        self.assertEqual(result.stdout.strip(), "Pins " + expected)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tasks")))

    def test_backlog_creates_task_with_default_priority(self):
        out = self.run_pins("backlog", "写测试用例").stdout
        tid = self.first_id(out)
        self.assertIn("[backlog]", out)
        self.assertIn("P1", out)
        content = self.read_task_file(tid)
        self.assertIn("status: backlog", content)
        self.assertIn("## 描述", content)

    def test_idea_creates_raw_minimal_note_with_kind(self):
        out = self.run_pins("idea", "值得考虑的方向").stdout
        tid = self.first_id(out)
        content = self.read_task_file(tid)
        self.assertIn("status: idea", content)
        self.assertIn("kind: idea", content)
        self.assertIn("seq: 100", content)
        self.assertNotIn("title:", content)
        self.assertNotIn("priority:", content)
        self.assertTrue(content.endswith("---\n值得考虑的方向\n"))

    def test_idea_rejects_formal_task_flags(self):
        result = self.run_pins("idea", "想法", "-n", "备注细节", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_idea_image_is_copied_and_referenced_in_raw_body(self):
        image = os.path.join(self.tmp, "capture.png")
        with open(image, "wb") as fh:
            fh.write(b"png")
        out = self.run_pins("idea", "配图说明", "--image", image).stdout
        content = self.read_task_file(self.first_id(out))
        self.assertRegex(content, r"!\[图片\]\(\.\./assets/img-[^)]+\.png\)")

    def test_backlog_with_urgent_wording_gets_p0(self):
        out = self.run_pins("backlog", "线上炸了赶紧修").stdout
        self.assertIn("P0", out)

    def test_explicit_priority_flag_wins(self):
        out = self.run_pins("backlog", "随便一个标题", "-p", "P3").stdout
        self.assertIn("P3", out)

    def test_create_without_repo_has_no_worktree(self):
        out = self.run_pins("backlog", "不带仓库的任务").stdout
        content = self.read_task_file(self.first_id(out))
        self.assertNotIn("worktree:", content)


class TestTagCommands(PinsCliTestCase):
    def create(self, title, *tags):
        args = ["backlog", title]
        for tag in tags:
            args.extend(["--tag", tag])
        return self.first_id(self.run_pins(*args).stdout)

    def test_create_normalizes_alias_deduplicates_and_orders_frontmatter(self):
        tid = self.create("标签任务", "看板,bug", "看板")
        content = self.read_task_file(tid)
        self.assertIn("tags: 缺陷修复, 看板", content)
        self.assertLess(content.index("priority:"), content.index("tags:"))
        self.assertLess(content.index("tags:"), content.index("created:"))

    def test_single_task_add_replace_and_remove_accepts_documented_minus_syntax(self):
        tid = self.create("标签任务", "缺陷修复,看板")
        self.run_pins("tag", tid, "+性能优化", "+阅读器", "-看板")
        self.assertIn("tags: 性能优化, 阅读器", self.read_task_file(tid))
        out = self.run_pins("tag", tid, "-性能优化", "-阅读器").stdout
        self.assertIn("标签：无", out)
        self.assertNotIn("tags:", self.read_task_file(tid))

    def test_sub_tag_flag_applies_to_each_new_child(self):
        parent = self.create("父任务")
        out = self.run_pins("sub", parent, "子一", "子二", "--tag", "功能迭代,详情页").stdout
        children = [name[:-3] for name in os.listdir(os.path.join(self.tmp, "tasks"))
                    if name.endswith(".md") and name[:-3] != parent]
        self.assertEqual(len(children), 2)
        for tid in children:
            self.assertIn("tags: 功能迭代, 详情页", self.read_task_file(tid))

    def test_single_task_tag_rejects_archived_and_invalid_names(self):
        tid = self.create("归档后只读")
        self.run_pins("archive", tid)
        locked = self.run_pins("tag", tid, "+看板", check=False)
        self.assertNotEqual(locked.returncode, 0)
        self.assertIn("归档任务为只读", locked.stderr)
        invalid = self.run_pins("backlog", "非法标签", "--tag", "a,b,c," + "x" * 33,
                                check=False)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("最多 32", invalid.stderr)

    def test_tag_list_reports_types_modules_and_counts(self):
        self.create("标签任务", "bug,看板")
        out = self.run_pins("tag", "--list").stdout
        self.assertIn("类型：", out)
        self.assertRegex(out, r"缺陷修复\s+1")
        self.assertRegex(out, r"看板\s+1")
        self.assertIn("种子", out)

    def test_rename_merges_existing_target_and_is_idempotent(self):
        first = self.create("第一张", "草稿,草稿箱")
        second = self.create("第二张", "草稿")
        out = self.run_pins("tag", "--rename", "草稿", "草稿箱").stdout
        self.assertIn("修改 2", out)
        self.assertIn("tags: 草稿箱", self.read_task_file(first))
        self.assertIn("tags: 草稿箱", self.read_task_file(second))
        retry = self.run_pins("tag", "--rename", "草稿", "草稿箱").stdout
        self.assertIn("修改 0", retry)

    def test_remove_type_keeps_definition_but_clears_references(self):
        tid = self.create("标签任务", "缺陷修复,看板")
        self.run_pins("tag", "--rm", "bug")
        self.assertIn("tags: 看板", self.read_task_file(tid))
        self.assertIn("缺陷修复", self.run_pins("tag", "--list").stdout)

    def test_title_prefix_migration_is_explicit_and_idempotent(self):
        debt = self.create("[技术债] 整理缓存")
        patrol = self.create("[巡检] 检查服务", "看板")
        out = self.run_pins("tag", "--migrate-prefixes").stdout
        self.assertIn("修改 2", out)
        self.assertIn("title: 整理缓存", self.read_task_file(debt))
        self.assertIn("tags: 技术债", self.read_task_file(debt))
        self.assertIn("title: 检查服务", self.read_task_file(patrol))
        self.assertIn("tags: 看板, 巡检", self.read_task_file(patrol))
        self.assertIn("修改 0", self.run_pins("tag", "--migrate-prefixes").stdout)

    def test_list_tag_filter_uses_group_union_and_cross_group_intersection(self):
        self.create("看板缺陷", "缺陷修复,看板")
        self.create("看板性能", "性能优化,看板")
        self.create("阅读器缺陷", "缺陷修复,阅读器")
        union = self.run_pins("list", "--all", "--tag", "缺陷修复,性能优化").stdout
        self.assertIn("看板缺陷", union)
        self.assertIn("看板性能", union)
        self.assertIn("阅读器缺陷", union)
        cross = self.run_pins("list", "--all", "--tag", "缺陷修复,看板").stdout
        self.assertIn("看板缺陷", cross)
        self.assertNotIn("看板性能", cross)
        self.assertNotIn("阅读器缺陷", cross)


class TestCreateWithRepo(PinsCliTestCase):
    """backlog --repo：创建时就绑定所属仓库（落 worktree 字段）。"""

    def setUp(self):
        super().setUp()
        # realpath：macOS 的 $TMPDIR 是 /private/var 的软链，getcwd()/git 都会
        # 返回解析后的路径，统一成 realpath 断言才稳定
        self.repo = os.path.join(os.path.realpath(self.tmp), "myrepo")
        os.makedirs(os.path.join(self.repo, "src"))
        subprocess.run(["git", "init", "-q", self.repo], check=True,
                       capture_output=True)

    def test_backlog_repo_path_sets_worktree(self):
        out = self.run_pins("backlog", "带仓库的任务", "--repo", self.repo).stdout
        self.assertIn("已绑定仓库", out)
        content = self.read_task_file(self.first_id(out))
        self.assertIn("worktree: {}".format(self.repo), content)

    def test_repo_inner_path_normalizes_to_repo_root(self):
        inner = os.path.join(self.repo, "src")
        out = self.run_pins("backlog", "仓库子目录也行", "--repo", inner).stdout
        content = self.read_task_file(self.first_id(out))
        self.assertIn("worktree: {}".format(self.repo), content)
        self.assertNotIn("src", content.split("worktree:")[1].splitlines()[0])

    def test_bare_repo_flag_is_ignored(self):
        # 不自动取当前目录所在仓库：--repo 不带值等同于没传——照常建任务、不绑仓库、不报错
        out = self.run_pins("backlog", "裸 repo 当没传", "--repo",
                            cwd=self.repo).stdout
        content = self.read_task_file(self.first_id(out))
        self.assertNotIn("worktree:", content)

    def test_repo_name_fuzzy_match_reuses_known_worktree(self):
        self.run_pins("backlog", "先用路径绑一个", "--repo", self.repo)
        out = self.run_pins("backlog", "再用名字绑", "--repo", "myrepo").stdout
        content = self.read_task_file(self.first_id(out))
        self.assertIn("worktree: {}".format(self.repo), content)

    def test_unknown_repo_name_fails_without_creating(self):
        r = self.run_pins("backlog", "名字匹配不上", "--repo", "no-such-repo",
                          check=False)
        self.assertNotEqual(r.returncode, 0)
        tasks_dir = os.path.join(self.tmp, "tasks")
        names = os.listdir(tasks_dir) if os.path.isdir(tasks_dir) else []
        self.assertEqual([n for n in names if n.endswith(".md")], [])


class TestSubtasks(PinsCliTestCase):
    def test_sub_single(self):
        parent = self.first_id(self.run_pins("backlog", "大需求").stdout)
        out = self.run_pins("sub", parent, "子任务A").stdout
        self.assertIn("子任务A", out)
        child = self.first_id(out.split("挂在")[0])
        content = self.read_task_file(child)
        self.assertIn("parent: {}".format(parent), content)

    def test_sub_batch(self):
        parent = self.first_id(self.run_pins("backlog", "大需求").stdout)
        out = self.run_pins("sub", parent, "子1", "子2", "子3").stdout
        self.assertIn("批量创建 3 个子任务", out)

    def test_sub_persists_parent_repo_url(self):
        repo = os.path.join(os.path.realpath(self.tmp), "parent-repo")
        subprocess.run(["git", "init", "-q", repo], check=True,
                       capture_output=True)
        subprocess.run(
            ["git", "-C", repo, "remote", "add", "origin",
             "git@example.com:team/parent.git"], check=True,
            capture_output=True)
        parent = self.first_id(
            self.run_pins("backlog", "大需求", "--repo", repo).stdout)

        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)

        self.assertIn(
            "repo_url: git@example.com:team/parent.git",
            self.read_task_file(child),
        )

    def test_sub_on_nonexistent_parent_fails(self):
        result = self.run_pins("sub", "p-nope", "子任务", check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_sub_cannot_nest_under_a_subtask(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        result = self.run_pins("sub", child, "孙任务", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("层级最多两层", result.stderr)

    def test_sub_rejected_under_idea(self):
        idea = self.first_id(self.run_pins("idea", "想法").stdout)
        result = self.run_pins("sub", idea, "子任务", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不拆子任务", result.stderr)


class TestSeqOrchestrationCli(PinsCliTestCase):
    """seq 编排：sub 默认串行 / --parallel 并行组 / order 重排 /
    done --summary 与聚合日志（docs/product-design.md）。"""

    def sub_ids(self, parent, *args):
        out = self.run_pins("sub", parent, *args).stdout
        return list(dict.fromkeys(  # 按出现顺序去重（单条创建时同一 id 会打印多次）
            i for i in ID_RE.findall(out) if i != parent))

    def test_sub_batch_serial_then_parallel_group(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        c1, c2 = self.sub_ids(parent, "一", "二")
        self.assertIn("seq: 1", self.read_task_file(c1))
        self.assertIn("seq: 2", self.read_task_file(c2))
        out = self.run_pins("sub", parent, "三", "四", "--parallel").stdout
        self.assertIn("并行组", out)
        for i in [i for i in ID_RE.findall(out) if i != parent]:
            self.assertIn("seq: 3", self.read_task_file(i))

    def test_order_regroups_and_appends_unmentioned(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        a, b, c = self.sub_ids(parent, "A", "B", "C")
        out = self.run_pins("order", parent, c, "{},{}".format(a, b)).stdout
        self.assertIn("执行顺序已更新", out)
        self.assertIn("seq: 1", self.read_task_file(c))
        self.assertIn("seq: 2", self.read_task_file(a))
        self.assertIn("seq: 2", self.read_task_file(b))

    def test_done_refuses_unfinished_children_then_force(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        self.run_pins("sub", parent, "子任务")
        self.run_pins("start", parent, "--tool", "claude-code")
        r = self.run_pins("done", parent, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--force", r.stderr)
        self.run_pins("done", parent, "--force")
        self.assertIn("status: done", self.read_task_file(parent))

    def test_child_lifecycle_aggregates_into_parent_log(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        c1, c2 = self.sub_ids(parent, "子一", "子二")
        self.run_pins("start", c1, "--tool", "claude-code")
        self.run_pins("done", c1, "--summary", "数据层完成")
        content = self.read_task_file(parent)
        self.assertIn("开工（claude-code）", content)
        self.assertIn("完成：数据层完成", content)
        self.assertIn("下一个：{}".format(c2), content)

    def test_child_done_summary_defaults_to_last_note(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        (child,) = self.sub_ids(parent, "子任务")
        self.run_pins("start", child, "--tool", "claude-code")
        self.run_pins("note", child, "已完成：接口联调通过")
        out = self.run_pins("done", child).stdout
        self.assertIn("全部子任务已完成", out)
        content = self.read_task_file(parent)
        self.assertIn("完成：已完成：接口联调通过", content)
        # 子任务完成只聚合日志，不代替父任务本体完成。
        self.assertIn("status: backlog", content)

    def test_pick_follows_seq_order(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        a, b = self.sub_ids(parent, "先做", "后做")
        self.run_pins("order", parent, b, a)  # 反转顺序：b 先行
        self.run_pins("start", parent, "--tool", "claude-code")
        out = self.run_pins("pick").stdout
        self.assertIn(b, out.splitlines()[0])


class TestStartDoneArchive(PinsCliTestCase):
    def test_start_sets_doing_and_binds_session(self):
        tid = self.first_id(self.run_pins("backlog", "开发任务").stdout)
        out = self.run_pins("start", tid, "--tool", "claude-code",
                             "--session", "sess-123").stdout
        self.assertIn("→ doing", out)
        content = self.read_task_file(tid)
        self.assertIn("status: doing", content)
        self.assertIn("session_id: sess-123", content)
        self.assertIn("owner_tool: claude-code", content)
        self.assertIn("claude-code: start · session=sess-123", content)

    def test_codex_start_binds_thread_id_from_environment(self):
        tid = self.first_id(self.run_pins("backlog", "Codex 开发任务").stdout)
        self.env["CODEX_THREAD_ID"] = "thread-123"
        out = self.run_pins("start", tid, "--tool", "codex-cli").stdout
        self.assertIn("bind=thread-123", out)
        content = self.read_task_file(tid)
        self.assertIn("session_id: thread-123", content)
        self.assertIn("owner_tool: codex-cli", content)
        self.assertIn("codex-cli: start · session=thread-123", content)

    def test_explicit_session_overrides_codex_thread_id(self):
        tid = self.first_id(self.run_pins("backlog", "显式绑定任务").stdout)
        self.env["CODEX_THREAD_ID"] = "thread-from-env"
        self.run_pins("start", tid, "--tool", "codex-cli",
                      "--session", "session-explicit")
        content = self.read_task_file(tid)
        self.assertIn("session_id: session-explicit", content)
        self.assertNotIn("session_id: thread-from-env", content)

    def test_start_records_source_task_in_progress_log(self):
        source = self.first_id(self.run_pins("backlog", "源头任务").stdout)
        target = self.first_id(self.run_pins("backlog", "新任务").stdout)
        self.run_pins("start", target, "--tool", "codex-cli",
                      "--source-task", source)
        content = self.read_task_file(target)
        self.assertIn(
            "codex-cli: start · 由 {} 的会话需求触发创建".format(source),
            content)

    def test_start_rejects_missing_source_task(self):
        target = self.first_id(self.run_pins("backlog", "新任务").stdout)
        result = self.run_pins("start", target, "--source-task", "p-none",
                               check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("找不到来源任务 p-none", result.stderr)
        self.assertIn("status: backlog", self.read_task_file(target))

    def test_done_sets_status_and_done_at(self):
        tid = self.first_id(self.run_pins("backlog", "开发任务").stdout)
        self.run_pins("start", tid, "--tool", "claude-code")
        out = self.run_pins("done", tid).stdout
        self.assertIn("→ done", out)
        content = self.read_task_file(tid)
        self.assertIn("status: done", content)
        self.assertIn("done_at:", content)

    def test_archive_plain_task(self):
        tid = self.first_id(self.run_pins("backlog", "小任务").stdout)
        out = self.run_pins("archive", tid).stdout
        self.assertIn("archived", out)
        content = self.read_task_file(tid)
        self.assertIn("status: archived", content)
        self.assertIn("archived_at:", content)

    def _dirty_task_worktree(self, tid):
        """在临时仓库旁按 <仓库名>_<任务id> 约定手工建任务 worktree 并留一个未提交文件。"""
        repo = os.path.join(os.path.realpath(self.tmp), "repo")
        os.makedirs(repo)
        env = dict(self.env, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x")
        for cmd in (["git", "init", "-q", repo],
                    ["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", "base"]):
            subprocess.run(cmd, check=True, capture_output=True, env=env)
        wt = os.path.join(os.path.realpath(self.tmp), "repo_" + tid)
        subprocess.run(["git", "-C", repo, "worktree", "add", "-q", "-b", "repo_" + tid, wt],
                       check=True, capture_output=True, env=env)
        with open(os.path.join(wt, "untracked.txt"), "w", encoding="utf-8") as fh:
            fh.write("not landed\n")
        path = os.path.join(self.tmp, "tasks", tid + ".md")
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
        content = content.replace(
            "created:", "worktree: {}\nbranch: repo_{}\ncreated:".format(wt, tid))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return wt

    def test_archive_refuses_dirty_worktree_unless_forced(self):
        tid = self.first_id(self.run_pins("backlog", "脏 worktree").stdout)
        wt = self._dirty_task_worktree(tid)

        result = self.run_pins("archive", tid, check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("1 项未提交改动", result.stderr)
        self.assertIn("--force", result.stderr)
        self.assertIn("status: backlog", self.read_task_file(tid))

        out = self.run_pins("archive", tid, "--force").stdout

        self.assertIn("archived", out)
        self.assertIn("worktree 保留", out)
        content = self.read_task_file(tid)
        self.assertIn("status: archived", content)
        self.assertIn("用户确认在 worktree 仍有未落地工作时归档", content)
        self.assertTrue(os.path.isdir(wt))

    def make_overdue_done_task(self, title="旧完成任务"):
        tid = self.first_id(self.run_pins("backlog", title).stdout)
        path = os.path.join(self.tmp, "tasks", tid + ".md")
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
        content = content.replace("status: backlog", "status: done")
        content = content.replace("created:", "done_at: 2020-01-01 00:00:00\ncreated:")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return tid

    def test_list_auto_archives_task_done_for_seven_days(self):
        """CLI 每条命令都是新进程，吃不到进程内的每日门控，必然真扫一遍。"""
        tid = self.make_overdue_done_task()

        self.run_pins("list")

        content = self.read_task_file(tid)
        self.assertIn("status: archived", content)
        self.assertIn("完成满 7 天自动归档", content)

    def test_archive_container_requires_all_children_done(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        self.run_pins("sub", parent, "子任务")
        result = self.run_pins("archive", parent, check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_archive_cascades_to_children_once_done(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("start", child, "--tool", "claude-code")
        self.run_pins("done", child)
        # 子任务完成不代替父任务收尾；父任务需独立 start/done。
        self.assertIn("status: backlog", self.read_task_file(parent))
        self.run_pins("start", parent, "--tool", "claude-code")
        self.run_pins("done", parent)
        out = self.run_pins("archive", parent).stdout
        self.assertIn("级联归档", out)
        self.assertIn("status: archived", self.read_task_file(parent))
        self.assertIn("status: archived", self.read_task_file(child))

    def test_child_start_does_not_promote_parent_to_doing(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("start", child, "--tool", "claude-code")
        self.assertIn("status: backlog", self.read_task_file(parent))


class TestAttachAndRemove(PinsCliTestCase):
    def test_attach_reparents_existing_task(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        other = self.first_id(self.run_pins("backlog", "散落的任务").stdout)
        out = self.run_pins("attach", other, parent).stdout
        self.assertIn("已归属到需求", out)
        self.assertIn("parent: {}".format(parent), self.read_task_file(other))

    def test_attach_persists_parent_repo_url(self):
        repo = os.path.join(os.path.realpath(self.tmp), "parent-repo")
        subprocess.run(["git", "init", "-q", repo], check=True,
                       capture_output=True)
        subprocess.run(
            ["git", "-C", repo, "remote", "add", "origin",
             "git@example.com:team/parent.git"], check=True,
            capture_output=True)
        parent = self.first_id(
            self.run_pins("backlog", "需求", "--repo", repo).stdout)
        other = self.first_id(self.run_pins("backlog", "散落的任务").stdout)

        self.run_pins("attach", other, parent)

        self.assertIn(
            "repo_url: git@example.com:team/parent.git",
            self.read_task_file(other),
        )

    def test_attach_to_self_fails(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        result = self.run_pins("attach", tid, tid, check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_attach_to_idea_rejected(self):
        idea = self.first_id(self.run_pins("idea", "想法").stdout)
        other = self.first_id(self.run_pins("backlog", "任务").stdout)
        result = self.run_pins("attach", other, idea, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不拆子任务", result.stderr)

    def test_remove_leaf_task(self):
        tid = self.first_id(self.run_pins("backlog", "临时任务").stdout)
        self.run_pins("remove", tid)
        self.assertFalse(os.path.isfile(os.path.join(self.tmp, "tasks", tid + ".md")))

    def test_remove_with_children_needs_explicit_mode(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        self.run_pins("sub", parent, "子任务")
        result = self.run_pins("remove", parent, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--keep-children", result.stderr)

    def test_remove_all_deletes_children(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("remove", parent, "--all")
        self.assertFalse(os.path.isfile(os.path.join(self.tmp, "tasks", parent + ".md")))
        self.assertFalse(os.path.isfile(os.path.join(self.tmp, "tasks", child + ".md")))

    def test_remove_keep_children_detaches(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("remove", parent, "--keep-children")
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "tasks", child + ".md")))
        self.assertNotIn("parent:", self.read_task_file(child))

    def test_discard_requires_explicit_second_confirmation(self):
        tid = self.first_id(self.run_pins("backlog", "准备废除").stdout)

        preview = self.run_pins(
            "remove", tid, "--discard-worktree", check=False)

        self.assertNotEqual(preview.returncode, 0)
        self.assertIn("PINS_CONFIRMATION_REQUIRED", preview.stderr)
        self.assertIn("AI 不得为了跳过本门禁自行添加 --yes", preview.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "tasks", tid + ".md")))

        confirmed = self.run_pins(
            "remove", tid, "--discard-worktree", "--yes")
        self.assertIn("已废除", confirmed.stdout)
        self.assertFalse(os.path.isfile(os.path.join(self.tmp, "tasks", tid + ".md")))

    def test_yes_without_discard_api_is_rejected(self):
        tid = self.first_id(self.run_pins("backlog", "普通删除").stdout)

        result = self.run_pins("remove", tid, "--yes", check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--yes 只允许与 --discard-worktree", result.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "tasks", tid + ".md")))


class TestFieldEdits(PinsCliTestCase):
    def test_priority_change(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        out = self.run_pins("priority", tid, "p0").stdout
        self.assertIn("P1 → P0", out)
        self.assertIn("priority: P0", self.read_task_file(tid))

    def test_priority_rejects_invalid_level(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        result = self.run_pins("priority", tid, "P9", check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_rename(self):
        tid = self.first_id(self.run_pins("backlog", "旧标题").stdout)
        out = self.run_pins("rename", tid, "新标题").stdout
        self.assertIn("旧标题 → 新标题", out)
        self.assertIn("title: 新标题", self.read_task_file(tid))

    def test_note_appends_to_progress_log_for_backlog(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        self.run_pins("note", tid, "记一条进度")
        content = self.read_task_file(tid)
        self.assertIn("## 进度日志", content)
        self.assertIn("记一条进度", content)

    def test_note_appends_raw_content_for_idea(self):
        tid = self.first_id(self.run_pins("idea", "一个想法").stdout)
        self.run_pins("note", tid, "讨论要点")
        content = self.read_task_file(tid)
        self.assertTrue(content.endswith("---\n一个想法\n\n讨论要点\n"))

    def test_note_with_input_records_user_quote(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        self.run_pins("note", tid, "已按要求调整", "--input", "用户说要改成蓝色")
        content = self.read_task_file(tid)
        self.assertIn("用户输入：用户说要改成蓝色", content)
        self.assertIn("处理：已按要求调整", content)

    def test_note_output_image_is_processing_artifact_for_claude_and_codex(self):
        image = os.path.join(self.tmp, "方案.png")
        with open(image, "wb") as fh:
            fh.write(b"test-png")

        for tool in ("claude-code-cli", "codex-cli"):
            with self.subTest(tool=tool):
                tid = self.first_id(self.run_pins("backlog", tool).stdout)
                self.run_pins(
                    "note", tid, "已生成登录流程方案图",
                    "--tool", tool, "--output-image", image,
                )
                section = self.read_task_file(tid).split("## 进度日志", 1)[1]
                self.assertIn("{}: milestone · 已生成登录流程方案图".format(tool), section)
                self.assertIn("**产物图片**", section)
                self.assertRegex(section, r"!\[图片\]\(\.\./assets/img-[^)]+\.png\)")
                self.assertNotIn("用户输入：", section)

        assets = [name for name in os.listdir(os.path.join(self.tmp, "assets"))
                  if name.endswith(".png")]
        self.assertEqual(len(assets), 2)

    def test_note_output_image_stays_in_processing_side_with_user_input(self):
        image = os.path.join(self.tmp, "方案.png")
        with open(image, "wb") as fh:
            fh.write(b"test-png")
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        self.run_pins(
            "note", tid, "已生成方案图", "--input", "请画一张流程图",
            "--output-image", image,
        )
        section = self.read_task_file(tid).split("## 进度日志", 1)[1]
        self.assertIn("用户输入：请画一张流程图", section)
        self.assertLess(section.index("处理：已生成方案图"),
                        section.index("**产物图片**"))

    def test_note_input_and_output_docs_share_document_pipeline(self):
        input_doc = os.path.join(self.tmp, "requirements.txt")
        output_doc = os.path.join(self.tmp, "report.pdf")
        with open(input_doc, "w", encoding="utf-8") as fh:
            fh.write("user requirements")
        with open(output_doc, "wb") as fh:
            fh.write(b"%PDF-test")
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)

        self.run_pins(
            "note", tid, "已生成验收报告", "--tool", "codex-cli",
            "--input", "按需求文档执行", "--input-doc", input_doc,
            "--output-doc", output_doc,
        )

        section = self.read_task_file(tid).split("## 进度日志", 1)[1]
        self.assertIn("用户输入：按需求文档执行", section)
        self.assertRegex(section, r"\[requirements\.txt\]\(\.\./assets/doc-[^)]+-requirements\.txt\)")
        self.assertIn("**产物**", section)
        self.assertRegex(section, r"\[report\.pdf\]\(\.\./assets/doc-[^)]+-report\.pdf\)")
        assets = [name for name in os.listdir(os.path.join(self.tmp, "assets"))
                  if name.startswith("doc-")]
        self.assertEqual(len(assets), 2)

    def test_note_rejects_unsupported_document_without_leaking_asset(self):
        source = os.path.join(self.tmp, "payload.exe")
        with open(source, "wb") as fh:
            fh.write(b"not supported")
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)

        result = self.run_pins(
            "note", tid, "处理", "--output-doc", source, check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不支持的文档类型", result.stderr)
        assets_dir = os.path.join(self.tmp, "assets")
        self.assertEqual(os.listdir(assets_dir) if os.path.isdir(assets_dir) else [], [])

    def test_note_indents_markdown_list_lines_in_body(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        self.run_pins("note", tid, "核对结果：\n- 第一项：完成\n- 第二项：完成",
                      "--input", "总结下完成情况")
        section = self.read_task_file(tid).split("## 进度日志", 1)[1]
        self.assertIn("\n  - 第一项：完成\n  - 第二项：完成", section)
        self.assertNotIn("\n- 第一项", section)

    def test_doc_copies_task_document_into_assets_and_links_it(self):
        source = os.path.join(self.tmp, "task-analysis.md")
        with open(source, "w", encoding="utf-8") as fh:
            fh.write("# 排查记录\n\n根因与明细 diff。\n")
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)

        out = self.run_pins("doc", tid, source).stdout

        self.assertIn("已关联 1 份文档", out)
        content = self.read_task_file(tid)
        self.assertIn("## 关联文档", content)
        self.assertRegex(
            content,
            r"\[task-analysis\.md\]\(\.\./assets/doc-[^)]+-task-analysis\.md\) · 任务文档",
        )
        self.assertLess(content.index("## 关联文档"), content.index("## 进度日志"))
        assets = [name for name in os.listdir(os.path.join(self.tmp, "assets"))
                  if name.startswith("doc-")]
        self.assertEqual(len(assets), 1)
        with open(os.path.join(self.tmp, "assets", assets[0]), encoding="utf-8") as fh:
            self.assertIn("根因与明细 diff", fh.read())

        retry = self.run_pins("doc", tid, source).stdout
        self.assertIn("已关联 0 份文档", retry)
        self.assertIn("已存在", retry)
        assets = [name for name in os.listdir(os.path.join(self.tmp, "assets"))
                  if name.startswith("doc-")]
        self.assertEqual(len(assets), 1)

    def test_doc_reuses_existing_asset_path_without_copy(self):
        assets = os.path.join(self.tmp, "assets")
        os.makedirs(assets, exist_ok=True)
        name = "doc-20260819-120000-abcd-report.md"
        path = os.path.join(assets, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# report\n")
        tid = self.first_id(self.run_pins("backlog", "施工任务").stdout)

        out = self.run_pins("doc", tid, path).stdout

        self.assertIn("已关联 1 份文档", out)
        self.assertIn("[report.md](../assets/{})".format(name),
                      self.read_task_file(tid))
        self.assertEqual([n for n in os.listdir(assets) if n.startswith("doc-")],
                         [name])

    def test_doc_links_same_repo_docs_without_copying(self):
        repo = os.path.join(self.tmp, "repo")
        docs = os.path.join(repo, "docs")
        os.makedirs(docs)
        subprocess.run(["git", "init", "-q", repo], check=True, capture_output=True)
        source = os.path.join(docs, "design notes.md")
        with open(source, "w", encoding="utf-8") as fh:
            fh.write("# Repo 方案\n")
        tid = self.first_id(self.run_pins(
            "backlog", "任务", "--repo", repo).stdout)

        out = self.run_pins("doc", tid, source).stdout

        self.assertIn("Repo 文档", out)
        content = self.read_task_file(tid)
        self.assertIn(
            "[design notes.md](pins-repo://{}/docs/design%20notes.md) · Repo 文档".format(tid),
            content,
        )
        assets_dir = os.path.join(self.tmp, "assets")
        copied = [name for name in os.listdir(assets_dir) if name.startswith("doc-")] \
            if os.path.isdir(assets_dir) else []
        self.assertEqual(copied, [])

    def test_doc_rejects_idea_note_phase(self):
        source = os.path.join(self.tmp, "draft.md")
        with open(source, "w", encoding="utf-8") as fh:
            fh.write("draft")
        tid = self.first_id(self.run_pins("idea", "想法").stdout)

        result = self.run_pins("doc", tid, source, check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("灵感便签期只保留", result.stderr)
        self.assertNotIn("## 关联文档", self.read_task_file(tid))

    def test_desc_overwrites_raw_idea_content(self):
        tid = self.first_id(self.run_pins("idea", "想法").stdout)
        self.run_pins("desc", tid, "版本 A")
        self.run_pins("desc", tid, "版本 B（替换）")
        content = self.read_task_file(tid)
        self.assertNotIn("版本 A", content)
        self.assertTrue(content.endswith("---\n版本 B（替换）\n"))

    def test_desc_append_preserves_existing_description_without_progress_update(self):
        tid = self.first_id(self.run_pins("backlog", "任务", "-n", "第1行\n第2行").stdout)
        out = self.run_pins("desc", tid, "第3行", "--append").stdout
        content = self.read_task_file(tid)
        section = content.split("## 描述", 1)[1].split("## 进度日志")[0].strip()
        self.assertEqual(section, "第1行\n第2行\n第3行")
        self.assertIn("已追加到「描述」", out)
        self.assertNotIn(": update", content)

    def test_plan_is_transition_alias_of_desc(self):
        tid = self.first_id(self.run_pins("backlog", "任务").stdout)
        out = self.run_pins("plan", tid, "写进描述").stdout
        self.assertIn("已重写「描述」", out)
        self.assertIn("desc", out)  # 提示改用 pins desc
        content = self.read_task_file(tid)
        self.assertIn("写进描述", content)
        self.assertNotIn("## 方案", content)

    def test_idea_cannot_transition_to_backlog(self):
        tid = self.first_id(self.run_pins("idea", "想法").stdout)
        result = self.run_pins("backlog", tid, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("转为待办需要补齐标题", result.stderr)

    def test_idea_start_is_rejected_until_promoted(self):
        tid = self.first_id(self.run_pins("idea", "想法").stdout)
        result = self.run_pins("start", tid, "--tool", "claude-code", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不能直接开工", result.stderr)
        content = self.read_task_file(tid)
        self.assertIn("status: idea", content)
        self.assertNotIn("## 进度日志", content)


class TestListingViews(PinsCliTestCase):
    def test_list_shows_created_task(self):
        self.run_pins("backlog", "可被列出的任务")
        out = self.run_pins("list").stdout
        self.assertIn("可被列出的任务", out)

    def test_show_task_detail(self):
        tid = self.first_id(self.run_pins("backlog", "详情任务").stdout)
        out = self.run_pins("show", tid).stdout
        self.assertIn(tid, out)
        self.assertIn("详情任务", out)

    def test_list_idea_and_pin_commands_use_minimal_view(self):
        first = self.first_id(self.run_pins("idea", "普通灵感").stdout)
        second = self.first_id(self.run_pins("idea", "置顶灵感").stdout)
        self.run_pins("pin", second)
        out = self.run_pins("ls", "--idea").stdout
        self.assertLess(out.index(second), out.index(first))
        self.assertIn("📌", out.splitlines()[0])
        self.run_pins("unpin", second)
        self.assertNotIn("pinned: true", self.read_task_file(second))

    def test_active_view_lists_backlog_parent_with_doing_child(self):
        parent = self.first_id(self.run_pins("backlog", "推进中的需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "执行中的子任务").stdout)
        self.run_pins("start", child, "--tool", "claude-code")
        out = self.run_pins("active").stdout
        self.assertIn("推进中的需求", out)
        self.assertIn("执行中的子任务", out)
        self.assertIn("📌", out)

        list_out = self.run_pins("list").stdout
        self.assertIn("执行中的子任务", list_out)

        report_out = self.run_pins("report").stdout
        self.assertIn("推进中的需求", report_out)
        self.assertIn("执行中的子任务", report_out)
        self.assertIn("共 2 条", report_out)
        self.assertNotIn("活跃父子组", report_out)

    def test_pick_recommends_child_even_when_parent_is_backlog(self):
        parent = self.first_id(self.run_pins("backlog", "待拆解需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "第一步").stdout)
        out = self.run_pins("pick").stdout
        self.assertIn(child, out.splitlines()[0])

    def test_pick_recommends_backlog_task(self):
        self.run_pins("backlog", "候选任务", "-p", "P0")
        out = self.run_pins("pick").stdout
        self.assertIn("候选任务", out)

    def test_pick_empty_when_nothing_available(self):
        out = self.run_pins("pick").stdout
        self.assertIn("没有可推荐的任务", out)


class TestAiRepoGuidance(PinsCliTestCase):
    """p-jrsh：AI 会话（探测到工具环境变量）创建任务漏带 --repo 时输出引导提示，
    用户手敲（无这些变量）输出保持原样。--repo 本身的绑定行为见 TestCreateWithRepo。"""

    def setUp(self):
        super().setUp()
        self.work = tempfile.mkdtemp(prefix="pins-cli-work-")

    def tearDown(self):
        shutil.rmtree(self.work, ignore_errors=True)
        super().tearDown()

    def make_git_repo(self, name="demo-repo"):
        path = os.path.join(self.work, name)
        os.makedirs(path)
        subprocess.run(["git", "init", "-q", path], check=True, capture_output=True)
        return path

    def test_ai_session_without_repo_gets_guidance_hint(self):
        # AI 会话漏带 --repo → 输出引导提示，AI 读到当轮即可纠正
        self.env["CLAUDE_CODE"] = "1"
        out = self.run_pins("backlog", "AI建的任务").stdout
        self.assertIn("未绑定仓库", out)
        self.assertIn("--repo", out)

    def test_manual_session_without_repo_no_hint(self):
        # 用户手敲（无 AI 环境变量）→ 逻辑和输出都保持原样，不打扰
        out = self.run_pins("backlog", "手敲的任务").stdout
        self.assertNotIn("未绑定仓库", out)

    def test_ai_session_with_repo_no_hint(self):
        repo = self.make_git_repo()
        self.env["CLAUDE_CODE"] = "1"
        out = self.run_pins("backlog", "AI带repo的任务", "--repo", repo).stdout
        self.assertNotIn("未绑定仓库", out)
        self.assertIn("已绑定仓库：demo-repo", out)


class TestOneSessionOneTask(PinsCliTestCase):
    """一会话一任务闸门：黑盒验证 argparse 接线、拒绝文案和 --switch 行为。"""

    def test_start_rejects_second_task_in_same_session(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("start", parent, "--tool", "claude-code")

        result = self.run_pins("start", child, "--tool", "claude-code",
                               check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(parent, result.stderr)
        self.assertIn("--switch", result.stderr)
        # 拒绝发生在写入之前。
        self.assertIn("status: backlog", self.read_task_file(child))
        self.assertIn("session_id: cli-test-session", self.read_task_file(parent))

    def test_switch_moves_binding_to_the_new_task(self):
        parent = self.first_id(self.run_pins("backlog", "需求").stdout)
        child = self.first_id(self.run_pins("sub", parent, "子任务").stdout)
        self.run_pins("start", parent, "--tool", "claude-code")

        out = self.run_pins("start", child, "--tool", "claude-code",
                            "--switch").stdout
        self.assertIn("已解除 {} 的会话绑定".format(parent), out)
        child_file = self.read_task_file(child)
        parent_file = self.read_task_file(parent)
        self.assertIn("session_id: cli-test-session", child_file)
        self.assertNotIn("session_id:", parent_file)
        self.assertIn("status: doing", parent_file)
        self.assertIn("会话已切换到 {}".format(child), parent_file)

    def test_next_task_allowed_after_previous_done(self):
        first = self.first_id(self.run_pins("backlog", "第一张").stdout)
        second = self.first_id(self.run_pins("backlog", "第二张").stdout)
        self.run_pins("start", first, "--tool", "claude-code")
        self.run_pins("done", first)
        self.run_pins("start", second, "--tool", "claude-code")
        self.assertIn("status: doing", self.read_task_file(second))

    def test_restart_same_task_is_not_blocked_by_itself(self):
        tid = self.first_id(self.run_pins("backlog", "同一张卡").stdout)
        self.run_pins("start", tid, "--tool", "claude-code")
        out = self.run_pins("start", tid, "--tool", "claude-code").stdout
        self.assertIn("→ doing", out)


class TestLaunchCli(PinsCliTestCase):
    """``pins launch`` 的接线与拒绝路径；隔离任务库绝不借用 8787 主看板。"""

    def test_isolated_store_refuses_to_use_main_board(self):
        tid = self.first_id(self.run_pins("backlog", "新任务").stdout)
        self.run_pins("start", tid, "--tool", "claude-code",
                      "--worktree", self.tmp, "--branch", "main")
        # 另造一张带工作区、尚未执行的 backlog 作为启动目标。
        other = self.first_id(self.run_pins("backlog", "另一张").stdout)
        path = os.path.join(self.tmp, "tasks", other + ".md")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace("status: backlog",
                                  "status: backlog\nworktree: " + self.tmp, 1))
        result = self.run_pins("launch", other, "--tool", "codex-cli", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("主看板未运行", result.stderr)
        self.assertIn("隔离任务库", result.stderr)
        self.assertIn("status: backlog", self.read_task_file(other))
        # 调用方会话持有的 tid 被拒，且拒绝发生在看板探测之前。
        own = self.run_pins("launch", tid, check=False)
        self.assertIn("当前会话自己持有", own.stderr)

    def test_idea_cannot_launch(self):
        tid = self.first_id(self.run_pins("idea", "一个想法").stdout)
        result = self.run_pins("launch", tid, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("灵感", result.stderr)


if __name__ == "__main__":
    unittest.main()
