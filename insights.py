"""只读洞察聚合。复用任务快照与对话解析，不维护派生文件或全局缓存。"""
import datetime as dt
import math
import re
import time
import os
import threading
from collections import Counter, defaultdict

TOOL_ALIASES = {"claude-code": "claude-cli", "claude-code-cli": "claude-cli",
                "claude-code-desktop": "claude-desktop", "traex": "trae-cli", "traecli": "trae-cli",
                "agy": "agy-cli", "antigravity": "agy-cli", "antigravity-cli": "agy-cli",
                "antigravity-desktop": "agy-desktop"}
ACTIVITY_EVENTS = {"start", "resume", "switch", "move", "done", "delivery", "milestone"}
# 事件首行：可选来源 + 类型 + 可选详情。done / archived 和旧版 start 本来就没有详情，
# 必须与带 ``·`` 的形式同样识别，否则真实存在的开工记录会被统计漏掉。
EVENT_HEAD_RE = re.compile(r"(?:[\w-]+:\s*|\[[^\]]+\]\s*)?([A-Za-z][A-Za-z0-9_-]*)(?:（[^）]*）)?(?:\s*·\s*(.*)|\s*$)", re.S)
LONG_TAIL_RATIO = 4
HIGH_REWORK_RATE = .2
HIGH_SWITCH_RATE = .2


def timestamp(value):
    """有 offset 的对话时间转本机时区；任务的无 offset 时间本来就是本地时间。"""
    try:
        value = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return value.astimezone().replace(tzinfo=None) if value.tzinfo else value
    except (ValueError, TypeError, OverflowError):
        return None


def tool_name(value):
    return TOOL_ALIASES.get(value, value) or "未记录"


def stats(values):
    values = sorted(v for v in values if v is not None and math.isfinite(v) and v >= 0)
    n = len(values)
    def percentile(q):
        if not n:
            return None
        pos = (n - 1) * q
        lo, hi = math.floor(pos), math.ceil(pos)
        return values[lo] + (values[hi] - values[lo]) * (pos - lo)
    return {"n": n, "mean": sum(values) / n if n else None, "p50": percentile(.5),
            "p90": percentile(.9) if n >= 5 else None,
            "p95": percentile(.95) if n >= 5 else None}


def elapsed(start, end):
    return (end - start).total_seconds() if start and end and end >= start else None


def events(source, body):
    result = []
    for line in (source.get_section(body, "进度日志") or "").splitlines():
        match = source._PROGRESS_HEAD_RE.match(line)
        if match:
            at = timestamp(match.group(1))
            if not at:
                continue
            head = match.group(2)
            match_kind = EVENT_HEAD_RE.match(head)
            result.append({"at": at, "kind": match_kind.group(1) if match_kind else "",
                           "text": (match_kind.group(2) or "") if match_kind else head,
                           "raw": head})
        elif result:
            result[-1]["text"] += "\n" + line
    return sorted(result, key=lambda e: e["at"])


def rounds(meta, history):
    """按时间顺序把开始与完成配成执行轮次，返回 [{"start", "done"}]。

    开始标记 = ``start`` 事件、进入 doing 的 ``move``、``started_at``；完成标记 = ``done``
    事件、``done_at``；看板打回待办与归档则中断当前轮（没有完成时间）。同一轮内的重复
    start（看板 move 后紧接会话绑定、重复绑定）不开新轮，与 cmd_start 保留 started_at 的
    契约一致；完成或中断之后再出现的开始才是新一轮。frontmatter 的精确时间只替换日志里
    同一分钟的那条记录，不与分钟精度的旧日志重复成两个标记。
    已完成轮次之后没有再开始就又完成（恢复会话续做后再次交付），视为同一轮的再次完成，
    与 done_at 刷新而 started_at 不变的字段契约一致。从未开始就完成的轮次保留 ``start=None``
    （迁移卡、父任务自动完成），不用其它时间伪造。
    """
    def minute(at):
        return at.replace(second=0, microsecond=0)
    starts = [e["at"] for e in history if e["kind"] == "start"
              or (e["kind"] == "move" and re.search(r"→\s*doing\b", e["text"]))]
    dones = [e["at"] for e in history if e["kind"] == "done"]
    breaks = [e["at"] for e in history if e["kind"] == "archived"
              or (e["kind"] == "backlog" and re.search(r"doing\s*→\s*backlog\b", e["text"]))]
    markers = [(at, "break") for at in breaks]
    for key, logged in (("started_at", starts), ("done_at", dones)):
        precise = timestamp(meta.get(key))
        if precise:
            logged = [at for at in logged if minute(at) != minute(precise)] + [precise]
        markers.extend((at, key) for at in logged)
    result, current = [], None
    # 同一时刻先完成/中断再开始：分钟精度的旧日志里“done 后立刻重开”远多于零分钟的轮次。
    for at, mark in sorted(markers, key=lambda m: (m[0], m[1] == "started_at")):
        if mark == "started_at":
            if current is None:
                current = {"start": at, "done": None}
            continue
        if mark == "break":
            if current is not None:
                result.append(current)
                current = None
            continue
        if current is None and result and result[-1]["start"]:
            result[-1]["done"] = at
            continue
        current = current or {"start": None, "done": None}
        current["done"] = at
        result.append(current)
        current = None
    if current:
        result.append(current)
    return result


def cycle_of(meta, history, done, parent=False):
    """完成卡的开始→完成耗时及其分类。

    ``start`` 是最早的开始证据（启动统计与每日存量用它）；``cycle`` 取最后一个同时有开始与
    完成的轮次；``issue`` 为 None 或 ``missing_start``（历史记录缺少开始时间）/
    ``parent_no_start``（父任务无独立执行记录）/ ``invalid_cycle``（仅有的开始晚于完成，
    字段错配）；``reopened`` 表示最后一次完成之后又开始却没有再次完成（重开后直接归档），
    耗时仍按已完成轮次计；``rework`` 表示出现过不止一轮开始。
    """
    laps = rounds(meta, history)
    starts = [r["start"] for r in laps if r["start"]]
    pairs = [r for r in laps if r["start"] and r["done"]]
    result = {"start": starts[0] if starts else None, "cycle": None, "issue": None,
              "reopened": False, "rework": len(starts) > 1}
    if done is None:
        return result
    if pairs:
        result["cycle"] = elapsed(pairs[-1]["start"], pairs[-1]["done"])
        result["reopened"] = laps[-1]["done"] is None
    elif starts:
        result["issue"] = "invalid_cycle"
    else:
        parent = parent or any(e["kind"] == "aggregate" or "子任务全部完成" in e["text"] for e in history)
        result["issue"] = "parent_no_start" if parent else "missing_start"
    return result


def records(source, repo="", now=None):
    all_tasks = source.load_all_tasks()
    lookup = {tid: meta for tid, (meta, _) in all_tasks.items()}
    parent_ids = {m.get("parent") for m, _ in all_tasks.values() if m.get("parent")}
    result = []
    for meta, body in all_tasks.values():
        # 已归档的灵感仍是 kind: idea，不应混入普通任务统计。
        if meta.get("status") == "idea" or meta.get("kind") == "idea":
            continue
        wt, branch, repo_url = source.resolve_wt_br(meta, lookup)
        repo_name = source.task_repo_name(repo_url, wt, branch) or "未分配"
        if repo and repo != repo_name:
            continue
        history = events(source, body)
        done = timestamp(meta.get("done_at")) if meta.get("status") in ("done", "archived") else None
        lap = cycle_of(meta, history, done, meta["id"] in parent_ids)
        start = lap["start"]
        created = timestamp(meta.get("created"))
        try:
            with open(source.chat_path(meta["id"]), encoding="utf-8") as fh:
                entries, chat_meta = source._parse_chat_lines(fh)
        except OSError:
            entries, chat_meta = [], {}
        # 在分轮前统一时区，避免不同 offset 字符串的字典序错配发言与回复。
        entries = [dict(entry, ts=at.isoformat()) for entry in entries
                   for at in [timestamp(entry.get("ts"))] if at and (now is None or at <= now)]
        # 只保留聚合所需消息字段，完整对话正文不进入响应。
        chats = []
        for turn in source.chat_turns(entries):
            say = turn["say"]
            replies = [e for e in turn["items"] if e.get("kind") == "reply"]
            at = timestamp((say or {}).get("ts"))
            last = timestamp(replies[-1].get("ts")) if replies else None
            if say and at:
                chats.append({"at": at, "tool": tool_name((replies[-1] if replies else say).get("tool")),
                              "duration": elapsed(at, last), "beats": turn["beats"], "legacy": False,
                              # 一轮可含多条发言（连发 / 中途追加），日历按每条发言的日期记活动
                              "says_at": [t for t in (timestamp(s.get("ts")) for s in turn["says"]) if t]})
        # 与 count_user_turns 一致：没有 say 的旧卡按进度日志里的用户输入计数。
        if not any(e.get("kind") == "say" for e in entries):
            for event in history:
                for _ in source._USER_INPUT_RE.findall("- " + event["at"].strftime("%Y-%m-%d %H:%M:%S") + " " + event["raw"]):
                    chats.append({"at": event["at"], "tool": tool_name(meta.get("owner_tool")),
                                  "duration": None, "beats": None, "legacy": True})
        commits = []
        seen = set()
        for entry in entries:
            commit = entry.get("commit")
            at = timestamp(entry.get("ts"))
            if entry.get("kind") == "reply" and isinstance(commit, str) and commit and at and commit not in seen:
                seen.add(commit)
                commits.append({"at": at, "hash": commit})
        result.append({"id": meta["id"], "title": meta.get("title", ""), "repo": repo_name,
                       "tool": tool_name(meta.get("owner_tool")), "priority": meta.get("priority") or "P1",
                       "parent": meta.get("parent") or "", "status": meta.get("status"),
                       "created": created, "start": start, "done": done,
                       "archived": timestamp(meta.get("archived_at")),
                       "cycle": lap["cycle"], "issue": lap["issue"], "reopened": lap["reopened"],
                       "lead": elapsed(created, done),
                       "wait": elapsed(created, start), "inferred": start is not None and not timestamp(meta.get("started_at")),
                       "events": history,
                       "chats": chats, "commits": commits, "has_chat": bool(entries),
                       "compacted": (bool(chat_meta.get("compacted") or chat_meta.get("incomplete"))
                                     if "compacted" in chat_meta or "incomplete" in chat_meta else None),
                       "rework": lap["rework"] or any(e["kind"] == "move" and re.search(r"done\s*→\s*doing\b", e["text"]) for e in history)})
    return result


def within(value, start, end):
    return value is not None and start <= value < end


def item(record):
    def stamp(value):
        return value.isoformat(sep=" ", timespec="minutes") if value else ""
    return {key: record[key] for key in ("id", "title", "repo", "tool", "status")} | {
        "cycle_h": record["cycle"] / 3600 if record["cycle"] is not None else None,
        "lead_h": record["lead"] / 3600 if record["lead"] is not None else None,
        "turns": len(record["chats"]), "created": stamp(record["created"]),
        "done": stamp(record["done"])}


def weekly(rows, start, end):
    selected = [r for r in rows if within(r["done"], start, end) or within(r["created"], start, end)
                or r["status"] == "doing"]
    groups = defaultdict(list)
    for r in selected:
        groups[r["repo"]].append(r)
    repos = []
    for key, group in groups.items():
        group.sort(key=lambda r: (r["done"] is not None, r["done"] or r["created"] or dt.datetime.min, r["id"]), reverse=True)
        repos.append({"k": key, "n": len(group), "done": sum(r["done"] is not None for r in group),
                      "items": [item(r) for r in group]})
    repos.sort(key=lambda g: (-g["n"], g["k"]))
    return {"start": start.date().isoformat(), "end": (end-dt.timedelta(microseconds=1)).date().isoformat(),
            "n": len(selected), "done": sum(r["done"] is not None for r in selected),
            "doing": sum(r["status"] == "doing" for r in selected),
            "sub": sum(bool(r["parent"]) for r in selected), "repos": repos}


def fmt_duration(value):
    if value is None:
        return "—"
    if value < 3600:
        return "{:.1f}分钟".format(value / 60)
    if value < 86400:
        return "{:.1f}小时".format(value / 3600)
    return "{:.1f}天".format(value / 86400)


def render_weekly_text(week):
    """与页面同一张按仓库分组的表；终端不输出 Markdown 标题或额外旧版区块。"""
    def clean(value):
        return str(value).replace("\n", " ").replace("\r", " ").replace("\t", " ")
    statuses = {"done": "完成", "doing": "进行中", "backlog": "待办", "archived": "归档"}
    lines = ["周报 {} ~ {}".format(week["start"], week["end"]),
             "共 {} 条 · 完成 {} 条 · 进行中 {} 条 · 子任务 {} 条".format(week["n"], week["done"], week["doing"], week["sub"])]
    for group in week["repos"]:
        lines.extend(["", "{} · {} 条".format(clean(group["k"]), group["n"]),
                      "任务 / 状态 / Agent / 创建 / 完成 / 开始→完成 / 轮次"])
        for r in group["items"]:
            lines.append(" / ".join(map(clean, [r["id"]+" "+r["title"], statuses.get(r["status"], r["status"]),
                r["tool"], r["created"] or "—", r["done"] or "—",
                fmt_duration(r["cycle_h"]*3600 if r["cycle_h"] is not None else None), r["turns"]])))
    if not week["n"]:
        lines.append("这段时间没有任务记录")
    return "\n".join(lines)+"\n"


def group_stats(rows, key, values):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].extend(values(r))
    return [dict(k=k, **stats(v)) for k, v in sorted(groups.items()) if any(x is not None for x in v)]


def collect(source, range_value="30", repo="", now=None, report_days=None):
    begun = time.perf_counter()
    if str(range_value) not in ("7", "30", "90", "all"):
        raise ValueError("range 只支持 7、30、90、all")
    if report_days is not None and (not isinstance(report_days, int) or report_days < 1):
        raise ValueError("回看天数必须是正整数")
    now = now or dt.datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = now + dt.timedelta(microseconds=1)
    rows = records(source, repo, now)
    week = weekly(rows, today-dt.timedelta(days=6), end)
    report = weekly(rows, today-dt.timedelta(days=report_days-1), end) if report_days is not None else week
    if str(range_value) == "all":
        dates = [x for r in rows for x in (r["created"], r["start"], r["done"]) if x and x <= now]
        dates.extend(e["at"] for r in rows for e in r["events"] if e["kind"] in ACTIVITY_EVENTS and e["at"] <= now)
        dates.extend(c["at"] for r in rows for c in r["chats"] if c["at"] <= now)
        start = min(dates, default=today).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = today-dt.timedelta(days=int(range_value)-1)
    completed = [r for r in rows if within(r["done"], start, end)]
    started = [r for r in rows if within(r["start"], start, end)]
    daily = []
    day = start
    while day <= today:
        next_day = day+dt.timedelta(days=1)
        # 每日 24:00 的快照；今天用当前时刻，不能把尚未发生的结束算进来。
        boundary = min(next_day, end)
        snapshot = min(next_day, now)
        doing = 0
        for r in rows:
            stop = r["done"] or (r["archived"] if r["status"] == "archived" else None)
            if r["start"] and (stop or r["status"] == "doing"):
                doing += r["start"] <= snapshot and (stop is None or stop > snapshot)
        daily.append({"date": day.date().isoformat(), "doing": doing,
                      "done": sum(within(r["done"], day, boundary) for r in completed)})
        day = next_day
    repo_counts = defaultdict(lambda: {"doing": 0, "done": 0})
    for r in rows:
        if r["status"] == "doing":
            repo_counts[r["repo"]]["doing"] += 1
        if within(r["done"], start, end):
            repo_counts[r["repo"]]["done"] += 1
    repos = [dict(k=k, **v) for k, v in repo_counts.items()]
    repos.sort(key=lambda r: (-r["done"]-r["doing"], r["k"]))
    active_days = defaultdict(set)
    for r in rows:
        activity = [e["at"] for e in r["events"] if e["kind"] in ACTIVITY_EVENTS]
        # 日历严格只取 sidecar say；旧日志回退仅用于轮次数量。
        activity.extend(at for c in r["chats"] if not c["legacy"] for at in c["says_at"])
        for at in activity:
            if within(at, start, end):
                active_days[at.date().isoformat()].add(r["id"])
    count = {"doing_now": sum(r["status"] == "doing" for r in rows), "done_n": len(completed),
             "daily": daily, "repos": repos,
             "calendar": [{"date": d["date"], "n": len(active_days[d["date"]])} for d in daily]}
    def hours(r, key):
        return r[key]/3600 if r[key] is not None else None
    def trend(key):
        result = []
        for d in daily:
            day = dt.datetime.fromisoformat(d["date"])
            sample = [hours(r, key) for r in rows if within(r["done"], day-dt.timedelta(days=6), min(day+dt.timedelta(days=1), end))]
            result.append(dict(date=d["date"], **stats(sample)))
        return result
    def sums(key):
        totals = defaultdict(float)
        for r in completed:
            if r["cycle"] is not None:
                totals[r[key]] += hours(r, "cycle")
        return [dict(k=k, h=h) for k, h in sorted(totals.items(), key=lambda p: (-p[1], p[0]))]
    def medians(key):
        result = group_stats(completed, key, lambda r: [hours(r, "cycle")])
        return sorted(result, key=lambda r: (r["p50"], r["k"]))
    rework_n = sum(r["rework"] for r in completed)
    dur = {"lead": stats(hours(r, "lead") for r in completed), "cycle": stats(hours(r, "cycle") for r in completed),
           "lead_trend": trend("lead"), "cycle_trend": trend("cycle"),
           "rework_n": rework_n, "rework_rate": rework_n/len(completed) if completed else None,
           "pie_repo": sums("repo"), "pie_tool": sums("tool"), "by_repo": medians("repo"), "by_tool": medians("tool"),
           "no_start_n": sum(r["start"] is None for r in completed), "inferred_n": sum(r["inferred"] for r in completed),
           "invalid_cycle_n": sum(r["issue"] == "invalid_cycle" for r in completed),
           "reopened_n": sum(r["reopened"] for r in completed),
           # 排除样本按原因分列；reopened 只是说明口径（仍计入耗时），不是排除。
           "issues": [dict(id=r["id"], title=r["title"], kind=r["issue"] or "reopened")
                      for r in completed if r["issue"] or r["reopened"]],
           "top": [item(r) for r in sorted((r for r in completed if r["cycle"] is not None), key=lambda r: (-r["cycle"], r["id"]))[:10]]}
    by_tool = {}
    for r in started:
        g = by_tool.setdefault(r["tool"], {"n": 0, "resume": 0, "switch": 0})
        g["n"] += 1
        for kind in ("resume", "switch"):
            g[kind] += any(e["kind"] == kind and e["at"] <= now for e in r["events"])
    agent_daily = {d["date"]: Counter() for d in daily}
    for r in started:
        agent_daily[r["start"].date().isoformat()][r["tool"]] += 1
    agent = {"pie": sorted([dict(k=k, n=v["n"]) for k, v in by_tool.items()], key=lambda r: (-r["n"], r["k"])),
             "daily": [dict(date=k, **v) for k, v in agent_daily.items()], "started_n": len(started), "by_tool": by_tool}
    for kind in ("resume", "switch"):
        n = sum(g[kind] for g in by_tool.values())
        agent[kind+"_n"] = n
        agent[kind+"_rate"] = n/len(started) if started else None
    chatted = [r for r in completed if r["chats"]]
    # 任务轮次以完成日筛选、计全任务 say；每轮耗时以 say 的事件时间筛选。
    def turn_durations(r):
        return [c["duration"] for c in r["chats"] if within(c["at"], start, end) and c["duration"] is not None]
    turns = {"all": stats(len(r["chats"]) for r in chatted),
             "by_repo": group_stats(chatted, "repo", lambda r: [len(r["chats"])]),
             "by_tool": group_stats(chatted, "tool", lambda r: [len(r["chats"])]),
             "top": [item(r) for r in sorted(chatted, key=lambda r: (-len(r["chats"]), r["id"]))[:10]],
             "dur_all": stats(v for r in rows for v in turn_durations(r)),
             "dur_by_repo": group_stats(rows, "repo", turn_durations),
             "dur_by_tool": group_stats(rows, "tool", turn_durations),
             "legacy_n": sum(any(c["legacy"] for c in r["chats"]) for r in chatted)}
    count["insight"] = "当前进行中 {} 条，范围内完成 {} 条；{} 个仓库有进行中或完成任务。".format(count["doing_now"], count["done_n"], len(repos))
    cycle = dur["cycle"]
    tail = cycle["p90"] is not None and cycle["p50"] and cycle["p90"] >= cycle["p50"]*LONG_TAIL_RATIO
    dur["insight"] = ("耗时呈明显长尾，建议结合 P50 与 P90 判断交付节奏。" if tail else "完成任务的开始→完成 P50 为 {}。".format(fmt_duration(cycle["p50"]*3600 if cycle["p50"] is not None else None))) if cycle["n"] else "这段时间没有有效的完成耗时记录。"
    if dur["rework_rate"] is not None and dur["rework_rate"] >= HIGH_REWORK_RATE:
        dur["insight"] += " 返工率达到 {:.0%}，可关注重复推进的任务。".format(dur["rework_rate"])
    leader = agent["pie"][0] if agent["pie"] else None
    agent["insight"] = ("{} 承接了 {:.0%} 的启动任务（{} 条）。".format(leader["k"], leader["n"]/len(started), leader["n"]) if leader else "这段时间没有启动记录。")
    if agent["switch_rate"] is not None and agent["switch_rate"] >= HIGH_SWITCH_RATE:
        agent["insight"] += " 切换率达到 {:.0%}，可结合任务对话检查切换原因。".format(agent["switch_rate"])
    turns["insight"] = ("{} 条完成任务有对话，交互轮次 P50 为 {:g}；每轮耗时 P50 为 {}。".format(turns["all"]["n"], turns["all"]["p50"], fmt_duration(turns["dur_all"]["p50"])) if chatted else "这段时间没有带对话的完成任务。")
    week["insight"] = "最近 7 天创建或完成及当前进行中共 {} 条任务，{} 条已完成，{} 条进行中。".format(week["n"], week["done"], week["doing"])
    return {"range": {"value": str(range_value), "start": start.date().isoformat(), "end": today.date().isoformat(), "unit": "day"},
            "repo": repo, "count": count, "dur": dur, "agent": agent, "turns": turns, "weekly": week,
            "report_text": render_weekly_text(report),
            "totals": {"tasks": len(rows), "chats": sum(r["has_chat"] for r in rows), "done": len(completed), "started": len(started)},
            "elapsed_ms": round((time.perf_counter()-begun)*1000, 1)}


class Cache:
    """daemon 私有、有界内存缓存；任务版本与 sidecar 文件指纹共同失效，不落盘。"""
    def __init__(self):
        self.lock = threading.Lock()
        self.generation = None
        self.results = {}

    def collect(self, source, version, range_value="30", repo="", now=None):
        now = now or dt.datetime.now()
        # say/reply 可独立于任务文件更新；只用 tasks_version 会漏掉这些更新。
        chat_dir = os.path.dirname(source.chat_path("p-probe"))
        try:
            with os.scandir(chat_dir) as files:
                fingerprint = tuple(sorted((f.name, st.st_mtime_ns, st.st_size) for f in files
                                           if f.name.endswith(".jsonl") for st in [f.stat()]))
        except FileNotFoundError:
            fingerprint = ()
        generation = (source.PINS_DIR, version, fingerprint, now.replace(second=0, microsecond=0))
        with self.lock:
            if generation != self.generation:
                self.results.clear()
                self.generation = generation
            key = (str(range_value), repo)
            if key not in self.results:
                value = collect(source, range_value, repo, now)
                if len(self.results) >= 16:
                    self.results.pop(next(iter(self.results)))
                self.results[key] = value
            return dict(self.results[key], tasks_version=version)
