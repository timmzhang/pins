"""Run a temporary, isolated Pins board for manual tool-picker acceptance."""
import functools
import os
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pins


def main():
    if sys.argv[1:2] == ["_serve"]:
        if not os.environ.get("PINS_ISOLATE_STORE"):
            sys.exit("验收看板需要隔离任务库")
        board = pins._load_board_html_module()
        fixture = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")
        board.BOARD_HTML = board.BOARD_HTML.replace(
            "\nbeat();\n", "\n" + fixture + "\nbeat();\n", 1
        ).replace("}else load().then(()=>{", "}else load().then(()=>{openTestDraft();", 1)
        pins.main()
        return

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    # Use the regular UI launcher, isolation and idle shutdown for this board.
    pins.ensure_daemon = functools.partial(pins.ensure_daemon, script=str(Path(__file__).resolve()))
    os.environ["PINS_UI_BOOT_GRACE"] = "3600"
    os.environ["PINS_UI_EMPTY_GRACE"] = "3600"
    sys.argv[1:] = ["ui", "--port", str(port), "--isolate", "--no-open"]
    pins.main()


if __name__ == "__main__":
    main()
