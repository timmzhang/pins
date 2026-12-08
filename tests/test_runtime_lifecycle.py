"""Real isolated source HTTP processes."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from test_core import pins
from test_runtime_resources import REPO, copy_source
from test_board_e2e import _free_port, _http_json, _wait_until


class RuntimeServer:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pins-runtime-contract-")
        self.root = Path(self.temp.name)
        self.bundle = self.root / "program with spaces"
        self.bundle.mkdir()
        self.cwd = self.root / "unrelated"
        self.cwd.mkdir()
        self.port = _free_port()
        self.url = "http://127.0.0.1:{}".format(self.port)
        copy_source(self.bundle)
        self.command = [sys.executable, str(self.bundle / "pins.py")]
        self.env = dict(os.environ, HOME=str(self.cwd),
                        PINS_RUNTIME_ROOT=str(self.root / "runtime"),
                        PINS_UI_BOOT_GRACE="120", PINS_UI_EMPTY_GRACE="1",
                        PINS_NO_UI="1", PINS_SKIP_SESSION_TITLE_SYNC="1",
                        PINS_CTX="p-j17i: runtime lifecycle acceptance")
        for key in ("PINS_DIR", "PINS_ISOLATE_STORE", "CODEX_THREAD_ID", "PINS_TOOL", "PINS_UI_TABS"):
            self.env.pop(key, None)
        self.store = None

    def start(self):
        result = subprocess.run(self.command + ["ui", "--port", str(self.port),
                                "--isolate", "--no-open"], cwd=self.cwd, env=self.env,
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        _wait_until(lambda: _http_json(self.url, "/api/ping").get("pins"),
                    message="isolated runtime HTTP server")
        stores = list((self.root / "runtime").glob("isolate-{}-*".format(self.port)))
        if len(stores) != 1:
            raise AssertionError(stores)
        self.store = stores[0]
        return self

    def close(self):
        try:
            _http_json(self.url, "/api/quit?ctx=p-j17i-test-cleanup", {})
        except OSError:
            pass
        if self.store:
            _wait_until(lambda: not self.store.exists(), timeout=10,
                        message="isolated runtime cleanup")
        self.temp.cleanup()


class TestRuntimeLifecycle(unittest.TestCase):
    def server(self):
        server = RuntimeServer()
        self.addCleanup(server.close)
        return server.start()

    def test_source_reload_checks_new_code_and_keeps_tab(self):
        server = self.server()
        heartbeat = lambda: _http_json(server.url, "/api/hb?tab=source-test")
        initial = heartbeat()["boot_mtime"]
        self.assertTrue(initial)
        source = server.bundle / "pins.py"
        original = source.read_text()
        source.write_text(original + "\nthis is invalid Python !!!\n")
        log = server.store / ".logs" / "ui.log"
        _wait_until(lambda: log.exists() and "reload-skip" in log.read_text(),
                    timeout=12, message="source reload rejects invalid code")
        self.assertEqual(heartbeat()["boot_mtime"], initial)
        source.write_text(original + "\n# valid runtime reload test\n")
        _wait_until(lambda: heartbeat()["boot_mtime"] != initial, timeout=15,
                    message="source mode reexecs after valid edit")
        _http_json(server.url, "/api/bye?tab=source-test", {})
        _wait_until(lambda: not server.store.exists(), timeout=10,
                    message="reloaded server preserves tab lifecycle")
