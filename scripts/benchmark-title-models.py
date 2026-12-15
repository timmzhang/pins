#!/usr/bin/env python3
"""用无敏感内容的固定样本评测 Claude/Codex 生成任务标题的端到端耗时。"""

import argparse
import json
import shutil
import subprocess
import sys
import time


SYSTEM_PROMPT = (
    "你是任务标题生成器。只输出一个中文标题，不解释。标题不超过15个汉字，"
    "优先用动词开头，概括要完成的工作；不要输出URL、路径或句末标点。"
)

SAMPLES = (
    {
        "id": "paste_text",
        "context": "任务描述：\n把看板中新建待办的 AI 标题生成改成异步，创建完成后仍可安全回填。",
    },
    {
        "id": "paste_document",
        "context": "文档名：\n- Q3-roadmap.md\n- performance-notes.pdf\n\n当前候选标题：\nQ3 roadmap 等 2 份文档",
    },
    {
        "id": "idea",
        "context": "任务描述：\n关闭创建表单后标题生成会丢失，希望后台继续并且不覆盖手动修改。",
    },
)

CLAUDE_CONFIGS = (
    {"id": "haiku-standard", "model": "haiku", "fast": False},
    {"id": "sonnet-standard", "model": "sonnet", "fast": False},
    {"id": "active-opus-standard", "model": "opus[1m]", "fast": False},
    {"id": "active-opus-fast", "model": "opus[1m]", "fast": True},
)

CODEX_CONFIGS = (
    {"id": "codex-active-high-fast", "model": "gpt-5-codex", "effort": "high"},
    {"id": "codex-active-low-fast", "model": "gpt-5-codex", "effort": "low"},
)


def title_valid(title):
    title = (title or "").strip()
    return bool(title) and "\n" not in title and len(title) <= 15 \
        and title[-1] not in "。，、！？!?.,:：;；"


def canonical_models(payload):
    usage = payload.get("modelUsage")
    if not isinstance(usage, dict):
        return []
    models = []
    for alias, detail in usage.items():
        model = detail.get("canonicalModel") if isinstance(detail, dict) else ""
        model = model or alias
        if model not in models:
            models.append(model)
    return models


def run_claude(executable, config, sample, timeout):
    command = [
        executable, "-p", "--safe-mode", "--no-session-persistence",
        "--output-format", "json", "--model", config["model"],
        "--effort", "low", "--tools", "", "--max-budget-usd", "0.05",
        "--system-prompt", SYSTEM_PROMPT,
    ]
    if config["fast"]:
        command.extend(["--settings", '{"fastMode":true}'])
    command.append(sample["context"])
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False)
        wall_ms = round((time.monotonic() - started) * 1000)
    except subprocess.TimeoutExpired:
        return {
            "provider": "claude", "config": config["id"], "sample": sample["id"],
            "outcome": "timeout", "wall_ms": round((time.monotonic() - started) * 1000),
        }
    try:
        payload = json.loads(completed.stdout.decode("utf-8", "replace"))
    except (TypeError, ValueError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
    title_lines = str(payload.get("result") or "").splitlines()
    title = title_lines[0].strip() if title_lines else ""
    outcome = "success" if completed.returncode == 0 and title else "error"
    return {
        "provider": "claude", "config": config["id"], "sample": sample["id"],
        "outcome": outcome, "title": title, "valid": title_valid(title),
        "wall_ms": wall_ms, "request_ms": payload.get("time_to_request_ms"),
        "ttft_ms": payload.get("ttft_ms"),
        "stream_ttft_ms": payload.get("ttft_stream_ms"),
        "claude_ms": payload.get("duration_ms"),
        "api_ms": payload.get("duration_api_ms"),
        "queue": payload.get("queued_turn_count"),
        "tier": usage.get("service_tier"), "speed": usage.get("speed"),
        "fast": payload.get("fast_mode_state"),
        "fast_reason": payload.get("fast_mode_state_reason"),
        "models": canonical_models(payload), "returncode": completed.returncode,
    }


def run_codex(executable, config, sample, timeout):
    prompt = SYSTEM_PROMPT + "\n\n" + sample["context"]
    command = [
        executable, "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
        "--skip-git-repo-check", "--sandbox", "read-only", "--json",
        "--model", config["model"],
        "-c", 'service_tier="fast"',
        "-c", 'model_reasoning_effort="{}"'.format(config["effort"]), prompt,
    ]
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False)
        wall_ms = round((time.monotonic() - started) * 1000)
    except subprocess.TimeoutExpired:
        return {
            "provider": "codex", "config": config["id"], "sample": sample["id"],
            "outcome": "timeout", "wall_ms": round((time.monotonic() - started) * 1000),
        }
    title, usage, error = "", {}, ""
    for raw in completed.stdout.decode("utf-8", "replace").splitlines():
        try:
            event = json.loads(raw)
        except ValueError:
            continue
        if event.get("type") == "item.completed":
            item = event.get("item") or {}
            if item.get("type") == "agent_message":
                title = str(item.get("text") or "").splitlines()[0].strip()
        elif event.get("type") == "turn.completed":
            usage = event.get("usage") or {}
        elif event.get("type") in ("turn.failed", "error"):
            error = event.get("message") or str(event.get("error") or "")
    outcome = "success" if completed.returncode == 0 and title else "error"
    return {
        "provider": "codex", "config": config["id"], "sample": sample["id"],
        "outcome": outcome, "title": title, "valid": title_valid(title),
        "wall_ms": wall_ms, "input_tokens": usage.get("input_tokens"),
        "cached_input_tokens": usage.get("cached_input_tokens"),
        "output_tokens": usage.get("output_tokens"),
        "reasoning_output_tokens": usage.get("reasoning_output_tokens"),
        "returncode": completed.returncode, "error": error[:200],
    }


def rotated(configs, offset):
    offset %= len(configs)
    return configs[offset:] + configs[:offset]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, help="写入原始 JSONL 的路径")
    parser.add_argument("--claude-repeats", type=int, default=3)
    parser.add_argument("--codex-repeats", type=int, default=1)
    parser.add_argument("--claude-config", action="append",
                        choices=[config["id"] for config in CLAUDE_CONFIGS])
    parser.add_argument("--codex-config", action="append",
                        choices=[config["id"] for config in CODEX_CONFIGS])
    parser.add_argument("--timeout", type=float, default=45)
    args = parser.parse_args()
    claude = shutil.which("claude")
    codex = shutil.which("codex")
    if not claude:
        parser.error("找不到 claude")
    if args.codex_repeats and not codex:
        parser.error("找不到 codex")
    claude_configs = tuple(config for config in CLAUDE_CONFIGS
                           if not args.claude_config or config["id"] in args.claude_config)
    codex_configs = tuple(config for config in CODEX_CONFIGS
                          if not args.codex_config or config["id"] in args.codex_config)
    records = []
    for repeat in range(max(0, args.claude_repeats)):
        for sample_index, sample in enumerate(SAMPLES):
            for config in rotated(claude_configs, repeat + sample_index):
                record = run_claude(claude, config, sample, args.timeout)
                record["repeat"] = repeat + 1
                records.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
    for repeat in range(max(0, args.codex_repeats)):
        for sample_index, sample in enumerate(SAMPLES):
            for config in rotated(codex_configs, repeat + sample_index):
                record = run_codex(codex, config, sample, args.timeout)
                record["repeat"] = repeat + 1
                records.append(record)
                print(json.dumps(record, ensure_ascii=False), flush=True)
    with open(args.output, "w", encoding="utf-8") as output:
        for record in records:
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
    return 0 if all(record["outcome"] == "success" for record in records) else 1


if __name__ == "__main__":
    sys.exit(main())
