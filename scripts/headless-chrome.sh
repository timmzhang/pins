#!/usr/bin/env bash
# 定位可用的 chrome-headless-shell 裸二进制并透传所有参数执行。
#
# 背景：在 Codex CLI 的 macOS 沙箱里直接执行 Google Chrome.app（含 --headless）
# 会在 RegisterApplication/TransformProcessType 处 SIGABRT——那是 Chrome 作为
# GUI .app 启动时必经的系统级应用注册流程，沙箱会拦截。chrome-headless-shell
# 是不含 .app bundle 的裸 Mach-O 可执行文件，不触发这段注册逻辑，因此不受此
# 限制，可在 Codex 沙箱内正常启动（已实测截图与 --remote-debugging-port
# CDP 会话均可用）。详见 SKILL.md 规则 3.6。
#
# Codex 沙箱还会限制 Mach port 访问和多进程 fork（Chrome 常规架构里浏览器
# 进程要给 GPU/渲染子进程分配 Mach port、走 zygote 预 fork 渲染进程），所以
# 除了绕开 GUI 注册，还固定加上 --no-sandbox --single-process --no-zygote
# --disable-dev-shm-usage：关掉 Chrome 自身的沙箱和多进程模型，全部在单进程
# 内跑，不再依赖那些被拦截的系统调用（已在 Codex 沙箱内实测通过；这些参数在
# 非沙箱环境下同样兼容，只是放弃了进程级隔离，对截图/CDP 验收场景没有影响）。
#
# 用法：透传给 chrome-headless-shell 的原生参数，例如：
#   headless-chrome.sh --screenshot=out.png --window-size=1280,800 <url>
#   headless-chrome.sh --remote-debugging-port=9222 about:blank &
#   headless-chrome.sh --version
#
# 环境变量：
#   PINS_HEADLESS_CHROME  显式指定二进制路径，跳过自动探测/安装。

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
resolve_binary() {
    python3 "$SCRIPT_DIR/../browser_runtime.py"
}

install_binary() {
    if ! command -v npx >/dev/null 2>&1; then
        return 1
    fi
    local install_dir="$HOME/.cache/pins-headless-chrome"
    mkdir -p "$install_dir"
    echo "未找到 chrome-headless-shell，正在通过 npx @puppeteer/browsers 安装…" >&2
    npx --yes @puppeteer/browsers install "chrome-headless-shell@stable" --path "$install_dir" >&2
    find "$install_dir" -maxdepth 4 -type f -name 'chrome-headless-shell' -perm -u+x -print -quit
}

BIN="$(resolve_binary || true)"
if [[ -z "$BIN" && -z "${PINS_HEADLESS_CHROME:-}" ]]; then
    BIN="$(install_binary || true)"
fi

if [[ -z "$BIN" || ! -x "$BIN" ]]; then
    if [[ -n "${PINS_HEADLESS_CHROME:-}" ]]; then
        echo "错误：PINS_HEADLESS_CHROME 指向的文件不存在或不可执行，请修正或取消该覆盖。" >&2
    else
        echo "错误：找不到可用的 chrome-headless-shell 二进制，且自动安装失败（需要 npx 网络访问）。" >&2
    fi
    echo "可手动安装：npx @puppeteer/browsers install chrome-headless-shell@stable --path ~/.cache/pins-headless-chrome" >&2
    echo "或设置 PINS_HEADLESS_CHROME 指向已有二进制。" >&2
    exit 1
fi

exec "$BIN" --headless --disable-gpu \
    --no-sandbox --single-process --no-zygote --disable-dev-shm-usage \
    "$@"
