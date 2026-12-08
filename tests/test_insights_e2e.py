"""洞察真实浏览器验收：独立端口与 --isolate，直接执行时才运行。"""
import base64
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

from test_board_e2e import _CdpSocket, _free_port, _http_json, _wait_until, CHROME_SH, PINS_PY, REPO_ROOT


if __name__ == '__main__':
    class InsightsBrowserTest(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.root = tempfile.mkdtemp(prefix='pins-insights-e2e-')
            cls.chrome = cls.cdp = cls.log = cls.store = None
            cls.addClassCleanup(cls.cleanup)
            cls.port, cls.cdp_port = _free_port(), _free_port()
            cls.base = 'http://127.0.0.1:{}'.format(cls.port)
            env = dict(os.environ, PINS_RUNTIME_ROOT=cls.root, PINS_CTX='insights-e2e|p-8g9a', PINS_UI_BOOT_GRACE='120', PINS_NO_UI='1')
            env.pop('PINS_DIR', None)
            env.pop('PINS_ISOLATE_STORE', None)
            proc = subprocess.run([sys.executable, PINS_PY, 'ui', '--port', str(cls.port), '--isolate', '--no-open'], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=30)
            if proc.returncode:
                raise RuntimeError(proc.stdout + proc.stderr)
            cls.store = next(Path(cls.root).glob('isolate-{}-*'.format(cls.port)))
            cls.seed()
            cls.log = open(Path(cls.root)/'chrome.log', 'w')
            cls.chrome = subprocess.Popen([CHROME_SH, '--remote-debugging-port='+str(cls.cdp_port), '--remote-allow-origins=*', '--user-data-dir='+str(Path(cls.root)/'browser'), '--window-size=1440,1000', 'about:blank'], cwd=REPO_ROOT, stdout=cls.log, stderr=subprocess.STDOUT)
            _wait_until(lambda: _http_json('http://127.0.0.1:{}'.format(cls.cdp_port), '/json/version'), timeout=20)
            req = urllib.request.Request('http://127.0.0.1:{}/json/new?about:blank'.format(cls.cdp_port), method='PUT')
            target = json.load(urllib.request.urlopen(req))
            cls.cdp = _CdpSocket(target['webSocketDebuggerUrl'])
            cls.cdp.call('Page.enable'); cls.cdp.call('Runtime.enable')
            cls.cdp.call('Page.addScriptToEvaluateOnNewDocument', {'source': "window.__errors=[];addEventListener('error',e=>__errors.push(String(e.error||e.message)));addEventListener('unhandledrejection',e=>__errors.push(String(e.reason)));"})
            cls.cdp.call('Browser.grantPermissions', {'origin': cls.base, 'permissions': ['clipboardReadWrite','clipboardSanitizedWrite']})
            cls.navigate('/insights')

        @classmethod
        def seed(cls):
            now = dt.datetime.now().replace(microsecond=0)
            tasks = cls.store/'tasks'; tasks.mkdir(exist_ok=True)
            chats = cls.store/'chats'; chats.mkdir(exist_ok=True)
            for i in range(12):
                done = now-dt.timedelta(hours=i*5+1)
                start = done-dt.timedelta(hours=(i+1)*.5)
                if i==10: start=done+dt.timedelta(hours=1)
                tid = 'p-it{:02d}'.format(i)
                meta = {'id':tid, 'title':'洞察验收任务 '+str(i), 'status':'done', 'priority':'P1', 'created':str(start-dt.timedelta(days=1)), 'started_at':str(start), 'done_at':str(done), 'updated':str(done), 'owner_tool':'codex-cli' if i%2 else 'claude-code', 'repo_url':'https://example.test/'+('alpha' if i%2 else 'beta')+'.git'}
                (tasks/(tid+'.md')).write_text('---\n'+'\n'.join(k+': '+v for k,v in meta.items())+'\n---\n\n## 描述\n隔离测试\n\n## 进度日志\n- '+str(done)+' codex-cli: milestone · 验证完成\n', encoding='utf8')
                entries=[]
                for j in range(i%4+1):
                    at=start+dt.timedelta(minutes=j*5)
                    entries.extend([{'kind':'say','ts':at.isoformat(),'tool':meta['owner_tool'],'text':'输入 '+str(j)}, {'kind':'reply','ts':(at+dt.timedelta(minutes=2)).isoformat(),'tool':meta['owner_tool'],'text':'答复 '+str(j),'commit':'aabb{:03d}'.format(i*10+j)}])
                (chats/(tid+'.jsonl')).write_text('\n'.join(json.dumps(e) for e in entries)+'\n',encoding='utf8')

            old=now-dt.timedelta(days=30)
            (tasks/'p-old1.md').write_text('---\nid: p-old1\ntitle: 跨周仍在进行的任务\nstatus: doing\npriority: P1\nupdated: '+str(old)+'\ncreated: '+str(old)+'\nstarted_at: '+str(old)+'\nrepo_url: https://example.test/beta.git\nowner_tool: codex-cli\n---\n',encoding='utf8')

        @classmethod
        def navigate(cls, path):
            cls.cdp.call('Page.navigate', {'url':cls.base+path})
            _wait_until(lambda: cls.cdp.evaluate("document.readyState==='complete' && typeof INS_DATA!=='undefined' && !!INS_DATA && !INS_PENDING"),timeout=20)

        def click(self, selector):
            self.cdp.evaluate("document.querySelector(%s).scrollIntoView({block:'center'})"%json.dumps(selector))
            point=self.cdp.evaluate("(()=>{const r=document.querySelector(%s).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()"%json.dumps(selector))
            self.cdp.call('Input.dispatchMouseEvent',dict(type='mousePressed',button='left',clickCount=1,**point))
            self.cdp.call('Input.dispatchMouseEvent',dict(type='mouseReleased',button='left',clickCount=1,**point))

        def wait(self):
            _wait_until(lambda:self.cdp.evaluate('!INS_PENDING'),timeout=20)

        def test_diagnostic_badge_shared_between_pages(self):
            c = self.cdp
            log = self.store / '.logs' / 'ui.log'
            log.parent.mkdir(exist_ok=True)
            def append_error(event):
                with log.open('a') as stream:
                    stream.write('[{}] [pid 42] {} reason=isolated-test\n'.format(dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), event))
            # 先填满同一查询的统计缓存，再只追加日志，不修改任何任务。
            before = _http_json(self.base, '/api/insights?range=30&repo=alpha')
            append_error('header-first-error')
            fresh = _http_json(self.base, '/api/insights?range=30&repo=alpha')
            self.assertEqual(fresh['tasks_version'], before['tasks_version'])
            self.assertEqual(fresh['diagnostics']['err'], before['diagnostics']['err'] + 1)
            self.assertEqual(fresh['diagnostics'], _http_json(self.base, '/api/tasks')['diagnostics'])
            states = []
            for route in ('/', '/insights'):
                c.call('Page.navigate', {'url': self.base + route})
                _wait_until(lambda: c.evaluate("typeof DATA!=='undefined' && !!DATA.diagnostics && document.querySelector('#diagBadge').classList.contains('show')"))
                states.append(c.evaluate("({alert:document.querySelector('#diagBtn').classList.contains('alert'),badge:document.querySelector('#diagBadge').textContent,title:document.querySelector('#diagBtn').title})"))
                c.evaluate('scrollTo(0,0);new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))', await_promise=True)
                shot = c.call('Page.captureScreenshot', {'format':'png','clip':{'x':1100,'y':0,'width':340,'height':80,'scale':1}})
                Path('/tmp/pins-diag-'+('board' if route=='/' else 'insights')+'.png').write_bytes(base64.b64decode(shot['data']))
            self.assertEqual(states[0], states[1])
            self.assertTrue(states[0]['alert'])
            self.assertEqual(states[0]['badge'], str(fresh['diagnostics']['err']))
            # 仍停在洞察页，手动刷新能读到统计缓存之外的新日志。
            append_error('header-second-error')
            self.click('#btnRefresh')
            _wait_until(lambda: c.evaluate("!document.querySelector('#btnRefresh').disabled"))
            self.assertEqual(c.evaluate("document.querySelector('#diagBadge').textContent"), str(fresh['diagnostics']['err'] + 1))
            self.click('#diagBtn')
            _wait_until(lambda: c.evaluate("!!document.querySelector('[data-diag-seen]')"))
            self.click('[data-diag-seen]')
            self.assertFalse(c.evaluate("document.querySelector('#diagBadge').classList.contains('show')"))
            self.assertTrue(c.evaluate("document.querySelector('#diagBtn').classList.contains('alert')"))
            self.click('[data-diag-close]')
            self.click('.page-tabs a[href="/"]')
            _wait_until(lambda: c.evaluate("location.pathname==='/' && typeof DATA!=='undefined' && !!DATA.diagnostics"))
            self.assertFalse(c.evaluate("document.querySelector('#diagBadge').classList.contains('show')"))
            self.assertTrue(c.evaluate("document.querySelector('#diagBtn').classList.contains('alert')"))
            self.assertEqual(c.evaluate('__errors'), [])
            self.navigate('/insights')

        def test_flow(self):
            c=self.cdp
            self.assertEqual(c.evaluate("document.querySelectorAll('#insights>.ins-card').length"),5)
            self.assertEqual(c.evaluate('INS_DATA.totals.done'),12)
            api_data = _http_json(self.base, '/api/insights?range=30')
            env = dict(os.environ, PINS_DIR=str(self.store), PINS_NO_UI='1', PINS_RUNTIME_ROOT=self.root)
            cli = subprocess.run([sys.executable, PINS_PY, 'report'], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(cli.stdout,api_data['report_text'])
            with self.assertRaises(urllib.error.HTTPError) as bad:
                _http_json(self.base, '/api/insights?range=invalid')
            self.assertEqual(bad.exception.code, 400)
            self.assertEqual(c.evaluate('__errors'),[])
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-insight')).fontSize"),'14px')
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-insight>span')).fontSize"),'12px')
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-head h2')).fontSize"),'18px')
            c.call('Emulation.setDeviceMetricsOverride',{'width':2048,'height':1000,'deviceScaleFactor':1,'mobile':False})
            self.assertTrue(c.evaluate("(()=>{const r=[...document.querySelectorAll('.ins-count-grid>.ins-subhead,.ins-count-grid>div>.ins-subhead')].map(e=>e.getBoundingClientRect().top);return r.length===3&&Math.max(...r)-Math.min(...r)<1})()"))
            self.assertIn('返工率',c.evaluate("document.querySelector('.ins-duration-first').innerText"))
            self.assertTrue(c.evaluate("(()=>{const a=document.querySelector('.ins-repo-total').getBoundingClientRect(),b=document.querySelector('.ins-repo-median').getBoundingClientRect(),d=document.querySelector('.ins-duration-top').getBoundingClientRect();const r=document.querySelector('.ins-duration-breakdown').getBoundingClientRect();return Math.abs(a.left-r.left)<1&&Math.abs(d.right-r.right)<1&&Math.abs((b.left+b.right)/2-(a.right+d.left)/2)<1})()"))
            self.assertTrue(c.evaluate("(()=>{const a=document.querySelector('#ins-group-task').parentElement.getBoundingClientRect(),b=document.querySelector('#ins-group-duration').parentElement.getBoundingClientRect(),t=document.querySelector('.ins-turns-top').getBoundingClientRect();return Math.abs(a.left-b.left)<1&&b.top-a.bottom>=35&&t.left>a.right&&Math.abs(t.top-a.top)<1})()"))
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('#ins-agent-trend')).marginTop"),'36px')

            self.assertTrue(c.evaluate("(()=>{const panels=[...document.querySelectorAll('.ins-agent-first>div')], tops=panels.map(e=>e.getBoundingClientRect().top);return panels.length===3&&Math.max(...tops)-Math.min(...tops)<1&&document.querySelector('#ins-agent-daily').getBoundingClientRect().top>Math.max(...panels.map(e=>e.getBoundingClientRect().bottom))})()"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-insight,.ins-warning')].every(e=>getComputedStyle(e).borderLeftWidth==='0px')"))
            self.assertIsNone(c.evaluate("document.querySelector('#ins-repos .ins-legend')"))
            self.assertIsNone(c.evaluate("document.querySelector('#ins-calendar .ins-calendar-key')"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-repo-stack')].every(e=>e.getBoundingClientRect().width>=39.9)"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-duration-kpis')].every(e=>e.getBoundingClientRect().width<=340.1)"))
            self.assertTrue(c.evaluate("document.querySelector('.ins-duration-first').lastElementChild.getBoundingClientRect().width>300"))
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('#ins-group-task .num')).paddingRight"),'16px')

            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-chart,.ins-donut,#ins-repos,#ins-median-repo,#ins-median-tool')].filter(e=>e.previousElementSibling?.classList.contains('ins-subhead')).every(e=>Math.abs(e.getBoundingClientRect().left-e.previousElementSibling.getBoundingClientRect().left)<1)"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-table')].filter(e=>!e.closest('.ins-duration-top')).every(e=>e.getBoundingClientRect().width<=e.parentElement.getBoundingClientRect().width+.1)"))
            self.assertNotIn('0 条缺少',c.evaluate("document.querySelector('.ins-warning').innerText"))
            self.assertEqual(c.evaluate("document.querySelector('.ins-warning a').textContent"),'p-it10')
            self.click('.ins-warning a')
            _wait_until(lambda:c.evaluate("location.search.includes('p-it10')&&!!document.querySelector('#overlay.show')"),timeout=15)
            self.navigate('/insights')
            # 真正点击下载，校验文件内容与页面当前快照一致。
            downloads=Path(self.root)/'downloads';downloads.mkdir()
            c.call('Browser.setDownloadBehavior',{'behavior':'allow','downloadPath':str(downloads)})
            self.click('#ins-export')
            _wait_until(lambda:len(list(downloads.glob('*.md')))==1)
            exported=next(downloads.glob('*.md')).read_text()
            self.assertEqual(exported,c.evaluate('insWeeklyMarkdown(INS_DATA)'))
            self.assertIn('| 项目 | 任务 | 状态 | Agent | 创建 | 完成 | 开始→完成 | 轮次 |',exported)
            self.assertIn('p-it10',exported)
            self.assertIn('p-old1',exported)
            self.assertEqual(c.evaluate("document.querySelector('.ins-weekly-table thead th').textContent"),'项目')
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-weekly-table tbody')].every((b,i)=>b.rows.length===INS_DATA.weekly.repos[i].items.length&&b.querySelector('.ins-project').rowSpan===b.rows.length)"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-weekly-table thead th')].every(e=>getComputedStyle(e).fontWeight==='600'&&parseFloat(getComputedStyle(e).paddingRight)>=14)"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-table,.ins-donut ul,.ins-repo-row,.ins-median-row,.ins-legend')].every(e=>parseFloat(getComputedStyle(e).fontSize)>=14)"))
            self.assertEqual(c.evaluate('INS_DATA.weekly.doing'),1)
            self.assertEqual(c.evaluate("document.querySelector('#ins-export').textContent"),'导出')
            self.assertEqual(c.evaluate("document.querySelector('#ins-copy-markdown').textContent"),'复制')
            self.assertTrue(c.evaluate("(()=>{const ws=[...document.querySelector('.ins-count-grid').children].map(e=>e.getBoundingClientRect().width);return Math.max(...ws)-Math.min(...ws)<1})()"))
            self.assertTrue(c.evaluate("(()=>{const a=document.querySelector('.ins-repo-total').getBoundingClientRect(),b=document.querySelector('.ins-repo-median').getBoundingClientRect(),t=document.querySelector('.ins-duration-top').getBoundingClientRect();return a.left<b.left&&b.left<t.left&&Math.abs(a.top-t.top)<1})()"))

            self.click('#ins-copy-markdown')
            _wait_until(lambda:c.evaluate("!!document.querySelector('.copytip.show')"))
            self.assertEqual(c.evaluate('navigator.clipboard.readText()',await_promise=True),exported)

            self.assertTrue(c.evaluate("[...document.querySelectorAll('#insights svg')].every(s=>!s.outerHTML.includes('NaN')&&!s.outerHTML.includes('Infinity'))"))
            # 对比稿视觉契约：验证浏览器最终文字、尺寸和配色，避免功能通过却漏掉样式。
            self.assertEqual(c.evaluate("[...document.querySelectorAll('.ins-insight>span')].map(e=>e.textContent)"), ['Insight']*5)
            self.assertTrue(c.evaluate("!!document.querySelector('.ins-insight b')"))
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-donut svg text')).fontSize"),'15px')
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-pct')).fontSize"),'14px')
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-tool svg')].every(e=>getComputedStyle(e).display==='none')"))
            self.assertEqual(c.evaluate("[...document.querySelectorAll('#ins-median-tool .ins-median-row i')].map(e=>getComputedStyle(e).backgroundColor).sort()"),['rgb(235, 104, 52)','rgb(42, 120, 214)'])
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-median-row b small')].every(e=>/^n=\\d+$/.test(e.textContent))"))
            self.assertEqual(c.evaluate("[...document.querySelectorAll('#ins-duration .ins-table th')].map(e=>e.textContent)"),['#','开始→完成','创建→完成','任务','仓库','Agent','轮次'])
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-legend i.ln')].every(e=>{const r=e.getBoundingClientRect();return r.width===14&&r.height===2})"))
            for chart in ('ins-lead-trend','ins-cycle-trend'):
                labels=c.evaluate("[...document.querySelectorAll('#%s svg text')].map(e=>e.textContent)"%chart)
                for label in ('30分钟','2小时','8小时','1天','3天','7天','30天'):
                    self.assertIn(label,labels)
            for width in (1440,800,430):
                c.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':1000,'deviceScaleFactor':1,'mobile':False})
                _wait_until(lambda:c.evaluate("[...document.querySelectorAll('#ins-count-daily>svg,#ins-agent-daily>svg')].every(e=>Math.abs(e.viewBox.baseVal.width-e.getBoundingClientRect().width)<1)"))
                self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-stack rect')].every(e=>e.getBoundingClientRect().width<=14.1)"))
                self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-stack')].every(e=>e.getAttribute('clip-path').startsWith('url(#'))"))
                self.assertTrue(c.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            c.call('Emulation.setDeviceMetricsOverride',{'width':1440,'height':1000,'deviceScaleFactor':1,'mobile':False})
            self.click('[data-range="7"]'); self.wait()
            self.assertEqual(c.evaluate('INS_DATA.range.value'),'7')
            self.assertTrue(c.evaluate("(()=>{const c=document.querySelector('#ins-agent-trend').getBoundingClientRect(),p=document.querySelector('#ins-agent .ins-agent-first').getBoundingClientRect();return c.width<=449&&Math.abs(c.left-p.left)<1})()"))

            c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'3','code':'Digit3','windowsVirtualKeyCode':51})
            self.wait();self.assertEqual(c.evaluate('INS_DATA.range.value'),'90')
            self.click('[data-range="all"]');self.wait()
            self.assertEqual(c.evaluate('INS_DATA.range.unit'),'day')
            # 故意让旧响应迟到且忽略取消信号，确认序号保护仍保留最新筛选。
            c.evaluate("window.__fetch=fetch;window.fetch=(u,o)=>String(u).includes('range=7')?__fetch(u).then(r=>new Promise(resolve=>setTimeout(()=>resolve(r),250))):__fetch(u,o)")
            self.click('[data-range="7"]')
            self.click('[data-range="90"]')
            self.wait()
            c.evaluate('new Promise(resolve=>setTimeout(resolve,300))',await_promise=True)
            self.assertEqual(c.evaluate('INS_DATA.range.value'),'90')
            c.evaluate('window.fetch=window.__fetch')
            self.click('[data-range="all"]');self.wait()

            self.click('#ins-repo')
            _wait_until(lambda:c.evaluate("!!document.querySelector('#ddMenu.show .opt[data-v=alpha]')"))
            self.assertNotIn('启动', c.evaluate("document.querySelector('#ddMenu').innerText"))
            c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'ArrowDown','code':'ArrowDown','windowsVirtualKeyCode':40})
            c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
            _wait_until(lambda:c.evaluate("['alpha','beta'].includes(INS_OPTIONS.repo)&&!INS_PENDING"))
            self.assertIn(c.evaluate('INS_OPTIONS.repo'), ['alpha','beta'])

            self.click('#ins-repo')
            _wait_until(lambda:c.evaluate("!!document.querySelector('#ddMenu.show .opt[data-v=alpha]')"))
            self.click('#ddMenu .opt[data-v=alpha]')
            _wait_until(lambda:c.evaluate("INS_OPTIONS.repo==='alpha'&&!INS_PENDING"))
            self.wait();self.assertEqual(c.evaluate('INS_DATA.totals.done'),6)
            self.click('#ins-export')
            _wait_until(lambda:len(list(downloads.glob('*.md')))==2)
            filtered=next(downloads.glob('*alpha*.md')).read_text()
            self.assertIn('仓库：alpha',filtered)
            self.assertNotIn('p-it10',filtered)
            self.assertNotIn('p-old1',filtered)
            self.assertEqual(filtered.count('| p-it'),6)
            # 新方案：说明默认隐藏，点击钉住，Esc 只关闭说明；分组独立且刷新统计后保留。
            self.assertEqual(c.evaluate("[...document.querySelectorAll('#insights>.ins-card h2')].map(n=>n.textContent.replace(/i$/,'')).join('|')"),'任务数量|任务耗时|Agent 使用|交互轮次|周报')
            self.assertTrue(c.evaluate("document.querySelector('#ins-method-tip').hidden"))
            self.click('#ins-count .ins-info')
            self.assertFalse(c.evaluate("document.querySelector('#ins-method-tip').hidden"))
            c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'Escape','code':'Escape','windowsVirtualKeyCode':27})
            self.assertEqual(c.evaluate('location.pathname'),'/insights')
            self.assertTrue(c.evaluate("document.querySelector('#ins-method-tip').hidden"))
            self.click('[data-group="task"][data-value="by_tool"]')
            self.assertIn('codex-cli',c.evaluate("document.querySelector('#ins-group-task').innerText"))
            self.click('[data-group="duration"][data-value="by_repo"]')
            self.assertIn('alpha',c.evaluate("document.querySelector('#ins-group-duration').innerText"))
            self.assertEqual(c.evaluate("INS_GROUPS"),{'task':'by_tool','duration':'by_repo'})
            c.evaluate('loadInsights()',await_promise=True);self.wait()
            self.assertEqual(c.evaluate("document.querySelector('[data-group=task][aria-pressed=true]').dataset.value"),'by_tool')
            self.assertIsNone(c.evaluate("document.querySelector('#ins-copy')"))
            self.assertEqual(c.evaluate("document.querySelector('body>header').lastElementChild.id"),'diagBtn')
            self.assertEqual(c.evaluate("document.querySelector('.page-tabs a[aria-current=page]').textContent"),'洞察')
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.page-sep')).width"),'1px')
            # 日历随范围切换；周报内容与日期保持固定。
            weekly=c.evaluate('JSON.stringify(INS_DATA.weekly)')
            self.click('[data-range="7"]');self.wait()
            self.assertEqual(c.evaluate("document.querySelectorAll('#ins-calendar svg rect').length"),7)
            self.assertTrue(c.evaluate("document.querySelector('#ins-calendar>svg').getBoundingClientRect().width<=document.querySelector('#ins-calendar').clientWidth+1"))

            self.assertEqual(c.evaluate('JSON.stringify(INS_DATA.weekly)'),weekly)
            self.click('[data-range="30"]');self.wait()
            self.assertEqual(c.evaluate("document.querySelectorAll('#ins-calendar svg rect').length"),30)
            self.assertTrue(c.evaluate("document.querySelector('#ins-calendar>svg').getBoundingClientRect().width<=document.querySelector('#ins-calendar').clientWidth+1"))
            self.assertIn('颜色由浅到深',c.evaluate("document.querySelector('#ins-calendar').previousElementSibling.querySelector('.ins-info').dataset.method"))

            self.assertIn('周日',c.evaluate("document.querySelector('#ins-calendar').textContent"))
            self.click('[data-range="all"]');self.wait()
            self.assertEqual(c.evaluate('JSON.stringify(INS_DATA.weekly)'),weekly)
            c.call('Page.reload')
            _wait_until(lambda:c.evaluate("typeof INS_DATA!=='undefined' && !!INS_DATA && !INS_PENDING"),timeout=20)
            self.assertEqual(c.evaluate('INS_OPTIONS'),{'range':'all','repo':'alpha'})
            self.assertEqual(c.evaluate('__errors'),[])
            self.click('#ins-repo')
            _wait_until(lambda:c.evaluate("!!document.querySelector('#ddMenu.show .opt[data-v=未分配]')"))
            self.click('#ddMenu .opt[data-v=未分配]')
            _wait_until(lambda:c.evaluate("INS_OPTIONS.repo==='未分配'&&!INS_PENDING"))
            self.wait();self.assertEqual(c.evaluate('INS_DATA.totals.done'),0)
            self.assertIn('没有完成记录',c.evaluate("document.querySelector('#insights').innerText"))
            self.assertEqual(c.evaluate('__errors'),[])
            self.click('#ins-repo')
            _wait_until(lambda:c.evaluate("!!document.querySelector('#ddMenu.show .opt[data-v=alpha]')"))
            self.click('#ddMenu .opt[data-v=alpha]')
            _wait_until(lambda:c.evaluate("INS_OPTIONS.repo==='alpha'&&!INS_PENDING"))
            self.wait()
            # 错误后重试：只拦当前 tab 的一次 fetch，不修改真实服务或任务。
            c.evaluate("window.__fetch=fetch;window.fetch=(u,o)=>String(u).startsWith('/api/insights')?Promise.reject(new Error('test offline')):__fetch(u,o);loadInsights()",await_promise=True)
            self.assertTrue(c.evaluate("!!document.querySelector('#ins-retry')"))
            c.evaluate('window.fetch=window.__fetch')
            self.click('#ins-retry');self.wait()
            self.assertEqual(c.evaluate('INS_DATA.totals.done'),6)
            # 柱尾数值紧跟矩形，非零段至少 6px；耗时 KPI 分为四个等宽列。
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-repo-stack i')].every(e=>e.getBoundingClientRect().width>=5.9)"))
            self.assertTrue(c.evaluate("[...document.querySelectorAll('.ins-repo-row')].every(e=>{const b=e.querySelector('b').getBoundingClientRect(),s=e.querySelector('.ins-repo-stack').getBoundingClientRect();return Math.abs(b.left-s.right-8)<1})"))
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('.ins-duration-kpis')).display"),'grid')
            # 真实 resize 与刷新后的截图。
            c.call('Emulation.setDeviceMetricsOverride',{'width':1440,'height':1000,'deviceScaleFactor':1,'mobile':False})
            c.evaluate('scrollTo(0,0)')
            shot=c.call('Page.captureScreenshot',{'format':'png','captureBeyondViewport':True})
            Path('/tmp/pins-insights-isolate.png').write_bytes(base64.b64decode(shot['data']))
            self.assertTrue(c.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            c.call('Emulation.setDeviceMetricsOverride',{'width':800,'height':1000,'deviceScaleFactor':1,'mobile':False})
            self.assertTrue(c.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            # 跳转到任务对话，再返回看板；真实当前页导航而非检查 href。
            self.click('#ins-turns a.ins-task')
            _wait_until(lambda:c.evaluate("!!document.querySelector('#overlay.show')"),timeout=15)
            _wait_until(lambda:c.evaluate("!!document.querySelector('#detail [data-view=chat].on') && !!document.querySelector('#detail .cturn')"),timeout=15)
            self.assertEqual(c.evaluate('__errors'),[])
            c.call('Page.navigate',{'url':self.base+'/'})
            _wait_until(lambda:c.evaluate("typeof DATA!=='undefined' && DATA.tasks.length===13"),timeout=15)
            self.assertEqual(c.evaluate("getComputedStyle(document.querySelector('#board')).display"),'flex')
            self.click('.page-tabs a[href="/insights"]')
            _wait_until(lambda:c.evaluate("typeof INS_DATA!=='undefined' && !!INS_DATA && !INS_PENDING"),timeout=20)
            self.assertEqual(c.evaluate('__errors'),[])
            c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'Escape','code':'Escape','windowsVirtualKeyCode':27})
            _wait_until(lambda:c.evaluate("location.pathname==='/' && typeof DATA!=='undefined' && DATA.tasks.length===13"),timeout=15)

        def test_header_navigation(self):
            c = self.cdp
            positions = {}
            for route, label in (('/', '看板'), ('/insights', '洞察')):
                c.call('Page.navigate', {'url': self.base + route})
                ready = "!!INS_DATA && !INS_PENDING" if route == '/insights' else "DATA.tasks.length===13"
                _wait_until(lambda: c.evaluate("document.readyState==='complete' && typeof DATA!=='undefined' && " + ready))
                self.assertEqual(c.evaluate("document.querySelector('body>header h1').textContent"), '📌 Pins')
                self.assertEqual(c.evaluate("document.querySelector('.page-tabs a[aria-current=page]').textContent"), label)
                self.assertEqual(c.evaluate("document.querySelectorAll('.page-tabs a[aria-current]').length"), 1)
                self.assertRegex(c.evaluate("document.querySelector('#gen').textContent"), r'^更新于 \d{2}:\d{2}:\d{2}$')
                for width in (1440, 1150, 1100, 899):
                    c.call('Emulation.setDeviceMetricsOverride', {'width': width, 'height': 1000, 'deviceScaleFactor': 1, 'mobile': False})
                    geometry = c.evaluate("""(()=>{
                      const rect=s=>{const r=document.querySelector(s).getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
                      return {tabs:rect('.page-tabs'),refresh:rect('#btnRefresh'),diag:rect('#diagBtn'),
                        gen:getComputedStyle(document.querySelector('#gen')).display,
                        icon:rect('#btnRefresh svg'),padding:getComputedStyle(document.querySelector('.page-tabs a')).paddingLeft};
                    })()""")
                    self.assertEqual(geometry['tabs']['h'], 30)
                    for name in ('refresh', 'diag'):
                        self.assertEqual((geometry[name]['w'], geometry[name]['h']), (34, 34))
                        self.assertAlmostEqual(geometry[name]['y']+17, geometry['tabs']['y']+15)
                        self.assertLessEqual(geometry[name]['x']+34, width)
                    self.assertEqual((geometry['icon']['w'], geometry['icon']['h']), (16, 16))
                    self.assertEqual(geometry['gen']=='none', width<=1100)
                    self.assertEqual(geometry['padding'], '8px' if width<=900 else '10px')
                    if width==1440:
                        positions[route] = geometry['refresh']
                    shot = c.call('Page.captureScreenshot', {'format':'png', 'clip':{'x':0,'y':0,'width':width,'height':100,'scale':1}})
                    Path('/tmp/pins-header-'+label+'-'+str(width)+'.png').write_bytes(base64.b64decode(shot['data']))
                if route == '/':
                    # 窄屏滚到被遮住的筛选/搜索控件，弹层仍可操作，计数不被裁切。
                    self.click('#filterMore')
                    self.assertTrue(c.evaluate("document.querySelector('#filterMore').getAttribute('aria-expanded')==='true'"))
                    self.assertTrue(c.evaluate("(()=>{const a=document.querySelector('.board-filters').getBoundingClientRect(),b=document.querySelector('#filterMoreBadge').getBoundingClientRect();return !b.height||(b.top>=a.top&&b.bottom<=a.bottom)})()"))
                    c.call('Input.dispatchKeyEvent', {'type':'keyDown','key':'Escape','code':'Escape','windowsVirtualKeyCode':27})
                    self.click('#searchInp')
                    self.assertTrue(c.evaluate("document.activeElement.id==='searchInp' && document.querySelector('.board-filters').scrollLeft>0"))
                self.click('#btnRefresh')
                self.assertTrue(c.evaluate("document.querySelector('#btnRefresh').disabled && getComputedStyle(document.querySelector('#btnRefresh svg')).animationName==='spin'"))
                _wait_until(lambda: c.evaluate("!document.querySelector('#btnRefresh').disabled"))
                self.assertEqual(c.evaluate('__errors'), [])
            self.assertEqual(positions['/'], positions['/insights'])
            # 原生链接可用键盘回到看板，再通过页签进入洞察；重载保持当前片。
            c.evaluate("document.querySelector('.page-tabs a[href=\"/\"]').focus()")
            c.call('Input.dispatchKeyEvent', {'type':'keyDown','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
            _wait_until(lambda: c.evaluate("location.pathname==='/' && !!document.querySelector('.page-tabs a[aria-current=page]')"))
            self.click('.page-tabs a[href="/insights"]')
            _wait_until(lambda: c.evaluate("location.pathname==='/insights' && typeof INS_DATA!=='undefined' && !!INS_DATA"))
            c.call('Page.reload')
            _wait_until(lambda: c.evaluate("document.readyState==='complete' && typeof INS_DATA!=='undefined' && !!INS_DATA && !INS_PENDING"))
            self.assertEqual(c.evaluate("document.querySelector('.page-tabs a[aria-current=page]').textContent"), '洞察')
            self.assertEqual(c.evaluate('__errors'), [])

        @classmethod
        def cleanup(cls):
            try: cls.cdp.call('Browser.close')
            except Exception: pass
            if cls.cdp: cls.cdp.close()
            try:
                if cls.chrome: cls.chrome.wait(timeout=5)
            except subprocess.TimeoutExpired:cls.chrome.terminate();cls.chrome.wait(timeout=5)
            if cls.log: cls.log.close()
            try:_http_json(cls.base,'/api/quit?ctx=insights-e2e',{})
            except Exception:pass
            if cls.store: _wait_until(lambda:not cls.store.exists(),timeout=10)
            shutil.rmtree(cls.root,ignore_errors=True)

    unittest.main()
