"""Install and remove the integrations belonging to one Pins checkout."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import shlex
import stat
import subprocess
import sys
import tempfile

import install_setup as skill
import pins


ROOT = Path(__file__).resolve().parent
HOME = Path.home().resolve()
BIN = HOME / ".local/bin/pins"
RECEIPT = skill.receipt_path(HOME)
STATE = RECEIPT.parent
PATH_BLOCK = '\n# Pins installer\nexport PATH="$HOME/.local/bin:$PATH"\n# End Pins installer\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_file(path):
    skill._parents_safe(path)
    require(not path.is_symlink() and (not path.exists() or path.is_file()),
            f"保留非常规文件：{path}")
    return path.read_bytes() if path.exists() else b""


def save(path, data):
    if path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
    else:
        mode = 0o600
    path.parent.mkdir(parents=True, exist_ok=True)
    skill._atomic_write(path, data)
    path.chmod(mode)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def shell_profile():
    shell = Path(os.environ.get("SHELL", "/bin/zsh")).name
    if shell == "bash":
        for name in (".bash_profile", ".bash_login", ".profile"):
            if (HOME / name).exists():
                return HOME / name
        return HOME / ".bash_profile"
    require(shell == "zsh", f"请先将 {BIN.parent} 加入 {shell} 的 PATH")
    return Path(os.environ.get("ZDOTDIR") or HOME) / ".zshenv"


def hook_plan(settings, owned):
    hooks = settings.get("hooks", {})
    require(isinstance(hooks, dict), "Claude hooks 格式无效")
    additions = {}
    for event, args in {
        "SessionStart": ("_claude-session-env-hook",),
        "UserPromptSubmit": ("_claude-title-hook", "--auto"),
        "Stop": ("_claude-stop-hook",),
    }.items():
        marker = args[0]
        command = shlex.join(pins._runtime_command(*args, script=str(ROOT / "pins.py")))
        entries = hooks.get(event, [])
        require(isinstance(entries, list), f"Claude {event} 格式无效")
        item = {"type": "command", "command": command, "timeout": 5}
        matching = [h for group in entries if isinstance(group, dict)
                    for h in group.get("hooks", []) if isinstance(h, dict)
                    and marker in str(h.get("command", ""))]
        if matching:
            require(all(h == item for h in matching), f"保留已有的 Claude {event} 配置")
        else:
            owned[event] = item
            additions[event] = {"matcher": "", "hooks": [item]}
    return additions


def write_settings(path, before, settings):
    require(read_file(path) == before, f"配置已发生变化：{path}")
    if before:
        with tempfile.NamedTemporaryFile(dir=STATE, prefix="claude-settings-", suffix=".bak",
                                         delete=False) as backup:
            backup.write(before)
    if settings is None:
        path.unlink()
    else:
        save(path, json_bytes(settings))


def remove_owned(record, check_only=False):
    # Retain the receipt on any conflict, so a subsequent run can finish.
    if record.get("hooks"):
        path = Path(record["settings"])
        before = read_file(path)
        if before:
            settings = json.loads(before)
            hooks = settings.get("hooks", {})
            changed = False
            for event, item in record["hooks"].items():
                groups = hooks.get(event, [])
                matches = [h for g in groups if isinstance(g, dict)
                           for h in g.get("hooks", []) if isinstance(h, dict)
                           and h.get("command") == item["command"]]
                require(not matches or matches == [item], f"保留已修改的 Claude {event} 配置")
                for group in list(groups):
                    if not isinstance(group, dict) or item not in group.get("hooks", []):
                        continue
                    require(group.get("matcher", "") == "", f"保留已修改的 Claude {event}")
                    group["hooks"].remove(item)
                    changed = True
                    if not group["hooks"] and set(group) <= {"matcher", "hooks"}:
                        groups.remove(group)
                    break
                if event in hooks and not groups:
                    del hooks[event]
            if changed and not check_only:
                if record.get("new_settings") and settings == {"hooks": {}}:
                    settings = None
                write_settings(path, before, settings)

    if record.get("profile"):
        path = Path(record["profile"])
        before = read_file(path)
        block = PATH_BLOCK.encode()
        if block in before and not check_only:
            after = before.replace(block, b"", 1)
            if not after and record.get("new_profile"):
                path.unlink()
            else:
                save(path, after)
        elif block not in before and b"# Pins installer" in before:
            raise ValueError(f"保留已修改的 PATH 配置：{path}")

    for name, target in record["links"].items():
        path = Path(name)
        skill._parents_safe(path)
        if path.is_symlink():
            require(path.resolve() == Path(target), f"保留已更换目标的入口：{path}")
            if not check_only:
                path.unlink()
        else:
            require(not path.exists(), f"保留已替换的入口：{path}")

    if record.get("shared"):
        shared = Path(record["shared"])
        skill._parents_safe(shared)
        require(not shared.is_symlink(), f"保留已替换的目录：{shared}")
        if shared.exists():
            expected = {"owner": "pins-release-setup-v1", "sha256": record["digest"]}
            require({p.name for p in shared.iterdir()} <= {"SKILL.md", skill.MARKER},
                    f"保留含额外文件的目录：{shared}")
            marker, content = shared / skill.MARKER, shared / "SKILL.md"
            if marker.exists() or marker.is_symlink():
                require(json.loads(read_file(marker)) == expected, f"保留已修改的 {marker}")
            if content.exists() or content.is_symlink():
                require(skill.digest(read_file(content)) == expected["sha256"],
                        f"保留已修改的 {content}")
            if not check_only:
                content.unlink(missing_ok=True)
                marker.unlink(missing_ok=True)
                shared.rmdir()


def install(record, use_hooks):
    target = ROOT / "pins.py"
    skill._parents_safe(BIN)
    existing = shutil.which("pins")
    require(not existing or Path(existing).resolve() == target, f"已有其他 pins 命令：{existing}")
    require(not os.path.lexists(BIN) or (BIN.is_symlink() and BIN.resolve() == target),
            f"保留已有命令：{BIN}")
    result = skill.plan(HOME, ROOT / "skills/pins/SKILL.md", os.environ, {})
    require(not result["conflicts"], "\n".join(result["conflicts"]))
    shared = result["shared"]
    require(result["action"] != "update" or record.get("shared") == str(shared),
            f"共享 Skill 来源未确认：{shared}")
    if record.get("shared") and (shared / "SKILL.md").exists():
        require(skill.digest((shared / "SKILL.md").read_bytes()) in
                (record["digest"], record.get("previous_digest")),
                f"共享 Skill 自上次安装后已变更：{shared}")
    if result["action"] == "create" or record.get("shared"):
        if result["action"] == "update":
            record["previous_digest"] = skill.digest(read_file(shared / "SKILL.md"))
        record.update(shared=str(shared), digest=skill.digest(result["data"]))
    for link in result["links"].values():
        if link != shared and not os.path.lexists(link):
            record["links"][str(link)] = str(shared)
    if not BIN.is_symlink():
        record["links"][str(BIN)] = str(target)

    profile = None
    if str(BIN.parent) not in os.get_exec_path():
        profile = shell_profile()
        require(record.get("profile", str(profile)) == str(profile),
                "Shell 配置目录已改变，请先核对原安装记录")
        before_profile = read_file(profile)
        if PATH_BLOCK.encode() in before_profile:
            profile = None
        else:
            require(b"# Pins installer" not in before_profile, f"保留已修改的 PATH 配置：{profile}")
            record.update(profile=str(profile), new_profile=not profile.exists())

    additions = {}
    if use_hooks:
        require(os.environ.get("PINS_SKIP_CLAUDE_HOOK_INSTALL") != "1", "Claude hooks 已禁用")
        path = Path(pins.CLAUDE_SETTINGS_PATH).absolute()
        require(record.get("settings", str(path)) == str(path), "Claude 配置目录已变更")
        before = read_file(path)
        settings = json.loads(before or b"{}")
        require(isinstance(settings, dict), "Claude 配置格式无效")
        record.setdefault("new_settings", not path.exists())
        record["settings"] = str(path)
        additions = hook_plan(settings, record.setdefault("hooks", {}))

    old = read_file(RECEIPT)
    save(RECEIPT, json_bytes(record))
    try:
        skill.apply(result)
        if not BIN.is_symlink():
            BIN.parent.mkdir(parents=True, exist_ok=True)
            BIN.symlink_to(target)
        if profile:
            require(read_file(profile) == before_profile, f"配置已发生变化：{profile}")
            save(profile, before_profile + PATH_BLOCK.encode())
        if additions:
            hooks = settings.setdefault("hooks", {})
            for event, group in additions.items():
                hooks.setdefault(event, []).append(group)
            write_settings(path, before, settings)
        subprocess.run([str(BIN), "--version"], check=True)
    except Exception:
        previous = json.loads(old) if old else {}
        added = dict(record)
        added["links"] = {p: target for p, target in record["links"].items()
                          if p not in previous.get("links", {})}
        added["hooks"] = {k: v for k, v in record.get("hooks", {}).items()
                          if k not in previous.get("hooks", {})}
        for key in ("shared", "profile"):
            if previous.get(key):
                added.pop(key, None)
        remove_owned(added)
        if result["action"] == "update" and read_file(shared / "SKILL.md") == result["data"]:
            for path in (shared / "SKILL.md", shared / skill.MARKER):
                save(path, result["snapshots"][path][1])
        if old:
            save(RECEIPT, old)
        else:
            RECEIPT.unlink()
        raise
    if record.pop("previous_digest", None):
        save(RECEIPT, json_bytes(record))
    print("安装完成。打开新终端，运行 pins ui。")


def report_unrecorded():
    shared, links = skill.paths(HOME, os.environ, {})
    paths = [BIN, shared, *links.values(), Path(pins.CLAUDE_SETTINGS_PATH)]
    print("没有本安装器的安装记录。源码、用户数据及原有配置已保留。")
    for path in dict.fromkeys(paths):
        if os.path.lexists(path):
            print("保留：" + str(path))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("--claude-hooks", action="store_true")
    args = parser.parse_args()
    skill._parents_safe(STATE / "lock")
    if args.action == "uninstall" and not STATE.exists():
        report_unrecorded()
        return
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(STATE / "lock", os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR, 0o600), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = read_file(RECEIPT)
        if data:
            record = json.loads(data)
            require(record["source"] == str(ROOT), "已有另一份源码的安装记录：" + record["source"])
        else:
            record = {"source": str(ROOT), "links": {}}
        if args.action == "install":
            install(record, args.claude_hooks)
        elif data:
            remove_owned(record, check_only=True)
            remove_owned(record)
            RECEIPT.unlink()
            print("已卸载受管入口。源码和用户数据已保留。")
        else:
            report_unrecorded()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
