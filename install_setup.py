"""Explicit user setup for the user Skill."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


MARKER = ".pins-install.json"


def receipt_path(home):
    return Path(home) / ".local/state/pins-installer/install.json"


def manages_runtime_hooks(home, source):
    """A script-managed checkout only installs global hooks on explicit opt-in."""
    try:
        record = json.loads(receipt_path(home).read_text())
    except FileNotFoundError:
        return False
    return record.get("source") == os.path.realpath(source)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def paths(home, env, overrides):
    home = Path(home).resolve()
    shared = home / ".agents/skills/pins"
    roots = {
        "claude": Path(env.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "skills",
        "codex": Path(env.get("CODEX_HOME") or home / ".codex") / "skills",
    }
    for tool, value in overrides.items():
        if value:
            roots[tool] = Path(value).expanduser()
    # Normalize macOS /var -> /private/var, without resolving a Skill entry.
    return shared, {tool: root.resolve() / "pins" for tool, root in roots.items()}


def _parents_safe(path):
    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError("父目录是符号链接，保留现场，请确认实际扫描目录：" + str(parent))
        if parent.exists() and not parent.is_dir():
            raise ValueError("父路径不是目录：" + str(parent))


def _snapshot(path):
    if path.is_symlink():
        return ("link", os.readlink(path))
    if path.is_file():
        return ("file", path.read_bytes())
    if path.exists():
        return ("directory",)
    return ("missing",)


def plan(home, source, env, overrides):
    shared, links = paths(home, env, overrides)
    data = Path(source).read_bytes()
    if not data.startswith(b"---\n") or b"name: pins" not in data:
        raise ValueError("包内用户 Skill 无效")
    conflicts = []
    action = "create"
    snapshots = {}
    for path in [shared, *links.values()]:
        try:
            _parents_safe(path)
        except ValueError as exc:
            conflicts.append(str(exc))
        snapshots[path] = _snapshot(path)
    if shared.is_symlink() or (shared.exists() and not shared.is_dir()):
        conflicts.append("共享实体已有其它来源：" + str(shared))
    elif shared.exists():
        try:
            files = {p.name for p in shared.iterdir()}
            if files != {"SKILL.md", MARKER}:
                raise ValueError("非本安装器管理的目录")
            skill, marker = shared / "SKILL.md", shared / MARKER
            if skill.is_symlink() or marker.is_symlink():
                raise ValueError("实体内存在符号链接")
            current = skill.read_bytes()
            saved = json.loads(marker.read_text())
            if saved != {"owner": "pins-release-setup-v1", "sha256": digest(current)}:
                raise ValueError("实体或安装记录已修改")
            action = "keep" if current == data else "update"
            snapshots[skill] = _snapshot(skill)
            snapshots[marker] = _snapshot(marker)
        except (OSError, ValueError) as exc:
            conflicts.append("保留已有共享实体 {}：{}".format(shared, exc))
    for tool, path in links.items():
        if path == shared:
            continue  # Current Codex can scan the shared directory directly.
        if shared in path.parents or path in shared.parents:
            conflicts.append("Skill 入口不能嵌套在共享实体内或包含共享实体：" + str(path))
        if path.is_symlink():
            target = Path(os.path.abspath(path.parent / os.readlink(path)))
            if target != shared:
                conflicts.append("{} 已指向其它来源：{} -> {}".format(tool, path, os.readlink(path)))
        elif path.exists():
            conflicts.append("{} 入口已是文件或真实目录：{}".format(tool, path))
    return dict(shared=shared, links=links, data=data, action=action,
                snapshots=snapshots, conflicts=conflicts)


def verify(result):
    shared = result["shared"]
    if shared.is_symlink() or not shared.is_dir():
        raise ValueError("共享 Skill 实体验证失败：" + str(shared))
    for tool, path in result["links"].items():
        if path != shared and (not path.is_symlink() or path.resolve() != shared.resolve()):
            raise ValueError("Skill 链接验证失败：" + tool)
        if (path / "SKILL.md").read_bytes() != result["data"]:
            raise ValueError("Skill 内容验证失败：" + tool)


def apply(result):
    if result["conflicts"]:
        raise ValueError("存在冲突，未写入任何接入配置")
    for path, before in result["snapshots"].items():
        _parents_safe(path)
        if _snapshot(path) != before:
            raise ValueError("检查后路径已变化，未继续安装：" + str(path))
    shared = result["shared"]
    created_links = []
    original = None
    created_shared = False
    try:
        if result["action"] == "create":
            shared.parent.mkdir(parents=True, exist_ok=True)
            shared.mkdir()  # Exclusive: never replace an existing directory.
            created_shared = True
        elif result["action"] == "update":
            original = ((shared / "SKILL.md").read_bytes(), (shared / MARKER).read_bytes())
        if result["action"] != "keep":
            _atomic_write(shared / "SKILL.md", result["data"])
            record = {"owner": "pins-release-setup-v1", "sha256": digest(result["data"])}
            _atomic_write(shared / MARKER, (json.dumps(record) + "\n").encode())
        for path in dict.fromkeys(result["links"].values()):
            if path != shared and not path.is_symlink():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(shared)
                created_links.append(path)
        verify(result)
    except Exception:
        for path in created_links:
            if path.is_symlink() and os.readlink(path) == str(shared):
                path.unlink()
        if created_shared:
            for name in ("SKILL.md", MARKER):
                (shared / name).unlink(missing_ok=True)
            shared.rmdir()
        elif original:
            _atomic_write(shared / "SKILL.md", original[0])
            _atomic_write(shared / MARKER, original[1])
        raise


def _atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".pins-setup-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def run(pins, args):
    source = pins._resource_path("skills", "pins", "SKILL.md")
    result = plan(pins.HOME, source, os.environ, {
        tool: getattr(args, tool + "_skills_dir", None)
        for tool in ("claude", "codex")})
    print("共享实体：{}（{}）".format(result["shared"], result["action"]))
    for tool, path in result["links"].items():
        print("{}：{} -> {}".format(tool, path, result["shared"]))
    print("Codex 同时可直接扫描 ~/.agents/skills；可用 --codex-skills-dir 指定实际目录。")
    for tool, key in (("Claude Code", "claude-code-cli"), ("Codex", "codex-cli"),
                      ("TRAE CLI", "trae-cli"), ("Antigravity CLI", "agy-cli")):
        found, _ = pins.probe_agent_cli(key)
        print("{}：{}".format(tool, found or "未在 PATH 发现，请先安装并登录"))
    print("TRAE CLI 与 Antigravity CLI 可通过 ~/.agents/skills 发现共享 Skill；请在 CLI 中核对实际加载。")
    hook_commands = None
    if args.claude_hooks:
        if os.environ.get("PINS_SKIP_CLAUDE_HOOK_INSTALL") == "1":
            raise ValueError("PINS_SKIP_CLAUDE_HOOK_INSTALL=1，未执行接入；请移除该设置后重试。")
        hook_commands = {
            "SessionStart": ("_claude-session-env-hook", pins._claude_session_env_hook_command()),
            "UserPromptSubmit": ("_claude-title-hook", pins._claude_global_title_hook_command()),
            "Stop": ("_claude-stop-hook", pins._claude_stop_hook_command()),
        }
        settings_path = Path(pins.CLAUDE_SETTINGS_PATH)
        _parents_safe(settings_path)
        if settings_path.is_symlink():
            result["conflicts"].append("Claude settings 是符号链接，保留现场：" + str(settings_path))
        before = _snapshot(settings_path)
        settings = json.loads(before[1]) if before[0] == "file" else {}
        if not isinstance(settings, dict) or not isinstance(settings.get("hooks", {}), dict):
            raise ValueError("Claude settings/hooks 不是对象，未修改")
        for event, (marker, command) in hook_commands.items():
            entries = settings.get("hooks", {}).get(event, [])
            if not isinstance(entries, list):
                raise ValueError("Claude hook 配置不是数组：" + event)
            for entry in entries:
                for hook in entry.get("hooks", []) if isinstance(entry, dict) else []:
                    current = hook.get("command", "") if isinstance(hook, dict) else ""
                    if isinstance(current, str) and marker in current and current != command:
                        result["conflicts"].append("Claude {} 已有其它来源的 Pins hook：{}".format(event, current))
            print("Claude {}：{}".format(event, command))
        if before[0] not in ("file", "missing"):
            result["conflicts"].append("Claude settings 不是普通文件：" + str(settings_path))
    if result["conflicts"]:
        for conflict in result["conflicts"]:
            print("冲突：" + conflict)
        raise ValueError("保留所有现有入口与配置；请确认并处理上述冲突后重试。")
    if not args.apply:
        print("仅检查，未写入。确认后运行 pins setup --apply，Claude hooks 另加 --claude-hooks。")
        return
    if hook_commands and _snapshot(settings_path) != before:
        raise ValueError("Claude settings 已变化，未安装")
    apply(result)
    if hook_commands:
        # The existing writer preserves unrelated settings/hooks and writes atomically.
        ok, error = pins._ensure_claude_global_title_hook(str(settings_path))
        if not ok:
            raise ValueError("Skill 已安装；Claude hooks 未完成：" + error)
    verify(result)
    print("Skill 实体、各入口链接与 SKILL.md 内容已逐项核验。请在各 Agent 中重新加载并确认。")
