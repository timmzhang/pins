#!/usr/bin/env python3
"""一次性迁移：把任务正文里的活链接改写成新的阅读器 URL 规范。

旧：http://127.0.0.1:<port>/?doc=<资源 path>&name=<展示名>&task=<任务 id>
新：http://127.0.0.1:<port>/view<资源 path>?from=%2F%3Ftask%3D<任务 id>

只改写「作为可点击引用给出的地址」。用户原话、示例、模板和占位符属于当时的讨论
语境，改写等于篡改历史记录，因此由 KEEP 明确排除。脚本幂等：已是新格式的行不再匹配。

用法：
    python3 scripts/migrate-reader-urls.py --tasks-dir <目录> [--apply]
"""
import argparse
import os
import re
import sys
from urllib.parse import unquote, quote



# 历史讨论语境：这些行里的旧 URL 是「当时长什么样」的记录，不迁移。
KEEP = re.compile(r"用户输入：|当前的url是|你给的url是|参考链接")

OLD = re.compile(
    r"http://127\.0\.0\.1:(?P<port>\d+)/\?doc=(?P<doc>[^\s&]+)"
    r"(?:&name=[^\s&]*)?(?:&task=(?P<task>p-[0-9a-z]{4}))?")


def rewrite_resource(doc):
    """旧资源 path → 新 namespace。无法识别时返回空串，调用方保持原样。"""
    src = unquote(doc)
    if src.startswith("/repo-doc/"):
        return "/repo/" + src[len("/repo-doc/"):]
    if src.startswith("/assets/"):
        return src
    if src.startswith("/view-doc/"):
        return ""  # 临时 token 随 daemon 失效，历史链接本就打不开，不迁移
    return ""


def rewrite_line(line):
    if KEEP.search(line):
        return line

    def sub(match):
        resource = rewrite_resource(match.group("doc"))
        if not resource:
            return match.group(0)
        url = "http://127.0.0.1:{}/view{}".format(match.group("port"), resource)
        task = match.group("task")
        if task:
            url += "?from=" + quote("/?task=" + task, safe="")
        return url

    return OLD.sub(sub, line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks-dir", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    changed = 0
    for name in sorted(os.listdir(args.tasks_dir)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(args.tasks_dir, name)
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        out = [rewrite_line(line) for line in lines]
        if out == lines:
            continue
        changed += 1
        for before, after in zip(lines, out):
            if before != after:
                print("{}:\n  - {}\n  + {}".format(name, before.strip(), after.strip()))
        if args.apply:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(out))
    print("{} {} 个任务文件".format("将改写" if not args.apply else "已改写", changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
