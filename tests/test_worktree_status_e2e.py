"""独立执行：python3 tests/test_worktree_status_e2e.py；隔离数据 + 真实 Chrome。"""
import base64
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

from test_board_e2e import _CdpSocket, _free_port, _wait_until

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="pins-worktree-status-e2e-") as tmp:
        folder = Path(tmp)
        port, cdp_port = _free_port(), _free_port()
        base = f"http://127.0.0.1:{port}"
        env = dict(os.environ, PINS_RUNTIME_ROOT=str(folder / "runtime"),
                   PINS_NO_UI="1", PINS_SKIP_SESSION_TITLE_SYNC="1", PINS_UI_BOOT_GRACE="600")
        env.pop("PINS_DIR", None)
        env.pop("PINS_ISOLATE_STORE", None)
        subprocess.run([sys.executable, str(ROOT / "pins.py"), "ui", "--isolate",
                        "--no-open", "--port", str(port)], env=env, check=True,
                       capture_output=True, text=True)
        store = next((folder / "runtime").glob("isolate-*"))
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        def task(tid, title, state, **extra):
            fields = dict(id=tid, title=title, status=extra.pop("status", "done"), priority="P1",
                          created=stamp, updated=stamp,
                          done_at=stamp, worktree_state=state, **extra)
            (store / "tasks" / f"{tid}.md").write_text("---\n" + "\n".join(
                f"{key}: {value}" for key, value in fields.items()) + "\n---\n## 描述\n验收\n\n## 进度日志\n")
        task("p-blok", "占用异常与新补充同时可见", "blocked", supp_at="2099-10-29 09:00",
             owner_tool="codex-cli", session_id="original-thread", worktree_error="codex(29080) 控制器身份无法核验（~/demo_p-blok）；确认会话退出后重试")
        task("p-arch", "归档失败与清理异常同时可见", "blocked", archive_state="blocked",
             archive_error="未提交改动", worktree_error="目录含未提交改动，请先保存代码后重试")
        task("p-wait", "正常会话仍在使用", "waiting", worktree_error="等待 claude(123) 退出（~/demo_p-wait）")
        task("p-awai", "归档任务仍被会话占用", "waiting", status="archived",
             worktree_error="等待 claude(456) 退出（~/demo_p-awai）")
        task("p-done", "目录已经安全清理", "cleaned", worktree=str(folder / "demo_p-done"), branch="demo_p-done")
        task("p-acln", "归档目录已经安全清理", "cleaned", status="archived",
             worktree=str(folder / "demo_p-acln"), branch="demo_p-acln")
        task("p-host", "Host 目录始终保留", "not_applicable", worktree=str(folder))
        task("p-oldx", "归档卡仍展示清理异常", "blocked", status="archived",
             worktree_error="旧目录占用，请核对会话后重试")
        pending = folder / "demo_p-pend"
        pending.mkdir()
        task("p-pend", "旧卡等待补扫", "", worktree=str(pending), branch="demo_p-pend")
        log = open(folder / "chrome.log", "w")
        chrome = subprocess.Popen([str(ROOT / "scripts/headless-chrome.sh"),
            f"--remote-debugging-port={cdp_port}", "--remote-allow-origins=*",
            f"--user-data-dir={folder / 'chrome'}", "--window-size=1920,1100", "about:blank"],
            stdout=log, stderr=log)
        cdp = None
        def read(url):
            return json.load(urllib.request.urlopen(url, timeout=3))
        try:
            _wait_until(lambda: read(f"http://127.0.0.1:{cdp_port}/json/version"), timeout=25)
            target = read(f"http://127.0.0.1:{cdp_port}/json/list")[0]
            cdp = _CdpSocket(target["webSocketDebuggerUrl"])
            cdp.call("Page.enable")
            cdp.call("Page.addScriptToEvaluateOnNewDocument", {"source": "window.errors=[];addEventListener('error',e=>errors.push(e.message))"})
            cdp.call("Page.navigate", {"url": base})
            _wait_until(lambda: cdp.evaluate("document.querySelectorAll('.worktree-meta').length===4"), timeout=20)
            cdp.evaluate("setFolded('archived',false)")
            _wait_until(lambda: cdp.evaluate("document.querySelectorAll('.worktree-meta').length===6"))
            text = lambda tid: cdp.evaluate(f"document.querySelector('.card[data-id=\"{tid}\"]').textContent")
            assert "有新的补充" in text("p-blok"), text("p-blok")
            assert "worktree 清理受阻" in text("p-blok")
            assert "归档失败" in text("p-arch") and "worktree 清理受阻" in text("p-arch")
            assert "worktree 待清理 · 会话占用" in text("p-wait")
            assert "worktree 待清理 · 会话占用" in text("p-awai")
            assert "worktree 已清理" not in text("p-done")
            assert "worktree 已清理" not in text("p-acln")
            assert "worktree 不适用" not in text("p-host")
            assert cdp.evaluate("['p-done','p-acln','p-host'].every(id=>!document.querySelector('.card[data-id='+id+'] .worktree-meta'))")
            assert "worktree 状态待确认 · 点击检查" in text("p-pend")
            assert cdp.evaluate("(()=>{const b=document.querySelector('.card[data-id=p-pend] .worktree-pending');return getComputedStyle(b).color===getComputedStyle(document.querySelector('.launch-status.supplement-reopen')).color&&getComputedStyle(b).color!==getComputedStyle(b.parentElement).color})()")
            assert cdp.evaluate("[...document.querySelectorAll('.worktree-waiting')].every(n=>getComputedStyle(n).color==='rgb(200, 155, 60)')")
            for tid, query in [("p-wait", "会话占用"), ("p-pend", "状态待确认"), ("p-blok", "清理受阻")]:
                assert cdp.evaluate(f"(()=>{{const oldQ=searchQ,oldHits=SEARCH_HITS;try{{searchQ='{query}';SEARCH_HITS=new Map();return matchSearch(DATA.tasks.find(t=>t.id==='{tid}'))}}finally{{searchQ=oldQ;SEARCH_HITS=oldHits}}}})()")
            assert cdp.evaluate("DATA.tasks.filter(cardAnomaly).map(t=>t.id).sort()") == ["p-arch", "p-blok", "p-oldx"]
            assert cdp.evaluate("[...document.querySelectorAll('.worktree-meta')].every(n=>{let r=n.getBoundingClientRect(),c=n.closest('.card').getBoundingClientRect();return r.width>0&&r.left>=c.left&&r.right<=c.right})")
            cdp.evaluate("document.querySelector('.card[data-id=\"p-blok\"] .worktree-blocked').dispatchEvent(new MouseEvent('mouseenter'))")
            _wait_until(lambda: cdp.evaluate("document.body.textContent.includes('codex(29080)')"))
            cdp.evaluate("hideLaunchTip()")
            Path('/tmp/pins-worktree-status-board.png').write_bytes(base64.b64decode(cdp.call('Page.captureScreenshot', {'format': 'png'})['data']))
            assert "worktree 清理受阻" in text("p-oldx")
            diagnostics = read(base + '/api/diagnostics')
            assert sorted(row['tid'] for row in diagnostics['tasks'] if row['kind'] == 'worktree') == ['p-arch', 'p-blok', 'p-oldx']
            assert diagnostics['counts']['err'] >= 4
            assert all(row['label'] == 'worktree 清理受阻' for row in diagnostics['tasks'] if row['kind'] == 'worktree')
            cdp.evaluate("openDetail('p-blok')", await_promise=True)
            _wait_until(lambda: cdp.evaluate("document.querySelector('#detail').textContent.includes('清理状态')"))
            assert cdp.evaluate("document.querySelector('#detail').textContent.includes('codex(29080)')")
            cdp.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{})))", await_promise=True)
            Path('/tmp/pins-worktree-status-detail.png').write_bytes(base64.b64decode(cdp.call('Page.captureScreenshot', {'format': 'png'})['data']))
            cdp.evaluate("closeDetail()")
            for tid, label in [("p-wait", "worktree 待清理 · 会话占用"), ("p-pend", "worktree 状态待确认"), ("p-done", "worktree 已清理"), ("p-host", "无需清理（Host")]:
                cdp.evaluate(f"openDetail('{tid}')", await_promise=True)
                _wait_until(lambda: cdp.evaluate(f"document.querySelector('#detail').textContent.includes('{label}')"))
                cdp.evaluate("closeDetail()")
            # Host safe retry doesn't remove its directory.
            result = cdp.evaluate("api('/api/worktree-cleanup',{id:'p-host'})", await_promise=True)
            assert result['ok'], result
            assert folder.is_dir()
            cdp.call('Page.reload')
            _wait_until(lambda: cdp.evaluate("document.querySelectorAll('.worktree-meta').length===6"), timeout=20)
            assert cdp.evaluate("['p-done','p-acln','p-host'].every(id=>!document.querySelector('.card[data-id='+id+'] .worktree-meta'))")
            assert "worktree 清理受阻" in text("p-blok")
            # Failed cleanup offers recovery and forwards an intent, not browser-supplied logs.
            cdp.evaluate("window.originalApi=api;window.recoveryCalls=[];api=async(path,p)=>{if(path==='/api/worktree-cleanup')return {ok:false,msg:'未提交改动：notes.txt\\n进程仍在使用目录'};if(path==='/api/launch'){recoveryCalls.push(p);return {ok:true,msg:'正在恢复…'}}return originalApi(path,p)}")
            cdp.evaluate("document.querySelector('.card[data-id=\"p-blok\"] .worktree-blocked').click()")
            _wait_until(lambda: cdp.evaluate("!!document.querySelector('.taskActionModal')"))
            assert cdp.evaluate("document.querySelector('.taskActionModal').textContent.includes('恢复对话并处理')")
            assert cdp.evaluate("document.querySelector('.taskActionModal').textContent.includes('notes.txt')")
            Path('/tmp/pins-worktree-recovery.png').write_bytes(base64.b64decode(cdp.call('Page.captureScreenshot', {'format': 'png'})['data']))
            cdp.evaluate("document.querySelector('.taskActionModal [data-act=cancel]').click()")
            assert cdp.evaluate("recoveryCalls.length") == 0
            cdp.evaluate("document.querySelector('.card[data-id=\"p-blok\"] .worktree-blocked').click()")
            _wait_until(lambda: cdp.evaluate("!!document.querySelector('.taskActionModal')"))
            cdp.evaluate("document.querySelector('.taskActionModal [data-act=confirm]').click()")
            _wait_until(lambda: cdp.evaluate("recoveryCalls.length===1"))
            assert cdp.evaluate("recoveryCalls[0]") == {'id': 'p-blok', 'action': 'resume', 'tool': '', 'cleanup_recovery': True}
            cdp.evaluate("api=originalApi")
            cdp.evaluate("document.querySelector('.card[data-id=\"p-blok\"] .worktree-blocked').click()")
            _wait_until(lambda: cdp.evaluate("!document.querySelector('.card[data-id=p-blok] .worktree-meta')"))
            diagnostics = read(base + '/api/diagnostics')
            assert not any(row['tid'] == 'p-blok' and row['kind'] == 'worktree' for row in diagnostics['tasks'])
            assert cdp.evaluate("window.errors") == []
            print('PASS: 完成与归档卡、提示共存、异常筛选、诊断计数与恢复撤销、详情原因、Host 安全重试、刷新与卡片几何检查')
        finally:
            if cdp:
                cdp.close()
            chrome.terminate()
            chrome.wait(timeout=10)
            log.close()
            try:
                urllib.request.urlopen(urllib.request.Request(base + '/api/quit', data=b'{}', headers={'Content-Type': 'application/json'}), timeout=3).close()
            except Exception:
                pass


if __name__ == '__main__':
    main()
