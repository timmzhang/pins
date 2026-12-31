"""Pins 看板的独立真实浏览器回归套件。

这个文件刻意只在直接执行时定义 TestCase：默认的
``python3 -m unittest discover -s tests`` 会导入模块，但不会收集这里的慢用例。
运行方式：``python3 tests/test_board_e2e.py -v``。

套件只使用 Python 标准库：通过原始 WebSocket 协议驱动
``scripts/headless-chrome.sh`` 暴露的 CDP，并连接带 ``--isolate --no-open``
启动的真实 Pins daemon。任何启动失败都会以明确 skip 原因呈现。
"""

import base64
import datetime
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
import urllib.request
import zlib


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINS_PY = os.path.join(REPO_ROOT, "pins.py")
CHROME_SH = os.path.join(REPO_ROOT, "scripts", "headless-chrome.sh")


def _free_port():
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
    finally:
        sock.close()


def _solid_png(width, height, rgb=(200, 60, 60)):
    """生成一张纯色 PNG：预览栏里要有一张真的有尺寸、能点开图片浮层的图。"""
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _wait_until(predicate, timeout=10, interval=0.05, message="condition"):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception as exc:  # 服务启动窗口内的连接失败属于预期轮询
            last_error = exc
        time.sleep(interval)
    suffix = "：{}".format(last_error) if last_error else ""
    raise AssertionError("等待 {} 超时{}".format(message, suffix))


def _http_json(base_url, path, payload=None, timeout=5):
    url = base_url + path
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class _CdpSocket:
    """足够驱动本套件的最小 CDP WebSocket 客户端。"""

    def __init__(self, websocket_url):
        parsed = urllib.parse.urlsplit(websocket_url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=5)
        self.next_id = 0
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        path = parsed.path + (("?" + parsed.query) if parsed.query else "")
        request = (
            "GET {} HTTP/1.1\r\n"
            "Host: {}:{}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Key: {}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "Origin: http://127.0.0.1\r\n\r\n"
        ).format(path, parsed.hostname, parsed.port, key)
        self.sock.sendall(request.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            response += chunk
        status = response.split(b"\r\n", 1)[0]
        if b" 101 " not in status:
            self.sock.close()
            raise RuntimeError("CDP WebSocket 握手失败：{}".format(
                response.decode("utf-8", "replace")))

    def close(self):
        try:
            self._send_frame(0x8, b"")
        except OSError:
            pass
        self.sock.close()

    def _send_frame(self, opcode, payload):
        mask = os.urandom(4)
        size = len(payload)
        head = bytearray([0x80 | opcode])
        if size < 126:
            head.append(0x80 | size)
        elif size < 65536:
            head.append(0x80 | 126)
            head.extend(struct.pack("!H", size))
        else:
            head.append(0x80 | 127)
            head.extend(struct.pack("!Q", size))
        head.extend(mask)
        masked = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
        self.sock.sendall(bytes(head) + masked)

    def _read_exact(self, size):
        chunks = []
        remaining = size
        while remaining:
            chunk = self.sock.recv(remaining)
            if not chunk:
                raise EOFError("CDP WebSocket 已关闭")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _receive_text(self, timeout):
        self.sock.settimeout(timeout)
        fragments = []
        active = False
        while True:
            first, second = self._read_exact(2)
            final = bool(first & 0x80)
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            size = second & 0x7F
            if size == 126:
                size = struct.unpack("!H", self._read_exact(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b""
            payload = self._read_exact(size)
            if masked:
                payload = bytes(value ^ mask[index % 4]
                                for index, value in enumerate(payload))
            if opcode == 0x8:
                raise EOFError("CDP WebSocket 已关闭")
            if opcode == 0x9:
                self._send_frame(0xA, payload)
                continue
            if opcode == 0x1:
                fragments = [payload]
                active = True
            elif opcode == 0x0 and active:
                fragments.append(payload)
            else:
                continue
            if final:
                return b"".join(fragments).decode("utf-8")

    def call(self, method, params=None, timeout=10):
        self.next_id += 1
        call_id = self.next_id
        message = {"id": call_id, "method": method}
        if params:
            message["params"] = params
        self._send_frame(0x1, json.dumps(message).encode("utf-8"))
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("CDP 调用超时：{}".format(method))
            response = json.loads(self._receive_text(remaining))
            if response.get("id") != call_id:
                continue
            if "error" in response:
                raise RuntimeError("CDP {} 失败：{}".format(method, response["error"]))
            return response.get("result", {})

    def evaluate(self, expression, await_promise=False, timeout=10):
        result = self.call("Runtime.evaluate", {
            "expression": expression,
            "awaitPromise": await_promise,
            "returnByValue": True,
        }, timeout=timeout)
        if result.get("exceptionDetails"):
            details = result["exceptionDetails"]
            raise AssertionError("浏览器脚本异常：{}".format(
                (details.get("exception") or {}).get("description") or details.get("text") or details))
        remote = result.get("result", {})
        if remote.get("subtype") == "error":
            raise AssertionError("浏览器脚本失败：{}".format(
                remote.get("description") or remote))
        return remote.get("value")


if __name__ == "__main__":

    class BoardBrowserE2ETest(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.runtime_root = tempfile.mkdtemp(prefix="pins-board-e2e-runtime-")
            cls.browser_root = tempfile.mkdtemp(prefix="pins-board-e2e-browser-")
            cls.board_port = _free_port()
            cls.cdp_port = _free_port()
            cls.base_url = "http://127.0.0.1:{}".format(cls.board_port)
            cls.chrome = None
            cls.cdp = None
            cls.chrome_log = None
            cls.isolate_store = None
            try:
                cls._preflight_browser()
                cls._start_board()
                cls._start_browser()
            except unittest.SkipTest:
                cls._cleanup()
                raise
            except Exception:
                cls._cleanup()
                raise

        @classmethod
        def tearDownClass(cls):
            cleanup_error = cls._cleanup()
            if cleanup_error:
                raise AssertionError(cleanup_error)

        @classmethod
        def _preflight_browser(cls):
            try:
                probe = subprocess.run(
                    [CHROME_SH, "--version"], cwd=REPO_ROOT,
                    capture_output=True, text=True, timeout=120,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise unittest.SkipTest(
                    "无法获取 chrome-headless-shell：{}".format(exc))
            if probe.returncode != 0:
                reason = (probe.stderr or probe.stdout or "未知错误").strip()
                raise unittest.SkipTest(
                    "无法获取 chrome-headless-shell：{}".format(reason))

        @classmethod
        def _start_board(cls):
            env = dict(os.environ)
            # Keep tool menu tests independent of developer installations.
            tool_bin = os.path.join(cls.runtime_root, "bin")
            os.mkdir(tool_bin)
            for name in ("claude", "codex", "traecli", "agy"):
                os.symlink("/usr/bin/true", os.path.join(tool_bin, name))
            env["PATH"] = tool_bin + os.pathsep + env["PATH"]
            env["PINS_RUNTIME_ROOT"] = cls.runtime_root
            for key in ("PINS_NO_LLM_TITLE", "PINS_TITLE_MODEL", "PINS_CODEX_TITLE_MODEL"):
                env.pop(key, None)
            env["PINS_UI_BOOT_GRACE"] = "120"
            env["PINS_UI_EMPTY_GRACE"] = "2"
            env["PINS_NO_UI"] = "1"
            env["PINS_SKIP_SESSION_TITLE_SYNC"] = "1"
            env.pop("PINS_DIR", None)
            env.pop("PINS_ISOLATE_STORE", None)
            env.pop("CODEX_THREAD_ID", None)
            env.pop("PINS_TOOL", None)
            env.pop("ANTIGRAVITY_AGENT", None)
            env.pop("ANTIGRAVITY_CONVERSATION_ID", None)
            env.pop("ANTIGRAVITY_APP_DATA_DIR", None)
            env.pop("JETSKI_APP_DATA_DIR", None)
            started = subprocess.run(
                [sys.executable, PINS_PY, "ui", "--port", str(cls.board_port),
                 "--isolate", "--no-open"],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=30,
            )
            if started.returncode != 0:
                raise RuntimeError("隔离看板启动失败\nstdout:\n{}\nstderr:\n{}".format(
                    started.stdout, started.stderr))
            prefix = "isolate-{}-".format(cls.board_port)
            stores = [os.path.join(cls.runtime_root, name)
                      for name in os.listdir(cls.runtime_root)
                      if name.startswith(prefix)]
            if len(stores) != 1:
                raise RuntimeError("没有找到唯一隔离任务库：{}".format(stores))
            cls.isolate_store = stores[0]
            _wait_until(
                lambda: _http_json(cls.base_url, "/api/ping").get("pins") is True,
                timeout=10, message="隔离看板就绪")

        @classmethod
        def _start_browser(cls):
            profile = os.path.join(cls.browser_root, "profile")
            log_path = os.path.join(cls.browser_root, "chrome.log")
            cls.chrome_log = open(log_path, "w+")
            cls.chrome = subprocess.Popen(
                [CHROME_SH,
                 "--remote-debugging-port={}".format(cls.cdp_port),
                 "--remote-allow-origins=*",
                 "--user-data-dir={}".format(profile),
                 "--window-size=1440,1000", "about:blank"],
                cwd=REPO_ROOT, stdout=cls.chrome_log, stderr=subprocess.STDOUT,
                start_new_session=True,
            )

            version_url = "http://127.0.0.1:{}/json/version".format(cls.cdp_port)
            _wait_until(
                lambda: json.loads(urllib.request.urlopen(
                    version_url, timeout=1).read().decode("utf-8")
                ).get("Browser"),
                timeout=15, message="Chrome CDP 就绪")

            target_url = "http://127.0.0.1:{}/json/new?{}".format(
                cls.cdp_port, urllib.parse.quote(cls.base_url + "/", safe=""))
            request = urllib.request.Request(target_url, method="PUT")
            with urllib.request.urlopen(request, timeout=5) as response:
                target = json.loads(response.read().decode("utf-8"))
            cls.cdp = _CdpSocket(target["webSocketDebuggerUrl"])
            cls.cdp.call("Page.enable")
            cls.cdp.call("Runtime.enable")
            error_probe = """
                window.__e2eErrors=[];
                window.addEventListener('error', event =>
                  window.__e2eErrors.push(String(event.error || event.message)));
                window.addEventListener('unhandledrejection', event =>
                  window.__e2eErrors.push(String(event.reason)));
            """
            # 主页面已经加载，当前 document 直接安装；后续刷新则在任何业务脚本
            # 执行前自动安装，避免刷新验收把错误收集器一起清掉。
            cls.cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": error_probe})
            _wait_until(
                lambda: cls.cdp.evaluate(
                    "document.readyState === 'complete' && "
                    "typeof DATA === 'object' && Array.isArray(DATA.tasks)") is True,
                timeout=15, message="看板页面渲染")
            _wait_until(lambda: cls.cdp.evaluate("!!document.querySelector('.col.s-backlog .add-card')"),
                        timeout=10, message="待办列加载")
            cls.cdp.evaluate("(() => {%s})()" % error_probe)

        @classmethod
        def _cleanup(cls):
            errors = []
            if cls.cdp is not None:
                try:
                    cls.cdp.call("Browser.close", timeout=3)
                except Exception:
                    pass
                try:
                    cls.cdp.close()
                except Exception:
                    pass
                cls.cdp = None
            if cls.chrome is not None:
                try:
                    cls.chrome.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    cls.chrome.terminate()
                    try:
                        cls.chrome.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        cls.chrome.kill()
                        cls.chrome.wait(timeout=3)
                cls.chrome = None
            if cls.chrome_log is not None:
                cls.chrome_log.close()
                cls.chrome_log = None

            if getattr(cls, "base_url", None):
                try:
                    _http_json(cls.base_url, "/api/quit?ctx=board-e2e", {})
                except Exception:
                    pass
                try:
                    _wait_until(lambda: not cls._port_open(cls.board_port),
                                timeout=8, message="看板端口释放")
                except AssertionError as exc:
                    errors.append(str(exc))
            store = getattr(cls, "isolate_store", None)
            if store:
                try:
                    _wait_until(lambda: not os.path.exists(store), timeout=5,
                                message="隔离任务库删除")
                except AssertionError as exc:
                    errors.append(str(exc))

            for path in (getattr(cls, "browser_root", None),
                         getattr(cls, "runtime_root", None)):
                if path:
                    shutil.rmtree(path, ignore_errors=True)
            return "；".join(errors)

        @staticmethod
        def _port_open(port):
            sock = socket.socket()
            sock.settimeout(0.2)
            try:
                return sock.connect_ex(("127.0.0.1", port)) == 0
            finally:
                sock.close()

        def create_task(self, title, desc="初始描述", owner_tool=""):
            result = _http_json(self.base_url, "/api/create", {
                "title": title, "status": "backlog", "desc": desc,
                "owner_tool": owner_tool,
            })
            self.assertTrue(result.get("ok"), result)
            tid = result["msg"]
            self.cdp.evaluate("load()", await_promise=True)
            self.wait_js(
                "document.querySelector('.card[data-id={}]') !== null".format(
                    json.dumps(tid)))
            return tid

        def start_task(self, tid, tool, session):
            env = dict(os.environ)
            env["PINS_DIR"] = self.isolate_store
            env["PINS_SKIP_SESSION_TITLE_SYNC"] = "1"
            started = subprocess.run(
                [sys.executable, PINS_PY, "start", tid, "--tool", tool,
                 "--session", session],
                cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(started.returncode, 0, started.stderr or started.stdout)
            self.cdp.evaluate("load()", await_promise=True)
            self.wait_js(
                "DATA.tasks.find(task => task.id === %s)?.status === 'doing'" %
                json.dumps(tid), message="任务进入进行中并显示运行工具")

        def task_detail(self, tid):
            return _http_json(
                self.base_url, "/api/task?id={}".format(
                    urllib.parse.quote(tid)))

        def wait_js(self, expression, timeout=10, message=None):
            _wait_until(lambda: self.cdp.evaluate(expression) is True,
                        timeout=timeout, message=message or expression)

        def pointer_position(self, selector):
            return self.cdp.evaluate(
                "(() => { const el=document.querySelector(%s); "
                "if(!el)throw new Error('pointer target missing'); "
                "const r=el.getBoundingClientRect(); "
                "return {x:r.left+r.width/2,y:r.top+r.height/2}; })()" %
                json.dumps(selector))

        def pointer_down(self, selector, click_count=1):
            point = self.pointer_position(selector)
            self.cdp.call("Input.dispatchMouseEvent", {
                "type": "mousePressed", "x": point["x"], "y": point["y"],
                "button": "left", "clickCount": click_count,
            })
            return point

        def pointer_up(self, point, click_count=1):
            self.cdp.call("Input.dispatchMouseEvent", {
                "type": "mouseReleased", "x": point["x"], "y": point["y"],
                "button": "left", "clickCount": click_count,
            })

        def pointer_click(self, selector, click_count=1):
            point = self.pointer_down(selector, click_count)
            self.pointer_up(point, click_count)

        _KEYS = {
            "Enter": ("Enter", 13, "\r"), "Escape": ("Escape", 27, None),
            "ArrowDown": ("ArrowDown", 40, None), "ArrowUp": ("ArrowUp", 38, None),
            "Tab": ("Tab", 9, None),
        }

        def press_key(self, key):
            """向当前焦点元素派发一次真实键盘按下 / 抬起。"""
            code, vk, text = self._KEYS[key]
            down = {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk}
            if text is not None:
                down["text"] = text
            self.cdp.call("Input.dispatchKeyEvent", down)
            self.cdp.call("Input.dispatchKeyEvent", {
                "type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})

        def mark_launch_error(self, tid, error, tool="", after="status:"):
            """直接把启动失败状态写进任务文件：``after`` 指定插在哪个字段之后。"""
            task_path = os.path.join(self.isolate_store, "tasks", tid + ".md")
            with open(task_path, encoding="utf-8") as handle:
                lines = handle.read().split("\n")
            index = next(i for i, line in enumerate(lines) if line.startswith(after))
            extra = ["launch_state: error", "launch_error: " + error,
                     "launch_at: 2026-09-04 14:39:25"]
            if tool:
                extra.append("launch_tool: " + tool)
            lines[index + 1:index + 1] = extra
            with open(task_path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
            self.cdp.evaluate("load()", await_promise=True)

        def launch_menu_state(self):
            """启动失败弹层里拆分按钮的可观测状态。"""
            return self.cdp.evaluate("""
                (() => {
                  const q=s=>document.querySelector('#ddMenu '+s);
                  const split=q('.launch-retry-split'),list=q('.launch-switch-list');
                  const main=q('.launch-retry-main'),toggle=q('#d-switch-toggle');
                  return {
                    open:!!document.querySelector('#ddMenu.launch-failure-menu.show'),
                    focused:document.activeElement?.id,
                    mainId:main?.id,mainName:main?.querySelector('.nm')?.textContent.trim(),
                    mainLabel:main?.getAttribute('aria-label'),mainTitle:main?.getAttribute('title'),
                    verb:main?.querySelector('.verb')?.textContent.trim()||'',
                    mainText:main?.textContent.trim(),
                    kbd:!!main?.querySelector('kbd'),spin:!!main?.querySelector('.launch-retry-spin'),
                    logo:!!main?.querySelector('img.tool-pick-img'),sep:!!main?.querySelector('.sep'),
                    solo:!!split?.classList.contains('solo'),busy:!!split?.classList.contains('busy'),
                    retryDisabled:q('#d-retry-current')?.disabled,
                    toggle:!!toggle,toggleDisabled:toggle?.disabled,
                    expanded:toggle?.getAttribute('aria-expanded'),
                    list:!!list,listOpen:!!list?.classList.contains('open'),
                    listRole:list?.getAttribute('role'),header:list?.querySelector('.mh')?.textContent,
                    items:Array.from(document.querySelectorAll('#ddMenu [data-switch-tool]')).map(b=>({
                      tool:b.dataset.switchTool,text:b.textContent.trim(),role:b.getAttribute('role'),
                      logo:!!b.querySelector('img.tool-pick-img'),hl:b.classList.contains('hl')})),
                    rect:(() => { const r=document.querySelector('#ddMenu').getBoundingClientRect();
                      return {left:r.left,top:r.top,right:r.right,bottom:r.bottom}; })(),
                    viewport:{width:innerWidth,height:innerHeight}
                  };
                })()
            """)

        def assert_menu_inside_viewport(self, state):
            self.assertGreaterEqual(state["rect"]["left"], 0)
            self.assertGreaterEqual(state["rect"]["top"], 0)
            self.assertLessEqual(state["rect"]["right"], state["viewport"]["width"])
            self.assertLessEqual(state["rect"]["bottom"], state["viewport"]["height"])

        def stub_launch_agent(self):
            """把 launchAgent 换成永不结束的桩：记录调用参数，让「启动中」状态停住可观察。"""
            self.cdp.evaluate("""
                window.__launchCalls=[];
                if(!window.__realLaunchAgent)window.__realLaunchAgent=launchAgent;
                launchAgent=(id,action,tool)=>{window.__launchCalls.push({id,action,tool});
                  return new Promise(()=>{});};
            """)

        def restore_launch_agent(self):
            self.cdp.evaluate(
                "if(window.__realLaunchAgent){launchAgent=window.__realLaunchAgent;}"
                "window.__launchCalls=[]")

        def launch_calls(self):
            return self.cdp.evaluate("window.__launchCalls||[]")

        def capture_artifact(self, name, capture_beyond_viewport=True):
            output_dir = os.environ.get("PINS_E2E_ARTIFACT_DIR")
            if not output_dir:
                return None
            os.makedirs(output_dir, exist_ok=True)
            result = self.cdp.call("Page.captureScreenshot", {
                "format": "png", "captureBeyondViewport": capture_beyond_viewport,
            })
            path = os.path.join(output_dir, name + ".png")
            with open(path, "wb") as handle:
                handle.write(base64.b64decode(result["data"]))
            return path

        def test_pdf_reader_routes_previews_downloads_and_reports_errors(self):
            # Keep the isolated server alive across reader navigation and module loading.
            _http_json(self.base_url, "/api/hb?tab=pdf-e2e")
            # Valid two-page PDF with a cross-reference table; no mocked renderer.
            objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
                       b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>"]
            for content_id, title in ((4, "PDF reader acceptance"), (6, "Second page")):
                size, top = ("612 792", 700) if content_id == 4 else ("792 612", 520)
                objects.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %s] "
                                "/Resources << /Font << /F1 7 0 R >> >> /Contents %d 0 R >>" % (size, content_id)).encode())
                stream = ("BT /F1 24 Tf 60 %d Td (%s) Tj 0 -40 Td "
                          "/F1 16 Tf (12345.67 - PDF preview) Tj ET" % (top, title)).encode()
                objects.append(("<< /Length %d >>\nstream\n" % len(stream)).encode()
                               + stream + b"\nendstream")
            objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
            pdf, offsets = b"%PDF-1.4\n", [0]
            for index, obj in enumerate(objects, 1):
                offsets.append(len(pdf))
                pdf += ("%d 0 obj\n" % index).encode() + obj + b"\nendobj\n"
            xref = len(pdf)
            pdf += ("xref\n0 %d\n0000000000 65535 f \n" % len(offsets)).encode()
            pdf += b"".join(("%010d 00000 n \n" % offset).encode() for offset in offsets[1:])
            pdf += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" %
                    (len(offsets), xref)).encode()
            tid = self.create_task("PDF 阅读器验收")
            self.start_task(tid, "codex-cli", "pdf-reader-e2e-session")
            source = os.path.join(self.browser_root, "reader-report.pdf")
            with open(source, "wb") as handle:
                handle.write(pdf)
            env = dict(os.environ, PINS_DIR=self.isolate_store,
                       PINS_SKIP_SESSION_TITLE_SYNC="1", PINS_NO_UI="1")
            env.pop("CODEX_THREAD_ID", None)
            env.pop("PINS_TASK_ID", None)
            result = subprocess.run([sys.executable, PINS_PY, "doc", tid, source],
                                    cwd=REPO_ROOT, env=env, capture_output=True,
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(self.task_detail(tid)["documents"], result.stdout)
            self.cdp.call("Page.navigate", {"url": self.base_url + "/?task=" + tid})
            self.wait_js("!!document.querySelector('.doc-side-open')")
            href = self.cdp.evaluate("document.querySelector('.doc-side-open').getAttribute('href')")
            self.assertTrue(href.startswith("/view/assets/"), href)
            self.assertIn("from=", href)
            resource = urllib.parse.urlsplit(href).path[len("/view"):]
            request = urllib.request.Request(self.base_url + resource,
                                             headers={"Sec-Fetch-Dest": "document"})
            with urllib.request.urlopen(request) as response:
                self.assertIn("/view/assets/", response.url)
                self.assertIn("text/html", response.headers["Content-Type"])
            with urllib.request.urlopen(self.base_url + resource + "?raw=1") as response:
                self.assertEqual(response.headers["Content-Type"], "application/pdf")
                self.assertEqual(response.read(), pdf)
            self.cdp.call("Page.navigate", {"url": self.base_url + href})
            self.wait_js("document.querySelector('#docOverlay.pdf .doc-export:not(:disabled)') !== null")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.doc-title-name').textContent"),
                             "reader-report.pdf")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.doc-export span').textContent"),
                             "下载 PDF")
            self.assertIn(tid, self.cdp.evaluate("document.querySelector('.doc-ancestors').textContent"))
            self.wait_js("document.querySelectorAll('.pdfViewer .page').length===2 && !!document.querySelector('.textLayer span')")
            self.assertTrue(self.cdp.evaluate("!document.querySelector('.doc-content iframe,.doc-content embed,.doc-content object')"))
            self.assertEqual(self.cdp.evaluate("getComputedStyle(document.querySelector('.doc-pdf-container')).backgroundColor"), "rgb(255, 255, 255)")
            self.assertTrue(self.cdp.evaluate("(()=>{const c=document.querySelector('.pdfViewer canvas');const pixels=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let ink=0;for(let i=0;i<pixels.length;i+=4)if(pixels[i]<100&&pixels[i+1]<100&&pixels[i+2]<100)ink++;return ink>100})()"))
            self.pointer_click(".textLayer span", click_count=3)
            self.assertIn("PDF", self.cdp.evaluate("getSelection().toString()"))
            self.cdp.evaluate("getSelection().removeAllRanges()")
            self.capture_artifact("pdf-web-reader-first-page")
            self.cdp.evaluate("document.querySelector('.doc-pdf-container').scrollTop=document.querySelectorAll('.pdfViewer .page')[1].offsetTop")
            self.wait_js("!!document.querySelectorAll('.pdfViewer .page')[1].querySelector('canvas') && document.querySelectorAll('.pdfViewer .page')[1].textContent.includes('Second page')")
            self.wait_js("PDF_VIEW.viewer.currentPageNumber===2")
            self.assertTrue(self.cdp.evaluate("(()=>{const c=document.querySelector('.doc-pdf-container');return c.scrollWidth<=c.clientWidth+1})()"))
            old_scale = self.cdp.evaluate("PDF_VIEW.viewer.currentScale")
            self.cdp.call("Emulation.setDeviceMetricsOverride", {"width": 600, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            self.wait_js("PDF_VIEW.viewer.currentScale<" + str(old_scale))
            self.assertTrue(self.cdp.evaluate("(()=>{const c=document.querySelector('.doc-pdf-container');return c.scrollWidth<=c.clientWidth+1})()"))
            self.capture_artifact("pdf-web-reader-narrow")
            self.cdp.call("Emulation.clearDeviceMetricsOverride")
            self.wait_js("PDF_VIEW.viewer.currentScale>" + str(old_scale*.9))
            downloads = os.path.join(self.browser_root, "downloads")
            os.makedirs(downloads, exist_ok=True)
            self.cdp.call("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": downloads})
            self.pointer_click(".doc-export")
            downloaded = os.path.join(downloads, "reader-report.pdf")
            _wait_until(lambda: os.path.isfile(downloaded), message="PDF 下载")
            with open(downloaded, "rb") as handle:
                self.assertEqual(handle.read(), pdf)
            self.capture_artifact("pdf-reader")
            previous_load = self.cdp.evaluate("performance.timeOrigin")
            self.cdp.call("Page.reload")
            self.wait_js("performance.timeOrigin!==" + str(previous_load))
            self.wait_js("document.querySelector('#docOverlay.pdf .doc-export:not(:disabled)') !== null")
            self.pointer_click(".doc-ancestor")
            self.wait_js("location.search==='?task=" + tid + "'")
            # Reusing a reader must release its Blob and restore the Markdown toolbar.
            self.cdp.call("Page.navigate", {"url": self.base_url + href})
            self.wait_js("!!PDF_OBJECT_URL && !!PDF_VIEW?.viewer?.pagesCount")
            self.cdp.evaluate("window.previousPdf=PDF_OBJECT_URL")
            bad_name = "doc-invalid.pdf"
            with open(os.path.join(self.isolate_store, "assets", bad_name), "w") as handle:
                handle.write("This is not a PDF")
            self.cdp.evaluate("openDocumentView('/assets/doc-invalid.pdf')", await_promise=True)
            self.assertTrue(self.cdp.evaluate("document.querySelector('.doc-error').textContent.includes('不是有效的 PDF')"))
            self.assertTrue(self.cdp.evaluate("document.querySelector('.doc-export').disabled && !PDF_OBJECT_URL"))
            self.assertTrue(self.cdp.evaluate("fetch(window.previousPdf).then(()=>false,()=>true)", await_promise=True))
            self.assertTrue(self.cdp.evaluate("PDF_VIEW===null"))
            self.cdp.evaluate("openDocumentView('/assets/doc-missing.pdf')", await_promise=True)
            self.assertTrue(self.cdp.evaluate("document.querySelector('.doc-error').textContent.includes('404')"))
            md_name = "doc-after-pdf.md"
            with open(os.path.join(self.isolate_store, "assets", md_name), "w") as handle:
                handle.write("# Markdown after PDF")
            self.cdp.evaluate("openDocumentView('/assets/doc-after-pdf.md')", await_promise=True)
            self.assertTrue(self.cdp.evaluate("!document.querySelector('#docOverlay').classList.contains('pdf') && document.querySelector('.doc-export span').textContent==='导出 HTML' && !!document.querySelector('.doc-content h1')"))
            self.cdp.evaluate("Promise.all([openDocumentView(%s),openDocumentView('/assets/doc-after-pdf.md')])" % json.dumps(resource), await_promise=True)
            self.assertTrue(self.cdp.evaluate("PDF_VIEW===null && !document.querySelector('.pdfViewer') && !!document.querySelector('.doc-content h1')"))
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_reader_old_link_refreshes_latest_and_preserves_fixed_version(self):
            tid = self.create_task("阅读器内容更新", "同一链接刷新后应读取新版本")
            source = os.path.join(self.browser_root, "refresh-report.md")
            env = dict(os.environ, PINS_DIR=self.isolate_store,
                       PINS_SKIP_SESSION_TITLE_SYNC="1", PINS_NO_UI="1")
            env.pop("CODEX_THREAD_ID", None)
            env.pop("PINS_TASK_ID", None)

            def publish(version):
                with open(source, "w", encoding="utf-8") as handle:
                    handle.write("# 阅读器更新验证\n\n正文版本 {}\n".format(version))
                result = subprocess.run([sys.executable, PINS_PY, "doc", tid, source],
                                        cwd=REPO_ROOT, env=env, capture_output=True,
                                        text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                return self.task_detail(tid)["documents"][0]["ref"].replace("../assets/", "/assets/")

            def expect_version(version):
                self.wait_js("document.querySelector('.doc-content').textContent.includes(%s)" %
                             json.dumps("正文版本 " + version))

            first = publish("V1")
            original_url = self.base_url + "/view" + first
            self.cdp.call("Page.navigate", {"url": original_url})
            expect_version("V1")
            second = publish("V2")
            self.cdp.call("Page.reload")
            expect_version("V2")
            self.assertEqual(self.cdp.evaluate("location.href"), original_url)
            self.assertIn(second, self.cdp.evaluate("document.querySelector('.doc-raw').href"))
            self.capture_artifact("reader-latest-v2")

            self.pointer_click(".doc-version-note a")
            expect_version("V1")
            self.assertIn("version=exact", self.cdp.evaluate("location.search"))
            self.cdp.call("Page.reload")
            expect_version("V1")
            self.capture_artifact("reader-fixed-v1")
            self.pointer_click(".doc-version-note a")
            expect_version("V2")

            third = publish("V3")
            self.cdp.call("Page.reload")
            expect_version("V3")
            self.assertEqual(self.cdp.evaluate("location.href"), original_url)
            self.assertIn(third, self.cdp.evaluate("document.querySelector('.doc-raw').href"))
            with urllib.request.urlopen(self.base_url + first + "?raw=1") as response:
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertIn("正文版本 V1", response.read().decode("utf-8"))
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            self.capture_artifact("reader-latest-v3")

        def test_subtask_section_draft_and_first_child_lifecycle(self):
            """从隐藏到临时输入、首条创建、删光，均使用真实隔离任务与表单。"""
            tid = self.create_task("子任务章节按需展示", "独立任务不显示空的子任务章节。")
            other = self.create_task("用于验证切换任务")
            section = '#detail [data-search-field="子任务"]'
            split = '#ddMenu .opt[data-v="__split"]'

            def open_task(task_id):
                self.cdp.evaluate("openDetail(%s)" % json.dumps(task_id), await_promise=True)
                self.cdp.evaluate("Promise.all(document.getAnimations().map(a=>a.finished.catch(()=>{})))", await_promise=True)

            def expand():
                self.pointer_click("#d-parent")
                self.wait_js("!!document.querySelector(%s)" % json.dumps(split))
                self.pointer_click(split)
                self.wait_js("document.activeElement?.classList.contains('sub-add-title')")

            def assert_hidden():
                self.assertFalse(self.cdp.evaluate("!!document.querySelector(%s)" % json.dumps(section)))

            open_task(tid)
            assert_hidden()
            self.assertTrue(self.cdp.evaluate("!!document.querySelector('#detail .supp-add-btn')"))
            self.capture_artifact("subtask-independent")
            self.pointer_click("#d-parent")
            self.capture_artifact("subtask-split-menu")
            self.pointer_click(split)
            self.wait_js("document.activeElement?.classList.contains('sub-add-title')")
            self.assertEqual(self.cdp.evaluate("document.querySelector('#detail .sub-desc-field').style.display"), "none")
            self.capture_artifact("subtask-draft")
            self.pointer_click("#detail .sub-add-cancel")
            assert_hidden()
            expand()
            self.cdp.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape"})
            assert_hidden()

            expand()
            open_task(other)
            open_task(tid)
            assert_hidden()
            expand()
            self.pointer_click("#detail .d-close")
            self.wait_js("curDetail===null")
            open_task(tid)
            assert_hidden()

            expand()
            self.cdp.call("Input.insertText", {"text": "尚未提交的子任务"})
            self.cdp.evaluate("refreshOpenDetail(TASKS_VERSION+1)", await_promise=True)
            self.assertEqual(self.cdp.evaluate("document.querySelector('#detail .sub-add-title').value"), "尚未提交的子任务")
            self.pointer_click("#detail .d-close")
            self.wait_js("!!document.querySelector('#editExitTitle')")
            self.pointer_click('.delModalBox [data-act="discard"]')
            self.wait_js("curDetail===null")
            open_task(tid)
            assert_hidden()
            self.assertFalse(self.task_detail(tid)["has_children"])

            expand()
            self.cdp.call("Input.insertText", {"text": "章节展示：首个子任务"})
            self.pointer_click("#detail .sub-add .pri")
            self.wait_js("curDetail.data.has_children && !!document.querySelector('#detail .sub-row')")
            self.assertFalse(self.cdp.evaluate("curDetail.subDraft"))
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('#d-parent')"))
            self.assertIn("阶段 1", self.cdp.evaluate("document.querySelector(%s).textContent" % json.dumps(section)))
            self.capture_artifact("subtask-parent")
            child = self.task_detail(tid)["children"][0]["id"]
            open_task(child)
            assert_hidden()
            self.pointer_click("#d-parent")
            self.assertFalse(self.cdp.evaluate("!!document.querySelector(%s)" % json.dumps(split)))
            self.cdp.evaluate("closeDD()")
            open_task(tid)
            self.cdp.call("Page.reload")
            self.wait_js("typeof curDetail!=='undefined' && curDetail?.id===%s && !!document.querySelector('#detail .sub-row')" % json.dumps(tid))
            self.assertTrue(_http_json(self.base_url, "/api/remove", {"id": child})["ok"])
            self.cdp.evaluate("loadWithDetail(%s)" % json.dumps(tid), await_promise=True)
            assert_hidden()
            self.assertTrue(self.cdp.evaluate("!!document.querySelector('#d-parent')"))
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            self.cdp.evaluate("requestCloseDetail()", await_promise=True)

        def test_subtask_split_menu_expansion_and_readonly_boundaries(self):
            tid = self.create_task("拆出子任务入口边界")
            for number in range(9):
                self.create_task("归属候选 {}".format(number))
            self.cdp.evaluate("openDetail(%s)" % json.dumps(tid), await_promise=True)
            self.pointer_click("#d-parent")
            self.pointer_click('#ddMenu .opt[data-v="__more__"]')
            self.assertTrue(self.cdp.evaluate("!!document.querySelector('#ddMenu .opt[data-v=__split]')"))
            self.assertEqual(self.cdp.evaluate("document.querySelector('#ddMenu').lastElementChild.dataset.v"), "__split")
            self.assertTrue(self.cdp.evaluate("document.querySelector('#ddMenu').lastElementChild.previousElementSibling.classList.contains('dd-sep')"))
            self.cdp.evaluate("closeDD()")
            # 只读状态来自详情数据；只替换响应对象，不触碰真实工作区或运行 Agent。
            for state in ({"status": "archived"}, {"discard_state": "pending"}):
                detail = dict(self.task_detail(tid), **state)
                # 在同一轮渲染中检查，避免心跳用真实 backlog 响应覆盖只读样本。
                result = self.cdp.evaluate("""(async()=>{
                    closeDD();await openDetail(%s,{data:%s});
                    const button=document.querySelector('#d-parent');
                    button.onclick();
                    const result={disabled:button.disabled,
                      section:!!document.querySelector('#detail [data-search-field=子任务]'),
                      split:!!document.querySelector('#ddMenu .opt[data-v=__split]')};
                    closeDD();return result;
                })()""" % (json.dumps(tid), json.dumps(detail)), await_promise=True)
                self.assertEqual(result, {"disabled": True, "section": False, "split": False})
            idea = _http_json(self.base_url, "/api/create", {"title": "保持极简灵感", "status": "idea"})
            self.assertTrue(idea["ok"], idea)
            self.cdp.evaluate("openDetail(%s)" % json.dumps(idea["msg"]), await_promise=True)
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('#d-parent, #detail [data-search-field=子任务]')"))
            self.cdp.evaluate("requestCloseDetail()", await_promise=True)
            self.pointer_click('.add-card[title="新增待办任务"]')
            self.pointer_click(".af-parent-btn")
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('#ddMenu .opt[data-v=__split]')"))
            self.cdp.evaluate("closeDD()")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_deleted_system_events_fold_without_hiding_live_failures(self):
            """真实隔离日志驱动 API、计数、折叠、键盘及阅读器返回，不使用历史记录。"""
            log = os.path.join(self.isolate_store, ".logs", "ui.log")
            with open(log, "r") as handle:
                original = handle.read()
            stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            def write_rows(live=True, stale=True):
                rows = []
                if live:
                    rows.append("[{}] [pid 42] agent-launch-fail msg=仍需处理的启动失败".format(stamp))
                if stale:
                    rows += ["[{}] [pid 42] agent-launch-fail id=p-zdel msg=任务删除前的启动失败".format(stamp)] * 2
                    rows += ["[{}] [pid 42] agent-launch-fail id=p-ydel msg=另一张已删任务".format(stamp)]
                # 先让增量读取器观察到清空，随后追加新的有序日志。
                with open(log, "w"):
                    pass
                _http_json(self.base_url, "/api/diagnostics?days=7")
                with open(log, "w") as handle:
                    handle.write("\n".join(rows) + "\n")

            def show(days=7):
                self.cdp.evaluate("closeDiag();openDiag(%d)" % days, await_promise=True)
                self.wait_js("DIAG_DATA!==null && !!document.querySelector('[data-diag-section=system]')", timeout=15)

            try:
                self.cdp.call("Page.navigate", {"url": self.base_url + "/"})
                self.wait_js("document.readyState==='complete' && typeof DATA==='object'")
                self.cdp.evaluate("localStorage.removeItem(DIAG_SEEN_KEY)")
                write_rows()
                show()
                self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.length"), 3)
                self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.filter(r=>!r.stale).length"), 1)
                self.assertEqual(self.cdp.evaluate("new Set(DIAG_ROWS.system.map(r=>diagItemIdent('system',r))).size"), 3)
                self.assertEqual(self.cdp.evaluate("document.querySelector('[data-diag-section=system] .cnt').textContent"), "1 错误")
                self.assertIn("已失效 2 条", self.cdp.evaluate("document.querySelector('[data-diag-fold]').textContent"))
                self.assertTrue(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                self.assertEqual(self.cdp.evaluate("document.querySelectorAll('[data-diag-section=system] .dg-unread').length"), 1)
                self.capture_artifact("system-stale-mixed-collapsed")
                self.pointer_click("[data-diag-fold]")
                self.wait_js("!document.querySelector('#diagStaleRows').hidden")
                self.pointer_click("#diagStaleRows .dg-row")
                self.wait_js("!!document.querySelector('#diagStaleRows .dg-row.open .dt-ctx .ln.cur')")
                self.assertEqual(self.cdp.evaluate("document.querySelectorAll('#diagStaleRows [data-diag-task]').length"), 0)
                self.assertIn("无需处理", self.cdp.evaluate("document.querySelector('#diagStaleRows .dg-row.open .dt-prose').textContent"))
                self.assertTrue(self.cdp.evaluate("!!document.querySelector('#diagStaleRows .dg-row.open [data-diag-copy=raw]')"))
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                self.capture_artifact("system-stale-expanded")
                self.cdp.evaluate("document.querySelector('#diagStaleRows .dg-row.open .dt-acts [data-diag-log]').scrollIntoView({block:'center'})")
                self.pointer_click("#diagStaleRows .dg-row.open .dt-acts [data-diag-log]")
                self.wait_js("document.querySelector('#docOverlay').classList.contains('logview') && !!document.querySelector('[data-log-back]')")
                self.pointer_click("[data-log-back]")
                self.wait_js("document.querySelector('#diagOverlay').classList.contains('show') && !!document.querySelector('#diagStaleRows .dg-row.open')", timeout=15)
                self.assertFalse(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                self.cdp.evaluate("document.querySelector('[data-diag-fold]').scrollIntoView({block:'center'});document.querySelector('[data-diag-fold]').focus()")
                for key, code, vk in ((" ", "Space", 32), ("Enter", "Enter", 13)):
                    self.cdp.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk,
                                                             "text": "\r" if key == "Enter" else " "})
                    self.cdp.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})
                    self.assertEqual(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"), key == " ")
                self.wait_js("!document.querySelector('#diagStaleRows').hidden")
                self.assertIsNone(self.cdp.evaluate("DIAG_CUR"))
                self.pointer_click("#diagStaleRows .dg-row")
                self.cdp.evaluate("document.querySelector('[data-diag-section=system] > .dg-row').scrollIntoView({block:'center'})")
                self.pointer_click("[data-diag-section=system] > .dg-row")
                self.assertEqual(self.cdp.evaluate("document.querySelectorAll('#diag .dg-row.open').length"), 1)
                self.assertFalse(self.cdp.evaluate("document.querySelector('#diag .dg-row.open').classList.contains('stale')"))
                show(30)
                self.assertIn("已失效 2 条", self.cdp.evaluate("document.querySelector('[data-diag-fold]').textContent"))
                write_rows(live=False)
                show()
                self.assertEqual(self.cdp.evaluate("document.querySelector('[data-diag-section=system] .cnt').textContent"), "无待处理")
                self.assertIn("没有待处理的系统级失败", self.cdp.evaluate("document.querySelector('[data-diag-section=system] .dg-empty').textContent"))
                self.assertEqual(self.cdp.evaluate("DIAG_DATA.counts.latest"), "")
                self.assertTrue(self.cdp.evaluate("DIAG_DATA.counts.err===DIAG_DATA.counts.env_bad.err"))
                self.assertFalse(self.cdp.evaluate("!!document.querySelector('[data-diag-section=system] .dg-unread')"))
                self.assertTrue(self.cdp.evaluate("document.querySelector('#diagBadge').classList.contains('show') === !!DIAG_DATA.counts.env_bad.err"))
                self.capture_artifact("system-stale-only")
                self.cdp.call("Page.reload")
                self.wait_js("document.readyState==='complete' && typeof openDiag==='function'")
                show()
                self.assertTrue(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                write_rows(live=False, stale=False)
                show()
                self.assertFalse(self.cdp.evaluate("!!document.querySelector('[data-diag-fold]')"))
                self.assertIn("没有系统级失败", self.cdp.evaluate("document.querySelector('[data-diag-section=system] .dg-empty').textContent"))
                self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            finally:
                with open(log, "w") as handle:
                    handle.write(original)
                self.cdp.evaluate("closeDiag()")

        def test_system_recovery_evidence_and_recurring_failure(self):
            """同分钟的新失败独立报警，恢复证据可跳转，刷新后默认折叠。"""
            tid = self.create_task("诊断：会话发现恢复验证", owner_tool="codex-cli")
            log = os.path.join(self.isolate_store, ".logs", "ui.log")
            with open(log) as handle:
                original = handle.read()
            base = datetime.datetime.now().replace(second=0, microsecond=0) - datetime.timedelta(minutes=5)

            def row(seconds, event, detail):
                stamp = (base + datetime.timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")
                return "[{}] [pid 42] {} {}\n".format(stamp, event, detail)

            def show(days=7):
                self.cdp.evaluate("closeDiag();openDiag(%d)" % days, await_promise=True)
                self.wait_js("DIAG_DATA!==null && !!document.querySelector('[data-diag-section=system]')", timeout=15)

            try:
                with open(log, "w"):
                    pass
                _http_json(self.base_url, "/api/diagnostics?days=7")
                with open(log, "w") as handle:
                    handle.write(row(1, "codex-thread-discover-fail", "id=" + tid + " err=timed out"))
                    handle.write(row(12, "codex-thread-discover-ok", "id=" + tid + " after=2"))
                    handle.write(row(20, "codex-thread-discover-fail", "id=" + tid + " err=timed out again"))
                    handle.write(row(21, "agent-launch-fail", "id=p-zdel msg=已删任务"))
                show()
                self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.filter(r=>!r.stale).length"), 1)
                self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.filter(r=>r.stale==='recovered').length"), 1)
                self.assertEqual(self.cdp.evaluate("document.querySelector('[data-diag-section=system] .cnt').textContent"), "1 错误")
                self.assertIn("已恢复 1 条", self.cdp.evaluate("document.querySelector('[data-diag-fold]').textContent"))
                self.assertIn("已失效 1 条", self.cdp.evaluate("document.querySelector('[data-diag-fold]').textContent"))
                self.assertTrue(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                self.capture_artifact("system-recovery-recurring-collapsed")
                self.pointer_click("[data-diag-fold]")
                self.pointer_click("#diagStaleRows .dg-row.rec")
                self.wait_js("!!document.querySelector('#diagStaleRows .rec.open .dt-ctx .ln.cur')")
                self.assertIn("timed out", self.cdp.evaluate("document.querySelector('#diagStaleRows .rec.open .dt-kv').textContent"))
                self.assertIn("codex-thread-discover-ok", self.cdp.evaluate("document.querySelector('#diagStaleRows .rec.open .dt-prose.rec').textContent"))
                self.assertEqual(self.cdp.evaluate("document.querySelectorAll('#diagStaleRows .rec [data-diag-task], #diagStaleRows .dg-unread').length"), 0)
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                self.capture_artifact("system-recovery-evidence-expanded")
                recovery_button = '#diagStaleRows .rec.open .dt-acts [data-diag-log*="discover-ok"]'
                self.cdp.evaluate("document.querySelector(%s).scrollIntoView({block:'center'})" % json.dumps(recovery_button))
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                self.capture_artifact("system-recovery-actions")
                self.pointer_click(recovery_button)
                self.wait_js("!!document.querySelector('.rd-code .ln.cur')")
                self.assertIn("codex-thread-discover-ok id=" + tid, self.cdp.evaluate("document.querySelector('.rd-code .ln.cur').textContent"))
                self.pointer_click("[data-log-back]")
                self.wait_js("document.querySelector('#diagOverlay').classList.contains('show') && !!document.querySelector('#diagStaleRows .rec.open')")
                self.assertFalse(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                with open(log, "a") as handle:
                    handle.write(row(35, "codex-thread-discover-ok", "id=" + tid + " after=1"))
                show(30)
                self.assertEqual(self.cdp.evaluate("document.querySelector('[data-diag-section=system] .cnt').textContent"), "无待处理")
                self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.find(r=>r.stale==='recovered').items.length"), 2)
                self.assertTrue(self.cdp.evaluate("DIAG_DATA.counts.err===DIAG_DATA.counts.env_bad.err && DIAG_DATA.counts.latest===''"))
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                self.capture_artifact("system-recovery-all-recovered")
                self.cdp.call("Page.reload")
                self.wait_js("document.readyState==='complete' && typeof openDiag==='function'")
                show()
                self.assertTrue(self.cdp.evaluate("document.querySelector('#diagStaleRows').hidden"))
                self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            finally:
                with open(log, "w") as handle:
                    handle.write(original)
                self.cdp.evaluate("closeDiag()")

        def test_system_recheck_failure_keeps_alarm_and_allows_retry(self):
            """无绑定会话时真实端点拒绝降级，按钮恢复，保留错误和原文。"""
            tid = self.create_task("诊断：重新核验未绑定会话", owner_tool="codex-cli")
            log = os.path.join(self.isolate_store, ".logs", "ui.log")
            with open(log) as handle:
                original = handle.read()
            stamp = (datetime.datetime.now() - datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
            try:
                with open(log, "w"):
                    pass
                _http_json(self.base_url, "/api/diagnostics?days=7")
                with open(log, "w") as handle:
                    handle.write(("[{}] [pid 42] codex-thread-discover-fail id={} err=timed out\n".format(stamp, tid)) * 2)
                self.cdp.evaluate("closeDiag();openDiag(7)", await_promise=True)
                self.wait_js("DIAG_DATA!==null && !!document.querySelector('[data-diag-section=system] > .dg-row')")
                self.pointer_click('[data-diag-section=system] > .dg-row')
                self.wait_js("!!document.querySelector('[data-diag-recheck]')")
                self.assertEqual(self.cdp.evaluate("document.querySelector('.dg-row.open .dt-prose').textContent"), "timed out")
                self.assertEqual(self.cdp.evaluate("document.querySelectorAll('.dg-row.open .dt-raw').length"), 2)
                for attempt in range(2):
                    self.cdp.evaluate("document.querySelector('[data-diag-recheck]').scrollIntoView({block:'center'})")
                    self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                    self.pointer_click('[data-diag-recheck]')
                    self.wait_js("!document.querySelector('[data-diag-recheck]').disabled && document.querySelector('[data-diag-recheck-result]').textContent.includes('未绑定')")
                    self.assertEqual(self.cdp.evaluate("DIAG_ROWS.system.filter(r=>!r.stale).length"), 1)
                    self.assertFalse(self.cdp.evaluate("!!document.querySelector('#diagStaleRows')"))
                self.capture_artifact("system-recheck-failure")
                self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            finally:
                with open(log, "w") as handle:
                    handle.write(original)
                self.cdp.evaluate("closeDiag()")

        def test_diagnostic_task_links_keep_context_when_task_is_missing(self):
            tid = self.create_task("诊断跳转：现存任务")
            missing = "p-missingdiagnostic"
            log_dir = os.path.join(self.isolate_store, ".logs")
            os.makedirs(log_dir, exist_ok=True)
            now = datetime.datetime.now()
            with open(os.path.join(log_dir, "ui.log"), "a") as handle:
                for index, task_id in enumerate((tid, missing)):
                    stamp = (now - datetime.timedelta(minutes=index)).strftime("%Y-%m-%d %H:%M:%S")
                    event = "codex-trust-fail"  # 已删任务的启动错误另由失效折叠测试覆盖。
                    handle.write("[{}] [pid 12345] {} id={} msg=诊断任务跳转回归\n".format(stamp, event, task_id))

            def expand(task_id):
                self.wait_js("DIAG_ROWS.system.some(r=>r.task===%s)" % json.dumps(task_id), timeout=15)
                index = self.cdp.evaluate("DIAG_ROWS.system.findIndex(r=>r.task===%s)" % json.dumps(task_id))
                selector = '[data-diag-open="system:{}"]'.format(index)
                self.cdp.evaluate("document.querySelector(%s).scrollIntoView({block:'center'})" % json.dumps(selector))
                self.pointer_click(selector)
                self.wait_js("!!document.querySelector('#diag .dg-row.open .dt-kv [data-diag-task]')")
                link = '#diag .dg-row.open .dt-kv [data-diag-task="{}"]'.format(task_id)
                self.cdp.evaluate("document.querySelector(%s).scrollIntoView({block:'center'})" % json.dumps(link))
                self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
                return link

            self.pointer_click("#diagBtn")
            link = expand(missing)
            self.cdp.evaluate("window.__diagRow=document.querySelector('#diag .dg-row.open');window.__diagScroll=document.querySelector('#diag .dg-page').scrollTop")
            self.pointer_click(link)
            self.wait_js("document.querySelector('#toast.show')?.textContent.includes('已不存在')")
            self.assertTrue(self.cdp.evaluate("document.querySelector('#diagOverlay').classList.contains('show') && window.__diagRow===document.querySelector('#diag .dg-row.open')"))
            self.assertTrue(self.cdp.evaluate("!DIAG_RETURN && !document.querySelector('#overlay').classList.contains('show')"))
            self.assertEqual(self.cdp.evaluate("document.querySelector('#diag .dg-page').scrollTop"), self.cdp.evaluate("window.__diagScroll"))
            self.wait_js("Number(getComputedStyle(document.querySelector('#toast')).opacity)>.9")
            self.capture_artifact("diagnostic-missing-task")

            # 即使看板快照里没有该任务，也以实时详情接口为准（例如已归档任务）。
            link = expand(tid)
            self.cdp.evaluate("DATA.tasks=DATA.tasks.filter(t=>t.id!==%s)" % json.dumps(tid))
            self.pointer_click(link)
            self.wait_js("curDetail?.id===%s && document.querySelector('#overlay').classList.contains('show')" % json.dumps(tid))
            self.assertFalse(self.cdp.evaluate("document.querySelector('#diagOverlay').classList.contains('show')"))
            self.wait_js("!document.querySelector('#toast').classList.contains('show')", timeout=10)
            self.capture_artifact("diagnostic-task-detail")
            self.pointer_click("#detail .d-back-diag")
            self.wait_js("document.querySelector('#diag .dg-row.open .dt-kv [data-diag-task]')?.getAttribute('data-diag-task')===%s" % json.dumps(tid), timeout=15)

            # 传输失败也不能关闭现场或留下错误的返回标记，恢复后可从同一入口重试。
            self.cdp.evaluate("window.__taskLinkApi=api;api=async (...args)=>{if(args[0].startsWith('/api/task?'))throw new Error('test unavailable');return window.__taskLinkApi(...args);}")
            self.cdp.evaluate("document.querySelector(%s).scrollIntoView({block:'center'})" % json.dumps(link))
            self.pointer_click(link)
            self.wait_js("document.querySelector('#toast.show')?.textContent.includes('失败，请重试')")
            self.assertTrue(self.cdp.evaluate("document.querySelector('#diagOverlay').classList.contains('show') && !DIAG_RETURN"))
            self.cdp.evaluate("api=window.__taskLinkApi")
            self.pointer_click(link)
            self.wait_js("curDetail?.id===%s" % json.dumps(tid))
            self.cdp.evaluate("DIAG_RETURN=false;closeDetail()")
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js("document.readyState==='complete' && !window.__taskLinkApi && typeof DATA==='object' && Array.isArray(DATA.tasks)", timeout=15)
            self.pointer_click("#diagBtn")
            link = expand(missing)
            self.pointer_click(link)
            self.wait_js("document.querySelector('#toast.show')?.textContent.includes('已不存在')")
            self.assertTrue(self.cdp.evaluate("document.querySelector('#diagOverlay').classList.contains('show')"))
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors || []"), [])
            self.cdp.evaluate("closeDiag()")

        def test_environment_versions_details_and_reprobe(self):
            tid = self.create_task("诊断：受影响的 Claude 任务", owner_tool="claude-code-cli")
            self.pointer_click("#diagBtn")
            self.wait_js("DIAG_DATA?.env?.length === 4", timeout=15)
            self.assertEqual(self.cdp.evaluate("DIAG_DATA.env.map(c=>c.cat)"), ["ai", "term", "browser", "base"])
            self.assertAlmostEqual(self.cdp.evaluate("document.querySelector('#diag').getBoundingClientRect().width"), 540, delta=0.1)
            self.assertTrue(self.cdp.evaluate("diagEnvItems().find(r=>r.key==='python').version.length>0"))
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('.dg-envchip:not(.err):not(.warn)[data-diag-open]')"))
            self.cdp.evaluate("""(() => {
              window.__diagOriginal=JSON.parse(JSON.stringify(DIAG_DATA));
              window.__diagApi=api;
              window.__diagFixture=null;
              api=async (...args)=>args[0].startsWith('/api/diagnostics')&&window.__diagFixture
                ? JSON.parse(JSON.stringify(window.__diagFixture)) : window.__diagApi(...args);
            })()""")
            self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
            self.capture_artifact("environment-grouped-live")
            # 组合缺失：Claude 缺失仅降级，Ghostty 缺失回落，Git 缺失阻断 Git 功能。
            self.cdp.evaluate("""(() => {
              const d=JSON.parse(JSON.stringify(window.__diagOriginal));
              const [ai,term,browser,base]=d.env;
              ai.state='warn';ai.rule='至少一个 · 2 个已安装 · 缺 Claude Code：AI 生成任务标题不可用';
              Object.assign(ai.items[0],{state:'warn',missing:true,version:'',detail:'未安装',
                searched:[{where:'PATH',path:'claude',hit:false}],
                impact:'Codex 与 trae-cli 已安装，任务仍可执行；AI 生成任务标题依赖 Claude Code。',
                function:'AI 生成任务标题、Claude Code 任务执行',cmd:'npm install -g @anthropic-ai/claude-code'});
              term.state='warn';term.rule='推荐 Ghostty · 未安装，回落 Terminal.app（无同 tab 分屏编排）';
              term.items=[{key:'ghostty',label:'Ghostty',state:'warn',kind:'app',missing:true,
                detail:'未安装',impact:term.rule+'。从 https://ghostty.org 下载并安装 Ghostty 后重新探测。',cmd:''},
                {key:'terminal',label:'Terminal.app',state:'ok',version:'2.15'}];
              base.state='err';base.rule='必备 · 缺 Git：无法创建 Git Worktree；非 Git Host 不受此限制。';
              Object.assign(base.items[0],{state:'err',missing:true,version:'',detail:'未安装',impact:base.rule,cmd:'xcode-select --install'});
              d.counts={err:1,warn:2,total:3,latest:'',env_bad:{err:1,warn:2}};
              DIAG_DATA=d;DATA.diagnostics=d.counts;syncDiagBadge();renderDiagList();
            })()""")
            self.assertTrue(self.cdp.evaluate("document.querySelector('#diagBadge').classList.contains('show')"))
            self.assertEqual(self.cdp.evaluate("document.querySelector('#diagBadge').textContent"), "1")
            self.pointer_click('[data-env-cat="term"] .dg-envchip.warn')
            self.wait_js("document.querySelector('#diag .dg-row.open')?.textContent.includes('https://ghostty.org')")
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('#diag .dg-row.open [data-diag-copy=cmd]')"))
            self.capture_artifact("environment-ghostty-download")
            self.pointer_click('.dg-envchip[data-diag-open="env:0"]')
            self.wait_js("document.querySelector('#diag .dg-row.open')?.textContent.includes('AI 生成任务标题')")
            self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
            self.capture_artifact("environment-grouped-missing")
            self.assertIn(tid, self.cdp.evaluate("document.querySelector('#diag .dg-row.open').textContent"))
            self.pointer_click('[data-diag-filter-tool="claude-code-cli"]')
            self.wait_js("diagToolSel==='claude-code-cli' && !document.querySelector('#diagOverlay').classList.contains('show')")
            self.assertTrue(self.cdp.evaluate("FILTERS.diagTool.test(DATA.tasks.find(t=>t.id===%s),diagToolSel)" % json.dumps(tid)))
            # 回到面板模拟缺失修复；重新探测只替换环境段。
            self.cdp.evaluate("document.querySelector('#diagOverlay').classList.add('show');renderDiagList();")
            self.cdp.evaluate("window.__systemNode=document.querySelector('[data-diag-section=system]');window.__diagFixture=window.__diagOriginal;DIAG_CUR={kind:'system',i:0};")
            self.pointer_click('.dg-sec-head [data-diag-reprobe]')
            self.wait_js("!DIAG_ENV_BUSY && diagEnvItems()[0].state==='ok'", timeout=15)
            self.assertTrue(self.cdp.evaluate("window.__systemNode===document.querySelector('[data-diag-section=system]')"))
            self.assertEqual(self.cdp.evaluate("DIAG_CUR?.kind"), "system")
            # 验收依赖单独缺失只计警告；两种异常都能展开、复检恢复。
            self.cdp.evaluate("""(() => {
              DIAG_DATA=JSON.parse(JSON.stringify(window.__diagOriginal));
              const cat=DIAG_DATA.env.find(c=>c.cat==='browser');
              cat.state='warn';cat.rule='可选 · 自动验收不可用：缺 chrome-headless-shell';
              Object.assign(cat.items[0],{state:'warn',missing:true,version:'',detail:'未安装',
                impact:'自动验收不可用，任务执行、文档和变更阅读不受影响。',
                searched:[{where:'缓存',path:'~/.cache/pins-headless-chrome',hit:false}],
                cmd:'npx @puppeteer/browsers install chrome-headless-shell@stable --path ~/.cache/pins-headless-chrome'});
              DIAG_DATA.system=[];DIAG_DATA.tasks=[];DIAG_ROWS.system=[];DIAG_ROWS.tasks=[];
              DATA.diagnostics={err:0,warn:1,total:1,latest:'',env_bad:{err:0,warn:1}};
              syncDiagBadge();renderDiagList();
            })()""")
            self.assertFalse(self.cdp.evaluate("document.querySelector('#diagBadge').classList.contains('show')"))
            self.pointer_click('[data-env-cat="browser"] .dg-envchip.warn')
            self.wait_js("document.querySelector('#diag .dg-row.open')?.textContent.includes('文档和变更阅读不受影响')")
            self.assertIn('npx @puppeteer/browsers install', self.cdp.evaluate("document.querySelector('#diag .dg-row.open').textContent"))
            self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
            self.capture_artifact("environment-browser-missing")
            self.cdp.evaluate("""(() => {
              DIAG_DATA=JSON.parse(JSON.stringify(window.__diagOriginal));
              const cat=DIAG_DATA.env.find(c=>c.cat==='browser');
              cat.state='warn';cat.rule='可选 · 自动验收不可用（仓库不完整）';
              Object.assign(cat.items[1],{state:'warn',missing:true,status_text:'文件缺失或不可访问',version:'',
                detail:'仓库不完整',impact:'请更新仓库，恢复 CDP 驱动文件后重新探测。',
                searched:[{where:'仓库',path:'tests/test_board_e2e.py',hit:false}]});
              renderDiagList();
            })()""")
            self.pointer_click('[data-env-cat="browser"] .dg-envchip.warn')
            self.wait_js("document.querySelector('#diag .dg-row.open')?.textContent.includes('更新仓库')")
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('#diag .dg-row.open [data-diag-copy=cmd]')"))
            self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
            self.capture_artifact("environment-cdp-missing")
            self.pointer_click('.dg-sec-head [data-diag-reprobe]')
            self.wait_js("!DIAG_ENV_BUSY && DIAG_DATA.env.find(c=>c.cat==='browser').state==='ok'")
            self.cdp.call("Emulation.setDeviceMetricsOverride", {"width": 430, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            self.cdp.evaluate("new Promise(r=>setTimeout(r,250))", await_promise=True)
            self.assertAlmostEqual(self.cdp.evaluate("document.querySelector('#diag').getBoundingClientRect().width"), 404.2, delta=1)
            self.assertTrue(self.cdp.evaluate("[...document.querySelectorAll('.dg-envchip')].every(e=>e.getBoundingClientRect().right<=innerWidth)"))
            self.capture_artifact("environment-grouped-narrow")
            self.cdp.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape"})
            self.wait_js("!document.querySelector('#diagOverlay').classList.contains('show')")
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js("typeof DATA==='object' && document.readyState==='complete'")
            self.pointer_click("#diagBtn")
            self.wait_js("DIAG_DATA?.env?.length===4", timeout=15)
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])
            self.cdp.call("Emulation.clearDeviceMetricsOverride")

        def open_detail(self, tid):
            selector = ".card[data-id={}]".format(json.dumps(tid))
            # 真正点击一定先有 pointerdown；它也会解除上一轮原生拖拽留下的
            # 一次性 click 闩锁。只调用 HTMLElement.click() 会制造浏览器里不存在的
            # 事件序列，并可能被闩锁按设计吞掉。
            self.cdp.evaluate(
                "(() => { const card = document.querySelector(%s); "
                "card.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true})); "
                "card.click(); })()" % json.dumps(selector))
            self.wait_js(
                "document.getElementById('overlay').classList.contains('show') && "
                "curDetail && curDetail.id === {}".format(json.dumps(tid)),
                message="任务详情打开")

        def paste_file(self, selector, name, mime, content):
            encoded = base64.b64encode(content).decode("ascii")
            expression = """
                (() => {
                  const target = document.querySelector(%s);
                  if (!target) throw new Error('paste target missing: %s');
                  const raw = atob(%s);
                  const bytes = Uint8Array.from(raw, ch => ch.charCodeAt(0));
                  const file = new File([bytes], %s, {type: %s});
                  const data = new DataTransfer();
                  data.items.add(file);
                  const event = new ClipboardEvent('paste', {
                    bubbles: true, cancelable: true, clipboardData: data
                  });
                  target.dispatchEvent(event);
                  return event.defaultPrevented;
                })()
            """ % (json.dumps(selector), selector.replace("'", ""),
                     json.dumps(encoded), json.dumps(name), json.dumps(mime))
            self.assertTrue(self.cdp.evaluate(expression),
                            "浏览器没有接管文件粘贴事件")

        def paste_text(self, selector, text):
            """合成真实 paste → 默认写值 → input 的顺序。"""
            expression = """
                (() => {
                  const target = document.querySelector(%s);
                  if (!target) throw new Error('paste target missing: %s');
                  const data = new DataTransfer();
                  data.setData('text/plain', %s);
                  const event = new ClipboardEvent('paste', {
                    bubbles: true, cancelable: true, clipboardData: data
                  });
                  target.focus();
                  const allowed = target.dispatchEvent(event);
                  if (allowed) {
                    target.setRangeText(%s, target.selectionStart, target.selectionEnd, 'end');
                    target.dispatchEvent(new InputEvent('input', {
                      bubbles: true, inputType: 'insertFromPaste', data: %s
                    }));
                  }
                  return target.value;
                })()
            """ % (json.dumps(selector), selector.replace("'", ""),
                     json.dumps(text), json.dumps(text), json.dumps(text))
            self.assertIn(text, self.cdp.evaluate(expression))

        def drop_file(self, selector, name, mime, content):
            encoded = base64.b64encode(content).decode("ascii")
            expression = """
                (() => {
                  const target = document.querySelector(%s);
                  if (!target) throw new Error('drop target missing: %s');
                  const raw = atob(%s);
                  const bytes = Uint8Array.from(raw, ch => ch.charCodeAt(0));
                  const file = new File([bytes], %s, {type: %s});
                  const data = new DataTransfer();
                  data.items.add(file);
                  const over = new DragEvent('dragover', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  });
                  const drop = new DragEvent('drop', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  });
                  target.dispatchEvent(over);
                  target.dispatchEvent(drop);
                  return over.defaultPrevented && drop.defaultPrevented;
                })()
            """ % (json.dumps(selector), selector.replace("'", ""),
                     json.dumps(encoded), json.dumps(name), json.dumps(mime))
            self.assertTrue(self.cdp.evaluate(expression),
                            "浏览器没有接管文件拖入事件")

        def upload_count(self):
            return self.cdp.evaluate(
                "performance.getEntriesByType('resource').filter(entry => "
                "new URL(entry.name).pathname === '/api/upload').length")

        def test_idea_title_settings_cancel_restores_draft(self):
            js = self.cdp.evaluate
            idea = _http_json(self.base_url, "/api/create", {"title": "保留灵感", "status": "idea"})
            js("load()", await_promise=True)
            js("openIdeaPromotion(DATA.tasks.find(t=>t.id===%s))" % json.dumps(idea["msg"]))
            js("document.querySelector('.af-settings').click()")
            self.wait_js("!!document.querySelector('.ts-panel[open]')", message="灵感共用设置")
            js("document.querySelector('.ts-tabs button:last-child').click()")
            self.assertEqual(js("document.querySelector('.ts-item:has(:checked) strong').firstChild.data"), "haiku")
            js("document.querySelector('.ts-exit').click()")
            self.assertTrue(js("document.activeElement.classList.contains('af-settings')"))
            self.assertEqual(js("document.querySelector('.af-desc').value.trim()"), "保留灵感")
            js("document.querySelector('.af-cancel').click()")

        def test_title_preferences_and_batch(self):
            js = self.cdp.evaluate
            js("""(() => {
              window.__realTitleAPI=api;
              window.__tests=[];
              window.api=(path,p,extra)=>{
                if(path==='/api/title-settings/models')return new Promise(resolve=>{
                  window.__loadCatalog=()=>resolve({ok:true,models:['one','two','three'],default:'one',
                    history:{two:{title:'历史标题',duration_ms:987}},installed:true});
                });
                if(path==='/api/title-settings/test')return new Promise(resolve=>__tests.push({p,resolve}));
                return __realTitleAPI(path,p,extra);
              };
              document.querySelector('.col.s-backlog .add-card').click();
              document.querySelector('.af-desc').value='保留我的草稿';
              document.querySelector('.af-settings').click();
            })()""")
            self.wait_js("!!document.querySelector('.ts-panel[open]')", message="本地设置")
            self.assertTrue(js("document.querySelector('.af-title-gen').hidden"))
            self.assertEqual(js("document.querySelector('.af-settings').textContent.trim()"), "")
            self.assertTrue(js("!!document.querySelector('.af-settings[aria-label=标题生成设置] svg')"))
            js("document.querySelector('.ts-tabs button:nth-child(2)').click()")
            self.assertNotIn("未测试", js("document.querySelector('.ts-list').innerText"))
            self.assertNotIn("未解析", js("document.querySelector('.ts-list').innerText"))
            js("__loadCatalog()")
            self.wait_js("document.querySelectorAll('.ts-item').length===4", message="全部候选")
            self.assertNotIn("历史标题", js("document.querySelector('.ts-list').innerText"))
            self.assertIn("✓ 1.0 秒", js("document.querySelector('.ts-list').innerText"))
            js("document.querySelector('.ts-compare').click()")
            self.assertEqual(js("document.querySelectorAll('.ts-batch .ts-item').length"), 3)
            self.assertIn("历史标题", js("document.querySelector('.ts-batch').innerText"))
            self.assertTrue(js("document.querySelector('.ts-batch label input').checked"))
            self.assertEqual(js("document.querySelectorAll('.ts-batch .ts-item input:checked').length"), 3)
            self.assertEqual(js("document.querySelector('.ts-batch .ts-primary').textContent"), "开始测试（3）")
            js("document.querySelector('.ts-batch label input').click()")
            self.assertTrue(js("document.querySelector('.ts-batch .ts-primary').disabled"))
            js("document.querySelector('.ts-batch label input').click();document.querySelector('.ts-batch .ts-primary').click()")
            self.assertEqual(js("__tests.length"), 1)
            self.assertNotIn("保留我的草稿", js("JSON.stringify(__tests[0].p)"))
            js("__tests[0].resolve({record:{title:'首项',duration_ms:1200}})")
            self.wait_js("__tests.length===2", message="串行下一项")
            js("__tests[1].resolve({record:{error:'测试失败'}})")
            self.wait_js("__tests.length===3", message="失败继续")
            js("document.querySelector('.ts-batch .ts-primary').click();__tests[2].resolve({record:{title:'迟到'}})")
            self.assertNotIn("迟到", js("document.querySelector('.ts-batch').innerText"))
            js("document.querySelector('.ts-batch .ts-foot button').click()")
            self.assertEqual(js("__tests[3].p.model"), "two")
            js("__tests[3].resolve({record:{title:'再次成功',duration_ms:1100}})")
            self.wait_js("document.querySelectorAll('.ts-batch .ts-link').length===2", message="重试成功")
            js("document.querySelectorAll('.ts-batch .ts-link')[1].click();document.querySelector('.ts-primary').click()")
            self.wait_js("!document.querySelector('.ts-panel')&&!document.querySelector('.af-title-gen').hidden", message="保存")
            self.assertEqual(js("document.querySelector('.af-desc').value"), "保留我的草稿")
            js("document.querySelector('.af-settings').click()")
            self.wait_js("document.querySelector('.ts-item:has(:checked) strong')?.textContent==='two'", message="重开回显")
            js("__loadCatalog()")
            self.wait_js("document.querySelector('.ts-list').innerText.includes('✓ 1.0 秒')", message="重开保留耗时")
            js("document.querySelector('.ts-tabs button').click();document.querySelector('.ts-primary').click()")
            self.wait_js("!document.querySelector('.ts-panel')&&document.querySelector('.af-title-gen').hidden", message="切回本地")
            js("window.api=__realTitleAPI;document.querySelector('.af-cancel').click()")

        def test_pasted_description_starts_title_and_cancel_stays_cancelled(self):
            self.cdp.evaluate("""
                (() => {
                  window.__titleRequests = [];
                  window.__titleCancels = [];
                  window.__titleOriginalApi = api;
                  window.api = (path, body, extra) => {
                    if (path === '/api/title-settings/read') return Promise.resolve({provider:'codex',model:''});
                    if (path === '/api/gen-title') {
                      return new Promise(resolve => window.__titleRequests.push({body, resolve}));
                    }
                    if (path === '/api/gen-title-cancel') {
                      window.__titleCancels.push(body);
                      return Promise.resolve({ok:true, cancelled:true});
                    }
                    return window.__titleOriginalApi(path, body, extra);
                  };
                  document.querySelector('.col.s-backlog .add-card').click();
                })()
            """)
            self.paste_text(".add-form .af-desc", "粘贴描述后自动生成标题")
            self.wait_js(
                "window.__titleRequests.length === 1 && "
                "window.__titleRequests[0].body.source === 'paste_text' && "
                "document.querySelector('.af-title').value && "
                "document.querySelector('.af-title-gen').classList.contains('generating')",
                message="新建表单直接粘贴描述后立即生成候选并启动润色")

            # pointerdown 后请求恰好完成：用户已经看到成功结果，这次 click 必须直接重生成。
            point = self.pointer_down(".af-title-gen")
            self.cdp.evaluate(
                "window.__titleRequests[0].resolve({ok:true,title:'竞态完成标题'})")
            self.wait_js(
                "!document.querySelector('.af-title-gen').classList.contains('generating')",
                message="按下后请求恰好完成")
            self.pointer_up(point)
            self.wait_js(
                "window.__titleRequests.length === 2 && "
                "document.querySelector('.af-title-gen').classList.contains('generating')",
                message="生成成功后的第一下立即重新生成")
            # 用户感觉按钮没响应时很容易连点；第二个 click 不能把刚取消的任务重开。
            self.pointer_click(".af-title-gen", 1)
            self.pointer_click(".af-title-gen", 2)
            self.wait_js(
                "window.__titleRequests.length === 2 && "
                "!document.querySelector('.af-title-gen').classList.contains('generating') && "
                "window.__titleCancels.some(x => x.reason === 'explicit_cancel')",
                message="快速连点取消后保持停止")

            time.sleep(0.55)
            self.cdp.evaluate("document.querySelector('.af-title-gen').click()")
            self.wait_js("window.__titleRequests.length === 3",
                         message="连点取消后仍可再次主动生成")
            self.cdp.evaluate("document.querySelector('.af-cancel').click()")
            self.wait_js(
                "!document.querySelector('.add-form') && ACTIVE_TASK_DRAFT === null && "
                "!sessionStorage.getItem(TASK_DRAFT_STORAGE_KEY) && "
                "window.__titleCancels.some(x => x.reason === 'form_discard')",
                message="生成中关闭表单立即生效并清理草稿")
            self.cdp.evaluate("""
                window.__titleRequests.forEach(x => x.resolve({ok:true,title:'迟到标题'}));
            """)
            time.sleep(0.1)
            self.assertTrue(self.cdp.evaluate("!document.querySelector('.add-form')"),
                            "迟到的生成结果不能重新打开已关闭表单")
            self.cdp.evaluate("window.api=window.__titleOriginalApi")

        def test_local_document_title_uses_topic_without_status_or_count(self):
            js = self.cdp.evaluate
            self.assertEqual(js("documentTitle(['定稿流程.md','另一个主题.pdf'])"), "定稿流程")
            self.assertEqual(js("documentTitle(['定稿.md','项目_终稿.html'])"), "项目")
            self.assertEqual(js("documentTitle(['搜索定位优化方案_v2.1_定稿.md','搜索定位优化对比稿.html'])"),
                             "搜索定位优化")
            self.assertEqual(js("documentTitle(['产品2 待办页重构设计稿最终版.md'])"), "产品2 待办页重构")
            self.assertEqual(js("documentTitle(['方案.md'])"), "方案")
            self.wait_js("!!document.querySelector('.col.s-backlog .add-card')")
            js("document.querySelector('.col.s-backlog .add-card').click()")
            self.wait_js("!!document.querySelector('.add-form .af-desc')")
            for ext, mime in (("md", "text/markdown"), ("html", "text/html")):
                self.paste_file(".add-form .af-desc", "示例应用 牌库用量定稿." + ext,
                                mime, b"example")
                self.wait_js("document.querySelector('.af-desc').value.includes('定稿." +
                             ext + "](../assets/') && document.querySelector('.af-title').value === '示例应用 牌库用量'")
            self.capture_artifact("document-title")
            js("document.querySelector('.af-ok').click()")
            card = "document.querySelector('.col.s-backlog').innerText.includes('示例应用 牌库用量')"
            self.wait_js("!document.querySelector('.add-form') && " + card)
            js("window.beforeReload=true")
            self.cdp.call("Page.reload")
            self.wait_js("!window.beforeReload && !!document.querySelector('.col.s-backlog') && " + card)
            self.assertEqual(js("DATA.tasks.find(t=>t.title.startsWith('示例应用 牌库用量')).title"),
                             "示例应用 牌库用量")

        def test_local_idea_document_title(self):
            js = self.cdp.evaluate
            links = ("[搜索优化方案.md](../assets/doc-example.md)\n"
                     "[搜索优化对比稿.html](../assets/doc-example.html)")
            idea = _http_json(self.base_url, "/api/create", {"title": links, "status": "idea"})
            js("load()", await_promise=True)
            js("openIdeaPromotion(DATA.tasks.find(t=>t.id===%s))" % json.dumps(idea["msg"]))
            self.wait_js("document.querySelector('.af-title')?.value === '搜索优化'")
            self.assertEqual(js("document.querySelector('.af-desc').value.trim()"), links)
            js("document.querySelector('.af-cancel').click()")

        def test_local_title_prioritizes_explicit_document_work(self):
            js = self.cdp.evaluate
            self.wait_js("!!document.querySelector('.col.s-backlog .add-card')")
            js("document.querySelector('.col.s-backlog .add-card').click()")
            self.wait_js("!!document.querySelector('.add-form .af-desc')")
            js("document.querySelector('.af-desc').value='请评审搜索定位优化方案\\n'")
            self.paste_file(".add-form .af-desc", "搜索定位优化方案定稿.md", "text/markdown", b"example")
            self.wait_js("document.querySelector('.af-desc').value.includes('](../assets/') && "
                         "document.querySelector('.af-title').value === '请评审搜索定位优化方案'")
            js("document.querySelector('.af-ok').click()")
            self.wait_js("!document.querySelector('.add-form')")

        def test_task_title_generation_is_cancellable_retriggerable_and_background_safe(self):
            self.cdp.evaluate("""
                (() => {
                  window.__titleRequests = [];
                  window.__titleCancels = [];
                  window.__titleOriginalApi = api;
                  window.api = (path, body, extra) => {
                    if (path === '/api/title-settings/read') return Promise.resolve({provider:'codex',model:''});
                    if (path === '/api/gen-title') {
                      return new Promise(resolve => window.__titleRequests.push({body, resolve}));
                    }
                    if (path === '/api/gen-title-cancel') {
                      window.__titleCancels.push(body);
                      return Promise.resolve({ok:true, cancelled:true});
                    }
                    return window.__titleOriginalApi(path, body, extra);
                  };
                  document.querySelector('.col.s-backlog .add-card').click();
                })()
            """)
            self.wait_js("document.querySelector('.add-form .af-title-gen') !== null",
                         message="手动创建表单显示标题生成入口")
            hit = self.cdp.evaluate(
                "(() => { const r=document.querySelector('.af-title-gen').getBoundingClientRect(); "
                "return [r.width,r.height]; })()")
            self.assertGreaterEqual(hit[0], 28)
            self.assertGreaterEqual(hit[1], 28)

            self.paste_file(".add-form .af-desc", "roadmap.md", "text/markdown",
                            b"# Roadmap\n\nShip title generation.\n")
            self.wait_js(
                "document.querySelector('.af-title').value === 'roadmap' && "
                "document.querySelector('.af-title-gen').classList.contains('generating') && "
                "window.__titleRequests.length === 1 && "
                "window.__titleRequests[0].body.source === 'description_document'",
                message="描述框文档粘贴立即给出候选标题并开始生成")

            self.cdp.evaluate("""
                (() => {
                  const input=document.querySelector('.af-title');
                  input.value='我手动写的标题';
                  input.dispatchEvent(new InputEvent('input',{bubbles:true}));
                  window.__titleRequests[0].resolve({ok:true,title:'过期标题'});
                })()
            """)
            self.wait_js(
                "document.querySelector('.af-title').value === '我手动写的标题' && "
                "!document.querySelector('.af-title-gen').classList.contains('generating') && "
                "window.__titleCancels.some(x => x.reason === 'manual_edit')",
                message="手动编辑立即取消且过期结果不覆盖")

            self.wait_js("document.querySelector('.af-desc').value.includes('roadmap.md](../assets/')")
            self.cdp.evaluate("window.__confirm=confirm;window.confirm=()=>false;document.querySelector('.af-title-gen').click()")
            self.assertEqual(self.cdp.evaluate("__titleRequests.length"), 1)
            self.cdp.evaluate("window.confirm=()=>true;document.querySelector('.af-title-gen').click();window.confirm=__confirm")
            self.wait_js("window.__titleRequests.length === 2 && "
                         "window.__titleRequests[1].body.source === 'manual'",
                         message="手动重新触发标题生成")
            self.assertEqual(self.cdp.evaluate("__titleRequests[1].body.documents"), ["roadmap.md"])
            self.assertEqual(self.cdp.evaluate("__titleRequests[1].body.text"), "")
            self.cdp.evaluate(
                "window.__titleRequests[1].resolve({ok:true,title:'生成文档任务标题'})")
            self.wait_js("document.querySelector('.af-title').value === '生成文档任务标题'",
                         message="重新触发的最新结果生效")

            self.pointer_click(".af-title-gen")
            self.wait_js("window.__titleRequests.length === 3",
                         message="生成成功后原生单击立即重新生成")
            self.wait_js(
                "!document.querySelector('.af-desc').value.includes('[上传中-') && "
                "!document.querySelector('.af-ok').disabled",
                timeout=15, message="文档上传完成后允许创建")
            self.cdp.evaluate("document.querySelector('.af-ok').click()")
            self.wait_js(
                "!document.querySelector('.add-form') && "
                "DATA.tasks.some(t => t.title === '生成文档任务标题')",
                message="生成未结束时任务先创建完成")
            tid = self.cdp.evaluate(
                "DATA.tasks.find(t => t.title === '生成文档任务标题').id")
            self.cdp.evaluate(
                "window.__titleRequests[2].resolve({ok:true,title:'后台生成最终标题'})")
            _wait_until(lambda: self.task_detail(tid).get("title") == "后台生成最终标题",
                        timeout=10, message="表单关闭后通过比较交换替换标题")
            self.cdp.evaluate("window.api=window.__titleOriginalApi")

        def test_file_pipeline_handles_inline_image_and_reopened_fullscreen_document_once(self):
            tid = self.create_task("文件管线 E2E")
            self.open_detail(tid)
            inline = "#detail .description-edit-wrap textarea"

            self.cdp.evaluate(
                "document.querySelector('#detail .description-edit-wrap "
                ".text-edit-trigger').click()")
            self.wait_js("document.querySelector(%s).readOnly === false" %
                         json.dumps(inline), message="任务描述进入编辑态")
            self.cdp.evaluate("performance.clearResourceTimings()")
            one_pixel_png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMA"
                "ASsJTYQAAAAASUVORK5CYII=")
            self.paste_file(inline, "proof.png", "image/png", one_pixel_png)
            self.wait_js(
                "!document.querySelector(%s).value.includes('[上传中-') && "
                "document.querySelector(%s).value.includes('![图片](../assets/') && "
                "performance.getEntriesByType('resource').filter(entry => "
                "new URL(entry.name).pathname === '/api/upload').length >= 1" %
                (json.dumps(inline), json.dumps(inline)),
                timeout=15, message="图片上传并写入 Markdown 引用")
            self.assertEqual(self.upload_count(), 1, "一次图片粘贴只能发起一次上传")
            self.cdp.evaluate(
                "document.querySelector(%s).dispatchEvent(new KeyboardEvent("
                "'keydown',{key:'Enter',bubbles:true,cancelable:true}))" %
                json.dumps(inline))
            self.wait_js("document.querySelector(%s).readOnly === true" %
                         json.dumps(inline), message="图片描述保存")
            self.assertIn("![图片](../assets/",
                          self.task_detail(tid)["text_fields"]["description"]["content"])

            # 全屏 textarea 是长驻 DOM：反复打开/关闭后，第三次粘贴仍只能保留一组监听。
            for _ in range(2):
                self.cdp.evaluate(
                    "document.querySelector('#detail .description-edit-wrap "
                    ".text-edit-trigger').click();"
                    "document.querySelector('#detail .description-edit-wrap "
                    ".ta-expand').click()")
                self.wait_js(
                    "document.getElementById('taxOverlay').classList.contains('show')",
                    message="全屏编辑打开")
                self.cdp.evaluate("document.querySelector('.tax-close').click()")
                self.wait_js(
                    "!document.getElementById('taxOverlay').classList.contains('show') && "
                    "document.querySelector(%s).readOnly === true" % json.dumps(inline),
                    message="全屏编辑关闭")

            self.cdp.evaluate(
                "document.querySelector('#detail .description-edit-wrap "
                ".text-edit-trigger').click();"
                "document.querySelector('#detail .description-edit-wrap "
                ".ta-expand').click();performance.clearResourceTimings()")
            self.wait_js(
                "document.getElementById('taxOverlay').classList.contains('show')",
                message="第三次全屏编辑打开")
            self.paste_file("#taxPanel .tax-ta", "guide.md", "text/markdown",
                            b"# Guide\n\nBrowser E2E proof.\n")
            self.wait_js(
                "!document.querySelector('#taxPanel .tax-ta').value.includes('[上传中-') && "
                "document.querySelector('#taxPanel .tax-ta').value.includes('[guide.md](../assets/') && "
                "performance.getEntriesByType('resource').filter(entry => "
                "new URL(entry.name).pathname === '/api/upload').length >= 1",
                timeout=15, message="Markdown 文档上传并写入引用")
            self.assertEqual(self.upload_count(), 1,
                             "全屏编辑反复开关后一次粘贴只能发起一次上传")
            self.cdp.evaluate("document.querySelector('.tax-close').click()")
            self.wait_js(
                "!document.getElementById('taxOverlay').classList.contains('show') && "
                "document.querySelector(%s).readOnly === true" % json.dumps(inline),
                message="全屏文档保存")
            description = self.task_detail(tid)["text_fields"]["description"]["content"]
            self.assertEqual(description.count("[guide.md](../assets/"), 1)

            # 同一统一管线的 drop 分支也在浏览器内跑一遍，防止只有 paste 入口接线。
            self.cdp.evaluate(
                "document.querySelector('#detail .description-edit-wrap "
                ".text-edit-trigger').click();performance.clearResourceTimings()")
            self.wait_js("document.querySelector(%s).readOnly === false" %
                         json.dumps(inline), message="拖入前进入编辑态")
            self.drop_file("#detail .description-edit-wrap .ta-wrap", "drop.md",
                           "text/markdown", b"# Dropped\n")
            self.wait_js(
                "!document.querySelector(%s).value.includes('[上传中-') && "
                "document.querySelector(%s).value.includes('[drop.md](../assets/') && "
                "performance.getEntriesByType('resource').filter(entry => "
                "new URL(entry.name).pathname === '/api/upload').length >= 1" %
                (json.dumps(inline), json.dumps(inline)),
                timeout=15, message="Markdown 文档拖入并写入引用")
            self.assertEqual(self.upload_count(), 1, "一次文件拖入只能发起一次上传")
            self.cdp.evaluate(
                "document.querySelector(%s).dispatchEvent(new KeyboardEvent("
                "'keydown',{key:'Enter',bubbles:true,cancelable:true}))" %
                json.dumps(inline))
            self.wait_js("document.querySelector(%s).readOnly === true" %
                         json.dumps(inline), message="拖入文档保存")
            description = self.task_detail(tid)["text_fields"]["description"]["content"]
            self.assertEqual(description.count("[drop.md](../assets/"), 1)

        def test_unsupported_drop_inserts_path_without_upload(self):
            tid = self.create_task("拖入 ZIP")
            self.open_detail(tid)
            js = self.cdp.evaluate
            js("document.querySelector('#detail .description-edit-wrap .text-edit-trigger').click()")
            js("""window.messages=[]; window.alert=m=>messages.push(m);
                const realFetch=window.fetch;
                window.fetch=(url,opt)=>{
                  if(url!='/api/drop-path')return realFetch(url,opt);
                  const body=JSON.parse(opt.body);
                  const ok=body.name==='纸面 轻擦.zip' && body.size===3 &&
                    body.chunks[0]==='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';
                  return Promise.resolve(Response.json({ok,path:ok?'/tmp/纸面 轻擦.zip':''}));
                };
                performance.clearResourceTimings()""")
            target = "#detail .description-edit-wrap .ta-wrap"
            self.drop_file(target, "纸面 轻擦.zip", "application/zip", b"abc")
            self.wait_js("messages.length===1")
            self.assertIn("不支持的文件类型", js("messages[0]"))
            self.drop_file(target, "missing.zip", "application/zip", b"abc")
            self.wait_js("messages.length===2")
            self.assertIn("手动粘贴", js("messages[1]"))
            self.assertEqual(self.upload_count(), 0)
            js("""document.querySelector('#detail .description-edit-wrap textarea')
                .dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))""")
            self.wait_js("document.querySelector('#detail .description-edit-wrap textarea').readOnly")
            self.assertIn("/tmp/纸面 轻擦.zip", self.task_detail(tid)["text_fields"]["description"]["content"])
            js("window.beforeReload=true")
            self.cdp.call("Page.reload")
            self.wait_js("!window.beforeReload && !!document.querySelector('.card')")
            if not js("document.getElementById('overlay').classList.contains('show')"):
                self.open_detail(tid)
            self.wait_js("document.querySelector('#detail .description-edit-wrap textarea')?.value.includes('/tmp/纸面 轻擦.zip')")
            if os.environ.get("PINS_E2E_SCREENSHOT"):
                shot = self.cdp.call("Page.captureScreenshot", {"format": "png"})
                with open(os.environ["PINS_E2E_SCREENSHOT"], "wb") as image:
                    image.write(base64.b64decode(shot["data"]))

        def test_image_preview_long_image_zoom_and_original_size(self):
            assets = os.path.join(self.isolate_store, "assets")
            os.makedirs(assets, exist_ok=True)
            for name, width, height in (("long.png", 800, 14000), ("small.png", 64, 48)):
                with open(os.path.join(assets, name), "wb") as handle:
                    handle.write(_solid_png(width, height))
            tid = self.create_task("长截图缩放", desc=(
                "![长截图](../assets/long.png)\n\n![小图](../assets/small.png)"))
            self.open_detail(tid)
            self.wait_js("document.querySelector('#detail a.md-imga img').naturalHeight === 14000")
            self.pointer_click("#detail a.md-imga")
            self.wait_js("IMAGE_FIT !== null")
            for _ in range(13):
                self.pointer_click('#imageOverlay [data-image-zoom="in"]')
            self.assertEqual(self.cdp.evaluate("IMAGE_ZOOM"), 4.25)
            self.assertFalse(self.cdp.evaluate(
                'document.querySelector(\'#imageOverlay [data-image-zoom="in"]\').disabled'))
            self.capture_artifact("image-425-percent", capture_beyond_viewport=False)
            self.pointer_click("#imageOverlay [data-image-size]")
            self.assertEqual(self.cdp.evaluate("(() => {const p=document.querySelector('.image-preview');"
                "return [p.getBoundingClientRect().width,p.getBoundingClientRect().height];})()"), [800, 14000])
            self.assertEqual(self.cdp.evaluate("document.querySelector('[data-image-size]').textContent"), "适应窗口")
            self.cdp.evaluate("document.querySelector('.image-scroll').scrollTop=20000")
            self.assertTrue(self.cdp.evaluate("(() => {const p=document.querySelector('.image-preview').getBoundingClientRect();"
                "return p.bottom > 0 && p.bottom <= innerHeight;})()"))
            self.capture_artifact("image-original-bottom", capture_beyond_viewport=False)
            self.pointer_click("#imageOverlay [data-image-size]")
            self.assertEqual(self.cdp.evaluate("IMAGE_ZOOM"), 1)
            for _ in range(3):
                self.pointer_click('#imageOverlay [data-image-zoom="out"]')
            self.assertEqual(self.cdp.evaluate("IMAGE_ZOOM"), .5)
            self.pointer_click('#imageOverlay [data-image-step="1"]')
            self.wait_js("IMAGE_FIT !== null && document.querySelector('.image-preview').naturalWidth === 64")
            self.assertEqual(self.cdp.evaluate("IMAGE_ZOOM"), 1)
            self.assertEqual(self.cdp.evaluate("document.querySelector('.image-preview').getBoundingClientRect().width"), 64)
            self.pointer_click("#imageOverlay [data-image-close]")
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js("document.readyState === 'complete' && typeof DATA === 'object'")
            self.open_detail(tid)
            self.wait_js("document.querySelector('#detail a.md-imga img').naturalHeight === 14000")
            self.pointer_click("#detail a.md-imga")
            self.wait_js("IMAGE_FIT !== null")
            self.assertEqual(self.cdp.evaluate("IMAGE_ZOOM"), 1)
            self.cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": 375, "height": 812, "deviceScaleFactor": 1, "mobile": False})
            self.wait_js("innerWidth === 375")
            self.assertTrue(self.cdp.evaluate("(() => {const c=document.querySelector('.image-zoom-controls').getBoundingClientRect();"
                "const x=document.querySelector('.image-close').getBoundingClientRect();"
                "return c.left >= 0 && c.right < x.left && x.right <= innerWidth;})()"))
            self.capture_artifact("image-mobile-controls", capture_beyond_viewport=False)
            self.pointer_click("#imageOverlay [data-image-size]")
            self.assertAlmostEqual(self.cdp.evaluate("document.querySelector('.image-preview').getBoundingClientRect().width"), 800)
            self.pointer_click("#imageOverlay [data-image-close]")
            self.cdp.call("Emulation.clearDeviceMetricsOverride")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_fullscreen_description_close_saves_after_image_viewer(self):
            """全屏编辑期间点开预览里的图片浮层再关闭会触发"操作前先保存"，
            把内联编辑态提前收掉；✕ 就是全屏场景的保存，收起时仍必须把弹层里的最新内容
            落盘并刷新描述渲染。"""
            tid = self.create_task("全屏编辑 E2E", desc="# 问题\n第一段")
            self.open_detail(tid)
            inline = "#detail .description-edit-wrap textarea"
            tax_ta = "#taxPanel .tax-ta"
            focus_tax_end = ("(() => { const t = document.querySelector(%s); t.focus(); "
                             "t.selectionStart = t.selectionEnd = t.value.length; })()" %
                             json.dumps(tax_ta))
            self.pointer_click("#detail .description-edit-wrap .text-edit-trigger")
            self.wait_js("document.querySelector(%s).readOnly === false" %
                         json.dumps(inline), message="任务描述进入编辑态")
            # 先在内联框贴一张有尺寸的图，让分屏预览里有能点开浮层的图片。
            self.paste_file(inline, "viewer.png", "image/png", _solid_png(64, 48))
            self.wait_js(
                "!document.querySelector(%s).value.includes('[上传中-') && "
                "document.querySelector(%s).value.includes('![图片](../assets/')" %
                (json.dumps(inline), json.dumps(inline)),
                timeout=15, message="图片上传并写入 Markdown 引用")
            self.pointer_click("#detail .description-edit-wrap .ta-expand")
            self.wait_js(
                "document.getElementById('taxOverlay').classList.contains('show')",
                message="全屏编辑打开")
            self.cdp.evaluate(
                "document.querySelector('#taxPanel .tax-mode button[data-m=split]').click()")
            self.wait_js(
                "(document.querySelector('#taxPanel .tax-prev a.md-imga img')||{}).clientWidth > 0",
                message="分屏预览渲染出图片")
            self.cdp.evaluate(focus_tax_end)
            self.cdp.call("Input.insertText", {"text": "\n\nMARK-ONE"})
            self.wait_js("document.querySelector(%s).value.includes('MARK-ONE')" %
                         json.dumps(inline), message="弹层输入同步回内联框")
            self.cdp.evaluate("performance.clearResourceTimings()")
            requests = lambda path: self.cdp.evaluate(
                "performance.getEntriesByType('resource').filter(entry => "
                "new URL(entry.name).pathname === %s).length" % json.dumps(path))

            # 预览里点开图片浮层再用浮层自己的关闭按钮关掉：这个按钮在弹层之外，会命中
            # "操作前先保存"守卫，把内联编辑态提前收掉（只读 + 释放 guard），弹层却还开着。
            self.pointer_click("#taxPanel .tax-prev a.md-imga img")
            self.wait_js(
                "document.getElementById('imageOverlay').classList.contains('show')",
                message="图片浮层打开")
            self.pointer_click("#imageOverlay .image-close")
            self.wait_js(
                "!document.getElementById('imageOverlay').classList.contains('show') && "
                "document.querySelector(%s).readOnly === true" % json.dumps(inline),
                message="图片浮层关闭并触发了提前保存")
            self.assertEqual(requests("/api/text-commit"), 1)
            self.assertTrue(
                self.cdp.evaluate(
                    "document.getElementById('taxOverlay').classList.contains('show')"),
                "全屏弹层应仍然打开")

            # 弹层里继续输入，再点 ✕：✕ 就是保存，最新内容必须落盘并刷新描述渲染。
            self.cdp.evaluate(focus_tax_end)
            self.cdp.call("Input.insertText", {"text": "\n\nMARK-TWO"})
            self.pointer_click("#taxPanel .tax-close")
            self.wait_js(
                "!document.getElementById('taxOverlay').classList.contains('show') && "
                "document.querySelector(%s).readOnly === true" % json.dumps(inline),
                message="全屏编辑关闭")
            self.assertEqual(requests("/api/text-commit"), 2, "✕ 收起必须再提交一次")
            description = self.task_detail(tid)["text_fields"]["description"]["content"]
            rendered = self.cdp.evaluate(
                "document.querySelector('#detail .description-edit-wrap "
                ".existing-text-render').textContent")
            for mark in ("MARK-ONE", "MARK-TWO"):
                self.assertIn(mark, description, "关闭全屏后 %s 必须已落盘" % mark)
                self.assertIn(mark, rendered, "关闭全屏后描述渲染必须含 %s" % mark)

        def test_fullscreen_description_survives_detail_rebuild(self):
            """全屏编辑弹层绑定的是详情里的那个内联输入框。分屏预览里点任务
            引用会重建详情 DOM，弹层手里的就成了游离子树——之后 ✕ 收起照样保存成功，
            但渲染只落在游离节点上，页面停在旧内容。重建前必须先按 ✕ 的语义收起弹层。"""
            tid = self.create_task("全屏重建 E2E", desc="占位")
            # 描述里放一条指向自己的任务引用：点它会 openDetail(同一任务) 重建详情，
            # 且不发生可见的跨任务跳转，正是最隐蔽的那条路径。
            path = os.path.join(self.isolate_store, "tasks", tid + ".md")
            with open(path, encoding="utf-8") as handle:
                raw = handle.read()
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(raw.replace("占位", "# 问题\n第一段\n\n参见 " + tid))
            self.cdp.evaluate("load()", await_promise=True)
            self.open_detail(tid)
            inline = "#detail .description-edit-wrap textarea"
            self.pointer_click("#detail .description-edit-wrap .text-edit-trigger")
            self.wait_js("document.querySelector(%s).readOnly === false" %
                         json.dumps(inline), message="任务描述进入编辑态")
            self.pointer_click("#detail .description-edit-wrap .ta-expand")
            self.wait_js("document.getElementById('taxOverlay').classList.contains('show')",
                         message="全屏编辑打开")
            self.cdp.evaluate(
                "document.querySelector('#taxPanel .tax-mode button[data-m=split]').click()")
            self.wait_js(
                "[...document.querySelectorAll('#taxPanel .tax-prev a')]"
                ".some(a => a.textContent.trim() === %s)" % json.dumps(tid),
                message="分屏预览渲染出任务引用")
            self.cdp.evaluate(
                "(() => { const t = document.querySelector('#taxPanel .tax-ta'); t.focus(); "
                "t.selectionStart = t.selectionEnd = t.value.length; })()")
            self.cdp.call("Input.insertText", {"text": "\n\nMARK-REBUILD"})
            self.wait_js("document.querySelector(%s).value.includes('MARK-REBUILD')" %
                         json.dumps(inline), message="弹层输入同步回内联框")
            self.cdp.evaluate(
                "(() => { const link = [...document.querySelectorAll('#taxPanel .tax-prev a')]"
                ".find(a => a.textContent.trim() === %s); link.click(); })()" % json.dumps(tid))
            self.wait_js(
                "!document.getElementById('taxOverlay').classList.contains('show')",
                message="重建详情前先收起了全屏弹层")
            self.wait_js("curDetail && curDetail.id === %s" % json.dumps(tid),
                         message="详情仍停在同一任务")
            description = self.task_detail(tid)["text_fields"]["description"]["content"]
            self.assertIn("MARK-REBUILD", description, "收起弹层必须把内容落盘")
            self.wait_js(
                "document.querySelector('#detail .description-edit-wrap "
                ".existing-text-render').textContent.includes('MARK-REBUILD')",
                message="重建后的描述渲染必须是最新内容")
            self.capture_artifact("fullscreen-detail-rebuild")

        def test_drag_request_runs_during_animation_and_failure_restores_card(self):
            seed = self.create_task("归档列测试种子")
            self.assertTrue(_http_json(self.base_url, '/api/move',
                                      {'id': seed, 'status': 'archived'}).get('ok'))
            self.cdp.evaluate("load()", await_promise=True)
            self.cdp.evaluate("document.querySelector('.folded[data-status=\"archived\"]')?.click()")
            self.wait_js("!!document.querySelector('.col-body[data-status=\"archived\"]')")
            for refuse in (False, True):
                tid = self.create_task("启动时序：动画并行" if not refuse else "启动时序：失败回退")
                self.cdp.evaluate("""(() => {
                  window.__dragAnimate = animateCardIntoPlace;
                  window.__dragFetch = window.fetch;
                  window.__moveRequested = false;
                  window.__releaseDragAnimation = null;
                  animateCardIntoPlace = (...args) => {
                    const visual = window.__dragAnimate(...args);
                    return new Promise(resolve => {
                      window.__releaseDragAnimation = async () => {await visual; resolve();};
                    });
                  };
                  window.fetch = (path, options) => {
                    if (String(path) === '/api/move') {
                      window.__moveRequested = true;
                      if (%s) return Promise.resolve(new Response(JSON.stringify({ok:false,msg:'测试拒绝'})));
                    }
                    return window.__dragFetch(path, options);
                  };
                  return true;
                })()""" % json.dumps(refuse))
                try:
                    self.cdp.evaluate("""(() => {
                      const card=document.querySelector('.card[data-id=%s]');
                      const target=document.querySelector('.col-body[data-status="archived"]');
                      const data=new DataTransfer(); data.setData('text/plain',%s);
                      card.dispatchEvent(new DragEvent('dragstart',{bubbles:true,cancelable:true,dataTransfer:data}));
                      target.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:data}));
                      target.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:data}));
                      card.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:data}));
                      return true;
                    })()""" % (json.dumps(tid), json.dumps(tid)))
                    self.wait_js("window.__moveRequested && !!window.__releaseDragAnimation",
                                 message="move请求不等待落位动画")
                    if not refuse:
                        _wait_until(lambda: self.task_detail(tid).get('status') == 'archived',
                                    message="动画仍等待时后端已更新")
                    self.cdp.evaluate("window.__releaseDragAnimation(); true")
                    expected = 'backlog' if refuse else 'archived'
                    self.wait_js("document.querySelector('.col-body[data-status=%s] .card[data-id=%s]') !== null"
                                 % (json.dumps(expected), json.dumps(tid)), message="成功落列或失败回退")
                    shot_dir = os.environ.get('PINS_LAUNCH_SCREENSHOTS')
                    if shot_dir:
                        os.makedirs(shot_dir, exist_ok=True)
                        self.cdp.evaluate("document.querySelector('.card[data-id=%s]').scrollIntoView({block:'nearest',inline:'center'}); true"
                                          % json.dumps(tid))
                        shot = self.cdp.call('Page.captureScreenshot', {'format':'png'})
                        with open(os.path.join(shot_dir, 'rollback.png' if refuse else 'moved.png'), 'wb') as image:
                            image.write(base64.b64decode(shot['data']))
                finally:
                    self.cdp.evaluate("animateCardIntoPlace=window.__dragAnimate; window.fetch=window.__dragFetch; true")

        def test_card_drag_moves_task_through_real_board_handlers(self):
            tid = self.create_task("拖拽状态 E2E")
            self.cdp.evaluate(
                "document.querySelector('.folded[data-status=\"archived\"]')?.click()")
            self.wait_js(
                "document.querySelector('.col-body[data-status=\"archived\"]') !== null",
                message="归档列展开")
            expression = """
                (() => {
                  const card = document.querySelector('.card[data-id=%s]');
                  const target = document.querySelector('.col-body[data-status="archived"]');
                  if (!card || !target) throw new Error('drag endpoint missing');
                  const data = new DataTransfer();
                  data.setData('text/plain', %s);
                  card.dispatchEvent(new DragEvent('dragstart', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  }));
                  target.dispatchEvent(new DragEvent('dragover', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  }));
                  target.dispatchEvent(new DragEvent('drop', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  }));
                  card.dispatchEvent(new DragEvent('dragend', {
                    bubbles: true, dataTransfer: data
                  }));
                  return true;
                })()
            """ % (json.dumps(tid), json.dumps(tid))
            self.assertTrue(self.cdp.evaluate(expression))
            _wait_until(lambda: self.task_detail(tid).get("status") == "archived",
                        timeout=10, message="拖拽状态写入 daemon")

        def test_card_delete_hides_card_before_response_and_restores_on_failure(self):
            # 确认删除后卡片立刻离场，不等 /api/remove；失败时回到原位。
            # 把 /api/remove 挂起在页面里，才能观察「请求在途」这一刻。
            self.cdp.evaluate("""
                (() => {
                  window.__realFetch = window.__realFetch || window.fetch;
                  window.__removeGate = null;
                  window.__alerts = [];
                  window.alert = msg => window.__alerts.push(String(msg));
                  window.fetch = (path, opt) => {
                    if (String(path) !== '/api/remove') return window.__realFetch(path, opt);
                    return new Promise(resolve => {
                      window.__removeGate = fail => resolve(fail
                        ? new Response(JSON.stringify({ok: false, msg: '模拟删除失败'}))
                        : window.__realFetch(path, opt));
                    });
                  };
                  return true;
                })()
            """)
            card = lambda tid: "document.querySelector('.card[data-id=%s]')" % json.dumps(tid)

            def task_exists(tid):
                try:
                    return bool(self.task_detail(tid).get("id"))
                except urllib.error.HTTPError as exc:
                    if exc.code == 404:
                        return False
                    raise

            def delete_via_card(tid):
                self.cdp.evaluate("%s.querySelector('.del').click()" % card(tid))
                self.wait_js("!!document.querySelector('.taskActionModal [data-act=\"confirm\"]')",
                             message="删除确认框出现")
                self.cdp.evaluate(
                    "document.querySelector('.taskActionModal [data-act=\"confirm\"]').click()")
                self.wait_js("typeof window.__removeGate === 'function'",
                             message="/api/remove 已发出并被挂起")

            try:
                failed = self.create_task("删除失败回原位 E2E")
                delete_via_card(failed)
                self.wait_js("%s === null" % card(failed), message="请求在途时卡片已离场")
                # 在途期间的心跳刷新不能把卡片画回来
                self.cdp.evaluate("load()", await_promise=True)
                self.assertTrue(self.cdp.evaluate("%s === null" % card(failed)))
                self.capture_artifact("delete-optimistic-pending")
                self.cdp.evaluate("window.__removeGate(true)")
                self.wait_js("%s !== null" % card(failed), message="失败后卡片回到原位")
                self.wait_js("window.__alerts.length === 1")
                self.assertTrue(task_exists(failed))

                kept = self.create_task("删除成功 E2E")
                self.cdp.evaluate("window.__removeGate = null")
                delete_via_card(kept)
                self.wait_js("%s === null" % card(kept))
                self.cdp.evaluate("window.__removeGate(false)")
                _wait_until(lambda: not task_exists(kept),
                            timeout=10, message="daemon 删除任务")
                self.cdp.evaluate("load()", await_promise=True)
                self.assertTrue(self.cdp.evaluate("%s === null" % card(kept)))
            finally:
                self.cdp.evaluate("window.fetch = window.__realFetch; true")

        def test_idea_drag_zones_split_reorder_and_merge(self):
            """灵感卡中段是合并落点、上下边缘仍是插入排序，两条路径都写进 daemon。"""
            ids = []
            for text in ("合并源灵感", "合并目标灵感"):
                created = _http_json(self.base_url, "/api/create", {
                    "status": "idea", "desc": text,
                })
                self.assertTrue(created.get("ok"), created)
                ids.append(created["msg"])
            source, target = ids
            self.cdp.evaluate("load()", await_promise=True)
            # 同套件内的折叠用例可能把灵感列留在折叠态，这里自带展开前置
            self.cdp.evaluate(
                "document.querySelector('.col.folded.s-idea')?.click()")
            self.wait_js(
                "document.querySelector('.col.s-idea:not(.folded)') !== null",
                message="灵感列已展开")
            self.wait_js(
                "[%s, %s].every(id => document.querySelector('.idea-card[data-id=\"' + id + '\"]'))"
                % (json.dumps(source), json.dumps(target)),
                message="两张新建灵感卡就绪")

            # dragover 落在卡片上下边缘时只生成插入标记，不进入合并态
            zones = self.cdp.evaluate("""
                (() => {
                  const src = document.querySelector('.idea-card[data-id=%s]');
                  const tgt = document.querySelector('.idea-card[data-id=%s]');
                  const body = tgt.closest('.col-body');
                  const data = new DataTransfer();
                  data.setData('text/plain', %s);
                  src.dispatchEvent(new DragEvent('dragstart', {
                    bubbles: true, cancelable: true, dataTransfer: data
                  }));
                  const probe = y => {
                    body.dispatchEvent(new DragEvent('dragover', {
                      bubbles: true, cancelable: true, dataTransfer: data,
                      clientX: tgt.getBoundingClientRect().left + 20, clientY: y
                    }));
                    return [!!document.querySelector('.idea-merge-target'),
                            !!document.querySelector('.idea-insert')];
                  };
                  const r = tgt.getBoundingClientRect();
                  return {edge: probe(r.top + 2), center: probe(r.top + r.height / 2)};
                })()
            """ % (json.dumps(source), json.dumps(target), json.dumps(source)))
            self.assertEqual(zones["edge"], [False, True])
            self.assertEqual(zones["center"], [True, False])

            # 光圈类名是瞬时的，用 MutationObserver 记录，避免靠轮询窗口碰运气
            self.cdp.evaluate("""
                (() => {
                  window.__fx = [];
                  new MutationObserver(list => {
                    for (const m of list) {
                      const el = m.target;
                      if (!el.classList || !el.dataset) continue;
                      for (const name of ['paste-armed', 'paste-arrived']) {
                        if (el.classList.contains(name)) window.__fx.push(el.dataset.id + ':' + name);
                      }
                    }
                  }).observe(document.body, {subtree: true, attributes: true, attributeFilter: ['class']});
                  return true;
                })()
            """)
            self.assertTrue(self.cdp.evaluate("""
                (() => {
                  const src = document.querySelector('.idea-card[data-id=%s]');
                  const tgt = document.querySelector('.idea-card[data-id=%s]');
                  const body = tgt.closest('.col-body');
                  const data = new DataTransfer();
                  data.setData('text/plain', %s);
                  const r = tgt.getBoundingClientRect();
                  const at = name => new DragEvent(name, {
                    bubbles: true, cancelable: true, dataTransfer: data,
                    clientX: r.left + 20, clientY: r.top + r.height / 2
                  });
                  body.dispatchEvent(at('dragover'));
                  body.dispatchEvent(at('drop'));
                  src.dispatchEvent(new DragEvent('dragend', {bubbles: true, dataTransfer: data}));
                  return true;
                })()
            """ % (json.dumps(source), json.dumps(target), json.dumps(source))))

            _wait_until(
                lambda: "合并源灵感" in self.task_detail(target).get("body", ""),
                timeout=10, message="源灵感正文并入目标")
            self.assertIn("合并目标灵感", self.task_detail(target)["body"])
            # 合并是一次正文更新，目标随之回到灵感列普通区顶部
            self.wait_js(
                "document.querySelector('.col-body[data-status=\"idea\"] "
                ".idea-card:not(.pinned)').dataset.id === {0}".format(
                    json.dumps(target)),
                message="合并后的目标卡回到普通区顶部")
            self.wait_js(
                "!DATA.tasks.some(task => task.id === {0}) && "
                "document.querySelector('.idea-card[data-id={0}]') === null".format(
                    json.dumps(source)),
                message="源灵感卡已删除")
            # 成功反馈走卡内四拍效果（与卡片直接粘贴同一条管线），不弹底部 toast
            self.wait_js(
                "window.__fx.includes({0} + ':paste-armed') && "
                "window.__fx.includes({0} + ':paste-arrived')".format(
                    json.dumps(target)),
                message="目标卡走完点亮与归位光圈")
            self.assertNotIn("合并", self.cdp.evaluate(
                "document.querySelector('#toast').textContent") or "")

        def test_edge_column_preferences_survive_filters_and_reload(self):
            js = self.cdp.evaluate

            def reload_board():
                js("window.beforeReload=true")
                self.cdp.call("Page.reload")
                self.wait_js("!window.beforeReload && !!document.querySelector('.col.s-archived')")

            def check(idea, archived):
                self.assertEqual(js("""['idea','archived'].map(status =>
                    document.querySelector('.col.s-'+status).classList.contains('folded'))"""),
                    [idea, archived])

            js("localStorage.removeItem('pins-col-folded')")
            reload_board()
            check(False, False)
            js("FILTERS.repo.set('__none');render()")
            check(False, False)
            js("document.querySelector('.s-idea .fold-btn').click();FILTERS.repo.set('__all');render()")
            check(True, False)
            reload_board()
            check(True, False)
            js("setSearch('no-such-edge-result')")
            check(True, False)
            js("document.querySelector('.col.folded.s-idea').click()")
            self.assertEqual(js("searchQ"), "no-such-edge-result")
            check(False, False)
            js("setSearch('');document.querySelector('.s-archived .fold-btn').click()")
            reload_board()
            check(False, True)
            js("FILTERS.status.set('archived');render()")
            self.assertTrue(js("!!document.querySelector('.col.s-archived:not(.folded)')"))
            js("FILTERS.status.set('__all');render()")
            check(False, True)
            js("document.querySelector('.col.folded.s-archived').click()")
            reload_board()
            check(False, False)
            screenshot_path = os.environ.get("PINS_E2E_SCREENSHOT", "").strip()
            if screenshot_path:
                self.cdp.call("Emulation.setDeviceMetricsOverride", {
                    "width": 2000, "height": 800, "deviceScaleFactor": 1, "mobile": False})
                try:
                    shot = self.cdp.call("Page.captureScreenshot", {"format": "png"})
                finally:
                    self.cdp.call("Emulation.clearDeviceMetricsOverride")
                with open(screenshot_path, "wb") as image:
                    image.write(base64.b64decode(shot["data"]))

        def test_folded_idea_rail_accepts_file_drop_without_expanding(self):
            created = _http_json(self.base_url, "/api/create", {
                "status": "idea", "desc": "折叠测试初始灵感",
            })
            self.assertTrue(created.get("ok"), created)
            self.cdp.evaluate("load()", await_promise=True)
            self.wait_js(
                "document.querySelector('.col.s-idea .fold-btn') !== null",
                message="灵感列可折叠")
            backlog_x = self.cdp.evaluate(
                "document.querySelector('.col.s-backlog').getBoundingClientRect().x")
            self.cdp.evaluate("document.querySelector('.col.s-idea .fold-btn').click()")
            rail = self.cdp.evaluate("""(() => {
              const el=document.querySelector('.col.folded.s-idea');
              const rect=el.getBoundingClientRect(), slot=el.parentElement.getBoundingClientRect();
              const backlog=document.querySelector(".col.s-backlog").getBoundingClientRect();
              return [rect.width, backlog.left-rect.right, rect.height-slot.height, el.querySelector('.fcnt').textContent];
            })()""")
            self.assertEqual(rail, [56, 12, 0, "1"])
            self.cdp.evaluate("document.querySelector('.col.folded.s-idea').click()")
            self.wait_js("document.querySelector('.col.s-idea .fold-btn') !== null",
                         message="点击竖条后展开")
            self.cdp.evaluate("document.querySelector('.col.s-idea .fold-btn').click()")

            performance_marker = self.upload_count()
            self.drop_file(".col.folded.s-idea", "drop-proof.txt",
                           "text/plain", b"folded idea drop proof\n")
            self.wait_js(
                "document.querySelector('.col.folded.s-idea .fcnt')?.textContent === '2' && "
                "document.querySelector('.col.folded.s-idea')?.classList.contains('pasted')",
                message="拖入后保持折叠并刷新计数与光圈")

            self.assertEqual(
                self.cdp.evaluate(
                    "document.querySelector('.col.s-backlog').getBoundingClientRect().x"),
                backlog_x,
            )
            self.assertEqual(self.upload_count(), performance_marker + 1)
            self.assertEqual(
                self.cdp.evaluate(
                    "DATA.tasks.filter(task => task.is_idea).length"), 2)
            self.assertEqual(
                self.cdp.evaluate("document.querySelector('#toast').textContent"),
                "✓ 已记下",
            )

            self.cdp.evaluate("document.querySelector('.col.folded.s-idea').focus()")
            self.assertTrue(self.cdp.evaluate(
                "document.querySelector('.col.folded.s-idea .rail-add').offsetWidth > 0"))
            self.cdp.evaluate("document.querySelector('.col.folded.s-idea .rail-add').click()")
            self.wait_js("document.activeElement.matches('.s-idea .idea-quick textarea')",
                         message="从竖条快速新增时展开并聚焦输入框")

        def test_created_card_pending_retry_and_timing(self):
            log = os.path.join(self.isolate_store, ".logs", "ui.log")
            for mode in ("slow", "failure", "race"):
                with self.subTest(mode=mode):
                    self.cdp.evaluate("""
                        (() => {
                          document.getElementById("resetFilters").click();
                          const mode=%s, original=window.fetch;
                          const test=window.__createTest={original,posts:0,reads:0};
                          const gate=new Promise(resolve=>test.release=resolve);
                          window.fetch=async(path,opt)=>{
                            if(path==="/api/create"){
                              test.posts++;test.op=JSON.parse(opt.body).operation_id;
                            }
                            if(path==="/api/tasks"){
                              if(!opt?.headers?.["X-Pins-Create"]){
                                if(mode!=="race")await gate;
                              }else if(++test.reads===1){
                                if(mode==="failure")return new Response("{}",{status:503});
                                if(mode==="slow")await new Promise(r=>setTimeout(r,3000));
                                if(mode==="race")await gate;
                              }
                            }
                            return original(path,opt);
                          };
                          document.querySelector(".col.s-backlog .add-card").click();
                          const title=document.querySelector(".add-form .af-title");
                          title.value="待办反馈 "+mode;
                          title.dispatchEvent(new InputEvent("input",{bubbles:true}));
                          document.querySelector(".add-form .af-ok").click();
                        })()
                    """ % json.dumps(mode))
                    try:
                        self.wait_js("document.querySelector('.created-pending')?.textContent.includes('已创建') && !document.querySelector('.add-form')")
                        op = self.cdp.evaluate("__createTest.op")
                        if mode == "failure":
                            self.wait_js("document.querySelector('.created-pending button')?.hidden===false")
                            self.cdp.evaluate("document.querySelector('.created-pending button').click()")
                        elif mode == "race":
                            self.cdp.evaluate("load()", await_promise=True)
                        else:
                            self.cdp.evaluate("BOARD_SHAPE='';render()")
                            self.assertTrue(self.cdp.evaluate(
                                "document.querySelector('.created-pending strong')?.textContent==='待办反馈 slow'"))
                        self.wait_js("!document.querySelector('.created-pending') && "
                                     "DATA.tasks.filter(t=>t.title===%s).length===1" %
                                     json.dumps("待办反馈 " + mode))
                        self.assertEqual(self.cdp.evaluate("__createTest.posts"), 1)
                    finally:
                        self.cdp.evaluate("window.fetch=__createTest.original;__createTest.release()")
                    def trace_ready():
                        with open(log, encoding="utf-8") as handle:
                            lines = [line for line in handle if "op=" + op in line]
                        return (any("phase=create" in line and "write_ms=" in line for line in lines)
                                and any("phase=tasks" in line and "board_ms=" in line for line in lines)
                                and any("result=shown" in line and "frame_ms=" in line for line in lines)
                                and (mode != "failure" or any("refresh_error" in line for line in lines)))
                    _wait_until(trace_ready, message="创建、列表与浏览器计时关联")
                    self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_new_task_filter_conflict_modal_and_recovery_toast(self):
            title = "筛选冲突 E2E"
            self.cdp.evaluate("""
                (() => {
                  window.__filterConflictErrors = [];
                  window.addEventListener('error', event =>
                    window.__filterConflictErrors.push(String(event.error || event.message)));
                  const original = console.error;
                  console.error = (...args) => {
                    window.__filterConflictErrors.push(args.map(String).join(' '));
                    original.apply(console, args);
                  };
                  if (curDetail) closeDetail();
                  document.getElementById('toast').classList.remove('show');
                  document.getElementById('resetFilters').click();
                  FILTERS.prio.set('P0');
                  saveFilters(); renderPills(); render();
                  document.querySelector('.col.s-backlog .add-card').click();
                })()
            """)
            self.wait_js(
                "document.querySelector('.add-form .af-prio-pill')?.textContent === 'P0'",
                message="优先级筛选预填进新任务")

            self.cdp.evaluate("""
                (() => {
                  const title = document.querySelector('.add-form .af-title');
                  title.value = %s;
                  title.dispatchEvent(new InputEvent('input', {bubbles:true}));
                  document.querySelector('.add-form .af-prio-pill').click();
                  document.querySelector('.add-form .af-ok').click();
                })()
            """ % json.dumps(title))
            self.wait_js(
                "document.querySelector('.filterConflictModal') !== null",
                message="筛选冲突弹窗显示")
            modal = self.cdp.evaluate("""
                (() => {
                  const box = document.querySelector('.filterConflictModal .delModalBox');
                  return {
                    width: box.getBoundingClientRect().width,
                    title: box.querySelector('.delModalTitle').textContent,
                    body: box.querySelector('.delModalBody').textContent,
                    buttons: [...box.querySelectorAll('button')].map(button => button.textContent),
                    focus: document.activeElement && document.activeElement.textContent,
                  };
                })()
            """)
            self.assertAlmostEqual(modal["width"], 330, delta=0.5)
            self.assertEqual(modal["title"], "新任务会被筛选隐藏")
            self.assertEqual(
                modal["body"], "不满足「优先级：P0」，创建后不显示在当前看板。")
            self.assertEqual(modal["buttons"], ["返回修改", "创建"])
            self.assertEqual(modal["focus"], "创建")
            self.capture_artifact("filter-conflict-modal")

            # Esc 只退回表单，不创建卡片，并把焦点交还给标题输入框。
            self.cdp.evaluate("""
                document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {
                  key:'Escape', bubbles:true, cancelable:true
                }))
            """)
            self.wait_js(
                "document.querySelector('.filterConflictModal') === null && "
                "document.activeElement?.classList.contains('af-title')",
                message="Esc 返回新建表单")
            self.assertFalse(self.cdp.evaluate(
                "DATA.tasks.some(task => task.title === %s)" % json.dumps(title)))

            self.cdp.evaluate("document.querySelector('.add-form .af-ok').click()")
            self.wait_js(
                "document.querySelector('.filterConflictModal') !== null",
                message="筛选冲突弹窗再次显示")
            self.cdp.evaluate(
                "document.querySelector('.filterConflictModal button.primary').click()")
            self.wait_js(
                "document.querySelector('#toast.show.has-act .toast-act')?.textContent === '清除筛选'",
                timeout=15, message="创建后显示可操作回执")
            toast = self.cdp.evaluate("""
                (() => {
                  const toast = document.getElementById('toast');
                  return {
                    message: toast.firstChild.nodeValue,
                    action: toast.querySelector('.toast-act').textContent,
                    pointerEvents: getComputedStyle(toast).pointerEvents,
                    visibleCard: !!document.querySelector('.card[data-id="' +
                      DATA.tasks.find(task => task.title === %s).id + '"]'),
                  };
                })()
            """ % json.dumps(title))
            self.assertEqual(
                toast["message"], "✓ 已创建 · 被「优先级：P0」筛选隐藏")
            self.assertEqual(toast["action"], "清除筛选")
            self.assertEqual(toast["pointerEvents"], "auto")
            self.assertFalse(toast["visibleCard"])
            self.capture_artifact("filter-conflict-toast")

            self.cdp.evaluate("document.querySelector('#toast .toast-act').click()")
            self.wait_js(
                "prioSel === '__all' && "
                "document.querySelector('.card[data-id=\"' + "
                "DATA.tasks.find(task => task.title === %s).id + '\"]') !== null && "
                "!document.getElementById('toast').classList.contains('show') && "
                "getComputedStyle(document.getElementById('toast')).pointerEvents === 'none'" %
                json.dumps(title),
                message="清除筛选后新卡出现")
            self.assertEqual(self.cdp.evaluate("window.__filterConflictErrors"), [])

        def test_detail_project_switch_to_repo_without_remote(self):
            root = os.path.join(self.browser_root, "project-switch")
            os.makedirs(root)
            source = os.path.join(root, "pins")
            target = os.path.join(root, "DemoApp")
            for path in (source, target):
                subprocess.run(["git", "init", "-q", path], check=True)
            subprocess.run(["git", "-C", source, "remote", "add", "origin",
                            "git@example.com:team/pins.git"], check=True)
            tid = self.create_task("提取视频和图片的字幕")
            other = self.create_task("DemoApp 项目选择参照")
            original = self.create_task("Pins 项目选择参照")
            for task, path in ((tid, source), (other, target), (original, source)):
                self.assertTrue(_http_json(self.base_url, "/api/fields",
                                          {"id": task, "worktree": path})["ok"])
            self.cdp.evaluate("load()", await_promise=True)
            self.open_detail(tid)

            def select_project(name):
                self.pointer_click("#d-repo-pick")
                option = '#ddMenu .opt[data-v="%s"]' % name
                self.wait_js("document.querySelector('#ddMenu').classList.contains('show') && "
                             "document.querySelector(%s) !== null" % json.dumps(option))
                self.pointer_click(option)
                self.wait_js("document.querySelector('#d-repo-pick')?.textContent.includes(%s)" %
                             json.dumps(name), message="项目切换为 " + name)
                self.wait_js("DATA.tasks.find(t=>t.id===%s)?.repo===%s" %
                             (json.dumps(tid), json.dumps(name)))

            self.assertIn("pins", self.cdp.evaluate(
                "document.querySelector('#d-repo-pick').textContent"))
            select_project("DemoApp")
            self.assertEqual(self.task_detail(tid)["repo"], "DemoApp")
            self.assertFalse(self.task_detail(tid).get("repo_url"))
            self.assertIn("DemoApp", self.cdp.evaluate(
                "document.querySelector('.card[data-id=%s] .repo-meta').textContent" % tid))
            self.capture_artifact("project-switch-demo-app")
            select_project("pins")
            self.assertEqual(self.task_detail(tid)["repo_url"],
                             "git@example.com:team/pins.git")
            select_project("DemoApp")
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js("document.readyState==='complete' && typeof DATA==='object' && "
                         "DATA.tasks.some(t=>t.id===%s && t.repo==='DemoApp')" % json.dumps(tid))
            self.cdp.evaluate("openDetail(%s)" % json.dumps(tid), await_promise=True)
            self.wait_js("document.querySelector('#d-repo-pick')?.textContent.includes('DemoApp')")
            self.wait_js("document.querySelector('#detail').getAnimations().length === 0")
            self.capture_artifact("project-switch-refreshed")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_detail_title_editor_saves_through_browser(self):
            tid = self.create_task("字段编辑 E2E")
            self.open_detail(tid)
            wrap = "#detail .text-edit-wrap[data-kind='title']"
            self.cdp.evaluate(
                "document.querySelector(%s + ' .text-edit-trigger').click()" %
                json.dumps(wrap))
            self.wait_js(
                "document.querySelector(%s + ' input').readOnly === false" %
                json.dumps(wrap), message="标题进入编辑态")
            self.cdp.evaluate("""
                (() => {
                  const input = document.querySelector(%s + ' input');
                  input.value = '字段编辑已保存';
                  input.dispatchEvent(new InputEvent('input', {bubbles: true}));
                  input.dispatchEvent(new KeyboardEvent('keydown', {
                    key: 'Enter', bubbles: true, cancelable: true
                  }));
                })()
            """ % json.dumps(wrap))
            self.wait_js(
                "document.querySelector(%s + ' input').readOnly === true" %
                json.dumps(wrap), message="标题保存完成")
            _wait_until(lambda: self.task_detail(tid).get("title") == "字段编辑已保存",
                        timeout=10, message="标题写入 daemon")

        def test_search_snippets_and_responsive_find_header(self):
            tid = self.create_task("关键词居中验收", "前文" * 30 + "大白话" + "后文" * 30 + "大白话")
            short = self.create_task("短前文验收", "短 大白话" + "后文" * 30)
            self.cdp.evaluate("closeDetail();setSearch('大白话')")
            self.wait_js("SEARCH_HITS?.has(%s) && !!document.querySelector('.card[data-id=\"%s\"] .hit mark')" % (json.dumps(tid), tid))
            geometry = self.cdp.evaluate("""(() => {
              const hit=document.querySelector('.card[data-id="%s"] .hit');
              const s=hit.querySelector('.hit-text').getBoundingClientRect();
              const m=hit.querySelector('mark').getBoundingClientRect();
              const pre=hit.querySelector('.pre'),post=hit.querySelector('.post');
              const count=getComputedStyle(hit.querySelector('.hit-count'));
              const short=document.querySelector('.card[data-id="%s"] .hit');
              return {keyword:hit.querySelector('mark').textContent,
                visible:m.left>=s.left && m.right<=s.right,
                centerError:Math.abs((m.left+m.right-s.left-s.right)/2),
                preClipped:pre.scrollWidth>pre.clientWidth,postClipped:post.scrollWidth>post.clientWidth,
                direction:getComputedStyle(pre).direction,
                capsule:{color:count.color,bg:count.backgroundColor,radius:count.borderRadius},
                shortRedistributes:short.querySelector('.pre').clientWidth<short.querySelector('.post').clientWidth};
            })()""" % (tid, short))
            self.assertEqual(geometry["keyword"], "大白话")
            self.assertTrue(geometry["visible"], geometry)
            self.assertLess(geometry["centerError"], 2, geometry)
            self.assertTrue(geometry["preClipped"] and geometry["postClipped"], geometry)
            self.assertTrue(geometry["shortRedistributes"], geometry)
            self.assertEqual(geometry["direction"], "rtl")
            self.assertEqual(geometry["capsule"], {"color": "rgb(124, 74, 3)", "bg": "rgb(253, 230, 138)", "radius": "9px"})
            self.cdp.evaluate("document.querySelector('.card[data-id=\"%s\"] .hit').click()" % tid)
            self.wait_js("!!document.querySelector('.d-head .d-find input')")
            self.wait_js("document.querySelector('#detail').getAnimations().every(a=>a.playState==='finished')")
            self.assertTrue(self.cdp.evaluate("!!document.querySelector('.d-find-close')"))
            wide = self.cdp.evaluate("""(() => {
              const head=document.querySelector('.d-head').getBoundingClientRect();
              const crumb=document.querySelector('.d-head .crumb').getBoundingClientRect();
              const find=document.querySelector('.d-find').getBoundingClientRect();
              const actions=document.querySelector('.d-head-actions').getBoundingClientRect();
              return {height:head.height,sameRow:find.top>=head.top && find.bottom<=head.bottom,
                ordered:find.left>=crumb.right-0.5 && find.right<=actions.left+0.5,
                leftGap:find.left-crumb.right,
                background:getComputedStyle(document.querySelector('.d-find')).backgroundColor,
                shadow:getComputedStyle(document.querySelector('.d-find')).boxShadow,
                inputHeight:document.querySelector('.d-find input').getBoundingClientRect().height,
                positions:{crumbRight:crumb.right,findLeft:find.left,findRight:find.right,actionsLeft:actions.left}};
            })()""")
            self.assertEqual(wide["height"], 58)
            self.assertEqual(wide["inputHeight"], 26)
            self.assertTrue(wide["sameRow"] and wide["ordered"], wide)
            self.assertEqual(wide["leftGap"], 24, wide)
            self.assertEqual(wide["background"], "rgb(246, 245, 242)")
            self.assertNotEqual(wide["shadow"], "none")
            shot_dir = os.environ.get("PINS_SEARCH_V2_SCREENSHOTS")
            if shot_dir:
                os.makedirs(shot_dir, exist_ok=True)
                with open(os.path.join(shot_dir, "wide.png"), "wb") as fh:
                    fh.write(base64.b64decode(self.cdp.call("Page.captureScreenshot", {"format": "png"})["data"]))
            try:
                self.cdp.call("Emulation.setDeviceMetricsOverride", {"width": 800, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
                self.wait_js("document.querySelector('.d-head').getBoundingClientRect().height>58")
                narrow = self.cdp.evaluate("""(() => {
                  const h=document.querySelector('.d-head').getBoundingClientRect();
                  const f=document.querySelector('.d-find').getBoundingClientRect();
                  const a=document.querySelector('.d-head-actions').getBoundingClientRect();
                  return {secondRow:f.top>=a.bottom,inside:f.left>=h.left && f.right<=h.right,
                    leftGap:f.left-h.left};
                })()""")
                self.assertTrue(narrow["secondRow"] and narrow["inside"], narrow)
                self.assertEqual(narrow["leftGap"], 20, narrow)
                self.assertLess(self.cdp.evaluate("document.querySelector('.title-find-text').getBoundingClientRect().height"), 40)
                if shot_dir:
                    with open(os.path.join(shot_dir, "narrow.png"), "wb") as fh:
                        fh.write(base64.b64decode(self.cdp.call("Page.captureScreenshot", {"format": "png"})["data"]))
            finally:
                self.cdp.call("Emulation.clearDeviceMetricsOverride")
            self.cdp.evaluate("document.querySelector('.d-find-close').click()")
            self.wait_js("!document.querySelector('.d-find-slot') && !document.querySelector('#detail mark.sm') && !!curDetail && searchQ==='大白话'")
            self.cdp.evaluate("openDetail(%s,{q:searchQ})" % json.dumps(tid), await_promise=True)
            self.wait_js("!!document.querySelector('.d-find input')")
            self.cdp.evaluate("""(() => {
              const input=document.querySelector('.d-find input');input.value='';
              input.dispatchEvent(new InputEvent('input',{bubbles:true}));
            })()""")
            self.wait_js("!!document.querySelector('.d-find') && !document.querySelector('#detail mark.sm') && curDetail.find.q==='' && searchQ==='大白话'")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-find-count').textContent"), "— / —")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-head').getBoundingClientRect().height"), 58)
            self.cdp.evaluate("document.querySelector('.d-close').click()")
            self.wait_js("!curDetail && searchQ==='大白话'")
            self.cdp.evaluate("setSearch('')")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_chat_pull_updates_stale_sidebar_turn_count(self):
            tid = self.create_task("交互轮次同步验收")
            self.start_task(tid, "codex-cli", "turn-count-e2e-session")
            chat_dir = os.path.join(self.isolate_store, "chats")
            os.makedirs(chat_dir, exist_ok=True)
            with open(os.path.join(chat_dir, tid + ".jsonl"), "w") as fh:
                for n in range(3):
                    for kind in ("say", "reply"):
                        fh.write(json.dumps({
                            "kind": kind, "ts": "2026-11-03T01:0%d:00Z" % n,
                            "text": ("问题" if kind == "say" else "答复") + str(n + 1),
                            "tool": "codex-cli",
                        }, ensure_ascii=False) + "\n")
            # 模拟详情先返回旧快照，随后对话接口完成同步。
            self.cdp.evaluate("""window.__turnCountApi=api;
              api=async function(path,...args){
                const data=await window.__turnCountApi(path,...args);
                if(path.startsWith('/api/task?')){data.turns=0;data.chat_turns=0;}
                return data;
              };""")
            try:
                for _ in range(2):
                    self.cdp.evaluate("closeDetail();openDetail(%s)" % json.dumps(tid),
                                      await_promise=True)
                    self.cdp.evaluate("setDetailView('chat')", await_promise=True)
                    self.wait_js("curDetail.data.turns===3 && document.querySelector('#d-turns').textContent==='3 轮›'")
                    self.assertEqual(self.cdp.evaluate("document.querySelectorAll('.cturn').length"), 3)
                    self.assertEqual(self.cdp.evaluate("document.querySelector('[data-view=chat] .cnt').textContent"), "3 轮")
                    self.cdp.evaluate("setDetailView('log')", await_promise=True)
                    self.cdp.evaluate("document.querySelector('#d-turns').click()")
                    self.wait_js("curDetail.view==='chat'")
                # 合法的 0 轮也应覆盖旧值；失败响应不能把已有轮次归零。
                self.cdp.evaluate("""api=async()=>({count:0,turns:[]});
                  curDetail.chatLoaded=false;curDetail.chatRequest=null;
                  fetchDetailChat(curDetail.data)""", await_promise=True)
                self.assertEqual(self.cdp.evaluate("curDetail.data.turns"), 0)
                self.cdp.evaluate("""api=async()=>{throw new Error('offline')};
                  curDetail.data.turns=7;
                  curDetail.chatLoaded=false;curDetail.chatRequest=null;
                  fetchDetailChat(curDetail.data)""", await_promise=True)
                self.assertEqual(self.cdp.evaluate("curDetail.data.turns"), 7)
                self.cdp.evaluate("""api=window.__turnCountApi;
                  curDetail.chatLoaded=false;curDetail.chatRequest=null;
                  setDetailView('chat')""", await_promise=True)
                time.sleep(0.3)  # 等详情展开动画结束后留截图，避免半透明过渡帧。
                path = os.environ.get("PINS_TURNS_SCREENSHOT")
                if path:
                    shot = self.cdp.call("Page.captureScreenshot", {"format": "png"})
                    with open(path, "wb") as fh:
                        fh.write(base64.b64decode(shot["data"]))
            finally:
                self.cdp.evaluate("api=window.__turnCountApi;delete window.__turnCountApi")

        def test_search_locates_chat_folds_and_preserves_query_on_close(self):
            tid = self.create_task("搜索定位验收", "普通描述，不含待搜索词。")
            self.start_task(tid, "codex-cli", "search-e2e-session")
            chat_dir = os.path.join(self.isolate_store, "chats")
            os.makedirs(chat_dir, exist_ok=True)
            entries = [
                {"kind": "say", "ts": "2026-09-18T01:00:00Z", "text": "请核对搜索行为", "tool": "codex-cli"},
                {"kind": "ack", "ts": "2026-09-18T01:00:01Z", "text": "先读上下文\n折叠声明中的 orbitneedle", "tool": "codex-cli"},
                {"kind": "beat", "ts": "2026-09-18T01:00:02Z", "text": "折叠心跳中的 orbitneedle", "tool": "codex-cli"},
                {"kind": "reply", "ts": "2026-09-18T01:00:03Z", "text": "\n\n".join(["这是用于核对长回复定位的段落。"] * 24) + "\n\n最后的 orbitneedle", "tool": "codex-cli"},
            ]
            with open(os.path.join(chat_dir, tid + ".jsonl"), "w") as fh:
                for entry in entries:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.cdp.evaluate("closeDetail();setSearch('orbitneedle')")
            self.wait_js("SEARCH_HITS?.get(%s)?.first.field === 'chat'" % json.dumps(tid))
            selector = '.card[data-id="%s"] .hit' % tid
            self.cdp.evaluate("document.querySelector(%s).click()" % json.dumps(selector))
            self.wait_js("curDetail?.view === 'chat' && curDetail?.find?.marks?.length === 3")
            self.assertEqual(self.cdp.evaluate("document.querySelectorAll('.fold-wrap.open').length"), 2)
            self.assertEqual(self.cdp.evaluate("document.querySelectorAll('.rep-inner.clamp').length"), 0)
            self.cdp.evaluate("document.querySelector('.d-find-prev').click()")
            self.wait_js("curDetail.find.index === 2 && !!document.querySelector('.rep-inner mark.cur')")
            geometry = self.cdp.evaluate("""(() => {
              const r=document.querySelector('mark.cur').getBoundingClientRect();
              const b=document.querySelector('.d-find').getBoundingClientRect();
              return {visible:r.top>b.bottom && r.bottom<innerHeight,
                insideHead:!!document.querySelector('.d-head .d-find'),
                headHeight:document.querySelector('.d-head').getBoundingClientRect().height};
            })()""")
            self.assertTrue(geometry["visible"], geometry)
            self.assertTrue(geometry["insideHead"], geometry)
            self.assertEqual(geometry["headHeight"], 58)
            self.cdp.evaluate("openDetail(%s)" % json.dumps(tid), await_promise=True)
            self.wait_js("curDetail?.find?.index === 2 && curDetail.find.marks.length === 3")
            self.cdp.evaluate("""(() => {
              const input=document.querySelector('.d-find input');input.focus();
              input.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
            })()""")
            self.assertEqual(self.cdp.evaluate("curDetail.find.index"), 0)
            self.cdp.evaluate("document.querySelector('.d-find input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',shiftKey:true,bubbles:true}))")
            self.assertEqual(self.cdp.evaluate("curDetail.find.index"), 2)
            shot = self.cdp.call("Page.captureScreenshot", {"format": "png"})
            path = os.environ.get("PINS_SEARCH_SCREENSHOT")
            if path:
                with open(path, "wb") as fh:
                    fh.write(base64.b64decode(shot["data"]))
            self.cdp.evaluate("setDetailView('log')", await_promise=True)
            self.cdp.evaluate("window.__hitsBefore=SEARCH_HITS;requestSearch()")
            self.wait_js("SEARCH_HITS!==window.__hitsBefore && curDetail.view==='log' && !document.querySelector('.d-find [data-section=chat]').disabled")
            self.assertEqual(self.cdp.evaluate("getComputedStyle(document.querySelector('.d-find [data-section=chat] b')).color"), "rgb(15, 118, 110)")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-head').getBoundingClientRect().height"), 58)
            shot_dir = os.environ.get("PINS_SEARCH_V2_SCREENSHOTS")
            if shot_dir:
                os.makedirs(shot_dir, exist_ok=True)
                with open(os.path.join(shot_dir, "view-chip.png"), "wb") as fh:
                    fh.write(base64.b64decode(self.cdp.call("Page.captureScreenshot", {"format": "png"})["data"]))
            self.cdp.evaluate("document.querySelector('.d-find [data-section=chat]').click()")
            self.wait_js("curDetail.view==='chat' && curDetail.find.marks.length===3")
            self.cdp.evaluate("""(() => {
              const input=document.querySelector('.d-find input');input.focus();
              input.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
            })()""")
            self.wait_js("!document.querySelector('.d-find') && !document.querySelector('#detail mark.sm') && searchQ==='orbitneedle' && !!curDetail")
            self.cdp.evaluate("closeDetail();setSearch('')")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_search_view_switch_keeps_find_dimensions(self):
            tid = self.create_task("查找浮层尺寸验收", "启动正文第一处。\n\n启动正文第二处。")
            self.start_task(tid, "codex-cli", "search-size-e2e")
            with open(os.path.join(self.isolate_store, "tasks", tid + ".md"), "a") as fh:
                fh.write("\n- 2026-09-18 10:00:00 codex-cli: milestone · 启动检查\n\n第二次启动检查。\n")
            chat_dir = os.path.join(self.isolate_store, "chats")
            os.makedirs(chat_dir, exist_ok=True)
            with open(os.path.join(chat_dir, tid + ".jsonl"), "w") as fh:
                for entry in [
                    {"kind": "say", "ts": "2026-09-18T01:00:00Z", "text": "请检查尺寸", "tool": "codex-cli"},
                    {"kind": "reply", "ts": "2026-09-18T01:00:01Z", "text": "启动完成。" * 15, "tool": "codex-cli"},
                ]:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self.cdp.evaluate("closeDetail();setSearch('启动')")
            self.wait_js("SEARCH_HITS?.get(%s)?.field_counts.chat === 15" % json.dumps(tid))
            self.cdp.evaluate("openDetail(%s,{q:searchQ})" % json.dumps(tid), await_promise=True)
            self.wait_js("curDetail?.find?.hits?.length === 19 && curDetail.chatLoaded")
            self.assertEqual(self.cdp.evaluate("[...document.querySelectorAll('.d-find [data-section] b')].map(b=>Number(b.textContent))"), [2, 2, 15])
            self.wait_js("document.querySelector('#detail').getAnimations().every(a=>a.playState==='finished')")
            measure = """(() => Object.fromEntries(['.d-find','.d-find input','.d-find-nav','.d-find .seg','.d-find-close'].map(s=>{
              const r=document.querySelector(s).getBoundingClientRect();return [s,[r.x,r.y,r.width,r.height]];
            })))()"""
            shot_dir = os.environ.get("PINS_SEARCH_V2_SCREENSHOTS")
            try:
                for width in (1440, 1000, 800):
                    self.cdp.call("Emulation.setDeviceMetricsOverride", {"width": width, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
                    before = self.cdp.evaluate(measure)
                    for view, count in (("chat", 17), ("log", 4), ("chat", 17), ("log", 4)):
                        self.cdp.evaluate("document.querySelector('.d-find [data-section=%s]').click()" % view)
                        self.wait_js("curDetail.view===%s && curDetail.find.marks.length===%d" % (json.dumps(view), count))
                        self.assertEqual(self.cdp.evaluate(measure), before, (width, view))
                        self.assertEqual(self.cdp.evaluate("document.querySelector('.d-find-count').textContent"), "5 / 19" if view == "chat" else "3 / 19")
                        if shot_dir and width == 1440:
                            os.makedirs(shot_dir, exist_ok=True)
                            with open(os.path.join(shot_dir, "fixed-" + view + ".png"), "wb") as fh:
                                fh.write(base64.b64decode(self.cdp.call("Page.captureScreenshot", {"format": "png"})["data"]))
            finally:
                self.cdp.call("Emulation.clearDeviceMetricsOverride")
            self.cdp.evaluate("document.querySelector('.d-find [data-section=body]').click()")
            for step in range(1, 20):
                index = step % 19
                self.cdp.evaluate("findNext(1)", await_promise=True)
                state = self.cdp.evaluate("({index:curDetail.find.index,total:curDetail.find.hits.length,section:document.querySelector('.d-find .on')?.dataset.section,visible:!!document.querySelector('#detail mark.cur')})")
                self.assertEqual(state, {"index": index, "total": 19, "section": "body" if index < 2 else "log" if index < 4 else "chat", "visible": True})
            self.cdp.evaluate("findNext(-1)", await_promise=True)
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-find-count').textContent"), "19 / 19")
            self.cdp.evaluate("document.querySelector('.d-find [data-section=log]').click()")
            self.wait_js("curDetail.find.index===2 && curDetail.view==='log'")
            self.cdp.evaluate("for(let i=0;i<3;i++)document.querySelector('.d-find-next').click()")
            self.wait_js("curDetail.find.index===5 && curDetail.view==='chat' && !!document.querySelector('.cturn mark.cur')")
            for view, index in (("log", 2), ("chat", 4)):
                self.cdp.evaluate("document.querySelector('.sec-progress .seg [data-view=%s]').click()" % view)
                self.wait_js("curDetail.view===%s && curDetail.find.index===%d" % (json.dumps(view), index))
            # 输入仅影响详情；重绘和看板搜索响应都不能覆盖本地关键词。
            self.cdp.evaluate("const inp=document.querySelector('.d-find input');inp.value='启动完成';inp.dispatchEvent(new InputEvent('input',{bubbles:true}))")
            self.wait_js("curDetail.find.hits.length===15 && curDetail.find.hits.every(h=>h.section==='chat')")
            self.assertEqual(self.cdp.evaluate("searchQ"), "启动")
            self.cdp.evaluate("openDetail(%s)" % json.dumps(tid), await_promise=True)
            self.wait_js("curDetail.chatLoaded && curDetail.find.hits.length===15")
            self.cdp.evaluate("window.__hitsBefore=SEARCH_HITS;requestSearch()")
            self.wait_js("SEARCH_HITS!==window.__hitsBefore")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-find input').value"), "启动完成")
            # 对话响应尚未返回时再次输入，晚到数据只补齐最新查询，不恢复旧词。
            self.cdp.evaluate("""closeDetail();window.__findRealApi=api;
              api=async(...args)=>{const result=await window.__findRealApi(...args);
                if(args[0].startsWith('/api/chat?'))await new Promise(resolve=>window.__releaseFindChat=resolve);
                return result;};""")
            try:
                self.cdp.evaluate("openDetail(%s,{q:'启动完成'})" % json.dumps(tid), await_promise=True)
                self.wait_js("typeof window.__releaseFindChat==='function'")
                self.cdp.evaluate("const field=document.querySelector('.d-find input');field.value='正文';field.dispatchEvent(new InputEvent('input',{bubbles:true}))")
                self.wait_js("curDetail.find.hits.length===2 && curDetail.find.hits.every(h=>h.section==='body')")
                self.cdp.evaluate("window.__releaseFindChat()")
                self.wait_js("curDetail.chatLoaded")
                self.assertEqual(self.cdp.evaluate("({q:curDetail.find.q,total:curDetail.find.hits.length,view:curDetail.view,board:searchQ})"), {"q": "正文", "total": 2, "view": "log", "board": "启动"})
            finally:
                self.cdp.evaluate("window.__releaseFindChat?.();api=window.__findRealApi;delete window.__releaseFindChat;delete window.__findRealApi")
            self.cdp.evaluate("closeDetail();setSearch('')")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_search_body_navigation_zero_state_and_deep_link(self):
            tid = self.create_task("needle 标题", "第一处 Needle。\n\n第二处 need**le**。")
            url = self.base_url + "/?task=" + tid + "&q=needle"
            self.cdp.call("Page.navigate", {"url": url})
            self.wait_js("curDetail?.find?.marks?.length === 3")
            self.assertFalse(self.cdp.evaluate("new URL(location.href).searchParams.has('q')"))
            self.cdp.evaluate("document.querySelector('.d-find-next').click()")
            self.assertEqual(self.cdp.evaluate("curDetail.find.index"), 1)
            self.cdp.evaluate("""(() => {
              const input=document.querySelector('.d-find input');input.value='doesnotexist';
              input.dispatchEvent(new InputEvent('input',{bubbles:true}));
            })()""")
            self.wait_js("document.querySelector('.d-find').classList.contains('find-empty') && document.querySelector('.d-find-count').textContent==='0 处'")
            self.assertEqual(self.cdp.evaluate("document.querySelector('.d-head').getBoundingClientRect().height"), 58)
            self.cdp.evaluate("setSearch('')")
            self.wait_js("!document.querySelector('.d-find')")
            self.cdp.call("Page.navigate", {"url": url})
            self.wait_js("curDetail?.find?.marks?.length === 3")
            self.cdp.evaluate("closeDetail();setSearch('')")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_search_document_log_and_idea_targets(self):
            tid = self.create_task("附件搜索", "[reportneedle.md](../assets/reportneedle.md)")
            self.start_task(tid, "codex-cli", "search-doc-e2e")
            task_path = os.path.join(self.isolate_store, "tasks", tid + ".md")
            with open(task_path, "a") as fh:
                fh.write("\n- 2026-09-18 10:00:00 codex-cli: milestone · 普通摘要\n\n折叠正文中的 logneedle。\n")
            self.cdp.evaluate("closeDetail();setSearch('reportneedle')")
            self.wait_js("SEARCH_HITS?.get(%s)?.fields.includes('关联文档')" % json.dumps(tid))
            self.cdp.evaluate("openDetail(%s,{q:searchQ,at:{field:'关联文档'}})" % json.dumps(tid), await_promise=True)
            self.wait_js("!!document.querySelector('.doc-side-name mark.cur')")
            self.assertFalse(self.cdp.evaluate("!!document.querySelector('mark.cur').closest('.collapsed')"))
            self.cdp.evaluate("const input=document.querySelector('.d-find input');input.value='logneedle';input.dispatchEvent(new InputEvent('input',{bubbles:true}))")
            self.wait_js("!!document.querySelector('.tl.open .tl-b mark.cur')")
            self.cdp.evaluate("closeDetail();setSearch('')")
            idea = _http_json(self.base_url, "/api/create", {"status": "idea", "desc": "灵感中的 ideaneedle"})
            self.assertTrue(idea.get("ok"), idea)
            self.cdp.evaluate("setSearch('ideaneedle');openDetail(%s,{q:'ideaneedle'})" % json.dumps(idea["msg"]), await_promise=True)
            self.wait_js("!!document.querySelector('.idea-detail-content mark.cur')")
            self.assertTrue(self.cdp.evaluate("document.querySelector('.d-find [data-section=chat]').disabled && document.querySelector('.d-find [data-section=log]').disabled"))
            self.cdp.evaluate("closeDetail();setSearch('')")
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_zz_browser_has_no_uncaught_errors(self):
            self.assertEqual(self.cdp.evaluate("window.__e2eErrors"), [])

        def test_unknown_legacy_tool_has_no_brand_or_resume_capability(self):
            state = self.cdp.evaluate("""(() => ({
              legacy:parseTool('trae'),resume:resumeTool('trae'),
              icon:toolPickImg('trae'),public:parseTool('trae-cli')
            }))()""")
            self.assertEqual(state['legacy'], {'brand':'','label':'trae','surface':''})
            self.assertEqual(state['resume'], '')
            self.assertEqual(state['icon'], '')
            self.assertEqual(state['public']['brand'], 'trae')
            self.assertEqual(state['public']['surface'], 'cli')

        def test_draft_tool_detection_states(self):
            js = self.cdp.evaluate
            self.wait_js("!!taskDraftBody()")
            js("""window.realToolApi=api;
                window.nextProbe=()=>new Promise(resolve=>window.answerProbe=resolve);
                window.answerTools=(tools,status='ready')=>answerProbe({
                  available_tools:tools,tool_status:status,tool_checked_at:status==='ready'?Date.now()/1000:0,tool_ttl:300});
                api=(path,...args)=>path.startsWith('/api/agent-tools')?nextProbe():realToolApi(path,...args);
                toolCheckedAt=0;toolExpiry=0;DATA.available_tools=[];
                showAddForm(taskDraftBody(),'backlog');
            """)
            try:
                self.wait_js("document.querySelector('.af-tool-state')?.textContent==='正在检测工具…'")
                js("""const input=document.querySelector('.af-title');input.value='工具检测草稿';
                    input.dispatchEvent(new Event('input'));answerTools([],'error')""")
                self.wait_js("!!document.querySelector('.af-tool-state button')")
                self.pointer_click(".af-tool-state button")
                self.wait_js("document.querySelector('.af-tool-state')?.textContent==='正在检测工具…'")
                js("answerTools(['claude-code-cli','codex-cli'])")
                self.wait_js("!!document.querySelector('button.af-tool-pill')")
                self.pointer_click("button.af-tool-pill")
                self.assertEqual(js("[...document.querySelectorAll('#ddMenu .opt')].map(e=>e.dataset.v)"),
                                 ["claude-code-cli", "codex-cli"])
                self.capture_artifact("draft-two-installed-tools")
                self.pointer_click('#ddMenu [data-v="claude-code-cli"]')
                js("detectTools(true);answerTools(['codex-cli'])")
                self.wait_js("document.querySelector('.af-tool-pill')?.getAttribute('aria-label')==='Codex CLI'")
                self.assertEqual(js("document.querySelector('.af-tool-pill img').getBoundingClientRect().width"), 15)
                self.assertEqual(js("document.querySelector('.af-title').value"), "工具检测草稿")
                self.assertEqual(js("JSON.parse(sessionStorage.getItem(TASK_DRAFT_STORAGE_KEY)).owner_tool"), "")
                self.pointer_click(".af-ok")
                self.wait_js("DATA.tasks.some(t=>t.title==='工具检测草稿'&&t.owner_tool==='codex-cli')")
                js("detectTools(true);answerTools([])")
                self.wait_js("toolStatus==='ready'&&!DATA.available_tools.length")
                js("""showAddForm(taskDraftBody(),'backlog');
                    const title=document.querySelector('.af-title');title.value='零工具待办';
                    title.dispatchEvent(new Event('input'))""")
                self.assertFalse(js("!!document.querySelector('.af-tool-pill,.af-tool-state')"))
                self.pointer_click(".af-ok")
                self.wait_js("DATA.tasks.some(t=>t.title==='零工具待办'&&!t.owner_tool)")
            finally:
                js("api=realToolApi;document.querySelector('.af-cancel')?.click();detectTools(true)", await_promise=True)

        def test_trae_cli_tool_picker_identity_survives_refresh(self):
            self.wait_js("Array.isArray(DATA.available_tools)")
            self.cdp.evaluate("detectTools()", await_promise=True)
            expected = ["claude-code-cli", "codex-cli", "trae-cli", "agy-cli"]
            self.assertEqual(self.cdp.evaluate("DATA.available_tools"), expected)

            def open_picker():
                self.cdp.evaluate(
                    "pickToolAndLaunch('p-browser-proof',document.body,'execute',"
                    "DATA.available_tools,'选择 AI 工具','card')")
                self.wait_js(
                    "document.getElementById('ddMenu').classList.contains('show') && "
                    "document.querySelectorAll('#ddMenu .opt').length === 4",
                    message="四工具选择器显示")
                return self.cdp.evaluate("""
                    (() => {
                      const menu=document.getElementById('ddMenu');
                      const mr=menu.getBoundingClientRect();
                      return {
                        items:[...menu.querySelectorAll('.opt')].map(opt=>({
                          value:opt.dataset.v,
                          text:(opt.querySelector(':scope > span')||opt).textContent.trim(),
                          icon:opt.querySelector('img')?.getAttribute('src')||''
                        })),
                        rect:{left:mr.left,top:mr.top,right:mr.right,bottom:mr.bottom,
                              width:mr.width,height:mr.height},
                        viewport:{width:innerWidth,height:innerHeight}
                      };
                    })()
                """)

            state = open_picker()
            self.assertEqual([item["value"] for item in state["items"]], expected)
            self.assertEqual(state["items"][2]["text"], "trae-cli")
            self.assertEqual(state["items"][2]["icon"], "/icons/trae.png")
            self.assertEqual(state["items"][3]["text"], "Antigravity CLI")
            self.assertEqual(state["items"][3]["icon"], "/icons/agy.png")
            self.assertNotIn("traex-cli", json.dumps(state, ensure_ascii=False))
            self.assertGreater(state["rect"]["width"], 200)
            self.assertGreater(state["rect"]["height"], 100)
            self.assertGreaterEqual(state["rect"]["left"], 0)
            self.assertLessEqual(state["rect"]["right"], state["viewport"]["width"])
            self.assertGreaterEqual(state["rect"]["top"], 0)
            self.assertLessEqual(state["rect"]["bottom"], state["viewport"]["height"])
            shot = self.cdp.call("Page.captureScreenshot", {"format": "png"})
            screenshot = base64.b64decode(shot["data"])
            self.assertGreater(len(screenshot), 1000)
            screenshot_path = os.environ.get("PINS_E2E_SCREENSHOT", "").strip()
            if screenshot_path:
                with open(screenshot_path, "wb") as image:
                    image.write(screenshot)

            self.cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": """
                window.__pinsBrowserErrors=[];
                addEventListener('error',e=>window.__pinsBrowserErrors.push(String(e.message)));
                addEventListener('unhandledrejection',e=>window.__pinsBrowserErrors.push(String(e.reason)));
            """})
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js(
                "document.readyState === 'complete' && typeof DATA === 'object' && "
                "Array.isArray(DATA.available_tools)",
                timeout=15, message="刷新后看板加载")
            self.cdp.evaluate("detectTools()", await_promise=True)
            refreshed = open_picker()
            self.assertEqual([item["value"] for item in refreshed["items"]], expected)
            self.assertEqual(self.cdp.evaluate("window.__pinsBrowserErrors"), [])

        def test_trae_cli_card_and_detail_keep_terminal_identity(self):
            tid = self.create_task("TRAE CLI 展示 E2E", owner_tool="trae-cli")
            self.start_task(tid, "trae-cli", "thread-trae-display")
            selector = ".card[data-id={}]".format(json.dumps(tid))

            card = self.cdp.evaluate("""
                (() => {
                  const chip=document.querySelector(%s + ' .run-meta .toolx');
                  if(!chip)return null;
                  const rect=chip.getBoundingClientRect();
                  return {title:chip.title,brand:!!chip.querySelector('img.tbimg'),
                          terminal:!!chip.querySelector('svg.sfc'),
                          width:rect.width,height:rect.height};
                })()
            """ % json.dumps(selector))
            self.assertEqual(card["title"], "trae-cli · CLI")
            self.assertTrue(card["brand"])
            self.assertTrue(card["terminal"])
            self.assertGreater(card["width"], card["height"])

            self.open_detail(tid)
            detail = self.cdp.evaluate("""
                (() => {
                  const tool=document.querySelector('#detail .agent-tool');
                  return {label:tool?.querySelector('.agent-tool-label')?.textContent,
                          brand:!!tool?.querySelector('img.tbimg'),
                          terminal:!!tool?.querySelector('svg.sfc')};
                })()
            """)
            self.assertEqual(detail["label"], "trae-cli")
            self.assertTrue(detail["brand"])
            self.assertTrue(detail["terminal"])

            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js(
                "document.readyState === 'complete' && "
                "document.querySelector(%s + ' .run-meta .toolx svg.sfc') !== null" %
                json.dumps(selector), timeout=15,
                message="刷新后卡片仍保留 trae-cli terminal 图标")
            self.open_detail(tid)
            self.assertEqual(
                self.cdp.evaluate(
                    "document.querySelector('#detail .agent-tool-label').textContent"),
                "trae-cli")

        def test_launch_error_replaces_stale_session_with_retry_entry(self):
            tid = self.create_task("已有会话重开失败 E2E", owner_tool="codex-cli")
            self.start_task(tid, "codex-cli", "thread-before-retry")
            task_path = os.path.join(self.isolate_store, "tasks", tid + ".md")
            with open(task_path, encoding="utf-8") as handle:
                source = handle.read()
            marker = "session_id: thread-before-retry\n"
            self.assertIn(marker, source)
            source = source.replace(
                marker,
                marker
                + "launch_state: error\n"
                + "launch_error: Agent 已退出，但没有建立任务会话\n"
                + "launch_tool: codex-cli\n"
                + "launch_at: 2026-09-04 14:39:25\n",
                1,
            )
            with open(task_path, "w", encoding="utf-8") as handle:
                handle.write(source)

            self.cdp.evaluate("load()", await_promise=True)
            card_selector = ".card[data-id={}]".format(json.dumps(tid))
            self.wait_js(
                "document.querySelector(%s + ' .launch-retry') !== null" %
                json.dumps(card_selector), message="卡片展示启动失败")
            self.open_detail(tid)
            detail = self.cdp.evaluate("""
                (() => ({
                  alert:document.querySelector('#detail #d-launch-alert')?.textContent.trim(),
                  alertTitle:document.querySelector('#detail #d-launch-alert')?.getAttribute('aria-label'),
                  session:document.querySelector('#detail .agent-session-id')?.textContent.trim() || '',
                  restore:!!document.querySelector('#detail #d-agent-session-menu')
                }))()
            """)
            self.assertEqual(detail["alert"], "!启动失败")
            self.assertIn("查看 Agent 启动失败详情", detail["alertTitle"])
            self.assertEqual(detail["session"], "")
            self.assertFalse(detail["restore"])

            self.pointer_click("#detail #d-launch-alert")
            self.wait_js(
                "document.querySelector('#ddMenu.launch-failure-menu.show') !== null",
                message="启动失败诊断面板打开")
            diagnostic = self.cdp.evaluate("""
                (() => ({
                  text:document.querySelector('#ddMenu .launch-diagnostic-body')?.textContent,
                  retryLabel:document.querySelector('#ddMenu #d-retry-current')?.getAttribute('aria-label'),
                  retryName:document.querySelector('#ddMenu #d-retry-current .nm')?.textContent.trim(),
                  focused:document.activeElement?.id,
                  switches:Array.from(document.querySelectorAll('#ddMenu [data-switch-tool]'))
                    .map(button => button.textContent.trim()),
                  rect:(() => { const r=document.querySelector('#ddMenu').getBoundingClientRect();
                    return {left:r.left,top:r.top,right:r.right,bottom:r.bottom}; })(),
                  viewport:{width:innerWidth,height:innerHeight}
                }))()
            """)
            self.assertEqual(
                diagnostic["text"], "Agent 已退出，但没有建立任务会话")
            self.assertEqual(diagnostic["retryLabel"], "重试 Codex CLI")
            self.assertEqual(diagnostic["retryName"], "Codex CLI")
            # 打开弹层后焦点自动落在主体上，回车即重试
            self.assertEqual(diagnostic["focused"], "d-retry-current")
            self.assertGreaterEqual(len(diagnostic["switches"]), 1)
            self.assertGreaterEqual(diagnostic["rect"]["left"], 0)
            self.assertGreaterEqual(diagnostic["rect"]["top"], 0)
            self.assertLessEqual(
                diagnostic["rect"]["right"], diagnostic["viewport"]["width"])
            self.assertLessEqual(
                diagnostic["rect"]["bottom"], diagnostic["viewport"]["height"])
            # 点 ▾ 后「切换到」列表原地展开
            self.pointer_click("#ddMenu #d-switch-toggle")
            self.wait_js(
                "document.querySelector('#ddMenu .launch-switch-list.open') !== null",
                message="切换列表展开")
            state = self.launch_menu_state()
            self.assertEqual(state["expanded"], "true")
            self.assertEqual(state["focused"], "d-switch-toggle")
            # 主体：↻ 重试 ｜ logo 工具名；aria-label 与可见文字一致，不再有 title 悬停提示和 ↵ 徽标
            self.assertEqual(state["verb"], "重试")
            self.assertTrue(state["sep"])
            self.assertTrue(state["logo"])
            self.assertFalse(state["kbd"])
            self.assertIsNone(state["mainTitle"])
            self.assertEqual(state["mainText"].replace(" ", ""), "重试CodexCLI")
            # 列表：表头「切换到」，role=menu/menuitem，每项只有 logo + 名称，且排除本次失败的工具
            self.assertEqual(state["listRole"], "menu")
            self.assertEqual(state["header"], "切换到")
            self.assertEqual(
                [(item["tool"], item["text"]) for item in state["items"]],
                [("claude-code-cli", "Claude Code CLI"), ("trae-cli", "trae-cli"),
                 ("agy-cli", "Antigravity CLI")])
            self.assertTrue(all(item["role"] == "menuitem" and item["logo"]
                                for item in state["items"]))
            # 展开后弹层重新定位，仍在视口内
            self.assert_menu_inside_viewport(state)
            self.capture_artifact("launch-error-with-stale-session")

            # 键盘：↓ / ↑ 在列表里移动高亮
            self.press_key("ArrowDown")
            self.assertEqual([i["hl"] for i in self.launch_menu_state()["items"]], [True, False, False])
            self.press_key("ArrowDown")
            self.assertEqual([i["hl"] for i in self.launch_menu_state()["items"]], [False, True, False])
            self.press_key("ArrowUp")
            self.assertEqual([i["hl"] for i in self.launch_menu_state()["items"]], [True, False, False])
            # Esc 第一次只收起列表并把焦点还给 ▾，第二次才关弹层并把焦点还给「启动失败」胶囊
            self.press_key("Escape")
            state = self.launch_menu_state()
            self.assertTrue(state["open"])
            self.assertFalse(state["listOpen"])
            self.assertEqual(state["expanded"], "false")
            self.assertEqual(state["focused"], "d-switch-toggle")
            self.assertEqual([i["hl"] for i in state["items"]], [False, False])
            self.press_key("Escape")
            self.wait_js(
                "document.querySelector('#ddMenu.launch-failure-menu.show') === null",
                message="弹层关闭")
            self.assertEqual(
                self.cdp.evaluate("document.activeElement?.id"), "d-launch-alert")
            # 再次点 ▾ 两下：展开后再点一次即收起
            self.pointer_click("#detail #d-launch-alert")
            self.wait_js("document.querySelector('#ddMenu.launch-failure-menu.show') !== null")
            self.pointer_click("#ddMenu #d-switch-toggle")
            self.assertTrue(self.launch_menu_state()["listOpen"])
            self.pointer_click("#ddMenu #d-switch-toggle")
            self.assertFalse(self.launch_menu_state()["listOpen"])
            self.cdp.evaluate("closeDD()")

            self.cdp.evaluate("closeDetail()")
            self.cdp.call("Page.reload", {"ignoreCache": True})
            self.wait_js(
                "document.readyState === 'complete' && "
                "document.querySelector(%s + ' .launch-retry') !== null" %
                json.dumps(card_selector), timeout=15,
                message="刷新后卡片仍展示启动失败")
            self.open_detail(tid)
            self.assertTrue(
                self.cdp.evaluate(
                    "document.querySelector('#detail #d-launch-alert') !== null && "
                    "document.querySelector('#detail #d-agent-session-menu') === null"))

        def open_launch_menu(self, tid):
            self.open_detail(tid)
            self.wait_js("document.querySelector('#detail #d-launch-alert') !== null",
                         message="详情展示启动失败胶囊")
            self.pointer_click("#detail #d-launch-alert")
            self.wait_js(
                "document.querySelector('#ddMenu.launch-failure-menu.show') !== null",
                message="启动失败诊断面板打开")
            return self.launch_menu_state()

        def test_code_update_reloads_open_detail_and_reopens_same_task(self):
            """开着详情抽屉也要吃到代码热更新，刷新后由 ?task= 重开同一任务；
            菜单打开等真有现场时继续推迟。"""
            tid = self.create_task("开着详情吃热更新 E2E")
            self.open_detail(tid)
            self.wait_js("curDetail?.id === %s" % json.dumps(tid), message="详情打开")
            self.cdp.evaluate("ddFor='probe';window.__beforeReload=1;"
                              "onHeartbeat({boot_mtime:BOOT_MTIME+1})")
            time.sleep(0.5)
            self.assertEqual(self.cdp.evaluate("window.__beforeReload"), 1)
            self.cdp.evaluate("ddFor=null;onHeartbeat({boot_mtime:BOOT_MTIME+1})")
            self.wait_js("window.__beforeReload === undefined && document.readyState === 'complete' "
                         "&& curDetail?.id === %s" % json.dumps(tid), timeout=15,
                         message="整页刷新后重开同一详情")
            self.cdp.evaluate("closeDetail()")

        def test_missing_task_branch_offers_fresh_start_from_card_and_detail(self):
            """任务分支只在原电脑上：卡片重试和详情重试都要弹「从主干重新开始」确认。

            第一次 /api/launch 打到真实后端（真的判定分支缺失并回 fix），确认后的
            第二次带 fresh_branch 的请求只记录不放行，避免在验收机上真开终端。"""
            repo_parent = tempfile.mkdtemp(prefix="pins-e2e-fresh-")
            repo = os.path.join(repo_parent, "repo")
            subprocess.run(["git", "init", "-q", repo], check=True)
            for args in (["config", "user.email", "t@e.com"], ["config", "user.name", "T"],
                         ["commit", "-q", "--allow-empty", "-m", "base"]):
                subprocess.run(["git", "-C", repo] + args, check=True)
            try:
                tid = self.create_task("分支只在原电脑 E2E", owner_tool="claude-code-cli")
                branch = "repo_" + tid
                self.mark_launch_error(tid, "旧失败", tool="claude-code-cli")
                task_path = os.path.join(self.isolate_store, "tasks", tid + ".md")
                with open(task_path, encoding="utf-8") as handle:
                    source = handle.read()
                source = source.replace("status: backlog", "status: doing", 1).replace(
                    "launch_state: error", "launch_state: error\nworktree: {}\nbranch: {}".format(
                        os.path.join(repo_parent, branch), branch), 1)
                with open(task_path, "w", encoding="utf-8") as handle:
                    handle.write(source)
                self.cdp.evaluate("""
                    window.__launchBodies=[];
                    if(!window.__realFetch)window.__realFetch=window.fetch;
                    window.fetch=(url,opt)=>{
                      if(String(url).includes('/api/launch')){
                        const body=JSON.parse(opt.body);window.__launchBodies.push(body);
                        if(body.fresh_branch){
                          const reply=()=>new Response(JSON.stringify({ok:true,msg:'ok'}),
                            {headers:{'Content-Type':'application/json'}});
                          if(!window.__holdFresh)return Promise.resolve(reply());
                          return new Promise(r=>{window.__releaseFresh=()=>{window.__holdFresh=false;r(reply());};});
                        }
                      }
                      return window.__realFetch(url,opt);
                    };
                """)
                self.cdp.evaluate("load()", await_promise=True)
                card = ".card[data-id={}]".format(json.dumps(tid))
                self.wait_js("document.querySelector(%s + ' .launch-retry') !== null" %
                             json.dumps(card), message="卡片展示启动失败")

                # 入口一：卡片「启动失败」→ 选工具
                self.pointer_click(card + " .launch-retry")
                self.wait_js("document.querySelector('#ddMenu .opt[data-v=\"claude-code-cli\"]') !== null",
                             message="卡片重试弹出工具选择")
                self.pointer_click('#ddMenu .opt[data-v="claude-code-cli"]')
                self.wait_js("document.querySelector('.taskActionModal .delModalTitle')?.textContent === '从主干重新开始？'",
                             message="卡片重试弹出从主干重新开始确认")
                self.capture_artifact("fresh-branch-confirm-from-card")
                self.assertIn(branch, self.cdp.evaluate(
                    "document.querySelector('.taskActionModal .delModalBody').textContent"))
                # 确认后的请求故意悬挂：页面必须在后端返回前就进入「启动中」。
                self.cdp.evaluate("window.__holdFresh=true")
                self.pointer_click('.taskActionModal [data-act="confirm"]')
                self.wait_js("window.__launchBodies.length === 2", message="确认后带 fresh_branch 重发")
                self.wait_js("DATA.tasks.find(t => t.id === %s)?.launch_state === 'pending' && "
                             "document.querySelector(%s + ' .launch-retry') === null" % (
                                 json.dumps(tid), json.dumps(card)),
                             message="确认后立即显示启动中")
                pending = self.cdp.evaluate(
                    "document.querySelector(%s + ' .launch-status')?.textContent.trim()" % json.dumps(card))
                self.assertRegex(pending, r"启动中?\s*\d{1,2}s$")
                self.capture_artifact("fresh-branch-pending-immediately")
                self.cdp.evaluate("window.__releaseFresh()")
                bodies = self.cdp.evaluate("window.__launchBodies")
                self.assertNotIn("fresh_branch", bodies[0])
                self.assertTrue(bodies[1]["fresh_branch"])
                self.assertEqual(bodies[1]["tool"], "claude-code-cli")

                # 入口二：详情失败弹层 → 重试；这次点取消，不能重发
                self.cdp.evaluate("window.__launchBodies=[]")
                self.mark_launch_error(tid, "旧失败", tool="claude-code-cli")
                self.open_detail(tid)
                self.wait_js("document.querySelector('#detail #d-launch-alert') !== null",
                             message="详情展示启动失败")
                self.pointer_click("#detail #d-launch-alert")
                self.wait_js("document.querySelector('#ddMenu #d-retry-current') !== null",
                             message="详情失败弹层")
                self.pointer_click("#ddMenu #d-retry-current")
                self.wait_js("document.querySelector('.taskActionModal') !== null",
                             message="详情重试弹出从主干重新开始确认")
                self.pointer_click('.taskActionModal [data-act="cancel"]')
                self.wait_js("document.querySelector('.taskActionModal') === null", message="取消关闭确认框")
                self.assertEqual(len(self.cdp.evaluate("window.__launchBodies")), 1)
                self.assertFalse(os.path.isdir(os.path.join(repo_parent, branch)))
                self.cdp.evaluate("closeDD();closeDetail()")
            finally:
                self.cdp.evaluate("if(window.__realFetch){window.fetch=window.__realFetch;}")
                shutil.rmtree(repo_parent, ignore_errors=True)

        def test_launch_failure_split_button_retry_switch_busy_solo_and_no_tool(self):
            tid = self.create_task("启动失败拆分按钮 E2E", owner_tool="codex-cli")
            self.start_task(tid, "codex-cli", "thread-split-button")
            self.mark_launch_error(tid, "Agent 已退出，但没有建立任务会话",
                                   tool="codex-cli", after="session_id:")
            self.stub_launch_agent()
            try:
                # 1) 打开即聚焦主体，回车 = 重试当前工具；整组进入「启动中」
                state = self.open_launch_menu(tid)
                self.assertEqual(state["focused"], "d-retry-current")
                self.assertFalse(state["busy"])
                self.press_key("Enter")
                self.wait_js("(window.__launchCalls||[]).length === 1", message="回车触发重试")
                self.assertEqual(self.launch_calls(), [
                    {"id": tid, "action": "execute", "tool": "codex-cli"}])
                state = self.launch_menu_state()
                self.assertTrue(state["busy"])
                self.assertTrue(state["retryDisabled"])
                self.assertTrue(state["toggleDisabled"])
                self.assertTrue(state["spin"])
                self.assertTrue(state["logo"])
                self.assertFalse(state["kbd"])
                self.assertFalse(state["listOpen"])
                self.assertEqual(state["verb"], "重试中")
                self.assertEqual(state["mainName"], "Codex CLI")
                self.capture_artifact("launch-failure-busy-retry")
                self.cdp.evaluate("closeDD()")

                # 2) ▾ 展开列表，↓ 高亮第一项，回车 = 切换到该工具；主体换成新工具的 logo 和名称
                self.open_launch_menu(tid)
                self.pointer_click("#ddMenu #d-switch-toggle")
                self.assertTrue(self.launch_menu_state()["listOpen"])
                self.press_key("ArrowDown")
                self.press_key("Enter")
                self.wait_js("(window.__launchCalls||[]).length === 2", message="回车触发切换")
                self.assertEqual(self.launch_calls()[-1],
                                 {"id": tid, "action": "execute", "tool": "claude-code-cli"})
                state = self.launch_menu_state()
                self.assertTrue(state["busy"])
                self.assertFalse(state["listOpen"])
                self.assertEqual(state["expanded"], "false")
                self.assertTrue(state["toggleDisabled"])
                self.assertEqual(state["verb"], "切换中")
                self.assertEqual(state["mainName"], "Claude Code CLI")
                self.capture_artifact("launch-failure-busy-switch")
                self.cdp.evaluate("closeDD()")

                # 3) 鼠标直接点列表项同样进入启动中
                self.open_launch_menu(tid)
                self.pointer_click("#ddMenu #d-switch-toggle")
                self.pointer_click("#ddMenu [data-switch-tool='trae-cli']")
                self.wait_js("(window.__launchCalls||[]).length === 3", message="点击列表项触发切换")
                self.assertEqual(self.launch_calls()[-1]["tool"], "trae-cli")
                state = self.launch_menu_state()
                self.assertEqual((state["verb"], state["mainName"]), ("切换中", "trae-cli"))
                self.cdp.evaluate("closeDD()")

                # 4) 没有可切换工具：不渲染 ▾ 和列表，主体完整圆角（solo）
                self.cdp.evaluate("DATA.available_tools=['codex-cli']")
                self.cdp.evaluate("openDetail(%s)" % json.dumps(tid), await_promise=True)
                self.pointer_click("#detail #d-launch-alert")
                self.wait_js("document.querySelector('#ddMenu.launch-failure-menu.show') !== null")
                state = self.launch_menu_state()
                self.assertEqual(state["mainId"], "d-retry-current")
                self.assertEqual(state["focused"], "d-retry-current")
                self.assertTrue(state["solo"])
                self.assertFalse(state["toggle"])
                self.assertFalse(state["list"])
                self.assertEqual(state["items"], [])
                self.assert_menu_inside_viewport(state)
                self.capture_artifact("launch-failure-solo")
                self.cdp.evaluate("closeDD()")
                self.cdp.evaluate("closeDetail()")
                self.cdp.evaluate("load()", await_promise=True)
                self.cdp.evaluate("detectTools(true)", await_promise=True)
                self.assertEqual(self.cdp.evaluate("DATA.available_tools"),
                                 ["claude-code-cli", "codex-cli", "trae-cli", "agy-cli"])

                # 5) 没有 launchTool（首次执行就失败）：主体是「选择工具启动」开关，
                #    列表表头「启动工具」，列出全部工具；回车展开，↓ + 回车启动
                tid2 = self.create_task("首次启动失败 E2E")
                self.mark_launch_error(tid2, "未找到可执行文件", after="status:")
                self.wait_js(
                    "document.querySelector('.card[data-id=%s] .launch-retry') !== null" %
                    json.dumps(tid2), message="卡片展示启动失败")
                state = self.open_launch_menu(tid2)
                self.assertEqual(state["mainId"], "d-switch-toggle")
                self.assertEqual(state["focused"], "d-switch-toggle")
                self.assertEqual(state["mainName"], "选择工具启动")
                self.assertIsNone(self.cdp.evaluate(
                    "document.querySelector('#ddMenu #d-retry-current')"))
                self.assertTrue(state["solo"])
                self.assertFalse(state["listOpen"])
                self.assertEqual(state["expanded"], "false")
                self.assertEqual(state["header"], "启动工具")
                self.assertEqual([i["tool"] for i in state["items"]],
                                 ["claude-code-cli", "codex-cli", "trae-cli", "agy-cli"])
                self.press_key("Enter")
                state = self.launch_menu_state()
                self.assertTrue(state["listOpen"])
                self.assertEqual(state["expanded"], "true")
                self.assert_menu_inside_viewport(state)
                self.capture_artifact("launch-failure-no-tool-expanded")
                self.press_key("ArrowDown")
                self.press_key("ArrowDown")
                self.press_key("Enter")
                self.wait_js("(window.__launchCalls||[]).length === 4", message="无工具时回车启动")
                self.assertEqual(self.launch_calls()[-1],
                                 {"id": tid2, "action": "execute", "tool": "codex-cli"})
                state = self.launch_menu_state()
                self.assertTrue(state["busy"])
                self.assertTrue(state["toggleDisabled"])
                self.assertFalse(state["listOpen"])
                self.assertEqual(state["verb"], "启动中")
                self.assertEqual(state["mainName"], "Codex CLI")
                self.cdp.evaluate("closeDD()")
                self.cdp.evaluate("closeDetail()")
            finally:
                self.restore_launch_agent()


    unittest.main()
