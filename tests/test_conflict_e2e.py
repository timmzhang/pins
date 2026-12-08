"""独立执行：python3 tests/test_conflict_e2e.py，真实 Git + Chrome + 隔离任务库。"""

def fixture():
    import pathlib, tempfile, subprocess, os, socket, sys
    base=pathlib.Path(tempfile.mkdtemp(prefix='pagx-conflict-accept-'))
    repo=base/'demo';repo.mkdir();wt=base/'demo_p-abcd'
    def git(folder,*args):
     return subprocess.check_output(['git','-C',str(folder),*args],stderr=subprocess.DEVNULL).decode().strip()
    def write(folder,name,text):
     p=folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
    def commit(folder,when=None):
        # R2「取较新的一侧」比的是提交时间，同一秒提交会降级成 R0——固定时间戳，别让用例看运气。
        env=dict(os.environ,GIT_AUTHOR_DATE=when,GIT_COMMITTER_DATE=when) if when else None
        git(folder,'add','--all')
        subprocess.check_output(['git','-C',str(folder),'commit','-m','Reader fixture'],stderr=subprocess.DEVNULL,env=env)
    git(repo,'init','-b','main');git(repo,'config','user.name','Test');git(repo,'config','user.email','test@example.test')
    common='\n'.join('说明正文 %02d'%i for i in range(20))+'\n'
    write(repo,'docs/README.md','# Pins 文档\n\n最后更新：2026-09-01\n'+common+'导航：原有入口\n')
    write(repo,'docs/technical-reader.md','# 阅读器\n\n授权说明\n')
    write(repo,'legacy.txt','旧版本\n');write(repo,'notes.txt','会议纪要\n');write(repo,'plan.txt','计划\n'+common);commit(repo,'2026-09-01T09:00:00')
    git(repo,'worktree','add','-b','pins_p-abcd',str(wt))
    # 主目录：R2（同一行两版本）、R1（两侧不重叠）、R0（有交集但互不包含）、R4（改 vs 删），外加一组重命名冲突（需人工处理）
    write(repo,'docs/README.md','# Pins 文档\n\n最后更新：2026-09-05\n'+common+'导航：草稿箱\n')
    write(repo,'docs/technical-reader.md','# 阅读器\n\n只显示提示\n公共说明\n主目录收尾\n')
    write(repo,'legacy.txt','主目录仍需保留\n');git(repo,'mv','notes.txt','notes-main.txt')
    git(repo,'mv','plan.txt','plan-main.txt');write(repo,'plan-main.txt','计划\n'+common+'主目录补的一行\n');commit(repo,'2026-09-05T09:10:00')
    write(wt,'docs/README.md','# Pins 文档\n\n最后更新：2026-09-07\n'+common+'导航：任务产物\n')
    write(wt,'docs/technical-reader.md','# 阅读器\n\n一律 404\n公共说明\n任务分支收尾\n')
    git(wt,'rm','legacy.txt');git(wt,'mv','notes.txt','notes-task.txt')
    git(wt,'mv','plan.txt','plan-task.txt');write(wt,'plan-task.txt','计划\n'+common+'任务分支补的一行\n');commit(wt,'2026-09-07T14:22:00')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=dict(os.environ,PINS_RUNTIME_ROOT=str(base/'runtime'),PINS_CTX='claude-code-cli|p-9npz',PINS_NO_UI='1',PINS_UI_BOOT_GRACE='3600',PINS_SKIP_SESSION_TITLE_SYNC='1');env.pop('PINS_DIR',None)
    subprocess.run([sys.executable,'pins.py','ui','--isolate','--no-open','--port',str(port)],env=env,capture_output=True,text=True,check=True)
    store=next((base/'runtime').glob('isolate-*'))
    (store/'tasks/p-abcd.md').write_text('---\nid: p-abcd\ntitle: 冲突查看阅读器验收\nstatus: doing\npriority: P1\ncreated: 2026-09-07 10:00\nworktree: '+str(wt)+'\nbranch: pins_p-abcd\n---\n## 描述\n隔离的冲突阅读器验收数据。\n')
    return dict(base=str(base),repo=str(repo),worktree=str(wt),store=str(store),port=port,
                url='http://127.0.0.1:'+str(port)+'/view/conflict/p-abcd')

def main():
    import os, sys, pathlib, subprocess, urllib.request, urllib.error, json, time, base64, shutil, shlex
    root=pathlib.Path(__file__).resolve().parents[1];os.chdir(root);sys.path.insert(0,str(root/'tests'))
    from test_board_e2e import _CdpSocket,_free_port,_wait_until
    f=fixture();port=_free_port();base='http://127.0.0.1:'+str(f['port'])
    log=open(pathlib.Path(f['base'])/'chrome.log','w')
    chrome=subprocess.Popen(['scripts/headless-chrome.sh','--remote-debugging-port='+str(port),'--remote-allow-origins=*','--user-data-dir='+f['base']+'/chrome','--window-size=1440,1000','about:blank'],stdout=log,stderr=log)
    def readurl(url):return json.load(urllib.request.urlopen(url))
    _wait_until(lambda:readurl('http://127.0.0.1:'+str(port)+'/json/version'),timeout=20)
    target=readurl('http://127.0.0.1:'+str(port)+'/json/list')[0];c=_CdpSocket(target['webSocketDebuggerUrl']);c.call('Page.enable');c.call('Runtime.enable')
    c.call('Page.addScriptToEvaluateOnNewDocument',{'source':"window.errors=[];addEventListener('error',e=>errors.push(e.message));addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));"})
    def click(selector):
        rect=c.evaluate("(()=>{const n=document.querySelector("+json.dumps(selector)+");n.scrollIntoView({block:'center'});const r=n.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()")
        c.call('Input.dispatchMouseEvent',dict(type='mousePressed',button='left',clickCount=1,**rect));c.call('Input.dispatchMouseEvent',dict(type='mouseReleased',button='left',clickCount=1,**rect))
    def text(selector):return c.evaluate("document.querySelector("+json.dumps(selector)+")?.textContent")
    def screenshot(name):pathlib.Path('/tmp/'+name).write_bytes(base64.b64decode(c.call('Page.captureScreenshot',{'format':'png'})['data']))
    try:
        c.call('Page.navigate',{'url':f['url']});_wait_until(lambda:c.evaluate("document.querySelectorAll('.cf-file-row').length===5"),timeout=25)
        # 一个编辑器：左资源管理器 + 右代码，冲突用 Git 标记原样着色，没有两栏/三栏/基点。
        # 一次 rename/rename 的三条路径合成一行，所以是 5 个条目 / 6 处冲突。
        assert text('#cf-count')=='6 conflicts',text('#cf-count')
        assert c.evaluate("document.querySelectorAll('.cf-sides,.cf-base,[data-cf-mode]').length===0")
        assert c.evaluate("document.querySelector('.doc-title-name').textContent==='冲突'")
        assert c.evaluate("document.querySelector('.doc-raw').textContent==='查看冲突原文'")
        assert c.evaluate("document.querySelector('#cf-tab-name').textContent==='docs/README.md'")
        assert c.evaluate("document.querySelector('#cf-tab-pill').textContent==='2 conflicts'")
        assert c.evaluate("[...document.querySelectorAll('.cf-explorer .cf-row')].map(n=>n.querySelector('.cf-name').textContent).join('|')==='demo|docs|README.md|technical-reader.md|legacy.txt|notes.txt → notes-main.txt / notes-task.txt|plan.txt → plan-main.txt / plan-task.txt'")
        assert c.evaluate("document.querySelector('[data-cf-file=\"3\"]').title")=='notes.txt\nnotes-main.txt\nnotes-task.txt'
        assert c.evaluate("document.querySelector('.cf-ln.cur .cf-tx').textContent.startsWith('<<<<<<< main (Current change')")
        assert c.evaluate("[...document.querySelectorAll('.cf-ln')].some(n=>n.textContent.includes('>>>>>>> pins_p-abcd (Incoming change'))")
        # 推荐打开即勾好；R0 两个框都不勾，因此复制置灰。
        # 重命名组现在也是一条要你决定的冲突：没定名字就算待判断，复制置灰。
        assert (text('#cf-done'),text('#cf-todo'),text('#cf-changed'))==('3','3','0')
        assert c.evaluate("document.querySelector('#cf-manual-wrap').hidden")
        # 待判断时主按钮不灰掉，改成能把人带到那一处的按钮；底栏三步固定摆着，当前那步高亮。
        assert text('#cf-copy')=='还有 3 处待判断 →'
        assert c.evaluate("[...document.querySelectorAll('.cf-step')].map(n=>n.textContent).join('|')")=='1逐处定取舍|2复制复核结果|3粘回对话，让 AI 执行'
        assert c.evaluate("document.querySelector('[data-cf-step=\"1\"]').classList.contains('on')")
        # 计数是全局的：不点名是哪一处，用户对着已经勾完的这一屏会以为页面出错了。
        assert text('#cf-guide-now')=='还有 3 处没定，第一处是 docs/technical-reader.md#1 —— 点右下角那个按钮跳过去'
        # 主按钮定宽：勾选让数字变长时，右边整排按钮不该跟着挪。
        width=c.evaluate("document.querySelector('#cf-copy').getBoundingClientRect().width")
        left=c.evaluate("document.querySelector('#cf-prev').getBoundingClientRect().x")
        # 勾选框用各自那一侧代码块的颜色，不再两个都是同一种蓝。
        assert c.evaluate("getComputedStyle(document.querySelector('[data-cf-box=\"current\"]')).accentColor")=='rgb(46, 125, 50)'
        assert c.evaluate("getComputedStyle(document.querySelector('[data-cf-box=\"incoming\"]')).accentColor")=='rgb(26, 95, 180)'
        # 资源管理器的状态是 SVG 图标 + 可读 title，不是 11px 的 ✓ / ⚠ 字符。
        assert c.evaluate("[...document.querySelectorAll('.cf-badge')].map(n=>n.querySelector('.cf-mark')?.className.replace('cf-mark ','')||'-').join('|')")=='done|-|done|-|-'
        # 待判断的主按钮用琥珀警示色，不能和 Prev / Next 长一个样。
        assert c.evaluate("document.querySelector('#cf-copy').classList.contains('todo')")
        # 计数是语义色胶囊；0 一律中性，绿色的"已复核 0"和琥珀的"待判断 0"都是噪音。
        assert c.evaluate("[...document.querySelectorAll('.cf-foot .cf-num')].map(n=>n.className).join('|')")=='cf-num|cf-num ok|cf-num todo|cf-num|cf-num'
        assert c.evaluate("getComputedStyle(document.querySelector('#cf-todo')).backgroundColor")=='rgb(253, 240, 205)'
        assert c.evaluate("getComputedStyle(document.querySelector('#cf-copy')).borderTopColor")=='rgb(224, 168, 74)'
        assert c.evaluate("document.querySelector('[data-cf-badge=\"3\"]').textContent.startsWith('重命名')")
        assert c.evaluate("document.querySelector('.cf-lens .cf-rec').textContent.includes('推荐 Incoming')")
        assert c.evaluate("document.querySelector('.cf-lens .cf-why').textContent.includes('同一行的两个版本')")
        assert c.evaluate("[...document.querySelectorAll('.cf-lens')][1].textContent.includes('推荐 Both')")
        assert c.evaluate("[...document.querySelectorAll('.cf-lens input')].map(n=>n.checked).join(',')==='false,true,true,true'")
        assert c.evaluate("[...document.querySelectorAll('.cf-ln.cf-fold')].some(n=>n.textContent.includes('行未变更'))")
        screenshot('pagx-conflict-initial.png')
        # 「展开整个文件」把这个文件的正文全部铺开：1..32 行连续，一行不落。
        folded=c.evaluate("document.querySelectorAll('.cf-ln.ctx').length")
        assert text('#cf-expand')=='展开整个文件'
        click('#cf-expand')
        assert text('#cf-expand')=='收起未变更的行'
        assert c.evaluate("document.querySelectorAll('.cf-ln.ctx').length")>folded
        assert c.evaluate("(()=>{const n=[...document.querySelectorAll('.cf-ln:not(.cf-fold) .cf-no')].map(x=>+x.textContent);return JSON.stringify(n)===JSON.stringify([...Array(32).keys()].map(i=>i+1))})()")
        click('#cf-expand')
        assert text('#cf-expand')=='展开整个文件'
        assert c.evaluate("document.querySelectorAll('.cf-ln.ctx').length")==folded
        # 单个折叠区也能单独点开
        click('.cf-ln.cf-fold[role=button]')
        assert c.evaluate("document.querySelectorAll('.cf-ln.ctx').length")>folded
        click('.cf-ln.cf-fold[role=button]')
        # 改判：取消 Incoming、勾上 Current，推荐仍然留在页面上，备注行自动展开并聚焦。
        click('.cf-lens [data-cf-box="incoming"]');click('.cf-lens [data-cf-box="current"]')
        assert c.evaluate("document.querySelector('.cf-lens .cf-chg').textContent==='（已改为 Current）'")
        assert c.evaluate("document.querySelector('.cf-lens .cf-why').textContent.includes('同一行的两个版本')")
        assert c.evaluate("document.querySelector('.cf-cmt').classList.contains('show')&&document.querySelector('.cf-cmt').classList.contains('need')")
        # 待写理由的输入框只有一种颜色：聚焦不再叠一圈蓝。
        assert c.evaluate("(()=>{const st=getComputedStyle(document.querySelector('.cf-cmt.need input'));return st.borderTopColor==='rgb(224, 168, 74)'&&st.boxShadow.includes('rgb(224, 168, 74)')})()")
        assert (text('#cf-done'),text('#cf-changed'))==('3','1')
        assert c.evaluate("document.activeElement===document.querySelector('[data-cf-note=\"0\"]')")
        c.call('Input.insertText',{'text':"日期以主目录为准 ' $(literal)"})
        assert c.evaluate("document.querySelector('.cf-cmt').classList.contains('need')===false")
        assert c.evaluate("document.querySelector('[data-cf-cmtlink=\"0\"]').textContent==='✎ 备注'")
        # R0：待判断的那一条在另一个文件，Next 跨文件跳过去。
        click('#cf-next');click('#cf-next')
        assert c.evaluate("document.querySelector('#cf-tab-name').textContent==='docs/technical-reader.md'")
        assert text('#cf-at')=='3 / 6'
        assert c.evaluate("document.querySelector('.cf-rec.todo').textContent.includes('需要人工判断')")
        assert c.evaluate("document.querySelector('.cf-cmt').classList.contains('show')")
        assert c.evaluate("document.querySelector('.cf-cmt input').placeholder==='这里需要你的判断，写清怎么合'")
        click('.cf-lens [data-cf-box="incoming"]')
        assert c.evaluate("document.querySelector('.cf-lens .cf-rec').textContent.includes('已选择 Incoming')")
        c.call('Input.insertText',{'text':'安全口径按更严的来，一律 404'})
        # 两组重命名都还没定名字，所以仍有 2 处待判断。
        assert (text('#cf-done'),text('#cf-todo'))==('4','2')
        assert text('#cf-copy')=='还有 2 处待判断 →'
        screenshot('pagx-conflict-decisions.png')
        # 文件级冲突：黄色横幅 + 保留/删除两个勾选框，不允许两个都勾。
        click('[data-cf-file="2"]')
        assert c.evaluate("document.querySelector('.cf-banner').textContent.includes('modify/delete')")
        assert c.evaluate("[...document.querySelectorAll('.cf-lens label')].map(n=>n.textContent.trim()).join('|')==='Accept current（保留文件）|Accept incoming（接受删除）'")
        click('.cf-lens [data-cf-box="incoming"]')
        assert c.evaluate("[...document.querySelectorAll('.cf-lens input')].map(n=>n.checked).join(',')==='false,true'")
        click('.cf-lens [data-cf-box="current"]')
        assert c.evaluate("[...document.querySelectorAll('.cf-lens input')].map(n=>n.checked).join(',')==='true,false'")
        screenshot('pagx-conflict-file-level.png')
        # 键盘：勾选框拿到焦点后 j/k/1/2/3 仍然有效（勾选框不算"正在打字"）。
        def press(key,code,vk):
            for event in ('keyDown','keyUp'):c.call('Input.dispatchKeyEvent',{'type':event,'key':key,'code':code,'windowsVirtualKeyCode':vk})
        assert c.evaluate("document.activeElement.type==='checkbox'")
        press('k','KeyK',75);assert c.evaluate("document.querySelector('#cf-tab-name').textContent==='docs/technical-reader.md'")
        press('1','Digit1',49)
        assert c.evaluate("document.querySelector('.cf-lens .cf-rec').textContent.includes('已选择 Both')")
        press('1','Digit1',49)
        assert c.evaluate("document.querySelector('.cf-lens .cf-rec').textContent.includes('已选择 Incoming')")
        press('j','KeyJ',74);assert c.evaluate("document.querySelector('#cf-tab-name').textContent==='legacy.txt'")
        # 重命名组：一行一块提示，两个按名字写的勾选框，两侧内容都摆出来。
        click('[data-cf-file="3"]')
        assert c.evaluate("document.querySelectorAll('.cf-notice').length===1&&document.querySelectorAll('.cf-manual').length===0")
        assert c.evaluate("document.querySelector('.cf-notice-head').textContent.includes('CONFLICT (rename/rename)')")
        # 说明句本身就是说明，不再贴「这是什么冲突」这种 label；内容相同就只说要定名字。
        assert c.evaluate("document.querySelectorAll('.cf-notice-k').length===0")
        assert c.evaluate("[...document.querySelectorAll('.cf-notice-v')].map(n=>n.textContent).join('|')")=='同一个文件 notes.txt，主目录改名成 notes-main.txt，任务分支改名成 notes-task.txt。|两个路径的内容相同，只要定一个名字。'
        assert c.evaluate("!/[0-9a-f]{40}|CONFLICT \\(/.test(document.querySelector('.cf-notice-v').textContent)")
        assert c.evaluate("[...document.querySelectorAll('.cf-lens label')].map(n=>n.textContent.trim()).join('|')==='留主目录的名字（notes-main.txt）|留任务分支的名字（notes-task.txt）'")
        assert c.evaluate("document.querySelectorAll('.cf-member').length===1&&document.querySelector('.cf-member').textContent.startsWith('notes-main.txt')")
        assert c.evaluate("document.querySelectorAll('.cf-cmd').length===0")
        assert c.evaluate("document.querySelector('.cf-rec.todo').textContent.includes('需要你定一个名字')")
        # 定名字只生成命令，页面不写文件；两个框互斥。
        click('.cf-lens [data-cf-box="incoming"]')
        assert text('.cf-cmd-head').startswith('已安排好 2 条 git 命令，随「复制复核结果」交给 AI 执行')
        assert c.evaluate("document.querySelector('.cf-cmd pre').hidden")  # 默认收起：不是"等你去跑"的代码块
        click('[data-cf-showcmd]')
        assert c.evaluate("document.querySelector('.cf-cmd pre').textContent")=="git add -- 'notes-task.txt'\ngit rm -f -- 'notes.txt' 'notes-main.txt'"
        click('.cf-lens [data-cf-box="current"]')
        assert c.evaluate("[...document.querySelectorAll('.cf-lens input')].map(n=>n.checked).join(',')==='true,false'")
        assert c.evaluate("document.querySelector('.cf-cmd pre').textContent")=="git add -- 'notes-main.txt'\ngit rm -f -- 'notes.txt' 'notes-task.txt'"
        assert c.evaluate("document.querySelector('.cf-rec').textContent.includes('已定名字 notes-main.txt')")
        assert c.evaluate("document.querySelector('[data-cf-badge=\"3\"] .cf-mark').classList.contains('done')")
        assert (text('#cf-done'),text('#cf-todo'),text('#cf-changed'))==('5','1','2')
        assert text('#cf-copy')=='还有 1 处待判断 →'
        assert text('#cf-guide-now')=='还有 1 处没定：plan.txt → plan-main.txt / plan-task.txt —— 点右下角那个按钮跳过去'
        assert '跳到plan.txt → plan-main.txt / plan-task.txt 那一处' in c.evaluate("document.querySelector('#cf-copy').title")
        screenshot('pagx-conflict-rename.png')
        # 两侧还各自改了内容：内容冲突只读展示（CLI 不接受对这些路径取舍），命令里多一步先解冲突标记。
        click('[data-cf-file="4"]')
        assert c.evaluate("document.querySelector('.cf-notice-v').textContent")=='同一个文件 plan.txt，主目录改名成 plan-main.txt，任务分支改名成 plan-task.txt。'
        # 名字和内容是两件事，摆成两步，不塞进一长句。
        assert c.evaluate("[...document.querySelectorAll('.cf-steps li')].map(n=>n.querySelector('b').textContent).join('|')")=='名字|内容'
        # 直接回答「内容的取舍怎么操作」：代码上方那组勾选框就是，勾了是给 AI 的指示。
        assert c.evaluate("document.querySelector('.cf-steps').textContent.includes('代码上方那组勾选框是给 AI 的指示')")
        assert c.evaluate("document.querySelector('.cf-steps').textContent.includes('没有可靠的取舍入口')")
        assert c.evaluate("document.querySelector('.cf-steps').textContent.includes('都不勾 = 它自己判断')")
        # 备注按决定分开挂：名字一条、内容一条，不再让一个框扛两个决定。
        assert c.evaluate("[...document.querySelectorAll('.cf-cmt input')].map(n=>n.placeholder).join('|')")=='为什么留这个名字（可选，AI 会照做）|这段内容想怎么解（可选，AI 会照做）'
        assert c.evaluate("document.querySelector('.cf-member').textContent.includes('下面这组勾选框是给 AI 的内容指示')")
        # 两组勾选框：名字一组、内容一组；代码块本身仍然只读（没有第三组）。
        assert c.evaluate("document.querySelectorAll('.cf-lens').length===2")
        assert c.evaluate("document.querySelectorAll('[data-cf-lens]').length===1&&document.querySelectorAll('[data-cf-clens]').length===1")
        assert c.evaluate("[...document.querySelectorAll('.cf-ln')].some(n=>n.textContent.includes('<<<<<<<'))")
        click('.cf-lens [data-cf-box="incoming"]')
        assert c.evaluate("document.querySelector('.cf-cmd-head').textContent.includes('它会连同文件里的内容冲突一起解——你不用自己跑')")
        assert c.evaluate("document.querySelector('.cf-rec').textContent.includes('剩下的内容冲突交给 AI')")
        # 你能定的都定完了就打绿勾——内容由 AI 按指示改，那不是你的待办。
        assert c.evaluate("document.querySelector('[data-cf-badge=\"4\"] .cf-mark').classList.contains('done')")
        assert '内容冲突由 AI 按你的指示解' in c.evaluate("document.querySelector('[data-cf-badge=\"4\"]').title")
        # 内容取舍：和名字、普通冲突同一套两枚勾选框，默认都不勾 = 交给 AI 判断。
        assert c.evaluate("[...document.querySelectorAll('[data-cf-clens] label')].map(n=>n.textContent.trim()).join('|')")=='内容取主目录那一侧|内容取任务分支那一侧'
        assert c.evaluate("document.querySelector('[data-cf-clens] .cf-why').textContent.includes('两个都不勾 = 交给 AI 判断')")
        click('[data-cf-clens] [data-cf-cbox="current"]')
        assert c.evaluate("document.querySelector('[data-cf-clens] .cf-rec').textContent.includes('已指示 取主目录那一侧')")
        # 内容指示有自己的备注，不再和名字挤同一个框。
        click('[data-cf-cmtlink$=":content"]')
        c.call('Input.insertText',{'text':'主目录那句已经过时了'})
        assert c.evaluate("document.querySelectorAll('.cf-cmt').length===2")
        assert c.evaluate("document.querySelector('[data-cf-cmtlink]').textContent")=='备注'
        assert c.evaluate("document.querySelector('[data-cf-cmtlink$=\":content\"]').textContent")=='✎ 备注'
        assert (text('#cf-done'),text('#cf-todo'))==('6','0')
        assert text('#cf-copy')=='复制复核结果'
        assert c.evaluate("document.querySelector('#cf-copy').classList.contains('pri')&&!document.querySelector('#cf-copy').classList.contains('todo')")
        assert c.evaluate("document.querySelector('#cf-copy').getBoundingClientRect().width")==width
        assert c.evaluate("document.querySelector('#cf-prev').getBoundingClientRect().x")==left
        assert c.evaluate("document.querySelector('[data-cf-step=\"2\"]').classList.contains('on')")
        assert c.evaluate("document.querySelector('[data-cf-step=\"1\"]').classList.contains('done')")
        assert text('#cf-guide-now')=='都定完了 —— 点右下角「复制复核结果」'
        screenshot('pagx-conflict-rename-content.png')
        click('[data-cf-file="2"]')
        # 复核结果：一段可粘回对话的文本，末尾是可执行命令。
        receipt=c.evaluate("(()=>{const p=document.querySelector('.cf-receipt');return p.textContent})()")
        assert receipt.startswith('[pins conflict review] p-abcd · 冲突树 ')
        assert '采用推荐 2 · 改判 2 · 定名字 2 · 待判断 0' in receipt,receipt
        # 重命名不进 --take，单独给一段在任务 worktree 里跑的命令。
        assert 'notes.txt → notes-main.txt / notes-task.txt' in receipt and '→ 留 notes-main.txt' in receipt
        # 收尾命令写成编号步骤，不再是一句读不懂的长句。
        assert '# 页面不能替你执行的部分，请在任务 worktree 里按顺序做：' in receipt
        assert '# 1) 先执行上面的 pins conflict apply' in receipt
        assert '↳ 内容：取主目录那一侧' in receipt
        assert '↳ 内容说明：主目录那句已经过时了' in receipt
        assert '# 2) 解决冲突标记（<<<<<<< / >>>>>>>）：\n#    plan-task.txt —— 取主目录那一侧；主目录那句已经过时了' in receipt
        assert "# 3) 定下文件名：\ngit add -- 'notes-main.txt'\ngit rm -f -- 'notes.txt' 'notes-task.txt'" in receipt
        assert 'notes-main.txt=' not in receipt
        assert 'docs/README.md#1' in receipt and '→ 改为 current' in receipt
        assert '↳ 日期以主目录为准' in receipt and '↳ 安全口径按更严的来' in receipt
        argv=shlex.split(receipt.split('pins conflict apply ')[1].replace('\\\n',''))
        assert 'docs/README.md#1=ours' in argv and 'docs/README.md#2=both' in argv
        assert 'docs/technical-reader.md#1=theirs' in argv and 'legacy.txt#0=ours' in argv
        # 复制之后要看得出"已经复制了"：按钮打勾，第三步的圆点变绿。
        c.call('Browser.grantPermissions',{'origin':base,'permissions':['clipboardReadWrite','clipboardSanitizedWrite']})
        click('#cf-copy')
        _wait_until(lambda:c.evaluate("document.querySelector('#cf-copy').textContent==='✓ 已复制复核结果'"),timeout=5)
        assert c.evaluate("!!document.querySelector('#cf-guide-now .cf-mark.done')")
        assert c.evaluate("document.querySelector('[data-cf-step=\"3\"] b').classList.contains('checked')")
        assert c.evaluate("document.querySelector('#cf-copy').getBoundingClientRect().width")==width
        # 导出：静态快照，勾选变 ☑/☐，备注保留，没有脚本。
        downloads=pathlib.Path(f['base'])/'downloads';downloads.mkdir()
        c.call('Browser.setDownloadBehavior',{'behavior':'allow','downloadPath':str(downloads)})
        # 下载是异步落盘，等文件写完再断言，否则会读到半截 HTML。
        finished=lambda:[p for p in downloads.glob('*.html') if p.read_text().rstrip().endswith('</html>')]
        click('.doc-export');_wait_until(finished,timeout=15);exported=finished()[0].read_text()
        assert '<script' not in exported and "default-src 'none'" in exported
        assert '☑' in exported and 'pins conflict apply' in exported and 'show exported diff conflict' in exported
        assert 'class="cf-guide"' not in exported  # 三步条讲"现在点哪儿"，静态导出里没有可点的东西
        assert '<input' not in exported
        pathlib.Path('/tmp/pagx-conflict-export.html').write_text(exported)
        # 窄屏：资源管理器让位，页面不横向溢出。
        c.call('Emulation.setDeviceMetricsOverride',{'width':800,'height':1000,'deviceScaleFactor':1,'mobile':False});time.sleep(.3)
        assert c.evaluate("getComputedStyle(document.querySelector('.cf-explorer')).display==='none'")
        assert c.evaluate("document.querySelector('#docOverlay').scrollWidth<=innerWidth")
        screenshot('pagx-conflict-narrow.png')
        c.call('Emulation.clearDeviceMetricsOverride')
        # 只看不写：整个流程不碰任何工作区。
        for folder in (f['repo'],f['worktree']):
            assert not subprocess.check_output(['git','-C',folder,'status','--porcelain'])
        subprocess.run(['git','-C',f['repo'],'commit','--allow-empty','-m','advance'],check=True,capture_output=True)
        click('#cf-refresh');_wait_until(lambda:c.evaluate("document.querySelector('#cf-todo')?.textContent==='3'"),timeout=20)
        assert (text('#cf-done'),text('#cf-changed'))==('3','0')
        for suffix in ('/api/conflict?task=p-abcd&repo=other','/api/conflict?task=p-abcd&ref=HEAD','/conflict/p-abcd/other'):
            try:urllib.request.urlopen(base+suffix);raise AssertionError('unauthorized resource accepted')
            except urllib.error.HTTPError as e:assert e.code==404
        raw=urllib.request.urlopen(base+'/conflict/p-abcd?raw=1').read();assert b'|||||||' in raw
        errors=c.evaluate('errors');assert not errors,errors
        task=pathlib.Path(f['store'])/'tasks/p-abcd.md';task.write_text(task.read_text().replace('branch: pins_p-abcd','branch: main'))
        c.call('Page.reload');_wait_until(lambda:c.evaluate("document.querySelector('.cf-empty')?.textContent.includes('冲突已消失')"),timeout=20)
        screenshot('pagx-conflict-clean.png')
        print('PASS 编辑器骨架、推荐勾选、改判备注、R0 待判断、文件级取舍、重命名组定名字、复核结果、导出、800px、重算、越权、清空态；browser errors:',errors)
    finally:
        c.call('Browser.close');c.close();chrome.wait(timeout=10);log.close()
        req=urllib.request.Request(base+'/api/quit',data=b'{}',headers={'Content-Type':'application/json','Origin':base})
        try:urllib.request.urlopen(req)
        except Exception:pass
        shutil.rmtree(f['base'],ignore_errors=True)

if __name__=='__main__':main()
