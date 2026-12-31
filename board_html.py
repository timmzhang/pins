"""看板前端 SPA（HTML/CSS/JS 单页应用），run_server 把它原样作为 / 的 HTTP 响应体返回。

纯字符串常量，无任何 Python 逻辑，只依赖 pins.py 暴露的 /api/* JSON 契约。
当前架构见 docs/technical-architecture.md。
"""

BOARD_HTML = r"""<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pins 看板</title>
<!-- tab 图标：内联 SVG data URI（📌 与页头 h1 同一符号），零额外请求、不新增静态路由。
     阅读页打开后由 setFaviconFrom() 换成对应文件类型的图标（见 openDocumentView）。 -->
<link id="favicon" rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext x='50' y='50' font-size='84' text-anchor='middle' dominant-baseline='central'%3E%F0%9F%93%8C%3C/text%3E%3C/svg%3E">
<style>
  :root{--bg:#fafaf8;--panel:#fff;--card:#fff;--muted:#8a8880;--line:#eae8e3;--fg:#24231f;
    --subtle:#f2f1ee;--text-2:#5e5c56;--text-4:#a8a6a1;--alert:#c0392b;--notice:#c89b3c;--rail:#b9c0cc}
  *{box-sizing:border-box}
  body{margin:0;font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--fg)}
  header{display:flex;align-items:center;gap:12px;padding:12px 18px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:5}
  header h1{font-size:15px;margin:0 4px 0 0;font-weight:600;white-space:nowrap}
  header .spacer{flex:1;min-width:0}
  .board-filters{display:flex;align-items:center;gap:12px;min-width:0;overflow-x:auto;scrollbar-width:none;padding:6px 0;margin:-6px 0}
  .board-filters::-webkit-scrollbar{display:none}
  .board-filters>*{flex-shrink:0}
  .ins-range{display:inline-flex;gap:2px;background:#f2f1ee;border-radius:8px;padding:2px}.ins-range button{font-size:14px;border:0;background:transparent;padding:5px 10px;white-space:nowrap}.ins-range button[aria-pressed=true],.ins-range a[aria-current=page]{background:white;box-shadow:0 1px 2px #14171c12;font-weight:600}
  .page-tabs{flex:0 0 auto}.page-tabs a{font-size:13px;line-height:18px;padding:4px 10px;border-radius:6px;color:var(--text-2);text-decoration:none;white-space:nowrap}.page-tabs a[aria-current=page]{color:var(--fg)}
  #gen{font-size:13px;white-space:nowrap}
  /* 筛选胶囊（filter pill）；标签筛选也用同一颗胶囊，不再嵌 chip。 */
  .pill{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line);border-radius:999px;padding:6px 13px;background:var(--card);cursor:pointer;font-size:13px;user-select:none;white-space:nowrap;transition:background .12s,border-color .12s}
  .pill:hover{background:#f6f7f9}
  .pill .pl{color:var(--muted)}
  .pill .pv{color:var(--fg);font-weight:600;display:inline-flex;align-items:center;gap:6px}
  .pill .pr{color:#5b6472;font-variant-numeric:tabular-nums}
  .pill .chev{display:inline-flex;color:#9aa0ab;line-height:0}
  .pill .px{border:none;background:none;cursor:pointer;padding:2px;margin:-2px;line-height:0;color:#6d8dd1;border-radius:50%}
  .pill.on{background:#e3edfd;border-color:#c6d9fb}
  .pill.on:hover{background:#d9e7fc}
  .pill.on .pl{color:#6b83b8}
  .pill.on .pv{color:#1e40af}
  .pill.on .pr{color:#3a5da8}
  .pill.on .px:hover{color:#1e40af;background:#c6d9fb}
  /* 标签筛选与其它 select 胶囊同构：已选标签写成一行文字，最多 3 个，其余折成 +N。 */
  .pill .pv.tv{display:inline-block;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .pill .pv.tv .ti{display:inline-flex;align-items:center;gap:3px;vertical-align:top}
  .pill .pv.tv .ti svg{width:13px;height:13px;color:#3a5da8}
  .pill .pm{color:#3a5da8;font-weight:600;font-variant-numeric:tabular-nums}
  .filter-pills{display:flex;align-items:center;gap:12px}
  .filter-sep{width:1px;height:22px;background:var(--line);flex:0 0 auto}
  #filterMore{position:relative;width:34px;height:34px;display:inline-flex;align-items:center;justify-content:center;
    border:1px solid var(--line);border-radius:50%;background:var(--card);color:#7b8491;cursor:pointer;flex:0 0 auto}
  #filterMore:hover,#filterMore.on{background:#eef4fe;border-color:#c6d9fb;color:#2563eb}
  #filterMore svg{width:16px;height:16px}
  #filterMoreBadge{position:absolute;top:-5px;right:-5px;display:none;align-items:center;justify-content:center;
    min-width:17px;height:17px;padding:0 4px;border:2px solid #fff;border-radius:999px;background:#2563eb;color:#fff;
    font-size:10px;font-weight:700;line-height:1}
  #filterMoreBadge.show{display:inline-flex}
  #filterMenu{position:fixed;display:none;width:220px;padding:12px 14px;background:#fff;border:1px solid var(--line);
    border-radius:12px;box-shadow:0 10px 28px rgba(20,23,28,.16);z-index:60}
  #filterMenu.show{display:block}
  #filterMenu .fm-title{padding:1px 4px 8px;color:#8a8f99;font-size:12px;font-weight:600}
  #filterMenu .fm-row{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:8px 4px;font-size:13px}
  #filterMenu .fm-switch{position:relative;width:34px;height:20px;padding:0;border:0;border-radius:999px;
    background:#d6dae1;cursor:pointer;transition:background .15s}
  #filterMenu .fm-switch::after{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;
    border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(20,23,28,.22);transition:transform .15s}
  #filterMenu .fm-switch.on{background:#2f6fec}
  #filterMenu .fm-switch.on::after{transform:translateX(14px)}
  /* 任务搜索框：外壳复用 pill（含 .on 高亮态），输入即过滤，× 清除 */
  #searchWrap{cursor:text;margin-left:2px}
  #searchWrap input{border:none;outline:none;background:none;font:inherit;font-size:13px;width:132px;color:var(--fg);padding:0}
  #searchWrap input::placeholder{color:#b6bac1}
  #searchWrap .sic{color:#9aa0ab;flex:0 0 auto}
  #searchWrap.on .sic{color:#3a5da8}
  #searchWrap .px{display:none}
  #searchWrap.on .px{display:inline-flex}
  #resetFilters{color:#2563eb;font-size:13px;cursor:pointer;display:none}
  #resetFilters:hover{text-decoration:underline}
  #ddMenu{position:fixed;display:none;background:#fff;border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(20,23,28,.14);padding:5px;z-index:60;min-width:130px;max-width:min(360px,calc(100vw - 24px));max-height:70vh;overflow-y:auto}
  #ddMenu.show{display:block}
  /* macOS 覆盖式滚动条静止时不可见：选项超出 70vh 时菜单看起来像列表到底了，
     筛选器比新建卡片多「全部 / 未分配」两行，最后的仓库恰好被截走，被误读成两处数据不一致。
     自定义滚动条让 Chrome 改用常显滚动条，可滚动的事实一眼可见；不溢出时不出现。 */
  #ddMenu::-webkit-scrollbar{width:10px}
  #ddMenu::-webkit-scrollbar-track{background:transparent}
  #ddMenu::-webkit-scrollbar-thumb{background:#d5d3cc;border-radius:5px;border:3px solid #fff}
  #ddMenu::-webkit-scrollbar-thumb:hover{background:#aaa69a}
  #ddMenu .opt{padding:7px 12px;border-radius:7px;font-size:13px;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:16px;white-space:nowrap}
  #ddMenu .opt:hover{background:#f2f4f7}
  #ddMenu .opt.cur{color:#2563eb;font-weight:600}
  /* 状态/优先级下拉：值与选项带状态色图标（复用列头 icon）/ 优先级色点+彩色文案 */
  #ddMenu .opt>span:first-child{display:inline-flex;align-items:center;gap:7px;min-width:0;overflow:hidden;text-overflow:ellipsis}
  #ddMenu .opt>span:first-child>svg{width:13px;height:13px;flex:0 0 auto}
  #ddMenu .dd-hd{padding:6px 12px 4px;font-size:11px;color:#8a8f99;font-weight:600;cursor:default}
  #ddMenu .dd-sep{height:1px;margin:4px 7px;background:#eceff3}
  #ddMenu.tag-picker{width:328px;max-height:min(620px,calc(100vh - 24px));padding:13px 14px 14px;overflow-y:auto}
  #ddMenu.tag-picker .tag-search{display:flex;align-items:center;gap:7px;height:30px;color:#a8a6a1}
  #ddMenu.tag-picker .tag-search svg{width:14px;height:14px;flex:0 0 auto}
  #ddMenu.tag-picker .tag-search input{min-width:0;flex:1;border:0;outline:0;background:transparent;padding:0;
    font:13px/1.4 inherit;color:var(--fg)}
  #ddMenu.tag-picker .tag-search input::placeholder{color:#a8a6a1}
  #ddMenu.tag-picker .tag-picker-sep{height:1px;margin:9px -14px 13px;background:#eceff3}
  #ddMenu.tag-picker .tag-picker-group+.tag-picker-group{margin-top:15px}
  #ddMenu.tag-picker .tag-picker-title{margin-bottom:9px;color:#a8a6a1;font-size:11px;font-weight:600;letter-spacing:.05em;cursor:default}
  #ddMenu.tag-picker .tag-picker-cloud{display:flex;align-items:center;flex-wrap:wrap;gap:7px}
  #ddMenu.tag-picker .picker-chip:focus-visible{outline:2px solid #9fb7d1;outline-offset:2px}
  #ddMenu.tag-picker .tag-picker-none{margin-top:10px;color:#a8a6a1;font-size:12px}
  #ddMenu.tag-picker .tag-picker-footer{display:flex;align-items:center;justify-content:space-between;margin:14px -14px -14px;
    padding:10px 14px;border-top:1px solid #eceff3;color:#8a8880;font-size:12px}
  #ddMenu.tag-picker .tag-picker-clear{border:0;background:transparent;padding:2px 0;color:#5e5c56;font:inherit;cursor:pointer}
  #ddMenu.tag-picker .tag-picker-clear:hover{color:#24231f;text-decoration:underline}
  /* 工具选择只压暗目标所在的 doing 列：打开时 JS 把该节点挂到 .col 内。 */
  #toolPickScrim{position:absolute;inset:0;border-radius:12px;background:rgba(20,23,28,.40);z-index:80;opacity:0;
    pointer-events:none;transition:opacity .18s ease}
  #toolPickScrim.show{opacity:1;pointer-events:auto}
  #ddMenu.tool-picker{transform:translate(-50%,-50%);width:min(280px,calc(100vw - 32px));
    min-width:0;padding:18px;border:0;border-radius:16px;z-index:90;box-shadow:0 24px 64px rgba(20,23,28,.28);
    animation:toolPickerIn .18s cubic-bezier(.2,.8,.2,1)}
  #ddMenu.tool-picker .dd-hd{padding:2px 8px 12px;font-size:16px;font-weight:650;color:var(--fg)}
  #ddMenu.tool-picker .tool-picker-help{margin:-7px 8px 8px;color:#8a8f99;font-size:11px;line-height:1.45}
  #ddMenu.tool-picker .opt{padding:11px 10px;font-size:15px;border-radius:9px}
  #ddMenu.tool-picker .opt:focus,#ddMenu.action-menu .opt:focus{outline:none;background:#f2f4f7}
  #ddMenu.tool-picker .opt.last-used{background:#f2f3f5}
  #ddMenu.tool-picker .tool-picker-action,#ddMenu.action-menu .tool-picker-action{display:none;color:#2563eb;font-size:12px;font-weight:600}
  #ddMenu.tool-picker .opt:hover .tool-picker-action,#ddMenu.tool-picker .opt:focus .tool-picker-action,
  #ddMenu.action-menu .opt:hover .tool-picker-action,#ddMenu.action-menu .opt:focus .tool-picker-action{display:inline-flex}
  /* 键盘导航时忽略停在旧行上的静止鼠标；鼠标再次移动会移除 keyboard-nav 并把焦点
     同步回悬停行，因此任一时刻都只有一行展示高亮和「启动 ↵」。 */
  #ddMenu.tool-picker.keyboard-nav .opt:hover:not(:focus),#ddMenu.action-menu.keyboard-nav .opt:hover:not(:focus){background:transparent}
  #ddMenu.tool-picker.keyboard-nav .opt:hover:not(:focus) .tool-picker-action,
  #ddMenu.action-menu.keyboard-nav .opt:hover:not(:focus) .tool-picker-action{display:none}
  #ddMenu.tool-picker .tool-picker-fact{color:#7b8492;font-size:12px;font-weight:600}
  #ddMenu.session-menu{width:min(360px,calc(100vw - 24px));max-width:calc(100vw - 24px);padding:12px 14px;border-radius:14px}
  #ddMenu.session-menu .dd-hd{padding:0 0 10px;font-size:15px;font-weight:650;color:var(--fg)}
  #ddMenu.session-menu .session-opt{display:grid;grid-template-columns:minmax(0,1fr) auto;padding:8px 0;font-size:14px;gap:12px}
  #ddMenu.session-menu .session-tool{display:inline-flex;align-items:center;gap:9px;min-width:0;font-weight:500}
  #ddMenu.session-menu .session-kind{flex:0 0 auto;border-radius:7px;padding:3px 9px;font-size:12px;font-weight:600}
  #ddMenu.session-menu .session-kind.resume{color:#1d5fbf;background:#dbeafe}
  #ddMenu.session-menu .session-kind.switch{color:#5f6368;background:#f2f3f5}
  #ddMenu.session-menu .session-kind.select{color:#1d5fbf;background:#edf4ff}
  #ddMenu.session-menu .session-kind.association{visibility:hidden}
  #ddMenu.session-menu .session-opt:hover .session-kind.association,
  #ddMenu.session-menu .session-opt:focus .session-kind.association{visibility:visible}
  #ddMenu.session-menu .session-help{margin-top:7px;padding-top:9px;border-top:1px solid #eef0f2;
    color:#8a8f99;font-size:11px;line-height:1.55;white-space:normal}
  #ddMenu.launch-failure-menu{width:min(360px,calc(100vw - 24px));padding:15px 16px;border:1px solid #dfe2e7;
    border-radius:12px;background:#fff}
  .launch-failure-head{display:flex;align-items:center;gap:8px;color:#c0392b;font-size:14px;font-weight:650}
  .launch-failure-head svg{width:18px;height:18px;flex:0 0 18px}
  .launch-failure-context{display:flex;align-items:center;gap:7px;margin-top:5px;color:#8b919d;font-size:11.5px;white-space:nowrap}
  .launch-failure-context .tool-context{display:inline-flex;align-items:center;gap:5px;color:#596170;font-weight:500}
  .launch-failure-context .tool-pick-img{width:14px;height:14px;border-radius:3px}
  .launch-failure-context .dotsep{color:#b0b5bd}
  .launch-diagnostic{margin-top:12px;border:1px solid #dfe2e7;border-radius:9px;background:#f8f9fb;overflow:hidden}
  .launch-diagnostic-head{display:flex;align-items:center;gap:8px;padding:8px 9px 0}
  .launch-diagnostic-title{color:#8b919d;font-size:10.5px;font-weight:650;letter-spacing:.08em}
  .launch-diagnostic-copy{display:inline-flex;align-items:center;gap:4px;margin-left:auto;border:1px solid #d9dde4;background:#fff;
    border-radius:6px;padding:2px 7px;color:#596170;font-size:10.5px;cursor:pointer}
  .launch-diagnostic-copy:hover{border-color:#80adf5;color:#2563eb;background:#fff}
  .launch-diagnostic-copy svg{width:11px;height:11px}
  .launch-diagnostic-body{display:-webkit-box;padding:5px 9px 9px;color:#4b5563;font:11px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;
    white-space:pre-wrap;overflow-wrap:anywhere;-webkit-box-orient:vertical;-webkit-line-clamp:4;overflow:hidden}
  .launch-log-more{display:flex;align-items:center;justify-content:center;gap:5px;width:100%;border:0;border-top:1px solid #e8eaee;
    background:transparent;padding:6px;color:#8b919d;font-size:10.5px;cursor:pointer}
  .launch-log-more:hover{color:#2563eb;background:#fff}
  .launch-log-more svg{width:11px;height:11px;transition:none}
  .launch-diagnostic.open .launch-log-more svg{transform:rotate(180deg)}
  .launch-log-full{display:none;margin:0;padding:8px 9px;border-top:1px solid #e8eaee;background:#fff;color:#687080;
    font:10.5px/1.65 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:180px;overflow:auto}
  .launch-diagnostic.open .launch-log-full{display:block}
  .launch-failure-actions{margin-top:14px;display:inline-flex;flex-direction:column;align-items:stretch;max-width:100%}
  .launch-retry-split{display:flex}
  .launch-retry-main{flex:1;min-width:0;display:flex;align-items:center;gap:6px;height:30px;padding:0 10px 0 9px;
    border:1px solid #d5d8de;border-right:0;border-radius:7px 0 0 7px;background:#fff;color:#343a43;
    font-size:12px;font-weight:600;cursor:pointer}
  .launch-retry-main:hover{border-color:#80adf5;background:#f8fbff;color:#2563eb}
  .launch-retry-main:focus-visible{outline:2px solid #a9bbf7;outline-offset:2px;position:relative;z-index:1}
  .launch-retry-main svg{width:14px;height:14px;flex:0 0 auto;color:#596170}
  .launch-retry-main:hover svg{color:#2563eb}
  .launch-retry-main .verb{font-weight:600;white-space:nowrap}
  .launch-retry-main .sep{width:1px;height:14px;background:#e3e6eb;flex:0 0 1px;margin:0 2px}
  .launch-retry-main .tool-pick-img{width:15px;height:15px;border-radius:3px}
  .launch-retry-main .nm{font-weight:500;color:#343a43;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .launch-retry-main:hover .nm{color:#2563eb}
  .launch-switch-toggle{width:28px;height:30px;display:flex;align-items:center;justify-content:center;padding:0;
    border:1px solid #d5d8de;border-radius:0 7px 7px 0;background:#fff;color:#8b919d;cursor:pointer}
  .launch-switch-toggle svg{width:12px;height:12px;transition:transform .15s}
  .launch-switch-toggle:hover,.launch-switch-toggle[aria-expanded="true"]{background:#f3f5f8;color:#343a43}
  .launch-switch-toggle[aria-expanded="true"] svg{transform:rotate(180deg)}
  .launch-retry-split.solo .launch-retry-main{border-right:1px solid #d5d8de;border-radius:7px}
  .launch-retry-split.busy .launch-retry-main,.launch-retry-split.busy .launch-switch-toggle{background:#f5f6f8;
    border-color:#d5d8de;color:#8b919d;cursor:default}
  .launch-retry-split.busy .launch-retry-main .nm{color:#8b919d}
  .launch-retry-spin{width:13px;height:13px;border:2px solid #d5d8de;border-top-color:#596170;
    border-radius:50%;animation:launchRetrySpin .8s linear infinite;flex:0 0 auto}
  @keyframes launchRetrySpin{to{transform:rotate(360deg)}}
  .launch-fresh-branch{display:flex;align-items:center;justify-content:center;gap:5px;margin-top:8px;height:26px;padding:0 9px;
    border:0;border-radius:6px;background:transparent;color:#596170;font-size:11.5px;cursor:pointer}
  .launch-fresh-branch:hover{background:#f3f5f8;color:#2563eb}
  .launch-fresh-branch svg{width:12px;height:12px}
  .launch-switch-list{display:none;margin-top:6px;padding:4px;border:1px solid #e3e6eb;border-radius:9px;background:#fff}
  .launch-switch-list.open{display:block}
  .launch-switch-list .mh{font-size:10.5px;color:#8b919d;padding:3px 8px 2px;letter-spacing:.04em}
  .launch-switch-list button{display:flex;align-items:center;gap:8px;width:100%;height:30px;padding:0 8px;border:0;
    border-radius:6px;background:transparent;color:#343a43;font-size:12px;cursor:pointer;text-align:left}
  .launch-switch-list button:hover,.launch-switch-list button.hl{background:#f3f6ff;color:#2563eb}
  .launch-switch-list button .tool-pick-img{width:15px;height:15px;border-radius:3px;flex:0 0 auto}
  @keyframes toolPickerIn{from{opacity:0;transform:translate(-50%,-48%) scale(.97)}to{opacity:1;transform:translate(-50%,-50%) scale(1)}}
  .tool-pick-img{width:17px;height:17px;object-fit:contain;flex:0 0 auto}
  .pv .ic,#ddMenu .ic{width:12px;height:12px;flex:0 0 auto}
  .icph{display:inline-block;width:12px;flex:0 0 auto} /* 无图标选项（如「全部」）的等宽占位，保证文字左对齐 */
  .pdot{display:inline-block;width:8px;height:8px;border-radius:50%;flex:0 0 auto}
  /* 时间筛选面板：左侧时间项列表 + 右侧起止日期（选预设回显范围，改日期即切自定义） */
  #tmMenu{position:fixed;display:none;background:#fff;border:1px solid var(--line);border-radius:10px;box-shadow:0 8px 24px rgba(20,23,28,.14);z-index:60;overflow:hidden}
  #tmMenu.show{display:flex}
  #tmMenu .tm-list{padding:5px;min-width:108px;border-right:1px solid var(--line)}
  #tmMenu .tm-list .opt{padding:7px 14px;border-radius:7px;font-size:13px;cursor:pointer;white-space:nowrap}
  #tmMenu .tm-list .opt:hover{background:#f2f4f7}
  #tmMenu .tm-list .opt.cur{color:#2563eb;font-weight:600;background:#eef4fe}
  #tmMenu .tm-cal{padding:12px 14px 14px}
  .tm-cal-head{display:flex;align-items:center;margin-bottom:6px}
  .tm-cal-head .mt{flex:1;text-align:center;font-size:13px;font-weight:600;color:var(--fg)}
  .tm-cal-head .nav{border:none;background:none;cursor:pointer;color:#9aa0ab;padding:2px 7px;border-radius:6px;font-size:14px;line-height:1}
  .tm-cal-head .nav:hover{background:#f2f4f7;color:var(--fg)}
  .tm-months{display:flex;gap:20px}
  .tm-grid{display:grid;grid-template-columns:repeat(7,30px);row-gap:2px;align-content:start}
  .tm-grid .wd{height:26px;display:flex;align-items:center;justify-content:center;font-size:12px;color:var(--muted)}
  .tm-grid .d{height:28px;display:flex;align-items:center;justify-content:center;font-size:12.5px;cursor:pointer;border-radius:7px;font-variant-numeric:tabular-nums}
  .tm-grid .d:hover{background:#f2f4f7}
  .tm-grid .d.out{color:#ccd1d9;cursor:default}
  .tm-grid .d.out:hover{background:none}
  .tm-grid .d.ri{background:#e3edfd;border-radius:0}
  .tm-grid .d.rs{background:#2563eb;color:#fff;border-radius:7px 0 0 7px}
  .tm-grid .d.re{background:#2563eb;color:#fff;border-radius:0 7px 7px 0}
  .tm-grid .d.rs.re{border-radius:7px}
  .tm-grid .d.rs:hover,.tm-grid .d.re:hover{background:#1e4fd0}
  .tm-grid .d.today:not(.rs):not(.re){box-shadow:inset 0 0 0 1.5px #2563eb}
  select,button{background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:13px;cursor:pointer}
  button:hover{background:#f0f1f3}
  button:active{transform:scale(.95);background:#e6e8eb}
  #btnRefresh{width:34px;height:34px;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:50%;background:var(--card);color:#7b8491;flex:0 0 auto;padding:0}
  #btnRefresh:hover{background:#f6f7f9}
  #btnRefresh:disabled{opacity:.6;cursor:default}
  #btnRefresh .rfico{width:16px;height:16px;display:block}
  #btnRefresh.loading .rfico{animation:spin .8s linear infinite}
  @keyframes spin{to{transform:rotate(360deg)}}
  /* 底部 toast 是全局回执，必须浮在所有遮罩之上（删除弹层 200、图片浮层 145 都比旧的
     99 高，失败提示会被整块吞掉）；服务端回执常带原因，所以限宽换行而不是撑满一行。 */
  #toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%) translateY(8px);background:#2a2d33;color:#fff;
    padding:8px 18px;border-radius:20px;font-size:13px;line-height:1.6;text-align:center;
    max-width:min(680px,92vw);word-break:break-word;
    opacity:0;pointer-events:none;transition:opacity .2s,transform .2s;z-index:400}
  #toast.show{opacity:.94;transform:translateX(-50%) translateY(0)}
  #toast.warn{background:#b45309}
  /* 带动作的 toast：正文正常换行，右侧动作保持为单行胶囊。只有显示期间才接收点击，
     避免 8 秒后已经透明的动作继续盖住底部看板。 */
  #toast.has-act{display:inline-flex;align-items:center;gap:14px;padding:8px 10px 8px 18px}
  #toast.has-act.show{pointer-events:auto}
  #toast .toast-act{border:0;background:rgba(255,255,255,.16);color:inherit;font:inherit;
    font-size:12.5px;font-weight:600;padding:4px 11px;border-radius:14px;cursor:pointer;white-space:nowrap}
  #toast .toast-act:hover{background:rgba(255,255,255,.26)}
  #svcDown{position:fixed;top:12px;left:50%;transform:translateX(-50%) translateY(-8px);background:#b45309;color:#fff;
    padding:10px 20px;border-radius:10px;font-size:13px;line-height:1.7;max-width:min(660px,92vw);
    box-shadow:0 8px 24px rgba(0,0,0,.28);opacity:0;pointer-events:none;transition:opacity .25s,transform .25s;z-index:300}
  #svcDown.show{opacity:1;pointer-events:auto;transform:translateX(-50%) translateY(0)}
  #svcDown code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:rgba(255,255,255,.18);padding:1px 6px;border-radius:5px;white-space:nowrap}
  /* 系统诊断：顶栏入口 + 右侧面板（列表页 / 详情页两层）+ 日志阅读器。
     方案见 docs/technical-system-diagnostics.md。入口度量与 #filterMore 对齐
     （34×34 圆形、16px 图标），红点复用 #filterMoreBadge 的尺寸与描边。 */
  #diagBtn{position:relative;width:34px;height:34px;display:inline-flex;align-items:center;justify-content:center;
    border:1px solid var(--line);border-radius:50%;background:var(--card);color:#7b8491;cursor:pointer;flex:0 0 auto;padding:0}
  #diagBtn:hover{background:#f6f7f9}
  #diagBtn svg{width:16px;height:16px}
  #diagBtn.alert{background:#fdf3ef;border-color:#f0cabf;color:#b23c2b}
  #diagBtn.alert:hover{background:#fbe9e3}
  #diagBadge{position:absolute;top:-5px;right:-5px;display:none;align-items:center;justify-content:center;
    min-width:17px;height:17px;padding:0 4px;border:2px solid #fff;border-radius:999px;background:var(--alert);color:#fff;
    font-size:10px;font-weight:700;line-height:1}
  #diagBadge.show{display:inline-flex}
  #diagOverlay{position:fixed;inset:0;background:rgba(20,23,28,.35);display:none;z-index:52}
  #diagOverlay.show{display:block}
  #diag{position:absolute;top:0;right:0;height:100%;width:min(540px,94vw);background:#fff;
    box-shadow:-8px 0 34px rgba(0,0,0,.18);overflow:hidden;animation:slidein .18s ease}
  .dg-page{position:absolute;inset:0;display:flex;flex-direction:column;background:#fff}
  /* 详情就地展开：展开区长在行内（占 grid 第 2–4 列，从摘要位置往下接），
     不是行下面另起一块——这样它天然与标题左对齐，也不用再补缩进。
     只 toggle 这一行并懒渲染展开区，面板不重绘（重绘会丢滚动位置和焦点）。 */
  .dg-row.open{background:#f4f7fc;box-shadow:inset 0 1px 0 #dfe6f2,inset 0 -1px 0 #dfe6f2}
  .dg-row.open .dg-chev svg{transform:rotate(90deg)}
  .dg-row.open .dg-desc{display:none}   /* 单行摘要让位给展开区里的全文 */
  .dg-exp{grid-column:2 / 5;margin-top:8px;padding-top:2px;
    display:grid;grid-template-rows:1fr;transition:grid-template-rows .16s ease}
  .dg-exp>div{min-height:0;overflow:hidden}
  .dg-row:not(.open) .dg-exp{grid-template-rows:0fr;margin-top:0}
  @media (prefers-reduced-motion:reduce){.dg-exp{transition:none}}
  .dg-exp .dt-prose{margin:0;padding:10px 12px;border-radius:8px;background:#fff;
    border:1px solid #dde3ec;font-size:12.5px;line-height:1.6}
  .dg-exp .dt-sec{margin-top:12px}
  .dg-exp .dt-sec .h{margin-bottom:6px}
  .dg-exp .dt-kv{font-size:12px}
  .dg-exp .dt-ctx{font-size:11px;line-height:1.65}
  .dg-exp .dt-ctx{background:#fff;border-color:#dde3ec}
  .dg-exp .dt-ctx .ln{grid-template-columns:40px minmax(0,1fr)}
  .dg-exp .dt-ctx .ln .no{background:#f3f5f9}
  .dg-exp .dt-ctx .ln.dim .tx{color:#a3a29d}
  .dg-exp .dt-raw{margin-top:0;padding:8px 10px;font:11px/1.6 ui-monospace,Menlo,monospace;
    background:#fff;border-color:#dde3ec}
  /* 展开区底部的按钮：28px，比二级页那版矮一档——它在列表内部，不该抢行的分量 */
  .dg-exp .dt-acts{display:flex;gap:8px;margin-top:12px;padding:0;border-top:none;background:none}
  .dg-exp .dt-acts .btn{height:28px;padding:0 10px;border-radius:7px;font-size:12px}
  .dg-exp .dt-acts .btn svg{width:12px;height:12px}
  .dg-exp .dt-body{padding:0;overflow:visible;flex:none}
  .dg-exp .dt-log{position:relative;max-height:96px;overflow:hidden}
  .dg-exp .dt-log.all{max-height:none}
  .dg-exp .dt-log:not(.all)::after{content:"";position:absolute;left:0;right:0;bottom:0;height:34px;
    background:linear-gradient(rgba(255,255,255,0),#fff)}
  .dg-exp .dt-log-more{margin-top:6px;border:none;background:none;color:#2563eb;font-size:11.5px;
    padding:0;cursor:pointer}
  .dg-exp .dt-log-more:hover{text-decoration:underline}
  .dg-head{display:flex;align-items:center;gap:10px;min-height:58px;padding:12px 20px;
    border-bottom:1px solid var(--line);flex:0 0 auto}
  .dg-head h2{font-size:15px;font-weight:600;margin:0}
  .dg-head .dg-sub{color:var(--muted);font-size:12px;display:inline-flex;gap:6px}
  .dg-head .dg-sub button{border:none;background:none;padding:0;font:inherit;color:var(--muted);cursor:pointer}
  .dg-head .dg-sub button.on{color:var(--fg);font-weight:600}
  .dg-head .dg-sub button:hover{color:#2563eb}
  .dg-head .dg-spacer{flex:1}
  .dg-close{border:none;background:none;color:var(--muted);padding:4px;line-height:0;border-radius:6px;cursor:pointer}
  .dg-close:hover{color:var(--fg);background:#eef0f3}
  .dg-close svg{width:20px;height:20px}
  .dg-sep{width:1px;height:18px;background:var(--line);flex:0 0 auto}
  .dg-body{flex:1;overflow:auto}
  /* 段头吸顶：滚动时段名不丢；36px + 上下 1px 线，与 13px 条目拉开层级 */
  /* 底色分层：背景只表达「结构」与「指向」，严重度和新旧交给前景元素——
     段头冷灰、行默认纯白、hover/展开淡蓝、严重度只走左 3px 色条、未读走蓝点。
     三种信息落在互不重叠的维度上，叠加时不会互相盖掉。 */
  .dg-sec-head{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:8px;height:36px;padding:0 20px;
    background:#eef0f3;border-top:1px solid #dfe3e8;border-bottom:1px solid #dfe3e8;margin-top:-1px}
  .dg-sec:first-child .dg-sec-head{border-top:none;margin-top:0}
  .dg-sec-head .ic{width:14px;height:14px;color:var(--text-2);display:inline-flex;line-height:0}
  .dg-sec-head .ic svg{width:14px;height:14px}
  .dg-sec-head b{font-size:12px;font-weight:650;letter-spacing:.06em;color:#374151}
  .dg-sec-head .cnt{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;color:var(--text-2);
    font-variant-numeric:tabular-nums}
  .dg-sec-head .cnt i{display:inline-block;width:6px;height:6px;border-radius:50%}
  .dg-sec-head .cnt i.e{background:var(--alert)}
  .dg-sec-head .cnt i.w{background:var(--notice)}
  .dg-sec-head .cnt i.k{background:#6b9b7a}
  .dg-sec-head .r{margin-left:auto;display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:#2563eb;
    border:none;background:none;padding:0;cursor:pointer}
  .dg-sec-head .r:hover{text-decoration:underline}
  .dg-sec-head .r svg{width:12px;height:12px}
  .dg-sec-head .r:disabled{color:var(--text-4);cursor:default;text-decoration:none}
  .dg-sec-head .q{width:14px;height:14px;border-radius:50%;border:1px solid #c9ccd2;color:var(--text-4);font-size:9.5px;
    display:inline-flex;align-items:center;justify-content:center;margin-left:2px;cursor:help;flex:0 0 auto}
  /* 行统一「进入详情」语义，所以只有一种形态、一个 chevron */
  .dg-row{display:grid;grid-template-columns:16px minmax(0,1fr) auto 14px;gap:10px;padding:10px 20px 10px 17px;
    align-items:start;border-left:3px solid transparent;width:100%;text-align:left;border-top:none;
    border-right:none;border-bottom:none;background:#fff;font:inherit;color:inherit}
  .dg-row[role="button"]{cursor:pointer}
  .dg-row[role="button"]:focus-visible{outline:2px solid #93b4f5;outline-offset:-2px}
  .dg-row:hover{background:#f4f7fc}
  .dg-row .st{width:16px;height:16px;margin-top:2px;display:inline-flex;align-items:center;justify-content:center}
  .dg-row .st svg{width:15px;height:15px}
  .dg-row.ok .st{color:#6b9b7a}
  .dg-row.warn .st{color:var(--notice)}
  .dg-row.err .st{color:var(--alert)}
  .dg-row.err{border-left-color:#e2574a}
  .dg-row.warn{border-left-color:#e3ad3f}
  .dg-row.stale{border-left-color:transparent}
  .dg-row.stale .st{color:#b4b8bf}
  .dg-row.stale.rec .st{color:#6b9b7a}
  .dg-row.stale.quiet .st{color:#c9a54a}
  .dg-row.stale .dg-title{color:var(--text-2)}
  .dg-row.stale .dg-desc,.dg-row.stale .dg-tid{color:var(--text-4)}
  .dg-tag{display:inline-block;font-size:10.5px;line-height:16px;padding:0 6px;border-radius:4px;
    background:var(--subtle);color:var(--muted);margin-left:6px;vertical-align:1px}
  .dg-tag.ok{background:#eaf3ec;color:#2f6b45}
  .dg-tag.quiet{background:#f6f1e3;color:#8a6d1f}
  .dg-fold{display:flex;align-items:center;gap:8px;min-height:34px;width:100%;padding:7px 20px 7px 17px;
    border:0;border-left:3px solid transparent;border-top:1px dashed #e5e7eb;background:transparent;
    color:var(--text-4);font:inherit;font-size:12px;text-align:left;cursor:pointer}
  .dg-fold b{font-weight:500;color:var(--muted)}
  .dg-fold svg{width:13px;height:13px;margin-left:auto;flex-shrink:0}
  .dg-fold.open{background:#f7f8fa}
  .dg-fold.open svg{transform:rotate(90deg)}
  .dg-fold:focus-visible{outline:2px solid #93b4f5;outline-offset:-2px}
  .dg-fold-body{background:#fbfbfc;border-bottom:1px solid #eef0f3}
  .dg-fold-body .dg-row:not(.open):not(:hover){background:transparent}
  .dt-prose.muted{color:var(--text-2);border-style:dashed}
  .dt-prose.rec{border:1px solid #cfe3d5;background:#f4faf6;color:#2f6b45}
  .dt-prose.quiet{border:1px dashed #e3d3a3;background:#fcf9f1;color:#7a5f14}
  .dt-prose .ev{font:11px ui-monospace,Menlo,monospace;background:rgba(0,0,0,.05);border-radius:4px;padding:1px 5px}
  .dt-kv .v .dg-tid.dead{color:var(--text-4);border-bottom:0;text-decoration:line-through;cursor:default}
  .dg-row:hover .dg-chev,.dg-row.open .dg-chev{color:#2563eb}
  /* 未读只用时间前的一颗蓝点，不进背景——错误行未读且展开时三者都还看得见 */
  .dg-unread{width:6px;height:6px;border-radius:50%;background:#2563eb;display:inline-block;
    margin:0 6px 1px 0;vertical-align:middle}
  .dg-title{font-size:13px;line-height:1.45;color:var(--fg)}
  .dg-title code{font:11px ui-monospace,Menlo,monospace;background:var(--subtle);border:none;border-radius:4px;
    padding:1px 5px;color:var(--text-2);white-space:nowrap}
  .dg-title .x2{font:11px ui-monospace,Menlo,monospace;color:var(--muted);margin-left:4px}
  /* 列表只做索引：摘要单行截断，全文在详情页 */
  .dg-desc{font-size:12px;color:var(--text-2);margin-top:2px;line-height:1.5;
    white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .dg-tid{font:11px ui-monospace,Menlo,monospace;color:#2563eb}
  button.dg-tid{padding:0;border:0;background:none;text-align:left}
  button.dg-tid:hover{text-decoration:underline}
  .dg-when{font-size:11px;color:var(--text-4);font-variant-numeric:tabular-nums;
    font-family:ui-monospace,Menlo,monospace;white-space:nowrap;margin-top:3px}
  .dg-chev{color:#b9bcc2;margin-top:4px;line-height:0}
  .dg-chev svg{width:13px;height:13px}
  .dg-envchips{display:flex;flex-wrap:wrap;gap:6px;padding:10px 20px 14px;align-items:center}
  .dg-envchips .lead{font-size:11.5px;color:var(--text-4)}
  .dg-envchip{display:inline-flex;align-items:center;gap:5px;height:24px;padding:0 9px;border-radius:99px;
    background:#f2f7f3;color:#2f6b45;font-size:12px;border:none;font-family:inherit}
  .dg-envchip svg{width:12px;height:12px}
  .dg-envchip.browser{max-width:100%;height:auto;min-height:24px;flex-wrap:wrap;padding-top:3px;padding-bottom:3px}
  .dg-envchip.browser svg{flex-shrink:0}
  .dg-envchip .version{font:11px ui-monospace,Menlo,monospace;opacity:.78}
  span.dg-envchip{cursor:default}
  .dg-envchip.off{background:#f3f4f6;color:#9ca3af;text-decoration:line-through}
  .dg-envcat{display:grid;grid-template-columns:16px 64px minmax(0,1fr);gap:0 10px;
    align-items:start;padding:8px 20px 8px 17px;border-left:3px solid transparent}
  .dg-envcat~.dg-envcat{border-top:1px solid #f1f2f4}
  .dg-envcat .st{width:16px;height:16px;margin-top:3px;display:inline-flex;color:#6b9b7a}
  .dg-envcat .st svg{width:15px;height:15px}
  .dg-envcat.warn{border-left-color:#e3ad3f}.dg-envcat.err{border-left-color:#e2574a}
  .dg-envcat.warn .st{color:var(--notice)}.dg-envcat.err .st{color:var(--alert)}
  .dg-envcat .nm{font-size:13px;font-weight:600;line-height:22px}
  .dg-envcat .bd{min-width:0}.dg-envcat .rule{font-size:11.5px;color:var(--text-4);line-height:22px}
  .dg-envcat .rule b{font-weight:500;color:var(--text-2)}
  .dg-envcat.warn .rule b{color:#8a6d1f}.dg-envcat.err .rule b{color:var(--alert)}
  .dg-envcat .chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}
  .dg-envdetail:not(.open){display:none}
  .dg-envchip.warn{background:#fbf4e4;color:#8a6d1f}
  .dg-envchip.err{background:#fdf0ed;color:var(--alert)}
  .dg-empty{padding:8px 20px 16px;display:flex;align-items:center;gap:8px;color:#6b9b7a;font-size:12.5px}
  .dg-empty svg{width:15px;height:15px;flex:0 0 auto}
  .dg-empty.plain{color:var(--muted)}
  .dg-foot{flex:0 0 auto;display:flex;align-items:center;gap:8px;padding:11px 20px;border-top:1px solid var(--line);
    background:#fff;font-size:11.5px;color:var(--text-4)}
  .dg-foot button{border:none;background:none;color:#2563eb;font-size:11.5px;padding:0;cursor:pointer;margin-left:auto}
  .dg-foot button:hover{text-decoration:underline}
  .dg-loading{padding:26px 20px;color:var(--muted);font-size:13px}
  /* ---- 二级详情页 ---- */
  /* .dt-back 现在只剩日志阅读器的「返回诊断 / 返回看板」在用 */
  .dt-back{display:inline-flex;align-items:center;gap:4px;height:30px;padding:0 10px 0 6px;border-radius:7px;
    color:var(--text-2);font-size:12.5px;border:none;background:none;cursor:pointer}
  .dt-back:hover{background:#f0f1f3;color:var(--fg)}
  .dt-back svg{width:15px;height:15px}
  .dt-body{flex:1;overflow:auto;padding:18px 20px 24px}
  .dt-title{display:flex;gap:10px;align-items:flex-start}
  .dt-title .st{width:18px;height:18px;display:inline-flex;margin-top:2px;flex:0 0 auto}
  .dt-title .st svg{width:18px;height:18px}
  .dt-title.err .st{color:var(--alert)}
  .dt-title.warn .st{color:var(--notice)}
  .dt-title.ok .st{color:#6b9b7a}
  .dt-title h3{font-size:16px;font-weight:600;line-height:1.35;margin:0}
  .dt-title .m{font-size:12px;color:var(--text-4);margin-top:3px;font-family:ui-monospace,Menlo,monospace;
    word-break:break-word}
  .dt-title .m code{font:inherit;background:var(--subtle);border:none;border-radius:4px;padding:1px 5px;color:var(--text-2)}
  .dt-sev{display:inline-flex;align-items:center;height:20px;padding:0 8px;border-radius:99px;font-size:11px;
    font-weight:600;margin-left:auto;white-space:nowrap;flex:0 0 auto}
  .dt-sev.err{background:#fdf0ed;color:var(--alert)}
  .dt-sev.warn{background:#fbf4e4;color:#8a6d1f}
  .dt-sev.ok{background:#f2f7f3;color:#2f6b45}
  .dt-prose{margin:14px 0 0;padding:12px 14px;border-radius:9px;background:#f8f9fb;border:1px solid #e8eaee;
    font-size:13px;line-height:1.65;color:var(--fg);word-break:break-word}
  .dt-sec{margin-top:18px}
  .dt-sec .h{font-size:10.5px;letter-spacing:.08em;font-weight:650;color:#8b919d;margin-bottom:7px;
    display:flex;align-items:center;gap:8px}
  .dt-sec .h .r{margin-left:auto;font-weight:500;letter-spacing:0;font-size:11.5px;color:#2563eb;
    display:inline-flex;gap:4px;align-items:center;border:none;background:none;padding:0;cursor:pointer}
  .dt-sec .h .r:hover{text-decoration:underline}
  .dt-kv{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:5px 14px;font-size:12.5px}
  .dt-kv .k{font-family:ui-monospace,Menlo,monospace;font-size:11.5px;color:var(--muted);padding-top:1px}
  .dt-kv .v{color:var(--fg);word-break:break-word}
  .dt-kv .v .dg-tid{border-bottom:1px dashed #9db6ec;cursor:pointer}
  .dt-ctx{border:1px solid var(--line);border-radius:9px;overflow:hidden;
    font:11.5px/1.7 ui-monospace,Menlo,monospace;background:#fbfbfa}
  .dt-ctx .ln{display:grid;grid-template-columns:44px minmax(0,1fr)}
  .dt-ctx .ln .no{color:#b4b7bd;text-align:right;padding:0 10px 0 0;user-select:none;background:#f3f3f1;
    align-self:stretch}
  .dt-ctx .ln .tx{white-space:pre-wrap;word-break:break-all;padding:0 10px;color:#5a5955}
  .dt-ctx .ln.cur{background:#fff5e6}
  .dt-ctx .ln.cur .no{background:#f5e6c8;color:#8a6d1f;font-weight:600}
  .dt-ctx .ln.cur .tx{color:var(--fg)}
  .dt-raw{background:#f7f7f5;border:1px solid var(--line);border-radius:8px;padding:9px 11px;
    font:11.5px/1.7 ui-monospace,Menlo,monospace;color:#4b4a45;white-space:pre-wrap;word-break:break-all}
  .dt-cmd{display:flex;align-items:center;gap:8px;background:#0f172a;border-radius:8px;padding:9px 11px;
    font:11.5px/1.6 ui-monospace,Menlo,monospace;color:#e5e7eb;word-break:break-all}
  .dt-probe{font:11.5px/1.9 ui-monospace,Menlo,monospace;color:var(--text-2)}
  .dt-probe .miss{color:#b9bcc2}
  .dt-probe .hit{color:#2f6b45}
  .dt-acts{display:flex;gap:8px;padding:12px 20px;border-top:1px solid var(--line);background:#fff;
    flex:0 0 auto;flex-wrap:wrap}
  .dt-acts .btn{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border-radius:8px;
    border:1px solid #d6dae1;background:#fff;color:var(--fg);font-size:12.5px;font-weight:500;cursor:pointer;
    font-family:inherit}
  .dt-acts .btn:hover{background:#f6f7f9}
  .dt-acts .btn svg{width:13px;height:13px;color:var(--text-2)}
  .dt-acts .btn.primary{background:#2563eb;border-color:#2563eb;color:#fff}
  .dt-acts .btn.primary:hover{background:#1d4fd7}
  .dt-acts .btn.primary svg{color:#fff}
  .dt-acts .btn.ghost{border-color:transparent;color:var(--text-2)}
  .dt-acts .btn.ghost:hover{background:#f0f1f3}
  /* ---- 日志阅读器（复用 #docOverlay 全屏） ---- */
  #docOverlay.logview .doc-scroll{padding:0;overflow:hidden}
  #docOverlay.logview .doc-page{width:100%;height:100%;padding:0;margin:0}
  /* 日志不是任务产物：没有可导出的渲染稿、没有 Finder 目标、也没有「原文」路由 */
  #docOverlay.logview .doc-export,
  #docOverlay.logview .doc-reveal-current,
  #docOverlay.logview .doc-raw{display:none}
  .rd-bar .rd-path{font:11.5px ui-monospace,Menlo,monospace;color:var(--text-4)}
  #docOverlay.logview .doc-content{max-width:none;width:100%;height:100%;font-size:inherit;line-height:inherit}
  .rd-wrap{height:100%;display:flex;flex-direction:column;min-height:0;position:relative}
  .rd-bar{height:46px;display:flex;align-items:center;gap:10px;padding:0 16px;border-bottom:1px solid var(--line);
    background:#fff;flex:0 0 auto}
  .rd-bar .search{margin-left:auto;display:inline-flex;align-items:center;gap:6px;height:30px;width:280px;
    padding:0 10px;border:1px solid #d6dae1;border-radius:7px;background:#fff}
  .rd-bar .search svg{width:13px;height:13px;color:var(--text-4);flex:0 0 auto}
  .rd-bar .search input{border:none;outline:none;background:none;font:12px inherit;flex:1;min-width:0;color:var(--fg)}
  .rd-bar .search .hits{font:10.5px ui-monospace,Menlo,monospace;color:var(--text-4);white-space:nowrap}
  .rd-bar .ib{width:30px;height:30px;border:1px solid #d6dae1;border-radius:7px;display:inline-flex;
    align-items:center;justify-content:center;color:var(--text-2);background:#fff;cursor:pointer;flex:0 0 auto}
  .rd-bar .ib:hover{background:#f6f7f9}
  .rd-bar .ib svg{width:14px;height:14px}
  .rd-bar .ib.on{background:#eef3fb;border-color:#b9cdf0;color:#2563eb}
  .rd-main{flex:1;display:grid;grid-template-columns:200px minmax(0,1fr);min-height:0}
  .rd-side{border-right:1px solid var(--line);background:#fff;padding:12px 0;overflow:auto}
  .rd-side .lb{font-size:10.5px;letter-spacing:.08em;font-weight:650;color:#8b919d;padding:0 14px 8px}
  .rd-side .lb2{margin-top:16px}
  .rd-file{display:flex;align-items:center;gap:8px;padding:7px 14px;font-size:12.5px;color:var(--text-2);
    width:100%;border:none;background:none;cursor:pointer;text-align:left;font-family:inherit}
  .rd-file:hover{background:#f6f7f9}
  .rd-file svg{width:13px;height:13px;color:var(--text-4);flex:0 0 auto}
  .rd-file .sz{margin-left:auto;font:10.5px ui-monospace,Menlo,monospace;color:var(--text-4)}
  .rd-file.on{background:#eef3fb;color:var(--fg);font-weight:500}
  .rd-file.on svg{color:#2563eb}
  .rd-flt{display:flex;align-items:center;gap:8px;padding:6px 14px;font-size:12.5px;color:var(--text-2);
    width:100%;border:none;background:none;cursor:pointer;text-align:left;font-family:inherit}
  .rd-flt:hover{background:#f6f7f9}
  .rd-flt.on{background:#eef3fb;color:var(--fg);font-weight:500}
  .rd-flt i{width:9px;height:9px;border-radius:50%;display:inline-block;flex:0 0 auto}
  .rd-flt i.e{background:var(--alert)}
  .rd-flt i.w{background:var(--notice)}
  .rd-flt i.a{background:#c9ccd2}
  .rd-flt .n{margin-left:auto;font:11px ui-monospace,Menlo,monospace;color:var(--text-4)}
  .rd-code{background:#fff;overflow:auto;font:12px/1.75 ui-monospace,SFMono-Regular,Menlo,monospace}
  .rd-code .ln{display:grid;grid-template-columns:56px minmax(0,1fr)}
  .rd-code .ln .no{color:#b4b7bd;text-align:right;padding-right:12px;user-select:none;background:#fafafa;
    border-right:1px solid #eeeff1}
  .rd-code .ln .tx{white-space:pre;padding:0 14px;color:#4b4a45}
  .rd-code.wrap .ln .tx{white-space:pre-wrap;word-break:break-all}
  /* 日志行着色：详情页的上下文块和全屏阅读器共用一套。严重度是同一套后缀规则
     判出来的，颜色也必须同源——两处分叉就会出现「同一条事件在两个页面不同色」 */
  .dt-ctx .ln .tx .ts,.rd-code .ln .tx .ts{color:#9ca3af}
  .dt-ctx .ln .tx .pid,.rd-code .ln .tx .pid{color:#b4b7bd}
  .dt-ctx .ln .tx .ev,.rd-code .ln .tx .ev{font-weight:600;color:#374151}
  .dt-ctx .ln .tx .ev.e,.rd-code .ln .tx .ev.e{color:var(--alert)}
  .dt-ctx .ln .tx .ev.w,.rd-code .ln .tx .ev.w{color:#8a6d1f}
  .dt-ctx .ln .tx .k,.rd-code .ln .tx .k{color:#6b7280}
  .rd-code .ln .tx mark{background:#fde68a;color:inherit;border-radius:2px}
  .rd-code .ln.cur{background:#fff5e6;box-shadow:inset 3px 0 0 var(--notice)}
  .rd-code .ln.cur .no{background:#f5e6c8;color:#8a6d1f;font-weight:600}
  .rd-code .ln.e{background:#fffafa}
  .rd-fold{grid-column:1/-1;padding:2px 14px 2px 56px;color:#a3a29d;font-size:11px;cursor:pointer;
    border:none;background:#fafafa;text-align:left;width:100%;font-family:inherit}
  .rd-fold:hover{background:#f2f3f4;color:var(--text-2)}
  .rd-jump{position:absolute;right:16px;bottom:14px;display:inline-flex;align-items:center;gap:6px;height:30px;
    padding:0 12px;border-radius:99px;background:#111827;color:#fff;font-size:12px;border:none;cursor:pointer;
    box-shadow:0 4px 14px rgba(0,0,0,.18);font-family:inherit}
  .rd-jump svg{width:12px;height:12px}
  .rd-note{padding:10px 16px;background:#fff8ee;border-bottom:1px solid #f0dcb4;color:#8a6d1f;font-size:12px}
  .muted{color:var(--muted)}
  /* 看板是拖拽面：禁文本选择，避免列空白区点击/双击时选区蹭到相邻列标题；输入框内放行 */
  .board{display:flex;gap:12px;padding:16px;align-items:stretch;overflow-x:auto;height:calc(100vh - 58px);user-select:none;-webkit-user-select:none;background:var(--bg)}
  .board input,.board textarea{user-select:text;-webkit-user-select:text}
  .col{--tint:var(--panel);--cardbg:var(--card);--ctone:var(--text-4);--colbg:var(--tint);background:var(--tint);border:1px solid var(--line);border-radius:10px;width:360px;flex:0 0 360px;display:flex;flex-direction:column;height:100%;position:relative}
  .col.s-idea{--tint:#f2f0f9;--cardbg:#fcfbfe;--ctone:#8b7bb8}
  .col.s-backlog{--tint:#ecf2fa;--cardbg:#fafcfe;--ctone:#6b8cb5}
  .col.s-doing{--tint:#faf2e4;--cardbg:#fffcf6;--ctone:#c89b3c}
  .col.s-done{--tint:#ecf4ea;--cardbg:#f9fcf8;--ctone:#6b9b7a}
  .col.s-archived{--tint:#f1f0ec;--cardbg:#fbfbf9;--ctone:#a8a6a1}
  /* 状态筛选后单列铺满整页，卡片网格流式排布 */
  .col.solo{width:auto;flex:1}
  .col.solo .col-body{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));align-content:start;gap:10px}
  /* 两侧的折叠列保留槽位宽度，中间各列保持原位。 */
  .edge-slot{flex:0 0 360px;width:360px;position:relative}
  .edge-slot .col{width:100%;height:100%;flex:none}
  .edge-slot .col.folded{width:56px;height:100%;background:var(--card);border:1px solid var(--line);border-radius:12px;box-sizing:border-box;
    display:flex;flex-direction:column;align-items:center;gap:12px;padding:12px 0;cursor:pointer;box-shadow:0 1px 2px rgba(20,23,28,.04)}
  .edge-slot .col.folded.s-idea{margin-left:auto}
  .col.folded.s-idea .rail-add{display:none;align-items:center;justify-content:center;width:24px;height:24px;border-radius:7px;
    border:0;background:none;color:#9aa0ab;cursor:pointer;padding:0;margin:0}
  .col.folded.s-idea .rail-add svg{width:15px;height:15px}
  .col.folded.s-idea:hover .rail-add,.col.folded.s-idea:focus-within .rail-add{display:inline-flex}
  .col.folded.s-idea .rail-add:hover{background:#e8eaee;color:#1f2329}
  .edge-slot .col.folded.s-idea.pasted{background:#e6e1fb;box-shadow:0 0 0 3px #efecfc}
  .col.folded:hover{box-shadow:0 2px 10px rgba(20,23,28,.10)}
  .col.folded.drop{outline:2px dashed #93b4f6;outline-offset:-3px}
  .col.folded.f-empty{background:none;border:1.5px dashed #c4c9d4;box-shadow:none}
  .col.folded .fold-chev{display:inline-flex;align-items:center;justify-content:center;color:#9aa0ab;width:36px;height:36px;border-radius:9px}
  .col.folded:hover .fold-chev{color:var(--fg);background:#f0f1f3}
  .col.folded .fold-chev svg{width:16px;height:16px;transform:rotate(-90deg)}  /* 与展开态列头图标同 16px */
  .col.folded.s-idea .fold-chev svg{transform:rotate(90deg)}
  .col.folded .flabel{writing-mode:vertical-rl;text-orientation:upright;font-size:14.5px;font-weight:600;color:#6b7280;
    letter-spacing:4px;user-select:none}
  /* 数字不再混排在竖排文案里（去掉「· N」）：独立成圆形徽标；竖条底是白卡，徽标用浅灰底才不融合 */
  .col.folded .fcnt{display:inline-flex;align-items:center;justify-content:center;min-width:26px;height:26px;padding:0 7px;box-sizing:border-box;
    background:#eef0f3;border-radius:999px;color:#6b7280;font-weight:600;font-size:12.5px;font-variant-numeric:tabular-nums;user-select:none}
  .col.folded.f-empty .flabel{color:#9aa0ab}
  .col.folded.f-empty .fcnt{color:#9aa0ab}
  /* 折叠是低频布局操作：默认隐藏，鼠标移入整列时才淡入（新增 + 保持常驻） */
  .fold-btn{border:none;background:none;color:#9aa0ab;cursor:pointer;padding:5px;border-radius:7px;display:inline-flex;align-items:center;position:relative;opacity:0;transition:opacity .15s}
  .col:hover .fold-btn{opacity:1}
  /* 透明扩展点击区（显示不变），横向收一点避免盖住旁边的＋按钮 */
  .fold-btn::before{content:"";position:absolute;inset:-7px -3px}
  .fold-btn:hover{background:#e8eaee;color:var(--fg)}
  .fold-btn svg{width:16px;height:16px;transform:rotate(90deg)}
  .s-idea .fold-btn svg{transform:rotate(-90deg)}
  .col-head{height:50px;flex:0 0 50px;padding:14px 14px 10px;font-weight:700;font-size:16px;color:#1f2329;display:flex;justify-content:space-between;align-items:center}
  .col-head .chd{display:inline-flex;align-items:center;gap:8px;letter-spacing:.2px}
  .col-head .ic{width:8px;height:8px;flex:0 0 auto}
  .col-head .cnt{display:inline-flex;align-items:center;justify-content:center;margin-left:4px;min-width:20px;height:20px;padding:0 7px;border-radius:999px;background:var(--card);color:color-mix(in srgb,var(--ctone) 78%,var(--text-2));font-weight:600;font-size:13px;line-height:20px;font-variant-numeric:tabular-nums;vertical-align:1px}
  .col-head .chd-r{display:inline-flex;align-items:center;gap:8px}
  /* ＋ 与折叠按钮同规格（5px 内边距 + 16px 图标），两个按钮盒子等大对齐 */
  .add-card{border:none;background:none;color:#9aa0ab;cursor:pointer;padding:5px;border-radius:7px;display:inline-flex;align-items:center}
  .add-card svg{width:16px;height:16px}
  .add-card:hover{background:#e8eaee;color:var(--fg)}
  /* 新增卡片表单：标题一等公民（无边框），选填项收成属性胶囊，整卡只有外层一个边框 */
  .created-pending{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;overflow-wrap:anywhere}
  .created-pending small{display:block;margin-top:6px;color:var(--muted)}
  .created-pending button{margin-top:6px}
  .add-form{display:flex;flex-direction:column;gap:8px;background:var(--card);border:1px solid #93b4f6;border-radius:10px;padding:12px;box-shadow:0 1px 2px rgba(20,23,28,.05)}
  .add-form .af-title{width:100%;box-sizing:border-box;border:none;outline:none;background:none;font:inherit;font-size:14px;font-weight:600;color:var(--fg);padding:2px 1px}
  .add-form .af-title::placeholder{color:#b6bac1;font-weight:400}
  /* 自适应长高（同 .supp-ta/.sec-ta），超限展开近全屏弹层，见 .ta-wrap/.ta-expand */
  .add-form .af-desc{width:100%;box-sizing:border-box;border:none;outline:none;resize:none;overflow-y:hidden;min-height:56px;background:#f6f7f9;border-radius:8px;padding:8px 30px 8px 10px;font:inherit;font-size:13px;color:var(--fg)}
  .add-form .af-desc::placeholder{color:#b6bac1}
  .add-form .ta-expand{background:#f6f7f9}
  .add-form .ta-expand:hover{background:#e8eaee}
  /* 文档上传的「半成功」警告：文档存下了但内嵌图片没转存。toast 一闪而过容易
     错过（用户实测反馈），所以贴在文本域下方常驻到本次编辑结束，见 noteUploadWarn */
  .up-warn{background:#fef3c7;border:1px solid #fcd34d;border-radius:8px;padding:8px 10px;font-size:12px;line-height:1.6;color:#92400e}
  .up-warn-row+.up-warn-row{margin-top:3px}
  .up-warn-hint{margin-top:4px;color:#a16207}
  .up-warn code{background:#fde68a;border-radius:4px;padding:1px 4px;font-size:11px;white-space:nowrap}
  /* 标题生成器：空闲时保留可重复触发的 ✨ 图标；生成中原位扩成可取消胶囊。
     所有权和异步竞态见 showAddForm 内的 generationSeq + titleOwner。 */
  .add-form .af-tw{position:relative}
  .add-form .af-tw .af-title{padding-right:32px}
  .add-form .af-tw:has(.af-title-gen.generating) .af-title{padding-right:88px}
  .af-title-gen{position:absolute;right:0;top:50%;transform:translateY(-50%);border:0;display:inline-flex;align-items:center;justify-content:center;gap:3px;height:28px;min-width:28px;padding:0 5px;border-radius:999px;white-space:nowrap;cursor:pointer;color:#7453c6;background:transparent;font:inherit;font-size:13px;line-height:1}
  .af-title-gen:hover,.af-title-gen:focus-visible{outline:none;background:#f1edff;color:#5b36b8}
  .af-title-gen.generating{padding:0 8px;font-size:11px;font-weight:600;color:#6d28d9;background:linear-gradient(90deg,#ede9fe 0%,#dbe4ff 40%,#f3e8ff 60%,#ede9fe 100%);background-size:200% 100%;box-shadow:0 0 0 1px #ddd6fe inset;animation:sparkShimmer 1.8s linear infinite,sparkPulse 1.8s ease-in-out infinite}
  .af-actions{position:absolute;right:0;top:50%;transform:translateY(-50%);display:flex;gap:2px}
  .af-actions .af-title-gen,.af-actions .af-settings{position:static;transform:none;display:inline-flex;align-items:center;justify-content:center;gap:3px;height:28px;min-width:28px;padding:0 5px;border:none;border-radius:16px;background:transparent;color:#7453c6;font-size:12px;cursor:pointer}
  .af-actions [hidden],.ts-panel [hidden]{display:none!important}
  .af-actions button:hover,.af-actions button:focus-visible{background:#f1edff}
  .af-message{font-size:12px;color:#b63625;line-height:1.6}
  .af-message button{border:none;background:none;color:#7453c6;cursor:pointer}
  .ts-panel{box-sizing:border-box;color-scheme:light;position:fixed;inset:auto;margin:0;width:min(312px,95vw);padding:14px;border:1px solid #e2e3e8;border-radius:12px;background:#fff;color:#24231f;box-shadow:0 8px 26px #15182c24;font:12px/1.5 -apple-system,"PingFang SC",sans-serif;overflow:hidden}
  .ts-panel[open]{display:flex;flex-direction:column;gap:9px}
  .ts-panel::backdrop{background:transparent}
  .ts-panel button,.ts-panel input{font:inherit;color:inherit;accent-color:#7453c6}
  .ts-panel button{background:white;padding:5px 10px;border:1px solid #ddd;border-radius:7px;cursor:pointer;white-space:nowrap}
  .ts-panel button:hover{background:#f4f3fb}
  .ts-panel button:disabled{opacity:.48;cursor:default}
  .ts-panel .ts-primary{background:#2563eb;color:white;border-color:transparent}
  .ts-panel .ts-link{padding:3px;color:#6344b6;background:none;border:none}
  .ts-row,.ts-foot{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap}
  .ts-foot{justify-content:flex-end}
  .ts-row b{font-size:14px}
  .ts-panel small{font-size:11px;color:#687181;overflow-wrap:anywhere}
  .ts-scroll{min-height:0;overflow:auto;overscroll-behavior:contain}
  .ts-tabs{display:flex;padding:3px;border-radius:8px;background:#eef0f4}
  .ts-tabs button{flex:1;border:0;background:none;color:#555e6c}
  .ts-tabs [aria-pressed=true]{background:white;color:#5936b1;box-shadow:0 1px 3px #0001;font-weight:600}
  .ts-list{border:1px solid #e6e6ed;border-radius:9px;margin:6px 0;overflow:hidden}
  .ts-item{display:grid;grid-template-columns:15px minmax(0,1fr) auto;align-items:center;gap:3px 6px;padding:9px 8px;cursor:pointer;overflow-wrap:anywhere}
  .ts-item+.ts-item{border-top:1px solid #eeedf2}
  .ts-item:hover{background:#f7f7fb}
  .ts-item:has(:checked){background:#f3f0ff}
  .ts-item input{width:14px;height:14px;margin:0}
  .ts-item em{font:10px sans-serif;margin-left:4px;padding:2px 4px;color:#7453c6;background:#ede8ff;border-radius:4px}
  .ts-item small{grid-column:2/-1}
  .ts-panel .ts-good{color:#23724c}
  .ts-panel .ts-bad{color:#b63625}
  .ts-sample{background:#f5f7fb;padding:10px;border-radius:8px;line-height:1.65}
  .ts-custom{padding:7px;width:100%;box-sizing:border-box;border:1px solid #d9dce4;border-radius:6px}
  .ts-batch{width:min(560px,95vw);max-height:90dvh;inset:0;margin:auto;padding:20px;border-radius:16px;box-shadow:0 24px 90px #101b3238}
  .ts-batch::backdrop{background:#18233952}
  .ts-batch .ts-row b{font-size:17px}
  .ts-batch .ts-item{padding:12px 4px;font-size:13px}
  .af-title-gen .cancel-mark{margin-left:2px;font-size:12px;color:#7c5cc7}
  @keyframes sparkShimmer{0%{background-position:0 0}100%{background-position:200% 0}}
  @keyframes sparkPulse{0%,100%{opacity:.72}50%{opacity:1}}
  .af-title.af-flash{animation:titleFlash 1.2s ease-out}
  @keyframes titleFlash{0%{background:#dcfce7;border-radius:4px}100%{background:none}}
  @media(prefers-reduced-motion:reduce){.af-title-gen.generating{animation:none}}
  .add-form .af-pills{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
  .af-pill{display:inline-flex;align-items:center;gap:5px;border-radius:999px;padding:3px 11px;font-size:12px;cursor:pointer;background:none;border:1px dashed #c3c8d0;color:#6b7280;line-height:1.5}
  .af-pill:hover{background:#f6f7f9}
  .af-pill.set{border:1px solid transparent;background:#e6effd;color:#2563eb}
  .af-pill.set:hover{background:#dbe8fc}
  .af-repo-pill svg{width:14px;height:14px;flex:0 0 auto}
  .af-pill .px{padding:0 1px;line-height:1;opacity:.7}
  .af-pill:hover .px{opacity:1}
  .af-pill.af-prio-pill{border:1px solid transparent;font-weight:600}
  .af-tool-state{font-size:12px;color:#68707c}
  .af-tool-state button{border:0;background:transparent;color:#285fbe;font:inherit;cursor:pointer}
  .af-tool-pill[role="img"]{cursor:default}
  .af-tool-pill svg{width:14px;height:14px;flex:0 0 auto}
  .af-tool-pill .tool-pick-img{width:15px;height:15px;border-radius:4px;flex:0 0 auto}
  .add-form .af-parent-row{border-top:.5px solid #ececef;padding-top:8px;margin-top:-2px}
  .af-parent-btn{display:inline-flex;align-items:center;gap:4px;border:none;background:none;color:#b6bac1;font-size:12px;cursor:pointer;padding:2px 4px;border-radius:6px}
  .af-parent-btn:hover{background:#f0f1f3;color:#6b7280}
  .af-parent-btn.set{color:#2563eb}
  .af-parent-btn.set:hover{background:#eef2fb}
  .af-parent-btn .px{padding:0 1px;opacity:.7}
  .af-parent-btn:hover .px{opacity:1}
  .af-repo-sel{font-size:12px;padding:3px 8px;border-radius:8px;border:1px solid #93b4f6;background:var(--card);color:var(--fg);outline:none;max-width:180px}
  .add-form .af-foot{display:flex;align-items:center;justify-content:flex-end;gap:8px;border-top:1px solid var(--line);padding-top:9px}
  .add-form .af-foot button{padding:5px 14px;font-size:12px;border-radius:7px}
  .add-form .af-ok{background:#2563eb;color:#fff;border-color:#2563eb}
  .add-form .af-ok:hover{background:#1d4ed8}
  .add-form .af-ok:disabled{background:#c9d4e8;border-color:#c9d4e8;cursor:default}
  /* 顶部留出与卡片横向相同的 10px 安全区：工具选择器会给目标卡加 9px 外圈光环，
     首卡若紧贴滚动容器上沿，overflow-y:auto 会把光环顶部裁掉。固定留白让普通态与
     高亮态都不发生临时位移，也继续保留滚动容器的 scrollTop。 */
  .col-body{padding:10px 10px 14px;display:flex;flex-direction:column;gap:8px;overflow-y:auto;flex:1;min-height:48px}
  /* 拖拽只预告目标，松手后才真正移动卡片：目标列用浅蓝底 + 虚线框表达“可投放”，
     源卡始终留在原列，用户把指针拖回原列或移出目标列即可无损取消。 */
  .col-body.drop{outline:2px dashed #60a5fa;outline-offset:-4px;border-radius:8px;background:#eef6ff}
  /* 顶/底贴边一层渐隐遮罩，只在卡片和列表边界（进而与页面白色空隙）相接的
     那一小条上做渐变，不碰卡片其余部分的透明度——被截断的卡片露出的部分该多清楚
     还多清楚，只有挨着边界的十几像素融进列背景，避免硬切感的同时不牺牲可读性 */
  .col-fade{position:absolute;left:0;right:0;height:22px;pointer-events:none;z-index:2;opacity:0;transition:opacity .15s ease}
  .col-fade.show{opacity:1}
  .col-fade-t{background:linear-gradient(to bottom,var(--colbg) 0%,transparent 100%)}
  .col-fade-b{bottom:0;border-radius:0 0 12px 12px;background:linear-gradient(to top,var(--colbg) 0%,transparent 100%)}
  /* 溢出提示胶囊：上/下还有卡片被遮挡时，贴在列边缘、轻叠进被遮住卡片的胶囊；
     默认灰底显示数量，悬停变强调色并按方向补充「回到顶部」/「回到底部」；拖拽中隐藏以免挡住落点 */
  .sn-zone{position:absolute;left:50%;transform:translateX(-50%);display:none;z-index:4;cursor:pointer;user-select:none}
  .sn-zone.show{display:block}
  /* 具体 top 值由 JS 按 col-body 实测位置写入（见 snUpd），这里只兜底避免首帧无定位 */
  .sn-zt,.sn-zb{top:0}
  .sn-zone .zpill{display:inline-flex;align-items:center;gap:2px;padding:4px 11px;border-radius:999px;
    font-size:11.5px;line-height:1;white-space:nowrap;color:#595959;background:#fff;
    border:1px solid #cecece;box-shadow:0 1px 3px rgba(20,23,28,.08);
    transition:color .12s ease,border-color .12s ease,background .12s ease}
  .sn-zone .zc{font-variant-numeric:tabular-nums;font-weight:600}
  .sn-zone .zx{display:none}
  .sn-zone:hover .zpill{color:#174f95;border-color:#87b7ef;background:#fff}
  .sn-zone:hover .zx{display:inline}
  .board:has(.card.dragging) .sn-zone{display:none}
  .card{background:var(--cardbg,var(--card));border:1px solid var(--line);border-radius:10px;padding:11px 13px 10px;cursor:grab;position:relative;box-shadow:none;transition:border-color .12s ease,box-shadow .12s ease}
  /* 灵感是无标题便签，不复用任务卡的 ID/属性/状态结构。回形针从卡片左上角露出，
     但点击区仍归属卡片；正文按有图两行、无图四行截断，图片始终保留。 */
  .idea-card{padding:11px 13px 10px;background:var(--cardbg,var(--card));cursor:grab;overflow:visible}
  .idea-card.idea-match{border-color:#8b7fe8;box-shadow:0 0 0 2px rgba(139,127,232,.14)}
  .idea-card .idea-head{display:flex;align-items:center;min-height:17px;margin-bottom:6px;color:var(--text-4);font-size:11px}
  .idea-card .idea-time{font-variant-numeric:tabular-nums;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
  .idea-card .idea-actions{position:absolute;right:9px;top:8px;display:flex;align-items:center;gap:2px}
  .idea-card .idea-pin{position:absolute;left:-14px;top:-14px;width:32px;height:32px;z-index:2;opacity:0;border:0;background:radial-gradient(circle,rgba(255,255,255,.98) 0 21%,rgba(255,255,255,.72) 29%,rgba(255,255,255,0) 38%);color:#b9bec7;cursor:pointer;padding:0;display:flex;align-items:center;justify-content:center;border-radius:50%;transition:color .12s}
  .idea-card .idea-pin:hover,.idea-card .idea-pin:focus-visible,.idea-card.pinned .idea-pin{opacity:1}
  .idea-card.pinned .idea-pin{color:#7d6ee0}
  .idea-card .idea-pin:hover{color:#7d6ee0}
  .idea-card.pinned .idea-pin:hover{color:#b9bec7;box-shadow:none}
  .idea-card .idea-pin svg{width:18px;height:18px;transform:scaleX(-1) rotate(-28deg);filter:drop-shadow(0 1px 1.5px rgba(20,23,28,.22));pointer-events:none}
  .idea-card .idea-delete{position:static;opacity:0;border:none;background:none;color:#a1a6af;cursor:pointer;padding:3px;border-radius:6px;display:inline-flex}
  .idea-card:hover .idea-delete,.idea-card:focus-within .idea-delete{opacity:1}
  .idea-card .idea-delete:hover{background:color-mix(in srgb,#f0616d 12%,transparent);color:#d63b47}
  .idea-card .idea-delete svg{width:14px;height:14px}
  .idea-flow{display:flex;flex-direction:column;min-width:0}
  .idea-text{white-space:pre-wrap;overflow:hidden;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;font-size:13.5px;line-height:1.5;color:var(--fg);overflow-wrap:anywhere}
  .idea-text strong{font-weight:600}
  .idea-text em{font-style:italic}
  .idea-text del{color:var(--text-3)}
  .idea-text code{font-family:ui-monospace,Menlo,monospace;font-size:12px;padding:0 3px;border-radius:3px;background:#f2f1ee}
  .idea-text a{color:inherit;text-decoration:none;pointer-events:none}
  .idea-text .md-img,.idea-text .md-imga{display:none}
  .idea-images{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin-top:8px}
  .idea-images.one{grid-template-columns:1fr}
  .idea-images img{display:block;width:100%;height:84px;object-fit:cover;border-radius:7px;background:#eef0f2;cursor:zoom-in}
  .idea-images.one img{height:auto;max-height:200px;object-fit:contain}
  .idea-image-more{display:flex;align-items:center;justify-content:center;height:84px;border-radius:7px;background:#ececf1;color:#777d88;font-weight:650}
  /* 悬停在另一张灵感卡的纵向中段 = 合并落点；靠近上/下边缘仍是插入排序 */
  .idea-card.idea-merge-target{border-color:#7d6ee0;background:#f5f3ff;box-shadow:0 0 0 2px rgba(125,110,224,.22)}
  .idea-insert{height:4px;border-radius:999px;background:#7c8ff5;box-shadow:0 0 0 2px rgba(124,143,245,.14);flex:0 0 auto}
  /* 灵感卡的回形针跨出卡片左上角，把卡片的 visual overflow 撑大了 14px；浏览器默认拖影
     按这个更大的范围截图，并从「最近的 stacking context 祖先」开始绘制（卡片自身
     position:relative 但没有 z-index，不是 stacking context），于是列底色 --tint 被一起画进
     拖影，左/上各多出一条色带，看起来不是一张完整卡片。改为显式 setDragImage：把卡片克隆进
     一个自成 stacking context、背景透明的离屏宿主，并预留回形针的溢出空间，拖影里就只剩
     卡片本身和回形针。宿主挂在 .col 下（不是 col-body）以继承列的 --tint/--cardbg，
     同时不被拖拽排序的 col-body 查询选中。 */
  .drag-ghost-host{position:fixed;left:-10000px;top:0;z-index:0;isolation:isolate;background:transparent;
    pointer-events:none;box-sizing:content-box}
  .drag-ghost-host>.card{margin:0}
  /* 拖拽时指针正压在源卡上，源卡处于 hover 态；克隆体不会命中 :hover，显式补上悬停可见的
     删除按钮，拖影才与用户当下看到的卡片一致。回形针不在此列：未置顶时它只在指针压在
     回形针自身时才出现，静态卡片看不到，拖影里强制显示反而多出一枚；置顶卡的
     回形针本就常显，克隆体自然带上。 */
  .drag-ghost-host .idea-delete{opacity:1}
  .idea-quick{display:flex;flex-direction:column;gap:7px;background:#fffefb;border:1px solid #9eaaf4;border-radius:9px;padding:9px}
  .idea-quick textarea{width:100%;box-sizing:border-box;min-height:88px;border:none;outline:none;resize:none;background:transparent;font:inherit;font-size:13.5px;line-height:1.55;color:var(--fg)}
  .idea-quick .iq-foot{display:flex;align-items:center;justify-content:space-between;color:#9aa0ab;font-size:11px;border-top:1px solid #efede5;padding-top:7px}
  .idea-quick .iq-actions{display:flex;gap:6px}
  .idea-quick button{padding:4px 10px;border-radius:7px;font-size:12px}
  .idea-quick .iq-ok{background:#6f7ee8;color:#fff;border-color:#6f7ee8}
  .idea-quick .iq-ok:disabled{opacity:.45}
  .idea-detail .d-body{grid-template-columns:1fr}
  .idea-detail .d-head{display:grid;grid-template-columns:1fr auto 1fr}
  .idea-detail .d-head-actions{justify-self:end}
  .idea-detail-main{flex:1;min-width:0;min-height:0;padding:26px 30px 88px;overflow:auto;display:block}
  .idea-detail-time{color:#5b6472;font-size:13px}
  .idea-detail-mode{justify-self:center}
  .idea-detail-content{max-width:920px;font-size:15px;line-height:1.7;color:var(--fg);overflow-wrap:anywhere;cursor:text}
  .idea-detail-content.d-md{padding:0}
  .idea-detail-content [data-line]{border-radius:4px;transition:background .1s}
  .idea-detail-main.m-read .idea-detail-content [data-line]:hover{background:#fafbfd}
  .idea-detail-source,.idea-detail-view{min-width:0;min-height:0}
  .idea-detail-source{display:none;max-width:920px}
  .idea-detail-main.m-edit .idea-detail-source{display:block}
  .idea-detail-main.m-edit .idea-detail-view .idea-detail-content{display:none}
  .idea-detail-main.m-split{display:grid;grid-template-columns:minmax(0,1fr) 1px minmax(0,1fr);padding:0;overflow:hidden}
  .idea-detail-main.m-split .idea-detail-source{display:flex;max-width:none;min-height:0;overflow:auto;padding:26px 30px 88px;flex-direction:column}
  .idea-detail-main.m-split .idea-detail-view{min-height:0;overflow:auto;padding:26px 30px 88px}
  .idea-detail-main.m-split .idea-detail-content{max-width:none;cursor:pointer}
  .idea-detail-main.m-split .idea-detail-content [data-line]:not(.active):hover{background:#f6f7f9}
  .idea-detail-main.m-split .idea-detail-content [data-line].active{background:#eaf1ff}
  .idea-detail-split-line{display:none;background:var(--line)}
  .idea-detail-main.m-split .idea-detail-split-line{display:block}
  .idea-detail-ta{display:block;width:100%;max-width:920px;min-height:120px;box-sizing:border-box;padding:0;border:0;background:transparent;
    font-family:inherit;font-size:15px;line-height:1.7;font-weight:400;color:var(--fg);resize:none;overflow:hidden;outline:none}
  .idea-detail-ta::placeholder{color:#a8adb6}
  .idea-detail-main.m-split .idea-detail-ta{max-width:none;min-height:100%;flex:1;overflow:auto}
  .idea-detail-save-error{display:none;max-width:920px;margin:0 0 12px;padding:8px 12px;border:1px solid #f1c9c4;background:#fdf3f2;color:#9a3b2f;border-radius:8px;font-size:12.5px;align-items:center;gap:10px}
  .idea-detail-save-error.show{display:flex}
  .idea-detail-save-error button{margin-left:auto;padding:2px 10px;font-size:12px}
  .idea-detail-rollback{display:none;max-width:920px;margin:0 0 10px;color:#9a6a1b;font-size:12px}
  .idea-detail-rollback.show{display:block}
  .idea-promote{padding:6px 14px;background:#2563eb!important;border-color:#2563eb!important;color:#fff!important}
  .tag-row{display:flex;align-items:center;flex-wrap:wrap;gap:4px;min-height:20px;margin:6px 0;min-width:0}
  /* 标签在面板、筛选栏和卡片中只有一颗 chip：尺寸不同，默认/悬停/选中语义不变。 */
  .chip{display:inline-flex;align-items:center;gap:5px;width:max-content;justify-self:start;border:0;
    background:#f2f1ee;color:#5e5c56;font-family:inherit;font-weight:500;white-space:nowrap;cursor:pointer;
    transition:background .13s,color .13s}
  .chip:hover{background:#e8e6e0}
  .chip.lg{height:28px;padding:0 11px;border-radius:8px;font-size:12.5px}
  .chip.md{height:26px;padding:0 6px 0 9px;border-radius:7px;font-size:12px;gap:4px}
  .chip.sm{height:20px;padding:0 7px;border-radius:5px;font-size:11.5px;line-height:20px}
  /* 同页的看板空态也叫 .empty；这里把它的 flex/min-height/虚线框全部隔离。 */
  .chip.lg.empty{flex:0 0 auto;min-height:0;border:0;color:#5e5c56;font-size:12.5px;opacity:.42;pointer-events:none}
  .chip.lg.new{border:1px dashed var(--line);background:transparent;color:#8a8880}
  .chip.lg.new:hover{border-color:#8a8880;color:#5e5c56}
  .task-tag{max-width:120px;overflow:hidden;text-overflow:ellipsis}
  .card .chip.sm.card{background:color-mix(in srgb,var(--ctone) 12%,transparent);color:var(--text-2)}
  .card .chip.sm.card:hover{background:color-mix(in srgb,var(--ctone) 22%,transparent)}
  .task-tag.type{gap:4px;padding-left:5px}
  .task-tag.type svg{width:13px;height:13px;flex:0 0 auto;color:var(--muted)}
  .chip.lg.type svg{width:15px;height:15px;margin-left:-2px}
  .chip.md .chip-x{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;
    border-radius:4px;opacity:.5;transition:opacity .12s,background .12s}
  .chip.md:hover .chip-x{opacity:1}
  /* 选中态必须在所有尺寸和卡片场景修饰之后，避免同特异性被背景覆盖。 */
  .chip.on,.card .chip.sm.card.on{background:#3a3833;color:#fff}
  .chip.on:hover,.card .chip.sm.card.on:hover{background:#2e2c28;color:#fff}
  .chip.on svg{color:inherit}
  .tag-add{display:inline-flex;align-items:center;justify-content:center;width:22px;height:20px;padding:0;border:1px dashed transparent;
    border-radius:5px;background:transparent;color:var(--text-4);font-size:15px;line-height:1;opacity:.45;cursor:pointer;transition:opacity .12s,border-color .12s,color .12s}
  .tag-add:hover{background:transparent;color:#31567a;border-color:#31567a}
  .card-tag-add-action{width:20px;flex:0 0 auto;opacity:0}
  .card-tag-add-action svg{width:13px;height:13px;display:block}
  .card:hover .card-tag-add-action,.card:focus-within .card-tag-add-action{opacity:1;border-color:var(--line)}
  .card-corner{position:absolute;top:7px;right:8px;z-index:3;display:flex;align-items:center;gap:2px}
  .corner-tag-add-action{width:20px;height:20px;border:0;opacity:0}
  .corner-tag-add-action svg{width:13px;height:13px;display:block}
  .card:hover .corner-tag-add-action,.card:focus-within .corner-tag-add-action{opacity:1}
  .tag-add.tag-empty-action{width:auto;height:26px;padding:3px 11px;gap:5px;border-radius:999px;color:#6b7280;
    font-size:12px;font-weight:500;line-height:1.5}
  .tag-add.tag-empty-action svg{width:11px;height:11px;flex:0 0 auto}
  .detail-tags{display:flex;justify-content:flex-end;align-items:center;gap:5px;flex-wrap:wrap}
  .detail-tags .tag-add{opacity:1;flex:0 0 auto}
  .af-tag-chip{max-width:170px;min-height:25px;padding:2px 6px 2px 9px;font-size:12px;line-height:19px}
  .af-tag-chip .af-tag-name{min-width:0;overflow:hidden;text-overflow:ellipsis}
  .af-tag-chip .px{flex:0 0 auto;margin-left:-1px;padding:0 1px;font-size:10px;line-height:1;color:#9a978f;opacity:.75}
  .af-tag-chip:hover .px{opacity:1}
  .af-tag-chip .px:hover{color:#3a3833}
  .af-tag-pill{max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .af-tag-pill svg{width:14px;height:14px;flex:0 0 auto}
  .af-tag-pill.compact{width:25px;height:25px;padding:0;justify-content:center;border-radius:7px;font-size:15px}
  /* 悬停使用当前列的结构色描边与弱投影：既是点击/拖拽的常规反馈，也标记「此刻 ⌘V 会粘到这张卡」。
     灵感回形针有独立的悬停反馈；指针落到回形针时只高亮回形针，不同时点亮卡片。 */
  .card:hover:not(:has(.idea-pin:hover)),.card.dragging{border-color:color-mix(in srgb,var(--ctone) 62%,transparent);box-shadow:0 2px 10px color-mix(in srgb,var(--ctone) 15%,transparent)}
  /* 拖动中不再把源卡压暗：与普通悬停共用同一圈高亮，保持内容可读。 */
  .card.dragging{opacity:1;cursor:grabbing}
  /* 拖起后「手上只有一张」：源卡留在原位但只剩一个虚线空槽，内容只跟着拖影走。
     不收起节点：收起会让整列卡片跳动，拖入进行中后的归位动画也要用源卡的位置。
     必须在浏览器截完拖影之后才切到空槽（见 hideDragOrigin），否则普通卡的默认拖影
     会被截成空槽。 */
  /* 悬停规则带 :not(:has(.idea-pin:hover))，优先级 (0,4,0) 压过这里；空槽只存在于拖拽期间，
     描边色与投影直接 !important，不再堆选择器 */
  .card.drag-origin,.idea-card.promoting{background:transparent;border-style:dashed;border-color:color-mix(in srgb,var(--ctone) 45%,transparent)!important;box-shadow:none!important;transition:none}
  .card.drag-origin>*,.idea-card.promoting>*{visibility:hidden}
  /* 卡片里的图片和链接不单独起拖：浏览器默认把 <img>/<a> 当作原生拖拽源，按住灵感卡的
     图片起手拖的是图片本身（数据带 text/uri-list），而不是卡片。带 URL 的拖拽靠近窗口
     边缘时会被 Chrome 的「拆分视图」接管，页面收不到 dragover，插入线消失、松手回弹，
     灵感列紧贴窗口左缘最容易撞上。禁掉后从任何位置起手都是拖整张卡。 */
  .card img,.card a{-webkit-user-drag:none}
  /* 拖入进行中、等待选择执行工具：其余看板由 scrim 压暗，目标卡浮在遮罩上方并保持清晰。
     弹窗无需再贴卡定位，目标关系由这圈高亮负责。 */
  .card.tool-pick-target{z-index:81;pointer-events:none;border-color:#2563eb;background:var(--cardbg,var(--card));
    /* 视觉稿是「内圈深蓝定位线 + 外圈浅蓝呼吸区」，顺序不能反，否则会变成粗蓝边。 */
    box-shadow:0 0 0 2px #2563eb,0 0 0 9px #dbeafe,0 12px 34px rgba(20,23,28,.24)}
  /* 成功粘贴用整卡光圈跟随卡片归位；新的补充时间出现前，原时间位由回执覆盖，
     不新增一行，也不改变卡片高度。失败仍显示红色行，避免把写入失败误认为成功。 */
  .card.paste-armed,.card.paste-arrived{border-color:var(--ctone);box-shadow:0 0 0 3px color-mix(in srgb,var(--ctone) 26%,transparent),0 7px 20px color-mix(in srgb,var(--ctone) 15%,transparent)}
  .card.paste-arrived.paste-ring-leave{border-color:var(--line);box-shadow:none;transition:border-color 260ms ease,box-shadow 260ms ease}
  .paste-receipt{min-height:0;overflow:hidden}
  .paste-receipt-line{display:flex;align-items:center;gap:6px;margin-top:7px;padding:4px 7px;border-radius:6px;font-size:11px;line-height:1.45}
  .paste-receipt-icon{flex:0 0 auto}
  .paste-receipt-text{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .paste-failure-wrap{display:grid;grid-template-rows:1fr;transition:grid-template-rows 220ms ease,opacity 180ms ease}
  .paste-failure-wrap.leave{grid-template-rows:0fr;opacity:0}
  .paste-failure-wrap .paste-receipt-line{background:color-mix(in srgb,var(--alert) 9%,transparent);color:var(--alert)}
  .card.paste-shake{animation:paste-card-shake 260ms ease}
  .run-meta .paste-time-slot{display:inline-grid;align-items:center;min-width:0;max-width:100%;flex:0 1 auto}
  .run-meta .paste-time-slot>*{grid-area:1/1}
  .run-meta .paste-receipt-inline{display:inline-flex;align-items:center;gap:5px;min-width:0;max-width:100%;padding:0 6px;border-radius:5px;
    background:color-mix(in srgb,var(--ctone) 17%,transparent);color:var(--text-2);line-height:1.4;white-space:nowrap;overflow:hidden}
  .run-meta .paste-receipt-inline .paste-receipt-icon{color:var(--ctone)}
  .run-meta .paste-receipt-inline .paste-receipt-text{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .run-meta .t.paste-time-pending{opacity:0;visibility:hidden}
  .run-meta .t.paste-time{animation:paste-time-in 420ms ease both}
  @keyframes paste-card-shake{0%,100%{transform:translateX(0)}25%{transform:translateX(-4px)}50%{transform:translateX(4px)}75%{transform:translateX(-4px)}}
  @keyframes paste-time-in{0%{opacity:0;transform:translateY(-3px)}100%{opacity:1;transform:translateY(0)}}
  @media (prefers-reduced-motion:reduce){
    .card.paste-shake,.run-meta .t.paste-time{animation:none}
    .card.paste-arrived.paste-ring-leave{transition:none}
  }
  .id-row{display:flex;align-items:center;gap:5px;min-height:17px;font-size:11px;color:var(--text-4);margin-bottom:6px;padding-right:44px}
  .id-row .pid{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
  .copy{opacity:0;border:none;background:none;color:#3b82f6;cursor:pointer;padding:2px 4px;border-radius:5px;display:inline-flex;align-items:center;line-height:0;position:relative}
  /* 透明扩展点击区（显示不变），避免点偏落到卡片上误开详情 */
  .copy::before{content:"";position:absolute;inset:-7px -8px}
  .card:hover .copy{opacity:1}
  .copy:hover{background:#e6effd;color:#2563eb}
  .copy.done{opacity:1;color:#16a34a}
  /* 复制成功气泡：浮在按钮上方，短暂停留后淡出 */
  .copytip{position:fixed;background:#2a2d33;color:#fff;font-size:11px;padding:3px 8px;border-radius:6px;
    pointer-events:none;z-index:99;opacity:0;transform:translate(-50%,4px);white-space:nowrap;
    transition:opacity .15s,transform .15s;box-shadow:0 2px 8px rgba(0,0,0,.18)}
  .copytip.show{opacity:.94;transform:translate(-50%,0)}
  /* 删除有子任务的父任务：三选一确认弹层 */
  .delModalWrap{position:fixed;inset:0;background:rgba(20,23,28,.35);display:flex;align-items:center;justify-content:center;z-index:200}
  .delModalBox{background:#fff;border-radius:10px;padding:16px 18px;width:320px;box-shadow:0 8px 30px rgba(0,0,0,.2)}
  .delModalTitle{font-weight:600;margin-bottom:8px;color:var(--fg)}
  .delModalBody{font-size:13px;color:#555;margin-bottom:14px;line-height:1.5}
  .delModalBtns{display:flex;flex-direction:column;gap:6px}
  .delModalBtns button{border:1px solid var(--line);background:#f7f7f8;border-radius:6px;padding:7px 10px;font-size:13px;cursor:pointer;text-align:left}
  .delModalBtns button:hover{background:#eef0f2}
  .delModalBtns button.danger{color:#c0392b;border-color:#f0c7c2}
  /* 单任务删除/子任务解绑：与父任务三选一共用遮罩骨架，但动作固定为
     「取消 + 确认」。doing 删除会在正文里额外展示运行中警告。 */
  .taskActionModal .delModalBox{width:380px}
  .taskActionModal .delModalBtns{flex-direction:row;justify-content:flex-end;gap:8px}
  .taskActionModal .task-action-hint{margin-right:auto;color:#9aa0ab;font-size:11.5px;align-self:center}
  .taskActionModal .archive-check-list{margin:10px 0 12px;padding:8px 10px;border-radius:7px;background:#f6f5f2;border:1px solid #e6e4df}
  .taskActionModal .archive-check-row{display:flex;flex-direction:column;gap:2px;padding:4px 0}
  .taskActionModal .archive-check-row+.archive-check-row{border-top:1px solid #e6e4df}
  .taskActionModal .archive-check-row code{font-size:12px;color:#3b3f46;word-break:break-all}
  .taskActionModal .archive-check-row span{font-size:12px;color:var(--alert)}
  .taskActionModal .archive-check-discard{display:flex;align-items:flex-start;gap:7px;font-size:12.5px;color:#555;cursor:pointer;line-height:1.5}
  .taskActionModal .archive-check-discard input{margin:3px 0 0;flex:0 0 auto}
  .taskActionModal .delModalBtns button{text-align:center;padding:7px 13px}
  .taskActionModal .delModalBtns button.primary{background:#2563eb;border-color:#2563eb;color:#fff}
  .taskActionModal .delModalBtns button.primary:hover{background:#1d4ed8}
  .taskActionModal .delModalBtns button.danger{background:#fff7f6}
  .taskActionModal .idea-delete-preview{max-height:70px;overflow:hidden;margin:8px 0 0;padding:9px 11px;border-radius:7px;
    background:#f6f7f9;color:#34373d;white-space:pre-wrap;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
  .taskActionModal .task-running-warning{margin-bottom:8px;padding:8px 10px;border-radius:7px;
    background:#fff4dd;color:#875506;font-weight:600}
  /* 新建态的拦截确认：统一为「丢弃 + 添加/创建」结果词。主动作在右并拿默认焦点，
     次动作在左；弹层复用通用遮罩，但尺寸、文字层级按拦截弹窗定稿收口。 */
  /* 筛选冲突与新建态拦截共用同一套 330px 双动作规格：次动作在左，默认主动作在右。 */
  .editExitModal .delModalBox,.filterConflictModal .delModalBox{width:330px;padding:20px 22px;border:1px solid var(--line);border-radius:12px}
  .editExitModal .delModalTitle,.filterConflictModal .delModalTitle{margin:0 0 9px;font-size:14.5px;font-weight:700}
  .editExitModal .delModalBody,.filterConflictModal .delModalBody{margin:0 0 18px;font-size:12.5px;line-height:1.6;color:var(--muted)}
  .editExitModal .delModalBtns,.filterConflictModal .delModalBtns{flex-direction:row;justify-content:flex-end;gap:8px}
  .editExitModal .delModalBtns button,.filterConflictModal .delModalBtns button{text-align:center;padding:6px 16px}
  .editExitModal .delModalBtns button.primary,.filterConflictModal .delModalBtns button.primary{background:#2563eb;border-color:#2563eb;color:#fff;font-weight:600}
  .editExitModal .delModalBtns button.primary:hover,.filterConflictModal .delModalBtns button.primary:hover{background:#1d4ed8}
  /* 正文/标题里引用其它任务 id：弱化成文字链接而非徽标——等宽字体+链接色，和周围
     普通文字自然区分但不抢戏；悬停只加下划线做反馈，不引入图标，也就不占位、
     不会像按钮那样吃掉本该落在文字上的点击 */
  .ref-pill{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:#2563eb;
    cursor:pointer;text-decoration:none}
  .ref-pill:hover{text-decoration:underline}
  .title{font-weight:500;font-size:13.5px;color:var(--fg);line-height:1.45;margin-bottom:0;padding-right:8px;word-break:break-word;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .title .idea-title-icon{display:inline-block;font-size:14px;line-height:1;margin-right:5px;vertical-align:-1px}
  .title .badge.sub{display:inline-flex;align-items:center;vertical-align:1px;margin-left:6px}
  .hit{font-size:11.5px;color:var(--muted);line-height:1.4;margin:-4px 0 8px;padding-right:14px;word-break:break-word}
  button.hit{display:flex;align-items:center;gap:6px;width:100%;border:0;background:none;text-align:left;padding:0;margin-top:-4px;font-weight:400}
  .hit-field{flex:none;font-size:10.5px;color:#6f6a63;background:#f2f1ee;border-radius:4px;padding:0 5px;line-height:16px;white-space:nowrap}
  .hit-text{flex:1 1 0;min-width:0;display:flex;align-items:baseline;white-space:nowrap}
  .hit-text .pre,.hit-text .post{flex:1 1 0;min-width:0;max-width:max-content;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .hit-text .pre{direction:rtl;unicode-bidi:plaintext;text-align:left}
  .hit-text mark{flex:0 0 auto}
  .hit-count{flex:0 0 auto;color:#7c4a03;background:#fde68a;font-size:10.5px;font-weight:600;border-radius:9px;padding:0 6px;line-height:16px;white-space:nowrap}
  #detail{container-type:inline-size}
  .d-head:has(.d-find){display:flex;flex-wrap:wrap;padding-block:9px}
  .d-head:has(.d-find)>.crumb{flex:0 0 auto}
  .d-head:has(.d-find)>.d-head-actions{margin-left:auto;order:2}
  .d-find-slot{display:flex;justify-content:flex-start;flex:1 1 0;min-width:0;margin:0 20px 0 24px;order:1}
  .d-head .d-find{display:inline-flex;align-items:center;gap:10px;flex:0 1 700px;width:700px;min-width:0;max-width:100%;box-sizing:border-box;padding:4px 8px;background:#f6f5f2;border:1px solid #e7e5de;border-radius:8px;box-shadow:0 2px 6px rgba(31,41,55,.12),0 1px 2px rgba(31,41,55,.06)}
  .d-find-input{display:flex;align-items:center;position:relative;flex:1 1 0;min-width:0}
  .d-find-input>svg{position:absolute;left:8px;width:12px;height:12px;color:#9aa0ab;pointer-events:none}
  .d-find input{box-sizing:border-box;width:100%;height:26px;min-width:0;font-family:inherit;font-size:13px;border:1px solid #dfe3e8;border-radius:6px;background:#fff;padding:0 8px 0 28px;outline:none}
  .d-find input:focus{border-color:#93b4f6;box-shadow:0 0 0 2px rgba(147,180,246,.25)}
  .d-find.find-empty input{border-color:#e08476;box-shadow:0 0 0 2px rgba(224,132,118,.18)}
  .d-find.find-empty .d-find-count{color:#b93e30}
  .d-find-count{font:12px ui-monospace,monospace;width:64px;color:#6f6a63;white-space:nowrap;text-align:center;flex:none}
  .d-find-nav{display:inline-flex;gap:4px;flex:none}
  .d-find button{height:22px;min-width:22px;padding:0 5px;border:1px solid #e3e6ea;border-radius:6px;background:#fff;color:#6b7280;font-size:11px;flex:none}
  .d-find button:disabled{opacity:.35;cursor:default}
  .d-find .seg{display:inline-flex;box-sizing:border-box;height:24px;background:#eceae5;border-radius:7px;padding:2px;gap:2px;flex:none}
  .d-find .seg button{box-sizing:border-box;height:20px;width:80px;padding:2px 9px;border:0;border-radius:5px;background:transparent;color:#6f6a63;font-size:11.5px;white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;gap:5px}
  .d-find .seg button[data-section="log"]{width:104px}
  .d-find .seg button.on{background:#fff;color:#1f2329;font-weight:600;box-shadow:0 1px 2px rgba(20,23,28,.07)}
  .d-find .seg b{color:#0f766e;font-weight:600;font-size:10.5px}
  .d-find .seg button:disabled,.d-find .seg button:disabled b{color:#b8b5ae;opacity:1;pointer-events:none}
  .d-find .d-find-close{display:inline-flex;align-items:center;justify-content:center;padding:0;border:0;background:transparent;color:#a8adb6}
  .d-find .d-find-close:hover{background:#e2e6ec;color:#344054}
  .d-find-close svg{width:13px;height:13px}
  .d-find .d-head-sep{height:16px}
  @container (width < 1100px){
    .d-find-slot{flex-basis:100%;order:3;margin:6px 0 0}
    #detail:has(.d-find) .d-title-line{flex-wrap:wrap}
    #detail:has(.d-find) .d-title-copy{flex-basis:100%}
    #detail:has(.d-find) .d-title-times{margin:6px 0 0;padding-left:0}
  }
  #detail mark.sm{background:#fde68a;color:#7c4a03;border-radius:2px;scroll-margin-block:130px}
  #detail mark.sm.cur{background:#fbbf24;outline:2px solid #f59e0b}
  .title-find-text{display:none}
  #detail:has(.d-find) .title-edit-wrap:not(.editing) .title-find-text{display:inline}
  #detail:has(.d-find) .title-edit-wrap:not(.editing) .d-title-in{display:none}
  .card mark{background:#fde68a;color:#7c4a03;border-radius:2px;padding:0 1px;font-weight:600}
  .meta{display:flex;align-items:center;gap:6px;color:var(--muted);font-size:11.5px;line-height:1.4;margin-top:5px;min-width:0}
  .meta .tool,.meta .toolx{display:inline-flex;align-items:center;gap:4px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 0 auto}
  .meta .chain{display:flex;align-items:center;gap:7px;min-width:0;flex:0 1 auto}
  .repo-meta .repo-name{display:inline-flex;align-items:center;gap:3px;min-width:0;flex:0 1 auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .repo-meta .repo-name svg{width:12px;height:12px;flex:0 0 auto;color:var(--text-4)}
  .repo-meta .branch-name{display:inline-flex;align-items:center;gap:3px;min-width:0;flex:0 1 auto}
  .repo-meta .branch-name svg{width:12px;height:12px;flex:0 0 auto;color:var(--text-4)}
  .repo-meta .branch-name span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .unassigned-repo{display:inline-flex;align-items:center;gap:4px;flex:0 0 auto;font:inherit;font-size:11.5px;font-weight:500;color:var(--notice);background:color-mix(in srgb,var(--notice) 10%,transparent);border:1px dashed color-mix(in srgb,var(--notice) 42%,transparent);border-radius:5px;padding:0 6px;line-height:18px;cursor:pointer;white-space:nowrap}
  .unassigned-repo svg{width:12px;height:12px;flex:0 0 auto}
  .unassigned-repo:hover{background:color-mix(in srgb,var(--notice) 18%,transparent);border-style:solid}
  .meta .sep{flex:0 0 auto;opacity:.55}
  .meta .t{flex:0 0 auto;white-space:nowrap}
  .meta .verb{font-style:normal;color:var(--text-4)}
  .run-meta{justify-content:space-between}
  .run-meta .runtime-right{margin-left:auto;display:flex;align-items:center;gap:6px;min-width:0;flex:0 1 auto}
  .toolx{display:inline-flex;align-items:center;gap:4px}
  .toolx .tbimg{width:15px;height:15px;border-radius:3px;object-fit:contain;flex:0 0 auto}
  .toolx .sfc{width:14px;height:14px;color:#8a8f99;flex:0 0 auto}
  .d-side .toolx{gap:7px}
  .d-side .toolx .tbimg,.d-side .toolx .sfc{width:20px;height:20px}
  .card .prio{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;margin-left:6px;display:inline-flex;vertical-align:1px;white-space:nowrap;border:1px solid #edebe5;border-radius:4px;padding:0 4px;font-size:11px;font-weight:600;line-height:15px;cursor:default}
  .card .prio.p0{color:var(--alert);background:#fff4f2;border-color:transparent;opacity:1}
  .card .prio.p1,.card .prio.p2,.card .prio.p3{color:var(--text-4);background:#faf9f6;opacity:0;transition:opacity .12s}
  .card:hover .prio.p1,.card:hover .prio.p2,.card:hover .prio.p3,.card:focus-within .prio.p1,.card:focus-within .prio.p2,.card:focus-within .prio.p3{opacity:.85}
  /* 父任务卡（带子任务）：左侧实线从当前列结构色弱派生——旧「需求卡」的虚线与拖拽特殊限制
     已随同权模型废除（docs/product-design.md），实线只表示编排职责，不约束行为 */
  .card[data-ptask="1"]{border-left:2px solid color-mix(in srgb,var(--ctone) 55%,var(--line));padding-left:12px}
  /* 父卡的中性侧边只在静止态标记编排职责；交互时让高亮四边完整闭合。 */
  .card[data-ptask="1"]:hover,.card[data-ptask="1"].dragging{border-left-color:color-mix(in srgb,var(--ctone) 85%,var(--line))}
  /* 子任务卡：ID 与普通任务保持相同的顶部布局；父任务另起一行，用 ↳ 表达归属。
     不再重复写「子任务 / 父任务」，避免两个 ID 的角色文案抢过子任务标题。 */
  .parent-row{display:flex;align-items:center;min-width:0;margin:-1px 0 7px;color:color-mix(in srgb,var(--ctone) 62%,var(--muted));font-size:11px}
  .parent-row .pref{display:flex;align-items:center;gap:4px;min-width:0;max-width:100%;cursor:pointer;white-space:nowrap}
  .parent-row .pref:hover{color:#31567a}
  .parent-row .pref-id{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;flex:0 0 auto}
  .parent-row .pref-sep{flex:0 0 auto;color:var(--line)}
  .parent-row .pref-title{min-width:0;overflow:hidden;text-overflow:ellipsis}
  /* 父子分组：子卡缩进 + 树形连接线；父卡底边骑缝一个展开/收起按钮 */
  .badge{border-radius:6px;padding:1px 6px;font-size:11px}
  .title .badge.sub{padding:0;background:transparent;color:#31567a;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-weight:500}
  /* 五类卡片状态统一占据运行行右侧；仓库 / 分支独占上一行，二者互不挤占。
     启动中用旋转与藏青底块表达“正在运行”，左侧语义时间始终保留。 */
  .launch-status{display:inline-flex;align-items:center;gap:5px;flex:0 0 auto;border:0;background:none;
    padding:0;font-size:11.5px;font-weight:500;line-height:1.4;white-space:nowrap}
  .worktree-detail{padding:6px 0 12px;font-size:12px;line-height:1.65;text-align:left;color:var(--text-2);overflow-wrap:anywhere}
  .worktree-meta{margin-top:6px;color:var(--muted)}
  .worktree-meta button{cursor:pointer;color:inherit}
  .worktree-meta button.worktree-pending,.worktree-meta button.worktree-waiting{color:var(--notice)}
  .worktree-meta button.worktree-pending:focus-visible,.worktree-meta button.worktree-waiting:focus-visible{outline-color:var(--notice)}
  .worktree-meta button:hover{text-decoration:underline}
  .worktree-meta button:focus-visible{outline:2px solid var(--muted);outline-offset:2px}
  .launch-status.with-icon svg{width:13px;height:13px;display:block;flex:0 0 auto}
  .launch-status.pending{padding:2px 7px;border-radius:5px;background:rgba(49,86,122,.09);color:#31567a;font-variant-numeric:tabular-nums}
  .launch-status.pending svg{animation:launch-spin 2.4s linear infinite}
  .launch-status.pending[hidden],button.launch-status.timeout[hidden]{display:none}
  @keyframes launch-spin{to{transform:rotate(360deg)}}
  @media (prefers-reduced-motion:reduce){.launch-status.pending svg{animation:none}}
  button.launch-status.timeout{color:var(--notice);cursor:pointer}
  button.launch-status.timeout:hover{text-decoration:underline}
  button.launch-status.timeout:focus-visible{outline:2px solid var(--notice);outline-offset:2px}
  .launch-status.discard{color:var(--muted)}
  .launch-status.missing{color:var(--notice)}
  button.launch-status.error{color:var(--alert);cursor:pointer}
  button.launch-status.error:hover{text-decoration:underline}
  button.launch-status.error:focus-visible{outline:2px solid #e5484d;outline-offset:2px}
  button.launch-status.missing{cursor:pointer}
  button.launch-status.missing:hover{text-decoration:underline}
  button.launch-status.missing:focus-visible{outline:2px solid #d97706;outline-offset:2px}
  button.launch-status.supplement-reopen{color:var(--notice);cursor:pointer}
  button.launch-status.supplement-reopen:hover{text-decoration:underline}
  .launch-tip{position:fixed;z-index:120;max-width:280px;padding:6px 9px;border-radius:7px;background:#2a2d33;
    color:#fff;font-size:11.5px;line-height:1.45;box-shadow:0 4px 14px rgba(0,0,0,.2);pointer-events:none;
    opacity:0;transition:opacity .12s;overflow-wrap:anywhere}
  .launch-tip.document{max-width:320px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;word-break:break-all}
  .launch-tip-document-meta{margin-top:4px;color:#b9bec7;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-size:11px;word-break:normal}
  .launch-tip.show{opacity:.96}
  .launch-mark{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;flex:0 0 18px;
    border-radius:50%;background:#d94848;color:#fff;font-size:11px;font-weight:700}
  .p0{background:#fde8e8;color:#c0392b}.p1{background:#fef3e2;color:#b7791f}.p2{background:#e6effd;color:#2563eb}.p3{background:#eef0f2;color:#6b7280}
  .stpill{display:inline-flex;align-items:center;border:none;border-radius:7px;padding:0 10px;height:24px;font-size:12.5px;font-weight:600;line-height:1;cursor:pointer}
  #detail .d-side .prio{display:inline-flex;align-items:center;border:none;border-radius:6px;padding:1px 7px;font-size:11px;font-weight:600;line-height:16px;cursor:pointer}
  #detail .d-side .prio.p0:hover{background:#fbd5d5}
  #detail .d-side .prio.p1:hover{background:#fce7c2}
  #detail .d-side .prio.p2:hover{background:#d7e4fb}
  #detail .d-side .prio.p3:hover{background:#e4e7ea}
  .st-idea{background:#efecfc;color:#6d28d9}.st-backlog{background:#e6effd;color:#2f7fe0}.st-doing{background:#fef3e2;color:#b7791f}.st-done{background:#e3f5e1;color:#15803d}.st-archived{background:#eef0f2;color:#6b7280}
  .del{position:relative;width:20px;height:20px;align-items:center;justify-content:center;color:#a1a6af;cursor:pointer;border:none;background:none;padding:0;line-height:1;opacity:0;display:flex;border-radius:5px}
  .del::before{content:"";position:absolute;inset:-4px}
  .card:hover .del,.card:focus-within .del{opacity:1}
  .del:hover{background:color-mix(in srgb,#f0616d 12%,transparent);color:#d63b47}
  .card.discard-pending{border-color:#e7c991;background:#fffaf1;cursor:pointer}
  .card.discard-pending:hover{border-color:#d9ad5f;box-shadow:0 2px 8px rgba(154,91,0,.10)}
  .card.discard-pending .del{opacity:.35;cursor:not-allowed}
  .card.discard-pending .prio{opacity:.35}
  .empty{flex:1;min-height:80px;display:flex;align-items:center;justify-content:center;color:#b6bac1;font-size:12px;border:1.5px dashed #c4c9d4;border-radius:8px}
  .s-idea .empty{border-color:#cdc3ee;color:#a89fd8;transition:border-color .15s,color .15s,background .15s}
  /* 悬停只在虚线框内高亮：虚线加深一档 + 框内轻底色（焦点暗示）；饱和紫留给真正的投放动作（拖入文件/文本） */
  .col.s-idea:hover .empty{border-color:#b9b0e8;background:#edeafb}
  .s-idea .col-body.file-drop .empty{border-color:#7d6ee0;background:#f5f3ff}
  /* 富空态（灵感/待办列共用结构）：图标+主文案+快捷键提示三层竖排，光学居中（略高于几何中心） */
  .rich-empty{flex-direction:column;padding-bottom:12%}
  .rich-empty .em-idle,.rich-empty .em-drop{display:flex;flex-direction:column;align-items:center;gap:10px}
  .rich-empty .em-drop{display:none}
  .file-drop .rich-empty .em-idle{display:none}
  .file-drop .rich-empty .em-drop{display:flex}
  .rich-empty .em-ic{width:26px;height:26px}
  .rich-empty .em-main{font-size:13px;font-weight:600}
  .rich-empty .em-sub{font-size:12px;display:flex;align-items:center;gap:5px}
  .rich-empty kbd{font:inherit;font-size:11px;background:var(--card);border:1px solid;border-radius:5px;padding:1px 6px;line-height:1.5}
  .s-idea .rich-empty .em-ic{color:#b9b0e8}
  .s-idea .rich-empty .em-main{color:#6f68a8}
  .s-idea .rich-empty .em-sub{color:#a89fd8}
  .s-idea .rich-empty kbd{color:#7d6ee0;border-color:#cdc3ee}
  .file-drop .rich-empty .em-ic,.file-drop .rich-empty .em-main{color:#7d6ee0}
  .s-backlog .empty{border-color:#aecdf0;color:#93b4d9;transition:border-color .15s,color .15s,background .15s}
  .col.s-backlog:hover .empty{border-color:#92bce9;background:#e9f2fc}
  .s-backlog .rich-empty .em-ic{color:#92bce9}
  .s-backlog .rich-empty .em-main{color:#5e80ab}
  .s-backlog .rich-empty .em-sub{color:#93b4d9}
  .s-backlog .rich-empty kbd{color:#3d7bd0;border-color:#aecdf0}
  .s-doing .empty{border-color:#ecd3ae;color:#c9a976;transition:border-color .15s,color .15s,background .15s}
  .col.s-doing:hover .empty{border-color:#e3b978;background:#fdf3e7}
  .s-doing .rich-empty .em-ic{color:#e3b978}
  .s-doing .rich-empty .em-main{color:#b7791f}
  .s-done .empty{border-color:#bfdcba;color:#96bd92}
  .s-archived .empty{border-color:#cfccc4;color:#aaa89f}
  /* 任务详情抽屉 */
  #overlay{position:fixed;inset:0;background:rgba(20,23,28,.35);display:none;z-index:50}
  #overlay.show{display:block}
  #detail{position:absolute;top:0;right:0;height:100%;width:min(1450px,94vw);background:#fff;box-shadow:-8px 0 34px rgba(0,0,0,.18);display:flex;flex-direction:column;animation:slidein .18s ease}
  @keyframes slidein{from{transform:translateX(28px);opacity:.5}to{transform:none;opacity:1}}
  .d-head{display:flex;align-items:center;justify-content:space-between;min-height:58px;box-sizing:border-box;padding:12px 20px;border-bottom:1px solid var(--line)}
  .d-head-actions{display:flex;align-items:center;gap:8px;flex:0 0 auto}
  .d-head-sep{width:1px;height:18px;background:var(--line);flex:0 0 auto}
  .d-delete{display:inline-flex;align-items:center;gap:5px;border:1px solid transparent;background:none;
    color:var(--muted);border-radius:7px;padding:5px 8px;font-size:12px;cursor:pointer}
  .d-delete:hover,.d-delete:focus-visible{color:#a12d25;background:#fff2f1;border-color:#f2c9c6}
  .d-delete:disabled{color:#c9cbd0;background:none;border-color:transparent;cursor:not-allowed}
  .d-delete svg{width:14px;height:14px}
  .crumb{color:var(--muted);font-size:13px;display:flex;gap:8px;align-items:center;min-width:0;flex:1}
  .crumb .pid{color:var(--fg);font-family:ui-monospace,Menlo,monospace}
  .crumb .sep{color:#8a8f99}
  .d-back{border:none;background:none;color:var(--muted);cursor:pointer;padding:3px 5px;line-height:0;flex:0 0 auto;border-radius:6px}
  .d-back:hover{color:var(--fg);background:#eef0f3}
  .repo-pill{display:inline-flex;align-items:center;gap:6px;background:#e8f0fe;color:#1d4ed8;border:1px solid transparent;border-radius:9px;padding:4px 12px;font-size:13px;font-weight:600;max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 0 auto}
  .repo-pill svg{flex:0 0 auto}
  button.repo-pill{cursor:pointer}
  button.repo-pill:hover{background:#dce9fd}
  .repo-pill.unassigned{border-color:#e6aa55;border-style:dashed;background:#fff8ee;color:#b86800}
  .repo-pill .repo-chev{display:inline-flex;margin-left:2px}
  .id-pill{display:inline-flex;align-items:center;flex:0 0 auto}
  /* id 是高频操作凭证（复制去跑 pins 命令/找分支），breadcrumb 常驻显示 id、
     不随滚动切换成标题；标题行不再重复 id。点 id 本身即可复制 */
  .id-pill .pid{cursor:pointer}
  .id-pill .pid:hover{color:#2563eb}
  /* 复制按钮常驻占位（原地显示，无布局位移），悬停淡入；::before 扩大点击区 */
  .id-pill .d-copy{opacity:0;margin-left:7px;position:relative;transition:opacity .12s}
  .id-pill:hover .d-copy,.id-pill .d-copy.done{opacity:1}
  .id-pill .d-copy::before{content:"";position:absolute;inset:-9px}
  .d-copy{border:none;background:none;color:var(--muted);cursor:pointer;padding:0;line-height:0}
  .d-copy:hover{color:#2563eb}
  .d-copy.done{color:#16a34a}
  .sess-id,.field-copy{position:relative;display:block;width:100%;min-width:0}
  .sess-id .mono,.field-copy .mono{display:block}
  .s-copy{position:absolute;right:0;top:50%;transform:translateY(-50%);z-index:1;border:none;
    display:flex;align-items:center;justify-content:center;width:36px;height:24px;padding:0;border-radius:0;
    background:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,.86) 38%,#fff 72%);
    color:#9aa0ab;cursor:pointer;
    line-height:0;opacity:0;transition:opacity .12s,color .12s}
  .sess-id:hover .s-copy,.field-copy:hover .s-copy,.s-copy.done{opacity:1}
  /* 覆盖全局 button:hover/active 的灰底，保持不易透出底层文字的白色渐变。 */
  .s-copy:hover{color:#2563eb;background:linear-gradient(90deg,rgba(255,255,255,.18),rgba(255,255,255,.86) 38%,#fff 72%)}
  .s-copy:active{transform:translateY(-50%) scale(.95);background:linear-gradient(90deg,rgba(255,255,255,.24),rgba(255,255,255,.9) 38%,#fff 72%)}
  .s-copy.done{color:#16a34a}
  .s-copy svg{width:11px;height:11px}
  .d-md h3 .dur{display:inline-flex;align-items:center;gap:4px;margin-left:10px;font-weight:400;font-size:12px;color:#8a8f99;vertical-align:1px;white-space:nowrap}
  /* emoji 字形本身的可见重心比文字偏上；几何居中后仍会显得悬起，向下做 1px 光学补偿 */
  .d-md h3 .dur-icon{display:inline-block;font-size:16px;line-height:1;transform:translateY(1px)}
  /* PingFang 的数字/中文可见字面比 12px 行盒的几何中心偏上约 1px，单独下移做光学对齐 */
  .d-md h3 .dur-text{display:inline-block;line-height:1;transform:translateY(1px)}
  .d-close{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:none;border-radius:7px;background:none;color:var(--muted);cursor:pointer;line-height:0}
  .d-close:hover{background:#eef0f3;color:var(--fg)}
  .d-close svg{width:15px;height:15px}
  .d-body{display:flex;flex:1;overflow:hidden}
  .d-main{flex:1;overflow-y:auto;padding:0 32px 24px}
  .d-main h2{font-size:20px;margin:0 0 18px;line-height:1.4}
  /* 标题在正文内吸顶：id 常驻在导航栏（操作凭证），滚动深处「我在哪张卡」靠这里补齐。
     .d-main 的顶部内边距挪进标题自身：Chromium 的 sticky 以滚动容器内容盒为基准，
     容器留 padding-top 会让吸附位置下沉一截、上方漏出滚动的正文。
     选择器带 .d-main 前缀是为了压过 .d-main h2 的 margin；两段语义时间改成水平排列后，
     顶距收紧到 20px、标题到正文保持 10+6=16px。 */
  /* 白底做成通栏（负 margin+等量 padding，文字位置不变）：时间线圆点（.tl::before
     left:-6px）等元素会伸进 .d-main 的左侧内边距，内容盒宽度的背景盖不住会穿透 */
  .d-main .d-title{position:sticky;top:0;z-index:5;background:#fff;padding:20px 32px 10px;margin:0 -32px 6px}
  .d-main .d-title.stuck{box-shadow:0 1px 0 var(--line),0 4px 10px rgba(20,23,28,.04)}
  .d-title-line{display:flex;align-items:center;min-width:0}
  .d-title-copy{min-width:0;flex:1}
  .d-title-line .t-txt{min-width:0;overflow-wrap:anywhere}
  .d-main .d-title.stuck .d-title-copy{display:flex;align-items:baseline}
  .d-main .d-title.stuck .t-txt{display:block;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .d-title .t-txt.idea-title{display:inline-flex;align-items:center;max-width:100%;vertical-align:bottom}
  .d-title .idea-title-icon{display:block;font-size:19px;line-height:1;margin-right:7px;flex:0 0 auto}
  .d-title .idea-title-label{min-width:0}
  .d-title.stuck .idea-title-label{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .d-main .d-title.stuck:has(.d-title-in){display:block}  /* 吸顶时激活编辑：编辑框回落普通布局占满整行 */
  .d-title-times{display:flex;align-items:center;gap:14px;flex:0 0 auto;margin:0 0 0 auto;padding-left:20px;white-space:nowrap;font-size:11.5px;font-weight:400;line-height:1.4;color:#a8adb6}
  .d-title-time{display:inline-flex;align-items:baseline;gap:6px}
  .d-title-times .time-label{color:#8a8f99}
  .d-title-times .time-value{text-align:right;font-variant-numeric:tabular-nums}
  .launch-panel{display:grid;grid-template-columns:22px minmax(0,1fr);gap:9px;margin:4px 10px 18px;
    padding:12px 13px;border:1px solid #f2c9c6;border-radius:10px;background:#fff2f1}
  .launch-panel.pending{border-color:#dbe5f6;background:#f5f8ff}
  .launch-panel.pending .launch-mark{background:#4968e8}
  .launch-panel.missing{border-color:#ecd3ae;background:#fffaf3}
  .launch-panel.discard{border-color:#e7c991;background:#fffaf1}
  .launch-panel .launch-mark{width:22px;height:22px;font-size:12px}
  .launch-panel-title{font-size:13px;font-weight:650;color:#c0392b;margin:1px 0 3px}
  .launch-panel.pending .launch-panel-title{color:#365da8}
  .launch-panel.missing .launch-panel-title{color:#a16207}
  .launch-panel.discard .launch-panel-title{color:#8a5607}
  .launch-panel.discard .launch-mark{background:#b7791f}
  .launch-panel.missing .launch-mark{background:#d97706}
  .launch-panel-msg{font-size:12px;line-height:1.5;color:#6b7280;white-space:pre-wrap;word-break:break-word}
  .launch-panel-meta{display:flex;flex-direction:column;align-items:flex-start;gap:4px;font-size:11px;color:#8b919d;margin-top:7px}
  .launch-panel-tool{display:inline-flex;align-items:center;gap:5px}
  .launch-panel-tool strong{font-weight:500;color:#6b7280}
  .launch-panel-tool .tool-pick-img{width:16px;height:16px;border-radius:4px}
  .launch-panel-actions{grid-column:2;display:flex;align-items:center;gap:8px;margin-top:7px}
  .launch-panel-actions button{display:inline-flex;align-items:center;justify-content:center;gap:5px;border:1px solid #d5d8de;background:#fff;border-radius:7px;padding:5px 10px;font-size:12px;cursor:pointer}
  .launch-panel-actions button svg{display:block;flex:0 0 auto;width:14px;height:14px}
  .launch-panel-actions .primary{border-color:#4968e8;background:#4968e8;color:#fff;font-weight:600}
  .launch-panel-actions .primary:hover{background:#3658dc}
  .launch-panel.error .launch-panel-actions{flex-wrap:wrap}
  .launch-panel-help{font-size:11px;color:#8b919d}
  .launch-log{grid-column:1/-1;margin-top:7px;border:1px solid #e0e3e8;border-radius:8px;background:#fff;overflow:hidden}
  .launch-log summary{display:flex;align-items:center;gap:6px;padding:8px 9px;cursor:pointer;list-style:none;color:#4b5563;font-size:11.5px}
  .launch-log summary::-webkit-details-marker{display:none}
  .launch-log summary::before{content:"▸";color:#9aa0ab}
  .launch-log[open] summary::before{content:"▾"}
  .launch-log-title{font-weight:600}
  .launch-log-preview{min-width:0;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#a0a5ae}
  .launch-log-copy{border:1px solid #d9dde4;background:#fff;padding:3px 7px;font-size:11px;color:#596170}
  .launch-log-copy:hover{background:#f4f5f7}
  .launch-log pre{margin:0;padding:10px;background:#20242b;color:#e6e9ef;font:11px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;
    white-space:pre-wrap;overflow-wrap:anywhere;max-height:220px;overflow:auto}
  .launch-no-session{color:#c0392b;font-size:12px}
  .d-side{width:380px;flex:0 0 380px;border-left:1px solid var(--line);overflow-y:auto;padding:18px 10px;background:#fafbfc}
  .s-grp{margin-bottom:16px}
  .s-t{display:flex;align-items:center;width:calc(100% - 20px);min-height:30px;box-sizing:border-box;font-weight:650;font-size:14px;
    margin:-4px 10px 2px;padding:3px 0;color:var(--fg);text-align:left}
  .s-title-icon{display:inline-flex;align-items:center;justify-content:center;flex:0 0 18px;width:18px;margin:0 7px 0 0;color:#6b7280}
  .s-title-icon svg{width:15px;height:15px}
  .s-t-meta{margin-left:5px;color:#9aa0ab;font-size:11px;font-weight:450;white-space:nowrap}
  .s-row{position:relative;display:flex;align-items:center;gap:0;min-height:26px;box-sizing:border-box;font-size:13px;margin:0;padding:5px 8px}
  .s-row::after{content:"";position:absolute;left:10px;right:10px;bottom:0;height:1px;background:#edf0f3}
  .s-gbody>.s-row:last-child::after{display:none}
  .s-row.before-divider::after{display:none}
  .s-k{color:var(--muted);width:64px;flex:0 0 64px;padding:2px 4px;white-space:nowrap}
  .s-v{color:var(--fg);word-break:normal;overflow-wrap:anywhere;min-width:0;flex:1;text-align:right;
    padding:2px 4px}
  .s-empty{color:#a8adb6}
  .s-v.mono,.s-v .mono{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#4b5563}
  .s-v .mono.muted{color:#9aa0ab;font-style:italic}
  .git-summary{display:flex;align-items:center;justify-content:flex-end;min-width:0;overflow:hidden}
  .git-copy{min-width:0;overflow:hidden}
  .git-summary-value{display:flex;align-items:center;justify-content:flex-end;gap:7px;min-width:0}
  .git-summary-value .bic{flex:0 0 15px;width:15px;height:15px;color:#8b919d}
  .git-summary-value>.mono{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .git-branch-inline{color:#20242b}
  .git-copy .s-copy{width:28px}
  .workspace-directory{display:flex;align-items:center;justify-content:flex-end;min-width:0}
  .workspace-directory>.mono{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .workspace-link{cursor:pointer;user-select:text;-webkit-user-select:text}
  .workspace-link:hover,.workspace-link:focus-visible{color:#2563eb;text-decoration:underline;text-underline-offset:2px}
  .agent-tool-value,.agent-session-value{display:flex;align-items:center;justify-content:flex-end;gap:6px;min-width:0;width:100%}
  .agent-tool{display:flex;align-items:center;justify-content:flex-end;min-width:0;gap:6px}
  .agent-tool-label{white-space:nowrap;color:#20242b;font-size:12.5px;font-weight:500}
  .agent-tool .toolx{gap:0}
  .agent-tool .toolx .tbimg{width:18px;height:18px}
  .agent-tool .toolx .sfc{display:none}
  .agent-session-id{position:relative;min-width:0;flex:1 1 0;max-width:none;border-radius:0;background:transparent;padding:2px 0;
    font:11px/18px ui-monospace,Menlo,monospace;color:#687080;white-space:nowrap;overflow:hidden}
  .agent-session-id .sess-id{display:block;width:100%;min-width:0;overflow:hidden}
  .agent-session-id .sess-id .mono{display:block;min-width:0;overflow:hidden;text-overflow:ellipsis}
  .agent-session-id .s-copy{right:0;width:28px}
  .agent-launch-alert{display:inline-flex;align-items:center;justify-content:flex-start;gap:6px;min-width:0;flex:0 1 auto;margin-left:auto;padding:3px 8px;border:0;border-radius:999px;background:#fff0ef;color:#c0392b;font-size:12px;font-weight:600;cursor:pointer;text-align:left}
  .agent-launch-alert:hover,.agent-launch-alert.open{background:#ffe0de;color:#b42318}
  .agent-launch-alert-mark{display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;background:#dc4c47;color:#fff;font-size:10px;line-height:1}
  .agent-action-menu:disabled{opacity:.4;cursor:default;background:transparent}
  .agent-action-menu{display:inline-flex;align-items:center;justify-content:center;gap:4px;flex:0 0 auto;width:auto;height:24px;margin-left:0;padding:0 7px;border:0;border-radius:6px;background:transparent;color:#4b5563;font-size:11px;font-weight:500;white-space:nowrap;cursor:pointer;line-height:1}
  .agent-action-menu.open{background:#f0f1f3}
  .agent-action-menu svg{width:13px;height:13px}
  .turn-count{display:inline-flex;align-items:center;justify-content:flex-end;color:#8a8880;cursor:default}
  /* 有对话数据时轮次可点：滚到进度日志区块并切到对话视图（数字与轮次编号同源，见 chat_turns）。 */
  button.turn-count{border:none;background:none;padding:0;font:inherit;gap:3px;cursor:pointer;color:#2563eb}
  button.turn-count:hover{background:none;text-decoration:underline}
  button.turn-count .turn-go{color:#9aa0ab;font-size:13px}
  /* 进度日志区块头内的视图切换：分段胶囊（定稿）。激活白底 + 轻投影 13.5px/600，未激活灰字；
     互斥渲染，看进度日志时对话一条不渲染。右侧横线 + 任务耗时两个视图共用。 */
  .seg{display:inline-flex;background:#f2f1ee;border-radius:8px;padding:2px;gap:2px;flex:0 0 auto}
  .seg button{border:0;background:transparent;font:inherit;font-size:13.5px;font-weight:400;color:#6f6a63;padding:4px 13px;border-radius:6px;cursor:pointer;line-height:1.5;display:inline-flex;align-items:center;gap:6px;margin:0}
  .seg button:hover{background:#e9e7e2;color:#1f2329}
  .seg button.on,.seg button.on:hover{background:#fff;color:#1f2329;font-weight:600;box-shadow:0 1px 2px rgba(20,23,28,.07)}
  .seg .cnt{font-size:11px;color:#9aa0ab;font-weight:400}
  .seg button.on .cnt{color:#0f766e}
  /* 区块头吸顶在标题下沿：长日志 / 长对话滚到深处也能随手切换视图。白底通栏（负 margin + 等量 padding）
     盖住从下面滚上来的时间线圆点；对话轮次头再吸在它下面（--seg-h 由 syncDetailTitleHeight 量出）。 */
  .d-md h3.sec-progress-h{gap:0;position:sticky;top:var(--title-h,64px);z-index:4;background:#fff;margin:20px -32px 12px;padding:6px 32px}
  .d-md h3.sec-progress-h::after{margin:0 16px}
  .d-md h3.sec-progress-h .dur{order:3;margin-left:0}
  .sec-progress{scroll-margin-top:calc(var(--title-h,64px) + 6px)}
  .sec-progress .tl.tl-chat,.sec-progress .tl.d-mile{scroll-margin-top:calc(var(--title-h,64px) + var(--seg-h,44px) + 6px)}
  /* 进度日志视图：骨架事件（move/start/delivery/done/…）降成 12px 单行细线，圆点 6px；
     milestone 空心 teal 点，对话锚点空心琥珀点。 */
  /* 进度日志视图（.sec-progress 内）的点只回答「这行有没有东西可读」（方案 B）：同尺寸 7px、同色
     #c2c6cd；骨架事件空心，chat / milestone 实心 #a8a6a1；done / archived 实心绿 / 灰是唯一颜色例外。
     生命周期继承色取消——状态在文字里已经写了。补充列表（deletable）不受影响。 */
  .sec-progress .tl{padding:0 0 14px 22px}
  .sec-progress .tl::before{width:7px;height:7px;left:-4.5px;top:6px;border:1.5px solid #c2c6cd;background:#fff}
  .sec-progress .tl.has-content::before{background:#a8a6a1;border-color:#a8a6a1}
  .sec-progress .tl.d-done::before{background:#15803d;border-color:#15803d}
  .sec-progress .tl.d-archived::before{background:#8a8880;border-color:#8a8880}
  .sec-progress .tl.tl-multi{padding-bottom:15px}
  .sec-progress .tl:last-child{padding-bottom:2px}
  .tl.slim .tl-row{display:flex;align-items:baseline;gap:8px;font-size:12px;color:#9aa0ab;white-space:nowrap;overflow:hidden;line-height:1.5}
  .tl.slim .tl-row .tl-ts{font-size:12px;flex:0 0 auto}
  .tl.slim .tl-row .tl-tool{flex:0 0 auto}
  .tl.slim .tl-row .tl-kind{color:#6f6a63;font-weight:600;flex:0 0 auto}
  .tl.slim .tl-row .tl-brief{overflow:hidden;text-overflow:ellipsis;min-width:0}
  /* 首行只到事件名，内容另起第二行（flex-wrap + 整行占满），两行之间 3px */
  .sec-progress .tl-row{flex-wrap:wrap;row-gap:0}
  .sec-progress .tl-row .tl-l2{flex:1 0 100%;display:flex;align-items:baseline;gap:8px;min-width:0;margin-top:3px;overflow:hidden}
  .sec-progress .tl.slim .tl-l2{font-size:12.5px;color:#6f6a63}
  .sec-progress .tl.slim .tl-l2 .tl-brief{color:#6f6a63}
  .sec-progress .tl.tl-line .tl-l2{font-size:13px;color:#3f434a}
  .sec-progress .tl-l2 .tl-main{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .sec-progress .tl-l2 .tl-side{flex:0 0 auto;display:inline-flex;align-items:baseline;gap:8px}
  .tl.has-more>.tl-row{cursor:pointer}
  .tl.has-more>.tl-row:hover .tl-brief{color:#5e5c56}
  .tl.slim .tl-b,.tl.tl-line .tl-b{display:none;margin-top:4px;font-size:12.5px}
  .tl.open .tl-b{display:block}
  .tl.slim.open .tl-row .tl-brief{display:none}
  /* chat / milestone 单行：时间 + 来源 + 类型 + 正文 + 右侧附加，一行一件事，与 move 同构 */
  .tl.tl-line .tl-row{display:flex;align-items:baseline;gap:8px;font-size:13px;color:#3f434a;white-space:nowrap;overflow:hidden;line-height:1.5;min-width:0}
  .tl.tl-line .tl-row .tl-ts{flex:0 0 auto}
  .tl.tl-line .tl-row .tl-tool{flex:0 0 auto}
  .tl.tl-line .tl-row .tl-kind{color:#6f6a63;font-weight:600;font-size:12px;flex:0 0 auto}
  .tl.tl-line .tl-row .tl-main{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis}
  .tl.tl-line .tl-row .tl-side{flex:0 0 auto;display:inline-flex;align-items:baseline;gap:8px}
  /* chat 锚点：无卡片外壳，可点性由整行 hover + 右侧 › 变蓝承担；轮次号 11px 橙字无底 */
  .tl.tl-chat .tl-row.tl-anchor{border:0;background:none;border-radius:6px;padding:1px 6px 1px 0;margin:-1px 0;width:100%;text-align:left;cursor:pointer;font:inherit;color:#3f434a}
  .tl.tl-chat .tl-row.tl-anchor:hover{background:#f6f9fe}
  .tl.tl-chat .tl-row.tl-anchor:hover .tl-anchor-go{color:#2563eb}
  .tl-anchor-n{flex:0 0 auto;font-size:11px;font-weight:600;color:#b7791f}
  .tl-anchor-dur{font-size:12px;color:#a8a6a1;font-variant-numeric:tabular-nums}
  .tl-anchor-go{color:#a8a6a1;font-size:12px}
  /* milestone：hash chip + commit message；图片只给计数 chip，点开就地一行 34×26 缩略图 */
  .tl.d-mile .tl-row .chat-commit{margin-left:0;font-size:11.5px;flex:0 0 auto}
  .tl-imgchip{display:inline-flex;align-items:center;gap:4px;border:1px solid #eaecef;background:#fff;border-radius:6px;padding:0 6px;font:inherit;font-size:11px;color:#6f6a63;cursor:pointer;line-height:1.6;vertical-align:baseline}
  .tl-imgchip svg{width:12px;height:12px;display:block;position:relative;top:1.5px}
  .tl-imgchip:hover,.tl-imgchip.on{background:#f6f9fe;border-color:#cfe0fb;color:#2563eb}
  .tl-imgs{display:none;gap:6px;flex-wrap:wrap;margin-top:6px}
  .tl.imgs-open .tl-imgs{display:flex}
  .tl-imgs .md-imga{display:block;line-height:0}
  .tl-imgs img.tl-thumb{width:34px;height:26px;object-fit:cover;border-radius:4px;border:1px solid #eaecef;display:block}
  .tl-imgs img.tl-thumb:hover{border-color:#cfe0fb}
  /* 对话视图：对话不是事件流，外层时间轴全部去掉，内容左对齐到区块边缘。
     轮次靠 轮次头 + 28px 间距 + 吸顶 分隔，不加横向分割线。 */
  .chat{margin-top:4px}
  /* 轮次之间一条分割线，线上下各 14px：末尾元素不留外边距、轮次头不留上内距，两边才对得齐 */
  .cturn{padding:0 0 14px;scroll-margin-top:calc(var(--title-h,64px) + var(--seg-h,44px) + 4px)}
  .cturn>:last-child{margin-bottom:0}
  .cturn+.cturn{border-top:1px solid var(--line);padding-top:14px}
  .cturn:last-child{padding-bottom:4px}
  .cturn.flash .cno{animation:chatFlash 1.6s ease-out}
  @keyframes chatFlash{0%{background:#fef3e2}100%{background:#fff}}
  .cno{display:flex;align-items:baseline;gap:10px;padding:0 0 10px;background:#fff;position:sticky;top:calc(var(--title-h,64px) + var(--seg-h,44px));z-index:3}
  .cno .cno-n{font-size:13px;font-weight:600;color:#24231f}
  .cno .cno-tm{font-size:11.5px;color:#a8a6a1;font-variant-numeric:tabular-nums}
  .cno .cno-tool{margin-left:auto}
  .crole{display:flex;align-items:center;gap:6px;font-size:12px;line-height:1;margin-bottom:6px}
  .crole .ic{width:14px;height:14px;flex:0 0 auto;display:flex;align-items:center;justify-content:center}
  .crole .ic svg{width:13px;height:13px;display:block}
  .crole .ic img{width:14px;height:14px;border-radius:3px;display:block}
  .crole .nm{color:#3f434a;font-weight:600}
  .crole .t{color:#a8a6a1;font-variant-numeric:tabular-nums;margin-left:2px;font-weight:400}
  .crole.user .ic{color:#9aa0ab}
  .crole.bot .ic{color:#6366f1}
  .saybox{background:#eef4fe;border-radius:9px;padding:9px 12px;color:#24231f;line-height:1.62;font-size:13.5px;margin-bottom:12px;white-space:pre-wrap;word-break:break-word}
  .saybox>:first-child{margin-top:0}
  .saybox>:last-child{margin-bottom:0}
  /* AI 消息块：左 rail 从 ack 一路贯到 reply 底部，表达「这一整段都是 AI 说的」；无底色。 */
  .aiblock{border-left:2px solid #d9e6e3;padding-left:12px;margin-bottom:12px}
  /* ack / beat 统一的折叠行：▸ + 12.5px 灰，单行截断，点击展开；不用虚线框。 */
  .fold-wrap{margin-bottom:4px}
  .fold{display:flex;align-items:center;gap:6px;font-size:12.5px;color:#a8a6a1;cursor:pointer;min-width:0;padding:2px 0;line-height:1.5}
  .fold .chev{font-size:9px;flex:0 0 auto;transition:transform .12s}
  .fold .ft{color:#a8a6a1;font-variant-numeric:tabular-nums;flex:0 0 auto}
  .fold .q{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
  .fold:hover .q{color:#6f6a63}
  .fold-body{display:none;margin:2px 0 6px;color:#6f6a63;font-size:12.5px;line-height:1.6;white-space:pre-wrap;word-break:break-word}
  .fold-body>:first-child{margin-top:0}
  .fold-body>:last-child{margin-bottom:0}
  .fold .sep{color:#c9c5bd;flex:0 0 auto}
  .fold-wrap.open .fold .chev{transform:rotate(90deg)}
  /* 前置声明展开：摘要行只留「前置声明 · 时间」，正文只在下方展开一份，不重复 */
  .fold-wrap.fold-ack.open .fold .sep,.fold-wrap.fold-ack.open .fold .q{display:none}
  .fold-wrap.open .fold-body{display:block}
  .beatlist{list-style:none;margin:0;padding:0}
  .beatlist li{display:flex;gap:8px;font-size:12px;color:#5e5c56;padding:2px 0;align-items:baseline}
  .beatlist .bt{color:#a8a6a1;font-variant-numeric:tabular-nums;flex:0 0 auto}
  .beatlist .bx{white-space:pre-wrap;word-break:break-word;min-width:0}
  .rep-inner{margin-top:6px;color:#3f434a;line-height:1.65;font-size:13.5px;white-space:pre-wrap;word-break:break-word}
  .rep-inner>:first-child{margin-top:0}
  .rep-inner>:last-child{margin-bottom:0}
  /* 长回复折叠：渲染高度 > 260px 收到 190px + 底部 64px 白色渐隐；只折 reply，不记状态。 */
  .rep-inner.clamp{position:relative;max-height:190px;overflow:hidden}
  .rep-inner.clamp::after{content:"";position:absolute;left:0;right:0;bottom:0;height:64px;background:linear-gradient(180deg,rgba(255,255,255,0),#fff 78%);pointer-events:none}
  /* 展开按钮与 commit chip 同一行 */
  .rep-foot{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:9px}
  .rep-foot:empty{display:none}
  .rep-expand{display:inline-flex;align-items:center;gap:6px;border:1px solid #eaecef;background:#fff;border-radius:7px;padding:4px 12px;font:inherit;font-size:12px;color:#5e5c56;cursor:pointer}
  .rep-expand:hover{background:#f6f9fe;border-color:#cfe0fb;color:#2563eb}
  .rep-expand .chev{font-size:9px}
  .rep-expand .cnt{color:#a8a6a1}
  .cmt{display:inline-flex;align-items:center;gap:7px;border:1px solid #eaecef;border-radius:6px;padding:2px 9px;background:#fff;font-size:11.5px;color:#6f6a63;max-width:100%}
  .cmt .hash{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:#0f766e;flex:0 0 auto}
  .cmt .msg{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
  /* 进度日志里从对话派生的 milestone：hash chip + commit message，reply 正文一个字都不复制 */
  .chat-note{font-size:12px;color:#8a5607;background:#fffaf1;border:1px solid #e7c991;border-radius:8px;padding:8px 10px;margin:6px 0 12px}
  .chat-empty{color:#8a8f99;font-size:13px;padding:10px 0}
  .chat-empty code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;background:#f2f1ee;border-radius:4px;padding:1px 5px}
  .chat-fallback-note{font-size:12px;color:#8a8f99;margin:0 0 4px}
  .chat-commit{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;color:#0f766e;background:#e6f4f1;border-radius:5px;padding:1px 7px;margin-left:4px}
  .doc-side-subgroup{margin-top:4px}
  .doc-side-subhead{display:flex;align-items:center;min-height:26px;padding:2px 8px;color:#596170;font-size:12px;font-weight:650}
  .doc-side-search-open{display:inline-flex;align-items:center;justify-content:center;flex:0 0 22px;width:22px;height:22px;margin-left:auto;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer}
  .doc-side-search-open:hover,.doc-side-search-open:focus-visible{background:#e8edf4;color:#344054;outline:none}
  .doc-side-search-open svg{width:13px;height:13px}
  .doc-side-search-wrap{display:flex;align-items:center;gap:4px;min-width:0;flex:1;margin-left:8px;padding:1px 3px 1px 7px;border:1px solid #dfe3e8;border-radius:6px;background:#f8f9fb;color:#9aa0ab}
  .doc-side-search-wrap[hidden]{display:none}
  .doc-side-search-wrap svg{flex:0 0 12px;width:12px;height:12px}
  .doc-side-search{min-width:0;width:100%;height:20px;padding:0;border:0;outline:0;background:transparent;color:#343a43;font-size:11.5px}
  .doc-side-search-close{display:grid;place-items:center;flex:0 0 20px;width:20px;height:20px;padding:0;border:0;border-radius:4px;background:transparent;color:#9aa0ab;cursor:pointer}
  .doc-side-search-close:hover,.doc-side-search-close:focus-visible{background:#e8edf4;color:#344054;outline:none}
  .doc-side-subtoggle{display:inline-flex;align-items:center;justify-content:center;flex:0 0 22px;width:22px;height:22px;margin-left:3px;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer}
  .doc-side-subtoggle:hover{background:#e8edf4;color:#344054}
  .doc-side-subtoggle:active{transform:none;background:#e8edf4}
  .doc-side-subtoggle:focus-visible{outline:2px solid #80adf5;outline-offset:1px}
  .doc-side-subchev{display:inline-flex;align-items:center;justify-content:center;width:10px;color:inherit;transition:none}
  .doc-side-subgroup.collapsed .doc-side-subchev{transform:rotate(-90deg)}
  .doc-side-subcount{margin-left:5px;color:#9aa0ab;font-weight:450}
  .doc-side-list{display:flex;flex-direction:column}
  .doc-side-subgroup.collapsed .doc-side-list{display:none}
  .doc-side-cluster{margin-top:3px}
  .doc-side-cluster[hidden]{display:none}
  .doc-side-cluster-head{display:flex;align-items:center;gap:6px;min-height:24px;margin:4px 8px 1px;color:#9298a3;font-size:11px;font-weight:600;letter-spacing:.02em}
  .doc-side-cluster-line{height:1px;flex:1;background:#e9ecf1}
  .doc-side-cluster-count{color:#b0b5be;font-weight:450}
  .doc-side-cluster-toggle{display:grid;place-items:center;flex:0 0 20px;width:20px;height:20px;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer}
  .doc-side-cluster-toggle:hover,.doc-side-cluster-toggle:focus-visible{background:#e8edf4;color:#344054;outline:none}
  .doc-side-cluster-toggle svg{width:10px;height:10px;transition:none}
  .doc-side-cluster.collapsed .doc-side-cluster-toggle svg{transform:rotate(-90deg)}
  .doc-side-cluster.collapsed .doc-side-cluster-body{display:none}
  .doc-side-item[hidden]{display:none}
  .doc-side-filter-empty{margin:7px 8px;color:#a0a5ae;font-size:12px;line-height:26px}
  .doc-side-filter-empty[hidden]{display:none}
  .s-group-toggle{display:inline-flex;align-items:center;justify-content:center;flex:0 0 22px;width:22px;height:22px;margin-left:3px;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer}
  .s-group-toggle:hover{background:#e8edf4;color:#344054}
  .s-group-toggle:active{transform:none;background:#e8edf4}
  .s-group-toggle:focus-visible{outline:2px solid #80adf5;outline-offset:1px}
  .s-group-chev{display:inline-flex;align-items:center;justify-content:center;width:10px;color:inherit;transition:none}
  .s-grp.collapsed>.s-t .s-group-chev{transform:rotate(-90deg)}
  .s-grp.collapsed>.s-gbody{display:none}
  .doc-side-empty{margin:0 8px;color:#a0a5ae;font-size:12px;line-height:26px}
  .doc-side-row{display:flex;align-items:center;gap:5px;min-height:32px;margin:0 2px;padding:2px 6px}
  .doc-side-open,.doc-side-missing{display:flex;align-items:center;gap:8px;min-width:0;flex:1;color:inherit;text-decoration:none}
  .doc-side-open .md-img{display:none!important}
  .doc-side-name{display:flex;min-width:0;overflow:hidden;border-radius:5px;padding:3px 4px;color:var(--muted);font-size:12.5px;font-weight:400;line-height:18px}
  .doc-side-name-head{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .doc-side-name-tail{flex:0 0 auto;white-space:nowrap}
  .doc-side-open:hover .doc-side-name,.doc-side-open:focus-visible .doc-side-name{background:#f0f1f3;color:var(--muted);outline:none}
  .doc-side-scope{flex:0 0 auto;border-radius:4px;padding:1px 5px;background:#eef2f7;color:#78808c;font-size:10px;line-height:16px}
  .doc-side-scope.project{background:#e9f2ff;color:#2868ce}
  .doc-side-missing-chip{flex:0 0 auto;border-radius:4px;padding:1px 5px;background:#eff0f2;color:#858b95;font-size:10px;line-height:16px}
  .doc-side-row.missing{opacity:.78}
  .doc-side-row.missing .doc-side-name{color:#6b7280}
  .doc-side-copy,.doc-side-more{display:grid;place-items:center;align-self:center;flex:0 0 24px;width:24px;height:24px;margin:0;padding:0;border:0;border-radius:6px;background:transparent;color:#9aa0ab;cursor:pointer;font-size:16px;line-height:1;opacity:0}
  .doc-side-row:hover .doc-side-copy,.doc-side-row:focus-within .doc-side-copy,.doc-side-row:hover .doc-side-more,.doc-side-row:focus-within .doc-side-more{opacity:1}
  .doc-side-copy svg{display:block;width:12px;height:12px}
  .doc-side-more svg{display:block;width:14px;height:14px}
  .doc-side-copy:hover,.doc-side-copy:focus-visible,.doc-side-more:hover,.doc-side-more:focus-visible{background:#e2eafb;color:#2563eb;outline:none}
  .doc-side-image-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:4px 8px 2px}
  .doc-side-thumb-shell{position:relative;min-width:0;aspect-ratio:1}
  .doc-side-thumb{position:absolute;inset:0;display:block;overflow:hidden;border:1px solid #e6e9ee;border-radius:6px;background:#eef1f5;color:inherit;text-decoration:none;cursor:pointer}
  .doc-side-thumb:hover,.doc-side-thumb:focus-visible{border-color:#9bbcf4;box-shadow:0 0 0 2px rgba(155,188,244,.35);outline:none}
  .doc-side-thumb img{display:block;width:100%;height:100%;object-fit:cover}
  .doc-side-thumb-name{position:absolute;right:0;bottom:0;left:0;overflow:hidden;padding:15px 4px 3px;background:linear-gradient(transparent,rgba(20,23,28,.78));color:#fff;font-size:8.5px;font-weight:500;line-height:1.25;text-overflow:ellipsis;white-space:nowrap;opacity:0}
  .doc-side-thumb-shell:hover .doc-side-thumb-name,.doc-side-thumb-shell:focus-within .doc-side-thumb-name{opacity:1}
  .doc-side-thumb-shell .doc-side-more{position:absolute;top:3px;right:3px;z-index:1;background:rgba(255,255,255,.9);color:#69717d}
  .doc-side-thumb-shell:hover .doc-side-more,.doc-side-thumb-shell:focus-within .doc-side-more{opacity:1}
  .doc-side-thumb.missing{display:grid;place-items:center;cursor:default;background:#f3f4f6;color:#8c929c}
  .doc-side-thumb.missing:hover{border-color:#e6e9ee;box-shadow:none}
  .doc-side-thumb.missing .doc-file-icon{width:24px;height:24px;opacity:.7}
  .doc-side-thumb .doc-side-missing-chip{position:absolute;top:4px;right:4px}
  .s-grp[data-side-group="artifacts"]:not(.collapsed)>.s-t .s-t-meta{display:none}
  @media (hover:none){.doc-side-copy,.doc-side-more,.doc-side-thumb-name{opacity:1}}
  .doc-menu-disabled{color:#b9bdc5}
  .docPickerModal .delModalBox{width:min(500px,calc(100vw - 32px));padding:16px 14px 12px}
  .doc-picker-search{display:flex;align-items:center;gap:8px;margin:4px 0 10px;padding:8px 10px;border:1px solid #dfe3e8;border-radius:9px;background:#f8f9fb;color:#9aa0ab}
  .doc-picker-search input{width:100%;border:0;outline:0;background:transparent;color:var(--fg);font-size:13px}
  .doc-picker-list{max-height:min(420px,55vh);overflow:auto}
  .doc-picker-group{padding:10px 8px 4px;color:#8a8f99;font-size:11px;font-weight:650}
  .doc-picker-option{display:grid;grid-template-columns:62px minmax(0,1fr) auto;gap:8px;align-items:center;width:100%;padding:8px;border:0;border-radius:8px;background:transparent;color:var(--fg);cursor:pointer;text-align:left}
  .doc-picker-option:hover,.doc-picker-option:focus-visible{background:#eef3fb;outline:none}
  .doc-picker-option:disabled{cursor:not-allowed;opacity:.46;background:transparent}
  .doc-picker-id{font:11px ui-monospace,Menlo,monospace;color:#78808c}
  .doc-picker-title{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}
  .doc-picker-status{border-radius:6px;padding:2px 7px;background:#eef4fb;color:#3d7bd0;font-size:10.5px;white-space:nowrap}
  .doc-picker-empty{padding:26px 8px;color:#9aa0ab;text-align:center;font-size:12px}
  .doc-picker-create{width:100%;margin-top:9px;padding:10px 8px;border:0;border-top:1px solid #edf0f3;background:none;color:#2563eb;cursor:pointer;text-align:left;font-size:13px}
  .doc-picker-create:hover{background:#f5f7fb}
  .parent-field{display:flex;align-items:center;justify-content:flex-end;gap:5px;min-width:0}
  .d-parent{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;border:none;background:none;
    color:#2563eb;cursor:pointer;font-size:12px;padding:1px 0;text-align:right}
  .d-parent:hover{text-decoration:underline}
  /* 项目选择器是一个完整的属性操作入口，不能沿用归属需求链接的紧凑文字按钮：
     给文字留出稳定行高和点击区，避免字形/hover 胶囊贴边被裁切。 */
  .d-project-picker{display:inline-block;max-width:100%;box-sizing:border-box;min-height:28px;
    padding:4px 10px;line-height:18px;border-radius:7px;vertical-align:middle}
  .d-project-picker:hover{background:#eef2fb;text-decoration:none}
  .d-project-picker:focus-visible{outline:2px solid #93b4f6;outline-offset:1px}
  .d-parent-menu{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:24px;height:24px;
    border:none;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer;padding:0;line-height:0}
  .d-parent-menu:hover{background:#eef2fb;color:#2563eb}
  .d-parent-menu svg{width:14px;height:14px}
  .detail-field-edit{display:inline-flex;align-items:center;justify-content:center;flex:0 0 24px;width:24px;height:24px;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer;line-height:0}
  .detail-field-edit:hover{background:#eef2fb;color:#2563eb}
  .detail-field-edit svg{width:14px;height:14px}
  .tool-field-btn{display:inline-flex;align-items:center;justify-content:flex-end;border:0;background:transparent;
    color:#9aa0ab;cursor:pointer;padding:0;min-height:24px;gap:7px}
  .tool-field-btn:hover{color:#2563eb}
  .tool-field-btn .chev{display:inline-flex;align-items:center;justify-content:center;color:#9aa0ab;line-height:0}
  .tool-field-btn:hover .chev{color:#2563eb}
  .d-side input.s-in{width:100%;padding:5px 8px;font-size:12px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--fg);font-family:ui-monospace,Menlo,monospace}
  .d-side input.s-in:focus{outline:none;border-color:#93b4f6}
  /* 目录浏览器：选仓库时「选择仓库…」弹出，服务端本机列目录，浏览器拿不到绝对路径所以不能用 webkitdirectory */
  #dbOverlay{position:fixed;inset:0;background:rgba(20,23,28,.35);display:none;z-index:70;align-items:center;justify-content:center}
  #dbOverlay.show{display:flex}
  #dbPanel{width:min(480px,90vw);max-height:70vh;background:#fff;border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.22);display:flex;flex-direction:column;overflow:hidden}
  .db-title{padding:16px 16px 0;font-size:15px;font-weight:650;color:var(--fg)}
  .db-path{display:flex;align-items:center;gap:8px;padding:14px 16px 10px}
  .db-up{border:1px solid var(--line);background:var(--card);border-radius:7px;width:26px;height:26px;flex:0 0 auto;cursor:pointer;color:var(--fg)}
  .db-up:hover{border-color:#93b4f6;color:#2563eb}
  .db-in{flex:1;min-width:0;font-family:ui-monospace,Menlo,monospace;font-size:12px;padding:6px 9px;border:1px solid var(--line);border-radius:7px;background:var(--card);color:var(--fg);outline:none}
  .db-in:focus{border-color:#93b4f6}
  .db-list{flex:1;overflow-y:auto;padding:0 8px;min-height:120px}
  .db-row{display:flex;align-items:center;gap:8px;padding:7px 10px;border-radius:7px;font-size:13px;cursor:pointer}
  .db-row:hover{background:#f2f4f7}
  .db-row .ic{flex:0 0 auto;color:#9aa0ab}
  .db-empty{color:var(--muted);font-size:12px;padding:16px 10px}
  .db-new-row{cursor:default;background:#f6f8fb;margin-bottom:3px}
  .db-new-row:hover{background:#f6f8fb}
  .db-new-in{flex:1;min-width:0;border:1px solid #93b4f6;border-radius:6px;padding:5px 8px;font:inherit;font-size:12px;outline:none;background:#fff}
  .db-new-row button{flex:0 0 auto;border:none;background:none;padding:4px 6px;font-size:11px;color:#6b7280;cursor:pointer}
  .db-new-row .db-new-ok{color:#2563eb;font-weight:600}
  .db-new-row button:hover{background:#e7edf8;border-radius:5px}
  .db-foot{display:flex;align-items:center;gap:8px;padding:10px 16px;border-top:1px solid var(--line)}
  .db-hint{font-size:11px;color:#16a34a}
  .db-hint.error{color:#dc2626}
  .db-foot-spacer{flex:1;min-width:0}
  .db-foot button{font-size:12px;padding:5px 14px}
  .db-new{background:#fff;color:#2563eb}
  .db-new:hover{background:#eef4fe;border-color:#bfd3f7}
  .db-pick{background:#2563eb;border-color:#2563eb;color:#fff}
  .db-pick:hover{background:#1d4ed8}
  /* 任务描述保留标题横线；补充、子任务和进度日志使用无分割线的紧凑区块头。 */
  .d-md h3{display:flex;align-items:center;gap:6px;font-size:15px;margin:28px 0 12px;padding:0;border:0;color:#1f2329}
  .d-md h3::after{content:"";height:1px;min-width:24px;flex:1;background:var(--line);order:2}
  .d-md h3.no-divider::after{display:none}
  .d-md h3 .dur{order:1;margin-left:0}
  .d-md h3 .sub-count,.d-md h3 .sec-meta{order:3;margin-left:0}
  .d-md .d-sec:first-child h3{margin-top:2px}
  /* 二次编辑只由悬停后出现的铅笔入口激活；图标始终占位并 inline 紧跟标题/区块标签。 */
  .text-edit-wrap{position:relative}
  .text-edit-trigger{position:relative;z-index:2;display:inline-flex;align-items:center;justify-content:center;flex:0 0 20px;
    width:20px;height:20px;margin-left:6px;padding:0;border:0;border-radius:5px;background:transparent;color:#9aa0ab;cursor:pointer;
    line-height:0;opacity:0;vertical-align:middle;transition:opacity .12s,color .12s,background .12s}
  .text-edit-wrap:hover .text-edit-trigger,.text-edit-trigger:focus-visible{opacity:1}
  .text-edit-trigger:hover{background:#eef2fb;color:#2563eb}
  .text-edit-trigger:focus-visible{outline:2px solid #93b4f6;outline-offset:1px}
  .text-edit-trigger svg{width:14px;height:14px}
  .text-edit-wrap.editing .text-edit-trigger{opacity:0;pointer-events:none}
  .title-edit-wrap{display:inline-flex;align-items:center;max-width:100%;vertical-align:bottom}
  .title-edit-wrap .d-title-in{field-sizing:content;width:auto;min-width:2ch;max-width:calc(100% - 26px)}
  .title-edit-wrap .d-title-in[readonly]{padding-left:0;padding-right:0;border-width:0}
  .title-edit-wrap.editing{display:flex;width:100%;max-width:none}
  .title-edit-wrap.editing .d-title-in{field-sizing:fixed;flex:1 1 auto;width:100%;max-width:none}
  .title-edit-wrap.editing .text-edit-trigger{display:none}
  .description-edit-wrap>h3 .text-edit-trigger{order:1}
  /* 图标 hover 预告将被编辑的完整区域：标题覆盖整条标题栏，任务描述恢复旧版整块浅蓝底。
     用同色 box-shadow 外扩，不增加 padding，避免阅读态内容发生位移。 */
  .d-title:has(.title-edit-wrap .text-edit-trigger:not(:disabled):hover),
  .description-edit-wrap:has(>h3 .text-edit-trigger:not(:disabled):hover){
    background:#edf3ff;border-radius:7px;box-shadow:0 0 0 6px #edf3ff}
  /* 新增补充和添加子任务都只高亮实际按钮，避免容器与外扩阴影放大命中反馈。 */
  .d-title-in{width:100%;box-sizing:border-box;font-family:inherit;font-size:20px;font-weight:600;line-height:1.4;padding:4px 8px;border:1px solid #93b4f6;border-radius:8px;color:var(--fg);outline:none}
  .existing-text{background:transparent;border-color:transparent;transition:border-color .12s,background .12s,box-shadow .12s}
  .existing-text[readonly]{cursor:default}
  .existing-text:not([readonly]){background:var(--bg);border-color:#5f8fdc;box-shadow:0 0 0 3px rgba(37,99,235,.11)}
  .text-edit-field{position:relative;min-width:0}
  .text-edit-boxhint,.text-input-hint{color:#8a8f99;font-family:inherit;font-size:11px;font-weight:400;line-height:1.4;text-align:left;pointer-events:none;white-space:nowrap}
  .text-input-hint{margin:6px 0 0}
  .text-edit-boxhint{display:none;position:absolute;left:2px;top:calc(100% + 4px);margin:0}
  .text-edit-wrap.editing .text-edit-boxhint{display:block}
  .text-edit-msg{display:none;margin:0 0 6px;padding:7px 9px;border-radius:7px;background:#fff5f5;color:#b42318;font-size:12px;line-height:1.45}
  .text-edit-msg.show{display:block}.text-edit-msg.conflict{border:1px solid #ead6a4;background:#fff9e9;color:#66542c}
  /* 「文件上传中」是进行中的过程提示，不是错误：走中性底色，别套用红色报错皮肤 */
  .text-edit-msg.pending{background:#eef2fb;color:#4b5565}
  .text-edit-msg button{border:0;background:none;color:#1d4ed8;cursor:pointer;padding:0 3px;font-weight:600}
  .title-edit-wrap .text-edit-msg{position:absolute;left:0;right:26px;bottom:calc(100% + 6px);z-index:3}
  .title-edit-wrap .text-edit-msg.micro{top:100%;right:auto;bottom:auto;margin:2px 0 0;padding:0;background:none;color:#b42318;white-space:nowrap}
  .text-edit-diff{display:none;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px}.text-edit-diff.show{display:grid}
  .text-edit-diff pre{white-space:pre-wrap;margin:0;padding:6px;background:var(--surface);border:1px solid var(--line);border-radius:6px;font:11px/1.45 ui-monospace,Menlo,monospace}
  .sec-ta.existing-text{min-height:72px;padding:8px 30px 8px 10px;border-color:transparent;background:transparent}
  .sec-ta.existing-text:not([readonly]){border-color:#5f8fdc;background:var(--bg)}
  .existing-text-render{box-sizing:border-box;min-height:0;padding:0;border:0;border-radius:8px;
    transition:background .12s,box-shadow .12s}
  .description-edit-wrap:not(.editing) .sec-ta.existing-text{display:none}
  .description-edit-wrap:not(.editing) .text-edit-field>.ta-wrap{display:none}
  .description-edit-wrap.editing .existing-text-render{display:none}
  .description-edit-wrap.editing .text-edit-field{margin-bottom:24px}
  .tl-b .text-edit-trigger{position:absolute;right:4px;top:4px;margin:0}
  .tl-b .text-edit-field{padding-right:30px}
  /* 归档是只读终态：保留编辑入口的位置，让用户看得出功能被锁定，但统一置灰且不响应。 */
  #detail .detail-readonly .text-edit-trigger:disabled{opacity:.38;color:#c4c7ce;cursor:not-allowed}
  #detail .detail-readonly .supp-add-btn:disabled,
  #detail .detail-readonly .sub-add-btn:disabled,
  #detail .detail-readonly .sub-more:disabled,
  #detail .detail-readonly .d-parent-menu:disabled,
  #detail .detail-readonly .prio:disabled,
  #detail .detail-readonly .stpill:disabled,
  #detail .detail-readonly .tool-field-btn:disabled{opacity:.42;color:#b8bdc6;cursor:not-allowed;pointer-events:auto}
  #detail .detail-readonly .supp-empty .supp-add-btn:disabled{opacity:.42;pointer-events:auto}
  #detail .detail-readonly .supp-add-btn:disabled:hover,
  #detail .detail-readonly .sub-add-btn:disabled:hover,
  #detail .detail-readonly .sub-more:disabled:hover,
  #detail .detail-readonly .d-parent-menu:disabled:hover,
  #detail .detail-readonly .tool-field-btn:disabled:hover{background:none;color:#b8bdc6}
  .sec-ta{width:100%;min-height:110px;box-sizing:border-box;padding:10px 34px 10px 12px;border:1px solid #93b4f6;border-radius:8px;font:13px/1.6 ui-monospace,Menlo,monospace;color:var(--fg);resize:none;overflow-y:hidden;outline:none}
  .md-img{display:block;max-width:100%;max-height:300px;border:1px solid var(--line);border-radius:8px;margin:4px 0;cursor:zoom-in;background:#fff}
  /* 图片是块级元素、外层链接默认却是行内元素时，Chromium 会把链接的点击盒扩到整行。
     用 fit-content 块盒贴住图片本身；图片独占一段时禁用原生文本选择，避免双击相邻空白
     把整张图片当成替换元素高亮。时间线缩略图的高优先级规则仍按网格占满单元格。 */
  .d-md a.md-imga:has(>.md-img){display:block;width:fit-content;max-width:100%}
  .d-md p:has(>a.md-imga:only-child){-webkit-user-select:none;user-select:none}
  /* 进度日志里的图片只承担快速扫视作用：统一收成五列缩略图，点击仍走原有图片预览。
     pins note 产出的图片既可能是独立段落（input-image），也可能是列表（output-image），
     两种 Markdown 形态分别组网格，避免为了展示再改任务存储格式。 */
  .tl-b:has(>p>a.md-imga:only-child),
  .tl-role-body:has(>p>a.md-imga:only-child){display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
  .tl-b:has(>p>a.md-imga:only-child)>:not(p:has(>a.md-imga:only-child)),
  .tl-role-body:has(>p>a.md-imga:only-child)>:not(p:has(>a.md-imga:only-child)){grid-column:1/-1}
  /* 缩略图网格里行距由 grid gap 表达，空行占位再插一整行会多出约 30px 死白 */
  .tl-b:has(>p>a.md-imga:only-child)>p.md-blank,
  .tl-role-body:has(>p>a.md-imga:only-child)>p.md-blank{display:none}
  .tl-b p:has(>a.md-imga:only-child),
  .tl-role-body p:has(>a.md-imga:only-child){min-width:0;aspect-ratio:1;margin:0}
  .tl-b ul:has(>li>a.md-imga:only-child),
  .tl-role-body ul:has(>li>a.md-imga:only-child){display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;padding:0;list-style:none}
  .tl-b ul:has(>li>a.md-imga:only-child)>li,
  .tl-role-body ul:has(>li>a.md-imga:only-child)>li{min-width:0;aspect-ratio:1;margin:0}
  .tl-b a.md-imga:has(>.md-img),
  .tl-role-body a.md-imga:has(>.md-img){display:block;width:100%;height:100%;border-radius:8px;background:#fff}
  .tl-b .md-img,.tl-role-body .md-img{width:100%;height:100%;max-height:none;box-sizing:border-box;margin:0;object-fit:cover}
  /* 图片加载失败的降级胶囊（imgMiss）：低对比度、文件名等宽字体，不抢正文 */
  .md-img-missing{display:inline-block;padding:1px 8px;border:1px dashed var(--line);border-radius:6px;color:#9aa0ab;font:12px/1.8 ui-monospace,Menlo,monospace;background:var(--bg,#fafafa)}
  .sec-btns{display:flex;align-items:center;gap:8px;margin:8px 0 4px}
  .sec-btns button{font-size:12px;padding:4px 14px}
  .sec-btns .pri{background:#2563eb;border-color:#2563eb;color:#fff}
  .sec-btns .pri:hover{background:#1d4ed8}
  .sec-btns .text-input-hint{margin:0 0 0 4px}
  /* 主按钮保留单键角标；长文本的完成/换行规则放在输入框外或新建操作行，placeholder 只说明编辑能力。 */
  button .bk{opacity:.65;font-size:11px}
  .tl-list{position:relative;margin-top:8px}
  .tl{position:relative;padding:0 0 20px 22px;border-left:2px solid #e6e8ec}
  .tl:last-child{padding-bottom:2px;border-left-color:transparent}
  .tl::before{content:"";position:absolute;left:-6px;top:3px;width:10px;height:10px;border-radius:50%;background:#fff;border:2px solid #c2c6cd;box-sizing:border-box}
  .tl.d-done::before{border-color:#15803d;background:#15803d}
  .tl.d-start::before{border-color:#3b82f6;background:#3b82f6}
  .tl.d-archived::before{border-color:#8a8f99;background:#8a8f99}
  .tl.d-doing::before{border-color:#e8930c;background:#e8930c}
  .tl.d-backlog::before{border-color:#2f7fe0;background:#2f7fe0}
  .tl.d-idea::before{border-color:#7d6ee0;background:#7d6ee0}
  .tl-h{display:flex;align-items:center;gap:8px;margin-bottom:4px}
  .tl-ts{font-size:12px;color:#8a8f99;font-variant-numeric:tabular-nums}
  .tl-tool{font-size:11px;color:#0f766e;background:#e6f4f1;border-radius:5px;padding:1px 7px}
  .tl-status{color:#3f434a;font-size:13px}
  .tl-b{color:#3f434a;white-space:pre-wrap;word-break:break-word;line-height:1.55}
  .tl-b>:first-child,.tl-role-body>:first-child{margin-top:0}
  .tl-b>:last-child,.tl-role-body>:last-child{margin-bottom:0}
  /* 「用户输入/处理」两段角色标签：图标+12px 灰色小标签做区分，正文字号/颜色不变 */
  .tl-role{display:flex;align-items:center;gap:5px;font-size:12px;color:#9aa0ab;line-height:1}
  .tl-role+.tl-role{margin-top:12px}
  .tl-role .ic{width:13px;height:13px;flex:0 0 auto}
  .tl-role-body{margin:4px 0 0 18px;color:#3f434a;white-space:pre-wrap;word-break:break-word;line-height:1.55}
  .tl-del{position:absolute;right:4px;top:2px;display:flex;border:none;background:none;color:#b8bcc4;cursor:pointer;padding:3px;border-radius:5px;opacity:0}
  .tl:hover .tl-del{opacity:1}
  .tl-del:hover{color:#dc2626;background:#fdeaea}
  /* 只圆右边两角：左边是竖线所在的边，若也一起圆角会把竖线在每条的上下缘切出
     弧形断口，多条叠起来看着就像被截断——圆角只用来给 hover 背景的右侧收个边。 */
  .tl.tl-supp{border-radius:0 7px 7px 0;padding-top:4px;padding-right:26px;margin-top:-4px;transition:background .12s}
  .tl.tl-supp:hover{background:#f5f6f8}
  /* 补充条目不是「连向下一条」的流程线，是单条内容自己的包裹线——哪怕只有一条
     （此时是 :last-child）也要显示，不能被下面通用的 last-child 透明规则吃掉。 */
  .tl.tl-supp:last-child{border-left-color:#e6e8ec}
  .supp-add{margin-top:10px;padding-top:10px;border-top:.5px solid #ececef}
  .supp-add-btn{display:inline-flex;align-items:center;gap:4px;border:1px solid #dfe1e6;background:#fff;color:#5a5f68;border-radius:999px;padding:3px 10px;font-size:12px;cursor:pointer}
  .supp-add-btn:hover{background:#f8f9fb;border-color:#c7cbd3}
  .supp-add-btn svg{width:10px;height:10px}
  /* 已有内容时的常驻新增按钮：不再是独立胶囊控件，淡化成列表末尾的一条操作提示，
     平时几乎隐形，悬停才出现浅底+加深文字，不跟上面的补充正文抢视觉。 */
  .supp-add .supp-add-btn{border:none;background:none;color:#b6bac1;border-radius:6px;padding:4px 8px}
  .supp-add .supp-add-btn:hover{background:#edf3ff;color:#2563eb}
  /* 自适应长高（JS 按 scrollHeight 撑高，见 autoGrowTa），到上限就交给内部滚动条；
     manual resize 关掉——高度已经交给自动撑高 + 展开弹层两条路径接管 */
  .supp-ta{width:100%;box-sizing:border-box;border:1px solid #e0e2e7;border-radius:6px;padding:8px 30px 8px 10px;font-size:13px;line-height:1.6;font-family:inherit;resize:none;overflow-y:hidden}
  .supp-ta:focus{outline:none;border-color:#93b4d9}
  /* .ta-wrap/.ta-expand 是通用的「自适应长高文本框 + 展开按钮」外壳，供补充/段落编辑共用 */
  .ta-wrap{position:relative}
  /* 超过自动撑高上限才出现，点开在近全屏弹层里编辑长内容，见 openTaExpand */
  /* 常驻显示：全屏弹层带 markdown 预览后，短内容也需要这个入口，不再按内容高度控制显隐 */
  .ta-expand{display:inline-flex;position:absolute;top:6px;right:6px;border:none;background:#fff;color:#9aa0ab;cursor:pointer;padding:3px;border-radius:5px;line-height:0}
  .ta-expand:hover{background:#f0f1f3;color:#5a5f68}
  .ta-expand svg{width:12px;height:12px}
  #taxOverlay{position:fixed;inset:0;background:rgba(20,23,28,.45);display:none;align-items:center;justify-content:center;z-index:80}
  #taxOverlay.show{display:flex}
  #taxPanel{width:min(960px,94vw);height:min(620px,80vh);background:#fff;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.28);display:flex;flex-direction:column;overflow:hidden;transition:width .15s,height .15s,border-radius .15s}
  /* 全屏态覆盖整个视口；普通长文本编辑器仍可选择是否保留尺寸切换。 */
  #taxPanel.max{width:100vw;height:100vh;border-radius:0}
  /* 三栏 grid：标题栏左、模式切换居中（与下方分屏的视觉中轴天然对齐）、
     动作区右——比 flex + margin-left:auto 更直接，模式切换宽度变化时也不会
     偏移中心 */
  .tax-head{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line);font-size:13px;font-weight:600;color:var(--fg)}
  .tax-head>span{justify-self:start}
  /* 最大化/关闭紧邻放在右侧动作区：纯图标（无文字标签，靠 title 悬浮提示保发现性，
     延续"按需显示、减少常驻提示"的一贯思路）；两者中间一条竖线隔开留呼吸感——
     最大化可逆、关闭有代价（未保存内容会触发确认弹层），视觉上先分个组降低误触 */
  .tax-actions{justify-self:end;display:flex;align-items:center;gap:8px}
  .tax-div{width:1px;height:16px;background:var(--line)}
  .tax-actions .tax-max[hidden],.tax-actions .tax-div[hidden]{display:none}
  /* 两个按钮显式声明各自的 hover/focus，不再依赖全局 button:hover 兜底——
     关闭按钮之前会被浏览器默认 focus 高亮（点击后残留 :focus 环）叠加出一块
     发黑的背景，跟文字色叠一起看不清×，这里连 outline 一起清掉 */
  /* 固定 28x28 方形盒子 + flex 居中：之前关闭按钮是纯文字 "✕"，line-height:0 一收缩
     内容盒就变成扁扁的一条，hover 背景跟着糊成小椭圆；最大化用的是显式 16x16 的
     svg 撑出方形盒子所以没这问题。统一成固定尺寸后两者的 hover 形状/大小才一致。 */
  /* padding:0 必须显式写：全局 button 带左右 10px padding，28px 盒子的内容区只剩
     8px，svg 会被 flex-shrink 压扁成 8px 宽（文字 ✕ 是匿名行内盒能溢出居中所以
     看不出来，唯独图标中招） */
  .tax-close,.tax-max{border:none;background:none;padding:0;color:var(--muted);cursor:pointer;font-size:16px;width:28px;height:28px;display:flex;align-items:center;justify-content:center;border-radius:6px;outline:none}
  .tax-max svg{flex:0 0 auto}
  .tax-close:hover,.tax-max:hover{color:var(--fg);background:#f0f1f3}
  .tax-close:focus,.tax-max:focus,.tax-close:active,.tax-max:active{outline:none;box-shadow:none}
  .tax-max svg{width:19px;height:19px;display:block}
  /* 编辑/分屏/预览三态：tax-body 按模式类控制两栏显隐，
     分屏 50/50、中间 hairline、两侧独立滚动；源码栏用等宽字体贴合"写 markdown 源码"语义 */
  .tax-body{flex:1;min-height:0;display:flex}
  .tax-ta{flex:1;min-width:0;box-sizing:border-box;border:none;padding:14px 16px;font:12.5px/1.7 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--fg);resize:none;outline:none}
  .tax-mode{justify-self:center;display:flex;gap:2px;background:#f0f1f3;border-radius:7px;padding:2px}
  .tax-mode button{border:none;background:none;font-size:12px;color:#6b7280;padding:3px 10px;border-radius:5px;cursor:pointer;font-weight:400}
  .tax-mode button.on{background:#fff;color:var(--fg);box-shadow:0 1px 2px rgba(0,0,0,.08);font-weight:500}
  .tax-prev{flex:1;min-width:0;overflow:auto;box-sizing:border-box;padding:14px 16px;display:none;font-size:13px;line-height:1.7}
  .tax-body.m-split .tax-prev{display:block;border-left:1px solid var(--line)}
  .tax-body.m-prev .tax-prev{display:block}
  /* 顶层块都带 data-line：hover 提示可点；active 是「当前光标/点击所在行」的持久高亮，
     两侧点击互相同步，见 openTaExpand 里的 curLine/applyActive */
  .tax-prev [data-line]{cursor:pointer;border-radius:4px;transition:background .1s}
  .tax-prev [data-line]:not(.active):hover{background:#f6f7f9}
  .tax-prev [data-line].active{background:#eaf1ff}
  .tax-body.m-prev .tax-ta{display:none}
  .tax-foot{display:flex;align-items:center;gap:8px;padding:10px 16px;border-top:1px solid var(--line)}
  .tax-foot[hidden]{display:none}
  .tax-foot button{font-size:12px;padding:4px 14px}
  .tax-foot .pri{background:#2563eb;border-color:#2563eb;color:#fff}
  .tax-foot .pri:hover{background:#1d4ed8}
  .tax-foot .text-input-hint{margin-left:4px}
  /* inline-grid + 两个子元素叠同一格：悬停响应区域跟着「文字/按钮取更大者」的
     实际尺寸走，而不是整行铺满——避免空白区域也误触发悬停态（用户反馈）。
     两者都留在正常流里参与格子测尺寸，不用 position:absolute 那套（那样父容器
     会因为子元素脱离文档流而塌陷成 0 大小，量不出内容的真实宽高）。 */
  .supp-empty{position:relative;margin-top:10px;display:inline-grid;cursor:pointer}
  .supp-empty-txt,.supp-empty .supp-add-btn{grid-area:1/1}
  .supp-empty-txt{display:flex;align-items:center;color:#b6bac1;font-size:13px;white-space:nowrap;transition:opacity .12s;pointer-events:none}
  .supp-empty:hover .supp-empty-txt{opacity:0}
  /* 空状态浮现的按钮同样去掉胶囊样式，和有内容时的常驻按钮保持一致的淡化风格 */
  .supp-empty .supp-add-btn{opacity:0;transition:opacity .12s;pointer-events:none;white-space:nowrap;
    border:none;background:none;color:#b6bac1;border-radius:6px;padding:4px 8px}
  .supp-empty:hover .supp-add-btn{opacity:1;pointer-events:auto}
  .supp-empty .supp-add-btn:hover{background:#edf3ff;color:#2563eb}
  /* 详情页「子任务」合成区块：每个 seq 由后端整理成一个阶段；只要已有任务就
     显示“阶段 N”，状态和并行关系由任务行与容器结构自然表达。 */
  .sub-count,.sec-meta{font-size:11px;color:var(--muted);font-weight:400;margin-left:8px;white-space:nowrap}
  .sub-stage{margin-top:16px}
  .sub-stage:first-child{margin-top:0}
  .sub-stage-head{display:flex;align-items:center;gap:7px;min-height:24px;margin-bottom:7px}
  .sub-stage-title{font-size:13px;font-weight:650;color:var(--fg)}
  .sub-status{display:inline-flex;align-items:center;justify-content:center;
    min-height:22px;padding:2px 7px;border-radius:6px;font-size:11px;font-weight:600;white-space:nowrap}
  .sub-group{border:1px solid var(--line);border-radius:9px;overflow:hidden;background:#fff}
  .sub-row{display:flex;align-items:center;gap:0;min-height:42px;padding:8px 12px;font-size:13px;
    cursor:pointer;border-bottom:1px solid var(--line)}
  .sub-row:last-child{border-bottom:none}
  .sub-row:hover{background:#f6f7f9}
  .sub-row.completed:hover,.sub-row.completed:focus-within{opacity:1}
  .sub-title{color:var(--fg);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 1 auto;min-width:0}
  .sub-meta{display:flex;align-items:center;gap:10px;margin-left:auto;padding-left:12px;white-space:nowrap}
  /* 行尾管理按钮固定占位但默认透明，悬停/键盘聚焦时才显示，避免状态和时间
     在按钮出现时左右跳动。按钮使用全局下拉，菜单不会被 sub-group 的裁切截断。 */
  .sub-more{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;
    flex:0 0 28px;padding:0;margin-left:-2px;border:none;border-radius:6px;background:transparent;color:#747b85;
    opacity:0;pointer-events:none;cursor:pointer;transition:opacity .12s,background .12s,color .12s}
  .sub-row:hover .sub-more,.sub-row:focus-within .sub-more{opacity:1;pointer-events:auto}
  .sub-more:hover,.sub-more:focus-visible{background:#e8ebef;color:#343a43;outline:none}
  .sub-more svg{width:20px;height:20px;flex:none}
  .sub-action-opt{display:inline-flex;align-items:center;gap:8px}
  .sub-action-opt.danger{color:#c0392b}
  .sub-action-opt svg{width:13px;height:13px}
  .sub-status.todo{background:#fdfdfd;color:#555}
  .sub-stage.current .sub-status.todo,.sub-stage.doing .sub-status.todo{background:#e6effd;color:#2f7fe0}
  .sub-status.doing{background:#fde2ad;color:#875506}
  .sub-status.done{background:#dff3dc;color:#60985c}
  .sub-time{color:#1857a5;font-size:11px;font-weight:500;white-space:nowrap}
  .sub-stage.completed .sub-stage-title,.sub-stage.future .sub-stage-title{color:#929292}
  .sub-row.completed{opacity:.62}
  .sub-row.completed .sub-time{color:#929292}
  .sub-stage.future .sub-group{opacity:.56}
  .sub-stage.future .sub-title{color:#8f8f8f}
  .sub-add{margin-top:10px}
  .sub-add .sub-add-btn{display:inline-flex;align-items:center;gap:4px;border:none;background:none;color:#b6bac1;border-radius:6px;padding:4px 8px;font-size:12px;cursor:pointer}
  .sub-add .sub-add-btn:hover{background:#edf3ff;color:#2563eb}
  .sub-add .sub-add-btn svg{width:10px;height:10px}
  /* 上一条任务行已经带 1px 下边框，这里不再叠加 border-top。 */
  .sub-stage-add{margin-top:0;padding:6px 8px}
  .sub-add-tw .sub-add-title{width:100%;box-sizing:border-box;border:1px solid var(--line);border-radius:6px;padding:5px 8px;font:inherit;font-size:13px;background:#fff;color:var(--fg);outline:none}
  .sub-add-tw .sub-add-title:focus{border-color:#93b4f6}
  /* 自适应长高（同 .supp-ta/.af-desc，见 autoGrowTa/openTaExpand），manual resize 关掉 */
  .sub-add-desc{width:100%;box-sizing:border-box;border:none;outline:none;resize:none;overflow-y:hidden;min-height:44px;background:#f6f7f9;border-radius:8px;padding:7px 28px 7px 9px;font:inherit;font-size:12px;color:var(--fg)}
  /* 任务描述、新建卡片描述、补充、子任务描述及其全屏编辑统一使用界面正文
     字体；Markdown 语法仍靠高亮/预览区分，不再在不同入口间切换等宽字体和字号。 */
  .sec-ta,.supp-ta,.sub-add-desc,.add-form .af-desc,.tax-ta{font-family:inherit;font-size:13px;line-height:1.6;font-weight:400}
  .sub-add .ta-wrap{margin-top:6px}
  .sub-add .ta-expand{background:#f6f7f9}
  .sub-add .ta-expand:hover{background:#e8eaee}
  .sub-add-pills{display:flex;gap:6px;margin:6px 0}
  .d-md p{margin:6px 0;color:#3f434a;white-space:pre-wrap;word-break:break-word}
  /* 源码里的一个空行 = 阅读态一枚空行占位：14px 加上下两侧各 6px 的段落外边距，
     刚好约等于一行正文的行距，让编辑区的空行数和阅读态的留白一一对应 */
  .d-md p.md-blank{margin:0;height:14px}
  .d-md ul{margin:6px 0;padding-left:20px;color:#3f434a}
  .d-md ul.chk{list-style:none;padding-left:0}
  .d-md ul.chk li{display:flex;gap:8px;margin:7px 0;align-items:flex-start}
  .d-md ul.chk li .box{flex:0 0 16px;margin-top:1px;line-height:0}
  .d-md ul.chk li .box svg{width:16px;height:16px;display:block}
  .d-md ul.chk li.done{color:var(--muted);text-decoration:line-through}
  .d-md a{color:#2563eb;word-break:break-all}
  .d-md a.md-doc{display:inline-flex;align-items:center;gap:5px;margin:-1px 0;padding:1px 6px;border-radius:6px;background:#f7faff;box-shadow:inset 0 0 0 1px #d8e4fb;color:#2459a9;font-weight:550;line-height:1.35;text-decoration:none;vertical-align:middle;word-break:break-word}
  .d-md a.md-doc+a.md-doc{margin-left:5px}
  /* 本地文件路径胶囊：不是可导航链接，等宽字体 + 虚线下划线表示“可复制的路径”。 */
  .md-file{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.92em;color:#2459a9;border-bottom:1px dashed #b7c7e8;cursor:copy;word-break:break-all}
  .md-file:hover{background:#f0f4ff;border-bottom-style:solid}
  .existing-text-render>p:has(>a.md-doc:only-child){display:inline-block}
  .existing-text-render>p:has(>a.md-doc:only-child)+p:has(>a.md-doc:only-child){margin-left:5px}
  .d-md a.md-doc .doc-file-icon{flex:0 0 16px;width:16px;height:16px}
  .d-md a.md-doc:hover{background:#eef5ff;box-shadow:inset 0 0 0 1px #9bbcf4;color:#17468d}
  /* 关联文档按真实存储来源分组：来源信息只在组头出现一次，文件行铺满可用宽度形成
     稳定的右边缘；行本身不再叠列表符号、胶囊边框和重复的来源后缀。 */
  .doc-link-group+.doc-link-group{margin-top:24px}
  .doc-link-group-head{display:flex;align-items:baseline;gap:8px;color:#6f7783;font-size:12px;line-height:20px}
  .doc-link-group-title{color:#586170;font-size:13px;font-weight:650}
  .doc-link-group-note{color:#b4b8bf}
  .doc-link-list{display:flex;flex-direction:column;margin-top:7px}
  .doc-link-row{display:flex;align-items:center;gap:10px;min-height:36px;margin:0 -8px;padding:3px 4px 3px 8px;
    border-radius:6px;color:#2459a9;font-size:13px;font-weight:600}
  .doc-link-row:hover{background:#f3f6fb;color:#17468d}
  .doc-link-open{display:flex;align-items:center;gap:10px;min-width:0;flex:1 1 0;color:inherit;text-decoration:none}
  .doc-link-name{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .doc-reveal{display:flex;align-items:center;gap:4px;min-width:0;max-width:55%;margin-left:auto;padding:5px 4px 5px 14px;
    border:none;border-radius:6px;background:transparent;color:#b4b8bf;font:inherit;font-size:12px;font-weight:450;line-height:18px;cursor:pointer;
    transition:color .12s,background .12s}
  .doc-link-path{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .doc-reveal-icon{display:grid;place-items:center;flex:0 0 14px;width:14px;height:14px;opacity:0;transform:translateX(-2px);transition:opacity .12s,transform .12s}
  .doc-link-row:hover .doc-reveal,.doc-reveal:focus-visible{color:#2868ce}
  .doc-link-row:hover .doc-reveal-icon,.doc-reveal:focus-visible .doc-reveal-icon{opacity:1;transform:none}
  .doc-reveal:hover,.doc-reveal:focus-visible{background:#eaf0fb;outline:none}
  .doc-reveal:disabled{cursor:wait;opacity:.55}
  .doc-reveal svg{width:13px;height:13px}
  @media (hover:none){.doc-reveal-icon{opacity:1;transform:none}}
  .doc-file-icon{display:inline-block;flex:0 0 18px;width:18px;height:18px;background:center/18px 18px no-repeat}
  .doc-file-icon-md{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none'%3E%3Cpath d='M4 1.75h7.2L16 6.55v11.7H4z' fill='%23FFF7D6' stroke='%23D79B1D' stroke-width='1.35' stroke-linejoin='round'/%3E%3Cpath d='M11.2 1.75v4.8H16M7 10h6M7 13h6M7 16h4' stroke='%23C68C12' stroke-width='1.25' stroke-linecap='round'/%3E%3C/svg%3E")}
  .doc-file-icon-csv{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 22 22' fill='none'%3E%3Crect x='1.75' y='2.75' width='18.5' height='16.5' rx='2' fill='%23E8F5ED' stroke='%23217346' stroke-width='1.5'/%3E%3Cpath d='M2.75 7.25h16.5' stroke='%23217346' stroke-width='1.5'/%3E%3Cpath d='M7.75 7.25v11M13.75 7.25v11M2.75 12.5h16.5' stroke='%234FA873' stroke-width='1.25'/%3E%3Cpath d='M3.75 4.75h14.5' stroke='%23217346' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E")}
  .doc-file-icon-html{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 22 22' fill='none'%3E%3Crect x='2.75' y='2.25' width='16.5' height='17.5' rx='2' fill='%23FDEDE7' stroke='%23D9542B' stroke-width='1.5'/%3E%3Cpath d='M8.6 9.2 6.3 11.5l2.3 2.3M13.4 9.2l2.3 2.3-2.3 2.3' stroke='%23D9542B' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E")}
  .doc-file-icon-image{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none'%3E%3Crect x='2.25' y='3.25' width='15.5' height='13.5' rx='2' stroke='%236B7280' stroke-width='1.5'/%3E%3Ccircle cx='6.5' cy='7.5' r='1.25' fill='%236B7280'/%3E%3Cpath d='m4.25 14 3.5-3.5 2.5 2.1 2.3-2.55 3.2 3.95' stroke='%236B7280' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E")}
  .doc-file-icon-other{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none'%3E%3Cpath d='M4 1.75h7.2L16 6.55v11.7H4z' fill='%23F3F4F6' stroke='%2378808C' stroke-width='1.35' stroke-linejoin='round'/%3E%3Cpath d='M11.2 1.75v4.8H16M7 11h6M7 14h4' stroke='%2378808C' stroke-width='1.25' stroke-linecap='round'/%3E%3C/svg%3E")}
  .doc-links-fallback{margin-top:12px}
  /* 基本 markdown 语法元素：md-code/strong/em/del 由 mdLink 产出，时间线里也会出现，
     所以 md-code 不挂 .d-md 前缀；块级元素只出自 mdBlock，天然只在 .d-md 容器内 */
  .md-code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.88em;background:#f0f1f3;border-radius:4px;padding:1px 5px;word-break:break-all}
  .d-md pre.md-pre{margin:8px 0;padding:10px 12px;background:#f6f7f9;border:1px solid var(--line);border-radius:8px;overflow-x:auto}
  .d-md pre.md-pre code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;line-height:1.55;color:#3f434a;white-space:pre}
  .d-md .md-tok-comment{color:#4f7f36;font-style:italic}
  /* 结构图引线与标签整行着色时不倾斜：等宽图靠列对齐，斜体会让标签与引线错位 */
  .d-md pre.md-pre .md-tok-comment{font-style:normal}
  .d-md .md-tok-variable{color:#9b3fa6}
  .d-md .md-tok-key{color:#087b9b}
  .d-md .md-tok-value,.d-md .md-tok-string{color:#9a6500}
  .d-md .md-tok-keyword{color:#6554c0;font-weight:550}
  .d-md .md-tok-number,.d-md .md-tok-literal{color:#0f766e}
  .d-md .md-tok-punctuation{color:#7a8492}
  .d-md .md-mermaid{--md-mermaid-bg:#fbfcfe;margin:8px 0;padding:14px;background:#fff;border:1px solid var(--line);border-radius:8px;overflow:auto}
  .d-md .md-mermaid-stage{display:flex;justify-content:center;min-width:min-content}
  .d-md .md-mermaid-stage svg{display:block;max-width:100%;height:auto}
  .doc-content .md-mermaid-stage[data-expandable="true"]{border-radius:6px;cursor:zoom-in;outline:none;touch-action:none;user-select:none}
  .doc-content .md-mermaid-stage[data-expandable="true"]:focus-visible{box-shadow:0 0 0 3px rgba(47,111,228,.22)}
  .d-md .md-mermaid-stage text,.d-md .md-mermaid-stage tspan,.d-md .md-mermaid-stage foreignObject,.d-md .md-mermaid-stage foreignObject *,
  .diagram-zoom-stage text,.diagram-zoom-stage tspan,.diagram-zoom-stage foreignObject,.diagram-zoom-stage foreignObject *{
    cursor:text;user-select:text;-webkit-user-select:text}
  .d-md .md-mermaid-stage .edgeLabel,.d-md .md-mermaid-stage .edgeLabel p,.d-md .md-mermaid-stage .edgeLabel span{background-color:transparent!important}
  .d-md .md-mermaid-stage .labelBkg{background-color:var(--md-mermaid-bg)!important;fill:var(--md-mermaid-bg)!important}
  .d-md .md-mermaid-loading{color:var(--muted);font-size:12px;text-align:center}
  .d-md .md-mermaid-error{margin-bottom:8px;padding:7px 9px;border-radius:6px;background:#fff1f0;color:#b42318;font-size:12px;text-align:left}
  .d-md .md-mermaid[data-state="done"]{background:var(--md-mermaid-bg)}
  .d-md blockquote.md-quote{margin:8px 0;padding:2px 12px;border-left:3px solid #d6dae1;color:#6b7280;word-break:break-word}
  .d-md hr.md-hr{border:none;border-top:1px solid var(--line);margin:12px 0}
  .d-md .md-table-wrap{width:fit-content;max-width:100%;margin:8px 0;border:1px solid var(--line);border-radius:8px;overflow-x:auto}
  .d-md table.md-table{width:auto;min-width:0;border-collapse:collapse;color:#3f434a;font-size:13px;line-height:1.55}
  .d-md table.md-table th,.d-md table.md-table td{min-width:0;padding:8px 10px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);text-align:left;vertical-align:top;word-break:break-word}
  .d-md table.md-table th{background:#f6f7f9;color:var(--fg);font-weight:650}
  .d-md table.md-table th:last-child,.d-md table.md-table td:last-child{border-right:none}
  .d-md table.md-table tbody tr:last-child td{border-bottom:none}
  .d-md table.md-table .md-ta-center{text-align:center}
  .d-md table.md-table .md-ta-right{text-align:right}
  .d-md ol{margin:6px 0;padding-left:22px;color:#3f434a}
  .d-md ul ul,.d-md ul ol,.d-md ol ul,.d-md ol ol{margin:2px 0}
  .d-md strong{font-weight:650}
  .d-md del{color:var(--muted)}
  .d-md h4.md-h,.d-md h5.md-h,.d-md h6.md-h{margin:12px 0 4px;color:var(--fg)}
  .d-md h4.md-h{font-size:14px}
  .d-md h5.md-h{font-size:13px}
  .d-md h6.md-h{font-size:12.5px;color:#6b7280}
  .d-empty{color:var(--muted);font-size:13px}
  .tl-empty{color:var(--muted);font-size:13px}
  /* Markdown 文档阅读页：仍使用看板自己的安全 mdBlock 渲染器，但恢复文档原始
     h1-h6 层级，并给正文一个稳定阅读宽度。Markdown 原文继续按 text/plain 提供；
     HTML 文档由受控路由配合严格 CSP sandbox 直接渲染。 */
  #docOverlay{position:fixed;inset:0;z-index:95;display:none;flex-direction:column;background:#fff;color:var(--fg)}
  #docOverlay.show{display:flex}
  .doc-head{height:56px;box-sizing:border-box;display:flex;align-items:center;gap:10px;padding:0 20px;border-bottom:1px solid var(--line);background:#fff}
  .doc-breadcrumb{display:flex;align-items:center;gap:9px;min-width:0;max-width:calc(100vw - 430px);font-size:13px}
  .doc-home{display:inline-flex;align-items:center;justify-content:center;flex:0 0 32px;width:32px;height:32px;border:none;background:#f4f5f7;color:#697386;border-radius:9px;cursor:pointer;text-decoration:none}
  .doc-home:hover{background:#e9edf3;color:#2459a9}
  .doc-home svg{width:16px;height:16px}
  .doc-ancestors{display:flex;align-items:center;gap:9px;min-width:0}
  .doc-crumb-sep{flex:0 0 auto;color:#c4c9d1;font-size:19px;font-weight:400;line-height:1;transform:translateY(-1px)}
  .doc-ancestor{display:inline-flex;align-items:center;gap:7px;min-width:0;color:#5b6472;text-decoration:none}
  .doc-ancestor:hover{color:#2459a9}
  .doc-ancestor-title{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px}
  .doc-task-id{flex:0 0 auto;padding:3px 8px;border-radius:7px;background:#f2f3f6;color:#8b94a3;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
  .doc-ancestor:hover .doc-task-id{background:#e9eef7;color:#2459a9}
  .doc-title{display:flex;align-items:center;gap:7px;min-width:0;font-weight:650}
  .doc-title-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .doc-csv-meta{display:none;padding:2px 7px;border-radius:999px;background:#e8f5ed;color:#217346;font-size:11px;font-weight:600;white-space:nowrap}
  #docOverlay.csv .doc-csv-meta{display:inline-flex}
  .doc-spacer{flex:1}
  .doc-export,.doc-raw,.doc-reveal-current{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:#6b7280;text-decoration:none;padding:5px 8px;border:0;border-radius:6px;background:none;cursor:pointer;font-family:inherit}
  .doc-export:hover:not(:disabled),.doc-raw:hover,.doc-reveal-current:hover{background:#f2f4f7;color:#2459a9}
  .doc-export:disabled{color:#b8bdc6;cursor:not-allowed}
  .doc-reveal-current:disabled{cursor:wait;opacity:.55}
  .doc-action-icon{display:block;flex:0 0 14px;width:14px;height:14px}
  .doc-scroll{flex:1;min-height:0;overflow:auto;background:#fff}
  /* 对齐本地 Markdown 预览的宽屏布局：桌面端保留稳定页边距，正文随视口展开，
     避免大屏仍被 920px 上限压成窄栏；移动端继续由下方 media query 接管。 */
  .doc-page{width:calc(100vw - 112px);box-sizing:border-box;margin:0 auto;padding:42px 0 72px}
  .doc-content{box-sizing:border-box;font-size:16px;line-height:1.75}
  #docOverlay.pdf .doc-scroll{position:relative;overflow:hidden;background:#fff}
  #docOverlay.pdf .doc-page{width:100%;height:100%;padding:0;margin:0}
  #docOverlay.pdf .doc-content{height:100%;line-height:1}
  .doc-pdf-container{position:absolute;inset:0;overflow:auto;background:#fff;color-scheme:light}
  #docOverlay.pdf .pdfViewer{padding:24px 0 56px;--page-bg-color:#fff}
  #docOverlay.pdf .pdfViewer .page{margin:0 auto 28px;border:0;box-shadow:none}
  #docOverlay.pdf .doc-error,#docOverlay.pdf .doc-loading{padding:24px;line-height:1.75}
  /* 详情抽屉仍把截图限制在 300px 高；独立阅读页保留原始宽高比，并把超大截图
     限制在 1320px 内。这样方案视觉稿能利用宽屏正文，同时不会超过源图尺寸。 */
  .doc-content .md-img{width:auto;height:auto;max-width:min(100%,1320px);max-height:none}
  .doc-content table.md-table{font-size:15px}
  .doc-content .md-change{color:#267252;background:transparent}
  .doc-content .md-good,.doc-content .md-bad{border-radius:3px;padding:1px 3px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
  .doc-content .md-good{background:#d3f0dc;color:#1c5a33}
  .doc-content .md-bad{background:#fadcd8;color:#8c2a1f}
  /* 长文本列（如 description）限宽换行，避免单列把表格撑到需要横向滚动 */
  .doc-content table.md-table td{max-width:var(--md-td-max,560px)}
  /* 表头保持单行，短列才有稳定下限，不会被正文列挤到断词 */
  .doc-content table.md-table th{white-space:nowrap}
  /* 内容显著最长的那一列拿宽度提示，避免正文列被一堆短列均分挤窄 */
  .doc-content table.md-table .md-col-wide{width:var(--md-col-wide,36%)}
  /* 短值列（来源、状态这类标签）不参与断词，否则会被正文列挤成竖排 */
  .doc-content table.md-table .md-col-tight{word-break:normal;overflow-wrap:normal}
  /* 长标识符（如 skill 名）默认不可断词，会把窄列的 min-content 撑到整词宽度 */
  .doc-content table.md-table td code{overflow-wrap:anywhere}
  .d-md .md-table-wrap.md-table-configured{width:100%}
  .d-md table.md-table-configured{width:100%;table-layout:fixed}
  .doc-content table.md-table-configured td{max-width:none}
  .d-md table.md-table td[rowspan]{vertical-align:middle}
  /* 超长单元格默认收起到固定行数，点「展开」看全文；未溢出的单元格不加按钮 */
  .doc-content table.md-table td .md-td-body{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:var(--md-td-lines,6);overflow:hidden}
  .doc-content table.md-table td.md-td-open .md-td-body{display:block;-webkit-line-clamp:none;overflow:visible}
  .doc-content table.md-table td .md-td-more{margin-top:4px;border:none;background:none;padding:0;color:#2563eb;font-size:12px;line-height:1.4;cursor:pointer}
  .doc-content table.md-table td .md-td-more:hover{text-decoration:underline}
  .doc-content .md-mermaid{width:min(100%,var(--md-mermaid-width,100%));max-width:100%;padding-left:0;padding-right:0}
  .doc-content .md-mermaid-stage{justify-content:flex-start}
  .doc-content h1.md-h{font-size:32px;line-height:1.3;margin:0 0 24px;padding-bottom:12px;border-bottom:1px solid var(--line)}
  .doc-content h2.md-h{font-size:24px;line-height:1.35;margin:32px 0 12px}
  /* 阅读页标题是文档结构，不复用详情抽屉段落标题的 flex + 尾随分隔线 */
  .doc-content h3.md-h{display:block;font-size:20px;line-height:1.4;margin:26px 0 10px}
  .doc-content h3.md-h::after{content:none}
  .doc-content h4.md-h{font-size:16px;margin:22px 0 8px}
  .doc-content h5.md-h{font-size:16px;margin:18px 0 6px}
  .doc-content h6.md-h{font-size:14px;margin:16px 0 6px;color:#6b7280}
  .doc-content p{margin:9px 0}
  .doc-content p.md-blank{display:none}  /* 文档阅读页维持标准 Markdown：空行只分段、不占位 */
  .doc-loading,.doc-error{color:var(--muted);padding:24px 0}
  .doc-version-note{color:var(--muted);font-size:13px;margin-bottom:20px}
  .doc-version-note a{margin-left:8px;color:#2563eb}
  .doc-error{color:#b42318}
  #docOverlay.csv .doc-page{width:calc(100vw - 64px);padding-top:28px}
  .csv-summary{margin:0 0 10px;color:#6b7280;font-size:13px}
  .csv-alert{margin:0 0 12px;padding:9px 11px;border:1px solid #f1d49b;border-radius:7px;background:#fff8e8;color:#7a4b00;font-size:12px;line-height:1.5}
  .csv-table-wrap{max-width:100%;max-height:calc(100vh - 190px);overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fff}
  table.csv-table{width:max-content;min-width:100%;border-collapse:separate;border-spacing:0;color:#3f434a;font-size:13px;line-height:1.45}
  table.csv-table th,table.csv-table td{min-width:110px;max-width:420px;padding:7px 10px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);text-align:left;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}
  table.csv-table th{position:sticky;top:0;z-index:1;background:#f4f7f5;color:#274536;font-weight:650;box-shadow:0 1px 0 var(--line)}
  table.csv-table th:last-child,table.csv-table td:last-child{border-right:none}
  table.csv-table tbody tr:last-child td{border-bottom:none}
  table.csv-table tbody tr:nth-child(even) td{background:#fbfcfb}
  .csv-empty{padding:32px 12px;color:var(--muted);font-size:13px;text-align:center}
  #diagramOverlay{position:fixed;inset:0;z-index:140;display:none;flex-direction:column;background:#f4f5f7;color:var(--fg)}
  #diagramOverlay.show{display:flex}
  .diagram-head{height:56px;box-sizing:border-box;display:flex;align-items:center;gap:12px;padding:0 18px;border-bottom:1px solid var(--line);background:#fff;box-shadow:0 1px 3px rgba(17,24,39,.04)}
  .diagram-title{font-size:14px;font-weight:650}
  .diagram-spacer{flex:1}
  .diagram-controls{display:flex;align-items:center;gap:6px}
  .diagram-controls button{display:inline-flex;align-items:center;justify-content:center;height:32px;min-width:32px;padding:0 9px;border:1px solid #d6dae1;border-radius:7px;background:#fff;color:#4b5563;font-size:14px}
  .diagram-controls button:hover{border-color:#b9c2cf;background:#f6f7f9;color:#2459a9}
  .diagram-zoom-value{min-width:48px;color:#6b7280;font-size:12px;text-align:center}
  .diagram-close{margin-left:6px;font-size:17px!important}
  .diagram-viewport{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;overflow:hidden;cursor:grab;touch-action:none;user-select:none}
  .diagram-viewport.dragging{cursor:grabbing}
  .diagram-zoom-stage{--md-mermaid-bg:#fff;box-sizing:border-box;padding:24px;border:1px solid #e1e4e9;border-radius:10px;background:var(--md-mermaid-bg);box-shadow:0 12px 36px rgba(17,24,39,.12)}
  .diagram-zoom-stage svg{display:block!important;max-width:none!important;max-height:none!important}
  .diagram-zoom-stage .edgeLabel,.diagram-zoom-stage .edgeLabel p,.diagram-zoom-stage .edgeLabel span{background-color:var(--md-mermaid-bg)!important}
  .diagram-zoom-stage .labelBkg{background-color:var(--md-mermaid-bg)!important;fill:var(--md-mermaid-bg)!important}
  #imageOverlay{position:fixed;inset:0;z-index:145;display:none;flex-direction:column;background:rgba(15,18,23,.94);color:#fff}
  #imageOverlay.show{display:flex}
  .image-head{height:56px;box-sizing:border-box;display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:12px;padding:0 18px;background:rgba(15,18,23,.72)}
  .image-meta{min-width:0;display:flex;align-items:center;gap:12px}
  .image-title{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;font-weight:600}
  .image-counter{flex:none;color:rgba(255,255,255,.66);font-size:12px;font-variant-numeric:tabular-nums}
  .image-zoom-controls{display:flex;align-items:center;gap:6px}
  .image-zoom-controls button,.image-close{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;padding:0;border:1px solid rgba(255,255,255,.25);border-radius:8px;background:rgba(255,255,255,.08);color:#fff;font-size:18px;line-height:1;cursor:pointer}
  .image-zoom-controls button:hover:not(:disabled),.image-close:hover{border-color:rgba(255,255,255,.5);background:rgba(255,255,255,.16)}
  .image-zoom-controls button:disabled{opacity:.3;cursor:default}
  .image-zoom-controls [data-image-size]{width:auto;padding:0 10px;font-size:12px;white-space:nowrap}
  .image-zoom-value{min-width:48px;color:rgba(255,255,255,.66);font-size:12px;text-align:center;font-variant-numeric:tabular-nums}
  .image-close{justify-self:end}
  .image-viewport{position:relative;flex:1;min-height:0;overflow:hidden}
  .image-scroll{position:absolute;inset:0;overflow:auto;overscroll-behavior:contain}
  .image-zoom-stage{box-sizing:border-box;display:flex;align-items:center;justify-content:center;min-width:100%;min-height:100%;padding:24px 84px 32px}
  .image-preview{display:block;flex:none;object-fit:contain;border-radius:4px;box-shadow:0 18px 56px rgba(0,0,0,.45)}
  /* 左右翻页按钮必须叠在 .image-scroll 之上：三者同为 absolute 且都不设 z-index 时按 DOM
     顺序命中，夹在中间的 .image-scroll 会吃掉左键点击、让 overlay 的空白判定误关预览。
     右键因为排在 scroll 之后本来就正常，这里统一抬到同一层。 */
  .image-nav{position:absolute;z-index:2;top:50%;display:inline-flex;align-items:center;justify-content:center;width:42px;height:56px;margin-top:-28px;border:1px solid rgba(255,255,255,.2);border-radius:10px;background:rgba(255,255,255,.08);color:#fff;font-size:28px;line-height:1;cursor:pointer}
  /* 可见按钮保持 42×56 的克制体量，实际点击区用 ::before 向四周扩到 132×176：
     翻页是高频连点动作，按钮太小容易点空，而点空就会命中 overlay 的空白判定关掉预览。
     水平方向刻意压过 .image-zoom-stage 的 84px 侧边留白，让整条侧边留白都能翻页。
     ::before 属于按钮自身的命中区域，扩大后事件目标仍是按钮，不影响禁用态和键盘焦点。 */
  .image-nav::before{content:"";position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:132px;height:176px}
  .image-nav:hover:not(:disabled){border-color:rgba(255,255,255,.48);background:rgba(255,255,255,.16)}
  .image-nav:disabled{opacity:.24;cursor:default}.image-nav[hidden]{display:none}
  .image-prev{left:24px}.image-next{right:24px}
  @media(max-width:700px){.image-head{grid-template-columns:minmax(0,1fr) auto auto}.image-zoom-stage{padding:18px 54px 24px}.image-nav{width:36px;height:48px;margin-top:-24px}.image-nav::before{width:96px;height:132px}.image-prev{left:9px}.image-next{right:9px}}
  @media(max-width:700px){.doc-page{width:100%;padding:24px 20px 56px}#docOverlay.csv .doc-page{width:100%;padding:24px 20px 56px}.doc-breadcrumb{max-width:calc(100vw - 150px)}.doc-ancestors,.doc-ancestor{flex:0 0 auto}.doc-ancestor-title{display:none}.doc-raw,.doc-reveal-current{display:none}.doc-csv-meta{display:none!important}}
  #docOverlay.diff{background:#faf9f6;color:#282722}
  #docOverlay.diff .doc-head{background:#fff;gap:12px;min-height:64px;height:auto;padding:12px 20px;flex-shrink:0}
  #docOverlay.diff .doc-export,#docOverlay.diff .doc-raw,#docOverlay.diff .doc-reveal-current{white-space:nowrap;flex-shrink:0;border:1px solid #e3e1da;border-radius:7px;padding:7px 11px;font-size:13px;min-height:34px;color:#78766f;background:#fff}
  #docOverlay.diff .doc-raw{display:inline-flex;position:relative;margin-right:9px;order:2}#docOverlay.diff .doc-raw::after{content:"";position:absolute;right:-12px;top:50%;height:22px;transform:translateY(-50%);border-right:1px solid #e3e1da}
  #docOverlay.diff .doc-export{order:3}#docOverlay.diff .doc-reveal-current{order:4}#docOverlay.diff .df-modes{order:1}
  #docOverlay.diff .doc-page{width:100%;max-width:none;padding:0}
  #docOverlay.diff .doc-title-name{max-width:420px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .df-controls{display:flex;align-items:center;gap:18px;margin:0 auto;order:1;flex-shrink:0}
  #docOverlay.diff .df-controls .df-modes{margin:0;order:0}
  .df-wrap-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid #e3e1da;border-radius:7px;padding:4px 10px;background:#fff;color:#57564e;font:12px -apple-system,"PingFang SC",sans-serif;white-space:nowrap;cursor:pointer}
  .df-wrap-btn[aria-pressed=true]{background:#edf1f4;border-color:#b9c9d7;color:#31567a}
  #docOverlay.exported .df-wrap-btn{display:none}
  .df-modes{display:flex;margin:0 auto;border:1px solid #e3e1da;border-radius:7px;overflow:hidden;flex-shrink:0}
  .df-modes button{border:0;background:transparent;padding:5px 12px;color:#78766f;font-size:12px}
  .df-modes button.active{background:#537d9f;color:white}.df-modes button:disabled{opacity:.4}
  .df-summary{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:14px;padding:12px 20px;background:#f5f4ef;border-bottom:1px solid #e5e3dc;font-size:12px}
  .df-summary label{margin-left:auto}.df-summary progress{width:100px;height:6px;accent-color:#709d7c}
  .df-layout{display:grid;grid-template-columns:250px minmax(0,1fr);min-height:calc(100vh - 100px)}
  .df-tree{position:sticky;top:43px;align-self:start;height:calc(100vh - 100px);overflow:auto;background:#f8f7f3;border-right:1px solid #e7e5de;padding:12px 0;font-size:12px}
  .df-tree details>summary{padding:8px 14px;color:#868278;cursor:pointer}.df-repo{padding:10px 16px;font-weight:600}
  .df-nav{display:flex;align-items:center;gap:6px;padding:6px 10px;border-left:2px solid transparent}.df-nav.active{background:white;border-left-color:#537d9f}
  .df-nav button{display:flex;align-items:center;gap:8px;flex:1;min-width:0;border:0;background:none;padding:0;text-align:left;font:12px ui-monospace,monospace}.df-nav .df-name{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.df-nav>.df-add,.df-nav>.df-del{flex-shrink:0;font:10px ui-monospace,monospace}
  .df-tree .reader-status{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;min-width:20px;height:22px;padding:0 4px;box-sizing:border-box;border-radius:5px;font:12px/1 ui-monospace,monospace;color:#8a7960;background:#eee9e0;overflow-wrap:normal}
  .df-tree .reader-status-modified,.df-tree .reader-status-conflict{color:#a57424;background:#f0e4cd}.df-tree .reader-status-added{color:#39734e;background:#e5f2e9}.df-tree .reader-status-deleted{color:#b14d41;background:#f8e6e2}.df-tree .reader-status-renamed{color:#416f97;background:#e5edf6}.df-tree .reader-status-type{color:#755796;background:#eee7f5}
  .df-range-tag{flex-shrink:0;color:#8a867c;font:10px ui-monospace,monospace}
  .df-main{min-width:0;padding:18px 22px 80px}.df-range{font-size:12px;color:#78766f;margin-bottom:16px}.df-range summary{cursor:pointer}.df-range code{padding:3px 8px;border:1px solid #e5e3dc;border-radius:6px}.df-range pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}
  .df-file{border:1px solid #e2dfd6;border-radius:9px;margin-bottom:18px;scroll-margin-top:52px;content-visibility:auto;contain-intrinsic-size:auto 300px}
  .df-file header{display:flex;align-items:center;gap:12px;padding:9px 12px;background:#f5f4ef;border-radius:9px 9px 0 0;position:sticky;top:43px;z-index:3;font-size:11px;min-height:38px}.df-path{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:12px ui-monospace,monospace}.df-file label{white-space:nowrap}
  .df-add{color:#548263}.df-del{color:#b56658}
  .df-hunk{background:#f6f6f3;color:#929085;padding:6px 12px;font:11px ui-monospace,monospace;border-block:1px solid #eeece6;scroll-margin-top:95px}
  .df-code-scroll{overflow:auto}.df-line,.df-pair{display:grid;font:12px/1.8 ui-monospace,SFMono-Regular,Menlo,monospace;min-height:22px}.df-line{grid-template-columns:46px 46px minmax(0,1fr)}.df-pair{grid-template-columns:44px minmax(0,1fr) 44px minmax(0,1fr)}
  .df-code{white-space:pre-wrap;overflow-wrap:anywhere;padding:0 8px;overflow:visible;min-width:0;color:#57564e}.df-num{color:#aaa69a;background:#f8f7f3;text-align:right;padding:0 8px;user-select:none;font-size:11px}.df-line.df-kind-add,.df-code.df-kind-add{background:#edf5ee;color:#487759}.df-line.df-kind-del,.df-code.df-kind-del{background:#faeeeb;color:#a85d50}.df-code.void{background:repeating-linear-gradient(45deg,#f8f7f3,#f8f7f3 6px,#fff 6px,#fff 12px)}
  .df-code mark.df-ch{border-radius:3px;padding:1px 0}
  .df-kind-del mark.df-ch{background:#f5cbc2;color:#8a2f22}.df-kind-add mark.df-ch{background:#bfe3c9;color:#1f5a35}
  .df-nowrap .df-code{white-space:pre}
  /* Share columns across a hunk: backgrounds and both split columns span the full scroll width. */
  .df-nowrap .df-code-scroll{display:grid;grid-template-columns:46px 46px minmax(max-content,1fr);scrollbar-width:thin;scrollbar-color:#c9c6bd #f3f2ee}
  .df-nowrap .df-code-scroll.split{grid-template-columns:44px minmax(max-content,1fr) 44px minmax(max-content,1fr)}
  .df-nowrap .df-line,.df-nowrap .df-pair{grid-column:1/-1;grid-template-columns:subgrid}
  .df-nowrap .df-code-scroll::-webkit-scrollbar{height:10px}
  .df-nowrap .df-code-scroll::-webkit-scrollbar-track{background:#f3f2ee}
  .df-nowrap .df-code-scroll::-webkit-scrollbar-thumb{background:#c9c6bd;border-radius:5px;border:2px solid #f3f2ee}
  .df-nowrap .df-code-scroll::-webkit-scrollbar-thumb:hover{background:#aaa69a}
  @supports selector(::-webkit-scrollbar){.df-nowrap .df-code-scroll{scrollbar-width:auto;scrollbar-color:auto}}
  .df-scroll-wrap{position:relative;min-width:0}
  .df-scroll-wrap.df-more::after{content:'';position:absolute;top:0;right:0;bottom:10px;width:44px;pointer-events:none;background:linear-gradient(to right,rgba(255,255,255,0),#fff 85%)}
  .df-hint{display:none;position:absolute;top:4px;right:5px;z-index:1;pointer-events:none;border:1px solid #e3e1da;border-radius:10px;background:#fff;color:#aaa69a;padding:1px 5px;font:11px/1.5 ui-monospace,monospace}
  .df-more>.df-hint{display:block}
  .df-code .md-tok-comment{color:#4f7f36;font-style:italic}
  .df-code .md-tok-variable{color:#9b3fa6}
  .df-code .md-tok-key{color:#087b9b}
  .df-code .md-tok-value,.df-code .md-tok-string{color:#9a6500}
  .df-code .md-tok-keyword{color:#6554c0;font-weight:550}
  .df-code .md-tok-number,.df-code .md-tok-literal{color:#0f766e}
  .df-code .md-tok-punctuation{color:#7a8492}
  .df-images{display:grid;grid-template-columns:1fr 1fr}.df-images figure{min-width:0;margin:16px;text-align:center;color:#8a867c;font-size:12px}.df-images img{max-width:100%;max-height:240px;object-fit:contain}
  .df-notice,.df-empty{padding:24px;color:#8a7861;font-size:13px}.df-expand{display:block;width:100%;padding:7px;border:0;border-top:1px solid #eeece6;background:#faf9f6;color:#7b827b;font:11px ui-monospace,monospace}
  #docOverlay.exported.diff .df-file{content-visibility:visible}#docOverlay.exported.diff .df-tree{display:none}#docOverlay.exported.diff .df-layout{display:block}#docOverlay.exported.diff .df-file header{position:static}
  @media(max-width:1000px){#docOverlay.diff .doc-reveal-current{display:none}#docOverlay.diff .doc-ancestor-title{display:none}}
  @media(max-width:900px){#docOverlay.diff .doc-head{flex-wrap:wrap;gap:10px;padding:10px 14px}#docOverlay.diff .doc-breadcrumb{flex:1 1 calc(100% - 180px);max-width:calc(100% - 180px)}#docOverlay.diff .df-controls{margin:0 0 0 auto}#docOverlay.diff .doc-raw{margin-left:auto}}
  @media(max-width:800px){.df-layout{grid-template-columns:1fr}.df-tree{display:none}.df-main{padding:12px 10px 60px}.df-summary{gap:7px;padding:10px}.df-summary progress{display:none}#docOverlay.diff .doc-title-name{max-width:200px}.df-file header{gap:6px}}

  #docOverlay.diff:not(.conflict){--df-editor-gap:12px;--df-editor-gutter:10px}
  #docOverlay.diff:not(.conflict) .df-summary{min-height:64px;padding:12px 10px 12px 12px;gap:16px;background:#faf9f6;font-size:13px;flex-wrap:wrap}
  .df-icon-button{display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;width:34px;height:34px;padding:0;border:0;border-radius:0;background:transparent;color:#96938a;font-size:20px;cursor:pointer}.df-icon-button:hover{background:transparent;color:#31567a}.df-icon-button:focus-visible{outline:2px solid #537d9f;outline-offset:2px}
  #df-sidebar-toggle{justify-content:flex-start}
  #docOverlay.diff:not(.conflict) .df-add,#docOverlay.diff:not(.conflict) .df-del{font:700 13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;font-variant-numeric:tabular-nums;white-space:nowrap}
  #docOverlay.diff:not(.conflict) .df-add{color:#2d864f}#docOverlay.diff:not(.conflict) .df-del{color:#cf3c36}
  #docOverlay.diff:not(.conflict) .df-num.df-kind-add,#docOverlay.diff:not(.conflict) .df-line.df-kind-add .df-num{background:#edf5ee}
  #docOverlay.diff:not(.conflict) .df-num.df-kind-del,#docOverlay.diff:not(.conflict) .df-line.df-kind-del .df-num{background:#faeeeb}
  #docOverlay.diff:not(.conflict) .df-range{position:relative;margin:0 0 0 -10px;font:12px ui-monospace,monospace;color:#78766f}
  #docOverlay.diff:not(.conflict) .df-range summary{border:1px solid #e3e1da;border-radius:7px;background:#fff;padding:7px 10px 7px 20px;list-style:none;cursor:pointer}.df-range summary::-webkit-details-marker{display:none}.df-range summary::after{content:'⌄';margin-left:12px;color:#979389}
  #docOverlay.diff:not(.conflict) .df-range pre{position:absolute;z-index:12;top:32px;left:0;width:min(420px,80vw);max-height:300px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;margin:0;padding:14px;background:#fff;border:1px solid #e3e1da;border-radius:8px;box-shadow:0 8px 24px #0001;line-height:1.8}
  .df-visit-status{margin-left:auto;margin-right:16px;color:#99958a;white-space:nowrap}.df-visit-status button{border:0;background:none;color:inherit;padding:0;font:inherit;cursor:pointer}.df-visit-status button:hover{color:#31567a}
  #docOverlay.diff:not(.conflict) .df-layout{grid-template-columns:300px minmax(0,1fr)}
  #docOverlay.diff:not(.conflict) .df-tree{top:var(--df-summary-height,64px);height:calc(100vh - var(--df-head-height,64px) - var(--df-summary-height,64px));padding:0;display:flex;flex-direction:column;overflow:hidden;background:#faf9f6}
  #docOverlay.diff.df-sidebar-hidden:not(.conflict) .df-layout{grid-template-columns:minmax(0,1fr)}#docOverlay.diff.df-sidebar-hidden:not(.conflict) .df-tree{display:none}
  .df-tree-toolbar{display:flex;align-items:center;gap:8px;padding:12px;border-bottom:1px solid #e7e5de;flex-shrink:0}.df-search{display:flex;align-items:center;gap:7px;flex:1;min-width:0;border:1px solid #e3e1da;border-radius:8px;background:#fff;padding:7px 9px;color:#aaa69a}.df-search svg{flex:0 0 20px;width:20px;height:20px}.df-search input{min-width:0;width:100%;font:13px -apple-system,sans-serif;border:0;outline:0;background:none;color:#57554e}
  #df-tree-body{overflow:auto;padding:10px 0 24px;flex:1}.df-tree-empty{padding:16px;color:#99958a;font-size:12px}
  #docOverlay.diff:not(.conflict) .df-branch>summary{position:relative;display:flex;align-items:center;gap:7px;list-style:none;padding:8px 12px 8px calc(14px + var(--depth)*16px);font:12px ui-monospace,monospace;color:#78766f;cursor:pointer}
  .df-branch>summary::-webkit-details-marker{display:none}.df-branch>summary::before{content:'▸';color:#aaa69a;font-size:10px}.df-branch[open]>summary::before{content:'▾'}.df-dir-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.df-dir-count{margin-left:auto;color:#aaa69a;white-space:nowrap;font-size:11px}.df-branch .df-repo{padding:0;font-weight:500}
  #docOverlay.diff:not(.conflict) .df-nav{padding:6px 12px 6px calc(14px + var(--depth)*16px);gap:7px;min-height:34px}#docOverlay.diff:not(.conflict) .df-nav button{cursor:pointer;font-size:12px;gap:8px}.df-nav.visited .df-name{color:#99958a}#docOverlay.diff:not(.conflict) .df-nav.active{background:#edf1f4;border-left-color:#31567a}#docOverlay.diff:not(.conflict) .df-nav:hover{background:#edf1f4}
  #docOverlay.diff:not(.conflict) .df-main{padding:var(--df-editor-gap) var(--df-editor-gutter) 80px;background:#fff}
  #docOverlay.diff:not(.conflict) .df-file{border-radius:0;scroll-margin-top:calc(var(--df-summary-height,64px) + var(--df-editor-gap));content-visibility:visible}
  #docOverlay.diff:not(.conflict) .df-file-body{content-visibility:auto;contain-intrinsic-size:auto 300px}
  #docOverlay.diff:not(.conflict):not(.exported) .df-file{position:relative;padding-top:48px}
  #docOverlay.diff:not(.conflict):not(.exported) .df-file>header{position:absolute;top:0;left:0;right:0}
  #docOverlay.diff:not(.conflict):not(.exported) .df-file.df-current>header{position:fixed;top:var(--df-pin-top);left:var(--df-pin-left);right:auto;width:var(--df-pin-width);z-index:4;border-top:1px solid #e2dfd6;border-bottom:1px solid #eeece6}
  #docOverlay.diff:not(.conflict):not(.exported) .df-file.df-current>header::before{content:'';position:absolute;top:calc(-1 * var(--df-editor-gap) - 1px);height:var(--df-editor-gap);left:calc(-1 * var(--df-editor-gutter) - 1px);right:calc(-1 * var(--df-editor-gutter) - 1px);background:#fff;pointer-events:none}
  #docOverlay.diff:not(.conflict) .df-path[role=button]{user-select:none;cursor:default}#docOverlay.diff:not(.conflict) .df-path[role=button]:focus-visible{outline:2px solid #537d9f;outline-offset:3px}
  #docOverlay.exported.diff .df-file-body{content-visibility:visible}
  #docOverlay.diff:not(.conflict) .df-file header{top:var(--df-summary-height,64px);padding:6px 24px 6px 16px;height:48px;min-height:48px;gap:20px;background:#faf9f6;border-radius:0}
  .df-file-actions{display:flex;align-items:center;gap:14px;flex-shrink:0}.df-hunk-count{font-size:14px;color:#99958a;white-space:nowrap;margin:0 4px}
  .df-hunk-nav{display:inline-flex;border:1px solid #e3e1da;border-radius:7px;overflow:hidden;flex-shrink:0;background:transparent}.df-hunk-nav button{display:flex;align-items:center;justify-content:center;border:0;border-radius:0;padding:0;background:transparent;color:#979389;width:36px;height:34px;cursor:pointer}.df-hunk-nav button+button{border-left:1px solid #e3e1da}.df-hunk-nav button:hover:not(:disabled){background:#eeece6;color:#31567a}.df-hunk-nav button:active:not(:disabled){background:#e3e0d7}.df-hunk-nav button:focus-visible{outline:2px solid #537d9f;outline-offset:-3px}.df-hunk-nav button:disabled{opacity:.35;cursor:default}.df-hunk-nav svg{width:20px;height:20px;pointer-events:none}

  #docOverlay.diff:not(.conflict) .df-hunk{scroll-margin-top:calc(var(--df-summary-height,64px) + var(--df-editor-gap) + 52px);outline:none;background:#faf9f6;padding:7px 12px}.df-hunk.on{box-shadow:inset 3px 0 #31567a;background:#eaf0f5!important;color:#31567a}
  .df-versions{display:grid;grid-template-columns:1fr 1fr;background:#faf9f6;border-bottom:1px solid #eeece6;color:#b0aca2;font:11px ui-monospace,monospace}.df-versions span{padding:6px 12px}.df-versions span+span{border-left:1px solid #eeece6}.df-versions.unified{display:flex;gap:12px}.df-versions.unified span+span{border:0}
  #docOverlay.diff:not(.conflict) .df-code-scroll{background:#fff}.df-expand:disabled{cursor:default;color:#aaa69a}
  #docOverlay.exported .df-range pre{position:static!important;box-shadow:none!important;width:auto!important;max-height:none!important}
@media(max-width:1100px){#docOverlay.diff:not(.conflict) .df-layout{grid-template-columns:260px minmax(0,1fr)}}
  @media(max-width:800px){#docOverlay.diff:not(.conflict){--df-editor-gutter:6px}#docOverlay.diff:not(.conflict) .df-layout{grid-template-columns:minmax(0,1fr)}#docOverlay.diff:not(.conflict) .df-tree{position:fixed;top:calc(var(--df-head-height,64px) + var(--df-summary-height,64px));bottom:0;left:0;width:min(320px,90vw);height:auto;z-index:10;box-shadow:8px 0 24px #0001}#docOverlay.diff:not(.conflict) .df-summary{gap:9px;padding:9px 6px 9px 12px}.df-visit-status{font-size:11px}#docOverlay.diff:not(.conflict) .df-main{padding:var(--df-editor-gap) var(--df-editor-gutter) 60px}#docOverlay.diff:not(.conflict) .df-file header{gap:10px;flex-wrap:nowrap;padding:6px 16px}.df-file-actions{gap:8px;margin-left:auto}.df-hunk-count{font-size:14px}.df-hunk-nav button{width:32px}#docOverlay.diff:not(.conflict) .df-range{margin-left:-4px}#docOverlay.diff:not(.conflict) .df-range summary{padding-left:14px}.df-range{max-width:calc(100vw - 150px)}}

  /* ---- 冲突阅读器：一个只读的编辑器（VS Code 内联冲突外观 + Merge Editor 勾选），固定浅色 ---- */
  #docOverlay.conflict{--cf-line:#e5e5e5;--cf-soft:#f0f0f0;--cf-ink:#1f1f1f;--cf-ink2:#3b3b3b;--cf-ink3:#616161;--cf-ink4:#8b8b8b;--cf-blue:#005fb8;--cf-cur:#dcf0e0;--cf-cur-no:#2e7d32;--cf-inc:#d3e5fa;--cf-inc-no:#1a5fb4;--cf-mono:"SF Mono",Menlo,Monaco,Consolas,"Liberation Mono",ui-monospace,monospace;--cf-ui:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}
  #docOverlay.conflict .doc-scroll{overflow:hidden;background:#fff}
  #docOverlay.conflict .doc-page{width:100%;max-width:none;padding:0;height:100%}
  #docOverlay.conflict .doc-content{height:100%;font-family:var(--cf-ui);font-size:13px;line-height:1.5;color:var(--cf-ink)}
  .cf-app{display:flex;flex-direction:column;height:100%;min-height:0;background:#fff}
  .cf-title{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-height:36px;padding:6px 14px;background:#f8f8f8;border-bottom:1px solid var(--cf-line);font-size:12.5px;color:var(--cf-ink3);flex:0 0 auto}
  .cf-title b{color:var(--cf-ink);font-weight:600}
  #docOverlay.conflict .cf-mono{font-family:var(--cf-mono);font-size:12px;color:#424242;overflow-wrap:anywhere}
  .cf-title .cf-bar{color:#b0b0b0}
  .cf-count{margin-left:auto;background:#fde7e9;color:#a1260d;border-radius:10px;padding:1px 9px;font-size:12px;white-space:nowrap}
  .cf-body{flex:1;min-height:0;display:grid;grid-template-columns:260px minmax(0,1fr)}
  .cf-explorer{background:#f3f3f3;border-right:1px solid var(--cf-line);padding:6px 0;overflow:auto;color:var(--cf-ink2);user-select:none}
  .cf-sect{display:flex;align-items:center;gap:6px;padding:6px 10px 6px 8px;font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase}
  .cf-sect .cf-n{margin-left:auto;font-weight:400;color:var(--cf-ink4);font-family:var(--cf-mono)}
  .cf-row{display:flex;align-items:center;gap:6px;width:100%;min-height:24px;padding-right:10px;border:0;background:none;font:inherit;color:inherit;text-align:left;white-space:nowrap}
  .cf-row.cf-file-row{cursor:pointer}
  .cf-row.cf-file-row:hover{background:#e8e8e8}
  .cf-row.sel{background:#e4e6f1}
  .cf-row:focus-visible{outline:1px solid var(--cf-blue);outline-offset:-1px}
  .cf-row .cf-chev{flex:0 0 16px;width:16px;text-align:center;color:var(--cf-ink3);font-size:10px}
  .cf-row .cf-name{overflow:hidden;text-overflow:ellipsis}
  .cf-row .cf-badge{display:flex;align-items:center;gap:5px;margin-left:auto;padding-left:8px;font-family:var(--cf-mono);font-size:11px;color:#a1260d}
  .cf-row .cf-badge.ok{color:var(--cf-cur-no)}
  .cf-row .cf-badge.todo{color:#b26b00}
  .cf-mark{display:inline-flex;align-items:center;flex:0 0 auto}
  .cf-mark svg{display:block;width:13px;height:13px;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;fill:none}
  .cf-mark.done{color:var(--cf-cur-no)}
  .cf-mark.manual{color:#b26b00}
  .cf-notice .cf-mark svg{width:15px;height:15px}
  .cf-editor{display:flex;flex-direction:column;min-width:0;background:#fff}
  .cf-tabs{display:flex;height:36px;background:#f3f3f3;border-bottom:1px solid var(--cf-line);flex:0 0 auto}
  .cf-tab{display:flex;align-items:center;gap:8px;min-width:0;padding:0 16px;background:#fff;border-right:1px solid var(--cf-line);border-top:1px solid var(--cf-blue);font:12.5px var(--cf-mono);color:var(--cf-ink)}
  .cf-tab .cf-tab-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cf-tab .cf-pill{flex:0 0 auto;background:#fde7e9;color:#a1260d;border-radius:10px;padding:0 8px;font:500 11.5px var(--cf-ui)}
  .cf-crumb{display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-height:24px;padding:2px 14px;font-size:12px;color:var(--cf-ink3);border-bottom:1px solid var(--cf-soft);flex:0 0 auto}
  .cf-crumb .cf-sep{color:#b0b0b0}
  .cf-crumb-act{margin-left:auto;border:0;background:none;padding:0 2px;font:12px var(--cf-ui);color:var(--cf-blue);cursor:pointer}
  .cf-crumb-act:hover{text-decoration:underline}
  .cf-code{flex:1;min-height:0;overflow:auto;padding:6px 0 24px;font:13px/20px var(--cf-mono);color:var(--cf-ink)}
  .cf-ln{display:flex;min-height:20px}
  .cf-ln .cf-no{flex:0 0 56px;text-align:right;padding-right:16px;color:var(--cf-ink4);user-select:none;font-size:12px}
  .cf-ln .cf-tx{flex:1;min-width:0;white-space:pre;padding-right:16px}
  .cf-ln.ctx .cf-tx{color:var(--cf-ink2)}
  .cf-ln.cur{background:var(--cf-cur)}
  .cf-ln.cur .cf-no{color:var(--cf-cur-no)}
  .cf-ln.inc{background:var(--cf-inc)}
  .cf-ln.inc .cf-no{color:var(--cf-inc-no)}
  .cf-ln.sep .cf-tx{color:var(--cf-ink4)}
  .cf-fold{color:var(--cf-ink4);border:0;background:none;font:inherit;width:100%;text-align:left}
  .cf-fold .cf-tx{color:var(--cf-ink4);font-size:12px}
  .cf-fold[role=button]{cursor:pointer}
  .cf-fold[role=button]:hover .cf-tx{color:var(--cf-ink)}
  .cf-fold:focus-visible{outline:1px solid var(--cf-blue);outline-offset:-1px}
  .cf-lens{display:flex;align-items:center;gap:18px;flex-wrap:wrap;min-height:30px;padding:3px 16px 3px 56px;background:#fafafa;border-top:1px solid #efefef;font:13px var(--cf-ui);color:var(--cf-ink)}
  .cf-lens label{display:inline-flex;align-items:center;gap:7px;cursor:pointer;white-space:nowrap}
  .cf-lens input[type=checkbox]{width:16px;height:16px;margin:0;accent-color:var(--cf-blue);cursor:pointer}
  /* 勾选框用各自那一侧的颜色：勾了哪个框，一眼看出留下的是哪一片底色。 */
  .cf-lens input[data-cf-box="current"]{accent-color:var(--cf-cur-no)}
  .cf-lens input[data-cf-box="incoming"]{accent-color:var(--cf-inc-no)}
  .cf-rec{display:flex;align-items:center;gap:6px;flex:1;min-width:0;color:var(--cf-ink3);font-size:12.5px}
  .cf-rec b{color:var(--cf-ink);font-weight:600}
  .cf-rec.todo{color:#9a5b00}
  .cf-chg{color:var(--cf-blue);font-weight:600}
  .cf-why{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--cf-ink4)}
  .cf-rec.todo .cf-why{color:#9a5b00}
  .cf-cmtlink{flex:0 0 auto;margin-left:8px;border:0;background:none;padding:0;font:12.5px var(--cf-ui);color:var(--cf-blue);cursor:pointer}
  .cf-cmtlink:hover{text-decoration:underline}
  .cf-cmt{display:none;align-items:center;gap:10px;padding:6px 16px 6px 56px;background:#fafafa;border-bottom:1px solid #efefef;font-family:var(--cf-ui)}
  .cf-cmt.show{display:flex}
  .cf-cmt .cf-ic{flex:0 0 auto;color:var(--cf-ink4);font-size:12px}
  .cf-cmt input{flex:1;min-width:0;height:28px;padding:0 10px;border:1px solid #cfcfcf;border-radius:3px;background:#fff;color:var(--cf-ink);font:13px var(--cf-ui)}
  .cf-cmt input:focus{outline:none;border-color:var(--cf-blue);box-shadow:0 0 0 1px var(--cf-blue)}
  /* 待写理由是状态，聚焦只是焦点：两种颜色同时出现会变成双色描边，状态优先。 */
  .cf-cmt.need input,.cf-cmt.need input:focus{border-color:#e0a84a;box-shadow:0 0 0 1px #e0a84a}
  .cf-banner{margin:10px 16px 6px 56px;padding:10px 14px;background:#fff8e1;border:1px solid #f0d58c;border-radius:4px;font:13px/1.55 var(--cf-ui);color:#5c4400;overflow-wrap:anywhere}
  .cf-banner b{color:#3f2f00}
  .cf-notice{display:flex;flex-direction:column;gap:6px}
  .cf-notice-head{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:13px}
  .cf-notice-head b{color:#3f2f00}
  .cf-notice-row{display:flex;gap:10px;align-items:flex-start}
  .cf-notice-k{flex:0 0 112px;color:#8a6a12;font-weight:600}
  .cf-notice-v{flex:1;min-width:0;white-space:pre-line;overflow-wrap:anywhere}
  .cf-steps{margin:2px 0 0;padding-left:22px}
  .cf-steps li{margin:2px 0}
  .cf-steps b{color:#3f2f00}
  .cf-member{display:flex;align-items:center;gap:8px;padding:6px 16px 6px 56px;background:#fafafa;border-top:1px solid #efefef;font:12px var(--cf-ui);color:var(--cf-ink3)}
  .cf-member.cur{color:var(--cf-cur-no)}.cf-member.inc{color:var(--cf-inc-no)}
  .cf-member .cf-mono{font-size:12px;color:inherit}
  /* 这不是一段"等你去跑"的代码，是一条"已经安排好"的回执：默认只一行，展开才是命令。 */
  .cf-cmd{margin:6px 16px 2px 56px}
  .cf-cmd.open{border:1px solid #e3e3e3;border-radius:4px;background:#fbfbfb;overflow:hidden;margin-bottom:6px}
  .cf-cmd-head{display:flex;align-items:center;gap:10px;padding:6px 0;font:12.5px/1.5 var(--cf-ui);color:var(--cf-ink3)}
  .cf-cmd.open .cf-cmd-head{padding:8px 12px;border-bottom:1px solid #ececec}
  .cf-cmd-ok{display:inline-flex;flex:0 0 auto;color:var(--cf-cur-no)}
  .cf-cmd-ok svg{display:block;width:14px;height:14px;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;fill:none}
  .cf-cmd-toggle{flex:0 0 auto;border:0;background:none;padding:0;font:12.5px var(--cf-ui);color:var(--cf-blue);cursor:pointer}
  .cf-cmd-toggle:first-of-type{margin-left:auto}
  .cf-cmd-toggle:hover{text-decoration:underline}
  .cf-cmd pre{margin:0;padding:10px 12px;font:12px/1.85 var(--cf-mono);white-space:pre-wrap;overflow-wrap:anywhere;color:var(--cf-ink)}
  .cf-manual{margin:10px 16px 6px 56px;padding:10px 14px;background:#f7f7f7;border:1px solid #e3e3e3;border-radius:4px;font:13px/1.55 var(--cf-ui);color:var(--cf-ink3);overflow-wrap:anywhere}
  .cf-foot{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-height:52px;padding:8px 14px 8px 16px;border-top:1px solid var(--cf-line);background:#fff;font-size:13px;color:var(--cf-ink2);flex:0 0 auto;font-variant-numeric:tabular-nums}
  /* 计数是右对齐布局的一部分：数字宽度一变，右边整排按钮就跟着挪。等宽数字 + 定宽主按钮钉死它。 */
  /* 数字做成胶囊并按语义上色：已复核绿、待判断琥珀、改判蓝，为 0 时回到中性。 */
  .cf-num{display:inline-block;min-width:22px;white-space:nowrap;padding:1px 7px;border-radius:9px;background:#eeedea;color:var(--cf-ink2);font-weight:600;text-align:center}
  .cf-num.ok{background:#e5f2e9;color:var(--cf-cur-no)}
  .cf-num.todo{background:#fdf0cd;color:#9a5b00}
  .cf-num.chg{background:#e3eefb;color:var(--cf-inc-no)}
  .cf-step b.checked{background:var(--cf-cur-no)}
  .cf-guide-now .cf-mark{vertical-align:-2px;margin-right:5px}
  #cf-copy{min-width:162px}
  .cf-foot .cf-warn{color:var(--cf-ink4)}
  .cf-foot .cf-stat{color:var(--cf-ink3)}
  .cf-foot .cf-stat b{color:var(--cf-ink);font-weight:600}
  .cf-acts{margin-left:auto;display:flex;gap:8px}
  .cf-guide{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding:7px 16px;border-top:1px solid var(--cf-line);background:#fafafa;font:12.5px var(--cf-ui);color:var(--cf-ink4);flex:0 0 auto}
  .cf-step{display:inline-flex;align-items:center;gap:6px}
  .cf-step b{display:inline-flex;align-items:center;justify-content:center;width:17px;height:17px;border-radius:50%;background:#d5d5d5;color:#fff;font:600 11px var(--cf-ui)}
  .cf-step.on{color:var(--cf-ink)}
  .cf-step.on b{background:var(--cf-blue)}
  .cf-step.done b{background:var(--cf-cur-no)}
  .cf-guide-now{margin-left:auto;color:var(--cf-ink3);overflow-wrap:anywhere}
  .cf-btn{height:32px;padding:0 16px;border:1px solid #c8c8c8;border-radius:4px;background:#fff;color:var(--cf-ink);font:13px var(--cf-ui);cursor:pointer}
  .cf-btn:hover:not(:disabled){background:#f5f5f5;border-color:#a8a8a8}
  .cf-btn.pri{background:var(--cf-blue);border-color:var(--cf-blue);color:#fff}
  .cf-btn.pri:hover:not(:disabled){background:#0258a8}
  /* 还要你点的按钮不能和 Prev / Next 长一个样：用和 ⚠ 同一套琥珀色把它挑出来。 */
  .cf-btn.todo{border-color:#e0a84a;background:#fff8e1;color:#9a5b00}
  .cf-btn.todo:hover:not(:disabled){background:#fbeecb;border-color:#d79b34}
  .cf-btn:disabled{opacity:.45;cursor:default}
  .cf-box{display:inline-block;width:16px;text-align:center;color:var(--cf-blue)}
  .cf-box.current{color:var(--cf-cur-no)}.cf-box.incoming{color:var(--cf-inc-no)}
  .cf-note-text{color:var(--cf-ink2);font-size:13px}
  .cf-receipt{margin:0;padding:14px 16px;border-top:1px solid var(--cf-line);background:#fafafa;font:12px/1.7 var(--cf-mono);white-space:pre-wrap;overflow-wrap:anywhere;color:var(--cf-ink2)}
  .cf-empty{padding:64px 24px;text-align:center;color:var(--cf-ink3);font-size:14px}
  .cf-empty b{display:block;margin-bottom:10px;font-size:16px;color:var(--cf-ink)}
  #docOverlay.exported.conflict .doc-scroll,#docOverlay.exported.conflict .doc-page,#docOverlay.exported.conflict .doc-content,#docOverlay.exported.conflict .cf-app,#docOverlay.exported.conflict .cf-body,#docOverlay.exported.conflict .cf-code,#docOverlay.exported.conflict .cf-explorer{height:auto;overflow:visible}
  @media(max-width:820px){.cf-body{grid-template-columns:minmax(0,1fr)}.cf-explorer{display:none}.cf-lens,.cf-cmt,.cf-member{padding-left:16px}.cf-banner,.cf-manual,.cf-cmd{margin-left:16px}.cf-why{white-space:normal;text-overflow:clip}.conflict .doc-head{flex-wrap:wrap}.conflict .doc-title-name{max-width:170px!important}}

/* 数据洞察：与看板共用 header、心跳、工具图标，样式只作用于本页。 */
body.insights-page{overflow:auto;background:#fafaf8}
body.insights-page #resetFilters{display:none!important}
body.insights-page>header{position:sticky;top:0;z-index:30;flex-wrap:wrap}
body.insights-page>header .board-filters,body.insights-page>header .filter-pills,body.insights-page>header .board-filter-sep,body.insights-page #filterMore,body.insights-page #resetFilters,body.insights-page #searchWrap,body.insights-page #board{display:none}
#insights{display:none;padding:22px 26px;color:#1f2329;--ins-blue:#2a78d6;--ins-line:#eae8e3;font-variant-numeric:tabular-nums}
.insights-page #insights{display:block}.ins-controls{display:flex;align-items:center;gap:12px}
.ins-controls #ins-repo{height:34px;border:1px solid #eae8e3;background:white;border-radius:18px;padding:6px 12px;font:inherit;max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ins-card{background:white;border:1px solid var(--ins-line);border-radius:12px;padding:20px 20px 24px;margin-bottom:28px;min-width:0}
.ins-head{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;border-bottom:1px solid #eae8e3;padding-bottom:12px;margin-bottom:20px}.ins-head h2{font-size:18px;font-weight:600;margin:0}.ins-head p{margin:0;color:#8a8880;font-size:14px}
.ins-insight{display:flex;align-items:flex-start;gap:10px;background:#f7f6f2;border-radius:8px;padding:9px 12px;margin:0 0 24px;font-size:14px;line-height:1.65}.ins-insight>span{flex-shrink:0;font:600 12px/20px ui-monospace,Menlo,monospace;letter-spacing:.08em;color:white;background:#1f2329;padding:0 6px;border-radius:4px;margin-top:2px}.ins-insight p{margin:0}.ins-insight b{font-weight:600}
.ins-subhead{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 16px}.ins-subhead>.ins-meta{margin-left:auto}.ins-subhead h3{font-size:16px;font-weight:600;margin:0}
.ins-card .ins-info{display:inline-flex;align-items:center;justify-content:center;width:14px;height:14px;min-width:14px;border-radius:50%;border:1px solid #c8c5bb;color:#8a8880;font:600 9px/1 -apple-system,sans-serif;margin-left:6px;padding:0;background:transparent;vertical-align:1px;cursor:help}.ins-info:hover,.ins-info:focus-visible,.ins-info[aria-expanded=true]{border-color:#1f2329;color:#1f2329;outline-offset:3px}
.ins-method-tip{position:fixed;z-index:85;max-width:min(360px,calc(100vw - 16px));background:#1f2329;color:#e9e7e1;font-size:14px;line-height:1.7;padding:9px 11px;border-radius:8px;box-shadow:0 6px 20px #0003;overflow-wrap:anywhere}.ins-method-tip code{background:#ffffff1f;color:white;padding:1px 5px;border-radius:4px;font:11px ui-monospace,Menlo,monospace}.ins-method-tip::before{content:"";position:absolute;width:8px;height:8px;background:#1f2329;transform:rotate(45deg);top:var(--arrow-y,16px);left:-4px}.ins-method-tip[data-side=left]::before{left:auto;right:-4px}.ins-method-tip[data-side=below]::before{top:-4px;left:var(--arrow-x,16px)}.ins-method-tip[data-side=above]::before{top:auto;bottom:-4px;left:var(--arrow-x,16px)}.ins-method-tip[hidden]{display:none}
.ins-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:36px 32px;align-items:start}.ins-grid>div{min-width:0}.ins-grid3{grid-template-columns:repeat(3,minmax(0,1fr))}.ins-grid32{grid-template-columns:minmax(0,3fr) minmax(0,2fr)}.ins-spaced{margin-top:36px}
.ins-kpis{display:flex;flex-wrap:wrap;gap:28px;margin:12px 0}.ins-kpi strong{display:block;font-size:26px;font-weight:600;line-height:1.2}.ins-kpi small{font-size:14px;color:#8a8880}.ins-kpi.secondary strong{font-size:18px;color:#5e5c56;padding-top:8px}.ins-duration-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px;width:340px;max-width:100%;margin:0 0 8px}.ins-duration-kpis strong{font-size:22px;white-space:nowrap}.ins-duration-unit{font-size:14px;font-weight:500;margin-left:2px}.ins-pct{font-size:14px;font-weight:500;color:#8a8880}
.ins-table-wrap{width:100%;overflow-x:auto}.ins-table{border-collapse:collapse;width:max-content;max-width:100%;font-size:14px;margin-bottom:12px}.ins-table th{font-weight:400;color:#8a8880;font-size:13px}.ins-table td,.ins-table th{padding:7px 8px;border-bottom:1px solid #f2f1ee;text-align:left;vertical-align:middle}.ins-table .num{text-align:right;white-space:nowrap}.ins-table tbody tr:hover{background:#f6f8fb}.ins-table td{overflow-wrap:anywhere}.ins-table td:has(.ins-task){min-width:160px}.ins-table th:first-child,.ins-table td:first-child{padding-left:0}.ins-table td:has(.ins-task){max-width:390px}.ins-table th{white-space:nowrap}.ins-table td:not(:has(.ins-task)){white-space:nowrap}.ins-export-actions{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}.ins-head .ins-export{font-size:14px;display:inline-flex;align-items:center;gap:5px}.ins-export svg{width:14px;height:14px}.ins-date{white-space:nowrap;font-size:14px;color:#8a8880}.ins-repo-heading td{background:#f7f6f2;font-weight:600}.ins-repo-heading small{font-weight:400;color:#8a8880;margin-left:10px}.ins-status{display:inline-block;font-size:13px;line-height:16px;padding:0 6px;border-radius:4px;white-space:nowrap}.ins-status.st-doing{background:#fef3e2;color:#b7791f}.ins-status.st-done{background:#e3f5e1;color:#15803d}.ins-status.st-archived{background:#eef0f2;color:#6b7280}.ins-status.st-backlog{background:#e6effd;color:#2f7fe0}
#insights a{color:#1f2329;text-decoration:none}#insights a:hover{color:#2a78d6;text-decoration:underline}.ins-task{line-height:1.6}.ins-task code{font-size:13px;margin-right:5px;color:#8a8880}.ins-meta,.ins-caption{color:#8a8880;font-size:14px;line-height:1.6}.ins-caption{margin:6px 0 12px}.ins-tool{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}.ins-tool .toolx{display:inline-flex;margin:0}.ins-tool .tbimg{width:13px;height:13px;border-radius:3px}.ins-tool svg{display:none}
.ins-chart{position:relative;min-width:0}.ins-chart>svg{display:block;width:100%;height:auto;max-height:260px}.ins-chart text{fill:#898781;font:13px -apple-system,BlinkMacSystemFont,sans-serif}.ins-chart [tabindex]:focus{outline:none;stroke:#1f2329;stroke-width:2}
.ins-tip{position:fixed;z-index:80;background:#1f2329;color:white;padding:7px 9px;border-radius:7px;box-shadow:0 4px 14px #0003;font-size:14px;max-width:340px;line-height:1.6;pointer-events:none;white-space:pre-line}.ins-tip[hidden]{display:none}
.ins-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:14px;color:#5e5c56;margin:8px 0}.ins-legend>span{display:inline-flex;align-items:center;gap:4px}.ins-legend i.ln{width:14px;height:2px;border-radius:1px}.ins-legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:3px;flex-shrink:0}.ins-chart>.ins-legend{justify-content:flex-start}
.ins-calendar{overflow-x:auto}
.ins-repo-row{display:grid;grid-template-columns:minmax(90px,140px) minmax(15px,1fr);gap:8px;align-items:center;padding:6px 0;font-size:14px}.ins-repo-row>span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:left;color:#5e5c56}.ins-repo-track{min-width:12px;display:flex;align-items:center;gap:8px}.ins-repo-stack{height:12px;min-width:40px;display:flex;overflow:hidden;border-radius:3px}.ins-repo-stack i{display:block;min-width:12px;flex-basis:0}.ins-repo-row b{font-weight:600;white-space:nowrap;flex-shrink:0}.ins-repo-row small{color:#a8a6a1;margin-left:7px;font-weight:400}
.ins-donut{display:flex;align-items:center;gap:14px;min-height:112px;flex-wrap:wrap}.ins-donut-ring{width:112px;height:112px;flex-shrink:0}.ins-donut ul{list-style:none;padding:0;margin:0;min-width:0;max-width:100%;font-size:14px}.ins-donut li{display:flex;align-items:center;gap:5px;padding:3px 0;min-width:0}.ins-donut li>i{width:9px;height:9px;border-radius:2px;flex-shrink:0}.ins-donut li>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:150px}.ins-donut b{font-weight:600;white-space:nowrap}.ins-donut small{font-size:14px;color:#a8a6a1;white-space:nowrap}
.ins-median-row{display:grid;grid-template-columns:minmax(90px,140px) minmax(20px,1fr) auto;gap:8px;align-items:center;padding:6px 0;font-size:14px}.ins-median-row>span{overflow:hidden;white-space:nowrap;text-overflow:ellipsis;text-align:left;color:#5e5c56}.ins-median-row i{display:block;height:12px;border-radius:3px;background:#2a78d6}.ins-median-row b{font-weight:600;white-space:nowrap}.ins-median-row b small{font-size:13px;color:#a8a6a1;font-weight:400;margin-left:7px}.ins-group button{font-size:14px;padding:2px 8px}
.ins-duration-breakdown{display:grid;grid-template-columns:max-content minmax(320px,1fr) minmax(0,max-content);grid-template-areas:"repo-total repo-median top" "tool-total tool-median top";gap:36px 40px;align-items:start}.ins-duration-breakdown>div,.ins-duration-metrics>div{min-width:0}.ins-duration-metrics{display:contents}.ins-repo-total{grid-area:repo-total}.ins-repo-median{grid-area:repo-median}.ins-tool-total{grid-area:tool-total}.ins-tool-median{grid-area:tool-median}.ins-repo-median,.ins-tool-median{width:100%;max-width:400px;justify-self:center}.ins-duration-top{grid-area:top;justify-self:end;max-width:850px;width:max-content}.ins-duration-top .ins-table td:has(.ins-task){min-width:220px;max-width:360px}.ins-duration-top .ins-table th{white-space:nowrap}.ins-turns-layout{grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);column-gap:40px}.ins-turns-summary{display:grid;gap:36px}.ins-turns-summary>div{min-width:0}.ins-count-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.ins-duration-first{grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,.85fr)}.ins-agent-first{grid-template-columns:repeat(3,minmax(0,1fr))}.ins-turn-table .ins-table td,.ins-turn-table .ins-table th{padding:9px 16px}.ins-turn-table .ins-table td:first-child,.ins-turn-table .ins-table th:first-child{padding-left:0}.ins-turn-table .ins-table .num{min-width:72px}.ins-warning{display:flex;align-items:flex-start;gap:8px;margin:14px 0 0;padding:10px 12px;border:0;border-radius:6px;background:#fff8eb;color:#74521c;font-size:14px;line-height:1.65}.ins-warning>svg{width:16px;height:16px;flex-shrink:0;margin-top:2px}.ins-warning p{margin:0}.ins-warning a{font-family:ui-monospace,Menlo,monospace;text-decoration:underline!important}.ins-empty{padding:30px 10px;color:#8a8880;text-align:center;font-size:13px}.ins-error{color:#b5473b}.ins-loading{height:150px;background:linear-gradient(90deg,#efeeea,#f7f6f2,#efeeea);background-size:200% 100%;border-radius:8px;animation:ins-shimmer 1.3s infinite}@keyframes ins-shimmer{from{background-position:200% 0}to{background-position:-200% 0}}
@media(min-width:901px) and (max-width:1599px){.ins-duration-breakdown{grid-template-columns:repeat(2,minmax(0,1fr));grid-template-areas:"repo-total repo-median" "tool-total tool-median" "top top"}.ins-duration-top{max-width:100%}.ins-repo-median,.ins-tool-median{justify-self:end}}
@media(max-width:1100px){.ins-grid3{grid-template-columns:repeat(2,minmax(0,1fr))}#gen{display:none}}
@media(max-width:900px){.page-tabs a{padding:4px 8px}.ins-duration-breakdown{grid-template-columns:minmax(0,1fr);grid-template-areas:"repo-total" "repo-median" "tool-total" "tool-median" "top"}.ins-duration-top{width:100%;max-width:100%;justify-self:start}.ins-repo-median,.ins-tool-median{justify-self:start}.ins-grid,.ins-grid3,.ins-grid32,.ins-count-grid,.ins-duration-first,.ins-agent-first,.ins-turns-layout{grid-template-columns:1fr}#insights{padding:14px}.ins-card{padding:16px}.ins-controls{flex-wrap:wrap}.ins-kpis{gap:18px}body.insights-page>header{gap:8px}.ins-donut{flex-wrap:nowrap}}
@media(prefers-reduced-motion:reduce){.ins-loading{animation:none}}

.ins-donut-ring>svg{width:100%;height:100%}.ins-weekly-table th{font-size:14px;font-weight:600;color:#5e5c56}.ins-weekly-table td,.ins-weekly-table th{padding:12px 14px}.ins-weekly-table td:first-child{padding-left:14px}.ins-weekly-table thead th{padding-top:14px;padding-bottom:16px}.ins-weekly-table .ins-project{vertical-align:top;min-width:130px;white-space:normal;padding-right:24px}.ins-project strong{display:block;font-size:15px;color:#1f2329}.ins-project small{display:block;font-size:14px;font-weight:400;margin-top:6px;color:#8a8880;white-space:nowrap}.ins-weekly-table tbody+tbody tr:first-child>*{border-top:1px solid #dedcd5}
.delete-target{overflow-wrap:anywhere}.taskActionModal .delModalBody{max-height:65vh;overflow:auto}.delete-changes{white-space:pre-wrap;overflow-wrap:anywhere;max-height:28vh;overflow:auto;text-align:left}.dg-orphan{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:10px 14px;overflow-wrap:anywhere}.dg-orphan button{flex-shrink:0;cursor:pointer}
</style>
</head>
<body>
<header>
  <h1>📌 Pins</h1>
  <nav class="page-tabs ins-range" aria-label="页面"><a href="/" aria-current="page">看板</a><a href="/insights">洞察</a></nav>
  <span class="filter-sep page-sep" aria-hidden="true"></span>
  <div class="board-filters">
  <div class="filter-pills" id="pinnedFilters"></div>
  <span class="filter-sep board-filter-sep" aria-hidden="true"></span>
  <div class="filter-pills" id="optionalFilters"></div>
  <button id="filterMore" type="button" title="更多筛选" aria-label="更多筛选" aria-expanded="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16l-6.5 7.2V19l-3 1.5v-8.3z"/></svg><span id="filterMoreBadge"></span></button>
  <span id="resetFilters">全部重置</span>
  <span class="pill" id="searchWrap"><svg class="sic" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/></svg><input id="searchInp" type="text" placeholder="搜索 ID / 标题 / 内容"><button class="px" id="searchClr" title="清除"></button></span>
  </div>
  <span class="spacer"></span>
  <span id="gen" class="muted" title="切回本页面（切 tab / 浏览器回前台）时自动同步；也可点右侧按钮手动刷新"></span>
  <button id="btnRefresh" type="button" title="手动刷新" aria-label="手动刷新" onclick="manualRefresh()"><svg class="rfico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg></button>
  <span class="filter-sep" aria-hidden="true"></span>
  <button id="diagBtn" type="button" title="系统诊断" aria-label="系统诊断" aria-expanded="false" onclick="openDiag()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2.5-6 5 12L17 12h4"/></svg><span id="diagBadge"></span></button>
</header>
<div id="toast"></div>
<div id="svcDown">⚠️ 看板服务已失联——当前页面只是数据快照，新建 / 拖拽 / 编辑都不会生效。请在终端重新运行 <code>pins ui</code>，服务恢复后此提示会自动消失。</div>
<div id="diagOverlay"><aside id="diag" role="dialog" aria-label="系统诊断"></aside></div>
<div id="toolPickScrim"></div>
<div id="ddMenu"></div>
<div id="filterMenu"></div>
<div id="tmMenu">
  <div class="tm-list" id="tmList"></div>
  <div class="tm-cal" id="tmCal"></div>
</div>
<main id="insights" aria-live="polite"></main><div id="ins-tip" class="ins-tip" hidden></div>
<div class="board" id="board"></div>
<div id="overlay"><div id="detail"></div></div>
<div id="docOverlay" aria-live="polite">
  <div class="doc-head">
    <nav class="doc-breadcrumb" aria-label="文档路径">
      <a class="doc-home" href="/" title="返回主页" aria-label="返回主页"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 11 9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M9 20v-6h6v6"/></svg></a>
      <span class="doc-ancestors"></span>
      <span class="doc-crumb-sep" aria-hidden="true">›</span>
      <div class="doc-title"><span class="doc-file-icon doc-file-icon-md" aria-hidden="true"></span><span class="doc-title-name">文档</span></div>
    </nav>
    <span class="doc-csv-meta" aria-live="polite"></span>
    <span class="doc-spacer"></span>
    <button class="doc-export" type="button" disabled><svg class="doc-action-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m0 0 4-4m-4 4-4-4"/><path d="M5 19h14"/></svg><span>导出 HTML</span></button>
    <button class="doc-reveal-current" type="button"><svg class="doc-action-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h7v7"/><path d="m13 3-8 8"/><path d="M11 9.5V13H3V5h3.5"/></svg><span>在 Finder 中显示</span></button>
    <a class="doc-raw" target="_blank" rel="noopener"><svg class="doc-action-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 2.5h5l3 3v8H4z"/><path d="M9 2.5v3h3M6.25 8h3.5M6.25 10.5h3.5"/></svg><span>查看原文</span></a>
  </div>
  <div class="doc-scroll"><div class="doc-page">
    <div class="doc-version-note" hidden></div>
    <article class="doc-content d-md"><div class="doc-loading">正在加载文档…</div></article>
  </div></div>
</div>
<div id="diagramOverlay" role="dialog" aria-modal="true" aria-label="Mermaid 图示大图预览">
  <div class="diagram-head">
    <div class="diagram-title">Mermaid 图示</div>
    <span class="diagram-spacer"></span>
    <div class="diagram-controls">
      <button type="button" data-diagram-zoom="out" aria-label="缩小">−</button>
      <span class="diagram-zoom-value" aria-live="polite">100%</span>
      <button type="button" data-diagram-zoom="in" aria-label="放大">＋</button>
      <button type="button" data-diagram-fit aria-label="适应窗口">适应</button>
      <button type="button" class="diagram-close" data-diagram-close aria-label="关闭大图预览">✕</button>
    </div>
  </div>
  <div class="diagram-viewport"><div class="diagram-zoom-stage"></div></div>
</div>
<div id="imageOverlay" role="dialog" aria-modal="true" aria-labelledby="imageOverlayTitle">
  <div class="image-head">
    <div class="image-meta">
      <div class="image-title" id="imageOverlayTitle">图片预览</div>
      <span class="image-counter" aria-live="polite"></span>
    </div>
    <div class="image-zoom-controls">
      <button type="button" data-image-zoom="out" aria-label="缩小图片">−</button>
      <span class="image-zoom-value" aria-live="polite" title="相对于适应窗口的缩放比例">100%</span>
      <button type="button" data-image-zoom="in" aria-label="放大图片">＋</button>
      <button type="button" data-image-size>原始尺寸</button>
    </div>
    <button type="button" class="image-close" data-image-close aria-label="关闭图片预览">✕</button>
  </div>
  <div class="image-viewport">
    <button type="button" class="image-nav image-prev" data-image-step="-1" aria-label="上一张图片">‹</button>
    <div class="image-scroll"><div class="image-zoom-stage"><img class="image-preview" alt=""></div></div>
    <button type="button" class="image-nav image-next" data-image-step="1" aria-label="下一张图片">›</button>
  </div>
</div>
<div id="dbOverlay"><div id="dbPanel">
  <div class="db-title" id="dbTitle">选择目录</div>
  <div class="db-path"><button class="db-up" title="上一级">↑</button><input class="db-in" id="dbPathInp"></div>
  <div class="db-list" id="dbList"></div>
  <div class="db-foot"><button class="db-new">＋ 新建文件夹</button><span class="db-hint" id="dbHint"></span><span class="db-foot-spacer"></span>
    <button class="db-cancel">取消</button><button class="db-pick" id="dbPick">选择此目录</button></div>
</div></div>
<div id="taxOverlay"><div id="taxPanel">
  <div class="tax-head"><span>补充</span>
    <div class="tax-mode"><button data-m="edit">编辑</button><button data-m="split">分屏</button><button data-m="prev">预览</button></div>
    <div class="tax-actions"><button class="tax-max" title="最大化"></button>
    <span class="tax-div"></span>
    <button class="tax-close" title="收起（内容已同步）">✕</button></div></div>
  <div class="tax-body m-edit"><textarea class="tax-ta"></textarea><div class="tax-prev d-md"></div></div>
  <div class="tax-foot"></div>
</div></div>
<script>
let DATA={tasks:[],repos:[],repo_wts:{},cols:[],tag_types:[],tag_modules:[]};
let DOC_SOURCE=""; // 只在独立 Markdown 阅读页渲染期间设置，用于解析文档内相对图片路径
// 看板不再按「是不是主看板 / 有没有沙箱能力」拦截操作：任何 daemon 上的拖拽、
// 状态切换、唤起 / 恢复 / 切换 Agent 都照常发起，真做不到时由后端返回真实错误，
// 走详情页「Agent 启动失败」诊断面板。历史上这里先按端口、后按沙箱能力做过只读
// 门禁，但门禁文案假设「blocked ⇒ 我是预览面板、别处有健康主看板」——主看板自己
// 被沙箱内会话重启时该假设不成立，胶囊和「打开主看板」按钮全指向自身。
// 同步请求失败时的即时回退；后端 task.launch_error 是刷新后仍保留的权威状态。
const LAUNCH_FAIL=new Map();
// Agent 工具展示名映射：值域 = 后端 AGENT_TOOLS 的 key（available_tools 下发）
const TOOL_LBL={"claude-code-cli":"Claude Code CLI","claude-code":"Claude Code CLI",
  "claude-code-desktop":"Claude Code","codex-cli":"Codex CLI","codex-desktop":"Codex",
  "trae-cli":"trae-cli","traex":"trae-cli","traecli":"trae-cli",
  "agy-cli":"Antigravity CLI","agy-desktop":"Antigravity","agy":"Antigravity CLI",
  "antigravity":"Antigravity CLI","antigravity-cli":"Antigravity CLI"};
function toolLabel(t){return TOOL_LBL[t]||t;}
const TOOL_ICON_FILE={"claude-code-cli":"claude","claude-code":"claude","codex-cli":"codex",
  "trae-cli":"trae","traex":"trae","traecli":"trae",
  "agy-cli":"agy","agy-desktop":"agy","agy":"agy","antigravity":"agy","antigravity-cli":"agy"};
function toolPickImg(t){
  const s=(t||"").toLowerCase();
  const f=TOOL_ICON_FILE[t]||(s.includes("claude")?"claude":s.includes("codex")?"codex":(s==="agy"||s.startsWith("agy-")||s.includes("antigravity"))?"agy":"");
  return f?`<img class="tool-pick-img" src="/icons/${f}.png" alt="">`:"";
}
function toolPickLabel(t){return toolPickImg(t)+esc(toolLabel(t));}
// 筛选器记忆：变量本身是内存态，另存一份到 localStorage，刷新/重开浏览器不丢；URL 参数优先于记忆值
let SAVED={};try{SAVED=JSON.parse(localStorage.getItem("pins-filters")||"{}")||{};}catch(_){}
const QS=new URLSearchParams(location.search);
const DEFAULT_TIME_FILTER="__all";
let repoSel=SAVED.repo||"__all";
let statusSel=QS.get("status")||SAVED.status||"__all";
let kindSel=QS.get("kind")||SAVED.kind||"__all";
let prioSel=QS.get("prio")||SAVED.prio||"__all";
let tagSel=Array.isArray(SAVED.tags)?SAVED.tags.filter(Boolean):[];
let diagToolSel="__all"; // 诊断跳转的临时筛选，不持久化
let timeSel=QS.get("time")||SAVED.time||DEFAULT_TIME_FILTER,dateFrom=SAVED.dateFrom||"",dateTo=SAVED.dateTo||"";
let optionalOn=new Set(Array.isArray(SAVED.optionalOn)?SAVED.optionalOn:[]);
let searchQ=""; // 任务搜索：临时态，不入 localStorage，刷新即清
function saveFilters(){localStorage.setItem("pins-filters",JSON.stringify({repo:repoSel,status:statusSel,kind:kindSel,prio:prioSel,tags:tagSel,time:timeSel,dateFrom,dateTo,optionalOn:[...optionalOn].filter(k=>!FILTERS[k]?.internal)}));}
function localISO(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");}
function daysAgo(n){return localISO(new Date(Date.now()-n*864e5));}
// 时间项 → 具体起止日期（ISO 日）：预设的右值都是今天；「全部」左值取第一张卡片的日期
const TIME_OPTS=[["__all","全部"],["today","今天"],["d3","最近三天"],["week","本周"],["w1","最近一周"],["biweek","最近双周"],["month","本月"],["custom","自定义"]];
function timeRange(sel){
  const today=daysAgo(0);
  if(sel==="today")return[today,today];
  if(sel==="d3")return[daysAgo(2),today];
  if(sel==="week")return[daysAgo((new Date().getDay()+6)%7),today];
  if(sel==="w1")return[daysAgo(6),today];
  if(sel==="biweek")return[daysAgo(13),today];
  if(sel==="month")return[today.slice(0,8)+"01",today];
  if(sel==="custom")return[dateFrom,dateTo];
  const ds=DATA.tasks.map(t=>(t.updated||t.created||"").slice(0,10)).filter(Boolean);
  return[ds.length?ds.reduce((a,b)=>a<b?a:b):"",today];
}
function inTime(t){
  if(timeSel==="__all")return true;
  const u=(t.updated||t.created||"").slice(0,10); // 存量任务缺 updated 时回退 created；截到日避免排除上界当天
  if(!u)return false;
  const[f,e]=timeRange(timeSel);
  return(!f||u>=f)&&(!e||u<=e);
}
function timeHint(){
  const md=s=>s?s.slice(5).replace("-","/"):"";
  const[f,e]=timeRange(timeSel);
  if(!f&&!e)return"";
  if(f&&f===e)return md(f); // 单日范围（如「今天」）只显示一个日期
  if(f&&!e)return md(f)+" 起"; // 自定义只点了起点、终点待选
  if(!f&&e)return "至 "+md(e);
  return md(f)+" - "+md(e);
}
const PClass={P0:"p0",P1:"p1",P2:"p2",P3:"p3"};
const STATUS_PILL={idea:"st-idea",backlog:"st-backlog",doing:"st-doing",done:"st-done",archived:"st-archived"};
const STATUS_ICON={
  idea:`<svg class="ic" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="#8b7bb8"/></svg>`,
  backlog:`<svg class="ic" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="#6b8cb5"/></svg>`,
  doing:`<svg class="ic" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="#c89b3c"/></svg>`,
  done:`<svg class="ic" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="#6b9b7a"/></svg>`,
  archived:`<svg class="ic" viewBox="0 0 8 8" aria-hidden="true"><circle cx="4" cy="4" r="4" fill="#a8a6a1"/></svg>`,
};
function typeIcon(path,width="1.7"){
  return `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}
const TAG_TYPE_ICON={
  research:typeIcon('<circle cx="6.5" cy="6.5" r="4.2"/><path d="M9.6 9.6 13.4 13.4"/><path d="M12.55 1.3l.62 1.63 1.63.62-1.63.62-.62 1.63-.62-1.63-1.63-.62 1.63-.62.62-1.63Z"/>'),
  design:typeIcon('<path d="M4.77 2.43 8.07 5.73 5.73 8.07 2.43 4.77Z"/><path d="M10.27 7.93 13.57 11.23 11.23 13.57 7.93 10.27Z"/><path d="M3.54 10.34 11.54 2.34 13.66 4.46 5.66 12.46 2.4 13.6Z"/>','1.5'),
  feature:typeIcon('<rect x="1.7" y="1.7" width="12.6" height="12.6" rx="2.2"/><path d="M8 1.7v2.15a1.7 1.7 0 1 1 0 3.4v6.75"/><path d="M1.7 8h2.15a1.7 1.7 0 1 0 3.4 0h7.05"/>'),
  bug:typeIcon('<ellipse cx="8" cy="9.05" rx="3.6" ry="4.6"/><path d="M8 4.5v9.1M6.2 4.9 4.9 1.9M9.8 4.9l1.3-3M4.5 6.5 2.2 5.2M4.4 9.1H1.9M4.8 11.7 2.7 13.3M11.5 6.5l2.3-1.3M11.6 9.1h2.5M11.2 11.7l2.1 1.6"/>'),
  perf:typeIcon('<path d="M1.9 12.9a6.5 6.5 0 1 1 12.2 0M8 1.3v1.8M1.9 9.2h1.8M12.3 9.2h1.8M3.55 4.75l1.35 1.35M12.45 4.75 11.1 6.1M8 12.75 11.9 6.8"/><circle cx="8" cy="12.8" r="1.15" fill="currentColor" stroke="none"/>'),
  arch:typeIcon('<rect x="6" y="1.3" width="4" height="3.5" rx=".8"/><rect x="1.1" y="11.2" width="4" height="3.5" rx=".8"/><rect x="6" y="11.2" width="4" height="3.5" rx=".8"/><rect x="10.9" y="11.2" width="4" height="3.5" rx=".8"/><path d="M8 4.8v3.4M3.1 11.2V8.2h9.8v3M8 8.2v3"/>'),
};
function tagTypeDef(name){return (DATA.tag_types||[]).find(item=>item.name===name)||null;}
function tagChipHTML(name,extra="",button=false,size="sm",attrs=""){
  const type=tagTypeDef(name),icon=type?(TAG_TYPE_ICON[type.icon]||""):"";
  const cls=`chip ${size} task-tag${type?" type":" module"}${extra?" "+extra:""}`;
  return button?`<button type="button" class="${cls}" data-tag="${esc(name)}"${attrs?" "+attrs:""}>${icon}${esc(name)}</button>`:
    `<span class="${cls}">${icon}${esc(name)}</span>`;
}
function tagSelectionValue(){return tagSel.length?tagSel.join("\u001f"):"__all";}
function tagSelectionFromValue(value){return value==="__all"?[]:String(value||"").split("\u001f").filter(Boolean);}
function tagFilterMatch(t,value){
  const selected=tagSelectionFromValue(value),types=selected.filter(tagTypeDef),modules=selected.filter(x=>!tagTypeDef(x));
  const actual=new Set(t.tags||[]);
  return (!types.length||types.some(x=>actual.has(x)))&&(!modules.length||modules.some(x=>actual.has(x)));
}
function toggleTagFilter(name){
  tagSel=tagSel.includes(name)?tagSel.filter(x=>x!==name):tagSel.concat(name);
  saveFilters();renderPills();render();
}
// AI 工具品牌小徽标（品牌色 + 字符，非官方 logo）
// 品牌图标与第三方权利边界见 THIRD_PARTY_NOTICES.md。
const TOOL_IMG={claude:"claude",codex:"codex",trae:"trae",agy:"agy"};
// 运行端图标：桌面（显示器）/ 终端（命令行）
const SURFACE_ICON={
  desktop:`<svg class="sfc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/></svg>`,
  cli:`<svg class="sfc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 9l3 3-3 3M13 15h5"/></svg>`,
};
function parseTool(owner){
  const s=(owner||"").toLowerCase();
  if(!s) return null;
  let brand="",label=owner;
  if(["trae-cli","traex","traecli"].includes(s)){brand="trae";label="trae-cli";}
  else if(s.includes("claude")){brand="claude";label="Claude Code";}
  else if(s.includes("codex")){brand="codex";label="Codex";}
  else if(s==="agy"||s.startsWith("agy-")||s.includes("antigravity")){brand="agy";label="Antigravity";}
  let surface="";
  if(["trae-cli","traex","traecli"].includes(s))surface="cli";
  else if(/desktop|app/.test(s))surface="desktop";
  else if(/cli|terminal|term/.test(s))surface="cli";
  return {brand,surface,label};
}
function toolChip(owner){
  const t=parseTool(owner);
  if(!t) return "";
  const sfc=t.surface?SURFACE_ICON[t.surface]:"";
  const brd=(t.brand&&TOOL_IMG[t.brand])?`<img class="tbimg" src="/icons/${TOOL_IMG[t.brand]}.png" alt="">`:"";
  const sl=t.surface==="desktop"?"桌面端":(t.surface==="cli"?"CLI":"");
  if(!sfc&&!brd) return "";
  const tip=(t.label||owner)+(sl?" · "+sl:"");
  // 顺序：先应用图标，再运行端图标
  return `<span class="toolx" title="${esc(tip)}">${brd}${sfc}</span>`;
}
async function api(path,body,extra,onHeaders){
  const opt=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};
  if(extra)Object.assign(opt,extra);
  let r;
  try{r=await fetch(path,opt);}
  catch(e){
    // 回环地址上连接失败几乎只有一个原因：服务没了。记一次失联并立刻补拍一次心跳
    // 确认——服务真退出时失联提示条 ~1s 内弹出，不用等下一个心跳周期；若只是热重载
    // 的瞬断，补拍的心跳成功即清零计数，不会误弹。错误原样抛回调用方，行为不变。
    onHbError();beat();throw e;
  }
  if(onHeaders)onHeaders();
  if(onHeaders&&!r.ok)throw new Error("HTTP "+r.status);
  return r.json();
}
let toolRequest=null,toolExpiry=0,toolStatus="idle",toolCheckedAt=0;
let reloadTools=performance.getEntriesByType("navigation")[0]?.type==="reload";
function applyToolSnapshot(result){
  DATA.available_tools=result.available_tools;
  toolCheckedAt=result.tool_checked_at;
  toolStatus=result.tool_status;
  toolExpiry=performance.now()+result.tool_ttl*1000;
}
function detectTools(force=false){
  if(toolRequest)return toolRequest;
  if(!force&&!reloadTools&&toolStatus==="ready"&&performance.now()<toolExpiry)
    return Promise.resolve(DATA.available_tools);
  const refresh=force||reloadTools;
  reloadTools=false;toolStatus="loading";
  toolRequest=api("/api/agent-tools"+(refresh?"?refresh=1":"")).then(result=>{
    if(!Array.isArray(result.available_tools))throw Error("工具检测失败");
    if(result.tool_status==="error"&&!result.tool_checked_at)throw Error("工具检测失败");
    applyToolSnapshot(result);
  }).catch(()=>{toolStatus="error";toolExpiry=0;}).then(()=>{
    toolRequest=null;
    for(const form of document.querySelectorAll(".add-form"))form.dispatchEvent(new Event("toolupdate"));
    return DATA.available_tools||[];
  });
  return toolRequest;
}
function missingToolsMessage(){
  return toolStatus==="error"?"工具检测失败，请重新检测":"未检测到可用的 AI 工具";
}
// 唤起终端 Agent：失败不再用 alert 打断，记进 LAUNCH_FAIL 让卡片常驻一个可点重试的错误角标
// 任务分支只在原电脑上：卡片、详情、切换工具等所有启动入口都在这里统一追问一次，
// 用户确认放弃原电脑未 push 的工作后带 fresh_branch 重发；取消则保留原失败回执。
function confirmFreshBranch(branch){
  return showTaskActionModal({title:"从主干重新开始？",
    body:`<div>本机和 origin 都没有 <code>${esc(branch||"任务分支")}</code>。将从主目录当前 HEAD 新建同名分支，原电脑上没 push 的改动不会出现在新分支里。</div>`+
      `<div style="margin-top:8px">如果原电脑还能用，先在那边 push 再重试可以保住这些改动。</div>`,
    confirmLabel:"从主干重新开始",danger:true});
}
async function launchAgent(id,action="execute",tool="",extra){
  let lr=await api("/api/launch",{id,action,tool,...(extra||{})});
  if(!lr.ok&&lr.fix==="fresh_branch"){
    const task=(DATA.tasks||[]).find(t=>t.id===id)||(curDetail&&curDetail.id===id&&curDetail.data)||{};
    if(await confirmFreshBranch(task.branch||task.eff_branch)){
      // 重建分支 + worktree + 开终端要好几秒：确认后立刻进入「启动中」，不让页面干等。
      optimisticDetailLaunch(id,tool||task.launch_tool||task.owner_tool||"");
      lr=await api("/api/launch",{id,action,tool,...(extra||{}),fresh_branch:true});
    }
  }
  if(lr.ok)LAUNCH_FAIL.delete(id);
  else LAUNCH_FAIL.set(id,lr.msg||"启动失败");
  if(!lr.ok&&String(lr.msg).includes("可执行文件"))await detectTools(true);
  return lr;
}
// 改状态的统一出口。归档前置检查在后端：worktree 仍有未提交改动 / 未合入分支时
// /api/move 回 ok=false + archive_check，这里弹一次确认框，用户确认后带 confirm_dirty
// 重放（勾了「同时删除 worktree」再带 discard_worktree）。拖到折叠列、拖到普通列、
// 详情状态下拉和 done 卡「归档失败」四个入口都走这一条，不在各处分别塞检查。
// 取消时后端从未改过状态，调用方照常 load() 就回到原列；返回 msg 为空避免误 toast。
async function moveTask(id,status,extra){
  const r=await api("/api/move",Object.assign({id,status},extra||{}));
  if(r.ok||!r.archive_check)return r;
  const choice=await showArchiveBlockedModal(r.archive_check);
  if(!choice)return {ok:false,cancelled:true,msg:""};
  return api("/api/move",{id,status,confirm_dirty:true,discard_worktree:!!choice.discard});
}
function showArchiveBlockedModal(entries){
  const rows=(entries||[]).map(e=>{
    const facts=[];
    if(e.dirty)facts.push(e.dirty_count+" 项未提交改动");
    if(e.unmerged)facts.push("分支 "+e.branch+" 未合入主仓");
    return '<div class="archive-check-row"><code>'+esc(e.worktree_short||e.worktree)+'</code><span>'+esc(facts.join("、"))+'</span></div>';
  }).join("");
  const body='<div>worktree 里还有没落地的工作。归档后 Pins 不会自动清理这个目录，改动会一直留在里面。</div>'+
    '<div class="archive-check-list">'+rows+'</div>'+
    '<label class="archive-check-discard"><input type="checkbox" data-role="discard"><span>同时删除 worktree，丢弃这些改动和本地分支（不可恢复）</span></label>';
  return showTaskActionModal({title:"worktree 还有未落地的改动，仍要归档？",body,confirmLabel:"确认归档",
    collect:wrap=>({discard:!!wrap.querySelector('[data-role="discard"]').checked}),
    onMount:wrap=>{
      const box=wrap.querySelector('[data-role="discard"]'),btn=wrap.querySelector('[data-act="confirm"]');
      box.onchange=()=>{btn.classList.toggle("danger",box.checked);btn.classList.toggle("primary",!box.checked);btn.textContent=box.checked?"归档并删除 worktree":"确认归档";};
    }});
}
function toolBase(t){
  const s=(t||"").toLowerCase();
  if(["trae-cli","traex","traecli"].includes(s))return "trae-cli";
  if(["agy","agy-cli","agy-desktop","antigravity","antigravity-cli","antigravity-desktop"].includes(s))return "agy";
  return s.replace(/-(desktop|cli|terminal|app)$/g,"");
}
function resumeTool(t){const b=toolBase(t);return b==="codex"?"codex-cli":b==="claude-code"?"claude-code-cli":b==="trae-cli"?"trae-cli":b==="agy"?"agy-cli":"";}
function detailRepoLaunchAnchor(){
  return document.getElementById("d-repo-pick")||document.getElementById("d-nav-workspace-pick")||
    document.getElementById("d-repo-value");
}
function detailToolLaunchAnchor(){
  return document.getElementById("d-agent-menu")||document.querySelector('#detail .s-grp[data-side-group="agent"]')||
    document.querySelector("#detail .d-side");
}
function launchGaps(t,tools){
  const gaps=[];
  if(!t.wt)gaps.push("repo");
  if(!t.owner_tool&&tools.length>=2)gaps.push("tool");
  return gaps;
}
function optimisticDetailLaunch(id,tool){
  // 卡片的「启动 Ns」计时也读 launch_at：不同步更新会沿用上次失败的时间，乱跳成几万分钟。
  const now=new Date(),pad=n=>String(n).padStart(2,"0");
  const launchAt=`${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
  const task=(DATA.tasks||[]).find(t=>t.id===id);
  if(task){task.launch_state="pending";task.launch_error="";task.launch_tool=tool||task.owner_tool||"";task.launch_at=launchAt;task.needs_tool=false;}
  render();
  if(!curDetail||curDetail.id!==id||!curDetail.data)return;
  const d={...curDetail.data,launch_state:"pending",launch_error:"",launch_tool:tool||curDetail.data.owner_tool||"",launch_at:launchAt,needs_tool:false};
  openDetail(id,{data:d});
}
// 全新执行和重启共用一个选择器；选择结果由后端在真正建立会话时写回 owner_tool。
async function pickToolAndLaunch(id,anchor,action="execute",tools=null,title="选择 AI 工具",surface="card",flow=null,menuOptions={}){
  // 卡片入口保留聚焦卡片的模态样式；详情入口留在详情侧栏原按钮处，和「恢复/切换」
  // 下拉的位置及尺寸一致，不要在详情完成上一步后突然跳到背后的卡片上。
  const inDetail=surface==="detail";
  const fallback=inDetail?detailToolLaunchAnchor():
    document.querySelector(`.card[data-id="${id}"]`);
  const el=anchor&&anchor.isConnected?anchor:fallback;
  const candidates=tools||await detectTools();
  if(!candidates.length){toast(missingToolsMessage());if(flow)flow.cancel();return;}
  openMenu(inDetail?"detail-tool-pick":"tool-pick",el||document.body,
    candidates.map(t=>[t,inDetail?`<span class="session-tool">${toolPickLabel(t)}</span>`:toolPickLabel(t)]),"",
    async v=>{if(flow)flow.finish();if(inDetail&&action==="execute")optimisticDetailLaunch(id,v);
      const lr=await launchAgent(id,action,v);
      toast(lr.ok?(action==="execute"?"✓ 正在重新执行":"✓ 已唤起"):("⚠ "+(lr.msg||"启动失败")));
      await load();if(curDetail&&curDetail.id===id)openDetail(id);},title,
    {...(flow?{onDismiss:flow.cancel}:{}),...(inDetail?{actionMenu:true,actionLabel:"启动 ↵"}:{}),...menuOptions});
}
// 「项目」字段与缺少工作区时的启动入口共用同一组选项，避免一处先列已有仓库、
// 另一处却直接跳进本机目录浏览器，产生两套不一致的选择体验。
let REPO_OPTIONS_IN_FLIGHT=null,REPO_OPTIONS_READY=false;
async function refreshRepoOptions(){
  if(REPO_OPTIONS_IN_FLIGHT)return REPO_OPTIONS_IN_FLIGHT;
  REPO_OPTIONS_IN_FLIGHT=api("/api/repos").then(r=>{
    DATA.repos=Array.isArray(r.repos)?r.repos:[];
    DATA.repo_wts=r.repo_wts||{};
    REPO_OPTIONS_READY=true;
  });
  try{await REPO_OPTIONS_IN_FLIGHT;}
  finally{REPO_OPTIONS_IN_FLIGHT=null;}
}
function repoPickItems({allowNone=true,browseLabel="选择仓库…",actionLabel=""}={}){
  const items=(allowNone?[["__none","无"]]:[])
    .concat((DATA.repos||[]).map(r=>[r,esc(r),actionLabel]));
  return items.concat([["__browse",browseLabel,""]]);
}
function repoLabelForWorktree(wt){
  const known=Object.entries(DATA.repo_wts||{}).find(([,path])=>path===wt);
  if(known)return known[0];
  const parts=(wt||"").replace(/[\\/]+$/,"").split(/[\\/]/);
  return parts[parts.length-1]||shortPath(wt);
}
// 「项目」字段与启动恢复共用完整的项目选择器：同一菜单、同一仓库名→工作区解析、
// 同一目录浏览兜底。两处只有选中后的业务回调不同。
async function openProjectPicker(key,anchor,current,onPick,browseTitle="选择仓库",options={}){
  // 普通入口只在真正打开选择器时取排序；拖拽启动会在 dragstart 预取，松手后复用
  // 同一页内的结果。页面加载和普通看板刷新仍不预热。
  ddFor=key;
  try{if(!options.preferPrefetched||!REPO_OPTIONS_READY)await refreshRepoOptions();}
  catch(_){if(ddFor===key)closeDD("replace");toast("⚠ 仓库列表加载失败，请重试");
    if(options.onDismiss)options.onDismiss();return;}
  if(ddFor!==key||!anchor.isConnected){if(options.onDismiss)options.onDismiss();return;}
  const items=repoPickItems(options);
  if(options.allowNone===false&&(DATA.repos||[]).length===0){
    closeDD("replace");
    openDirBrowser(onPick,browseTitle,{onDismiss:options.onDismiss});return;
  }
  openMenu(key,anchor,items,current,async v=>{
    if(v==="__none")return;
    if(v==="__browse"){
      openDirBrowser(onPick,browseTitle,{onDismiss:options.onDismiss});
      return;
    }
    const wt=(DATA.repo_wts||{})[v]||"";
    if(!wt){toast("⚠ 找不到该仓库的工作区");if(options.onDismiss)options.onDismiss();return;}
    await onPick(wt);
  },options.title||"",options);
}
// doing 卡缺少工作区时的原地恢复：先弹出与详情「项目」字段相同的仓库下拉；
// 选已有仓库直接绑定，只有选择「选择仓库…」才进入本机目录浏览器。保存后进入
// 正常 execute 链路；已有/唯一工具直接启动，多工具且未预选时再让用户选工具。
async function pickWorkspaceAndLaunch(t,anchor,flow=null,detailTransition=false){
  const fromDetail=!!(anchor&&anchor.closest("#detail"));
  const tools=await detectTools();
  if(!tools.length){toast(missingToolsMessage());if(flow)flow.cancel();return;}
  const twoStep=(!!flow||detailTransition)&&!(t.launch_tool||t.owner_tool)&&tools.length>1;
  const saveAndLaunch=async wt=>{
    const saved=await api("/api/fields",{id:t.id,worktree:wt});
    if(!saved.ok){toast("⚠ "+(saved.msg||"工作区设置失败"));if(flow)flow.cancel();return;}
    LAUNCH_FAIL.delete(t.id);
    await load();
    const detailOpen=curDetail&&curDetail.id===t.id;
    if(detailOpen)await openDetail(t.id);
    const fresh=(DATA.tasks||[]).find(x=>x.id===t.id)||t;
    const preferred=fresh.launch_tool||fresh.owner_tool||(tools.length===1?tools[0]:"");
    // 详情重绘后「选择工作区并启动」按钮会消失；用刚写回的项目值作为下一步工具
    // 下拉的锚点，让连续操作始终停留在项目字段原位。
    const launchAnchor=fromDetail?detailToolLaunchAnchor():
      (document.querySelector(`.card[data-id="${t.id}"]`)||anchor);
    if(!preferred&&tools.length>1){
      pickToolAndLaunch(t.id,launchAnchor,"execute",tools,
        detailTransition?"选择 AI 工具 · 2/2":(fromDetail?"选择 AI 工具并启动":(twoStep?"选择 AI 工具 · 2/2":"选择 AI 工具")),
        fromDetail?"detail":"card",flow,detailTransition?{actionMenu:true,actionLabel:"启动 ↵"}:{});
      return;
    }
    if(flow)flow.finish();
    if(fromDetail)optimisticDetailLaunch(t.id,preferred);
    const lr=await launchAgent(t.id,"execute",preferred);
    toast(lr.ok?"✓ 工作区已设置，正在启动 Agent":("⚠ "+(lr.msg||"启动失败")));
    await load();if(detailOpen)openDetail(t.id);
  };
  const launchPicker=!!flow||detailTransition;
  openProjectPicker(flow?"drag-workspace-pick":(detailTransition?"detail-workspace-pick":"workspace-pick"),anchor,"__none",saveAndLaunch,
    detailTransition?(twoStep?"选择仓库 · 1/2":"选择仓库"):(flow?(twoStep?"选择仓库 · 1/2":"选择仓库"):`为 ${t.id} 选择仓库`),launchPicker?{
      allowNone:false,browseLabel:"选择其他目录…",spotlight:!!flow,actionMenu:detailTransition,
      actionLabel:twoStep?"":"启动 ↵",title:twoStep?"选择仓库 · 1/2":"选择仓库",
      onDismiss:flow?flow.cancel:null,preferPrefetched:!!flow
    }:{});
}
// 详情页把任务状态改成 doing 与拖拽进入 doing 是同一个「开始执行」意图：有工作区
// 就立即复用完整 execute 链路；没预选工具时先在详情侧栏原地选择。缺少工作区则只
// 保留 doing 状态，由详情里的「选择工作区并启动」面板继续接力。
async function launchDoingTaskFromDetail(id){
  const t=(DATA.tasks||[]).find(x=>x.id===id);
  if(!t)return false;
  const tools=await detectTools();
  if(!tools.length)return false;
  const gaps=launchGaps(t,tools);
  if(gaps[0]==="repo"){
    const anchor=detailRepoLaunchAnchor();
    if(anchor)pickWorkspaceAndLaunch(t,anchor,null,true);
    return !!anchor;
  }
  if(gaps[0]==="tool"){
    const anchor=detailToolLaunchAnchor();
    if(anchor)pickToolAndLaunch(id,anchor,"execute",tools,"选择 AI 工具","detail",null,{actionMenu:true,actionLabel:"启动 ↵"});
    return !!anchor;
  }
  const tool=t.owner_tool||tools[0]||"";
  optimisticDetailLaunch(id,tool);
  const lr=await launchAgent(id,"execute",tool);
  toast(lr.ok?"✓ 正在启动 Agent":("⚠ "+(lr.msg||"启动失败")));
  await load();if(curDetail&&curDetail.id===id)openDetail(id);
  return true;
}
// 调用方刚同步重绘完（render / load），这里立刻读目标卡的真实终点做 FLIP；它不一定在列顶。
// 必须在同一帧里挂上起始位移：先等一帧再动画，终点会先露面、再瞬移回起点飞回来。
async function animateCardIntoPlace(id,fromRect){
  let el=document.querySelector(`.card[data-id="${id}"]`);
  if(!el||!fromRect||matchMedia("(prefers-reduced-motion: reduce)").matches)return el;
  const to=el.getBoundingClientRect(),dx=fromRect.left-to.left,dy=fromRect.top-to.top;
  if(Math.abs(dx)<1&&Math.abs(dy)<1)return el;
  // 飞行途中要压在同列其它卡片之上：卡片都是 position:relative，DOM 里排在后面的
  // 兄弟卡按绘制顺序会盖住它，松手处在列中下部时整张卡被挡住、飞到列顶才冒出来，
  // 看起来就是「松手闪一下」（真实鼠标录屏逐帧确认）。
  el.style.zIndex="4";
  const anim=el.animate([
    {transform:`translate(${dx}px,${dy}px)`,boxShadow:"0 8px 24px rgba(20,23,28,.18)"},
    {transform:"translate(0,0)",boxShadow:"0 1px 2px rgba(20,23,28,.05)"}
  ],{duration:260,easing:"cubic-bezier(.2,.8,.2,1)"});
  try{await anim.finished;}catch(_){/* 重绘/取消动画时直接继续弹窗 */}
  el.style.zIndex="";
  // 动画期间如果心跳发现了更新的排序数据，原节点可能已被替换；返回当前最终卡。
  el=document.querySelector(`.card[data-id="${id}"]`);
  return el;
}
function cardRect(id){
  const el=document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);
  return el?el.getBoundingClientRect():null;
}
// 拖拽松手的乐观落列：改本地快照并立即重绘，服务端结果随后由 load() 校正。
// 作废在途/拖拽中延后的旧看板数据，免得它们晚一步落地把卡片画回原列。
// 列内顺序由后端按活跃时间倒序决定，刚挪动的任务排在最前。进入进行中时按缺口
// 预置「未启动」或「启动中」，避免空档里被判成「启动失败」。
function optimisticMoveCard(id,status){
  const tasks=DATA.tasks||[],i=tasks.findIndex(t=>t.id===id);
  if(i<0)return;
  const t=tasks[i],from=t.status;
  // 让位的卡片也要过渡：目标列里原本在落点的卡被挤到下一格、源列里源卡下面的卡补位，
  // 重绘是瞬间的，不做 FLIP 就是邻卡瞬移——落点在列顶时最明显。
  const before=new Map();
  document.querySelectorAll(`.col-body[data-status="${status}"] .card,.col-body[data-status="${from}"] .card`).forEach(el=>{
    if(el.dataset.id!==id)before.set(el.dataset.id,el.getBoundingClientRect());
  });
  t.status=status;
  const tools=DATA.available_tools||[];
  if(status==="doing"&&!t.wt)t.needs_workspace=true;
  else if(status==="doing"&&!t.owner_tool&&tools.length>=2)t.needs_tool=true;
  else if(status==="doing"){
    const now=new Date(),pad=n=>String(n).padStart(2,"0");
    Object.assign(t,{launch_state:"pending",launch_error:"",launch_tool:t.owner_tool||tools[0]||"",needs_tool:false,
      launch_at:`${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`});
  }
  tasks.splice(i,1);tasks.unshift(t);
  // 乐观落列本身就是最新状态：在途的旧刷新一律作废
  BOARD_APPLIED_SEQ=++BOARD_LOAD_SEQ;PENDING_DRAG_BOARD_DATA=null;
  render();
  if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;
  for(const [cid,old] of before){
    const el=document.querySelector(`.card[data-id="${CSS.escape(cid)}"]`);if(!el)continue;
    const now=el.getBoundingClientRect(),dx=old.left-now.left,dy=old.top-now.top;
    if(Math.abs(dx)<1&&Math.abs(dy)<1)continue;
    el.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:"translate(0,0)"}],
      {duration:260,easing:"cubic-bezier(.2,.8,.2,1)"});
  }
}
function draggedStartFlow(id,origin){
  let finished=false,reverting=false;
  const label=((DATA.cols||[]).find(([status])=>status===origin)||[])[1]||origin;
  return {
    finish(){finished=true;},
    cancel:async()=>{
      if(finished||reverting)return;
      reverting=true;
      const live=document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);
      const fromRect=live?live.getBoundingClientRect():null;
      const r=await api("/api/move",{id,status:origin});
      if(!r.ok){reverting=false;toast("⚠ "+(r.msg||"无法退回"+label));return;}
      finished=true;await load();await animateCardIntoPlace(id,fromRect);
      toast("✓ 已退回"+label);
    }
  };
}
function nowHMS(){const d=new Date();return [d.getHours(),d.getMinutes(),d.getSeconds()].map(n=>String(n).padStart(2,"0")).join(":");}
function applyBoardData(data){
  // repo 选项独立按需加载；普通 `/api/tasks` 刷新不能清掉本页已取得的内存结果。
  const repos=DATA.repos||[],repoWts=DATA.repo_wts||{};
  const priorTools=DATA.available_tools;
  DATA=data;
  if(!toolRequest&&data.tool_checked_at>toolCheckedAt){
    applyToolSnapshot(data);
    for(const form of document.querySelectorAll(".add-form"))form.dispatchEvent(new Event("toolupdate"));
  }
  else if(priorTools)DATA.available_tools=priorTools;
  DATA.repos=repos;DATA.repo_wts=repoWts;
  // 拉数据顺手对齐版本号：否则本地版本号永远停在旧值，看板自己发起的每次写入
  // 都会在心跳里被判成「数据变了」，白白多触发一次全量重拉。只往上取，避免被
  // 心跳里那个更早读到的旧版本号回退。
  stampTasksVersion(data&&data.tasks_version);
  const g=document.getElementById("gen");
  g.textContent="更新于 "+nowHMS();
  renderPills();
  render();
  // 任务数据变了，搜索命中可能过时（新卡片命中、旧卡片被改得不再命中）：
  // 正文只在服务端，本地无法重算，重发一次搜索。只在搜索框有内容时发生。
  if(searchQ)requestSearch();
}
// 心跳/切回页面触发的 load() 可能在用户按下卡片前已经发出：只在请求发起时检查
// isBoardBusy() 不够，请求若恰好在 dragstart 之后返回，render() 会把正在拖的 DOM
// 整棵替换掉，原生拖拽就会半途取消。把这次结果留到 dragend 再落。
// 乱序只按「比已落地的更新」判定，不要求是最后发出的那次：高负载下创建后的 load()
// 先返回、心跳随后发出的那次迟迟不回，旧规则会把前者当过期丢掉，新卡片要等后者
// 返回甚至刷新页面才出现。心跳在发请求前就确认了版本号，请求失败时记下
// BOARD_LOAD_FAILED，让下一拍心跳重试，否则看板会一直停在旧快照。
let BOARD_LOAD_SEQ=0,BOARD_APPLIED_SEQ=0,PENDING_DRAG_BOARD_DATA=null,BOARD_LOAD_FAILED=false;

function finishBoardLoad(seq,data){
  if(seq<=BOARD_APPLIED_SEQ)return false;
  if(document.querySelector(".dragging")){
    if(!PENDING_DRAG_BOARD_DATA||seq>PENDING_DRAG_BOARD_DATA.seq)PENDING_DRAG_BOARD_DATA={seq,data};
    return false;
  }
  BOARD_APPLIED_SEQ=seq;PENDING_DRAG_BOARD_DATA=null;applyBoardData(data);return true;
}
function flushPendingDragBoardData(){
  const p=PENDING_DRAG_BOARD_DATA;
  if(!p||document.querySelector(".dragging"))return false;
  PENDING_DRAG_BOARD_DATA=null;
  if(p.seq<=BOARD_APPLIED_SEQ)return false;
  BOARD_APPLIED_SEQ=p.seq;applyBoardData(p.data);return true;
}
async function load(trace=null){
  if(IS_INSIGHTS)return loadInsights();
  const seq=++BOARD_LOAD_SEQ;
  let data;
  try{
    if(trace){
      trace.mark("refresh");
      data=await api("/api/tasks",null,{headers:{"X-Pins-Create":trace.op}},()=>trace.mark("headers"));
      trace.mark("parsed");
      if(!Array.isArray(data?.tasks))throw new Error("Invalid board snapshot");
    }else data=await api("/api/tasks");
  }catch(e){BOARD_LOAD_FAILED=true;throw e;}
  BOARD_LOAD_FAILED=false;
  finishBoardLoad(seq,data);
}
// 详情页保存后的统一刷新：/api/tasks 和 /api/task 都要全量扫描任务目录，串行 await
// 会让每次保存等两次往返。先把详情请求发出去再 await load()，两条并行，耗时收敛到
// 较慢的那一条。
async function loadWithDetail(id){
  const pending=api("/api/task?id="+encodeURIComponent(id));
  await load();
  await openDetail(id,{data:await pending});
}
// 底部 toast 是看板唯一的轻量回执出口，按语义分三档停留时长：
//   ok   ✓ 成功回执，扫一眼确认即可
//   info 中性提示，要读完一句话
//   warn ⚠ 失败或需要用户处理，最长
// 不传 kind 时按文案前缀推断，历史调用点（大多已经手拼 "✓ " / "⚠ "）无需逐个改签名。
// 停留时长再按文案长度补时：服务端回执常把失败原因整句带回来，固定 1.6s 读不完。
const TOAST_BASE={ok:2600,info:3400,warn:5000};
const TOAST_MAX=9000;
const TOAST_ACT_MIN=8000;
let toastTimer=null;
function toastKind(msg){
  const s=String(msg==null?"":msg);
  if(s.startsWith("⚠"))return "warn";
  if(s.startsWith("✓"))return "ok";
  return "info";
}
function toast(msg,kind,action){
  const t=document.getElementById("toast");
  const text=String(msg==null?"":msg);
  const k=TOAST_BASE[kind]?kind:toastKind(text);
  t.textContent=text;  // 同时清掉上一条回执遗留的动作按钮
  t.classList.toggle("has-act",!!action);
  if(action){
    const b=document.createElement("button");
    b.className="toast-act";b.type="button";b.textContent=action.label;
    b.onclick=()=>{clearTimeout(toastTimer);t.classList.remove("show");action.onClick();};
    t.appendChild(b);
  }
  t.classList.toggle("warn",k==="warn");
  t.classList.add("show");
  let ms=Math.min(TOAST_MAX,TOAST_BASE[k]+Math.max(0,text.length-14)*70);
  if(action)ms=Math.max(ms,TOAST_ACT_MIN);
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove("show"),ms);
}
// 手动刷新：按钮转圈 + 完成后 toast，至少转 350ms 让反馈可感知
async function manualRefresh(){
  const b=document.getElementById("btnRefresh");
  if(b.disabled)return;
  b.disabled=true;b.classList.add("loading");
  const t0=Date.now();
  try{
    if(!IS_INSIGHTS)await detectTools(true);
    const loaded=await load();
    if(IS_INSIGHTS&&loaded===false)throw new Error("insights unavailable");
    await new Promise(r=>setTimeout(r,Math.max(0,350-(Date.now()-t0))));
    toast("✓ 已刷新");
  }catch(e){toast("⚠ 刷新失败，请重试");}
  finally{b.disabled=false;b.classList.remove("loading");}
}
// 顶部筛选器注册表：pinned 决定常驻/可选，type 决定胶囊交互；新增项不再改布局代码。
function toggleFilter(key){
  return {get:()=>optionalOn.has(key)?"__on":"__all",
    set:v=>{if(v==="__all")optionalOn.delete(key);else optionalOn.add(key);}};
}
const FILTERS={
  repo:{label:"仓库",pinned:true,type:"select",get:()=>repoSel,set:v=>repoSel=v,
    opts:()=>[["__all","全部"],["__none","未分配"]].concat(DATA.repos.map(r=>[r,r])),
    // 灵感尚未绑定仓库，仓库筛选只约束普通任务；否则用户选中过仓库后会把灵感入口整体藏掉。
    test:(t,v)=>t.is_idea||(v==="__none"?!t.repo:t.repo===v)},
  status:{label:"状态",pinned:true,type:"select",get:()=>statusSel,set:v=>statusSel=v,
    opts:()=>[["__all","全部"]].concat(DATA.cols.map(([s,l])=>[s,l])),
    dot:v=>STATUS_ICON[v]||"",test:(t,v)=>cardColumnStatus(t)===v},
  tags:{label:"标签",pinned:true,type:"tags",get:()=>tagSelectionValue(),set:v=>tagSel=tagSelectionFromValue(v),
    test:(t,v)=>tagFilterMatch(t,v)},
  time:{label:"时间",pinned:true,type:"range",defaultValue:DEFAULT_TIME_FILTER,get:()=>timeSel,
    set:v=>{timeSel=v;tmPend=false;if(v!=="custom"){dateFrom="";dateTo="";}},
    opts:()=>TIME_OPTS,test:t=>inTime(t)},
  prio:{label:"优先级",pinned:false,type:"select",get:()=>prioSel,set:v=>prioSel=v,
    opts:()=>[["__all","全部"],["P0","P0"],["P1","P1"],["P2","P2"],["P3","P3"]],
    dot:v=>PColor[v]?`<span class="pdot" style="background:${PColor[v]}"></span>`:"",
    ph:'<span class="pdot" style="background:transparent"></span>', // 「全部」用透明色点占位对齐
    clr:v=>PColor[v]||"",test:(t,v)=>t.priority===v},
  kind:{label:"分类",pinned:false,type:"select",get:()=>kindSel,set:v=>kindSel=v,
    opts:()=>[["__all","全部"],["parent","父任务"],["child","子任务"],["independent","独立任务"]],
    test:(t,v)=>taskKind(t)===v},
  // 诊断面板「查看受影响任务」跳转专用的临时筛选：internal 不进「更多筛选」菜单、
  // 不计入漏斗角标、不持久化，只在跳转后以胶囊形式出现，✕ 即整体撤掉。
  diagTool:{label:"受影响工具",pinned:false,internal:true,type:"select",get:()=>diagToolSel,set:v=>diagToolSel=v,
    opts:()=>[["__all","全部"]].concat(Object.entries(TOOL_LBL)),
    test:(t,v)=>t.owner_tool===v&&(t.status==="doing"||t.status==="backlog")},
  anomaly:{label:"异常任务",pinned:false,type:"toggle",...toggleFilter("anomaly"),
    test:t=>!t.is_idea&&cardAnomaly(t)},
  worktree:{label:"占用 worktree",pinned:false,type:"toggle",...toggleFilter("worktree"),
    test:t=>!!t.worktree_live},
};
function defaultFilterValue(f){return f.defaultValue||"__all";}
const OPTIONAL_FILTERS=Object.keys(FILTERS).filter(k=>!FILTERS[k].pinned);
const MENU_FILTERS=OPTIONAL_FILTERS.filter(k=>!FILTERS[k].internal);
// 丢弃旧注册项；URL/历史值已生效但开关缺失时自动恢复胶囊，杜绝隐藏筛选继续生效。
optionalOn=new Set([...optionalOn].filter(k=>MENU_FILTERS.includes(k)));
for(const key of OPTIONAL_FILTERS){const f=FILTERS[key];if(f.type!=="toggle"&&f.get()!=="__all")optionalOn.add(key);}
const IC_X='<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>';
const IC_TRASH='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V4h6v3M6 7l1 13a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-13M10 11v6M14 11v6"/></svg>';
const IC_PAPERCLIP='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>';
const IC_MORE='<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="2.5"/><circle cx="12" cy="12" r="2.5"/><circle cx="19" cy="12" r="2.5"/></svg>';
const IC_UNLINK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9.5 14.5-1 1a4 4 0 0 1-5.7-5.7l3-3a4 4 0 0 1 5.7 0"/><path d="m14.5 9.5 1-1a4 4 0 0 1 5.7 5.7l-3 3a4 4 0 0 1-5.7 0"/><path d="M8 12h8"/><path d="m4 4 16 16"/></svg>';
const IC_TAG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.59 13.41 11 3.83V3H4v7h.83l9.58 9.59a2 2 0 0 0 2.82 0l3.36-3.36a2 2 0 0 0 0-2.82Z"/><circle cx="7.5" cy="6.5" r="1"/></svg>';
const IC_TOOL='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="m8 9 3 3-3 3"/><path d="M14 15h3"/></svg>';
const IC_SEARCH='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/></svg>';
const IC_REVEAL='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h7v7"/><path d="m13 3-8 8"/><path d="M11 9.5V13H3V5h3.5"/></svg>';
const IC_READER='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 3h10l6 6v12H4z"/><path d="M14 3v6h6M8 13h8M8 17h6"/></svg>';
const IC_PREVIEW='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>';
const IC_LINK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.15 1.15"/><path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.15-1.15"/></svg>';
// 进度日志里「用户输入 / 处理」两段的角色小图标：人形=用户，芯片=AI 处理
const IC_ROLE_USER='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 4-6 8-6s8 2 8 6"/></svg>';
// 对话视图里「答复」的说话人图标：圆角头 + 两只实心圆眼 + 一根天线，13px 靛蓝（#6366f1 只用在这一处）。
const IC_ROLE_BOT='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5v3"/><rect x="3.5" y="7" width="17" height="13" rx="4"/><circle cx="9" cy="13" r="1.35" fill="currentColor" stroke="none"/><circle cx="15" cy="13" r="1.35" fill="currentColor" stroke="none"/></svg>';
const IC_IMG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M21 16l-5-5-8 8"/></svg>';
const IC_ROLE_PROC='<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/></svg>';
function filterPillHTML(key){
    const f=FILTERS[key],v=f.get(),on=f.type==="toggle"||v!==defaultFilterValue(f);
    if(key==="tags"){
      if(!on)return `<div class="pill" data-filter-key="tags"><span class="pl">标签</span>`+
        `<span class="pv">全部</span><span class="chev">${IC_CHEV}</span></div>`;
      const shown=tagSel.slice(0,3),rest=tagSel.length-shown.length;
      const txt=shown.map(tag=>{
        const type=tagTypeDef(tag),icon=type?(TAG_TYPE_ICON[type.icon]||""):"";
        return icon?`<span class="ti">${icon}${esc(tag)}</span>`:esc(tag);
      }).join("、");
      return `<div class="pill on" data-filter-key="tags" title="${esc(tagSel.join("、"))}">`+
        `<span class="pl">标签</span><span class="pv tv">${txt}</span>`+
        (rest?`<span class="pm">+${rest}</span>`:"")+
        `<button class="px" title="清除全部标签筛选">${IC_X}</button></div>`;
    }
    const o=f.opts?f.opts().find(o=>o[0]===v):null;
    let range="";
    if(key==="time"){
      // 「全部」也显示整体数据的时间跨度（第一张卡片 ~ 今天），与预设/自定义统一在同一胶囊里
      const h=timeHint();
      if(h)range=`<span class="pr">${esc(h)}</span>`;
    }
    const lb=esc(o?o[1]:v),cl=f.clr?f.clr(v):"",toggle=f.type==="toggle";
    return `<div class="pill${on?" on":""}" data-filter-key="${key}">`+
      (toggle?`<span class="pv">${esc(f.label)}</span>`:
        `<span class="pl">${esc(f.label)}</span><span class="pv">${f.dot?f.dot(v):""}${cl?`<span style="color:${cl}">${lb}</span>`:lb}</span>${range}`)+
      (on?`<button class="px" title="清除">${IC_X}</button>`:`<span class="chev">${IC_CHEV}</span>`)+`</div>`;
}
function renderFilterMenu(){
  document.getElementById("filterMenu").innerHTML='<div class="fm-title">更多筛选</div>'+MENU_FILTERS.map(key=>{
    const f=FILTERS[key],on=optionalOn.has(key);
    return `<div class="fm-row"><span>${esc(f.label)}</span><button class="fm-switch${on?" on":""}" type="button" data-filter-toggle="${key}" role="switch" aria-checked="${on}" aria-label="${esc(f.label)}"></button></div>`;
  }).join("");
}
// 筛选栏和看板一样每次 load() 都重画；筛选值没变时内容逐字符相同，直接跳过写入，
// 免得新建任务这种纯数据变化也把整条胶囊行拆了重建。
const PILLS_HTML={pinned:null,optional:null};
function setPillsHTML(id,key,html){
  if(PILLS_HTML[key]===html)return;
  PILLS_HTML[key]=html;document.getElementById(id).innerHTML=html;
}
function renderPills(){
  setPillsHTML("pinnedFilters","pinned",Object.keys(FILTERS).filter(k=>FILTERS[k].pinned).map(filterPillHTML).join(""));
  setPillsHTML("optionalFilters","optional",OPTIONAL_FILTERS.filter(k=>optionalOn.has(k)).map(filterPillHTML).join(""));
  const badge=document.getElementById("filterMoreBadge"),n=MENU_FILTERS.filter(k=>optionalOn.has(k)).length;
  badge.textContent=n;badge.classList.toggle("show",n>0);
  if(document.getElementById("filterMenu").classList.contains("show")){renderFilterMenu();positionFilterMenu();}
  const any=Object.values(FILTERS).some(f=>f.get()!==defaultFilterValue(f))||!!searchQ;
  document.getElementById("resetFilters").style.display=any?"inline":"none";
}
// 菜单点击会先 closeDD()，再用 setTimeout 把异步 pick 推迟到本轮事件冒泡结束后。
// 这段间隙和后续 API 请求期间 ddFor 都是空；若心跳恰好看到 tasks_version 变化，
// 会把详情重绘掉，状态→doing 后刚弹出的工具选择/启动动作也可能随之丢失。
// 单独记录仍在派发的菜单动作，让看板与详情自动刷新等整个 pick 事务真正结束。
let ddFor=null,ddPick=null,DD_ON_DISMISS=null,DD_SPOTLIGHT=false,MENU_PICK_IN_FLIGHT=0;
function positionPicker(anchor){
  if(!anchor||!anchor.isConnected)return;
  const m=document.getElementById("ddMenu"),r=anchor.getBoundingClientRect(),margin=8,mw=m.offsetWidth,mh=m.offsetHeight;
  const left=Math.max(margin,Math.min(r.left,window.innerWidth-mw-margin));
  let top=r.bottom+6;if(top+mh>window.innerHeight-margin)top=Math.max(margin,r.top-mh-6);
  m.style.left=left+"px";m.style.top=top+"px";
}
function openTagPicker(key,anchor,initial,mode,onChange){
  const m=document.getElementById("ddMenu");
  ddFor=key;ddPick=null;m.className="tag-picker show";
  let selected=[...(initial||[])],query="",busy=false,focusName=null,firstRender=true;
  const allowCreate=mode!=="filter",typeSingleSelect=mode!=="filter";
  const selectedHas=name=>selected.includes(name);
  const currentAnchor=()=>anchor&&anchor.isConnected?anchor:(key==="tags"?document.querySelector('[data-filter-key="tags"]'):null);
  const apply=async(name,isType)=>{
    if(busy)return;
    let next;
    if(isType&&typeSingleSelect){
      next=selected.filter(x=>!tagTypeDef(x));
      if(!selectedHas(name))next.unshift(name);
    }else next=selectedHas(name)?selected.filter(x=>x!==name):selected.concat(name);
    busy=true;
    try{
      const normalized=await onChange(next);
      selected=Array.isArray(normalized)?normalized:next;
      focusName=name;
      if(ddFor===key)renderPicker();
    }catch(err){toast("⚠ "+(err&&err.message?err.message:"标签保存失败"));}
    finally{busy=false;}
  };
  const clearAll=async()=>{
    if(busy||!selected.length)return;
    busy=true;
    try{
      const normalized=await onChange([]);
      selected=Array.isArray(normalized)?normalized:[];
      if(ddFor===key)renderPicker(true);
    }catch(err){toast("⚠ "+(err&&err.message?err.message:"标签保存失败"));}
    finally{busy=false;}
  };
  const renderPicker=(focusSearch=false)=>{
    if(ddFor!==key)return;
    const moduleItems=[...(DATA.tag_modules||[])];
    selected.filter(name=>!tagTypeDef(name)).forEach(name=>{
      if(!moduleItems.some(item=>item.name===name))moduleItems.push({name,count:0});
    });
    const needle=query.trim().toLocaleLowerCase(),matches=name=>!needle||name.toLocaleLowerCase().includes(needle);
    const typeItems=(DATA.tag_types||[]),allItems=typeItems.concat(moduleItems);
    const visibleTypes=typeItems.filter(item=>selectedHas(item.name)||matches(item.name));
    const visibleModules=moduleItems.filter(item=>selectedHas(item.name)||matches(item.name));
    const matchingCount=needle?allItems.filter(item=>matches(item.name)).length:allItems.length;
    const chip=(item,isType)=>{
      const on=selectedHas(item.name),empty=Number(item.count||0)===0&&!on,match=matches(item.name);
      const extra=`picker-chip${on?" on":""}${empty?" empty":""}`;
      const attrs=`data-name="${esc(item.name)}" data-type="${isType?"1":"0"}" data-match="${match?"1":"0"}"${empty?' disabled aria-disabled="true"':""}`;
      return tagChipHTML(item.name,extra,true,"lg",attrs);
    };
    const typeGroup=visibleTypes.length?`<div class="tag-picker-group"><div class="tag-picker-title">类型${typeSingleSelect?" · 单选":""}</div>`+
      `<div class="tag-picker-cloud">${visibleTypes.map(item=>chip(item,true)).join("")}</div></div>`:"";
    const createName=query.trim(),hasExact=createName&&allItems.some(item=>item.name.toLocaleLowerCase()===createName.toLocaleLowerCase());
    const createChip=allowCreate&&!hasExact?`<button type="button" class="chip lg new tag-picker-new" data-create-name="${esc(createName)}">`+
      (createName?`＋ 新建「${esc(createName)}」`:"＋ 新建标签")+`</button>`:"";
    const noMatch=needle&&matchingCount===0?'<div class="tag-picker-none">没有匹配的标签</div>':"";
    const moduleGroup=(visibleModules.length||allowCreate)?`<div class="tag-picker-group"><div class="tag-picker-title">模块</div>`+
      `<div class="tag-picker-cloud">${visibleModules.map(item=>chip(item,false)).join("")}${createChip}</div>`+
      (allowCreate?noMatch:"")+`</div>`:"";
    const filterNoMatch=!allowCreate?noMatch:"";
    const footer=mode==="filter"?`<div class="tag-picker-footer"><span>已选 ${selected.length} 个</span>`+
      `<button type="button" class="tag-picker-clear"${selected.length?"":" disabled"}>清空</button></div>`:"";
    m.innerHTML=`<label class="tag-search">${IC_SEARCH}<input class="tag-search-input" maxlength="32" autocomplete="off" placeholder="搜索标签" value="${esc(query)}"></label>`+
      `<div class="tag-picker-sep"></div>${typeGroup}${moduleGroup}${filterNoMatch}${footer}`;
    m.querySelectorAll(".picker-chip").forEach(row=>row.onclick=e=>{
      e.preventDefault();e.stopPropagation();apply(row.dataset.name,row.dataset.type==="1");
    });
    const create=m.querySelector(".tag-picker-new");if(create)create.onclick=e=>{
      e.preventDefault();e.stopPropagation();const name=create.dataset.createName.trim();
      if(name)apply(name,false);else m.querySelector(".tag-search-input")?.focus();
    };
    const clear=m.querySelector(".tag-picker-clear");if(clear)clear.onclick=e=>{e.preventDefault();e.stopPropagation();clearAll();};
    const input=m.querySelector(".tag-search-input");
    input.oninput=()=>{query=input.value;renderPicker(true);};
    input.onkeydown=e=>{
      if(e.key==="Enter"&&!isImeEnter(e)){
        e.preventDefault();const first=m.querySelector('.picker-chip[data-match="1"]:not(:disabled)');
        if(first)first.click();else if(allowCreate&&query.trim())apply(query.trim(),false);
      }else if(e.key==="Escape"){
        e.preventDefault();e.stopPropagation();
        if(query){query="";renderPicker(true);}else{closeDD();currentAnchor()?.focus();}
      }else if(e.key==="ArrowDown"){
        const first=m.querySelector(".picker-chip:not(:disabled),.tag-picker-new,.tag-picker-clear:not(:disabled)");
        if(first){e.preventDefault();first.focus();}
      }
    };
    const liveAnchor=currentAnchor();if(liveAnchor)positionPicker(liveAnchor);
    const focusTarget=focusName?[...m.querySelectorAll(".picker-chip")].find(row=>row.dataset.name===focusName):null;
    const shouldFocusSearch=focusSearch||firstRender||!focusTarget;
    focusName=null;firstRender=false;
    requestAnimationFrame(()=>{
      if(ddFor!==key)return;
      if(shouldFocusSearch){const field=m.querySelector(".tag-search-input");field?.focus();field?.setSelectionRange(field.value.length,field.value.length);}
      else focusTarget.focus();
    });
  };
  m.onkeydown=e=>{
    if(ddFor!==key||e.target.tagName==="INPUT")return;
    const rows=[...m.querySelectorAll(".picker-chip:not(:disabled),.tag-picker-new,.tag-picker-clear:not(:disabled)")];if(!rows.length)return;
    let i=Math.max(0,rows.indexOf(document.activeElement));
    if(e.key==="ArrowDown"){e.preventDefault();rows[(i+1)%rows.length].focus();}
    else if(e.key==="ArrowUp"){e.preventDefault();rows[(i-1+rows.length)%rows.length].focus();}
    else if(e.key==="Enter"){e.preventDefault();rows[i].click();}
    else if(e.key==="Escape"){
      e.preventDefault();
      if(query){query="";renderPicker(true);}else{closeDD();currentAnchor()?.focus();}
    }
  };
  renderPicker();
}
function closeDD(reason="dismiss"){
  const onDismiss=DD_ON_DISMISS;
  ddFor=null;ddPick=null;
  DD_ON_DISMISS=null;DD_SPOTLIGHT=false;
  const dd=document.getElementById("ddMenu");dd.classList.remove("show","launch-failure-menu");dd.onkeydown=null;
  document.getElementById("tmMenu").classList.remove("show");
  document.getElementById("filterMenu").classList.remove("show");
  document.getElementById("filterMore").classList.remove("on");
  document.getElementById("filterMore").setAttribute("aria-expanded","false");
  document.querySelectorAll(".agent-session-menu.open").forEach(el=>el.classList.remove("open"));
  document.querySelectorAll(".agent-launch-alert.open").forEach(el=>el.classList.remove("open"));
  const scrim=document.getElementById("toolPickScrim");
  scrim.classList.remove("show");
  document.querySelectorAll(".tool-pick-target").forEach(el=>el.classList.remove("tool-pick-target"));
  // 从列内拿回 body，避免下次 render() 重建列 DOM 时把唯一遮罩节点一起销毁。
  if(scrim.parentElement!==document.body)document.body.appendChild(scrim);
  if(reason==="dismiss"&&onDismiss)setTimeout(onDismiss,0);
}
// 通用下拉：items=[[值, 选项HTML]]，pick(值) 为选中回调；筛选胶囊与详情抽屉共用 #ddMenu；
// title 选填（如拖拽弹出的「选择执行工具」需要说明语境），头部不可点、不触发 pick
function openMenu(key,el,items,cur,pick,title,options={}){
  const m=document.getElementById("ddMenu");
  ddFor=key;ddPick=pick;
  DD_ON_DISMISS=options.onDismiss||null;
  m.classList.remove("tag-picker","launch-failure-menu");m.onkeydown=null;
  m.classList.remove("keyboard-nav");
  const toolPicker=key==="tool-pick"||!!options.spotlight;
  const actionMenu=toolPicker||!!options.actionMenu;
  DD_SPOTLIGHT=actionMenu;
  m.classList.toggle("tool-picker",toolPicker);
  m.classList.toggle("action-menu",actionMenu);
  const sessionMenu=key==="d-agent-menu";
  const toolFieldMenu=key==="d-owner-tool"||key==="detail-tool-pick";
  const compactMenu=sessionMenu||toolFieldMenu;
  m.classList.toggle("session-menu",compactMenu);
  const retryToolPicker=toolPicker&&title==="重新执行";
  const opts=items.map(([v,h,itemAction],i)=>v==="__sep"?'<div class="dd-sep"></div>':actionMenu
      ?`<div class="opt${compactMenu?" session-opt":""}${retryToolPicker&&v===options.lastUsed?" last-used":""}" data-v="${esc(v)}" tabindex="-1"><span>${h}</span>${retryToolPicker&&v===options.lastUsed?'<span class="tool-picker-fact">上次使用</span>':((itemAction===undefined?options.actionLabel||"启动 ↵":itemAction)?`<span class="tool-picker-action">${esc(itemAction===undefined?options.actionLabel||"启动 ↵":itemAction)}</span>`:"")}</div>`
    :compactMenu
      ?`<div class="opt session-opt" data-v="${esc(v)}">${h}</div>`
      :`<div class="opt${v===cur?" cur":""}" data-v="${esc(v)}"><span>${h}</span>${v===cur?IC_CHECK:""}</div>`).join("");
  m.innerHTML=(title?`<div class="dd-hd">${esc(title)}</div>`:"")+
    (toolPicker&&title==="重新执行"?'<div class="tool-picker-help">将创建新会话；不会尝试恢复失败的旧会话</div>':"")+opts;
  if(sessionMenu)el.classList.add("open");
  if(toolPicker){
    el.classList.add("tool-pick-target");
    // 不要为外圈光环把 .col-body 改成 overflow:visible：滚动容器会丢失 scrollTop，
    // 深处触发重试的卡片随即跳出视口，后面的弹层定位也会被夹到页面底部。
    const col=el.closest(".col"),scrim=document.getElementById("toolPickScrim");
    if(col)col.appendChild(scrim);
    scrim.classList.add("show");
    // 水平以最终卡位居中；垂直只和卡片底边轻微重叠，保留卡片全部可读内容。
    // 底部空间不足时翻到卡片上方，同样只压住上边缘，不回退为覆盖卡片中心。
    m.style.left="0px";m.style.top="0px";m.classList.add("show");
    const r=el.getBoundingClientRect(),margin=12,mw=m.offsetWidth,mh=m.offsetHeight;
    const cx=Math.max(margin+mw/2,Math.min(r.left+r.width/2,window.innerWidth-margin-mw/2));
    const overlap=8;
    let top=r.bottom-overlap;
    if(top+mh>window.innerHeight-margin)top=r.top-mh+overlap;
    top=Math.max(margin,Math.min(top,window.innerHeight-margin-mh));
    const cy=top+mh/2;
    m.style.left=cx+"px";m.style.top=cy+"px";
    const first=m.querySelector(".opt");if(first)first.focus();
    return;
  }
  const r=el.getBoundingClientRect();
  // 先贴左对齐渲染出来量真实尺寸，再按视口边界收窄 left/top，避免长标题（如归属需求候选）把弹层顶出屏幕右侧/底部被截断
  m.style.left="0px";m.style.top="0px";m.classList.add("show");
  const margin=8,mw=m.offsetWidth,mh=m.offsetHeight;
  const left=Math.max(margin,Math.min(r.left,window.innerWidth-mw-margin));
  let top=r.bottom+6;
  if(top+mh>window.innerHeight-margin)top=Math.max(margin,r.top-mh-6);
  m.style.left=left+"px";m.style.top=top+"px";
  if(actionMenu){const first=m.querySelector(".opt");if(first)first.focus();}
}
// 目录浏览器：选仓库时「选择仓库…」用，服务端本机列目录（浏览器 <input webkitdirectory>
// 拿不到绝对路径，落不到 worktree 字段）。DB_PICK 是选中后的回调，DB_PATH/DB_PARENT 是当前浏览态。
let DB_PICK=null,DB_DISMISS=null,DB_PATH=null,DB_PARENT=null,DB_IS_REPO=false;
async function openDirBrowser(onPick,title="选择目录",options={}){
  DB_PICK=onPick;
  DB_DISMISS=options.onDismiss||null;
  document.getElementById("dbTitle").textContent=title;
  document.getElementById("dbOverlay").classList.add("show");
  await dbNav(DB_PATH||"~");
}
function dbCloseBrowser(reason="dismiss"){
  const onDismiss=DB_DISMISS;
  document.getElementById("dbOverlay").classList.remove("show");DB_PICK=null;DB_DISMISS=null;
  if(reason==="dismiss"&&onDismiss)setTimeout(onDismiss,0);
}
async function dbNav(path){
  const r=await api("/api/browse?path="+encodeURIComponent(path));
  DB_PATH=r.path;DB_PARENT=r.parent;DB_IS_REPO=!!r.is_repo;
  document.getElementById("dbPathInp").value=r.path;
  dbSetHint(DB_IS_REPO?"✓ 这是一个 git 仓库":"");
  const list=document.getElementById("dbList");
  list.innerHTML="";
  if(!r.dirs.length){list.innerHTML='<div class="db-empty">（空目录）</div>';return;}
  r.dirs.forEach(name=>{
    const row=document.createElement("div");row.className="db-row";
    row.innerHTML=IC_FOLDER+"<span></span>";
    row.querySelector("span").textContent=name;
    row.onclick=()=>dbNav(DB_PATH+"/"+name);
    list.appendChild(row);
  });
}
function dbSetHint(text,error=false){
  const hint=document.getElementById("dbHint");
  hint.textContent=text;hint.classList.toggle("error",error);
}
function dbBeginNewFolder(){
  const list=document.getElementById("dbList");
  const active=list.querySelector(".db-new-row");
  if(active){active.querySelector("input").focus();return;}
  dbSetHint(DB_IS_REPO?"✓ 这是一个 git 仓库":"");
  const empty=list.querySelector(".db-empty");if(empty)empty.remove();
  const row=document.createElement("div");row.className="db-row db-new-row";
  row.innerHTML=IC_FOLDER+'<input class="db-new-in" placeholder="文件夹名称" aria-label="文件夹名称">'+
    '<button class="db-new-ok">创建</button><button class="db-new-cancel">取消</button>';
  list.prepend(row);
  const inp=row.querySelector("input"),cancel=()=>{
    row.remove();dbSetHint(DB_IS_REPO?"✓ 这是一个 git 仓库":"");
    if(!list.children.length)list.innerHTML='<div class="db-empty">（空目录）</div>';
  };
  const submit=async()=>{
    const r=await api("/api/mkdir",{path:DB_PATH,name:inp.value});
    if(!r.ok){dbSetHint("⚠ "+(r.msg||"创建失败"),true);inp.focus();inp.select();return;}
    await dbNav(r.path);
  };
  row.querySelector(".db-new-ok").onclick=submit;
  row.querySelector(".db-new-cancel").onclick=cancel;
  inp.addEventListener("keydown",e=>{
    if(e.key==="Enter"&&!isImeEnter(e))submit();
    else if(e.key==="Escape"){e.stopPropagation();cancel();}
  });
  inp.focus();
}
// 归属需求候选：顶层（无 parent）、未归档、排除自己；父任务（已带子任务）排最前，
// 命中概率高；默认只列前 8 个，点击「查看全部」再展开全量，避免候选一多就刷屏。
function parentCandList(excludeId){
  // kind=idea 的卡不拆子任务（后端同样拒绝），不进归属需求候选
  return (DATA.tasks||[]).filter(t=>!t.parent&&t.status!=="archived"&&t.id!==excludeId&&!t.is_idea)
    .slice().sort((a,b)=>(b.has_children?1:0)-(a.has_children?1:0));
}
function openParentMenu(key,btn,excludeId,curId,onPick,expanded,canSplit){
  const all=parentCandList(excludeId);
  const LIMIT=8;
  const shown=expanded?all:all.slice(0,LIMIT);
  const items=[["","无"]].concat(shown.map(t=>[t.id,esc(t.id)+" "+esc(t.title)]));
  if(!expanded&&all.length>LIMIT)items.push(["__more__","查看全部 "+all.length+" 个…"]);
  if(canSplit){items.push(["__sep"]);items.push(["__split",IC_PLUS+" 拆出子任务"]);}
  openMenu(key,btn,items,curId||"",v=>{
    if(v==="__more__"){openParentMenu(key,btn,excludeId,curId,onPick,true,canSplit);return;}
    onPick(v);
  });
}
async function openDD(key){
  if(FILTERS[key].type==="range"){openTimeMenu(key);return;}
  const f=FILTERS[key];
  const el=document.querySelector(`[data-filter-key="${key}"]`);
  if(key==="tags"){
    openTagPicker("tags",el,tagSel,"filter",async next=>{
      tagSel=next;saveFilters();renderPills();render();return tagSel;
    });
    return;
  }
  if(key==="repo"){
    ddFor=key;
    try{await refreshRepoOptions();}
    catch(_){if(ddFor===key)closeDD();toast("⚠ 仓库列表加载失败，请重试");return;}
    if(ddFor!==key||!el.isConnected)return;
  }
  openMenu(key,el,
    f.opts().map(([v,l])=>{const cl=f.clr?f.clr(v):"";
      return [v,(f.dot?(f.dot(v)||f.ph||'<span class="icph"></span>'):"")+`<span${cl?` style="color:${cl}"`:""}>${esc(l)}</span>`];}),f.get(),
    v=>{f.set(v);saveFilters();renderPills();render();});
}
// 时间筛选专属面板：左侧时间项列表，右侧双月日历直接摊开——选预设高亮其范围，
// 点日期两下选起止（即切「自定义」），不再经过原生 date input 的二次点击
let tmView=null,tmPend=false; // tmView={y,m}: 日历左月；tmPend: 已点起点、待点终点
function tmAnchor(){ // 日历定位到当前范围起点所在月（无起点用今天）
  const[f]=timeRange(timeSel);
  const[y,mo]=(f||daysAgo(0)).split("-").map(Number);
  tmView={y,m:mo-1};
}
const TM_WD=["一","二","三","四","五","六","日"];
function tmGridHTML(y,m,f,e){ // 单月 7×6 表格；f/e 为高亮范围（ISO 日）
  const startIdx=(new Date(y,m,1).getDay()+6)%7,dim=new Date(y,m+1,0).getDate(),
        prevDim=new Date(y,m,0).getDate(),today=daysAgo(0);
  let h=TM_WD.map(w=>`<span class="wd">${w}</span>`).join("");
  for(let i=0;i<42;i++){
    let d,out=false,dt;
    if(i<startIdx){d=prevDim-startIdx+1+i;out=true;dt=localISO(new Date(y,m-1,d));}
    else if(i<startIdx+dim){d=i-startIdx+1;dt=localISO(new Date(y,m,d));}
    else{d=i-startIdx-dim+1;out=true;dt=localISO(new Date(y,m+1,d));}
    let cls="d";
    if(out)cls+=" out";
    else{
      if(f&&e&&dt>f&&dt<e)cls+=" ri";
      if(dt===f)cls+=" rs";
      if(dt===e)cls+=" re";
      if(dt===today)cls+=" today";
    }
    h+=`<span class="${cls}" data-d="${dt}">${d}</span>`;
  }
  return `<div class="tm-grid">${h}</div>`;
}
function renderTmCal(){
  if(!tmView)tmAnchor();
  const[f,e]=timeRange(timeSel);
  const y1=tmView.y,m1=tmView.m,y2=m1===11?y1+1:y1,m2=(m1+1)%12;
  document.getElementById("tmCal").innerHTML=
    `<div class="tm-cal-head">`+
      `<button class="nav" data-nav="-12" title="上一年">«</button><button class="nav" data-nav="-1" title="上一月">‹</button>`+
      `<span class="mt">${y1}年 ${m1+1}月</span><span class="mt">${y2}年 ${m2+1}月</span>`+
      `<button class="nav" data-nav="1" title="下一月">›</button><button class="nav" data-nav="12" title="下一年">»</button>`+
    `</div><div class="tm-months">${tmGridHTML(y1,m1,f,e)}${tmGridHTML(y2,m2,f,e)}</div>`;
}
function renderTmPanel(){
  document.getElementById("tmList").innerHTML=TIME_OPTS.map(([v,l])=>
    `<div class="opt${v===timeSel?" cur":""}" data-v="${v}">${esc(l)}</div>`).join("");
  renderTmCal();
}
function openTimeMenu(key){
  const m=document.getElementById("tmMenu"),el=document.querySelector(`[data-filter-key="${key}"]`);
  ddFor=key;ddPick=null;
  tmPend=false;tmAnchor();
  renderTmPanel();
  m.style.left="0px";m.style.top="0px";m.classList.add("show");
  const margin=8,mw=m.offsetWidth,mh=m.offsetHeight,r=el.getBoundingClientRect();
  const left=Math.max(margin,Math.min(r.left,window.innerWidth-mw-margin));
  let top=r.bottom+6;
  if(top+mh>window.innerHeight-margin)top=Math.max(margin,r.top-mh-6);
  m.style.left=left+"px";m.style.top=top+"px";
}
// 搜索命中来自服务端 /api/search：卡片数据里不再带正文（四百个任务时那是 1.8MB
// 里的 1.5MB，而列表根本不渲染正文）。SEARCH_HITS 存字段/轮次/摘要投影。
// 结果未回来时先按标题/id 本地匹配兜底，避免输入时闪空。
let SEARCH_HITS=null;
let SEARCH_RESULT_Q="";
function matchSearch(t){
  if(!searchQ)return true;
  const q=searchQ.toLowerCase();
  // 卡片状态提醒（worktree 清理受阻、启动失败…）是前端派生的显示态，服务端不认识，本地补一刀。
  if(!t.is_idea&&cardStatusState(t).labels.some(label=>label.toLowerCase().includes(q)))return true;
  if(SEARCH_HITS)return SEARCH_HITS.has(t.id);
  return t.id.toLowerCase().includes(q)||(t.title||"").toLowerCase().includes(q);
}
// 分类是由父子关系派生的阅读视图，不是任务文件里的出生类型：父任务含有子任务，
// 子任务带 parent，剩余顶层卡片是独立任务。三类互斥，避免“顶层任务”同时命中父任务。
function taskKind(t){
  if(t.parent)return "child";
  if(t.has_children)return "parent";
  return "independent";
}
// 命中片段：仅当命中来自正文（标题/ID 未命中）时才需要摘要展示，让用户看懂"这张卡片为什么会跳出来"
function hitSnippet(t){
  if(!searchQ||!SEARCH_HITS)return "";
  const h=SEARCH_HITS.get(t.id),first=h&&h.first,snippet=first&&first.snippet;
  if(!snippet)return "";
  const label=first.field==="chat"?`对话·第 ${first.turn} 轮`:first.field;
  const tip=Object.entries(h.field_counts||{}).map(([k,n])=>`${({chat:"对话",title:"标题",id:"任务 ID"})[k]||k} ${n}`).join(" · ");
  const pos=snippet.toLowerCase().indexOf(searchQ.toLowerCase());
  const text=pos<0?`<span class="post">${esc(snippet)}</span>`:
    `<span class="pre">${esc(snippet.slice(0,pos))}</span><mark>${esc(snippet.slice(pos,pos+searchQ.length))}</mark><span class="post">${esc(snippet.slice(pos+searchQ.length))}</span>`;
  return `<button type="button" class="hit" title="${esc(tip)}"><span class="hit-field">${esc(label)}</span><span class="hit-text">${text}</span>`+
    (h.count>1?`<span class="hit-count">+${h.count-1} 处</span>`:"")+`</button>`;
}
function visible(t){
  if(!matchSearch(t))return false;
  for(const key in FILTERS){
    const f=FILTERS[key],v=f.get();
    if(v!=="__all"&&f.test&&!f.test(t,v))return false;
  }
  return true;
}
function esc(s){return String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
// 输入法候选态判断：isComposing 是主判断，但部分浏览器（如 macOS Safari）确认候选词的那次
// Enter 触发时 compositionend 已先于 keydown 派发，isComposing 已变 false——keyCode 229
// 是输入法专用键码，这类事件上仍会保留，兜底防止候选态的 Enter 被误判成提交/保存。
function isImeEnter(e){return e.key==="Enter"&&(e.isComposing||e.keyCode===229);}
// 原生 behavior:"smooth" 距离越远耗时越长（长列表滚到底要一两秒），改成固定短时长的缓动动画，无论多远都一样快
function fastScroll(el,top,dur){
  dur=dur||220;
  const from=el.scrollTop,delta=top-from,t0=performance.now();
  if(!delta)return;
  const step=now=>{
    const p=Math.min(1,(now-t0)/dur),e=1-Math.pow(1-p,3); // easeOutCubic
    el.scrollTop=from+delta*e;
    if(p<1)requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
// 展示用路径缩写：把 HOME 目录前缀换成 ~，只用于界面文字/tooltip；DATA.home 由后端下发，
// 传回接口（repo_wts、worktree 编辑框）的路径一律保持原样，不做这层缩写。
function shortPath(p){
  const h=(DATA&&DATA.home)||"";
  if(!p||!h)return p||"";
  if(p===h)return "~";
  return p.startsWith(h+"/")?"~"+p.slice(h.length):p;
}
function gitRemoteSlug(value){
  let remote=String(value||"").trim();
  if(!remote)return "";
  remote=remote.replace(/^[^@/\s]+@[^:/\s]+:/,"");
  try{
    if(/^[a-z][a-z0-9+.-]*:\/\//i.test(remote))remote=new URL(remote).pathname;
  }catch(_){/* 保留原值，仍可完整复制 */}
  remote=remote.replace(/^\/+|\/+$/g,"").replace(/\.git$/i,"");
  return remote||String(value||"").trim();
}
function detailTime(value){
  const m=String(value||"").match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
  return m?`${m[2]}-${m[3]} ${m[4]}:${m[5]}`:(value||"—");
}
const PColor={P0:"#e5484d",P1:"#f59e0b",P2:"#3b82f6",P3:"#9ca3af"};
// 生命周期顺序：卡片只允许往下游列拖，逆向拖动一律拒绝；
// 列内顺序由服务端统一按活跃时间倒序排好（同时间再看优先级和 id），同列拖拽
// 无意义、直接禁止。父子关系只在卡片上展示，不得再次改写这份全局顺序。
// 唯一例外：done→doing（重开）——但仅限带有「未处理补充」的卡（data-supp，即完成之后
// 又粘贴过内容、且还没被下一轮 done 盖过，见后端 has_unread_supplement）；没有未处理
// 补充拖回去没有新东西可做，没有意义。符合条件时拖拽是用户明确要继续开发的动作，
// 落地后复用与 backlog→doing 相同的唤起 Agent 逻辑。
const RANK={idea:0,backlog:1,doing:2,done:3,archived:4};
function dropAllowed(body){
  const drag=document.querySelector(".dragging");
  if(!drag)return false;
  if(drag.dataset.status==="done"&&body.dataset.status==="doing")return drag.dataset.supp==="1";
  // 灵感只允许在本列重排、拖入待办触发转换表单，或直接归档；不能绕过转换
  // 进入 doing/done。转为待办取消时原灵感完全不变。
  if(drag.dataset.status==="idea")
    return body.dataset.status==="idea"||body.dataset.status==="backlog"||body.dataset.status==="archived";
  // 带子任务的卡与普通卡同权（docs/product-design.md），拖拽不再特判；
  // 「有未完成子任务不能进 完成/归档」由服务端拦截并报因（board_set_status）。
  return RANK[body.dataset.status]>RANK[drag.dataset.status];
}
const IC_COPY='<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
// 列头新增按钮：与折叠双箭头同 16px 规格的 ＋ 图标，两按钮盒子等大
const IC_PLUS='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>';
const IC_EXPAND='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>';
// 全屏弹层内的一键最大化/还原：最大化用四角外扩箭头，还原用四角内收箭头
// 图形要画满 viewBox：四角括号臂长从 5 加到 6.5、线宽 2→2.5、括号顶到 3.5/20.5 边缘。
// 早前版本臂又短又细、中间大片留白，同尺寸盒子里视觉分量比实心 × 字形小一大圈，
// 光调 CSS 的 svg 宽高改不动这个观感
const IC_MAXIMIZE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5H3.5V10M14 3.5h6.5V10M10 20.5H3.5V14M14 20.5h6.5V14"/></svg>';
const IC_MINIMIZE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9.5 3.5V10H3M14.5 3.5V10h6.5M9.5 20.5V14H3M14.5 20.5V14h6.5"/></svg>';
const IC_CHECK='<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>';
const IC_ALERT='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.4"/><path d="M8 4.8v3.6M8 11.1h.01"/></svg>';
const IC_LAUNCH_ALERT='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.13 2.4 1.4 12.3a1 1 0 0 0 .87 1.5h11.46a1 1 0 0 0 .87-1.5L8.87 2.4a1 1 0 0 0-1.74 0Z"/><path d="M8 6.2v3M8 11.35h.01" stroke-width="1.9"/></svg>';
const IC_LAUNCH_PENDING='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 8a6 6 0 1 1-1.9-4.4"/><path d="M13.6 1.4v3.2h-3.2"/></svg>';
const IC_LAUNCH_PLAY='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M6.6 5.6 10.8 8l-4.2 2.4z" fill="currentColor" stroke="none"/></svg>';
const IC_DISCARD_PENDING='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M3.9 12.1 12.1 3.9"/></svg>';
const IC_RESUME='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13.6 8a5.6 5.6 0 1 1-1.9-4.2"/><path d="M13.8 1.7v3.5h-3.5"/></svg>';
const IC_EDIT='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4Z"/></svg>';
const IC_SWITCH='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 5.5h8"/><path d="m8 2.7 2.3 2.8L8 8.3"/><path d="M14 10.5H6"/><path d="m6 7.7-2.3 2.8L6 13.3"/></svg>';
const IC_REFRESH='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13.5 8a5.5 5.5 0 1 1-1.7-4"/><path d="M13.5 2.5V6H10"/></svg>';
const IC_FOLDER='<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>';
const IC_OUTPUT='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 5H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="8" y="2" width="8" height="5" rx="2"/><path d="M8 12h8M8 17h8"/></svg>';
const IC_SOURCE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg>';
const IC_PROPERTIES='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h10M4 18h7"/></svg>';
const IC_WORKSPACE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h6l2 2h10v10H3z"/><path d="M3 7V5h7l2 2"/></svg>';
const IC_AGENT='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="m7 9 3 3-3 3M13 15h4"/></svg>';
const IC_ARTIFACTS='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/></svg>';
// 详情页导航栏「返回上一个任务」（仅引用跳转产生的浏览历史里出现）
const IC_ARROW_L='<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>';
const IC_BRANCH='<svg class="bic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/></svg>';
const IC_CHEV='<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>';
const IC_DCHEV='<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 5 7 7 7-7"/><path d="m5 12 7 7 7-7"/></svg>';
// 灵感空态图标：剪贴板（常态）/ 落入托盘（拖入投放态）
const IC_EMPTY_CLIP='<svg class="em-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6M9 16h4"/></svg>';
const IC_DROP_IN='<svg class="em-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v10m0 0 4-4m-4 4-4-4"/><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg>';
// 灵感和归档默认展开，分别记住上次手动选择。
const FOLDABLE=new Set(["idea","archived"]);
let colFolded={};try{colFolded=JSON.parse(localStorage.getItem("pins-col-folded")||"{}");}catch(e){colFolded={};}
function setFolded(status,v){
  colFolded[status]=v;
  localStorage.setItem("pins-col-folded",JSON.stringify(colFolded));
  render();
}
function flashFoldedIdea(){
  const rail=document.querySelector(".col.folded.s-idea");
  if(rail){rail.classList.add("pasted");setTimeout(()=>rail.classList.remove("pasted"),600);}
}
async function copyMdPath(el){
  const path=(el.dataset.path||"").replace(/&quot;/g,'"').replace(/&amp;/g,"&");
  // 详情页里优先在 Finder 中定位（后端只放行任务正文 / 对话里出现过的路径；worktree 已清理时
  // 回落到主仓同路径）；定位不到就复制路径并说明原因。
  if(curDetail&&curDetail.id){
    try{
      const r=await api("/api/reveal-path",{id:curDetail.id,path});
      if(r&&r.ok){toast("✓ 已在 Finder 中显示"+(r.path&&r.path!==path?"（worktree 已清理，定位到主仓同路径）":""));return;}
      await copyText(path);toast("⚠ "+(r&&r.msg||"无法定位文件")+"，已复制路径");return;
    }catch(_){}
  }
  copyText(path).then(()=>toast("✓ 已复制路径 "+path));
}
async function copyText(s){
  try{await navigator.clipboard.writeText(s);return;}catch(_){}
  const ta=document.createElement("textarea");ta.value=s;ta.style.position="fixed";ta.style.opacity="0";
  document.body.appendChild(ta);ta.select();try{document.execCommand("copy");}catch(_){}ta.remove();
}
// 删除父任务的三选一确认：有子任务时原生 confirm() 只能二选一，不够表达"保留子任务/全部删除/取消"，
// 搭一个最简弹层——返回 Promise<"keep"|"all"|null>（null=取消/点遮罩）。
function showDelModal(t,kids){
  return new Promise(resolve=>{
    const doing=kids.filter(k=>k.status==="doing").length;
    const wrap=document.createElement("div");wrap.className="delModalWrap";
    wrap.innerHTML=`<div class="delModalBox">`+
      `<div class="delModalTitle">删除「${esc(t.title)}」</div>`+
      `<div class="delModalBody">这是一个父任务，下面有 ${kids.length} 个子任务`+
        (doing?`，其中 <b>${doing}</b> 个正在执行中（不会被删除）`:"")+`。</div>`+
      `<div class="delModalBtns">`+
        `<button data-act="keep">保留子任务（解除归属，独立存在）</button>`+
        `<button data-act="all" class="danger">全部删除${doing?`（保留执行中的 ${doing} 个）`:""}</button>`+
        `<button data-act="cancel">取消</button>`+
      `</div></div>`;
    const done=v=>{if(wrap.parentNode)document.body.removeChild(wrap);resolve(v);};
    wrap.onclick=e=>{if(e.target===wrap)done(null);};
    wrap.querySelectorAll("button").forEach(b=>b.onclick=()=>done(b.dataset.act==="cancel"?null:b.dataset.act));
    document.body.appendChild(wrap);
  });
}
// 单个叶子任务的删除确认由卡片和父任务详情里的子任务行共用。doing 是显式删除，
// 不像父任务级联删除那样自动保留，因此必须明确提醒 Agent 会话不会随任务记录停止。
function showTaskDeleteModal(t,noun="任务"){
  const doing=t.status==="doing";
  if(t.is_idea){
    const content=(t.idea_text||"").trim();
    const preview=content?'<div class="idea-delete-preview">'+esc(content)+'</div>':'<div class="idea-delete-preview">（仅包含图片的灵感）</div>';
    return showTaskActionModal({
      title:'删除这条灵感？',
      body:preview,
      confirmLabel:'删除',
      danger:true,
    });
  }
  const warning=doing
    ?'<div class="task-running-warning">该'+esc(noun)+'正在进行中</div>'+
      '<div>删除只会移除 Pins 任务记录，不会中断已经启动的 Agent 会话；此操作不可恢复。</div>'
    :'确认删除「'+esc(t.title||t.id)+'」（'+esc(t.id)+'）？任务记录删除后不可恢复。';
  return showTaskActionModal({
    title:doing?'删除正在进行的'+noun+'？':'删除'+noun+'？',
    body:warning,
    confirmLabel:doing?'仍要删除':'确认删除',
    danger:true,
  });
}
function deletionPlanHtml(plan){
  if(!plan.branch)return '<div>'+esc(plan.id)+' · 仅删除任务记录</div>';
  const changes=plan.files.filter(f=>!f.startsWith("!! "));
  const ignored=plan.files.filter(f=>f.startsWith("!! "));
  const group=(label,items,open)=>items.length?'<details'+(open?' open':'')+'><summary>'+
    label+'（'+items.length+'）</summary><pre class="delete-changes">'+esc(items.join("\n"))+'</pre></details>':'';
  return '<div class="delete-target"><b>'+esc(plan.branch)+'</b><br>'+esc(plan.worktree)+'</div>'+
    group("将丢弃的本地改动",changes,true)+group("未合入提交",plan.commits,true)+
    group("同时删除的 Git 忽略文件",ignored,false)+
    (plan.in_use?'<div>有关联会话正在使用目录，确认后将等待会话退出。</div>':'');
}
async function requestTaskRemoval(t){
  const kids=(DATA.tasks||[]).filter(x=>x.parent===t.id);
  let mode=null;
  if(kids.length){
    mode=await showDelModal(t,kids);
    if(!mode)return null;
  }
  const result=await api("/api/remove",{id:t.id,mode,preview:true});
  if(!result.ok)return result;
  const {preview,impact}=result.msg;
  if(preview.some(p=>p.branch)){
    if(!await showTaskActionModal({title:"删除任务及独立 worktree？",
      body:preview.map(deletionPlanHtml).join("")+'<div>对应本地任务分支也将删除。</div>',
      confirmLabel:"确认删除",danger:true}))return null;
  }else if(!kids.length&&!await showTaskDeleteModal(t,t.is_idea?"灵感":(t.parent?"子任务":"任务")))return null;
  return api("/api/remove",{id:t.id,mode,impact});
}
function showSubtaskDetachModal(t){
  return showTaskActionModal({
    title:'解除子任务归属？',
    body:'「'+esc(t.title||t.id)+'」（'+esc(t.id)+'）会保留为独立任务，当前状态和工作区保持不变。',
    confirmLabel:'解除归属',
  });
}
// collect(wrap)：确认时用它从弹框内取值代替裸 true（归档确认框要带回「同时删除 worktree」勾选）；
// onMount(wrap)：弹框挂载后给调用方接内部控件事件。两者都可省略，其它调用方行为不变。
function showTaskActionModal({title,body,confirmLabel,danger=false,hint="",collect=null,onMount=null}){
  return new Promise(resolve=>{
    const wrap=document.createElement("div");wrap.className="delModalWrap taskActionModal";
    wrap.innerHTML='<div class="delModalBox" role="alertdialog" aria-modal="true">'+
      '<div class="delModalTitle">'+esc(title)+'</div><div class="delModalBody">'+body+'</div>'+
      '<div class="delModalBtns">'+(hint?'<span class="task-action-hint">'+esc(hint)+'</span>':'')+'<button data-act="cancel">取消</button>'+
      '<button data-act="confirm" class="'+(danger?'danger':'primary')+'">'+esc(confirmLabel)+'</button></div></div>';
    const done=v=>{if(wrap.parentNode)wrap.remove();resolve(v);};
    wrap.onclick=e=>{if(e.target===wrap)done(false);};
    wrap.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();done(false);}};
    wrap.querySelector('[data-act="cancel"]').onclick=()=>done(false);
    wrap.querySelector('[data-act="confirm"]').onclick=()=>done(collect?collect(wrap):true);
    document.body.appendChild(wrap);
    if(onMount)onMount(wrap);
    wrap.querySelector('[data-act="cancel"]').focus();
  });
}
// 新建对象的站内离开确认是文本交互中唯一的 modal；二次编辑会先保存再离开。
const EDIT_EXIT_COPY={
  "补充":{title:"补充还没添加",body:"处理完这条补充，才能继续操作。",submit:"添加",pending:"还没添加"},
  "子任务":{title:"子任务还没添加",body:"处理完这条子任务，才能继续操作。",submit:"添加",pending:"还没添加"},
  "阶段":{title:"阶段还没添加",body:"处理完这个阶段，才能继续操作。",submit:"添加",pending:"还没添加"},
};
function editExitSummary(value){
  const chars=Array.from(String(value||"").trim());
  return chars.length>20?chars.slice(0,19).join("")+"…":chars.join("");
}
function rectsOverlap(a,b){return a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;}
function showEditExitModal(guard){
  return new Promise(resolve=>{
    const existing=document.querySelector(".editExitModal");
    if(existing){existing.querySelector('[data-act="submit"]').focus();resolve("keep");return;}
    const noun=(guard&&guard.noun)||"补充",copy=EDIT_EXIT_COPY[noun]||EDIT_EXIT_COPY["补充"];
    const summary=editExitSummary((guard&&guard.summary&&guard.summary())||"");
    const wrap=document.createElement("div");wrap.className="delModalWrap editExitModal";
    wrap.innerHTML='<div class="delModalBox" role="alertdialog" aria-modal="true" aria-labelledby="editExitTitle" aria-describedby="editExitBody">'+
      '<div class="delModalTitle" id="editExitTitle">'+esc(copy.title)+'</div>'+
      '<div class="delModalBody" id="editExitBody">'+esc(copy.body)+'</div>'+
      '<div class="delModalBtns"><button data-act="discard">丢弃</button>'+
      '<button data-act="submit" class="primary">'+esc(copy.submit)+'</button></div></div>';
    const done=v=>{if(wrap.parentNode)wrap.remove();resolve(v);};
    wrap.onclick=e=>{if(e.target===wrap)done("keep");};
    wrap.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();done("keep");}};
    wrap.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>done(b.dataset.act));
    document.body.appendChild(wrap);
    // 输入框仍能从弹窗旁边看到时不复述用户内容；只有弹窗本体与表单相交、确实遮住
    // 输入时才给出不超过 20 字的摘要，帮助用户确认当前待处理的是哪一项。
    if(summary&&guard&&guard.root&&guard.root.isConnected&&
      rectsOverlap(wrap.querySelector(".delModalBox").getBoundingClientRect(),guard.root.getBoundingClientRect())){
      wrap.querySelector("#editExitBody").textContent='「'+summary+'」'+copy.pending+'。处理完才能继续操作。';
    }
    wrap.querySelector('[data-act="submit"]').focus();
  });
}
// 文本操作守卫只拦截真正可执行的 Pins 操作：二次编辑先完成保存，再回放用户原操作；
// 新建表单先询问添加/创建还是取消，完成选择后再回放。点击普通文字或空白不属于操作，
// 新建表单即使失焦也保持原样。pointerdown 捕获早于 blur，click 兼容键盘触发。
const DETAIL_EDIT_GUARDS=new Set();
const TEXT_OPERATION_SELECTOR="button:not([disabled]),a[href],[role='button'],.card,#detail .sub-row";
let TEXT_OPERATION_BUSY=false;
let TEXT_BLOCKED_OPERATION=null;
let TEXT_OPERATION_REPLAY=false;
function registerDetailEdit(isDirty,onDiscard,onSave,opts){
  const guard={isDirty,onDiscard,onSave,autoSave:!!(opts&&opts.autoSave),mode:(opts&&opts.mode)||"existing",
    noun:(opts&&opts.noun)||"内容",summary:opts&&opts.summary,onBeacon:opts&&opts.onBeacon,root:opts&&opts.root};DETAIL_EDIT_GUARDS.add(guard);
  return()=>DETAIL_EDIT_GUARDS.delete(guard);
}
function orderedDetailGuards(){
  return[...DETAIL_EDIT_GUARDS].sort((a,b)=>{
    if(!a.root||!b.root||a.root===b.root||!a.root.compareDocumentPosition)return 0;
    return a.root.compareDocumentPosition(b.root)&4?-1:1;
  });
}
async function flushAutoDetailEdits(){
  for(const guard of [...DETAIL_EDIT_GUARDS]){
    if(!guard.autoSave||!guard.onSave)continue;
    if(await guard.onSave()===false)return false;
  }
  return true;
}
function discardDetailEdits(){
  const guards=[...DETAIL_EDIT_GUARDS];DETAIL_EDIT_GUARDS.clear();
  guards.forEach(g=>{if(g.onDiscard)g.onDiscard();});
}
function focusTextGuard(guard){
  const target=guard.root&&guard.root.querySelector&&guard.root.querySelector("input,textarea,button");
  if(target)target.focus();
}
async function confirmDetailEditExit(){
  const createActions=[];
  for(const guard of orderedDetailGuards()){
    if(guard.mode==="existing"){
      // 即使内容未变也必须走 onSave：现有字段的 save() 会执行 noop 退出并释放
      // guard。若直接 continue，回放目标操作时会再次被同一个 guard 拦截，形成递归。
      if(guard.onSave&&await guard.onSave()===false)return false;
      continue;
    }
    if(!guard.isDirty||!guard.isDirty()){
      // 空的新建表单无需确认，但离开前仍要销毁表单并释放 guard；否则回放点击同样
      // 会再次被旧 guard 拦截。
      if(guard.onDiscard)guard.onDiscard();
      continue;
    }
    const action=await showEditExitModal(guard);
    if(action==="keep"){
      focusTextGuard(guard);
      return false;
    }
    createActions.push({guard,action});
  }
  // 先问完所有新建表单，再真正添加/丢弃：中途选择继续编辑时不会让前面的表单
  // 已经部分落盘。退出态提交不刷新详情，否则第一个成功项会销毁后续待确认表单。
  for(const {guard,action} of createActions){
    if(action==="submit"){
      if(!guard.onSave||await guard.onSave(true)===false)return false;
    }else if(guard.onDiscard)guard.onDiscard();
  }
  return true;
}
async function confirmTextOperation(){
  if(!await flushAutoDetailEdits())return false;
  return await confirmDetailEditExit();
}
async function requestCloseDetail(){
  if(!await flushAutoDetailEdits())return;
  if(!await confirmDetailEditExit())return;
  discardDetailEdits();closeDetail();
}
function textOperationInsideOwnForm(operation){
  return[...DETAIL_EDIT_GUARDS].some(guard=>guard.root&&guard.root.contains(operation));
}
function replayTextOperation(operation){
  setTimeout(()=>{
    if(!document.body.contains(operation))return;
    TEXT_OPERATION_REPLAY=true;
    try{operation.click();}finally{TEXT_OPERATION_REPLAY=false;}
  },0);
}
async function runTextOperation(operation){
  if(TEXT_OPERATION_BUSY)return;
  TEXT_OPERATION_BUSY=true;
  let ok=false;
  try{ok=await confirmTextOperation();}finally{TEXT_OPERATION_BUSY=false;}
  if(ok)replayTextOperation(operation);
}
function interceptTextOperation(e){
  if(TEXT_OPERATION_REPLAY)return;
  const operation=e.target.closest&&e.target.closest(TEXT_OPERATION_SELECTOR);
  if(!operation||operation.closest(".delModalWrap,#taxOverlay")||textOperationInsideOwnForm(operation))return;
  if(!DETAIL_EDIT_GUARDS.size){
    if(e.type==="pointerdown")TEXT_BLOCKED_OPERATION=null;
    return;
  }
  if(e.type==="click"&&TEXT_BLOCKED_OPERATION===operation){
    TEXT_BLOCKED_OPERATION=null;e.preventDefault();e.stopImmediatePropagation();return;
  }
  e.preventDefault();e.stopImmediatePropagation();
  if(e.type==="pointerdown")TEXT_BLOCKED_OPERATION=operation;
  if(!TEXT_OPERATION_BUSY)runTextOperation(operation);
}
document.addEventListener("pointerdown",interceptTextOperation,true);
document.addEventListener("click",interceptTextOperation,true);
function copyTip(btn,msg){
  const r=btn.getBoundingClientRect();
  const tip=document.createElement("div");tip.className="copytip";tip.textContent=msg||"已复制";
  tip.style.left=(r.left+r.width/2)+"px";tip.style.top=Math.max(r.top-26,4)+"px";
  document.body.appendChild(tip);
  requestAnimationFrame(()=>tip.classList.add("show"));
  setTimeout(()=>{tip.classList.remove("show");setTimeout(()=>tip.remove(),200);},1000);
}
let launchTipEl=null;
function hideLaunchTip(){
  if(launchTipEl){launchTipEl.remove();launchTipEl=null;}
}
function showLaunchTip(btn,msg){
  hideLaunchTip();
  if(!msg)return;
  const tip=document.createElement("div");tip.className="launch-tip";tip.textContent=msg;
  document.body.appendChild(tip);launchTipEl=tip;
  const r=btn.getBoundingClientRect(),tr=tip.getBoundingClientRect(),margin=8;
  const left=Math.max(margin,Math.min(r.left+r.width/2-tr.width/2,window.innerWidth-tr.width-margin));
  let top=r.top-tr.height-7;if(top<margin)top=Math.min(window.innerHeight-tr.height-margin,r.bottom+7);
  tip.style.left=left+"px";tip.style.top=top+"px";
  requestAnimationFrame(()=>{if(launchTipEl===tip)tip.classList.add("show");});
}
function showTaskDocumentTip(btn,path,role,time){
  hideLaunchTip();
  if(!path)return;
  const tip=document.createElement("div");tip.className="launch-tip document";
  const pathLine=document.createElement("div");pathLine.textContent=path;tip.appendChild(pathLine);
  const meta=document.createElement("div");meta.className="launch-tip-document-meta";
  meta.textContent=[role,time].filter(Boolean).join(" · ");tip.appendChild(meta);
  document.body.appendChild(tip);launchTipEl=tip;
  const r=btn.getBoundingClientRect(),tr=tip.getBoundingClientRect(),margin=8;
  const left=Math.max(margin,Math.min(r.left+r.width/2-tr.width/2,window.innerWidth-tr.width-margin));
  let top=r.top-tr.height-7;if(top<margin)top=Math.min(window.innerHeight-tr.height-margin,r.bottom+7);
  tip.style.left=left+"px";tip.style.top=top+"px";
  requestAnimationFrame(()=>{if(launchTipEl===tip)tip.classList.add("show");});
}
// 启动失败是待处理的运行态，不改变任务真实生命周期：例如 done 任务恢复失败后，
// frontmatter 仍保持 done，但卡片临时归到 doing 列，用户能立刻看到并点击重试。
function cardColumnStatus(t){
  return t.launch_state==="error"||LAUNCH_FAIL.has(t.id)?"doing":t.status;
}
// Chromium/WebKit 在原生拖拽被外部原因取消、播放完拖影回弹动画后，偶尔还会把同一
// 次 pointer 序列结算成 click。不能用「dragend 后 300ms」这种时间窗：回弹稍慢时 click
// 会落在窗口外，照样打开详情。改成一次性闩锁——dragstart 后拦下下一次兼容性 click；
// 真正的新点击一定先有新的 pointerdown，会先解除闩锁，所以不会吞掉用户后续点击。
let CARD_DRAG_CLICK_BLOCKED=false;
function armCardDragClickBlock(){CARD_DRAG_CLICK_BLOCKED=true;}
function resetCardDragClickBlock(){CARD_DRAG_CLICK_BLOCKED=false;}
function consumeCardDragClickBlock(){
  const blocked=CARD_DRAG_CLICK_BLOCKED;CARD_DRAG_CLICK_BLOCKED=false;return blocked;
}
document.addEventListener("pointerdown",resetCardDragClickBlock,true);
document.addEventListener("keydown",resetCardDragClickBlock,true);
// 灵感之间的合并落点：只有一处高亮，进入新的 dragover / 结束拖拽时统一清掉
function clearIdeaMergeTarget(){
  document.querySelectorAll(".idea-merge-target").forEach(x=>x.classList.remove("idea-merge-target"));
}
// 看板内部拖卡只靠 .dragging 元素判定落点，拖拽数据仅为满足浏览器「必须带数据才起拖」。
// 不用 text/plain：Chrome 把可读文本、链接当作能在「拆分视图」里打开的内容，指针贴到
// 窗口边缘时会接管拖拽，页面收不到 dragover，插入线消失、松手回弹。灵感列紧贴窗口
// 左缘最容易撞上。私有类型 Chrome 不认识，也就不会弹拆分视图。
const CARD_DRAG_TYPE="application/x-pins-card";
// 拖影在 dragstart 返回后才截取，源卡要等下一个宏任务再切成空槽。极快的取消可能让
// dragend 先于定时器到达，所以落空槽前确认仍在拖动。
// 正在转换为待办的灵感 id：表单打开期间源卡保持拖动时的虚线空槽（.promoting），
// 表示「这张卡已经拿去转换了」；创建成功随刷新消失，取消则从表单处飞回空槽。
// 只在对应的转换表单仍挂在页面上时成立：整板重建会丢掉表单，此时顺手清掉，免得空槽残留。
let PROMOTING_IDEA="";
function promotingIdea(){
  if(PROMOTING_IDEA&&!document.querySelector(`.add-form[data-promote-id="${CSS.escape(PROMOTING_IDEA)}"]`))PROMOTING_IDEA="";
  return PROMOTING_IDEA;
}
function setPromotingIdea(id){
  PROMOTING_IDEA=id||"";
  document.querySelectorAll(".idea-card.promoting").forEach(c=>{if(c.dataset.id!==PROMOTING_IDEA)c.classList.remove("promoting");});
  if(PROMOTING_IDEA){const c=document.querySelector(`.idea-card[data-id="${CSS.escape(PROMOTING_IDEA)}"]`);if(c)c.classList.add("promoting");}
}
// 取消转换时卡片要跨列飞回：列表是滚动容器，真卡做 transform 会被灵感列裁掉。
// 用固定定位的替身在最上层飞，真卡保持空槽，替身落地再撤掉空槽。替身包进 .s-idea
// 宿主，沿用灵感列的卡片底色变量。
async function flyIdeaHome(id,from){
  const el=document.querySelector(`.idea-card[data-id="${CSS.escape(id)}"]`);
  if(!el||!from||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
  const to=el.getBoundingClientRect(),dx=from.left-to.left,dy=from.top-to.top;
  if(Math.abs(dx)<1&&Math.abs(dy)<1)return;
  const host=document.createElement("div");host.className="s-idea fly-home-host";
  host.style.cssText=`position:fixed;left:${to.left}px;top:${to.top}px;width:${to.width}px;z-index:300;pointer-events:none`;
  const ghost=el.cloneNode(true);ghost.classList.remove("promoting","dragging","drag-origin");ghost.style.margin="0";
  host.appendChild(ghost);document.body.appendChild(host);
  const anim=ghost.animate([
    {transform:`translate(${dx}px,${dy}px)`,boxShadow:"0 8px 24px rgba(20,23,28,.18)"},
    {transform:"translate(0,0)",boxShadow:"0 1px 2px rgba(20,23,28,.05)"}
  ],{duration:320,easing:"cubic-bezier(.2,.8,.2,1)"});
  try{await anim.finished;}catch(_){}
  host.remove();
}
function hideDragOrigin(el){setTimeout(()=>{if(el.classList.contains("dragging"))el.classList.add("drag-origin");},0);}
// 悬停点落在另一张灵感卡的纵向中段（上下各留 25% 给插入排序）即视为合并落点
function ideaMergeTargetAt(body,e){
  return [...body.querySelectorAll(".idea-card:not(.dragging)")].find(c=>{
    const b=c.getBoundingClientRect(),pad=b.height*.25;
    return e.clientX>=b.left&&e.clientX<=b.right&&e.clientY>=b.top+pad&&e.clientY<=b.bottom-pad;
  })||null;
}
// 默认拖影按 visual overflow 取景、并从最近的 stacking context 祖先起绘，跨出卡片的装饰
// （灵感卡回形针）会把列底色一起带进拖影。显式给一张只含卡片本身的拖影：克隆进离屏宿主，
// 宿主自成 stacking context、背景透明，padding 按实测溢出量预留，光标偏移同步补偿。
// 拖起时指针在卡片内的偏移：松手时拖影就在「指针 - 偏移」处，落列动画从那里起飞。
let CARD_DRAG_GRAB=null;
function noteCardGrab(e,el){const r=el.getBoundingClientRect();CARD_DRAG_GRAB={dx:e.clientX-r.left,dy:e.clientY-r.top};return r;}
function setCardDragImage(e,el){
  const r0=noteCardGrab(e,el);
  const dt=e.dataTransfer;if(!dt||typeof dt.setDragImage!=="function")return;
  try{
    const r=r0;if(!r.width||!r.height)return;
    let padL=0,padT=0;
    el.querySelectorAll("*").forEach(n=>{
      const b=n.getBoundingClientRect();if(!b.width||!b.height)return;
      padL=Math.max(padL,Math.ceil(r.left-b.left));padT=Math.max(padT,Math.ceil(r.top-b.top));
    });
    const host=document.createElement("div");host.className="drag-ghost-host";
    host.style.padding=padT+"px 0 0 "+padL+"px";
    const clone=el.cloneNode(true);clone.classList.remove("dragging");clone.style.width=r.width+"px";
    host.appendChild(clone);
    (el.closest(".col")||document.body).appendChild(host);
    dt.setDragImage(host,e.clientX-r.left+padL,e.clientY-r.top+padT);
    // 拖影在 dragstart 返回后同步生成，宏任务里再移除宿主即可，不影响截图
    setTimeout(()=>host.remove(),0);
  }catch(_){}
}
// 卡片粘贴后的 render 可能增量移动/替换节点，也可能全量重建。用任务 id 只登记本次
// 粘贴的最小动画事实；成功重绘后统一消费并删除，普通心跳刷新不会让其它卡片乱动。
const PENDING_PASTE_FX=new Map();
const PASTE_RING_HOLD_MS=900,PASTE_RING_FADE_MS=260;
function pasteRect(el){const r=el.getBoundingClientRect();return{left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height};}
function pasteSnippet(files,text){
  const line=(text||"").split(/\r?\n/).map(x=>x.trim()).find(Boolean)||"";
  if(line)return line.length>48?line.slice(0,47)+"…":line;
  const list=[...(files||[])];if(!list.length)return "已接收补充";
  const first=list[0],base=(first.type||"").startsWith("image/")?"图片":(first.name||"文件");
  return list.length>1?`${base} ×${list.length}`:base;
}
function prepareCardPasteFx(id,files,text,anchor){
  const card=anchor&&anchor.closest?anchor.closest(".card"):null;if(!card)return null;
  const siblings=[...card.parentElement.children].filter(el=>el.classList&&el.classList.contains("card")),bodyRect=card.parentElement.getBoundingClientRect(),rect=pasteRect(card);
  const fx={id,snippet:pasteSnippet(files,text),ready:false,order:siblings.map(el=>el.dataset.id),rects:new Map(siblings.map(el=>[el.dataset.id,pasteRect(el)])),
    targetVisible:rect.bottom>bodyRect.top&&rect.top<bodyRect.bottom};
  PENDING_PASTE_FX.set(id,fx);card.classList.add("paste-armed");return fx;
}
function completeCardPasteFx(id){
  const fx=PENDING_PASTE_FX.get(id);if(!fx)return false;
  const card=document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);
  if(card){const siblings=[...card.parentElement.children].filter(el=>el.classList&&el.classList.contains("card"));fx.order=siblings.map(el=>el.dataset.id);fx.rects=new Map(siblings.map(el=>[el.dataset.id,pasteRect(el)]));}
  fx.ready=true;return true;
}
function failCardPasteFx(id,msg,anchor){
  const fx=PENDING_PASTE_FX.get(id);if(!fx)return false;PENDING_PASTE_FX.delete(id);
  const card=document.querySelector(`.card[data-id="${CSS.escape(id)}"]`)||(anchor&&anchor.closest?anchor.closest(".card"):null);if(!card)return true;
  card.classList.remove("paste-armed");card.classList.add("paste-shake");
  const wrap=document.createElement("div");wrap.className="paste-failure-wrap";wrap.innerHTML='<div class="paste-receipt"><div class="paste-receipt-line"><span class="paste-receipt-icon">!</span><span class="paste-receipt-text"></span></div></div>';
  wrap.querySelector(".paste-receipt-text").textContent=msg||"粘贴失败";const run=card.querySelector(".run-meta");card.insertBefore(wrap,run||null);
  setTimeout(()=>card.classList.remove("paste-shake"),300);setTimeout(()=>wrap.classList.add("leave"),2000);setTimeout(()=>wrap.remove(),2300);return true;
}
function pasteAffectedIds(fx,currentOrder){
  const from=fx.order.indexOf(fx.id),to=currentOrder.indexOf(fx.id);if(from<0||to<0)return new Set([fx.id]);
  // 卡片数量变了（灵感合并删掉了源卡）时，删除点以下的卡片整体上移，区间推算覆盖不到，
  // 直接让两份快照里的卡片全部参与；位移不足 1px 的在下面的循环里本来就会被跳过。
  if(fx.order.length!==currentOrder.length)return new Set([...fx.order,...currentOrder]);
  const lo=Math.min(from,to),hi=Math.max(from,to),ids=new Set([fx.id]);
  for(let i=lo;i<=hi;i++){if(fx.order[i])ids.add(fx.order[i]);if(currentOrder[i])ids.add(currentOrder[i]);}
  return ids;
}
async function playPendingPasteFx(){
  const ready=[...PENDING_PASTE_FX.values()].filter(fx=>fx.ready);
  for(const fx of ready){
    const target=document.querySelector(`.card[data-id="${CSS.escape(fx.id)}"]`);PENDING_PASTE_FX.delete(fx.id);if(!target)continue;
    const body=target.parentElement;if(fx.targetVisible)body.scrollTop=0;
    await new Promise(resolve=>requestAnimationFrame(resolve));
    const current=[...body.children].filter(el=>el.classList&&el.classList.contains("card")),order=current.map(el=>el.dataset.id),affected=pasteAffectedIds(fx,order),reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
    let targetMove=null;
    if(!reduce)for(const el of current){
      if(!affected.has(el.dataset.id))continue;const old=fx.rects.get(el.dataset.id),now=pasteRect(el);if(!old)continue;
      const dx=old.left-now.left,dy=old.top-now.top;if(Math.abs(dx)<1&&Math.abs(dy)<1)continue;
      const movement=el.animate([
        {transform:`translate(${dx}px,${dy}px)`},
        {transform:"translate(0,0)"}
      ],{delay:220,duration:320,easing:"cubic-bezier(.2,.7,.3,1)",fill:"backwards"});
      if(el===target)targetMove=movement.finished.catch(()=>{});
    }
    target.classList.add("paste-arrived");const time=target.querySelector(".run-meta .t.paste-time-pending"),receipt=target.querySelector(".run-meta .paste-receipt-inline");
    if(targetMove)await targetMove;
    await new Promise(resolve=>setTimeout(resolve,PASTE_RING_HOLD_MS));
    target.classList.add("paste-ring-leave");
    if(!reduce)await new Promise(resolve=>setTimeout(resolve,PASTE_RING_FADE_MS));
    target.classList.remove("paste-arrived","paste-ring-leave");
    if(receipt)receipt.remove();
    if(time){time.classList.remove("paste-time-pending");time.classList.add("paste-time");setTimeout(()=>time.classList.remove("paste-time"),430);}
  }
}
function cardTagHTML(t,action=""){
  const tags=t.tags||[],type=tags.find(tagTypeDef),modules=tags.filter(x=>!tagTypeDef(x));
  if(!tags.length)return "";
  const cardChip=tag=>tagChipHTML(tag,`card${tagSel.includes(tag)?" on":""}`,true);
  const typeChip=type?cardChip(type):"";
  const chips=modules.map(cardChip).join("");
  return `<div class="tag-row">${typeChip}${chips}${action}</div>`;
}
function ideaTimeLabel(raw){
  if(!raw)return "";
  const d=new Date(String(raw).replace(" ","T"));if(Number.isNaN(d.getTime()))return String(raw).slice(5,16);
  const now=new Date(),day=x=>new Date(x.getFullYear(),x.getMonth(),x.getDate()).getTime();
  const delta=Math.round((day(now)-day(d))/86400000),hm=String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0");
  if(delta===0)return "今天 "+hm;if(delta===1)return "昨天 "+hm;
  return String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")+" "+hm;
}
const LAUNCH_TIMEOUT_SECONDS=90;
function launchElapsedSeconds(raw,now=Date.now()){
  const started=new Date(String(raw||"").replace(" ","T")).getTime();
  return Number.isFinite(started)?Math.max(0,Math.floor((now-started)/1000)):0;
}
function launchElapsedLabel(seconds){
  const s=Math.max(0,Math.floor(seconds||0));
  return s<60?s+"s":Math.floor(s/60)+"m"+String(s%60).padStart(2,"0")+"s";
}
function updateLaunchTimer(card,now=Date.now()){
  const seconds=launchElapsedSeconds(card.dataset.launchAt,now),label=launchElapsedLabel(seconds);
  card.querySelectorAll("[data-launch-elapsed]").forEach(el=>{el.textContent=label;});
  const timedOut=seconds>LAUNCH_TIMEOUT_SECONDS;
  const pending=card.querySelector(".launch-status.pending");
  if(pending){pending.hidden=timedOut;pending.setAttribute("aria-label","Agent 启动中，已持续 "+label);}
  const timeout=card.querySelector(".launch-status.timeout");
  if(timeout){timeout.hidden=!timedOut;timeout.setAttribute("aria-label","启动已持续 "+label+"，点击查看详情");}
}
function updateLaunchTimers(now=Date.now()){
  document.querySelectorAll(".card[data-launch-at]").forEach(card=>updateLaunchTimer(card,now));
}
function ideaImagesHTML(images,{onlyImage=false,more=0}={}){
  if(!(images||[]).length&&!more)return "";
  const cls=onlyImage?" one":"";
  return `<div class="idea-images${cls}">`+images.map(item=>{
    const url=assetSrc(item.src);return `<a class="md-imga" href="${esc(url)}" data-image-index="${item.index}"><img src="${esc(url)}" alt="灵感图片"></a>`;
  }).join("")+(more?`<span class="idea-image-more">+${more}</span>`:"")+`</div>`;
}
// 灵感卡保留固定的字号、行高与 clamp，只把块级 Markdown 降级为单行文本；
// 行内强调复用正文渲染器。卡片自身仍是唯一点击目标，链接由 CSS 禁用。
function ideaCardMd(text){
  const lines=text.replace(/\r/g,"").split("\n"),out=[];
  let fence=false,fenceFirst=null,tableHead=false;
  for(let raw of lines){
    let s=raw.trimEnd();
    if(/^\s*```/.test(s)){
      if(!fence){fence=true;fenceFirst=null;}
      else{fence=false;if(fenceFirst)out.push("`"+fenceFirst.replace(/`/g,"")+"`");}
      continue;
    }
    if(fence){if(fenceFirst===null&&s.trim())fenceFirst=s.trim();continue;}
    if(!s.trim()){tableHead=false;continue;}
    if(/^\s*([-*_]\s*){3,}$/.test(s))continue;
    if(/^\s*\|.*\|\s*$/.test(s)){
      if(/^\s*\|?\s*:?-{3,}/.test(s))continue;
      if(tableHead)continue;
      tableHead=true;
      out.push(s.trim().replace(/^\||\|$/g,"").split("|").map(c=>c.trim()).join(" · "));
      continue;
    }
    tableHead=false;
    s=s.replace(/^\s*>\s?/,"");
    s=s.replace(/^\s*[-*+]\s+/,"• ");
    s=s.replace(/^\s*(\d+)\.\s+/,"$1. ");
    s=s.replace(/^\s*#{1,6}\s+(.+?)\s*#*$/,(_,heading)=>"**"+heading.replace(/\*\*/g,"")+"**");
    out.push(s);
  }
  return out.map(line=>mdLink(line)).join("\n");
}
function ideaCardTextHTML(text,limit,search){
  const rendered=ideaCardMd(text||"");if(!rendered.trim())return "";
  const html=search?markMatches(rendered,search):rendered;
  return `<div class="idea-text" style="-webkit-line-clamp:${limit}">${html}</div>`;
}
// 单图卡优先展示「图前摘要 + 完整图片」；图片已经承担主要预览面积，图后的文字留在详情。
// 多图卡恢复紧凑图库：全部文字先共用两行摘要，图片仍按前两张 + 剩余数量横向排列。
function ideaCardFlow(raw,text,images,search){
  const source=String(raw||""),items=(images||[]).map((src,index)=>({src,index}));
  if(!items.length)return `<div class="idea-flow">${ideaCardTextHTML(source,4,search)}</div>`;
  if(items.length>1)return `<div class="idea-flow">${ideaCardTextHTML(text,2,search)}${ideaImagesHTML(items.slice(0,2),{more:Math.max(0,items.length-2)})}</div>`;
  const image=/!\[[^\]\n]*\]\([^)\s]+\)/.exec(source),before=image?source.slice(0,image.index):text;
  return `<div class="idea-flow">${ideaCardTextHTML(before,2,search)}${ideaImagesHTML(items,{onlyImage:true})}</div>`;
}
function ideaCard(t){
  const el=document.createElement("div"),images=t.idea_images||[],more=(t.idea_lines||0)>(images.length?2:4),active=t.status==="idea";
  el.className="card idea-card"+(promotingIdea()===t.id?" promoting":"")+(t.pinned?" pinned":"")+(images.length?" has-images":"")+(more?" has-more":"")+(searchQ?" idea-match":"");
  el.tabIndex=0;el.draggable=active;el.dataset.id=t.id;el.dataset.status=t.status;el.dataset.pinned=t.pinned?"1":"0";
  el.innerHTML=(active?`<button type="button" class="idea-pin" title="${t.pinned?"取消置顶":"置顶"}" aria-label="${t.pinned?"取消置顶":"置顶"}">${IC_PAPERCLIP}</button>`:"")+`<div class="idea-head"><span class="idea-time">${esc(ideaTimeLabel(t.updated||t.created))}</span><span class="idea-actions">`+
    `<button type="button" class="idea-delete" title="删除灵感" aria-label="删除灵感">${IC_TRASH}</button></span></div>`+
    ideaCardFlow(t.idea_content||t.idea_text||"",t.idea_text||"",images,searchQ);
  const pin=el.querySelector(".idea-pin");if(pin)pin.onclick=async e=>{e.stopPropagation();const r=await api("/api/idea-pin",{id:t.id,pinned:!t.pinned});if(!r.ok)toast("⚠ "+r.msg);else load();};
  el.querySelector(".idea-delete").onclick=async e=>{e.stopPropagation();const r=await requestTaskRemoval(t);if(!r)return;if(!r.ok){alert((r.msg&&r.msg.msg)||r.msg||"删除失败");return;}load();};
  const gallery=(t.idea_images||[]).map(src=>({src:assetSrc(src),alt:"灵感图片"}));
  el.querySelectorAll(".md-imga").forEach(a=>a.onclick=e=>{e.preventDefault();e.stopPropagation();openImagePreview(a,gallery,Number(a.dataset.imageIndex||0));});
  if(active){el.addEventListener("dragstart",e=>{armCardDragClickBlock();setCardDragImage(e,el);el.classList.add("dragging");hideDragOrigin(el);e.dataTransfer.effectAllowed="move";e.dataTransfer.setData(CARD_DRAG_TYPE,t.id);});
  el.addEventListener("dragend",()=>{el.classList.remove("dragging","drag-origin");document.querySelectorAll(".col-body").forEach(b=>b.classList.remove("drop"));document.querySelectorAll(".idea-insert").forEach(x=>x.remove());clearIdeaMergeTarget();flushPendingDragBoardData();});}
  el.addEventListener("click",e=>{if(!consumeCardDragClickBlock())return;e.preventDefault();e.stopImmediatePropagation();},true);
  const hit=el.querySelector(".hit");
  if(hit)hit.onclick=e=>{e.stopPropagation();openDetail(t.id,{q:searchQ,at:SEARCH_HITS?.get(t.id)?.first});};
  el.addEventListener("click",()=>openDetail(t.id,{q:searchQ}));
  el.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target===el){e.preventDefault();openDetail(t.id,{q:searchQ});}});
  return el;
}
// 卡片运行行的状态提醒由多个字段派生；卡片渲染与搜索共用这一份判定，
// 保证“卡片上看得到的提醒文案”就能被搜到，不在两处各写一套优先级。
const WORKTREE_STATUS_LABELS={blocked:"worktree 清理受阻",waiting:"worktree 待清理 · 会话占用",cleaned:"worktree 已清理",not_applicable:"无需清理（Host 或未使用独立 worktree，目录保留）",pending:"worktree 状态待确认 · 点击检查"};
function cardWorktreeState(t){return ["done","archived"].includes(t.status)?(t.worktree_state||"pending"):"";}
function cardStatusState(t){
  const discardPending=t.discard_state==="pending";
  const launchErr=t.launch_error||LAUNCH_FAIL.get(t.id)||"";
  const launchPending=t.launch_state==="pending";
  const launchElapsed=launchPending?launchElapsedSeconds(t.launch_at):0;
  const launchTimedOut=launchPending&&launchElapsed>LAUNCH_TIMEOUT_SECONDS;
  const needsWorkspace=!!t.needs_workspace;
  const needsTool=!!t.needs_tool&&!launchErr;
  const startFailed=t.status==="doing"&&!t.start_succeeded;
  const launchMissing=startFailed&&(needsWorkspace||needsTool);
  // 启动失败本身已经是当前唯一待处理信号；同卡再显示「新补充」会制造两个并列
  // 行动入口。补充数据仍保留，启动恢复后卡片回真实 done 列时会重新显示。
  const showSupp=t.status==="done"&&t.has_supplement&&!launchErr;
  // 自动归档被脏 worktree 拦下的 done 卡。新补充意味着用户要重开处理，行动入口让给它。
  const archiveBlocked=t.status==="done"&&t.archive_state==="blocked"&&!showSupp;
  // 完成/归档后 worktree 清理受阻（被进程占用、未提交、未合入…）。点击重试一次定向清理。
  const worktreeBlocked=["done","archived"].includes(t.status)&&t.worktree_state==="blocked";
  const canAssignRepo=!t.repo&&["doing","done"].includes(t.status)&&!discardPending;
  const wtState=cardWorktreeState(t);
  const labels=[["blocked","waiting","pending"].includes(wtState)?WORKTREE_STATUS_LABELS[wtState]:"",discardPending?"待废除":launchErr?"启动失败":launchPending?(launchTimedOut?"启动":"启动中"):
    launchMissing?"未启动":startFailed?"启动失败":archiveBlocked?"归档失败":
    showSupp?"有新的补充":"",canAssignRepo?"未分配仓库":""].filter(Boolean);
  return {discardPending,launchErr,launchPending,launchElapsed,launchTimedOut,needsWorkspace,needsTool,
    startFailed,launchMissing,showSupp,archiveBlocked,worktreeBlocked,canAssignRepo,labels};
}
// 「异常任务」筛选：卡片运行行上出现红色/琥珀色需处理提醒的卡片。待废除是用户主动
// 发起的中间态、「有新的补充」「未分配仓库」是正常待办信号，不算异常。
function cardAnomaly(t){
  const s=cardStatusState(t);
  if(s.discardPending)return false;
  return !!(s.launchErr||s.launchTimedOut||s.startFailed||s.archiveBlocked||s.worktreeBlocked);
}
function card(t){
  if(t.is_idea)return ideaCard(t);
  const el=document.createElement("div");
  const {discardPending,launchErr,launchPending,launchElapsed,launchTimedOut,needsWorkspace,needsTool,
    startFailed,launchMissing,showSupp,archiveBlocked,worktreeBlocked,canAssignRepo}=cardStatusState(t);
  el.className="card"+(t.parent?" child":"")+(discardPending?" discard-pending":"");
  el.tabIndex=0;
  el.draggable=!discardPending;el.dataset.id=t.id;el.dataset.status=t.status;
  if(discardPending)el.dataset.discard="pending";
  if(t.has_supplement)el.dataset.supp="1";
  if(t.has_children)el.dataset.ptask="1";  // 父任务标识：左侧实线（仅视觉，行为同普通卡）
  const pc=PClass[t.priority]||"p1",pasteFx=PENDING_PASTE_FX.get(t.id),readyFx=pasteFx&&pasteFx.ready?pasteFx:null;
  const launchStatus=discardPending
    ?`<span class="launch-status discard with-icon" title="${esc(t.discard_error||"关闭关联会话后自动删除")}">${IC_DISCARD_PENDING}${t.discard_error?"删除受阻":"待删除 · 等待会话退出"}</span>`
    :(launchErr?`<button class="launch-status error with-icon launch-retry" type="button" data-launch-tip="${esc(launchErr)}" aria-label="启动失败，点击重新执行；失败原因：${esc(launchErr)}">${IC_LAUNCH_ALERT}启动失败</button>`
    :(launchPending?`<span class="launch-status pending with-icon"${launchTimedOut?" hidden":""} aria-label="Agent 启动中，已持续 ${launchElapsedLabel(launchElapsed)}">${IC_LAUNCH_PENDING}启动中 <span data-launch-elapsed>${launchElapsedLabel(launchElapsed)}</span></span><button class="launch-status timeout with-icon launch-timeout" type="button"${launchTimedOut?"":" hidden"} aria-label="启动已持续 ${launchElapsedLabel(launchElapsed)}，点击查看详情"><span aria-hidden="true">⧗</span> 启动 <span data-launch-elapsed>${launchElapsedLabel(launchElapsed)}</span></button>`
    :(launchMissing?`<button class="launch-status missing with-icon launch-missing" type="button" aria-label="Agent 未启动，点击继续启动">${IC_LAUNCH_PLAY}未启动</button>`
    :(startFailed?`<button class="launch-status error with-icon launch-retry" type="button" data-launch-tip="Agent 尚未成功启动；点击重新执行" aria-label="Agent 启动失败；点击重新执行">${IC_LAUNCH_ALERT}启动失败</button>`
    :(archiveBlocked?`<button class="launch-status error with-icon archive-blocked" type="button" data-launch-tip="${esc(t.archive_error||"自动归档终止")}；点击确认处理" aria-label="自动归档失败：${esc(t.archive_error||"")}；点击确认处理">${IC_LAUNCH_ALERT}归档失败</button>`
    :"")))));
  const wtState=cardWorktreeState(t);
  const wtLabel=WORKTREE_STATUS_LABELS[wtState]||WORKTREE_STATUS_LABELS.pending;
  const wtTip=t.worktree_error||{waiting:"会话仍在使用目录；退出对应会话后自动再检查并清理，也可点击重试",blocked:"worktree 清理受阻；请查看原因，处理后点击重试",pending:"目录仍存在，但没有可用的检查结论；点击立即检查，满足安全条件时清理"}[wtState]||"";
  const wtRetry=["blocked","waiting","pending"].includes(wtState);
  const worktreeLine=wtRetry?`<div class="meta worktree-meta"><button class="launch-status ${wtState==="blocked"?"error with-icon ":""}${wtState==="pending"?"worktree-pending ":wtState==="waiting"?"worktree-waiting ":""}worktree-blocked" type="button" data-launch-tip="${esc(wtTip)}" title="${esc(wtTip)}" aria-label="${esc(wtLabel+"："+wtTip)}">${wtState==="blocked"?IC_LAUNCH_ALERT:""}${wtLabel}</button></div>`:"";
  const supplementStatus=showSupp?`<button class="launch-status with-icon supplement-reopen" type="button" title="完成后又粘贴了新内容，点击移回进行中">${IC_RESUME}有新的补充</button>`:"";
  const activeStatus=launchStatus||supplementStatus;
  const repoChain=t.repo?`<span class="repo-name">${IC_FOLDER}<span>${esc(t.repo)}</span></span>`+
    (t.branch?`<span class="branch-name">${IC_BRANCH}<span>${esc(t.branch)}</span></span>`:""):"";
  const repoLine=repoChain?`<div class="meta repo-meta"><span class="chain" title="${esc([t.repo,t.branch].filter(Boolean).join(" / "))}">${repoChain}</span></div>`:
    (canAssignRepo?`<div class="meta repo-meta"><button class="unassigned-repo repo-workspace-pick" type="button" title="${needsWorkspace?"未分配仓库，Agent 尚未启动；点击分配并启动":"没有关联仓库，点击分配"}">${IC_FOLDER}未分配仓库</button></div>`:"");
  // 启动握手完成前 owner_tool 可能尚未写回；此时 launch_tool 才是本次明确选择的工具。
  const runtimeTool=launchPending?(t.launch_tool||t.owner_tool):(launchMissing?"":t.owner_tool);
  const runtimeRight=(activeStatus||runtimeTool)?`<span class="runtime-right">${activeStatus}${runtimeTool?toolChip(runtimeTool):""}</span>`:"";
  const deferPasteTime=!!readyFx&&t.time_label==="补充于";
  const regularTime=`<span class="t${deferPasteTime?" paste-time-pending":""}" title="${esc(t.time_label)} ${esc(t.time_value||"?")}">`+
        `<i class="verb">${esc(t.time_label||"")}</i>${t.time_label?" ":""}${esc(t.time_rel||t.time_value||"?")}</span>`;
  const pasteReceipt=deferPasteTime?`<span class="paste-receipt-inline" title="已补充：${esc(readyFx.snippet)}"><span class="paste-receipt-icon">↻</span><span class="paste-receipt-text">${esc(readyFx.snippet)}</span></span>`:"";
  const runtimeTime=deferPasteTime?`<span class="paste-time-slot">${regularTime}${pasteReceipt}</span>`:regularTime;
  const runtimeLine=`<div class="meta run-meta">${runtimeTime}${runtimeRight}</div>`;
  const tagValues=t.tags||[],tagEditable=!discardPending&&t.status!=="archived";
  const tagAction=tagEditable&&tagValues.length
    ?`<button type="button" class="tag-add card-tag-add-action tag-edit" title="编辑标签" aria-label="编辑标签">${IC_PLUS}</button>`:"";
  const cornerTagAction=tagEditable&&!tagValues.length
    ?`<button type="button" class="tag-add corner-tag-add-action tag-edit" title="添加标签" aria-label="添加标签">${IC_TAG}</button>`:"";
  el.innerHTML=
    `<span class="card-corner">${cornerTagAction}<button class="del"${discardPending?' disabled title="待废除任务已锁定"':' title="删除任务"'}>${IC_TRASH}</button></span>`+
    `<div class="id-row"><span class="pid">${searchQ?markMatches(esc(t.id),searchQ):esc(t.id)}</span>`+
      `<button class="copy" title="复制任务 ID">${IC_COPY}</button></div>`+
    `<div class="title">${titleHtml(t.title,true)}`+
      (t.sub?`<span class="badge sub" title="父任务：子任务进度">${esc(t.sub)}</span>`:"")+
      `<span class="prio ${pc}" title="优先级 ${esc(t.priority)}；请在详情页修改">${t.priority}</span></div>`+
    cardTagHTML(t,tagAction)+
    hitSnippet(t)+
    (t.parent?`<div class="parent-row"><span class="pref" title="${esc(t.parent)} ${esc(t.parent_title||"")}">↳ <span class="pref-id">${esc(t.parent)}</span>${t.parent_title?`<span class="pref-sep">·</span><span class="pref-title">${esc(t.parent_title)}</span>`:""}</span></div>`:"")+
    repoLine+worktreeLine+runtimeLine;
  if(launchPending){el.dataset.launchAt=t.launch_at||"";updateLaunchTimer(el);}
  const pf=el.querySelector(".pref");
  if(pf)pf.onclick=e=>{e.stopPropagation();openDetail(t.parent);};
  el.querySelector(".copy").onclick=async e=>{e.stopPropagation();
    const b=e.currentTarget;await copyText(t.id);copyTip(b);
    b.innerHTML=IC_CHECK;b.classList.add("done");
    setTimeout(()=>{b.innerHTML=IC_COPY;b.classList.remove("done");},1200);};
  el.querySelector(".del").onclick=async e=>{e.stopPropagation();
    if(discardPending)return;
    const r=await requestTaskRemoval(t);
    if(!r)return;
    if(!r.ok){alert((r.msg&&r.msg.msg)||r.msg||"删除失败");return;}
    load();
  };
  el.querySelectorAll(".tag-row [data-tag]").forEach(chip=>chip.onclick=e=>{e.stopPropagation();toggleTagFilter(chip.dataset.tag);});
  const tagEdit=el.querySelector(".tag-edit");
  if(tagEdit)tagEdit.onclick=e=>{e.stopPropagation();
    openTagPicker("card-tags-"+t.id,tagEdit,t.tags||[],"edit",async next=>{
      const r=await api("/api/tags",{id:t.id,tags:next});
      if(!r.ok)throw new Error(r.msg||"标签保存失败");
      t.tags=r.msg||[];const live=(DATA.tasks||[]).find(x=>x.id===t.id);if(live)live.tags=t.tags;
      await load();return t.tags;
    });
  };
  const retry=el.querySelector(".launch-retry");
  if(retry){
    const showTip=()=>showLaunchTip(retry,retry.dataset.launchTip||launchErr);
    retry.onmouseenter=showTip;retry.onfocus=showTip;
    retry.onmouseleave=hideLaunchTip;retry.onblur=hideLaunchTip;
    retry.onclick=async e=>{e.stopPropagation();hideLaunchTip();
      const all=await detectTools(),last=resumeTool(t.launch_tool||t.owner_tool);
      const tools=all.includes(last)?[last,...all.filter(tool=>tool!==last)]:all;
      pickToolAndLaunch(t.id,el,"execute",tools,"重新执行","card",null,{lastUsed:last});};
  }
  const archiveBlockedBtn=el.querySelector(".archive-blocked");
  if(archiveBlockedBtn){
    const showTip=()=>showLaunchTip(archiveBlockedBtn,archiveBlockedBtn.dataset.launchTip);
    archiveBlockedBtn.onmouseenter=showTip;archiveBlockedBtn.onfocus=showTip;
    archiveBlockedBtn.onmouseleave=hideLaunchTip;archiveBlockedBtn.onblur=hideLaunchTip;
    archiveBlockedBtn.onclick=async e=>{e.stopPropagation();hideLaunchTip();
      // 先原样请求：worktree 已被用户清干净时后端直接放行，不用再弹框。
      const r=await moveTask(t.id,"archived");
      if(r.ok)toast(r.msg&&String(r.msg).startsWith("⚠")?r.msg:"✓ 已归档");
      else if(r.msg)toast("⚠ "+r.msg);
      load();};
  }
  const worktreeBlockedBtn=el.querySelector(".worktree-blocked");
  if(worktreeBlockedBtn){
    const showTip=()=>showLaunchTip(worktreeBlockedBtn,worktreeBlockedBtn.dataset.launchTip);
    worktreeBlockedBtn.onmouseenter=showTip;worktreeBlockedBtn.onfocus=showTip;
    worktreeBlockedBtn.onmouseleave=hideLaunchTip;worktreeBlockedBtn.onblur=hideLaunchTip;
    worktreeBlockedBtn.onclick=async e=>{e.stopPropagation();hideLaunchTip();
      worktreeBlockedBtn.disabled=true;
      const r=await api("/api/worktree-cleanup",{id:t.id});
      worktreeBlockedBtn.disabled=false;
      await load();
      const current=(DATA.tasks||[]).find(x=>x.id===t.id)||t;
      if(!r.ok||["blocked","waiting"].includes(current.worktree_state)){
        const detail=await api("/api/task?id="+encodeURIComponent(t.id));
        const canResume=!!(detail&&detail.session_id&&resumeTool(detail.owner_tool));
        const proceed=await showTaskActionModal({title:"worktree 仍无法清理",
          body:`<pre style="white-space:pre-wrap;max-height:240px;overflow:auto">${esc(r.msg||current.worktree_error||"原因未知")}</pre>`+
            `<div>${canResume?"恢复原对话后，会自动发送清理错误日志，请 AI 检查并处理。":"任务没有可恢复的会话，请先手动处理上述原因，再重试清理。"}</div>`,
          confirmLabel:canResume?"恢复对话并处理":"知道了"});
        if(proceed&&canResume){
          const lr=await launchAgent(t.id,"resume","",{cleanup_recovery:true});
          toast((lr.ok?"✓ ":"⚠ ")+(lr.msg||"恢复失败"));
          await load();
        }
      }else toast(r.msg&&r.msg!=="已清理 worktree"?r.msg:"✓ 已清理 worktree");};
  }
  const launchMissingButton=el.querySelector(".launch-missing");
  if(launchMissingButton)launchMissingButton.onclick=e=>{e.stopPropagation();
    if(needsWorkspace){pickWorkspaceAndLaunch(t,launchMissingButton);return;}
    pickToolAndLaunch(t.id,launchMissingButton,"execute",null,"选择 AI 工具并启动");
  };
  const repoWorkspacePick=el.querySelector(".repo-workspace-pick");
  if(repoWorkspacePick)repoWorkspacePick.onclick=e=>{
    e.stopPropagation();
    if(needsWorkspace){pickWorkspaceAndLaunch(t,repoWorkspacePick);return;}
    openProjectPicker("card-repo-pick-"+t.id,repoWorkspacePick,"__none",async wt=>{
      const saved=await api("/api/fields",{id:t.id,worktree:wt});
      if(!saved.ok){toast("⚠ "+(saved.msg||"仓库设置失败"));return;}
      toast("✓ 已分配仓库");await load();
    },`为 ${t.id} 选择仓库`);
  };
  const supplementReopen=el.querySelector(".supplement-reopen");
  if(supplementReopen)supplementReopen.onclick=async e=>{
    e.stopPropagation();
    const r=await api("/api/move",{id:t.id,status:"doing"});
    if(!r.ok){toast("⚠ "+(r.msg||"无法移回进行中"));return;}
    if(t.wt){
      if(!(await detectTools()).length){toast(missingToolsMessage());await load();return;}
      if(!t.owner_tool&&(DATA.available_tools||[]).length>=2){
        await load();
        const anchor=document.querySelector(`.card[data-id="${CSS.escape(t.id)}"]`);
        pickToolAndLaunch(t.id,anchor);return;
      }
      await launchAgent(t.id,"execute",t.owner_tool||(DATA.available_tools||[])[0]||"");
    }
    load();
  };
  const launchTimeout=el.querySelector(".launch-timeout");
  if(launchTimeout)launchTimeout.onclick=e=>{e.stopPropagation();openDetail(t.id);};
  if(!discardPending){
    el.addEventListener("dragstart",e=>{armCardDragClickBlock();noteCardGrab(e,el);
      el.classList.add("dragging");hideDragOrigin(el);
      if(!t.wt)refreshRepoOptions().catch(()=>{});
      e.dataTransfer.effectAllowed="move";e.dataTransfer.setData(CARD_DRAG_TYPE,t.id);});
    el.addEventListener("dragend",()=>{el.classList.remove("dragging","drag-origin");
      document.querySelectorAll(".col-body").forEach(b=>b.classList.remove("drop"));
      flushPendingDragBoardData();});
  }
  el.addEventListener("click",e=>{if(!consumeCardDragClickBlock())return;
    e.preventDefault();e.stopImmediatePropagation();},true);
  const hit=el.querySelector(".hit");
  if(hit)hit.onclick=e=>{e.stopPropagation();openDetail(t.id,{q:searchQ,at:SEARCH_HITS?.get(t.id)?.first});};
  el.addEventListener("click",()=>openDetail(t.id,{q:searchQ}));
  el.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target===el){e.preventDefault();openDetail(t.id,{q:searchQ});}});
  return el;
}
function assetSrc(p){
  if(p.indexOf("../assets/")===0)return "/assets/"+encodeURIComponent(p.slice(10));
  // 阅读页内的相对资源：直接按当前资源 path 解析。三个 namespace 走同一条规则，
  // 不再需要授权参数——后端按 namespace 自行判定读取范围。
  if(DOC_SOURCE&&!/^(?:[a-z][a-z0-9+.-]*:|\/|#)/i.test(p)){
    try{return new URL(p,new URL(DOC_SOURCE,location.origin)).pathname;}catch(_){}
  }
  return p;
}
function repoDocSrc(p){
  const m=(p||"").match(/^pins-repo:\/\/(p-[0-9a-z]{4})\/(.+)$/i);
  if(!m)return "#";
  // pins doc 落盘时已对 repo 相对路径做过 URL 编码，这里直接沿用，避免 %20 被二次编码。
  return "/repo/"+encodeURIComponent(m[1])+"/"+m[2];
}
function inlineRepoDocumentHref(path){
  const task=(curDetail&&curDetail.id)||QS.get("task")||"";
  if(!task)return "";
  const encoded=(path||"").split("/").map(part=>{
    try{return encodeURIComponent(decodeURIComponent(part));}
    catch(_){return encodeURIComponent(part);}
  }).join("/");
  return documentViewerHref("/repo/"+encodeURIComponent(task)+"/"+encoded);
}
function isMarkdownDocument(src,label){
  return [label,src].some(raw=>{
    let value=raw||"";try{value=decodeURIComponent(value);}catch(_){}
    return /\.(?:md|markdown)$/i.test(value.split(/[?#]/)[0]);
  });
}
function isCsvDocument(src,label){
  return [label,src].some(raw=>{
    let value=raw||"";try{value=decodeURIComponent(value);}catch(_){}
    return /\.csv$/i.test(value.split(/[?#]/)[0]);
  });
}
function isPdfDocument(src,label){
  return [label,src].some(raw=>{
    let value=raw||"";try{value=decodeURIComponent(value);}catch(_){}
    return /\.pdf$/i.test(value.split(/[?#]/)[0]);
  });
}
// 看板侧打开文档时的来源页面：回到当前任务详情。
function boardReturnHref(){
  const task=(curDetail&&curDetail.id)||QS.get("task")||"";
  return task?"/?task="+encodeURIComponent(task):"";
}
// 阅读器 URL = /view + 资源 path；from 表示来源页面，固定版本入口另加 version=exact。
// 标题由文档 H1 或资源 basename 推导，不再有 name；返回上下文只有 from，不再有 task。
function documentViewerHref(src,from){
  const target="/view"+src;
  const ref=from===undefined?boardReturnHref():(from||"");
  return ref?target+"?from="+encodeURIComponent(ref):target;
}
function renderDocumentLinks(lines){
  const groups={task:[],repo:[]},fallback=[];
  for(const raw of lines){
    if(!raw.trim())continue;
    const m=raw.match(/^\s*-\s+\[([^\]\n]+)\]\(((?:\.\.\/assets\/|pins-repo:\/\/)[^()\s]+)\)\s*·\s*(任务文档|Repo 文档)\s*$/);
    if(!m){fallback.push(raw);continue;}
    const label=m[1],src=m[2],isRepo=m[3]==="Repo 文档";
    const resolved=isRepo?repoDocSrc(src):assetSrc(src);
    const markdown=isMarkdownDocument(src,label),csv=isCsvDocument(src,label);
    const href=(markdown||csv||isPdfDocument(src,label))?documentViewerHref(resolved):resolved;
    let decoded=label;try{decoded=decodeURIComponent(decoded);}catch(_){}
    const icon=isCsvDocument(src,decoded)?"csv":"md";
    let path="";
    if(isRepo){
      const pm=src.match(/^pins-repo:\/\/p-[0-9a-z]{4}\/(.+)$/i);
      if(pm){let rel=pm[1];try{rel=decodeURIComponent(rel);}catch(_){}const slash=rel.lastIndexOf("/");path=slash>=0?rel.slice(0,slash+1):"";}
    }
    groups[isRepo?"repo":"task"].push({
      label,href,icon,sameTab:markdown,path:isRepo?path:"~/.pins/assets/",ref:src
    });
  }
  const groupHtml=(key,title,note)=>{
    const docs=groups[key];if(!docs.length)return "";
    const rows=docs.map(d=>`<div class="doc-link-row">`+
      `<a class="doc-link-open" href="${d.href}"${d.sameTab?"":' target="_blank" rel="noopener"'}>`+
      `<span class="doc-file-icon doc-file-icon-${d.icon}" aria-hidden="true"></span>`+
      `<span class="doc-link-name">${esc(d.label)}</span></a>`+
      `<button class="doc-reveal" data-ref="${esc(d.ref)}" title="在 Finder 中显示" aria-label="在 Finder 中显示 ${esc(d.label)}">`+
      `<span class="doc-link-path">${esc(d.path)}</span><span class="doc-reveal-icon">${IC_REVEAL}</span></button>`+
      `</div>`).join("");
    return `<section class="doc-link-group"><div class="doc-link-group-head">`+
      `<span class="doc-link-group-title">${title}</span>`+(note?`<span class="doc-link-group-note">${note}</span>`:"")+
      `</div><div class="doc-link-list">${rows}</div></section>`;
  };
  const grouped=groupHtml("repo","项目文档","")+groupHtml("task","任务文档","");
  const rest=fallback.length?`<div class="doc-links-fallback">${mdBlock(fallback)}</div>`:"";
  return grouped+rest;
}
function taskDocumentHref(doc){
  const src=doc.ref.startsWith("pins-repo://")?repoDocSrc(doc.ref):assetSrc(doc.ref);
  return (isMarkdownDocument(doc.ref,doc.label)||isCsvDocument(doc.ref,doc.label)||isPdfDocument(doc.ref,doc.label))?documentViewerHref(src):src;
}
function taskDocumentPath(doc){
  if(doc.ref.startsWith("pins-repo://")){
    if(doc.logical_path)return doc.logical_path;
    const match=doc.ref.match(/^pins-repo:\/\/p-[0-9a-z]{4}\/(.+)$/i);
    if(!match)return doc.ref;
    try{return decodeURIComponent(match[1]);}catch(_){return match[1];}
  }
  const prefix="../assets/";
  if(doc.ref.startsWith(prefix)){
    let name=doc.ref.slice(prefix.length);
    try{name=decodeURIComponent(name);}catch(_){}
    return "~/.pins/assets/"+name;
  }
  return doc.ref;
}
function taskDocumentLabel(doc){
  if(!doc.is_image)return doc.label;
  let path=doc.logical_path||doc.ref||"";
  const repo=path.match(/^pins-repo:\/\/p-[0-9a-z]{4}\/(.+)$/i);
  if(repo)path=repo[1];
  if(path.startsWith("../assets/"))path=path.slice("../assets/".length);
  try{path=decodeURIComponent(path);}catch(_){}
  return path.split("/").filter(Boolean).pop()||doc.label;
}
function taskDocumentKind(doc,label){
  if(doc.is_image)return "image";
  const path=(doc.logical_path||doc.label||doc.ref||label||"").split(/[?#]/)[0];
  if(/\.(?:md|markdown)$/i.test(path))return "markdown";
  if(/\.(?:csv|tsv|xls|xlsx)$/i.test(path))return "table";
  if(/\.html?$/i.test(path))return "web";
  return "other";
}
function taskDocumentIcon(doc,label){
  return {image:"image",markdown:"md",table:"csv",web:"html",other:"other"}[taskDocumentKind(doc,label)];
}
function taskDocumentName(label){
  const chars=Array.from(label||""),tailLength=chars.length>16?Math.min(8,chars.length):0;
  const head=tailLength?chars.slice(0,-tailLength).join(""):chars.join("");
  const tail=tailLength?chars.slice(-tailLength).join(""):"";
  return `<span class="doc-side-name"><span class="doc-side-name-head">${esc(head)}</span>`+
    (tail?`<span class="doc-side-name-tail">${esc(tail)}</span>`:"")+`</span>`;
}
function taskDocumentTipAttrs(doc,path){
  return ` data-file-path="${esc(path)}" data-file-role="${doc.role==="output"?"产出":"来源"}" data-file-time="${esc(doc.time||"")}"`;
}
function taskDocumentRow(doc){
  const label=taskDocumentLabel(doc);
  const icon=`<span class="doc-file-icon doc-file-icon-${taskDocumentIcon(doc,label)}" aria-hidden="true"></span>`;
  const path=taskDocumentPath(doc);
  const badge=doc.ref.startsWith("pins-repo://")?`<span class="doc-side-scope project">项目</span>`:"";
  const search=esc((label+" "+path).toLocaleLowerCase());
  if(!doc.available)return `<div class="doc-side-row doc-side-item missing" data-doc-search="${search}"><span class="doc-side-missing"${taskDocumentTipAttrs(doc,path)}>${icon}${taskDocumentName(label)}${badge}<span class="doc-side-missing-chip">缺失</span></span></div>`;
  const href=taskDocumentHref(doc);
  const image=doc.is_image?`<img class="md-img" src="${href}" alt="${esc(label)}" hidden>`:"";
  const copy=`<button class="doc-side-copy" type="button" data-copy-document-path="${esc(path)}" title="复制路径" aria-label="复制 ${esc(label)} 的路径">${IC_COPY}</button>`;
  const more=`<button class="doc-side-more dd-trigger" type="button" data-doc-index="${doc._index}" title="更多操作" aria-label="${esc(label)} 更多操作">${IC_MORE}</button>`;
  return `<div class="doc-side-row doc-side-item" data-doc-search="${search}"><a class="doc-side-open${doc.is_image?" md-imga":""}" href="${href}"${taskDocumentTipAttrs(doc,path)}${doc.is_image?"":' target="_blank" rel="noopener"'}>${icon}${taskDocumentName(label)}${badge}${image}</a>${copy}${more}</div>`;
}
function taskDocumentImage(doc){
  const label=taskDocumentLabel(doc),path=taskDocumentPath(doc),search=esc((label+" "+path).toLocaleLowerCase());
  if(!doc.available)return `<div class="doc-side-thumb-shell doc-side-item" data-doc-search="${search}"><span class="doc-side-thumb missing"${taskDocumentTipAttrs(doc,path)}><span class="doc-file-icon doc-file-icon-image" aria-hidden="true"></span><span class="doc-side-missing-chip">缺失</span><span class="doc-side-thumb-name">${esc(label)}</span></span></div>`;
  const href=taskDocumentHref(doc);
  const more=`<button class="doc-side-more dd-trigger" type="button" data-doc-index="${doc._index}" title="更多操作" aria-label="${esc(label)} 更多操作">${IC_MORE}</button>`;
  return `<div class="doc-side-thumb-shell doc-side-item" data-doc-search="${search}"><a class="doc-side-thumb md-imga" href="${href}"${taskDocumentTipAttrs(doc,path)}><img src="${href}" alt="${esc(label)}" loading="lazy"><span class="doc-side-thumb-name">${esc(label)}</span></a>${more}</div>`;
}
function taskDocumentCluster(kind,items){
  if(!items.length)return "";
  const labels={markdown:"Markdown",table:"表格",web:"网页",other:"其它",image:"图片"},image=kind==="image";
  const body=image?`<div class="doc-side-image-grid">${items.map(taskDocumentImage).join("")}</div>`:items.map(taskDocumentRow).join("");
  const toggle=image?`<button class="doc-side-cluster-toggle" type="button" aria-expanded="true" aria-label="收起图片"><span>${IC_CHEV}</span></button>`:"";
  return `<section class="doc-side-cluster${image?" image":""}" data-doc-cluster="${kind}"><div class="doc-side-cluster-head"><span>${labels[kind]}</span><span class="doc-side-cluster-count">${items.length}</span><span class="doc-side-cluster-line"></span>${toggle}</div><div class="doc-side-cluster-body">${body}</div></section>`;
}
function renderTaskDocuments(d){
  const docs=(d.documents||[]).map((x,i)=>Object.assign({_index:i},x)),inputs=docs.filter(x=>x.role==="input"),outputs=docs.filter(x=>x.role==="output");
  const group=(key,title,items)=>{
    const buckets={markdown:[],table:[],web:[],other:[],image:[]};
    items.forEach(doc=>buckets[taskDocumentKind(doc,taskDocumentLabel(doc))].push(doc));
    Object.values(buckets).forEach(rows=>rows.sort((a,b)=>(b.time||"").localeCompare(a.time||"")||a._index-b._index));
    const clusters=["markdown","table","web","other","image"].map(kind=>taskDocumentCluster(kind,buckets[kind])).join("");
    const search=items.length>=12?`<button class="doc-side-search-open" type="button" data-title="${title}" title="搜索${title}" aria-label="搜索${title}">${IC_SEARCH}</button><label class="doc-side-search-wrap" hidden>${IC_SEARCH}<input class="doc-side-search" type="search" placeholder="搜索${title}…" aria-label="搜索${title}"><button class="doc-side-search-close" type="button" title="关闭搜索" aria-label="关闭搜索">${IC_X}</button></label>`:"";
    return `<section class="doc-side-subgroup${items.length?"":" collapsed"}" data-doc-group="${key}"><div class="doc-side-subhead"><span class="doc-side-subtitle">${title}</span><span class="doc-side-subcount">${items.length}</span>${search}<button class="doc-side-subtoggle" type="button" data-title="${title}" aria-expanded="${items.length?"true":"false"}" aria-label="${items.length?"收起":"展开"}${title}"><span class="doc-side-subchev">${IC_CHEV}</span></button></div><div class="doc-side-list">${items.length?clusters:`<div class="doc-side-empty">暂无${title}</div>`}<div class="doc-side-filter-empty" hidden>没有匹配的文件</div></div></section>`;
  };
  return group("outputs","产出",outputs)+group("inputs","来源",inputs);
}
function openTaskDocumentRecord(doc){
  if(!doc||!doc.available)return;
  const href=taskDocumentHref(doc);
  if(doc.is_image){
    const a=document.createElement("a");a.className="md-imga";a.href=href;
    a.innerHTML=`<img src="${href}" alt="${esc(doc.label||"图片")}">`;
    document.body.appendChild(a);openImagePreview(a);a.remove();return;
  }
  window.open(href,"_blank","noopener");
}
function documentCandidateGroups(d,doc,query="",hits=null){
  const referenced=new Set((doc.referenced_to||[]).map(x=>x.id));
  const children=new Set((d.children||[]).map(x=>x.id));
  const rows=(DATA.tasks||[]).filter(t=>t.id!==d.id&&t.status!=="archived")
    .filter(t=>!doc.ref.startsWith("pins-repo://")||t.repo===d.repo)
    .filter(t=>!query||!hits||hits.has(t.id));
  const buckets=[
    ["本任务的子任务",t=>children.has(t.id)],
    [d.parent?`同一归属需求下（${d.parent_title||d.parent}）`:"同一归属需求下",t=>!!d.parent&&t.parent===d.parent],
    [`${d.repo||"当前项目"} 最近`,t=>!!d.repo&&t.repo===d.repo],
    ["其它任务",()=>true],
  ],used=new Set(),groups=[];
  for(const [title,test] of buckets){
    const items=rows.filter(t=>!used.has(t.id)&&test(t));
    items.forEach(t=>used.add(t.id));
    if(items.length)groups.push({title,items:items.map(t=>Object.assign({},t,{referenced:referenced.has(t.id)}))});
  }
  return groups;
}
function showDocumentPicker(d,doc){
  const wrap=document.createElement("div");wrap.className="delModalWrap docPickerModal";
  wrap.innerHTML='<div class="delModalBox" role="dialog" aria-modal="true" aria-labelledby="docPickerTitle">'+
    '<div class="delModalTitle" id="docPickerTitle">引用到其它任务</div>'+
    '<div class="doc-picker-search"><span>⌕</span><input type="search" placeholder="搜索任务标题或 id…"></div>'+
    '<div class="doc-picker-list"></div><button type="button" class="doc-picker-create">＋ 新建施工任务…</button></div>';
  const input=wrap.querySelector("input"),list=wrap.querySelector(".doc-picker-list");
  let searchSeq=0,timer=null;
  const statusText={idea:"灵感",backlog:"待办",doing:"进行中",done:"完成"};
  const draw=(query="",hits=null)=>{
    const groups=documentCandidateGroups(d,doc,query,hits);
    list.innerHTML=groups.map(group=>`<div class="doc-picker-group">${esc(group.title)}</div>`+
      group.items.map(t=>`<button type="button" class="doc-picker-option" data-id="${t.id}"${t.referenced?" disabled":""}>`+
        `<span class="doc-picker-id">${t.id}</span><span class="doc-picker-title">${esc(t.title)}</span>`+
        `<span class="doc-picker-status">${t.referenced?"已引用":(statusText[t.status]||t.status)}</span></button>`).join("")).join("")||
      '<div class="doc-picker-empty">没有可引用的任务</div>';
    list.querySelectorAll(".doc-picker-option:not(:disabled)").forEach(button=>button.onclick=async()=>{
      button.disabled=true;
      const r=await api("/api/reference-document",{id:d.id,target:button.dataset.id,index:doc._index});
      if(!r.ok){toast("⚠ "+(r.msg||"引用失败"));button.disabled=false;return;}
      wrap.remove();toast("✓ "+r.msg+" ↗");await loadWithDetail(d.id);
      const card=document.querySelector(`.card[data-id="${button.dataset.id}"]`);
      if(card){card.classList.add("pasted");setTimeout(()=>card.classList.remove("pasted"),1200);}
    });
  };
  draw();
  input.oninput=()=>{
    clearTimeout(timer);const query=input.value.trim(),seq=++searchSeq;
    if(!query){draw();return;}
    timer=setTimeout(async()=>{
      try{const r=await api("/api/search?q="+encodeURIComponent(query));
        if(seq===searchSeq)draw(query,new Set(Object.keys((r&&r.hits)||{})));}catch(_){}
    },120);
  };
  wrap.querySelector(".doc-picker-create").onclick=()=>{
    wrap.remove();closeDetail();
    if(statusSel!=="__all"&&statusSel!=="backlog"){statusSel="__all";renderPills();render();}
    const body=document.querySelector('.col-body[data-status="backlog"]');if(!body)return;
    const stem=(doc.label||"文档").replace(/\.[^.]+$/,""),marker=doc.is_image?"!":"";
    const desc=`${marker}[${doc.label}](${doc.ref})`;
    showAddForm(body,"backlog",{title:doc.is_image?"":("按文档施工："+stem).slice(0,30),desc,
      autoTitle:!doc.is_image,documents:doc.is_image?[]:[doc.label],
      titleSource:"document_picker",
      repo:d.repo,worktree:d.eff_worktree||d.worktree||"",
      parent:d.parent||(!d.is_idea?d.id:""),referenceSource:d.id});
    body.scrollTo({top:0});
  };
  wrap.onclick=e=>{if(e.target===wrap)wrap.remove();};
  wrap.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();wrap.remove();}};
  document.body.appendChild(wrap);input.focus();
}
function openTaskDocumentMenu(d,doc,button){
  const mutable=d.status!=="archived",available=!!doc.available;
  const items=[];
  if(available){
    const reader=isMarkdownDocument(doc.ref,doc.label)||isCsvDocument(doc.ref,doc.label)||isPdfDocument(doc.ref,doc.label);
    const openLabel=doc.is_image?"预览":(reader?"打开":"在浏览器打开");
    const openIcon=doc.is_image?IC_PREVIEW:(reader?IC_READER:IC_REVEAL);
    items.push(["open",`${openIcon}<span>${openLabel}</span>`],["reveal",`${IC_FOLDER}<span>在 Finder 中显示</span>`],["copy",`${IC_COPY}<span>复制路径</span>`]);
    items.push([mutable?"reference":"disabled-reference",`${IC_LINK}<span class="${mutable?"":"doc-menu-disabled"}">引用到其它任务…</span>`]);
  }
  openMenu("doc-actions-"+doc._index,button,items,"",async action=>{
    if(action.startsWith("disabled-"))return;
    if(action==="open"){
      const linked=button.closest(".doc-side-row,.doc-side-thumb-shell")?.querySelector(".doc-side-open,.doc-side-thumb.md-imga");
      if(linked)linked.click();else openTaskDocumentRecord(doc);return;
    }
    if(action==="reveal"){
      const r=await api("/api/reveal-document",{id:d.id,ref:doc.ref});
      toast((r.ok?"✓ ":"⚠ ")+(r.msg||"Finder 操作失败"));return;
    }
    if(action==="copy"){await copyText(taskDocumentPath(doc));toast("✓ 已复制路径");return;}
    if(action==="reference"){showDocumentPicker(d,doc);return;}
  },"产物操作");
}
function sideGroup(key,title,icon,body,meta="",collapsible=false,collapsed=false){
  const isCollapsed=collapsible&&collapsed;
  const toggle=collapsible?`<button class="s-group-toggle" type="button" data-title="${title}" aria-expanded="${isCollapsed?"false":"true"}" aria-label="${isCollapsed?"展开":"收起"}${title}"><span class="s-group-chev">${IC_CHEV}</span></button>`:"";
  return `<div class="s-grp${collapsible?" collapsible":""}${isCollapsed?" collapsed":""}" data-side-group="${key}"><div class="s-t"><span class="s-title-icon">${icon}</span><span class="s-title-label">${title}</span>${meta?`<span class="s-t-meta">${meta}</span>`:""}${toggle}</div><div class="s-gbody">${body}</div></div>`;
}
function documentRelativeHref(src,label){
  if(!DOC_SOURCE)return "";
  if(src.startsWith("#"))return src;
  try{
    const u=new URL(src,new URL(DOC_SOURCE,location.origin));
    if(u.origin!==location.origin)return "";
    const resolved=u.pathname+u.search+u.hash;
    // 把当前阅读页显式记成来源。不能依赖 document.referrer：浏览器前进/后退恢复
    // 页面时 referrer 可能指向刚离开的子文档，导致返回按钮在 A↔B 之间循环。
    if((isMarkdownDocument(src,label)||isCsvDocument(src,label)||isPdfDocument(src,label))&&validDocumentSource(u.pathname))
      return documentViewerHref(resolved,location.pathname+location.search+location.hash);
    return resolved;
  }catch(_){return "";}
}
// 图片加载失败（文件不存在/已被回收/外链失效）时降级成一枚「图片缺失」胶囊，
// 保留文件名方便定位来源，不再露出浏览器自带的破图图标。
function imgMiss(el){
  const a=el.closest("a.md-imga");if(!a)return;
  const src=el.getAttribute("src")||"";
  let name=src.split("/").pop()||src;
  try{name=decodeURIComponent(name);}catch(e){}
  const s=document.createElement("span");
  s.className="md-img-missing";s.title=src;s.textContent="🖼 图片缺失："+name;
  a.replaceWith(s);
}
// 正文（标题/描述/补充/进度日志）里提到的任务 id（例如）自动识别成可跳转的胶囊：
// 只认库里真实存在的 id，避免误伤长得像但并非 id 的普通文本；引用到自身也照样可点
// （落到当前详情页是无害的空操作，不需要特殊剔除）。
const ID_RE=/\bp-[0-9a-z]{4}\b/gi;
function linkIds(html){
  return html.replace(ID_RE,m=>{
    const id=m.toLowerCase();
    const rt=(DATA&&DATA.tasks||[]).find(x=>x.id===id);
    if(!rt)return m;
    return `<a class="ref-pill" href="/?task=${rt.id}" data-id="${rt.id}" title="${esc(rt.title||"")}">${m}</a>`;
  });
}
function titleHtml(title,hl){
  const html=linkIds(esc(title||""));
  return (hl&&searchQ)?markMatches(html,searchQ):html;
}
// 只在纯文本片段里插 <mark>，跳过 <...> 标签本身，避免破坏 ref-pill 等已生成的 HTML 结构
function markMatches(html,q){
  const qEsc=esc(q).toLowerCase();
  if(!qEsc)return html;
  return html.replace(/(<[^>]+>)|([^<]+)/g,(m,tag,text)=>{
    if(tag)return tag;
    const lower=text.toLowerCase();
    let out="",pos=0,idx=lower.indexOf(qEsc);
    while(idx>=0){
      out+=text.slice(pos,idx)+"<mark>"+text.slice(idx,idx+qEsc.length)+"</mark>";
      pos=idx+qEsc.length;
      idx=lower.indexOf(qEsc,pos);
    }
    return out+text.slice(pos);
  });
}
function mdLink(s){
  const toks=[];
  const tok=h=>{toks.push(h);return "\x00"+(toks.length-1)+"\x00";};
  // 行内代码最先整段抽走：内容按字面渲染，不参与图片/加粗/斜体/任务id/URL 等任何
  // 后续变换——必须排在图片之前，否则正文里用 `![图片](../assets/xxx.png)` 举例
  // 讲 markdown 语法时会被渲染成一张真实（且必然加载失败）的图。
  let t=esc(s).replace(/`([^`\n]+)`/g,(_,c)=>tok(`<code class="md-code">${c}</code>`));
  // Markdown 文档里常用的 <br> / <br/> / <br /> 只承担换行语义：在整体转义后
  // 单独恢复这一种安全标签；行内代码已先抽走，其它 HTML 继续按字面展示。
  t=t.replace(/&lt;br\s*\/?&gt;/gi,()=>tok("<br>"));
  // 独立文档允许无属性的 mark 表达修改内容，另放行 class="good"/"bad" 两个固定值
  // 标最好/最差；只输出固定样式，其他属性与 HTML 仍转义。
  if(DOC_SOURCE)t=t.replace(/&lt;mark(?: class=&quot;(good|bad)&quot;)?&gt;((?:(?!&lt;\/?mark\b)[\s\S])+?)&lt;\/mark&gt;/gi,
    (_,tone,content)=>`<mark class="${tone?"md-"+tone.toLowerCase():"md-change"}">${content}</mark>`);
  // ![alt](src) 抽成占位符，避免 src 里的 http 链接被下面的 URL 自动链接二次处理
  t=t.replace(/!\[([^\]]*)\]\(([^()\s]+)\)/g,(_,alt,src)=>{
    const u=assetSrc(src);
    return tok(`<a class="md-imga" href="${u}"><img class="md-img" src="${u}" alt="${alt}" loading="lazy" onerror="imgMiss(this)"></a>`);
  });
  // 任务文档与 repo docs 绑定使用受控的本地路由：前者只能打开 assets 中已复制的
  // doc-* 文件，后者交给后端按任务仓库 + docs/ 路径二次校验。先抽走，避免 URL
  // 自动链接重复处理。
  t=t.replace(/\[([^\]\n]+)\]\(((?:\.\.\/assets\/|pins-repo:\/\/)[^()\s]+)\)/g,(_,txt,src)=>{
    const u=src.indexOf("pins-repo://")===0?repoDocSrc(src):assetSrc(src);
    const markdown=isMarkdownDocument(src,txt),csv=isCsvDocument(src,txt);
    const href=(markdown||csv||isPdfDocument(src,txt))?documentViewerHref(u):u;
    const icon=csv?"csv":"md";
    return tok(`<a class="md-doc" href="${href}"${markdown?"":' target="_blank" rel="noopener"'}><span class="doc-file-icon doc-file-icon-${icon}" aria-hidden="true"></span>${txt}</a>`);
  });
  // 任务正文里明确写成 Markdown 链接的 repo docs 文档，和裸路径复用同一阅读入口。
  // 必须在普通相对链接保护之前抽走；图片语法不命中，仍沿用上面的图片渲染规则。
  if(!DOC_SOURCE)t=t.replace(
    /(?<!!)\[([^\]\n]+)\]\(((?:docs\/)[^()\s]+?\.(?:md|markdown))\)/gi,
    (_,txt,path)=>{
      const href=inlineRepoDocumentHref(path);
      return href?tok(`<a class="md-doc" href="${href}"><span class="doc-file-icon doc-file-icon-md" aria-hidden="true"></span>${txt}</a>`):_;
    });
  // 显式链接 [文字](http…)：只认 http(s)（esc 已转义引号，href 无注入面），
  // 生成后同样抽走，防止下面的 URL 自动链接把 href 再包一层
  t=t.replace(/\[([^\]\n]+)\]\((https?:\/\/[a-zA-Z0-9\-._~:/?#\[\]@!$&'*+,;=%]+)\)/g,
    (_,txt,url)=>tok(`<a href="${url}" target="_blank" rel="noopener">${txt}</a>`));
  // 独立文档阅读页支持同目录 Markdown 链接和页内锚点。任务详情不启用这条规则，
  // 避免把普通正文里并非链接意图的相对路径扩大成可访问范围。
  if(DOC_SOURCE)t=t.replace(/\[([^\]\n]+)\]\(([^()\s]+)\)/g,(_,txt,src)=>{
    const u=documentRelativeHref(src,txt);if(!u)return _;
    // 阅读器里的内嵌 Markdown 仍然是“文档”，复用任务详情的文件夹图标与
    // 文档胶囊；页内锚点和其它相对资源继续保持普通链接。
    if(isMarkdownDocument(src,txt))return tok(`<a class="md-doc" href="${u}"><span class="doc-file-icon doc-file-icon-md" aria-hidden="true"></span>${txt}</a>`);
    return tok(`<a href="${u}">${txt}</a>`);
  });
  // 本机绝对路径链接可能使用相对路径作为显示文字。浏览器打不开
  // file:// 目标，之前整段按 Markdown 源码字面显示；改成路径胶囊——显示链接文字、
  // 悬停看完整路径、点击复制路径。相对路径和带 scheme 的目标不命中，仍按源码保护
  // 任务正文里的相对路径不扩大成入口。
  t=t.replace(/(?<!!)\[([^\]\n]+)\]\(((?:\/|~\/)[^()\s]*)\)/g,
    (_,txt,path)=>tok(`<span class="md-file" role="button" tabindex="0" title="${path}（点击在 Finder 中显示；文件不存在则复制路径）" data-path="${path}" onclick="copyMdPath(this)" onkeydown="if(event.key==='Enter')copyMdPath(this)">${txt}</span>`));
  // 上面所有链接规则都已经处理完，剩下的才是本渲染器不解析的普通 Markdown 链接：
  // 保护其完整源码，避免下面的裸 docs/ 路径识别只替换括号内目标，产出半截
  // Markdown + 半截 HTML。这条保护必须排在 http 链接和阅读页相对链接之后——
  // 早于它们就会把两类本该渲染成 <a> 的链接一起当源码抽走。
  t=t.replace(/!?\[[^\]\n]*\]\([^()\s]+\)/g,m=>tok(m));
  // 任务正文里的裸 repo 相对 Markdown 路径直接复用现有文档胶囊和阅读页。只认
  // docs/ 开头、无空格且以 .md/.markdown 结尾的路径；行内代码和其它 Markdown
  // 链接源码已经被上面的 token 抽走，不会重复高亮。阅读页自身不启用，避免把文档
  // 正文中的普通路径扩大成新的入口。
  if(!DOC_SOURCE)t=t.replace(
    /(^|[^A-Za-z0-9_.\/%+\-])((?:docs\/)[^\s<>"'`()\[\]{}，。！？；：、]+?\.(?:md|markdown))(?=$|[^A-Za-z0-9_.\/%+\-])/gi,
    (_,prefix,path)=>{
      const href=inlineRepoDocumentHref(path);
      return href?prefix+tok(`<a class="md-doc" href="${href}"><span class="doc-file-icon doc-file-icon-md" aria-hidden="true"></span>${path}</a>`):_;
    });
  // 粗体/斜体/删除线：内容不跨行、紧贴定界符处不吃空格；斜体只认 *x* 不认 _x_，
  // 避免误伤存量正文里的 snake_case。
  // ***x*** 会先命中粗体（错位一个字符）再命中斜体，恰好得到 em+strong 嵌套。
  t=t.replace(/\*\*([^\s*](?:[^*\n]*[^\s*])?)\*\*/g,"<strong>$1</strong>");
  t=t.replace(/\*([^\s*](?:[^*\n]*[^\s*])?)\*/g,"<em>$1</em>");
  t=t.replace(/~~([^\s~](?:[^~\n]*[^\s~])?)~~/g,"<del>$1</del>");
  // URL 只吃合法 URI 字符（RFC 3986 unreserved+reserved），不能用 [^\s]+：
  // 1) 中文语境里 URL 后面常常紧跟不带空格的全角标点（如「，」「。」），[^\s]+ 会把
  //    这些标点乃至后面整句话都吞进链接；2) URL 可能自带 ?task=p-xxxx 等任务 id。
  //    必须先把完整 URL 抽成占位符，再处理普通文本里的任务 id；否则 linkIds
  //    插入的 ref-pill 会把一条 URL 切成多段链接和裸文本。
  t=t.replace(/(https?:\/\/[a-zA-Z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+)/g,
    (_,url)=>tok(`<a href="${url}" target="_blank" rel="noopener">${url}</a>`));
  t=linkIds(t);
  return t.replace(/\x00(\d+)\x00/g,(_,i)=>toks[+i]);
}
// 与后端 SECTION_HEADERS 同义：只有这些标题才算真正的段落边界，避免用户粘贴的
// 自由文本里恰好带一行 "## 某某" 被误当成新段落、内容被腰斩错位。
const KNOWN_SECS=["描述","补充","关联文档","子任务","进度日志"];
function renderBody(md,status,ownerTool,subCtx,forceReadOnly,textFields,chatCtx){
  const readOnly=status==="archived"||!!forceReadOnly;
  const lockTitle=status==="archived"?"归档任务不可编辑":"待废除任务已锁定；请先取消废除";
  const editLock=readOnly?` disabled aria-disabled="true" title="${lockTitle}"`:"";
  const lines=(md||"").replace(/\r/g,"").split("\n");
  const secs=[];let cur={header:null,lines:[]};
  for(const ln of lines){
    const m=ln.match(/^##\s+(.*)/);
    if(m&&KNOWN_SECS.includes(m[1].trim())){if(cur.header!==null||cur.lines.length)secs.push(cur);cur={header:m[1].trim(),lines:[]};}
    else cur.lines.push(ln);
  }
  if(cur.header!==null||cur.lines.length)secs.push(cur);
  // 正文里压根没有「补充」段的任务（从没被粘贴/新增过）也要能手动新增第一条——
  // 补一个空的「补充」段，插入位置和后端 board_paste 首次建段一致：
  // 关联文档/子任务/进度日志之前；都没有就落在最后。
  if(!secs.some(s=>s.header==="补充")){
    const at=secs.findIndex(s=>s.header==="关联文档"||s.header==="子任务"||s.header==="进度日志");
    const suppSec={header:"补充",lines:[]};
    if(at<0)secs.push(suppSec);else secs.splice(at,0,suppSec);
  }
  // 「子任务」是合成段（不写入正文，数据来自 board_detail 的 children 字段），
  // 只有已有子任务或本次临时展开的顶层任务才展示，固定插在 补充 之后、进度日志之前。
  // 若正文里已有旧迁移数据留下的同名原始段落，则不重复注入，避免渲染冲突。
  if(subCtx&&!secs.some(s=>s.header==="子任务")){
    const at=secs.findIndex(s=>s.header==="进度日志");
    const subSec={header:"子任务",lines:[],synthetic:true};
    if(at<0)secs.push(subSec);else secs.splice(at,0,subSec);
  }
  // 「补充」不支持整段编辑（见 board_edit 注释），只能逐条新增/删除，
  // 所以和关联文档/进度日志/子任务一样不给 ✎ 按钮。
  const noEdit=["进度日志","关联文档","子任务","补充"];
  const suppAddBtn='<button class="supp-add-btn"'+editLock+'>'+IC_PLUS+' 新增补充</button>';
  let html="";
  for(const s of secs){
    // 「关联文档」继续作为稳定存储段存在，但展示统一收口到右栏「文档」。
    if(s.header==="关联文档")continue;
    const editable=s.header!==null&&!noEdit.includes(s.header)&&s.header!=="描述";
    const isSupp=s.header==="补充";
    const sectionLabel=s.header==="描述"?"任务描述":s.header;
    const suppTimeline=isSupp?timeline(s.lines,ownerTool,!readOnly):"";
    if(s.synthetic){
      const ctx=subCtx||{stages:[],done:0,total:0};
      const stages=ctx.stages||[];
      const rowHtml=k=>`<div class="sub-row${k.is_completed?" completed":""}" data-id="${esc(k.id)}">`+
        `<span class="sub-title">${esc(k.title)}</span>`+
        `<span class="sub-meta"><span class="sub-status ${esc(k.status_tone||"todo")}">${esc(k.status_badge||"待办")}</span>`+
        (k.time_label&&k.time_rel?`<span class="sub-time">${esc(k.time_label)} ${esc(k.time_rel)}</span>`:"")+
        `<button class="sub-more dd-trigger" type="button"${readOnly?editLock:` title="管理子任务"`} aria-label="管理子任务 ${esc(k.title)}" data-child-id="${esc(k.id)}">${IC_MORE}</button>`+
        `</span></div>`;
      const showStageHeads=stages.length>0;
      const stageHtml=stage=>`<section class="sub-stage ${esc(stage.state)}">`+
        (showStageHeads?`<div class="sub-stage-head"><span class="sub-stage-title">阶段 ${stage.number}</span></div>`:"")+
        `<div class="sub-group">${(stage.children||[]).map(rowHtml).join("")}`+
        (stage.can_add_children?`<div class="sub-add sub-stage-add"><button class="sub-add-btn"${editLock} data-add-kind="subtask" data-seq="${esc(stage.seq)}">${IC_PLUS} 添加子任务</button></div>`:"")+
        `</div></section>`;
      const allStagesCompleted=stages.length>0&&stages.every(stage=>stage.state==="completed");
      const globalAddHtml=stages.length?`${IC_PLUS} 添加阶段`:`${IC_PLUS} 添加子任务`;
      html+='<div class="d-sec" data-search-field="子任务"><h3 class="no-divider">子任务'+(ctx.total?`<span class="sub-count">${ctx.done}/${ctx.total} 完成</span>`:"")+'</h3>';
      html+='<div class="sec-body">'+
        stages.map(stageHtml).join("")+
        (allStagesCompleted?'':'<div class="sub-add sub-new-stage"><button class="sub-add-btn"'+editLock+' data-add-kind="'+(stages.length?'stage':'subtask')+'">'+globalAddHtml+'</button></div>')+
        '</div></div>';
      continue;
    }
    const noDivider=isSupp||s.header==="进度日志";
    if(s.header==="描述"&&!readOnly){
      const field=(textFields&&textFields.description)||{content:s.lines.join("\n"),base_hash:""};
      html+='<div class="d-sec text-edit-wrap description-edit-wrap" data-search-field="描述" data-kind="description" data-base-hash="'+esc(field.base_hash||'')+'">'+
        '<h3>任务描述<button type="button" class="text-edit-trigger" title="编辑任务描述" aria-label="编辑任务描述">'+IC_EDIT+'</button></h3>'+
        '<div class="sec-body"><div class="text-edit-msg"></div><div class="text-edit-field">'+
        '<div class="existing-text-render">'+mdBlock((field.content||'').replace(/\r/g,'').split('\n'))+'</div>'+
        '<div class="ta-wrap"><textarea class="sec-ta existing-text" placeholder="支持 Markdown，可全屏编辑" readonly>'+esc(field.content||'')+'</textarea>'+
        '<button type="button" class="ta-expand" title="全屏编辑" aria-label="全屏编辑">'+IC_EXPAND+'</button></div>'+
        '<div class="text-edit-boxhint">⏎ 完成 · ⇧⏎ 换行</div></div></div></div>';
      continue;
    }
    html+=`<div data-search-field="${esc(s.header||"描述")}" class="d-sec${s.header==="关联文档"?" doc-links":""}${s.header==="进度日志"?" sec-progress":""}"${editable?` data-h="${esc(s.header)}"`:""}>`;
    const segHead=s.header==="进度日志"&&chatCtx&&chatCtx.available;
    if(s.header!==null)html+=`<h3 class="${segHead?"sec-progress-h":(noDivider?"no-divider":"")}">${s.header==="进度日志"?progressHeadHtml(chatCtx):esc(sectionLabel)}${s.header==="进度日志"?taskSpan(s.lines,status):""}</h3>`;
    if(isSupp){
      // 有内容：列表下方常驻新增按钮；完全没内容：淡化成一个虚线提示框，
      // 悬停才浮现新增按钮，避免空状态还摆一个实心按钮显得太抢眼。
      html+='<div class="sec-body">'+(suppTimeline?suppTimeline+'<div class="supp-add">'+suppAddBtn+'</div>'
        :'<div class="supp-empty"><span class="supp-empty-txt">暂无补充记录</span>'+suppAddBtn+'</div>')+
        "</div></div>";
    }else if(s.header==="进度日志"){
      // 互斥渲染：看进度日志时对话一条不渲染，反之亦然——长对话不撑爆主区的保证。
      if(chatCtx&&chatCtx.available&&chatCtx.view==="chat"){
        html+='<div class="sec-body"><div class="chat" data-loading="1"><div class="chat-empty">加载对话…</div></div></div></div>';
      }else{
        const tl=timeline(s.lines,ownerTool,false,chatCtx&&chatCtx.anchors,chatCtx&&chatCtx.milestones);
        html+='<div class="sec-body">'+(tl||`<div class="tl-empty">暂无${s.header}</div>`)+"</div></div>";
      }
    }else if(s.header==="关联文档"){
      html+='<div class="sec-body">'+renderDocumentLinks(s.lines)+"</div></div>";
    }else{
      html+='<div class="sec-body">'+mdBlock(s.lines)+"</div></div>";
    }
  }
  return html||'<div class="d-empty">（无正文）</div>';
}
function taskSpan(lines,status){
  // 任务周期：进行中 = start→现在；完成/归档 = start→最后一条 done
  let st=null,en=null;
  for(const raw of lines){
    const m=raw.match(/^-\s+(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}(?::\d{2})?)?)\s+(.*)$/);
    if(!m)continue;
    let rest=m[2],bm;
    if(bm=rest.match(/^\[[^\]]+\]\s+(.*)$/))rest=bm[1];
    if(bm=rest.match(/^[A-Za-z][\w-]*:\s+(.*)$/))rest=bm[1];
    if(!st&&(/^start\b/.test(rest)||/^move\b[\s\S]*→\s*doing\b/.test(rest)||/→\s*doing\s*$/.test(rest)))st=m[1];
    if(/^done\b/.test(rest)||/→\s*done\s*$/.test(rest))en=m[1];
  }
  if(!st)return "";
  const parse=s=>new Date(s.length>10?s.replace(" ","T"):s+"T00:00");
  // tooltip 标注真实起止时间点，跨夜的墙钟时长一看便知
  let endMs,tip;
  if(status==="doing"){endMs=Date.now();tip=st+" → 至今";}
  else if((status==="done"||status==="archived")&&en){endMs=parse(en).getTime();tip=st+" → "+en;}
  else return "";
  const mins=Math.max(0,Math.round((endMs-parse(st).getTime())/60000));
  // 零值分量省略（12小时0分钟→12小时）；不足 1 分钟：进行中显示「刚刚」，已完成按 1 分钟
  let dur;
  if(mins>=1440){const h=Math.floor(mins%1440/60);dur=Math.floor(mins/1440)+"天"+(h?h+"小时":"");}
  else if(mins>=60){const mm=mins%60;dur=Math.floor(mins/60)+"小时"+(mm?mm+"分钟":"");}
  else if(mins>=1)dur=mins+"分钟";
  else dur=status==="doing"?"刚刚":"1分钟";
  return `<span class="dur" title="${tip}"><span class="dur-icon">⏱</span><span class="dur-text">${dur}</span></span>`;
}
function rawSection(md,h){
  // 与后端 get_section 同义：取 ## h 段落的原始文本（不含标题行）
  const lines=(md||"").replace(/\r/g,"").split("\n");
  let out=null;
  for(const ln of lines){
    const m=ln.match(/^##\s+(.*)/);
    if(m&&KNOWN_SECS.includes(m[1].trim())){if(out!==null)break;if(m[1].trim()===h)out=[];continue;}
    if(out!==null)out.push(ln);
  }
  return out?out.join("\n").replace(/^\n+|\n+$/g,""):"";
}
// withLines=true（仅全屏弹层预览用）：给每个顶层块标 data-line="源码行号"，
// 供点击预览跳转回 textarea 对应行；详情页正文渲染不传，不产生这层属性。
const MERMAID_SRC="/vendor/mermaid-11.16.0.min.js";
let MERMAID_READY=false,MERMAID_LOAD=null,MERMAID_SEQ=0;
function initMermaid(){
  if(MERMAID_READY)return true;
  if(typeof mermaid==="undefined")return false;
  mermaid.initialize({startOnLoad:false,securityLevel:"strict",suppressErrorRendering:true});
  MERMAID_READY=true;return true;
}
async function ensureMermaid(){
  if(initMermaid())return true;
  if(!MERMAID_LOAD){
    MERMAID_LOAD=new Promise(resolve=>{
      const script=document.createElement("script");
      script.src=MERMAID_SRC;script.async=true;
      script.onload=()=>resolve(initMermaid());
      script.onerror=()=>{script.remove();resolve(false);};
      document.head.appendChild(script);
    }).then(ok=>{if(!ok)MERMAID_LOAD=null;return ok;});
  }
  return MERMAID_LOAD;
}
function mermaidError(box,message){
  box.dataset.state="error";
  const old=box.querySelector(".md-mermaid-error");if(old)old.remove();
  const err=document.createElement("div");err.className="md-mermaid-error";
  err.textContent="Mermaid 渲染失败："+(message||"语法错误");
  box.insertBefore(err,box.firstChild);
}
let DIAGRAM_VIEW=null,IMAGE_TRIGGER=null,IMAGE_GALLERY=[],IMAGE_INDEX=0,IMAGE_ZOOM=1,IMAGE_FIT=null;
function imagePreviewTitle(image){
  if(image.alt)return image.alt;
  const src=image.getAttribute("src")||"";
  let name=src.split("/").pop()||"图片预览";
  try{name=decodeURIComponent(name.split("?")[0]);}catch(_){}
  return name||"图片预览";
}
function imagePreviewItems(trigger){
  const scope=trigger.closest(".idea-images,.doc-content,.d-md,.doc-side-subgroup")||trigger.parentElement;
  return Array.from(scope.querySelectorAll("a.md-imga")).map(link=>{
    const image=link.querySelector("img"),src=image&&(image.currentSrc||image.getAttribute("src"))||link.href||"";
    return src?{src,alt:image&&image.alt||"图片预览",trigger:link}:null;
  }).filter(Boolean);
}
function imageZoomControls(){
  const overlay=document.getElementById("imageOverlay");
  overlay.querySelector(".image-zoom-value").textContent=Math.round(IMAGE_ZOOM*100)+"%";
  overlay.querySelectorAll("[data-image-zoom]").forEach(button=>{
    button.disabled=!IMAGE_FIT||(button.dataset.imageZoom==="out"&&IMAGE_ZOOM<=.5);
  });
  const size=overlay.querySelector("[data-image-size]"),preview=overlay.querySelector(".image-preview");
  size.disabled=!IMAGE_FIT;
  size.textContent=IMAGE_FIT&&Math.abs(IMAGE_FIT.w*IMAGE_ZOOM-preview.naturalWidth)<.01?"适应窗口":"原始尺寸";
}
function imagePreviewFit(){
  const overlay=document.getElementById("imageOverlay"),preview=overlay.querySelector(".image-preview");
  if(!preview.naturalWidth||!preview.naturalHeight)return;
  const scroll=overlay.querySelector(".image-scroll"),stage=overlay.querySelector(".image-zoom-stage");
  const style=getComputedStyle(stage);
  const padX=parseFloat(style.paddingLeft)+parseFloat(style.paddingRight);
  const padY=parseFloat(style.paddingTop)+parseFloat(style.paddingBottom);
  const scale=Math.min(1,Math.max(1,scroll.clientWidth-padX)/preview.naturalWidth,
    Math.max(1,scroll.clientHeight-padY)/preview.naturalHeight);
  IMAGE_FIT={w:preview.naturalWidth*scale,h:preview.naturalHeight*scale,padX,padY};
  IMAGE_ZOOM=1;imagePreviewTransform();scroll.scrollLeft=0;scroll.scrollTop=0;
}
function imagePreviewTransform(){
  const overlay=document.getElementById("imageOverlay"),preview=overlay.querySelector(".image-preview");
  const scroll=overlay.querySelector(".image-scroll"),stage=overlay.querySelector(".image-zoom-stage");
  if(!IMAGE_FIT){imageZoomControls();return;}
  const width=IMAGE_FIT.w*IMAGE_ZOOM,height=IMAGE_FIT.h*IMAGE_ZOOM;
  preview.style.width=width+"px";preview.style.height=height+"px";
  stage.style.width=Math.max(scroll.clientWidth,width+IMAGE_FIT.padX)+"px";
  stage.style.height=Math.max(scroll.clientHeight,height+IMAGE_FIT.padY)+"px";
  imageZoomControls();
}
function imagePreviewZoom(delta){
  imagePreviewSetZoom(IMAGE_ZOOM+delta);
}
function imagePreviewSize(){
  if(!IMAGE_FIT)return;
  const preview=document.getElementById("imageOverlay").querySelector(".image-preview");
  if(Math.abs(IMAGE_FIT.w*IMAGE_ZOOM-preview.naturalWidth)<.01)imagePreviewFit();
  else imagePreviewSetZoom(preview.naturalWidth/IMAGE_FIT.w);
}
function imagePreviewSetZoom(zoom){
  if(!IMAGE_TRIGGER||!IMAGE_FIT)return;
  const next=Math.max(.5,zoom);if(!Number.isFinite(next)||next===IMAGE_ZOOM)return;
  const overlay=document.getElementById("imageOverlay"),scroll=overlay.querySelector(".image-scroll");
  const preview=overlay.querySelector(".image-preview"),oldWidth=preview.offsetWidth||1,oldHeight=preview.offsetHeight||1;
  const anchorX=(scroll.scrollLeft+scroll.clientWidth/2-preview.offsetLeft)/oldWidth;
  const anchorY=(scroll.scrollTop+scroll.clientHeight/2-preview.offsetTop)/oldHeight;
  IMAGE_ZOOM=next;imagePreviewTransform();
  scroll.scrollLeft=preview.offsetLeft+anchorX*preview.offsetWidth-scroll.clientWidth/2;
  scroll.scrollTop=preview.offsetTop+anchorY*preview.offsetHeight-scroll.clientHeight/2;
}
function renderImagePreview(){
  const overlay=document.getElementById("imageOverlay");
  const item=IMAGE_GALLERY[IMAGE_INDEX];if(!item)return;
  const titleImage={alt:item.alt||"",getAttribute:name=>name==="src"?item.src:""};
  overlay.querySelector(".image-title").textContent=imagePreviewTitle(titleImage);
  const preview=overlay.querySelector(".image-preview");
  IMAGE_ZOOM=1;IMAGE_FIT=null;preview.style.width="";preview.style.height="";
  preview.onload=()=>imagePreviewFit();preview.src=item.src;preview.alt=item.alt||"图片预览";
  imageZoomControls();if(preview.complete&&preview.naturalWidth)requestAnimationFrame(imagePreviewFit);
  const count=IMAGE_GALLERY.length,counter=overlay.querySelector(".image-counter");
  counter.textContent=count>1?`${IMAGE_INDEX+1} / ${count}`:"";
  overlay.querySelectorAll("[data-image-step]").forEach(button=>{
    const step=Number(button.dataset.imageStep);button.hidden=count<2;
    button.disabled=step<0?IMAGE_INDEX===0:IMAGE_INDEX===count-1;
  });
}
function openImagePreview(trigger,gallery,index){
  const image=trigger&&trigger.querySelector("img");if(!image)return;
  const items=gallery&&gallery.length?gallery:imagePreviewItems(trigger);if(!items.length)return;
  const fallback=items.findIndex(item=>item.trigger===trigger);
  IMAGE_TRIGGER=trigger;IMAGE_GALLERY=items;IMAGE_INDEX=Math.max(0,Math.min(items.length-1,Number.isFinite(index)?index:(fallback<0?0:fallback)));
  const overlay=document.getElementById("imageOverlay");overlay.classList.add("show");renderImagePreview();
  overlay.querySelector("[data-image-close]").focus();
}
function imagePreviewStep(step){
  if(!IMAGE_TRIGGER||!IMAGE_GALLERY.length)return;
  const next=Math.max(0,Math.min(IMAGE_GALLERY.length-1,IMAGE_INDEX+step));
  if(next===IMAGE_INDEX)return;IMAGE_INDEX=next;renderImagePreview();
}
function closeImagePreview(){
  const overlay=document.getElementById("imageOverlay");if(!overlay.classList.contains("show"))return;
  overlay.classList.remove("show");overlay.querySelector(".image-preview").removeAttribute("src");
  const stage=overlay.querySelector(".image-zoom-stage");stage.style.width="";stage.style.height="";
  const trigger=IMAGE_TRIGGER;IMAGE_TRIGGER=null;IMAGE_GALLERY=[];IMAGE_INDEX=0;IMAGE_ZOOM=1;IMAGE_FIT=null;
  if(trigger&&trigger.isConnected)trigger.focus();
}
function mermaidView(svg){
  const vb=svg.viewBox&&svg.viewBox.baseVal;
  const source={x:vb&&vb.x||0,y:vb&&vb.y||0,
    w:vb&&vb.width||svg.getBoundingClientRect().width||1,
    h:vb&&vb.height||svg.getBoundingClientRect().height||1};
  return {svg,base:{x:source.x,y:source.y,w:source.w,h:source.h},
    x:source.x,y:source.y,zoom:1,pointer:null,lastX:0,lastY:0,dragged:false};
}
function diagramTransform(){
  if(!DIAGRAM_VIEW)return;
  const {svg,stage,viewport,fitWidth,fitHeight,zoom}=DIAGRAM_VIEW;
  svg.style.width=Math.max(1,fitWidth*zoom)+"px";
  svg.style.height=Math.max(1,fitHeight*zoom)+"px";
  const maxX=Math.max(0,(fitWidth*zoom+48-viewport.clientWidth)/2);
  const maxY=Math.max(0,(fitHeight*zoom+48-viewport.clientHeight)/2);
  DIAGRAM_VIEW.x=Math.max(-maxX,Math.min(maxX,DIAGRAM_VIEW.x));
  DIAGRAM_VIEW.y=Math.max(-maxY,Math.min(maxY,DIAGRAM_VIEW.y));
  stage.style.transform=`translate(${DIAGRAM_VIEW.x}px,${DIAGRAM_VIEW.y}px)`;
  document.querySelector(".diagram-zoom-value").textContent=Math.round(zoom*100)+"%";
}
function diagramFit(){
  if(!DIAGRAM_VIEW)return;
  const {svg,viewport,base}=DIAGRAM_VIEW;
  const sourceWidth=base.w,sourceHeight=base.h;
  const availableWidth=Math.max(240,viewport.clientWidth-96);
  const availableHeight=Math.max(180,viewport.clientHeight-96);
  const ratio=sourceWidth/sourceHeight;
  const width=Math.min(availableWidth,availableHeight*ratio);
  DIAGRAM_VIEW.fitWidth=Math.max(1,width);DIAGRAM_VIEW.fitHeight=Math.max(1,width/ratio);
  DIAGRAM_VIEW.zoom=1;DIAGRAM_VIEW.x=0;DIAGRAM_VIEW.y=0;
  svg.setAttribute("viewBox",`${base.x} ${base.y} ${base.w} ${base.h}`);
  diagramTransform();
}
function diagramZoom(delta,clientX,clientY){
  if(!DIAGRAM_VIEW)return;
  const oldZoom=DIAGRAM_VIEW.zoom;
  DIAGRAM_VIEW.zoom=Math.max(.5,Math.min(4,oldZoom+delta));
  const ratio=DIAGRAM_VIEW.zoom/oldZoom;
  if(clientX===undefined){
    DIAGRAM_VIEW.x*=ratio;DIAGRAM_VIEW.y*=ratio;
  }else{
    const rect=DIAGRAM_VIEW.viewport.getBoundingClientRect();
    const anchorX=clientX-(rect.left+rect.width/2),anchorY=clientY-(rect.top+rect.height/2);
    DIAGRAM_VIEW.x=anchorX-(anchorX-DIAGRAM_VIEW.x)*ratio;
    DIAGRAM_VIEW.y=anchorY-(anchorY-DIAGRAM_VIEW.y)*ratio;
  }
  diagramTransform();
}
function openMermaidPreview(trigger){
  if(DIAGRAM_VIEW)return;
  const svg=trigger.querySelector("svg");if(!svg)return;
  const overlay=document.getElementById("diagramOverlay");
  const viewport=overlay.querySelector(".diagram-viewport");
  const stage=overlay.querySelector(".diagram-zoom-stage");
  const view=mermaidView(svg);
  Object.assign(view,{trigger,parent:svg.parentNode,next:svg.nextSibling,
    style:svg.getAttribute("style"),viewBox:svg.getAttribute("viewBox"),viewport,stage});
  DIAGRAM_VIEW=view;
  stage.appendChild(svg);overlay.classList.add("show");
  diagramFit();overlay.querySelector("[data-diagram-close]").focus();
}
function closeMermaidPreview(){
  if(!DIAGRAM_VIEW)return;
  const {svg,trigger,parent,next,style,viewBox}=DIAGRAM_VIEW;
  if(style===null)svg.removeAttribute("style");else svg.setAttribute("style",style);
  if(viewBox===null)svg.removeAttribute("viewBox");else svg.setAttribute("viewBox",viewBox);
  if(next&&next.parentNode===parent)parent.insertBefore(svg,next);else parent.appendChild(svg);
  document.getElementById("diagramOverlay").classList.remove("show");
  document.querySelector(".diagram-viewport").classList.remove("dragging");
  DIAGRAM_VIEW.stage.style.transform="";
  DIAGRAM_VIEW=null;trigger.focus();
}
function mermaidTextTarget(target){
  return !!(target&&typeof target.closest==="function"&&target.closest("text,tspan,foreignObject"));
}
function mermaidHasTextSelection(){
  const selection=window.getSelection?window.getSelection():null;
  return !!(selection&&!selection.isCollapsed);
}
function enableMermaidPreview(box,stage){
  if(!box.closest(".doc-content"))return;
  const svg=stage.querySelector("svg"),view=mermaidView(svg);
  box.style.setProperty("--md-mermaid-width",(view.base.w+2)+"px");
  box.dataset.interactive="true";
  stage.dataset.expandable="true";stage.tabIndex=0;stage.setAttribute("role","button");
  stage.setAttribute("aria-label","全屏预览 Mermaid 图示");stage.title="点击进入全屏预览";
  stage.addEventListener("click",()=>{if(!mermaidHasTextSelection())openMermaidPreview(stage);});
  stage.addEventListener("keydown",event=>{
    if(event.key!=="Enter"&&event.key!==" ")return;
    event.preventDefault();openMermaidPreview(stage);
  });
}
// 阅读页的宽表格里常有超长单元格（如 skill description），整列铺开会把行高撑到满屏。
// 统一收起到固定行数，只给真正溢出的单元格加「展开」按钮。
function markWidestDocTableColumn(table){
  if(table.classList.contains("md-table-configured"))return;
  const rows=[...table.rows];
  if(rows.length<2)return;
  const total=[];
  rows.forEach(tr=>[...tr.cells].forEach((c,i)=>{total[i]=(total[i]||0)+c.textContent.length;}));
  if(total.length<3)return;
  const max=Math.max(...total),sum=total.reduce((a,b)=>a+b,0);
  // 只在确实有一列压倒性最长时才干预，避免均匀表格被强行拉宽某列
  if(max<sum*0.3)return;
  const col=total.indexOf(max);
  rows.forEach(tr=>{if(tr.cells[col])tr.cells[col].classList.add("md-col-wide");});
  // 平均内容很短的列是标签而非正文，断词只会把它们压成竖排
  total.forEach((n,i)=>{
    if(i===col||n/rows.length>12)return;
    rows.forEach(tr=>{if(tr.cells[i])tr.cells[i].classList.add("md-col-tight");});
  });
}

function clampDocTableCells(root){
  root.querySelectorAll("table.md-table").forEach(markWidestDocTableColumn);
  root.querySelectorAll("table.md-table td").forEach(td=>{
    if(td.querySelector(":scope > .md-td-body"))return;
    const body=document.createElement("div");
    body.className="md-td-body";
    while(td.firstChild)body.appendChild(td.firstChild);
    td.appendChild(body);
    if(body.scrollHeight-body.clientHeight<=2){td.classList.add("md-td-open");return;}
    const more=document.createElement("button");
    more.type="button";more.className="md-td-more";more.textContent="展开";
    more.onclick=e=>{
      e.stopPropagation();
      more.textContent=td.classList.toggle("md-td-open")?"收起":"展开";
    };
    td.appendChild(more);
  });
}

async function renderMermaidIn(root){
  const boxes=(root||document).querySelectorAll('.md-mermaid[data-state="pending"]');
  if(!boxes.length)return;
  boxes.forEach(box=>box.dataset.state="loading");
  if(!await ensureMermaid()){
    boxes.forEach(box=>mermaidError(box,"渲染组件未加载，已保留源码"));return;
  }
  for(const box of boxes){
    box.dataset.state="rendering";
    const pre=box.querySelector("pre"),code=pre&&pre.querySelector("code");
    const source=code?code.textContent:"";
    const stage=document.createElement("div");stage.className="md-mermaid-stage";
    const loading=document.createElement("div");loading.className="md-mermaid-loading";
    loading.textContent="正在渲染 Mermaid…";stage.appendChild(loading);box.insertBefore(stage,pre);
    try{
      const out=await mermaid.render("pins-mermaid-"+(++MERMAID_SEQ),source);
      if(!box.isConnected)continue;
      stage.innerHTML=out.svg;pre.hidden=true;box.dataset.state="done";
      if(out.bindFunctions)out.bindFunctions(stage);
      enableMermaidPreview(box,stage);
    }catch(err){
      stage.remove();pre.hidden=false;
      mermaidError(box,(err&&err.message?err.message:String(err)).split("\n")[0]);
    }
  }
}
const MERMAID_OBSERVER=new MutationObserver(changes=>{
  if(changes.some(c=>Array.from(c.addedNodes).some(n=>n.nodeType===1&&
      (n.matches?.(".md-mermaid")||n.querySelector?.(".md-mermaid")))))renderMermaidIn(document);
});
MERMAID_OBSERVER.observe(document.body,{childList:true,subtree:true});

function mdBlock(lines,withLines){
  // stack 是打开中的列表标签栈，索引即嵌套层级（每 2 空格缩进一层）；
  // fence/quote 是收集中的代码围栏/引用块行缓冲，nul 表示当前不在块内
  let html="",stack=[],fence=null,fenceLang="",quote=null,fenceStart=0,quoteStart=0;
  const headingShift=arguments.length>2?arguments[2]:3;
  let tableThrough=-1;
  const close=n=>{while(stack.length>(n||0))html+="</"+stack.pop().tag+">";};
  const attr=i=>withLines?` data-line="${i}"`:"";
  // GFM 表格：只把“表头行 + 下一行全是至少 3 个连字符的分隔单元格”认作表格，
  // 避免正文里偶然出现一根竖线就误判。反斜线转义和行内代码里的 `|` 不切列。
  const tableCells=raw=>{
    const s=raw.trim();if(!s.includes("|"))return null;
    let cells=[],buf="",code=false,pipes=0,lastSep=false;
    for(let i=0;i<s.length;i++){
      const ch=s[i];
      if(ch==="\\"&&s[i+1]==="|"){buf+="|";i++;lastSep=false;continue;}
      if(ch==="`"){code=!code;buf+=ch;lastSep=false;continue;}
      if(ch==="|"&&!code){cells.push(buf.trim());buf="";pipes++;lastSep=true;continue;}
      buf+=ch;lastSep=false;
    }
    cells.push(buf.trim());
    if(s.startsWith("|"))cells.shift();
    if(lastSep)cells.pop();
    return pipes?cells:null;
  };
  const tableAlign=raw=>{
    const cells=tableCells(raw);if(!cells||!cells.length)return null;
    const aligns=[];
    for(const cell of cells){
      if(!/^:?-{3,}:?$/.test(cell))return null;
      aligns.push(cell.startsWith(":")&&cell.endsWith(":")?"center":(cell.endsWith(":")?"right":""));
    }
    return aligns;
  };
  // 显式标记仅作用于紧随其后的表格；不接受任意 HTML/CSS，也不自动合并普通表格。
  const tableLayout=raw=>{
    const m=(raw||"").trim().match(/^<!-- pins-table: merge=([1-9]\d*(?:,[1-9]\d*)*); widths=([1-9]\d*(?:,[1-9]\d*)*) -->$/);
    if(!m)return null;
    const merge=[...new Set(m[1].split(",").map(Number))],widths=m[2].split(",").map(Number);
    if(widths.reduce((a,b)=>a+b,0)!==100||merge.some(c=>c>widths.length))return null;
    return {merge,widths};
  };
  const tableCell=(tag,text,align)=>{
    const cls=align?` class="md-ta-${align}"`:"";
    return `<${tag}${cls}>${mdLink(text||"")}</${tag}>`;
  };
  // 代码围栏先按语言切成安全 token，再为 token 包一层 span。所有原文最终都经过 esc，
  // 因而语法着色不会扩大 Markdown 阅读器的 HTML 注入面。
  const codeTok=(kind,value)=>`<span class="md-tok-${kind}">${esc(value)}</span>`;
  const codeLang=lang=>({sh:"bash",shell:"bash",zsh:"bash",py:"python",js:"javascript",ts:"typescript",
    yml:"yaml",conf:"properties",ini:"properties",toml:"properties"}[lang]||lang||"");
  const codeKeywords={
    bash:"if then else elif fi for while until do done case esac function in select time coproc",
    python:"and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield",
    javascript:"async await break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof let new return static super switch this throw try typeof var void while with yield",
    typescript:"abstract any as asserts async await bigint boolean break case catch class const constructor continue debugger declare default delete do else enum export extends false finally for from function get if implements import in infer instanceof interface is keyof let module namespace never new null number object of package private protected public readonly require return set static string super switch symbol this throw true try type typeof undefined unique unknown var void while with yield",
    go:"break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var",
    rust:"as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while",
    java:"abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while",
  };
  const scanCodeLine=(line,lang)=>{
    let out="",i=0;const words=new Set((codeKeywords[lang]||"").split(" ").filter(Boolean));
    const hashComment=lang==="bash"||lang==="python"||lang==="yaml";
    const slashComment=["javascript","typescript","go","rust","java"].includes(lang);
    while(i<line.length){
      const rest=line.slice(i),ch=line[i];
      if(hashComment&&ch==="#"&&(i===0||/\s/.test(line[i-1])))return out+codeTok("comment",rest);
      if(slashComment&&rest.startsWith("//"))return out+codeTok("comment",rest);
      if(slashComment&&rest.startsWith("/*")){
        const end=line.indexOf("*/",i+2),next=end<0?line.length:end+2;
        out+=codeTok("comment",line.slice(i,next));i=next;continue;
      }
      if(ch==='"'||ch==="'"||ch==="`"){
        let j=i+1;while(j<line.length){if(line[j]==="\\"){j+=2;continue;}if(line[j]===ch){j++;break;}j++;}
        const kind=lang==="json"&&ch==='"'&&/^\s*:/.test(line.slice(j))?"key":"string";
        out+=codeTok(kind,line.slice(i,j));i=j;continue;
      }
      if(ch==="$"&&lang==="bash"){
        const match=rest.match(/^\$(?:\{[A-Za-z_][A-Za-z0-9_]*\}|[A-Za-z_][A-Za-z0-9_]*|[?#@*!$0-9-])/);
        if(match){out+=codeTok("variable",match[0]);i+=match[0].length;continue;}
      }
      const number=rest.match(/^(?:0x[\da-f]+|\d+(?:\.\d+)?)/i);
      if(number&&(i===0||!/[\w]/.test(line[i-1]))){out+=codeTok("number",number[0]);i+=number[0].length;continue;}
      const word=rest.match(/^[A-Za-z_][A-Za-z0-9_]*/);
      if(word){const value=word[0];out+=words.has(value)?codeTok("keyword",value):
        (/^(true|false|null|none)$/i.test(value)?codeTok("literal",value):esc(value));i+=value.length;continue;}
      out+=esc(ch);i++;
    }
    return out;
  };
  const highlightProperties=code=>code.split("\n").map(line=>{
    if(/^\s*[#!]/.test(line))return codeTok("comment",line);
    const match=line.match(/^(\s*)([^:=\s][^:=]*?)(\s*)([:=])(\s*)(.*)$/);
    if(!match)return scanCodeLine(line,"bash");
    return esc(match[1])+codeTok("key",match[2])+esc(match[3])+codeTok("punctuation",match[4])+
      esc(match[5])+codeTok("value",match[6]);
  }).join("\n");
  const highlightMarkdown=code=>{
    const lines=code.split("\n");
    const frontEnd=lines[0]==="---"?lines.findIndex((line,i)=>i>0&&/^(---|\.\.\.)$/.test(line)):-1;
    return lines.map((line,index)=>{
      if(frontEnd>0&&index<=frontEnd){
        if(index===0||index===frontEnd)return codeTok("punctuation",line);
        const field=line.match(/^(\s*)([A-Za-z_][\w-]*)(\s*:)(.*)$/);
        if(field)return esc(field[1])+codeTok("key",field[2])+codeTok("punctuation",field[3])+codeTok("value",field[4]);
        return scanCodeLine(line,"yaml");
      }
      let out="",i=0;
      const prefix=line.match(/^(\s*)(#{1,6}|>|[-*+] |\d+[.)] )/);
      if(prefix){out+=esc(prefix[1])+codeTok("punctuation",prefix[2]);i=prefix[0].length;}
      while(i<line.length){
        const rest=line.slice(i),link=rest.match(/^(!?\[)([^\]]+)(\]\()([^)]*)(\))/);
        if(link){out+=codeTok("punctuation",link[1])+codeTok("key",link[2])+
          codeTok("punctuation",link[3])+codeTok("string",link[4])+codeTok("punctuation",link[5]);
          i+=link[0].length;continue;}
        const inline=rest.match(/^(`+)([^`]+)(`+)/);
        if(inline){out+=codeTok("punctuation",inline[1])+codeTok("value",inline[2])+
          codeTok("punctuation",inline[3]);i+=inline[0].length;continue;}
        out+=esc(line[i]);i++;
      }
      return out;
    }).join("\n");
  };
  // 无高亮语言的围栏（text/纯文本）里，注释性内容仍按注释着色：`#` 起头的说明行，
  // 以及 ASCII/Unicode 结构图的引线与它引出的标签——它们解释正文，不是正文本身。
  // `└─ ` 只认单个横线加空格，避免把目录树的 `└── name` 当成标签引线。
  const ANNOTATION_LINE=/^[\s│|]*└─(?!─)\s/;
  const ANNOTATION_ONLY=/^[\s│┃|└┘┌┐├┤┬┴┼─]+$/;
  const highlightPlain=code=>{
    const lines=code.split("\n");
    // 纯引线行（只有 box-drawing）只有在这段确实是标注图时才算注释：标注图必然带
    // `└─ 标签` 行，而 ASCII 流程图的框线同样是纯 box-drawing，那是图形本体不是注释。
    const annotated=lines.some(line=>ANNOTATION_LINE.test(line));
    return lines.map(line=>
      (/^\s*#/.test(line)||ANNOTATION_LINE.test(line)||
       (annotated&&line.trim()&&ANNOTATION_ONLY.test(line)))
        ?codeTok("comment",line):esc(line)).join("\n");
  };
  const highlightCode=(code,lang)=>{
    lang=codeLang(lang);
    if(lang==="properties")return highlightProperties(code);
    if(lang==="markdown")return highlightMarkdown(code);
    if(["bash","python","javascript","typescript","go","rust","java","yaml","json"].includes(lang))
      return code.split("\n").map(line=>scanCodeLine(line,lang)).join("\n");
    return highlightPlain(code);
  };
  const flushFence=()=>{
    const source=fence.join("\n"),lang=codeLang(fenceLang);
    const langClass=/^[a-z0-9_+-]+$/.test(lang)?` class="language-${lang}"`:"";
    const code=`<pre class="md-pre"><code${langClass}>${fenceLang==="mermaid"?esc(source):highlightCode(source,lang)}</code></pre>`;
    html+=fenceLang==="mermaid"
      ?`<div class="md-mermaid" data-state="pending"${attr(fenceStart)}>${code}</div>`
      :code.replace("<pre",`<pre${attr(fenceStart)}`);
    fence=null;fenceLang="";
  };
  // 引用块递归使用同一块级解析器，因此引用内的代码围栏、列表、标题和表格都按
  // Markdown 语义渲染，不再把 ```properties 一类围栏当作普通文字展示。
  const flushQuote=()=>{
    const rendered=mdBlock(quote,false,headingShift);
    const trailing=rendered&&quote.length&&quote[quote.length-1]===""?"<br>&#8203;":"";
    html+=`<blockquote class="md-quote"${attr(quoteStart)}>${rendered||"&#8203;"}${trailing}</blockquote>`;quote=null;
  };
  lines.forEach((raw,idx)=>{
    if(idx<=tableThrough)return;
    if(fence!==null){  // 围栏内所有行按字面收集，``` 才收口
      if(/^```/.test(raw.trim()))flushFence();else fence.push(raw);
      return;}
    const line=raw.replace(/\s+$/,"");let m;
    if(m=raw.match(/^ {0,3}>(?:[ \t]?(.*))$/)){  // CommonMark：裸 `>`、`>text`、`> text` 都是引用
      if(quote===null){close();quote=[];quoteStart=idx;}
      quote.push((m[1]||"").replace(/\s+$/,""));return;}
    if(quote!==null)flushQuote();
    if(/^```/.test(line.trim())){close();fence=[];fenceStart=idx;
      const fm=line.trim().match(/^```([^\s`]*)/);fenceLang=(fm&&fm[1]||"").toLowerCase();return;}
    // 空行按行渲染成一枚空行占位：本渲染器本来就是一行一块（每行各成 <p>、
    // 不做软换行合并），空行若只负责收口列表、自己不产出任何节点，编辑区里明明打了
    // 几个空行，阅读态却一个都看不到——用户按「换行丢了」报的就是这个。开头的空行
    // 不占位（还没有内容可隔开），结尾的在函数末尾统一剥掉；高度由容器 CSS 决定，
    // 文档阅读页保持 Markdown 的折叠语义（.doc-content 隐藏它）。
    if(!line){close();if(html)html+=`<p class="md-blank"${attr(idx)}></p>`;return;}
    if(m=line.match(/^ {0,3}(#{1,6})\s+(.*)/)){  // CommonMark：标题前最多 3 个空格；整体降 2 级（#→h4）
      close();const lv=Math.min(m[1].length+headingShift,6);
      html+=`<h${lv} class="md-h"${attr(idx)}>${mdLink(m[2])}</h${lv}>`;return;}
    if(/^(-{3,}|\*{3,})$/.test(line)){close();html+=`<hr class="md-hr"${attr(idx)}>`;return;}
    const layoutMarker=tableLayout(line);
    if(layoutMarker&&idx+2<lines.length){
      const nextHeader=tableCells(lines[idx+1]),nextAlign=tableAlign(lines[idx+2]);
      if(nextHeader&&nextAlign&&nextHeader.length===layoutMarker.widths.length&&nextAlign.length===nextHeader.length){close();return;}
    }
    const header=tableCells(line),aligns=idx+1<lines.length?tableAlign(lines[idx+1]):null;
    if(header&&aligns&&header.length===aligns.length){
      close();const rows=[];let end=idx+1;
      for(let j=idx+2;j<lines.length;j++){
        const row=tableCells(lines[j]);if(!row)break;
        rows.push(row);end=j;
      }
      const candidate=tableLayout(lines[idx-1]);
      const layout=candidate&&candidate.widths.length===header.length?candidate:null;
      const spans=rows.map(()=>aligns.map(()=>1));
      if(layout)for(const column of layout.merge){
        const col=column-1;
        for(let start=0;start<rows.length;){
          let end=start+1;const value=rows[start][col]||"";
          while(value&&end<rows.length&&(rows[end][col]||"")===value)end++;
          spans[start][col]=end-start;
          for(let row=start+1;row<end;row++)spans[row][col]=0;
          start=end;
        }
      }
      const rowHtml=(tag,row,index)=>aligns.map((align,col)=>{
        const span=tag==="td"?spans[index][col]:1;
        if(!span)return "";
        const cell=tableCell(tag,row[col]||"",align);
        return span>1?cell.replace("<td",`<td rowspan="${span}"`):cell;
      }).join("");
      const cls=layout?" md-table-configured":"";
      const cols=layout?`<colgroup>${layout.widths.map(w=>`<col style="width:${w}%">`).join("")}</colgroup>`:"";
      html+=`<div class="md-table-wrap${cls}"${attr(idx)}><table class="md-table${cls}">${cols}<thead><tr>${rowHtml("th",header)}</tr></thead>`+
        `<tbody>${rows.map((row,index)=>`<tr>${rowHtml("td",row,index)}</tr>`).join("")}</tbody></table></div>`;
      tableThrough=end;return;
    }
    // 三种列表项统一走嵌套栈：checkbox / 无序 / 有序（1. 或 1、）
    let li=null;
    if(m=line.match(/^(\s*)-\s+\[(.)\]\s+(.*)/))li={ind:m[1],tag:"ul",cls:"chk",chk:m[2],txt:m[3]};
    else if(m=line.match(/^(\s*)[-*+]\s+(.*)/))li={ind:m[1],tag:"ul",cls:"ul",txt:m[2]};
    else if(m=line.match(/^(\s*)(\d+)(?:\.(?:\s+|$)|、\s*)(.*)/))li={ind:m[1],tag:"ol",cls:"ol",num:+m[2],txt:m[3]};  // 空标题允许行尾停在 1.；有正文时仍要求空格，防误伤 3.14
    if(li){
      const lv=Math.min(Math.floor(li.ind.length/2),3);
      close(lv+1);
      while(stack.length<lv){html+="<ul>";stack.push({tag:"ul",cls:"ul"});}  // 越级缩进补中间层
      const top=stack[stack.length-1];
      if(top&&stack.length===lv+1&&(top.tag!==li.tag||top.cls!==li.cls))html+="</"+stack.pop().tag+">";
      if(stack.length<lv+1){
        html+=li.cls==="chk"?'<ul class="chk">':(li.tag==="ol"&&li.num!==1?`<ol start="${li.num}">`:"<"+li.tag+">");
        stack.push({tag:li.tag,cls:li.cls});}
      if(li.cls==="chk"){
        const c=li.chk,done=c==="x",wip=c===">";
        const icon=done?STATUS_ICON.done:(wip?STATUS_ICON.doing:STATUS_ICON.backlog);
        html+=`<li class="${done?'done':(wip?'wip':'')}"${attr(idx)}><span class="box">${icon}</span><span>${mdLink(li.txt)}</span></li>`;
      }else html+=`<li${attr(idx)}>${mdLink(li.txt)}</li>`;
      return;}
    close();html+=`<p${attr(idx)}>${mdLink(line)}</p>`;
  });
  if(fence!==null)flushFence();  // 未闭合围栏兜底：照常输出，不吞内容
  if(quote!==null)flushQuote();
  close();
  return html.replace(/(?:<p class="md-blank"(?: data-line="\d+")?><\/p>)+$/,"");
}
function validDocumentSource(src){
  return /^\/conflict\/p-[a-z0-9]{4}(?:\/[A-Za-z0-9_-]+)?$/.test(src)||/^\/diff\/p-[a-z0-9]{4}(?:\/[A-Za-z0-9_-]+(?:\/[0-9a-f]{40,64}\.\.[0-9a-f]{40,64})?)?$/.test(src)||
    /^\/assets\/doc-[^/?#]+$/.test(src)||
    /^\/repo\/p-[0-9a-z]{4}\/(?!\.)[^?#]+$/i.test(src)||
    /^\/local\/[A-Za-z0-9_-]+\/.+$/.test(src);
}
// 阅读器 URL 里的资源 path：/view 之后的整段。
function readerResource(pathname){
  // 日志阅读器没有 /view 前缀：它读的是 ~/.pins/.logs 下的白名单文件，
  // 不是任务产物，也没有「原文」路由可跳。
  if((pathname||"").startsWith("/log/"))return pathname+(location.hash||"");
  if(!(pathname||"").startsWith("/view/"))return "";
  const src=pathname.slice(5);
  return validDocumentSource(src)?src:"";
}
// 「查看原文」要的就是纯文本：raw=1 让服务端跳过「顶层导航送回阅读器」这条改道
// （见 pins.py reader_redirect_target），否则点它只会弹回当前阅读页。
function rawDocumentHref(src){
  return src+(src.includes("?")?"&":"?")+"raw=1";
}
function isDocumentViewerHref(href){
  try{
    const u=new URL(href,location.origin);
    return u.origin===location.origin&&!!readerResource(u.pathname);
  }catch(_){return false;}
}
// from 只接受同源的两种形状：任务详情 /?task=p-xxxx，或另一个阅读页 /view/<资源 path>。
function documentReturnHref(raw){
  if(!raw)return "";
  try{
    const u=new URL(raw,location.origin);
    if(u.origin!==location.origin)return "";
    if(u.pathname==="/"&&/^p-[0-9a-z]{4}$/i.test(u.searchParams.get("task")||""))
      return u.pathname+u.search;
    if(readerResource(u.pathname))return u.pathname+u.search+u.hash;
    return "";
  }catch(_){return "";}
}
// 把嵌套 from 链展开成一条面包屑：主页 → 任务/上级文档 → 当前文档。
// 任务标题复用已经加载的任务快照；父文档不额外请求正文，只用稳定的资源文件名。
function documentBreadcrumbAncestors(raw){
  const ancestors=[];let href=documentReturnHref(raw),distance=1;
  const seen=new Set();
  while(href&&distance<=8&&!seen.has(href)){
    seen.add(href);
    const u=new URL(href,location.origin);
    if(u.pathname==="/"){
      const id=u.searchParams.get("task")||"";
      const task=(DATA.tasks||[]).find(item=>item.id===id);
      ancestors.push({kind:"task",href,distance,id,title:(task&&task.title)||id});
      break;
    }
    const src=readerResource(u.pathname);
    if(!src)break;
    ancestors.push({kind:"document",href,distance,title:documentTitleFromSource(src)});
    href=documentReturnHref(u.searchParams.get("from")||"");distance++;
  }
  return ancestors.reverse();
}
function renderDocumentBreadcrumb(root,parent){
  const host=root.querySelector(".doc-ancestors");
  host.innerHTML=documentBreadcrumbAncestors(parent).map(item=>{
    const label=item.kind==="task"
      ?`<span class="doc-task-id">${esc(item.id)}</span><span class="doc-ancestor-title">${esc(item.title)}</span>`
      :`<span class="doc-file-icon doc-file-icon-md" aria-hidden="true"></span><span class="doc-ancestor-title">${esc(item.title)}</span>`;
    return `<span class="doc-crumb-sep" aria-hidden="true">›</span><a class="doc-ancestor" href="${esc(item.href)}" data-distance="${item.distance}">${label}</a>`;
  }).join("");
  host.querySelectorAll(".doc-ancestor").forEach(link=>link.addEventListener("click",event=>{
    if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    event.preventDefault();
    const distance=parseInt(link.dataset.distance||"1",10);
    if(NAV_DEPTH>=distance){history.go(-distance);return;}
    location.href=link.getAttribute("href");
  }));
}
// 「当前 tab 内还有没有上一页」不能用 history.length 判断：它统计的是整条历史记录，
// 包含当前条目之后的前进记录。子文档 back 回顶层文档后，子文档仍留在前进记录里，
// length 依旧大于 1，于是返回按钮继续调用无处可退的 history.back()，既不动也不走
// from 兜底，表现为「点了没反应」。改为自己给每个历史条目盖深度戳：
// 进入页面时算出它在本 tab 内的层级，写进 history.state（随条目走，前进/后退/刷新
// 都能读回），同时记进 sessionStorage（每个 tab 一份）供下一跳递增。
let NAV_DEPTH=0;
const NAV_DEPTH_KEY="pinsNavDepth";
function stampNavDepth(){
  const st=history.state;
  let depth;
  if(st&&typeof st.pinsDepth==="number")depth=st.pinsDepth;   // 回到已盖过戳的条目
  else{                                                        // 新条目：上一页深度 +1
    let last=NaN;
    try{last=parseInt(sessionStorage.getItem(NAV_DEPTH_KEY),10);}catch(_){}
    depth=(isFinite(last)&&last>=0)?last+1:0;                  // 新 tab / 直接打开：0
  }
  try{history.replaceState(Object.assign({},st||{},{pinsDepth:depth}),"");}catch(_){}
  try{sessionStorage.setItem(NAV_DEPTH_KEY,String(depth));}catch(_){}
  NAV_DEPTH=depth;
  return depth;
}
// 标题：文档第一个 H1 优先，没有 H1 才回退资源 basename。
function documentTitleFromSource(src){
  let name=(src||"").split(/[?#]/)[0].split("/").filter(Boolean).pop()||"文档";
  try{name=decodeURIComponent(name);}catch(_){}
  if(src.startsWith("/assets/"))name=name.replace(/^doc-\d{8}-\d{6}-[0-9a-z]{4}-/,"");
  return name||"文档";
}
function documentTitleFromBody(markdown){
  for(const line of (markdown||"").replace(/\r/g,"").split("\n")){
    const m=line.match(/^#\s+(.+?)\s*$/);
    if(m)return m[1].replace(/\s*#+\s*$/,"").trim();
    if(line.trim()&&!/^>|^\s*$/.test(line))break;
  }
  return "";
}
const CSV_PREVIEW_LIMITS={rows:1000,columns:100,cells:20000,cellChars:4096};
function parseCsv(text){
  const source=String(text||"").replace(/^\uFEFF/,"");
  if(!source)return {rows:[]};
  const rows=[];let row=[],field="",state="start",endedWithBreak=false;
  const pushField=()=>{row.push(field);field="";state="start";};
  const pushRow=()=>{pushField();rows.push(row);row=[];endedWithBreak=true;};
  for(let i=0;i<source.length;i++){
    const ch=source[i];
    if(state==="quoted"){
      endedWithBreak=false;
      if(ch==='"'){
        if(source[i+1]==='"'){field+='"';i++;}
        else state="afterQuote";
      }else field+=ch;
      continue;
    }
    if(ch==="\r"||ch==="\n"){
      if(state==="afterQuote"||state==="start"||state==="plain"){
        if(ch==="\r"&&source[i+1]==="\n")i++;
        pushRow();continue;
      }
    }
    endedWithBreak=false;
    if(ch===","){pushField();continue;}
    if(ch==='"'){
      if(state!=="start")return {error:`第 ${rows.length+1} 行存在未转义的双引号`};
      state="quoted";continue;
    }
    if(state==="afterQuote")return {error:`第 ${rows.length+1} 行的引号字段后存在非法字符`};
    field+=ch;state="plain";
  }
  if(state==="quoted")return {error:`第 ${rows.length+1} 行的引号字段未闭合`};
  if(!endedWithBreak){pushField();rows.push(row);}
  return {rows};
}
function csvCellText(value){
  const text=String(value==null?"":value),limit=CSV_PREVIEW_LIMITS.cellChars;
  return text.length>limit?text.slice(0,limit)+"…":text;
}
function renderCsvPreview(text){
  const parsed=parseCsv(text);
  if(parsed.error)return {html:`<div class="doc-error">CSV 解析失败：${esc(parsed.error)}。可使用右上角“查看原文”检查文件。</div>`,meta:"解析失败"};
  const rows=parsed.rows;
  if(!rows.length)return {html:'<div class="csv-empty">（空 CSV 文件）</div>',meta:"0 条数据 · 0 列"};
  let sourceColumns=0;
  for(const row of rows)sourceColumns=Math.max(sourceColumns,row.length);
  const columns=Math.min(sourceColumns,CSV_PREVIEW_LIMITS.columns);
  if(!columns)return {html:'<div class="csv-empty">（CSV 中没有可显示的列）</div>',meta:"0 条数据 · 0 列"};
  const dataRows=rows.slice(1),cellRowBudget=Math.max(0,Math.floor(CSV_PREVIEW_LIMITS.cells/columns)-1);
  const shownRows=Math.min(dataRows.length,CSV_PREVIEW_LIMITS.rows,cellRowBudget);
  const ragged=rows.some(row=>row.length!==sourceColumns);
  const header=Array.from({length:columns},(_,i)=>rows[0][i]||`第 ${i+1} 列`);
  const th=header.map(value=>`<th scope="col">${esc(csvCellText(value))}</th>`).join("");
  const tr=dataRows.slice(0,shownRows).map(row=>"<tr>"+
    Array.from({length:columns},(_,i)=>`<td>${esc(csvCellText(row[i]))}</td>`).join("")+"</tr>").join("");
  const notices=[];
  if(ragged)notices.push("检测到列数不一致的记录，缺失单元格已留空，表头按最宽记录补齐");
  if(sourceColumns>columns)notices.push(`列数超过 ${CSV_PREVIEW_LIMITS.columns}，仅展示前 ${columns} 列`);
  if(dataRows.length>shownRows)notices.push(`数据量超过预览预算，仅展示前 ${shownRows} 条数据`);
  if(rows.some(row=>row.some(value=>String(value||"").length>CSV_PREVIEW_LIMITS.cellChars)))
    notices.push(`超长单元格仅展示前 ${CSV_PREVIEW_LIMITS.cellChars} 个字符`);
  const alert=notices.length?`<div class="csv-alert">${esc(notices.join("；"))}。完整内容请使用“查看原文”。</div>`:"";
  const summary=`<div class="csv-summary">共 ${dataRows.length} 条数据 · ${sourceColumns} 列，当前展示 ${shownRows} 条 · ${columns} 列</div>`;
  const empty=shownRows?"":'<div class="csv-empty">只有表头，没有数据记录</div>';
  return {html:summary+alert+`<div class="csv-table-wrap"><table class="csv-table"><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table>${empty}</div>`,meta:`${dataRows.length} 条数据 · ${sourceColumns} 列`};
}
// tab 图标跟着文档类型走：直接取标题行那个文件图标的 background-image（Markdown 黄色
// 文件夹 / CSV 绿色表格，与正文里的文档链接同一份 CSS data URI），阅读页的 tab 就能和
// 看板的 📌 区分开，也不用把 SVG 源码在 JS 里再抄一遍。取不到就保持默认 📌。
function setFaviconFrom(el){
  const link=document.getElementById("favicon");
  if(!link)return;
  let v=(getComputedStyle(el).backgroundImage||"").trim();
  if(!v.startsWith("url(")||!v.endsWith(")"))return;
  v=v.slice(4,-1).trim();
  if(v.length>1&&(v[0]==='"'||v[0]==="'")&&v[v.length-1]===v[0])v=v.slice(1,-1);
  if(v.startsWith("data:"))link.href=v;
}
function documentExportFileName(title,src){
  const source=documentTitleFromSource(src).replace(/\.(?:md|markdown|csv)$/i,"");
  let base=String(title||source||"document").trim().replace(/\.(?:md|markdown|csv)$/i,"");
  base=base.replace(/[\\/:*?"<>|\u0000-\u001f]/g,"-").replace(/\s+/g," ").replace(/[. ]+$/g,"");
  return (base||"document")+".html";
}
function blobToDataUrl(blob){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(reader.error);reader.readAsDataURL(blob);
  });
}
async function inlineDocumentExportImages(source,clone){
  const originals=Array.from(source.querySelectorAll("img")),copies=Array.from(clone.querySelectorAll("img"));
  let localFailures=0;
  await Promise.all(copies.map(async(copy,index)=>{
    const original=originals[index],raw=original&&(original.currentSrc||original.getAttribute("src"));
    if(!raw||raw.startsWith("data:"))return;
    let url;try{url=new URL(raw,location.href);}catch(_){return;}
    copy.src=url.href;
    if(!/^(?:https?:|blob:)$/.test(url.protocol))return;
    try{
      const response=await fetch(url.href);if(!response.ok)throw new Error("HTTP "+response.status);
      copy.src=await blobToDataUrl(await response.blob());
    }catch(_){if(url.origin===location.origin)localFailures++;}
  }));
  return localFailures;
}
function documentExportHtml(title,content,css,csv,meta){
  const safeCss=String(css||"").replace(/<\/style/gi,"<\\/style");
  const icon=csv?"doc-file-icon-csv":"doc-file-icon-md";
  return '<!doctype html><html lang="zh"><head><meta charset="utf-8">'+
    '<meta name="viewport" content="width=device-width, initial-scale=1">'+
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data: http: https:; style-src \'unsafe-inline\'; font-src data:">'+
    `<title>${esc(title)}</title><style>${safeCss}\n`+
    'html,body{height:auto;min-height:100%}#docOverlay.exported{position:relative;display:flex;min-height:100vh}'+
    '#docOverlay.exported .doc-head{position:sticky;top:0;z-index:2}#docOverlay.exported .doc-scroll{overflow:visible}'+
    '#docOverlay.exported .md-mermaid-stage[data-expandable="true"]{cursor:default}'+
    '@media print{#docOverlay.exported .doc-head{display:none}.doc-page{width:100%;padding-top:0}}'+
    '</style></head><body><div id="docOverlay" class="show exported'+(csv?' csv':'')+'">'+
    '<div class="doc-head"><div class="doc-title"><span class="doc-file-icon '+icon+'" aria-hidden="true"></span>'+
    `<span class="doc-title-name">${esc(title)}</span></div>`+
    (csv?`<span class="doc-csv-meta">${esc(meta)}</span>`:"")+
    '</div><div class="doc-scroll"><div class="doc-page"><article class="doc-content '+(csv?'d-csv':'d-md')+'">'+
    content+'</article></div></div></div></body></html>';
}
function sanitizeDocumentExportClone(clone){
  clone.querySelectorAll("script,iframe,object,embed,form,button").forEach(node=>node.remove());
  // Mermaid 把配色规则写在生成的 SVG 内；保留这部分，否则离线打开时节点会回退成黑色。
  clone.querySelectorAll("style").forEach(node=>{if(!node.closest("svg"))node.remove();});
}
async function exportDocumentHtml(){
  const root=document.getElementById("docOverlay"),button=root.querySelector(".doc-export");
  if(button.disabled)return;
  if(root.classList.contains('pdf')){
    if(PDF_OBJECT_URL){
      const link=document.createElement('a');link.href=PDF_OBJECT_URL;
      link.download=root.querySelector('.doc-title-name').textContent;
      document.body.appendChild(link);link.click();link.remove();
    }
    return;
  }
  const label=button.querySelector("span"),oldLabel=label.textContent;
  button.disabled=true;label.textContent="正在导出…";
  try{
    const source=root.querySelector(".doc-content"),clone=source.cloneNode(true);
    sanitizeDocumentExportClone(clone);
    if(root.classList.contains('conflict')){
      // 导出是静态快照：勾选框换成 ☑/☐ 文字、备注换成文本，复核结果由隐藏的 <pre> 带出。
      clone.querySelectorAll('.cf-lens input[type=checkbox]').forEach(n=>{
        const mark=document.createElement('span');mark.className='cf-box '+(n.dataset.cfBox||'');mark.textContent=n.checked?'☑':'☐';n.replaceWith(mark);});
      clone.querySelectorAll('.cf-cmt').forEach(row=>{
        const input=row.querySelector('input'),text=(input&&input.value.trim())||'';
        if(!text){row.remove();return;}
        const span=document.createElement('span');span.className='cf-note-text';span.textContent=text;input.replaceWith(span);row.classList.add('show');});
      // 三步条讲的是"现在点哪儿"，静态导出里没有可点的东西，留着只会误导。
      clone.querySelectorAll('.cf-cmtlink,.cf-acts,.cf-guide').forEach(n=>n.remove());
      const manual=clone.querySelector('#cf-manual-wrap');if(manual&&manual.hidden)manual.remove();
    }
    if(root.classList.contains('diff')){
      if(!root.classList.contains('conflict')){clone.querySelectorAll('.df-tree,.df-visit-status,.df-seen,input').forEach(n=>n.remove());clone.querySelectorAll('.visited,.active,.df-current').forEach(n=>{n.classList.remove('visited','active','df-current');n.removeAttribute('aria-current');});}
      clone.querySelectorAll('.df-hint,.df-wrap-btn').forEach(n=>n.remove());clone.querySelectorAll('.df-more').forEach(n=>n.classList.remove('df-more'));
      clone.querySelectorAll('.df-path[role=button]').forEach(n=>{for(const attr of ['role','tabindex','aria-expanded','aria-controls'])n.removeAttribute(attr);n.title=n.textContent;});
      clone.querySelectorAll('a').forEach(n=>n.removeAttribute('href'));
      clone.querySelectorAll('details').forEach(n=>n.open=true);
      clone.querySelectorAll('[hidden]').forEach(n=>n.hidden=false);
    }
    clone.querySelectorAll("a").forEach(link=>{
      const raw=link.getAttribute("href")||"";
      if(!raw||raw.startsWith("#"))return;
      try{
        const url=new URL(raw,location.href);
        if(url.origin===location.origin){link.removeAttribute("href");link.removeAttribute("target");link.removeAttribute("rel");link.title="此链接仅在 Pins 阅读器中可用";}
        else{link.href=url.href;link.target="_blank";link.rel="noopener";}
      }catch(_){link.removeAttribute("href");}
    });
    const localFailures=await inlineDocumentExportImages(source,clone);
    const title=root.querySelector(".doc-title-name").textContent||"文档";
    const css=Array.from(document.querySelectorAll("head style")).map(style=>style.textContent).join("\n");
    let html=documentExportHtml(title,clone.innerHTML,css,root.classList.contains("csv"),root.querySelector(".doc-csv-meta").textContent||"");
    if(root.classList.contains('diff'))html=html.replace('class="show exported"','class="show exported diff'+(root.classList.contains('conflict')?' conflict':'')+(root.classList.contains('df-nowrap')?' df-nowrap':'')+'"');
    const url=URL.createObjectURL(new Blob([html],{type:"text/html;charset=utf-8"}));
    const link=document.createElement("a");link.href=url;link.download=documentExportFileName(title,readerResource(location.pathname));
    // 下载开始后浏览器仍可能异步读取 Blob；延迟释放，避免不同浏览器尚未读完 URL。
    document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
    toast(localFailures?`✓ 已导出 HTML（${localFailures} 个本地图片未能内嵌）`:"✓ 已导出可分享 HTML");
  }catch(error){toast("⚠ 导出失败："+(error.message||error));}
  finally{button.disabled=false;label.textContent=oldLabel;}
}
const DIFF_STATE={data:null,src:'',mode:'split',wrap:true,scrollObserver:null,current:0,visited:{},sidebar:true,search:'',treeOpen:{},hunks:{},context:{},observer:null,timers:new Map()};
function diffStore(key,value){try{if(value===undefined)return localStorage.getItem(key);localStorage.setItem(key,value);}catch(_){}return null;}
function diffKey(repo){return `pins-diff-visited:${DIFF_STATE.data.task.id}:${repo.slug}@${repo.range}`;}
const DIFF_CODE_CACHE=new Map();
function diffCode(text,path){
  const ext=path.split('.').pop().toLowerCase(),lang=({py:'python',js:'javascript',ts:'typescript',json:'json',md:'markdown',sh:'bash',css:'css',html:'html'})[ext];
  if(!lang)return esc(text);
  const key=lang+'\n'+text;if(DIFF_CODE_CACHE.has(key))return DIFF_CODE_CACHE.get(key);
  const rendered=mdBlock(['```'+lang,text,'```'],false,0),match=rendered.match(/<code[^>]*>([\s\S]*?)<\/code>/);
  const result=match&&match[1]?match[1]:esc(text);DIFF_CODE_CACHE.set(key,result);return result;
}
const INLINE_CACHE=new Map();
function diffTokens(text){return text.match(/[㐀-鿿　-〿＀-￯]|[A-Za-z0-9_]+|\s+|./gu)||[];}
function diffLcsKeep(a,b){
  const n=a.length,m=b.length,dp=Array.from({length:n+1},()=>new Uint16Array(m+1));
  for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)dp[i][j]=a[i]===b[j]?dp[i+1][j+1]+1:Math.max(dp[i+1][j],dp[i][j+1]);
  const ka=new Array(n).fill(false),kb=new Array(m).fill(false);let i=0,j=0;
  while(i<n&&j<m){if(a[i]===b[j]){ka[i++]=kb[j++]=true;}else if(dp[i+1][j]>=dp[i][j+1])i++;else j++;}
  return [ka,kb];
}
function diffRanges(tokens,keep){
  const ranges=[];let pos=0,current=null;
  tokens.forEach((t,i)=>{
    const changed=!keep[i]||(/^\s+$/.test(t)&&i>0&&i<tokens.length-1&&!keep[i-1]&&!keep[i+1]);
    if(changed){if(current&&current[1]===pos)current[1]=pos+t.length;else{current=[pos,pos+t.length];ranges.push(current);}}
    pos+=t.length;
  });return ranges;
}
function diffInline(oldText,newText){
  const key=JSON.stringify([oldText,newText]);if(INLINE_CACHE.has(key))return INLINE_CACHE.get(key);
  let result={old:[],new:[],fallback:false};
  if(oldText!==newText){
    const a=diffTokens(oldText),b=diffTokens(newText);
    // Bound quadratic work for generated/minified files; retain the normal line backgrounds.
    if((a.length+1)*(b.length+1)>1000000)result.fallback=true;
    else{
      const [ka,kb]=diffLcsKeep(a,b),old=diffRanges(a,ka),next=diffRanges(b,kb);
      const length=rs=>rs.reduce((n,[start,end])=>n+end-start,0);
      result=Math.max(length(old),length(next))/Math.max(oldText.length,newText.length,1)>0.6?{old:[],new:[],fallback:true}:{old,new:next,fallback:false};
    }
  }
  if(INLINE_CACHE.size>=2000)INLINE_CACHE.delete(INLINE_CACHE.keys().next().value);
  INLINE_CACHE.set(key,result);return result;
}
function markRanges(html,ranges){
  if(!ranges.length)return html;
  const template=document.createElement('template');template.innerHTML=html;
  const walker=document.createTreeWalker(template.content,NodeFilter.SHOW_TEXT),nodes=[];let node,pos=0,index=0;
  while((node=walker.nextNode()))nodes.push(node);
  for(const node of nodes){
    const text=node.data,end=pos+text.length,fragment=document.createDocumentFragment();let cursor=0;
    while(index<ranges.length&&ranges[index][1]<=pos)index++;
    for(let i=index;i<ranges.length&&ranges[i][0]<end;i++){
      const start=Math.max(pos,ranges[i][0])-pos,stop=Math.min(end,ranges[i][1])-pos;
      fragment.append(document.createTextNode(text.slice(cursor,start)));
      const mark=document.createElement('mark');mark.className='df-ch';mark.textContent=text.slice(start,stop);fragment.append(mark);cursor=stop;
    }
    if(cursor){fragment.append(document.createTextNode(text.slice(cursor)));node.replaceWith(fragment);}
    pos=end;
  }
  return template.innerHTML;
}
function diffLines(hunk,mode,path){
  const inline=new Map();
  for(let i=0;i<hunk.lines.length;){
    if(!['del','add'].includes(hunk.lines[i][0])){i++;continue;}
    const dels=[],adds=[];
    while(i<hunk.lines.length&&['del','add'].includes(hunk.lines[i][0])){const line=hunk.lines[i++];(line[0]==='del'?dels:adds).push(line);}
    for(let j=0;j<Math.min(dels.length,adds.length);j++){
      const result=diffInline(dels[j][3],adds[j][3]);inline.set(dels[j],{ranges:result.old,fallback:result.fallback});inline.set(adds[j],{ranges:result.new,fallback:result.fallback});
    }
  }
  const code=line=>markRanges(diffCode(line[3],path),inline.get(line)?.ranges||[]),fallback=line=>inline.get(line)?.fallback?' df-fallback':'';
  const cell=(line,side)=>line?`<span class="df-num df-kind-${line[0]}">${line[side]??''}</span><span class="df-code df-kind-${line[0]}${fallback(line)}">${code(line)}</span>`:'<span class="df-num"></span><span class="df-code void"></span>';
  if(mode==='unified')return hunk.lines.map(l=>`<div class="df-line df-kind-${l[0]}${fallback(l)}"><span class="df-num">${l[1]??''}</span><span class="df-num">${l[2]??''}</span><span class="df-code">${l[0]==='add'?'+':l[0]==='del'?'-':' '} ${code(l)}</span></div>`).join('');
  let html='';
  for(let i=0;i<hunk.lines.length;){
    const line=hunk.lines[i];
    if(line[0]==='ctx'||line[0]==='note'){html+=`<div class="df-pair">${cell(line,1)}${cell(line,2)}</div>`;i++;continue;}
    const dels=[],adds=[];
    while(i<hunk.lines.length&&['del','add'].includes(hunk.lines[i][0])){const l=hunk.lines[i++];(l[0]==='del'?dels:adds).push(l);}
    for(let j=0;j<Math.max(dels.length,adds.length);j++)html+=`<div class="df-pair">${cell(dels[j],1)}${cell(adds[j],2)}</div>`;
  }
  return html;
}
function diffEntries(){return DIFF_STATE.data.repos.flatMap((r,ri)=>r.files.map((f,fi)=>({r,f,ri,fi,id:`df-${ri}-${fi}`})));}
function readerDirectory(path){const slash=path.lastIndexOf('/');return slash<0?'/':'/'+path.slice(0,slash);}
function readerStatusBadge(status,label){
  const styles={M:'modified',A:'added',D:'deleted',R:'renamed',C:'renamed',T:'type',U:'conflict',UU:'conflict',UD:'conflict',DU:'conflict',AA:'conflict',DD:'conflict',AU:'conflict',UA:'conflict'};
  const names={M:'修改',A:'新增',D:'删除',R:'重命名',C:'复制',T:'类型变更',U:'冲突'};
  return `<span class="reader-status reader-status-${styles[status]||'other'}" title="${esc(label||names[status]||status)}">${esc(status)}</span>`;
}
function readerRawLink(root,src,label){const raw=root.querySelector('.doc-raw');raw.href=rawDocumentHref(src);raw.querySelector('span').textContent=label;raw.parentElement.insertBefore(raw,root.querySelector('.doc-export'));}
function diffUpdateVisits(){
  const entries=diffEntries();let count=0;
  for(const e of entries){const seen=!!(DIFF_STATE.visited[diffKey(e.r)]||{})[e.f.path];if(seen)count++;
    document.querySelector(`[data-df-nav="${e.id}"]`)?.classList.toggle('visited',seen);
    document.getElementById(e.id)?.classList.toggle('visited',seen);
  }
  const progress=document.getElementById('df-progress');if(progress)progress.textContent=`看过 ${count}/${entries.length}`;
}
function diffVisit(id){const e=diffEntries().find(e=>e.id===id);if(!e)return;const key=diffKey(e.r);DIFF_STATE.visited[key]||={};if(DIFF_STATE.visited[key][e.f.path])return;DIFF_STATE.visited[key][e.f.path]=true;diffStore(key,JSON.stringify(DIFF_STATE.visited[key]));diffUpdateVisits();}
function diffStopVisits(){DIFF_STATE.observer?.disconnect();for(const timer of DIFF_STATE.timers.values())clearTimeout(timer);DIFF_STATE.timers.clear();}
function diffObserveVisits(){
  diffStopVisits();const root=document.getElementById('docOverlay'),scroller=root.querySelector('.doc-scroll');
  DIFF_STATE.observer=new IntersectionObserver(changes=>{for(const change of changes){const id=change.target.id;
    if(!change.isIntersecting){clearTimeout(DIFF_STATE.timers.get(id));DIFF_STATE.timers.delete(id);continue;}
    if(!DIFF_STATE.timers.has(id))DIFF_STATE.timers.set(id,setTimeout(()=>{DIFF_STATE.timers.delete(id);if(change.target.isConnected&&DIFF_STATE.data&&document.visibilityState==='visible')diffVisit(id);},1000));
  }},{root:scroller,rootMargin:`-${root.querySelector('.df-summary').getBoundingClientRect().height}px 0px 0px 0px`});
  root.querySelectorAll('[data-df-file]').forEach(n=>DIFF_STATE.observer.observe(n));
}
function diffPinHeader(){
  const root=document.getElementById('docOverlay'),entry=diffEntries()[DIFF_STATE.current],file=entry&&document.getElementById(entry.id),summary=root.querySelector('.df-summary');if(!file||!summary)return;
  const box=file.getBoundingClientRect();root.style.setProperty('--df-pin-top',(summary.getBoundingClientRect().bottom+parseFloat(getComputedStyle(root).getPropertyValue('--df-editor-gap')))+'px');root.style.setProperty('--df-pin-left',(box.left+1)+'px');root.style.setProperty('--df-pin-width',(box.width-2)+'px');
}
function diffSelect(id){
  const entries=diffEntries(),index=entries.findIndex(e=>e.id===id);if(index<0)return;DIFF_STATE.current=index;
  document.querySelectorAll('[data-df-nav]').forEach(n=>{const active=n.dataset.dfNav===id;n.classList.toggle('active',active);if(active)n.setAttribute('aria-current','true');else n.removeAttribute('aria-current');});
  document.querySelectorAll('[data-df-file]').forEach(n=>n.classList.toggle('df-current',n.id===id));diffPinHeader();
  const r=entries[index].r;
  document.getElementById('df-range-label').textContent=r.working?'未提交 · 工作区':r.base.slice(0,8)+'..'+r.head.slice(0,8);
  document.getElementById('df-range-label').title=r.name+'\n'+r.range+'\n'+r.commits.join('\n');
  document.getElementById('df-range-log').textContent=(r.source_ranges?.length>1?`汇总 ${r.source_ranges.length} 个连续区间\n`:'')+(r.commits.join('\n')||'此区间没有提交');
}
function diffJump(index){const entries=diffEntries(),e=entries[Math.max(0,Math.min(entries.length-1,index))];if(!e)return;document.getElementById(e.id)?.scrollIntoView({block:'start'});diffSelect(e.id);diffVisit(e.id);}
function diffSetExpanded(file,expanded){
  file.querySelector('.df-file-body').hidden=!expanded;const title=file.querySelector('.df-path');title.setAttribute('aria-expanded',String(expanded));title.title=title.textContent+' · 双击'+(expanded?'折叠':'展开');
}
function diffToggleFile(id){const file=document.getElementById(id);diffSetExpanded(file,file.querySelector('.df-file-body').hidden);file.scrollIntoView({block:'start'});diffSelect(id);}
function diffHunkJump(id,direction){
  const file=document.getElementById(id),heads=[...file.querySelectorAll('.df-hunk')];if(!heads.length)return;
  diffSetExpanded(file,true);
  const previous=DIFF_STATE.hunks[id]??(direction>0?-1:0),index=(previous+direction+heads.length)%heads.length;DIFF_STATE.hunks[id]=index;
  file.querySelectorAll('.df-hunk.on').forEach(n=>n.classList.remove('on'));heads[index].classList.add('on');heads[index].scrollIntoView({block:'start'});heads[index].focus({preventScroll:true});
  setTimeout(()=>heads[index].classList.remove('on'),1500);diffSelect(id);diffVisit(id);
}
function diffTreeHTML(){
  const roots=new Map(),query=DIFF_STATE.search.trim().toLocaleLowerCase();
  for(const e of diffEntries()){
    if(query&&!((e.f.old_path||'')+' '+e.f.path).toLocaleLowerCase().includes(query))continue;
    if(!roots.has(e.r.slug))roots.set(e.r.slug,{name:e.r.name,key:e.r.slug,children:new Map(),files:[],count:0});
    let node=roots.get(e.r.slug);node.count++;
    const parts=e.f.path.split('/');parts.pop();for(const part of parts){const key=node.key+'/'+part;if(!node.children.has(part))node.children.set(part,{name:part,key,children:new Map(),files:[],count:0});node=node.children.get(part);node.count++;}node.files.push(e);
  }
  function branch(node,depth){
    const open=query||(DIFF_STATE.treeOpen[node.key]??(depth===0||diffEntries().length<=80));
    return `<details class="df-branch" data-df-dir="${esc(node.key)}" ${open?'open':''}><summary style="--depth:${depth}"><span class="df-dir-name ${depth===0?'df-repo':''}">${esc(node.name)}</span><span class="df-dir-count">${node.count}${depth===0?' 个文件':''}</span></summary>${[...node.children.values()].sort((a,b)=>a.name.localeCompare(b.name)).map(n=>branch(n,depth+1)).join('')}${node.files.map(e=>{
      const multiple=DIFF_STATE.data.repos.filter(r=>r.slug===e.r.slug).length>1;
      return `<div class="df-nav" style="--depth:${depth+1}" data-df-nav="${e.id}"><button data-df-jump="${e.id}" title="${esc(e.f.old_path?e.f.old_path+' → '+e.f.path:e.f.path)}${multiple?' · '+e.r.range:''}">${readerStatusBadge(e.f.status)}<span class="df-name">${esc(e.f.path.split('/').pop())}</span>${multiple?`<small class="df-range-tag">区间 ${DIFF_STATE.data.repos.filter(r=>r.slug===e.r.slug).indexOf(e.r)+1}</small>`:''}</button><span class="df-add">+${e.f.added}</span><span class="df-del">−${e.f.removed}</span></div>`;
    }).join('')}</details>`;
  }
  return [...roots.values()].map(n=>branch(n,0)).join('')||'<div class="df-tree-empty">没有匹配的文件</div>';
}
function diffRenderTree(){
  const tree=document.getElementById('df-tree-body');tree.innerHTML=diffTreeHTML();
  tree.querySelectorAll('[data-df-jump]').forEach(n=>n.onclick=()=>{diffJump(diffEntries().findIndex(e=>e.id===n.dataset.dfJump));if(innerWidth<=800){DIFF_STATE.sidebar=false;diffSidebar(false);}});
  tree.querySelectorAll('[data-df-dir]').forEach(n=>{n.querySelector(':scope>summary').onclick=()=>{if(!DIFF_STATE.search)DIFF_STATE.treeOpen[n.dataset.dfDir]=!n.open;};n.ontoggle=()=>{if(n.isConnected&&!DIFF_STATE.search)DIFF_STATE.treeOpen[n.dataset.dfDir]=n.open;diffTreeToggleLabel();};});
  diffTreeToggleLabel();diffUpdateVisits();if(diffEntries().length)diffSelect(diffEntries()[DIFF_STATE.current]?.id||diffEntries()[0].id);
}
function diffTreeToggleLabel(){const button=document.getElementById('df-tree-toggle');if(!button)return;const open=[...document.querySelectorAll('[data-df-dir]')].some(n=>n.open);button.innerHTML=`<svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="3" y="3" width="14" height="14"/><path d="M3 10h14${open?'':'M10 3v14'}"/></svg>`;button.title=open?'全部收起':'全部展开';button.setAttribute('aria-label',button.title);}
function diffSidebar(persist=true){const root=document.getElementById('docOverlay');root.classList.toggle('df-sidebar-hidden',!DIFF_STATE.sidebar);const button=document.getElementById('df-sidebar-toggle');button.setAttribute('aria-expanded',String(DIFF_STATE.sidebar));button.title=DIFF_STATE.sidebar?'收起侧栏':'展开侧栏';button.setAttribute('aria-label',button.title);if(persist)diffStore('pins-diff-sidebar',String(DIFF_STATE.sidebar));diffPinHeader();}
function diffUpdateScrollHints(){
  document.querySelectorAll('#docOverlay .df-code-scroll').forEach(sc=>sc.parentElement.classList.toggle('df-more',!DIFF_STATE.wrap&&sc.scrollWidth-sc.clientWidth>1&&sc.scrollLeft+sc.clientWidth<sc.scrollWidth-1));
}
function diffObserveScroll(){
  DIFF_STATE.scrollObserver?.disconnect();
  DIFF_STATE.scrollObserver=new ResizeObserver(diffUpdateScrollHints);
  document.querySelectorAll('#docOverlay .df-code-scroll').forEach(sc=>{sc.onscroll=diffUpdateScrollHints;DIFF_STATE.scrollObserver.observe(sc);});
  diffUpdateScrollHints();
}
function diffToggleWrap(){
  const state=DIFF_STATE,root=document.getElementById('docOverlay');state.wrap=!state.wrap;diffStore('pins-diff-wrap',String(state.wrap));
  root.classList.toggle('df-nowrap',!state.wrap);root.querySelector('.df-wrap-btn').setAttribute('aria-pressed',String(state.wrap));
  diffUpdateScrollHints();diffPinHeader();
}
function renderDiff(){
  diffStopVisits();const root=document.getElementById('docOverlay'),body=root.querySelector('.doc-content'),state=DIFF_STATE,scroller=root.querySelector('.doc-scroll'),savedTop=scroller.scrollTop;
  const mode=innerWidth>=1000&&state.mode==='split'?'split':'unified';
  root.querySelectorAll('[data-df-mode]').forEach(b=>{b.classList.toggle('active',b.dataset.dfMode===mode);b.disabled=b.dataset.dfMode==='split'&&innerWidth<1000;b.title=b.disabled?'窗口宽度不足 1000px，使用上下视图':'';});
  const repos=state.data.repos,entries=diffEntries();
  const content=e=>{const f=e.f,r=e.r;
    if(f.restricted)return '<p class="df-notice">此路径不在阅读器可读范围内，内容未公开。</p>';
    if(f.binary)return `<div class="df-notice">二进制 · ${f.versions[0].size} → ${f.versions[1].size} 字节</div><div class="df-images">${f.versions.map((v,i)=>`<figure><figcaption>${i?'新版本':'旧版本'}</figcaption>${v.image?`<img src="${v.image}" alt="${i?'新':'旧'}版本图片">`:'无图片预览'}</figure>`).join('')}</div>`;
    if(!f.hunks.length)return '<p class="df-notice">文件重命名或属性变更，无文本行变化。</p>';
    return `${f.truncated?'<p class="df-notice">内容过大，已截断；完整内容见原文。</p>':''}${f.hunks.map((h,i)=>`<div class="df-hunk" id="${e.id}-h${i}" tabindex="-1">${esc(h.header)}</div>${i===0?`<button class="df-expand" data-df-context="${e.id}" ${(state.context[e.id]||0)>=200?'disabled':''}>${(state.context[e.id]||0)>=200?'已展开 200 行上下文':'⋯ 展开 20 行上下文 ⋯'}</button>`:''}<div class="df-versions ${mode}"><span>${r.base.slice(0,8)} · 旧</span><span>${r.working?'工作区（未提交）':r.head.slice(0,8)} · 新</span></div><div class="df-scroll-wrap"><div class="df-code-scroll ${mode}">${diffLines(h,mode,f.path)}</div><span class="df-hint" aria-hidden="true">→ 还有</span></div>`).join('')}`;
  };
  body.innerHTML=`<div class="df-summary"><button id="df-sidebar-toggle" class="df-icon-button" aria-controls="df-sidebar"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="2.5" y="3" width="15" height="14" rx="2"/><path d="M8 3v14"/></svg></button><details class="df-range"><summary><span id="df-range-label"></span></summary><pre id="df-range-log"></pre></details><span>${entries.length} 个文件</span><span class="df-add">+${repos.reduce((n,r)=>n+r.stat.added,0)}</span><span class="df-del">−${repos.reduce((n,r)=>n+r.stat.removed,0)}</span><span class="df-visit-status"><span id="df-progress"></span> · <button id="df-clear-visits">清除</button></span></div><div class="df-layout"><aside class="df-tree" id="df-sidebar"><div class="df-tree-toolbar"><label class="df-search"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4.5 4.5"/></svg><input id="df-search" type="search" aria-label="搜索文件" placeholder="搜索文件" value="${esc(state.search)}"></label><button id="df-tree-toggle" class="df-icon-button"></button></div><div id="df-tree-body"></div></aside><main class="df-main">${entries.map(e=>`<section class="df-file" id="${e.id}" data-df-file><header><span class="df-path" role="button" tabindex="0" aria-expanded="true" aria-controls="${e.id}-body" title="${esc(e.f.path)} · 双击折叠">${esc(e.f.old_path?e.f.old_path+' → '+e.f.path:e.f.path)}</span><div class="df-file-actions"><span class="df-add">+${e.f.added}</span><span class="df-del">−${e.f.removed}</span><span class="df-hunk-count">${e.f.binary?'二进制':e.f.hunks.length+' 处变更'}</span><span class="df-hunk-nav"><button data-df-hunk="${e.id}" data-direction="-1" aria-label="上一处变更" ${!e.f.hunks.length?'disabled':''}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20V4m-5 5 5-5 5 5"/></svg></button><button data-df-hunk="${e.id}" data-direction="1" aria-label="下一处变更" ${!e.f.hunks.length?'disabled':''}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v16m-5-5 5 5 5-5"/></svg></button></span></div></header><div class="df-file-body" id="${e.id}-body">${content(e)}</div></section>`).join('')||'<div class="df-empty">当前范围没有文件变更。</div>'}</main></div>`;
  document.getElementById('df-search').oninput=e=>{state.search=e.target.value;diffRenderTree();};
  document.getElementById('df-tree-toggle').onclick=()=>{const nodes=[...body.querySelectorAll('[data-df-dir]')],open=!nodes.some(n=>n.open);for(const n of nodes){n.open=open;if(!state.search)state.treeOpen[n.dataset.dfDir]=open;}diffTreeToggleLabel();};
  document.getElementById('df-sidebar-toggle').onclick=()=>{state.sidebar=!state.sidebar;diffSidebar();};
  document.getElementById('df-clear-visits').onclick=()=>{for(const timer of state.timers.values())clearTimeout(timer);state.timers.clear();for(const r of repos){state.visited[diffKey(r)]={};diffStore(diffKey(r),'{}');}diffUpdateVisits();};
  body.querySelectorAll('[data-df-hunk]').forEach(n=>n.onclick=()=>diffHunkJump(n.dataset.dfHunk,Number(n.dataset.direction)));
  body.querySelectorAll('.df-path').forEach(n=>{const toggle=()=>diffToggleFile(n.closest('.df-file').id);n.ondblclick=toggle;n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();toggle();}};});
  body.querySelectorAll('[data-df-context]').forEach(n=>n.onclick=async()=>{n.disabled=true;const e=entries.find(e=>e.id===n.dataset.dfContext),next=Math.min(200,(state.context[e.id]||0)+20);try{const url=diffApiUrl(state.src);url.searchParams.set('context',String(next));const response=await fetch(url),data=await response.json();if(!response.ok)throw Error(data.msg);const freshRepo=data.repos.find(r=>r.slug===e.r.slug&&r.base===e.r.base),fresh=freshRepo?.files.find(f=>f.path===e.f.path&&f.old_path===e.f.old_path);if(!fresh||e.r.working&&fresh.fingerprint!==e.f.fingerprint)throw Error('工作区内容已变化，请刷新阅读器后重试');state.data.repos[e.ri].files[e.fi]=fresh;state.context[e.id]=next;renderDiff();document.getElementById(e.id).scrollIntoView({block:'start'});}catch(error){toast('⚠ '+error.message);n.disabled=false;}});
  diffRenderTree();diffSidebar(false);root.style.setProperty('--df-summary-height',body.querySelector('.df-summary').getBoundingClientRect().height+'px');root.style.setProperty('--df-head-height',root.querySelector('.doc-head').getBoundingClientRect().height+'px');scroller.scrollTop=savedTop;diffPinHeader();
  scroller.onscroll=()=>{const top=scroller.getBoundingClientRect().top+body.querySelector('.df-summary').getBoundingClientRect().height+parseFloat(getComputedStyle(root).getPropertyValue('--df-editor-gap'));const entry=entries.find(e=>document.getElementById(e.id)?.getBoundingClientRect().bottom>top+48);if(entry)diffSelect(entry.id);};
  diffObserveVisits();diffObserveScroll();
}
function diffApiUrl(src){const parts=src.split('/');const url=new URL('/api/diff',location.origin);url.searchParams.set('task',parts[2]);if(parts[3])url.searchParams.set('repo',parts[3]);if(parts[4])url.searchParams.set('range',parts[4]);return url;}
async function openDiffView(src){
  const root=document.getElementById('docOverlay'),body=root.querySelector('.doc-content');root.classList.add('show','diff');body.classList.remove('d-md','d-csv');
  DIFF_CODE_CACHE.clear();INLINE_CACHE.clear();DIFF_STATE.wrap=diffStore('pins-diff-wrap')!=='false';root.classList.toggle('df-nowrap',!DIFF_STATE.wrap);
  DIFF_STATE.src=src;DIFF_STATE.mode=diffStore('pins-diff-mode')||'split';DIFF_STATE.sidebar=diffStore('pins-diff-sidebar')===null?innerWidth>800:diffStore('pins-diff-sidebar')!=='false';DIFF_STATE.search='';DIFF_STATE.treeOpen={};DIFF_STATE.context={};DIFF_STATE.hunks={};DIFF_STATE.current=0;
  root.querySelector('.doc-title-name').textContent='变更';renderDocumentBreadcrumb(root,`/?task=${src.split('/')[2]}`);
  readerRawLink(root,src,'查看原文 .patch');const reveal=root.querySelector('.doc-reveal-current');reveal.onclick=async()=>{const result=await api('/api/reveal-reader-document',{resource:src});toast((result.ok?'✓ ':'⚠ ')+result.msg);};
  const controls=document.createElement('div');controls.className='df-controls';controls.innerHTML=`<div class="df-modes"><button data-df-mode="unified">上下</button><button data-df-mode="split">左右</button></div><button class="df-wrap-btn" aria-pressed="${DIFF_STATE.wrap}" title="切换换行（w）" aria-keyshortcuts="w">↩ 换行</button>`;
  (root.querySelector('.doc-spacer')||root.querySelector('.df-controls')).replaceWith(controls);controls.querySelector('.df-wrap-btn').onclick=diffToggleWrap;controls.querySelectorAll('[data-df-mode]').forEach(b=>b.onclick=()=>{DIFF_STATE.mode=b.dataset.dfMode;diffStore('pins-diff-mode',DIFF_STATE.mode);renderDiff();});
  body.innerHTML='<div class="doc-loading">正在读取任务变更…</div>';
  try{const response=await fetch(diffApiUrl(src));const data=await response.json();if(!response.ok)throw Error(data.msg||'变更读取失败');DIFF_STATE.data=data;
    document.title=`变更 · ${data.task.title} · Pins`;root.querySelector('.doc-title-name').textContent='变更';
    for(const r of data.repos){try{const saved=JSON.parse(diffStore(diffKey(r))||'{}');DIFF_STATE.visited[diffKey(r)]=saved&&typeof saved==='object'?saved:{};}catch(_){DIFF_STATE.visited[diffKey(r)]={};}}
    renderDiff();root.querySelector('.doc-export').disabled=false;
  }catch(e){body.innerHTML=`<div class="doc-error">${esc(e.message)}</div>`;}
}
document.addEventListener('pointerdown',e=>{const menu=document.querySelector('#docOverlay.diff:not(.conflict) .df-range[open]');if(menu&&!menu.contains(e.target))menu.open=false;});
window.addEventListener('resize',()=>{if(DIFF_STATE.data)renderDiff();});
window.addEventListener('keydown',e=>{if(!DIFF_STATE.data||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)||e.target.isContentEditable||e.metaKey||e.ctrlKey||e.altKey)return;
  if(e.key==='j'||e.key==='k'){e.preventDefault();diffJump(DIFF_STATE.current+(e.key==='j'?1:-1));}
  if(e.key==='w'){e.preventDefault();diffToggleWrap();}
  if(e.key==='u'){e.preventDefault();DIFF_STATE.mode=DIFF_STATE.mode==='split'?'unified':'split';diffStore('pins-diff-mode',DIFF_STATE.mode);renderDiff();}

  if(e.key===' '){e.preventDefault();const scroller=document.querySelector('.doc-scroll');scroller.scrollBy({top:scroller.clientHeight*(e.shiftKey?-0.85:0.85)});}
  if(e.key==='['||e.key===']'){e.preventDefault();const entry=diffEntries()[DIFF_STATE.current];if(entry)diffHunkJump(entry.id,e.key===']'?1:-1);}
  if(e.key==='Escape'){const menu=document.querySelector('.df-range[open]');if(menu){menu.open=false;menu.querySelector('summary').focus();}else location.href='/?task='+DIFF_STATE.data.task.id;}
});

// 冲突阅读器：一个看冲突的编辑器。左边资源管理器，右边内联冲突标记，勾选框记录取舍，
// 页面自己不改任何文件——「复制复核结果」把勾选、备注和可执行命令一起进剪贴板。
const CONFLICT_STATE={data:null,src:'',choices:{},comments:{},content:{},expanded:{},showCmd:{},file:0,current:0,copied:false};
const CF_SIDE={current:'Current',incoming:'Incoming',both:'Both'};
// 资源管理器的状态标记：11px 的 ✓ / ⚠ 字符在实际渲染里糊成一团，改用同尺寸的线性 SVG。
const CF_MARK={
  done:'<span class="cf-mark done" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M3 8.4l3.2 3.2L13 4.8"/></svg></span>',
  manual:'<span class="cf-mark manual" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M8 2.4l6.1 10.4a.6.6 0 0 1-.5.9H2.4a.6.6 0 0 1-.5-.9z"/><path d="M8 6.5v3.1"/><path d="M8 11.9h.01"/></svg></span>'};
function conflictApi(src){const parts=src.split('/'),u=new URL('/api/conflict',location.origin);u.searchParams.set('task',parts[2]);if(parts[3])u.searchParams.set('repo',parts[3]);return u;}
function conflictQuote(s){return "'"+s.replace(/'/g,"'\"'\"'")+"'";}

// 重命名一类的冲突牵扯多个路径，Git 把它们放在同一条消息的 paths 里。哪个是原名、哪个是
// 两侧的新名，用各文件的 stage 组合判断（只有 1 = 原名，只有 2 = 主目录，只有 3 = 任务分支），
// 不去解析 Git 那句英文散文——散文格式会随 Git 版本变，stage 不会。
function conflictRenameGroup(f){
  const d=CONFLICT_STATE.data,group=(d.messages||[]).find(m=>(m.paths||[]).includes(f.path)&&/rename/.test(m.kind||''));
  if(!group)return null;
  const named={paths:(group.paths||[]).filter(p=>d.files.some(x=>x.path===p))};
  for(const path of named.paths){
    const file=d.files.find(x=>x.path===path),stages=Object.keys((file||{}).versions||{});
    if(stages.length===1)named[{'1':'base','2':'current','3':'incoming'}[stages[0]]]=path;
  }
  return {kind:group.kind,message:group.message,...named};
}
// 一次 rename/rename 在 Git 里是三条路径，但对用户是一件事：资源管理器、导航、计数和复核
// 结果都按「组」算，不再让人自己看出这三行是同一次重命名。
function conflictUnits(){
  const d=CONFLICT_STATE.data,used=new Set(),units=[];
  (d?.files||[]).forEach((f,fi)=>{
    if(used.has(fi))return;
    const g=conflictRenameGroup(f);
    if(g&&g.paths.length>1&&g.current&&g.incoming){
      const idx=g.paths.map(p=>d.files.findIndex(x=>x.path===p)).filter(i=>i>=0);
      idx.forEach(i=>used.add(i));
      units.push({rename:g,files:idx.map(i=>d.files[i]),path:g.base||f.path,key:'rename:'+(g.base||f.path),
                  name:(g.base?g.base+' → ':'')+g.current+' / '+g.incoming});
      return;
    }
    used.add(fi);units.push({files:[f],path:f.path,key:f.path,name:f.path.split('/').pop()});
  });
  return units;
}
function conflictRenameDecisions(g){
  return {current:{take:'keep:'+g.current,label:'留主目录的名字（'+g.current+'）'},
          incoming:{take:'keep:'+g.incoming,label:'留任务分支的名字（'+g.incoming+'）'}};
}
// Git 给 rename/rename 的两个新路径写的是**同一份**三方合并结果，所以内容只展示一次；
// 内容里还有冲突时，逐块取舍挂在"保留下来的那条路径"上，改名字要把已有取舍一起搬过去。
function conflictKeepPath(u){
  const ch=conflictChoice(u.key);
  return ch==='incoming'?u.rename.incoming:u.rename.current;
}
function conflictKeepFile(u){return u.files.find(f=>f.path===conflictKeepPath(u))||u.files[0];}
function conflictItems(){
  const out=[];
  conflictUnits().forEach((u,ui)=>{
    if(u.rename){
      // 一组只有一条要决定的事：留哪个名字。成员文件在后端是 complex，CLI 不接受对它们
      // 取舍，所以内容只读展示，真有内容冲突就在提示和命令里说清要手工解决冲突标记。
      out.push({u,ui,f:conflictKeepFile(u),key:u.key,n:out.length,decidable:true,rename:u.rename,
                decisions:conflictRenameDecisions(u.rename),
                h:{index:0,line:1,recommend:null,rule:'RN',reason:conflictManualText(u.files[0])[0]}});
      return;
    }
    const f=u.files[0],list=f.hunks.length?f.hunks:[{index:0,line:1,recommend:f.recommend,rule:f.rule,reason:f.reason}];
    list.forEach(h=>out.push({u,ui,f,h,key:f.path+'#'+h.index,n:out.length,
                              decisions:f.decisions||{},decidable:!!Object.keys(f.decisions||{}).length}));
  });
  return out;
}
function conflictChoice(key){const c=CONFLICT_STATE.choices[key]||{};return c.cur&&c.inc?'both':c.cur?'current':c.inc?'incoming':null;}
// 重命名组里"内容取哪一侧"没法做成 --take（见 pins.py 的 complex 注释），但它仍然是一个决定。
// 用和别处一样的两枚勾选框记下来，随复核结果变成给 AI 的一条指示；都不勾就是"你判断"。
function conflictContentChoice(key){const c=CONFLICT_STATE.content[key]||{};return c.cur&&c.inc?'both':c.cur?'current':c.inc?'incoming':null;}
const CF_CONTENT_TEXT={current:'取主目录那一侧',incoming:'取任务分支那一侧',both:'两边都要'};
function conflictContentLens(it){
  const s=CONFLICT_STATE,c=s.content[it.key]||{},ch=conflictContentChoice(it.key);
  const box=(side,label,on)=>`<label><input type="checkbox" data-cf-cbox="${side}" data-cf-n="${it.n}"${on?' checked':''}> ${label}</label>`;
  const note=ch?`<span class="cf-rec">已指示 <b>${CF_CONTENT_TEXT[ch]}</b> <span class="cf-why">— 随复核结果交给 AI，它按这个改文件</span></span>`
              :`<span class="cf-rec"><span class="cf-why">两个都不勾 = 交给 AI 判断；勾哪一侧它就取哪一侧，勾两个 = 两边都要</span></span>`;
  return `<div class="cf-lens" data-cf-clens="${it.n}">${box('current','内容取主目录那一侧',c.cur)}${box('incoming','内容取任务分支那一侧',c.inc)}${note}`
    +`<button type="button" class="cf-cmtlink" data-cf-cmtlink="${it.n}:content">${s.comments[it.key+'#content']?'✎ 备注':'备注'}</button></div>`
    +conflictContentNote(it);
}
function conflictSeed(){
  const s=CONFLICT_STATE;s.choices={};s.comments={};s.content={};s.expanded={};s.showCmd={};s.copied=false;
  // 打开即勾好推荐；R0、重命名组和不可取舍的文件两个框都不勾，避免被顺手接受。
  for(const it of conflictItems())s.choices[it.key]={cur:it.decidable&&(it.h.recommend==='current'||it.h.recommend==='both'),
                                                    inc:it.decidable&&(it.h.recommend==='incoming'||it.h.recommend==='both')};
}
function conflictStats(){
  const s=CONFLICT_STATE,out={total:0,done:0,todo:0,changed:0,renamed:0,manual:0,per:{}};
  for(const it of conflictItems()){
    out.total++;
    const per=out.per[it.ui]=out.per[it.ui]||{total:0,done:0,manual:0};
    per.total++;
    if(!it.decidable){out.manual++;per.manual++;continue;}
    const ch=conflictChoice(it.key);
    if(!ch){out.todo++;continue;}
    out.done++;per.done++;
    // 重命名组本来就没有推荐，定个名字不算"改判"。
    if(it.rename)out.renamed++;
    else if(ch!==it.h.recommend)out.changed++;
  }
  return out;
}
function conflictLens(it){
  const d=it.decisions||{},c=CONFLICT_STATE.choices[it.key]||{},ch=conflictChoice(it.key),rec=it.h.recommend,why=esc(it.h.reason||'');
  if(!Object.keys(d).length)return '';
  const box=side=>d[side]?`<label><input type="checkbox" data-cf-box="${side}" data-cf-n="${it.n}"${(side==='current'?c.cur:c.inc)?' checked':''}> ${esc(d[side].label)}</label>`:'';
  let note;
  if(it.rename&&!ch)note=`<span class="cf-rec todo">⚠ <span class="cf-why">需要你定一个名字——两侧内容都在，页面不替你猜</span></span>`;
  else if(it.rename)note=`<span class="cf-rec">已定名字 <b>${esc(ch==='current'?it.rename.current:it.rename.incoming)}</b> <span class="cf-why">— ${conflictKeepFile(it.u).hunks.length?'剩下的内容冲突交给 AI，随复核结果一起带走':'剩下的交给 AI，随复核结果一起带走'}</span></span>`;
  else if(!rec&&!ch)note=`<span class="cf-rec todo">⚠ <span class="cf-why" title="${why}">${why||'需要人工判断'}</span></span>`;
  else if(!rec)note=`<span class="cf-rec">已选择 <b>${CF_SIDE[ch]}</b> <span class="cf-why" title="${why}">— 无自动推荐（${esc(it.h.rule||'R0')}），这是你的判断</span></span>`;
  else if(ch===rec)note=`<span class="cf-rec">推荐 <b>${CF_SIDE[rec]}</b> <span class="cf-why" title="${why}">— ${why}</span></span>`;
  else if(!ch)note=`<span class="cf-rec">推荐 <b>${CF_SIDE[rec]}</b> <span class="cf-chg">（已取消，待判断）</span> <span class="cf-why" title="${why}">— ${why}</span></span>`;
  else note=`<span class="cf-rec">推荐 <b>${CF_SIDE[rec]}</b> <span class="cf-chg">（已改为 ${CF_SIDE[ch]}）</span> <span class="cf-why" title="${why}">— ${why}</span></span>`;
  return `<div class="cf-lens" data-cf-lens="${it.n}">${box('current')}${box('incoming')}${note}<button type="button" class="cf-cmtlink" data-cf-cmtlink="${it.n}">${CONFLICT_STATE.comments[it.key]?'✎ 备注':'备注'}</button></div>`;
}
// 备注按"决定"挂：名字一条、内容指示一条。一个框扛两个决定，写的人和读的人都会串。
function conflictNoteKey(it,slot){return slot?it.key+'#'+slot:it.key;}
function conflictNoteRow(it,slot,hint,open,need){
  const text=CONFLICT_STATE.comments[conflictNoteKey(it,slot)]||'',token=slot?it.n+':'+slot:String(it.n);
  return `<div class="cf-cmt${open||text?' show':''}${need&&!text?' need':''}" data-cf-cmt="${token}"><span class="cf-ic">✎</span><input data-cf-note="${token}" aria-label="冲突备注" maxlength="500" placeholder="${esc(hint)}" value="${esc(text)}"></div>`;
}
function conflictNote(it){
  const s=CONFLICT_STATE,text=s.comments[it.key]||'',ch=conflictChoice(it.key),rec=it.h.recommend,changed=ch!==rec;
  const hint=it.rename?'为什么留这个名字（可选，AI 会照做）'
    :!rec?'这里需要你的判断，写清怎么合':(changed?'说明改判理由，AI 会照做':'补充说明（可选）');
  return conflictNoteRow(it,'',hint,(!rec&&!it.rename)||(changed&&!it.rename),changed&&!it.rename);
}
function conflictContentNote(it){
  return conflictNoteRow(it,'content','这段内容想怎么解（可选，AI 会照做）',false,false);
}
function conflictBlock(it){return conflictBlockLines(it.f.path,it.h,'cf-i'+it.n);}
function conflictBlockLines(path,h,anchor){
  const d=CONFLICT_STATE.data;let n=h.line,html='';
  html+=`<div class="cf-ln cur"${anchor?` id="${anchor}"`:''}><span class="cf-no">${n++}</span><span class="cf-tx">&lt;&lt;&lt;&lt;&lt;&lt;&lt; ${esc(d.sides.main.ref)} (Current change · 主目录)</span></div>`;
  for(const line of h.ours)html+=`<div class="cf-ln cur"><span class="cf-no">${n++}</span><span class="cf-tx">${diffCode(line,path)}</span></div>`;
  html+=`<div class="cf-ln sep"><span class="cf-no">${n++}</span><span class="cf-tx">=======</span></div>`;
  for(const line of h.theirs)html+=`<div class="cf-ln inc"><span class="cf-no">${n++}</span><span class="cf-tx">${diffCode(line,path)}</span></div>`;
  html+=`<div class="cf-ln inc"><span class="cf-no">${n++}</span><span class="cf-tx">&gt;&gt;&gt;&gt;&gt;&gt;&gt; ${esc(d.sides.task.ref)} (Incoming change · 任务分支)</span></div>`;
  return html;
}
function conflictCtx(row,path,extra){
  let n=row.line,html='';
  for(const line of row.lines)html+=`<div class="cf-ln ctx${extra?' '+extra:''}"><span class="cf-no">${n++}</span><span class="cf-tx">${diffCode(line,path)}</span></div>`;
  return html;
}
function conflictFoldKey(ri,mi){return CONFLICT_STATE.file+':'+(mi||0)+':'+ri;}
function conflictRenderedFiles(u){return u.rename?[conflictKeepFile(u)]:u.files;}
function conflictFoldable(u){
  const out=[];
  conflictRenderedFiles(u).forEach(f=>{
    const mi=u.files.indexOf(f);
    (f.rows||[]).forEach((row,ri)=>{
      if(row.kind==='fold'&&row.count>0&&(row.lines||[]).length===row.count)out.push({ri,mi});
    });
  });
  return out;
}
function conflictFold(row,ri,path,mi,extra){
  const key=conflictFoldKey(ri,mi),open=CONFLICT_STATE.expanded[key];
  if(open)return `<div class="cf-ln cf-fold" role="button" tabindex="0" data-cf-fold="${ri}" data-cf-member="${mi||0}"><span class="cf-no">⌃</span><span class="cf-tx">⌃ 收起这 ${row.count} 行</span></div>`+conflictCtx(row,path,extra);
  const usable=(row.lines||[]).length===row.count&&row.count>0;
  return `<div class="cf-ln cf-fold"${usable?` role="button" tabindex="0" data-cf-fold="${ri}" data-cf-member="${mi||0}"`:''}><span class="cf-no">⋯</span><span class="cf-tx">⋯ ${row.count} 行未变更${usable?'（点击展开）':'（超出页面预算，用右上角「查看冲突原文」看完整文件）'}</span></div>`;
}
function conflictBanner(f){
  const messages=(f.messages||[]).filter(m=>m!=='Auto-merging');
  if(f.hunks.length||!messages.length)return '';
  const kept=f.file_side==='incoming'?'Incoming（任务分支）':'Current（主目录）';
  const gone=f.file_side==='incoming'?'Current（主目录）':'Incoming（任务分支）';
  const tail=f.file_side&&f.versions&&f.versions['1']&&!(f.versions['2']&&f.versions['3'])
    ? `在 ${gone} 被删除，在 ${kept} 被修改。下面显示的是${f.file_side==='incoming'?'任务分支':'主目录'}当前内容。`
    : '这是文件级冲突，页面只展示合并树里留存的一侧内容。';
  return `<div class="cf-banner"><b>${esc(messages.join(' · '))}</b> · <span class="cf-mono">${esc(f.path)}</span> ${esc(tail)}</div>`;
}
// Git 消息里是 40 位裸 SHA，读的人认不出那是哪一侧；换成页面上一直在用的那两个称呼。
function conflictReadableMessage(text){
  const d=CONFLICT_STATE.data;
  return String(text||'')
    .split(d.sides.main.sha).join('主目录 '+d.sides.main.ref+'@'+d.sides.main.sha.slice(0,8))
    .split(d.sides.task.sha).join('任务分支 '+d.sides.task.ref+'@'+d.sides.task.sha.slice(0,8));
}
function conflictManualText(f){
  const rename=conflictRenameGroup(f),path=esc(f.path);
  if(f.restricted)return['这个路径不在阅读器的可读范围内（以 . 开头或越出仓库），页面不展示它的内容。',
                         '在任务 worktree 里直接打开这个文件解决冲突，回来点底栏「重新计算」。'];
  if(f.truncated)return['文件太大，页面只显示了其中一部分，看不全就没法安全地替你取舍。',
                        '在任务 worktree 里直接编辑这个文件解决冲突，回来点底栏「重新计算」。'];
  if(rename&&rename.kind==='CONFLICT (rename/rename)'&&rename.base&&rename.current&&rename.incoming)
    return[`同一个文件 ${esc(rename.base)}，主目录改名成 ${esc(rename.current)}，任务分支改名成 ${esc(rename.incoming)}。`,
           `想好留哪个名字：在任务 worktree 里用 git mv / git rm 去掉多余的那个，git add 之后回来点底栏「重新计算」。`];
  if(rename&&/rename\/delete/.test(rename.kind))
    return[`${esc(rename.base||f.path)} 在一侧被改名成 ${esc(rename.current||rename.incoming||f.path)}，在另一侧被删除。`,
           '决定这个文件还要不要：要就 git add 保留改名后的路径，不要就 git rm 删掉，回来点底栏「重新计算」。'];
  if((f.messages||[]).some(m=>/file\/directory|distinct types/.test(m)))
    return[`${path} 在两侧一个是文件、一个是目录（或类型不同），同一个路径放不下两种东西。`,
           '在任务 worktree 里给其中一侧换个路径或删掉，git add 之后回来点底栏「重新计算」。'];
  return[conflictReadableMessage(rename?rename.message:((CONFLICT_STATE.data.messages||[]).find(m=>(m.paths||[]).includes(f.path))||{}).message)||('Git 无法自动合并 '+f.path+'。'),
         '在任务 worktree 里手工解决这个文件的冲突，git add 之后回来点底栏「重新计算」。'];
}
// 不给勾选框的文件只出一块提示：这是什么冲突 + 需要怎么处理。为什么页面做不了取舍
// 是实现细节，用户不需要读。
function conflictManualNotice(f){
  const head=f.restricted?'路径不在阅读器可读范围':f.truncated?'文件内容已截断'
    :(f.messages||[]).filter(m=>m!=='Auto-merging').join(' · ')||'Git 无法自动合并';
  const [what,how]=conflictManualText(f);
  return `<div class="cf-banner cf-notice"><div class="cf-notice-head">${CF_MARK.manual}<b>需人工处理</b> · ${esc(head)} · <span class="cf-mono">${esc(f.path)}</span></div>`
    +`<div class="cf-notice-v">${what}</div>`
    +`<div class="cf-notice-row"><span class="cf-notice-k">需要怎么处理</span><span class="cf-notice-v">${how}</span></div></div>`;
}
// 页面不写文件：定了名字只生成命令，由用户在任务 worktree 里执行。
// `pins conflict apply` 会在任务 worktree 里打开这次合并（--no-commit --no-ff），未决路径留在
// index 里；重命名收尾就跑在那个合并里。本次没有别的取舍时，得自己先把合并打开。
function conflictRenameCommands(it){
  const g=it.rename,ch=conflictChoice(it.key);
  if(!ch)return null;
  const keep=ch==='current'?g.current:g.incoming;
  const drop=(g.paths||[]).filter(p=>p!==keep);
  const kf=conflictKeepFile(it.u),lines=['git add -- '+conflictQuote(keep)];
  if(drop.length)lines.push('git rm -f -- '+drop.map(conflictQuote).join(' '));
  return {keep,lines,markers:!!(kf&&kf.hunks.length)};
}
function conflictHasTakes(){
  return conflictItems().some(it=>!it.rename&&it.decidable&&conflictChoice(it.key));
}
function conflictRenameBlock(it){
  const cmd=conflictRenameCommands(it);
  if(!cmd)return '';
  // 一个带「复制命令」按钮的代码块看起来就是"等你去跑"。这里其实什么都不用你做：
  // 命令会随复核结果一起交给 AI。默认收成一行回执，想看再展开。
  const open=!!CONFLICT_STATE.showCmd[it.key];
  const done=`已安排好 ${cmd.lines.length} 条 git 命令，随「复制复核结果」交给 AI 执行`
    +(cmd.markers?'，它会连同文件里的内容冲突一起解':'')+'——你不用自己跑。';
  return `<div class="cf-cmd${open?' open':''}" data-cf-cmd="${it.n}"><div class="cf-cmd-head">`
    +`<span class="cf-cmd-ok" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M3 8.4l3.2 3.2L13 4.8"/></svg></span>`
    +`<span>${esc(done)}</span>`
    +`<button type="button" class="cf-cmd-toggle" data-cf-showcmd="${it.n}">${open?'收起命令':'查看命令'}</button>`
    +(open?`<button type="button" class="cf-cmd-toggle" data-cf-copycmd="${it.n}">复制</button>`:'')
    +`</div><pre${open?'':' hidden'}>${esc(cmd.lines.join('\n'))}</pre></div>`;
}
function conflictFileRows(f,items,mi,extra){
  let html='';
  (f.rows||[]).forEach((row,ri)=>{
    if(row.kind==='conflict'){
      const it=items.find(x=>x.f===f&&!x.rename&&x.h&&x.h.index===row.index),h=f.hunks.find(x=>x.index===row.index);
      if(it)html+=conflictLens(it)+conflictBlock(it)+conflictNote(it);
      else if(h)html+=conflictBlockLines(f.path,h,'');  // 重命名组里的内容冲突只读展示
    }else if(row.kind==='fold')html+=conflictFold(row,ri,f.path,mi,extra);
    else html+=conflictCtx(row,f.path,extra);
  });
  return html;
}
function conflictRenameEditor(u,items){
  const g=u.rename,it=items[0],kf=conflictKeepFile(u),mi=u.files.indexOf(kf);
  // 名字和内容是两件独立的事，写成一长句会被读漏——内容也冲突时明确摆成两步。
  const steps=kf.hunks.length
    ? `<ol class="cf-steps"><li><b>名字</b>：在下面勾一个，这一步只有你能定。</li>`
      +`<li><b>内容</b>：两侧还改了同一段。代码上方那组勾选框是给 AI 的指示——勾哪一侧它就取哪一侧，`
      +`勾两个 = 两边都要，都不勾 = 它自己判断。它不是普通冲突的 <code>--take</code>：Git 把这处记成`
      +`"两个新文件"，没有可靠的取舍入口，所以由 AI 照你的指示改文件。</li></ol>`
    : `<div class="cf-notice-v">两个路径的内容相同，只要定一个名字。</div>`;
  let html=`<div class="cf-banner cf-notice" id="cf-i${it.n}"><div class="cf-notice-head">${CF_MARK.manual}<b>${esc(g.kind)}</b> · <span class="cf-mono">${esc(u.name)}</span></div>`
    +`<div class="cf-notice-v">${conflictManualText(u.files[0])[0]}</div>${steps}</div>`;
  html+=conflictLens(it)+conflictNote(it)+conflictRenameBlock(it);
  html+=`<div class="cf-member"><span class="cf-mono">${esc(kf.path)}</span><span>· Git 把两侧内容三方合并后写进了两个新路径，两边一模一样，这里只展示一次${kf.hunks.length?'；下面这组勾选框是给 AI 的内容指示':''}</span></div>`;
  if(kf.hunks.length)html+=conflictContentLens(it);
  html+=conflictFileRows(kf,items,mi,'');
  return html;
}
function conflictEditor(){
  const s=CONFLICT_STATE,d=s.data,u=conflictUnits()[s.file],items=conflictItems().filter(x=>x.ui===s.file);
  if(!u)return '';
  if(u.rename)return conflictRenameEditor(u,items);
  const f=u.files[0],decidable=!!Object.keys(f.decisions||{}).length;
  let html='';
  if(!decidable)html+=conflictManualNotice(f);
  else{
    if(f.binary&&!f.hunks.length)html+='<p class="cf-manual">二进制文件不展示内容，只能整份取舍：勾 Accept current 保留主目录那一份，勾 Accept incoming 换成任务分支那一份。</p>';
    else if(f.submodule)html+='<p class="cf-manual">子模块冲突按 gitlink 整体取舍，不展示内容：勾哪一侧，就把子模块指针换成那一侧的提交。</p>';
    html+=conflictBanner(f);
  }
  if(!f.hunks.length){
    const it=items[0];
    if(it&&decidable)html+=conflictLens(it);
    html+=`<div id="cf-i${it?it.n:0}">`;
    (f.rows||[]).forEach((row,ri)=>{
      html+=row.kind==='fold'?conflictFold(row,ri,f.path,0):conflictCtx(row,f.path,f.file_side==='incoming'?'inc':'cur');
    });
    html+='</div>';
    if(it&&decidable)html+=conflictNote(it);
    return html;
  }
  return html+conflictFileRows(f,items,0,'');
}
function conflictTreeRows(){
  const d=CONFLICT_STATE.data,rows=[{dir:true,name:d.repo.name,depth:0}],seen=new Set();
  conflictUnits().forEach((u,ui)=>{
    const parts=u.path.split('/');
    parts.slice(0,-1).forEach((name,i)=>{
      const key=parts.slice(0,i+1).join('/');
      if(seen.has(key))return;
      seen.add(key);rows.push({dir:true,name,depth:i+1});
    });
    rows.push({ui,name:u.name,depth:parts.length,title:(u.rename?u.rename.paths:[u.path]).join('\n')});
  });
  return rows;
}
function conflictReceipt(){
  const s=CONFLICT_STATE,d=s.data,items=conflictItems(),stats=conflictStats();
  const width=Math.max(0,...items.map(it=>(it.rename?it.u.name:it.key).length))+2,lines=[],cmd=[],shell=[],markers=[];
  for(const it of items){
    const label=it.rename?it.u.name:it.key;
    if(!it.decidable){lines.push(label.padEnd(width)+'需人工处理'.padEnd(14)+'→ 页面不提供取舍');continue;}
    const ch=conflictChoice(it.key);
    if(it.rename){
      const keep=ch&&(ch==='current'?it.rename.current:it.rename.incoming);
      lines.push(label.padEnd(width)+'重命名冲突'.padEnd(14)+'→ '+(keep?'留 '+keep:'待判断'));
      const built=conflictRenameCommands(it);
      if(built){
        shell.push(...built.lines);
        if(built.markers){
          const want=conflictContentChoice(it.key),why=s.comments[it.key+'#content'];
          lines.push('   ↳ 内容：'+(want?CF_CONTENT_TEXT[want]:'用户未指定，由你判断'));
          if(why)lines.push('   ↳ 内容说明：'+why);
          markers.push(built.keep+' —— '+(want?CF_CONTENT_TEXT[want]:'用户未指定，你判断')+(why?'；'+why:''));
        }
      }
    }else{
      const mid=it.h.recommend?'推荐 '+it.h.recommend:'无推荐('+(it.h.rule||'R0')+')';
      lines.push(label.padEnd(width)+mid.padEnd(16)+'→ '+(!ch?'待判断':ch===it.h.recommend?'采纳':(it.h.recommend?'改为 ':'选择 ')+ch));
      if(ch)cmd.push('--take '+conflictQuote(it.key+'='+it.decisions[ch].take));
    }
    const note=s.comments[it.key];
    if(note)lines.push('   ↳ '+note);
    else if(!it.rename&&ch&&it.h.recommend&&ch!==it.h.recommend)lines.push('   ↳ ⚠ 未说明改判理由');
  }
  const head='[pins conflict review] '+d.task.id+' · 冲突树 '+d.conflict_tree.slice(0,8)+'\n'
    +'Current '+d.sides.main.ref+'@'+d.sides.main.sha.slice(0,8)+'  ←  Incoming '+d.sides.task.ref+'@'+d.sides.task.sha.slice(0,8)+'\n'
    +'采用推荐 '+(stats.done-stats.changed-stats.renamed)+' · 改判 '+stats.changed
    +(stats.renamed?' · 定名字 '+stats.renamed:'')+' · 待判断 '+stats.todo
    +(stats.manual?' · 需人工处理 '+stats.manual:'')+'\n\n';
  let out=head+lines.join('\n');
  if(cmd.length)out+='\n\npins conflict apply '+d.task.id+' --expect '+d.fingerprint+' \\\n  '+cmd.join(' \\\n  ');
  if(shell.length){
    // 页面只能记录决定；重命名要改的是路径，只能由执行者按顺序在任务 worktree 里跑。
    const steps=['# 页面不能替你执行的部分，请在任务 worktree 里按顺序做：'];
    let no=1;
    if(cmd.length)steps.push('# '+no+++') 先执行上面的 pins conflict apply —— 它会打开这次合并，把未决路径留在 index 里');
    else steps.push('# '+no+++') 先打开这次合并（本次没有别的取舍，要自己开）：\ngit merge --no-commit --no-ff '+d.sides.main.sha);
    if(markers.length)steps.push('# '+no+++') 解决冲突标记（<<<<<<< / >>>>>>>）：\n'
      +markers.map(m=>'#    '+m).join('\n'));
    steps.push('# '+no+++') 定下文件名：\n'+shell.join('\n'));
    out+='\n\n'+steps.join('\n');
  }
  return out;
}
function conflictUpdate(){
  const s=CONFLICT_STATE,d=s.data,stats=conflictStats(),units=conflictUnits();
  // 计数是全局的，用户却对着当前这一屏读它——不点名是哪一处，"我明明勾完了"就成了错觉。
  const pending=conflictItems().filter(it=>it.decidable&&!conflictChoice(it.key));
  const first=pending[0]&&(pending[0].rename?pending[0].u.name:pending[0].key);
  const where=!first?'':stats.todo===1?`：${first}`:`，第一处是 ${first}`;
  units.forEach((u,ui)=>{
    const badge=document.querySelector(`[data-cf-badge="${ui}"]`),per=stats.per[ui]||{total:0,done:0,manual:0};
    if(!badge)return;
    // 绿勾的含义只有一个：**你能定的都定完了**。重命名组里内容还要 AI 去改文件，但那不是你的
    // 待办——按你的指示做而已，所以名字定了就该打勾。⚠ 只留给页面压根没给你可定东西的文件。
    const rest=u.rename&&conflictKeepFile(u).hunks.length;
    const manual=per.manual===per.total&&per.total>0,done=per.done===per.total;
    badge.className='cf-badge'+(manual?' todo':done?' ok':per.done?' todo':'');
    const text=u.rename?'重命名':u.files[0].kind+(u.files[0].hunks.length?' · '+u.files[0].hunks.length:'');
    badge.innerHTML=esc(text)+(manual?CF_MARK.manual:done?CF_MARK.done:'');
    badge.title=(u.rename?u.rename.kind:u.files[0].kind_label)
      +(manual?' · 需人工处理：页面不提供取舍'
        :done?' · 已复核：'+per.total+' 处都已定下'+(rest?'（文件里的内容冲突由 AI 按你的指示解）':'')
        :' · 还有 '+(per.total-per.done)+' 处待判断');
  });
  document.querySelectorAll('[data-cf-file]').forEach(n=>{
    const active=Number(n.dataset.cfFile)===s.file;
    n.classList.toggle('sel',active);
    if(active)n.setAttribute('aria-current','true');else n.removeAttribute('aria-current');
  });
  // 「第几处 / 共几处」是一个读数，拆成两枚胶囊只会让人以为是两个指标。
  const at=document.getElementById('cf-at'),copy=document.getElementById('cf-copy');
  if(at)at.textContent=Math.min(s.current+1,stats.total||1)+' / '+stats.total;
  // 数字上色只在它真的有话说的时候：0 一律中性，绿色的"已复核 0"和琥珀的"待判断 0"都是噪音。
  for(const [id,value,tone] of [['cf-done',stats.done,'ok'],
                                ['cf-todo',stats.todo,'todo'],['cf-changed',stats.changed,'chg']]){
    const node=document.getElementById(id);
    if(!node)continue;
    node.textContent=String(value);
    node.className='cf-num'+(value&&tone?' '+tone:'');
  }
  const manual=document.getElementById('cf-manual-wrap');
  if(manual){manual.hidden=!stats.manual;manual.querySelector('b').textContent=String(stats.manual);}
  if(copy){
    // 灰掉的按钮只会让人以为坏了：待判断时改成一个能把你带到那一处的按钮。
    const blocked=stats.todo>0;
    copy.classList.toggle('pri',!blocked);
    copy.classList.toggle('todo',blocked);
    copy.textContent=blocked?'还有 '+stats.todo+' 处待判断 →':(s.copied?'✓ 已复制复核结果':'复制复核结果');
    copy.title=blocked?'点一下跳到'+(first?first+' 那一处':'第一处还没定的冲突'):'把勾选、备注和命令一起复制，粘回对话';
  }
  // 「我现在该干嘛」比任何说明都重要：三步固定摆着，当前那步高亮并给一句具体动作。
  const step=stats.todo>0?1:(s.copied?3:2);
  document.querySelectorAll('[data-cf-step]').forEach(node=>{
    const n=Number(node.dataset.cfStep);
    node.classList.toggle('on',n===step);
    node.classList.toggle('done',n<step);
  });
  const now=document.getElementById('cf-guide-now');
  if(now)now.innerHTML=step===1?esc(`还有 ${stats.todo} 处没定${where} —— 点右下角那个按钮跳过去`)
    :step===2?'都定完了 —— 点右下角「复制复核结果」'
    :CF_MARK.done+'已复制 —— 粘到对话里发给 AI，它会执行命令、跑测试、提交';
  document.querySelector('[data-cf-step="3"] b')?.classList.toggle('checked',step===3);
  const receipt=document.querySelector('.cf-receipt');
  if(receipt)receipt.textContent=conflictReceipt();
  const tab=document.getElementById('cf-tab-pill'),unit=units[s.file];
  if(tab&&unit)tab.textContent=(unit.rename?1:(unit.files[0].hunks.length||1))+' conflict'+((unit.rename?1:(unit.files[0].hunks.length||1))===1?'':'s');
  document.getElementById('cf-count').textContent=stats.total+' conflict'+(stats.total===1?'':'s');
}
function conflictBindEditor(){
  const s=CONFLICT_STATE,code=document.querySelector('.cf-code');
  if(!code)return;
  code.querySelectorAll('[data-cf-box]').forEach(box=>box.onchange=()=>{
    const it=conflictItems()[Number(box.dataset.cfN)],side=box.dataset.cfBox;
    if(!it)return;
    s.current=it.n;
    const choice=s.choices[it.key]=s.choices[it.key]||{cur:false,inc:false};
    choice[side==='current'?'cur':'inc']=box.checked;
    // 文件级和重命名组都不存在「两者都要」：后勾的生效。
    if(!it.decisions.both&&choice.cur&&choice.inc)choice[side==='current'?'inc':'cur']=false;
    s.copied=false;
    conflictRefreshItem(it.n,side);
  });
  const noteTarget=token=>{
    const [n,slot]=String(token).split(':'),it=conflictItems()[Number(n)];
    return it&&{it,key:conflictNoteKey(it,slot||'')};
  };
  code.querySelectorAll('[data-cf-cmtlink]').forEach(link=>link.onclick=()=>{
    const row=code.querySelector(`[data-cf-cmt="${link.dataset.cfCmtlink}"]`);
    if(!row)return;
    row.classList.toggle('show');
    if(row.classList.contains('show'))row.querySelector('input').focus();
  });
  code.querySelectorAll('[data-cf-note]').forEach(input=>input.oninput=()=>{
    const target=noteTarget(input.dataset.cfNote);
    if(!target)return;
    s.comments[target.key]=input.value.trim();
    input.closest('.cf-cmt').classList.remove('need');
    const link=code.querySelector(`[data-cf-cmtlink="${input.dataset.cfNote}"]`);
    if(link)link.textContent=s.comments[target.key]?'✎ 备注':'备注';
    conflictUpdate();
  });
  code.querySelectorAll('[data-cf-cbox]').forEach(box=>box.onchange=()=>{
    const it=conflictItems()[Number(box.dataset.cfN)];
    if(!it)return;
    const choice=s.content[it.key]=s.content[it.key]||{cur:false,inc:false};
    choice[box.dataset.cfCbox==='current'?'cur':'inc']=box.checked;
    s.copied=false;
    conflictRenderEditor();
    document.querySelector(`[data-cf-clens="${it.n}"] [data-cf-cbox="${box.dataset.cfCbox}"]`)?.focus();
  });
  code.querySelectorAll('[data-cf-showcmd]').forEach(btn=>btn.onclick=()=>{
    const it=conflictItems()[Number(btn.dataset.cfShowcmd)];
    if(!it)return;
    s.showCmd[it.key]=!s.showCmd[it.key];
    conflictRenderEditor();
  });
  code.querySelectorAll('[data-cf-copycmd]').forEach(btn=>btn.onclick=async()=>{
    const text=btn.closest('.cf-cmd').querySelector('pre').textContent;
    try{await navigator.clipboard.writeText(text);toast('✓ 已复制命令 · 在任务 worktree 里执行');}
    catch(_){toast('⚠ 复制失败，请手动选中命令复制');}
  });
  code.querySelectorAll('[data-cf-fold]').forEach(row=>{
    const toggle=()=>{const key=conflictFoldKey(row.dataset.cfFold,row.dataset.cfMember);s.expanded[key]=!s.expanded[key];conflictRenderEditor();};
    row.onclick=toggle;
    row.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();toggle();}};
  });
}
function conflictRefreshItem(n,side){
  const s=CONFLICT_STATE,it=conflictItems()[n],code=document.querySelector('.cf-code');
  if(!it||!code)return;
  // 重命名组的命令块跟着勾选变，整块重画最省事；焦点随后还回刚才那个勾选框。
  if(it.rename)conflictRenderEditor();
  else{
    const lens=code.querySelector(`[data-cf-lens="${n}"]`),note=code.querySelector(`[data-cf-cmt="${n}"]`);
    if(lens)lens.outerHTML=conflictLens(it);
    if(note)note.outerHTML=conflictNote(it);
    conflictBindEditor();conflictUpdate();
  }
  if(!side)return;
  // 改判要立刻能写理由；其余情况把焦点还给刚才那个勾选框，键盘操作不掉焦点。
  const ch=conflictChoice(it.key),body=document.querySelector('.cf-code');
  const target=!it.rename&&ch&&ch!==it.h.recommend?body.querySelector(`[data-cf-note="${n}"]`)
                                                  :body.querySelector(`[data-cf-lens="${n}"] [data-cf-box="${side}"]`);
  target?.focus();
}
function conflictRenderEditor(){
  const s=CONFLICT_STATE,d=s.data,u=conflictUnits()[s.file];
  if(!u)return;
  const parts=u.path.split('/');
  document.getElementById('cf-tab-name').textContent=u.rename?u.name:u.path;
  const folds=conflictFoldable(u),allOpen=folds.length&&folds.every(({ri,mi})=>s.expanded[conflictFoldKey(ri,mi)]);
  document.getElementById('cf-crumb').innerHTML=[d.repo.name,...parts.slice(0,-1),u.rename?u.name:parts[parts.length-1]].map((part,i,all)=>
    `<span>${esc(part)}</span>`+(i<all.length-1?'<span class="cf-sep">›</span>':'')).join('')
    +(folds.length?`<button type="button" class="cf-crumb-act" id="cf-expand">${allOpen?'收起未变更的行':'展开整个文件'}</button>`:'');
  DIFF_CODE_CACHE.clear();
  document.querySelector('.cf-code').innerHTML=conflictEditor();
  const expand=document.getElementById('cf-expand');
  if(expand)expand.onclick=()=>{
    for(const {ri,mi} of folds)s.expanded[conflictFoldKey(ri,mi)]=!allOpen;
    conflictRenderEditor();
  };
  conflictBindEditor();conflictUpdate();
}
function conflictJump(index){
  const s=CONFLICT_STATE,items=conflictItems();
  if(!items.length)return;
  s.current=(index+items.length)%items.length;
  const it=items[s.current];
  if(it.ui!==s.file){s.file=it.ui;conflictRenderEditor();}else conflictUpdate();
  document.getElementById('cf-i'+it.n)?.scrollIntoView({block:'center'});
}
function renderConflict(){
  const s=CONFLICT_STATE,d=s.data,root=document.getElementById('docOverlay'),body=root.querySelector('.doc-content');
  if(d.clean){body.innerHTML=`<div class="cf-empty"><b>冲突已消失</b><p>主目录 HEAD：${esc(d.sides.main.sha.slice(0,8))}，当前可以无冲突合并。</p><p>需要结束任务时执行 <code>pins done ${esc(d.task.id)}</code></p></div>`;return;}
  // 目录级冲突不落到具体文件上，只有 Git 消息可展示。
  if(!d.files.length){body.innerHTML=`<div class="cf-empty"><b>存在目录级冲突</b><p>没有可逐块取舍的文件，请核对 Git 消息后在任务 worktree 人工处理。</p><pre class="cf-receipt">${esc(d.messages.map(m=>m.message).join('\n'))}</pre></div>`;return;}
  const units=conflictUnits();
  body.innerHTML=`<div class="cf-app">`
    +`<div class="cf-title"><b>合并冲突</b>`
    +`<span class="cf-mono">主目录 ${esc(d.sides.main.ref)}@${esc(d.sides.main.sha.slice(0,8))}</span><span>← Current</span>`
    +`<span class="cf-bar">|</span>`
    +`<span class="cf-mono">任务分支 ${esc(d.sides.task.ref)}@${esc(d.sides.task.sha.slice(0,8))}</span><span>← Incoming</span>`
    +`<span class="cf-count" id="cf-count"></span></div>`
    +`<div class="cf-body"><div class="cf-explorer"><div class="cf-sect"><span class="cf-chev">▾</span>冲突文件 <span class="cf-n">${units.length} file${units.length===1?'':'s'}</span></div>`
    +conflictTreeRows().map(row=>row.dir
      ? `<div class="cf-row" style="padding-left:${8+row.depth*16}px"><span class="cf-chev">▾</span><span class="cf-name">${esc(row.name)}</span></div>`
      : `<div class="cf-row cf-file-row" role="button" tabindex="0" data-cf-file="${row.ui}" title="${esc(row.title)}" style="padding-left:${20+row.depth*16}px"><span class="cf-name">${esc(row.name)}</span><span class="cf-badge" data-cf-badge="${row.ui}"></span></div>`).join('')
    +`</div><div class="cf-editor"><div class="cf-tabs"><div class="cf-tab"><span class="cf-tab-name" id="cf-tab-name"></span><span class="cf-pill" id="cf-tab-pill"></span></div></div>`
    +`<div class="cf-crumb" id="cf-crumb"></div><div class="cf-code"></div></div></div>`
    +`<div class="cf-foot"><span class="cf-warn">⚠</span><span class="cf-stat">冲突 <b class="cf-num" id="cf-at">1 / 0</b></span>`
    +`<span class="cf-stat">已复核 <b class="cf-num" id="cf-done">0</b> · 待判断 <b class="cf-num" id="cf-todo">0</b> · 改判 <b class="cf-num" id="cf-changed">0</b></span>`
    +`<span class="cf-stat" id="cf-manual-wrap" hidden>需人工处理 <b class="cf-num">0</b></span>`
    +`<span class="cf-acts"><button type="button" class="cf-btn" id="cf-prev">Prev</button><button type="button" class="cf-btn" id="cf-next">Next</button>`
    +`<button type="button" class="cf-btn" id="cf-refresh">重新计算</button><button type="button" class="cf-btn pri" id="cf-copy">复制复核结果</button></span></div>`
    +`<div class="cf-guide"><span class="cf-step" data-cf-step="1"><b>1</b>逐处定取舍</span>`
    +`<span class="cf-step" data-cf-step="2"><b>2</b>复制复核结果</span>`
    +`<span class="cf-step" data-cf-step="3"><b>3</b>粘回对话，让 AI 执行</span>`
    +`<span class="cf-guide-now" id="cf-guide-now"></span></div>`
    +`<pre class="cf-receipt" hidden></pre></div>`;
  body.querySelectorAll('[data-cf-file]').forEach(node=>{
    const open=()=>{const ui=Number(node.dataset.cfFile);
      s.file=ui;s.current=conflictItems().findIndex(x=>x.ui===ui);
      conflictRenderEditor();document.querySelector('.cf-code').scrollTop=0;};
    node.onclick=open;
    node.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}};
  });
  document.getElementById('cf-prev').onclick=()=>conflictJump(s.current-1);
  document.getElementById('cf-next').onclick=()=>conflictJump(s.current+1);
  document.getElementById('cf-refresh').onclick=()=>openConflictView(s.src,true);
  document.getElementById('cf-copy').onclick=async()=>{
    const stats=conflictStats();
    if(stats.todo>0){
      const first=conflictItems().find(it=>it.decidable&&!conflictChoice(it.key));
      if(first)conflictJump(first.n);
      toast('还有 '+stats.todo+' 处没定，定完才能生成完整的复核结果');
      return;
    }
    try{await navigator.clipboard.writeText(conflictReceipt());s.copied=true;conflictUpdate();toast('✓ 已复制复核结果 · 粘回对话即可');}
    catch(_){toast('⚠ 复制失败，请在导出的 HTML 里选中复核结果复制');}
  };
  conflictRenderEditor();
  root.style.setProperty('--df-head-height',root.querySelector('.doc-head').getBoundingClientRect().height+'px');
}
async function openConflictView(src,refresh=false){
  const s=CONFLICT_STATE,root=document.getElementById('docOverlay'),body=root.querySelector('.doc-content');
  diffStopVisits();DIFF_STATE.scrollObserver?.disconnect();DIFF_STATE.data=null;root.classList.remove('df-sidebar-hidden','df-nowrap');root.classList.add('show','diff','conflict');body.classList.remove('d-md','d-csv');root.querySelector('.doc-scroll').onscroll=null;
  s.src=src;
  root.querySelector('.doc-title-name').textContent='冲突';renderDocumentBreadcrumb(root,documentReturnHref(QS.get('from')||'')||`/?task=${src.split('/')[2]}`);
  readerRawLink(root,src,'查看冲突原文');root.querySelector('.doc-reveal-current').onclick=async()=>{const r=await api('/api/reveal-reader-document',{resource:src});toast((r.ok?'✓ ':'⚠ ')+r.msg);};
  const modes=root.querySelector('.df-controls');
  if(modes){const spacer=document.createElement('span');spacer.className='doc-spacer';modes.replaceWith(spacer);}
  root.querySelector('.doc-export').disabled=true;body.innerHTML='<div class="doc-loading">正在计算当前冲突…</div>';
  try{const r=await fetch(conflictApi(src)),data=await r.json();if(!r.ok&&!data.clean)throw Error(data.msg||'冲突读取失败');
    const changed=s.data?.fingerprint!==data.fingerprint;
    s.data=data;
    if(changed){s.file=0;s.current=0;conflictSeed();if(refresh)toast('冲突现场已变化，已按最新推荐重置勾选');}
    document.title=`冲突 · ${data.task.title} · Pins`;renderConflict();root.querySelector('.doc-export').disabled=false;
  }catch(e){s.data=null;body.innerHTML=`<div class="doc-error">${esc(e.message)}</div>`;}
}
window.addEventListener('keydown',e=>{
  const s=CONFLICT_STATE;if(!s.data||s.data.clean||!document.getElementById('docOverlay').classList.contains('conflict')||e.metaKey||e.ctrlKey||e.altKey)return;
  // 勾选框不是"正在打字"：点完一个框后 j/k/1/2/3 还得能用，只有备注输入框才让位。
  const tag=e.target.tagName,box=tag==='INPUT'&&e.target.type==='checkbox';
  if(tag==='TEXTAREA'||tag==='SELECT'||(tag==='INPUT'&&!box))return;
  if((tag==='BUTTON'||box||e.target.getAttribute?.('role')==='button')&&e.key===' ')return;
  if(['j','k','1','2','3',' ','Escape'].includes(e.key))e.preventDefault();
  if(e.key==='j'||e.key==='k')conflictJump(s.current+(e.key==='j'?1:-1));
  if(['1','2','3'].includes(e.key)){
    const it=conflictItems()[s.current];
    if(it&&it.decidable){
      const choice=s.choices[it.key]=s.choices[it.key]||{cur:false,inc:false};
      if(e.key==='3'&&it.decisions.both){choice.cur=choice.inc=!(choice.cur&&choice.inc);}
      else if(e.key!=='3'){
        const side=e.key==='1'?'cur':'inc';
        if(it.decisions[e.key==='1'?'current':'incoming']){
          choice[side]=!choice[side];
          if(!it.decisions.both&&choice.cur&&choice.inc)choice[side==='cur'?'inc':'cur']=false;
        }
      }
      if(it.ui!==s.file){s.file=it.ui;conflictRenderEditor();}else conflictRefreshItem(it.n,null);
    }
  }
  if(e.key===' ')document.querySelector('#docOverlay .cf-code')?.scrollBy({top:innerHeight*.8*(e.shiftKey?-1:1)});
  if(e.key==='Escape')location.href='/?task='+s.data.task.id;
});

let PDF_OBJECT_URL="",PDF_VIEW=null,PDF_COMPONENTS_PROMISE=null,DOCUMENT_VIEW_SEQUENCE=0;
const PDFJS_BASE='/vendor/pdfjs-6.3.289/';
function stopPdfRendering(){
  const state=PDF_VIEW;PDF_VIEW=null;
  if(!state)return;
  state.resize?.disconnect();
  state.viewer?.setDocument(null);
  state.abort.abort();
  state.loading?.destroy().catch(()=>{});
}
function loadPdfComponents(){
  if(!PDF_COMPONENTS_PROMISE){
    const link=document.createElement('link');link.rel='stylesheet';link.href=PDFJS_BASE+'pdf_viewer.css';
    const styleReady=new Promise((resolve,reject)=>{link.onload=resolve;link.onerror=()=>reject(new Error('PDF 样式加载失败，请刷新重试'));});
    document.head.appendChild(link);
    PDF_COMPONENTS_PROMISE=Promise.all([
      import(PDFJS_BASE+'pdf.min.mjs').then(async api=>{
        api.GlobalWorkerOptions.workerSrc=PDFJS_BASE+'pdf.worker.min.mjs';
        return {api,components:await import(PDFJS_BASE+'pdf_viewer.mjs')};
      }),styleReady,
    ]).then(([modules])=>modules).catch(error=>{link.remove();PDF_COMPONENTS_PROMISE=null;throw error;});
  }
  return PDF_COMPONENTS_PROMISE;
}
async function renderPdfDocument(blob,body,sequence){
  const {api,components}=await loadPdfComponents();
  if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
  const data=new Uint8Array(await blob.arrayBuffer());
  if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
  const state={abort:new AbortController()};PDF_VIEW=state;
  state.loading=api.getDocument({data,
    cMapUrl:PDFJS_BASE+'cmaps/',cMapPacked:true,standardFontDataUrl:PDFJS_BASE+'standard_fonts/',
    wasmUrl:PDFJS_BASE+'wasm/',iccUrl:PDFJS_BASE+'iccs/',isEvalSupported:false,enableXfa:false});
  const pdf=await state.loading.promise;
  if(PDF_VIEW!==state)return;
  const first=await pdf.getPage(1);
  if(PDF_VIEW!==state)return;
  const container=document.createElement('div');container.className='doc-pdf-container';
  const pages=document.createElement('div');pages.className='pdfViewer';container.appendChild(pages);
  body.replaceChildren(container);
  const eventBus=new components.EventBus();
  const links=new components.PDFLinkService({eventBus,externalLinkTarget:2,externalLinkRel:'noopener noreferrer'});
  const viewer=state.viewer=new components.PDFViewer({container,viewer:pages,eventBus,linkService:links,
    removePageBorders:true,annotationMode:api.AnnotationMode.ENABLE,
    enableAutoLinking:false,enableSelectionRendering:false,maxCanvasPixels:8000000,
    abortSignal:state.abort.signal});
  links.setViewer(viewer);links.setDocument(pdf);
  // 与网页正文一样留出页边距，宽屏控制行宽，窄屏自动适配。滚动和文字层由 PDF.js 管理。
  let pageWidth=first.getViewport({scale:1}).width,fittedWidth=0;
  const fit=()=>{
    if(PDF_VIEW!==state||!viewer.pagesCount)return;
    const width=Math.min(1100,Math.max(1,container.clientWidth-(container.clientWidth<700?24:80)));
    if(Math.abs(width-fittedWidth)<1)return;fittedWidth=width;
    viewer.currentScale=width/(pageWidth*96/72);
  };
  eventBus.on('pagesinit',fit);
  eventBus.on('pagesloaded',()=>{
    if(PDF_VIEW!==state)return;
    // 横竖版混排也按最宽一页适配，避免后续横版页越出网页正文。
    for(let index=0;index<viewer.pagesCount;index++){
      const page=viewer.getPageView(index).pdfPage;
      if(page)pageWidth=Math.max(pageWidth,page.getViewport({scale:1}).width);
    }
    fittedWidth=0;fit();
  });
  eventBus.on('pagerendered',event=>{
    if(event.error&&PDF_VIEW===state){
      const page=viewer.getPageView(event.pageNumber-1)?.div;
      if(page){const notice=document.createElement('div');notice.className='doc-error';notice.textContent='此页渲染失败，请查看原文。';page.appendChild(notice);}
    }
  });
  state.resize=new ResizeObserver(fit);state.resize.observe(container);
  viewer.setDocument(pdf);
  await viewer.onePageRendered;
}
async function openDocumentView(src){
  const sequence=++DOCUMENT_VIEW_SEQUENCE;stopPdfRendering();
  if(PDF_OBJECT_URL){URL.revokeObjectURL(PDF_OBJECT_URL);PDF_OBJECT_URL="";}
  document.getElementById('docOverlay').classList.remove('pdf');
  document.querySelector('#docOverlay .doc-export span').textContent='导出 HTML';
  const versionNote=document.querySelector('.doc-version-note');
  versionNote.hidden=true;versionNote.replaceChildren();
  if(src.startsWith("/log/"))return openLogView(src);
  if(src.startsWith("/conflict/"))return openConflictView(src);
  CONFLICT_STATE.data=null;document.getElementById("docOverlay").classList.remove("conflict");
  if(src.startsWith("/diff/"))return openDiffView(src);
  const root=document.getElementById("docOverlay"),body=root.querySelector(".doc-content");
  diffStopVisits();DIFF_STATE.scrollObserver?.disconnect();DIFF_STATE.data=null;root.classList.remove('diff','df-sidebar-hidden','df-nowrap');root.querySelector('.doc-scroll').onscroll=null;
  const modes=root.querySelector('.df-controls');if(modes){const spacer=document.createElement('span');spacer.className='doc-spacer';modes.replaceWith(spacer);}
  root.querySelector('.doc-raw span').textContent='查看原文';
  const csv=isCsvDocument(src,documentTitleFromSource(src));
  const pdf=isPdfDocument(src,documentTitleFromSource(src));
  const parent=documentReturnHref(QS.get("from")||"");
  const exportButton=root.querySelector(".doc-export");
  exportButton.disabled=true;
  const setTitle=name=>{
    root.querySelector(".doc-title-name").textContent=name;
    document.title=name+" · Pins";
  };
  root.classList.add("show");
  root.classList.toggle("csv",csv);
  root.classList.toggle("pdf",pdf);
  exportButton.querySelector('span').textContent=pdf?'下载 PDF':'导出 HTML';
  renderDocumentBreadcrumb(root,parent);
  body.classList.toggle("d-md",!csv&&!pdf);
  body.classList.toggle("d-csv",csv);
  const icon=root.querySelector(".doc-title .doc-file-icon");
  icon.classList.toggle("doc-file-icon-md",!csv&&!pdf);
  icon.classList.toggle("doc-file-icon-csv",csv);
  icon.classList.toggle("doc-file-icon-other",pdf);
  setFaviconFrom(icon);
  root.querySelector(".doc-csv-meta").textContent="";
  setTitle(documentTitleFromSource(src));
  root.querySelector(".doc-raw").href=validDocumentSource(src)?rawDocumentHref(src):"#";
  const reveal=root.querySelector(".doc-reveal-current");
  reveal.disabled=!validDocumentSource(src);
  reveal.onclick=async()=>{
    if(reveal.disabled)return;
    reveal.disabled=true;
    try{
      const r=await api("/api/reveal-reader-document",{resource:src});
      toast((r.ok?"✓ ":"⚠ ")+(r.msg||(r.ok?"已在 Finder 中显示该文件":"Finder 操作失败")));
    }catch(_){toast("⚠ Finder 操作失败，请重试");}
    finally{reveal.disabled=false;}
  };
  if(!validDocumentSource(src)){
    body.innerHTML='<div class="doc-error">文档地址无效。</div>';return;
  }
  body.innerHTML='<div class="doc-loading">正在加载文档…</div>';
  try{
    if(src.startsWith('/assets/')){
      const exact=QS.get('version')==='exact';
      if(!exact){
        const latestResponse=await fetch('/api/document-latest?resource='+encodeURIComponent(src),{cache:'no-store'});
        if(!latestResponse.ok)throw new Error('无法检查文档更新，请刷新重试');
        const latest=await latestResponse.json();
        if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
        if(latest.updated&&validDocumentSource(latest.resource)){
          src=latest.resource;
          versionNote.append('已显示最新版本。');
          const link=document.createElement('a'),url=new URL(location.href);
          url.searchParams.set('version','exact');link.href=url.pathname+url.search+url.hash;
          link.textContent='查看原链接版本';versionNote.append(link);versionNote.hidden=false;
        }
      }else{
        versionNote.append('正在查看固定版本。');
        const link=document.createElement('a'),url=new URL(location.href);
        url.searchParams.delete('version');link.href=url.pathname+url.search+url.hash;
        link.textContent='查看最新版本';versionNote.append(link);versionNote.hidden=false;
      }
      root.querySelector('.doc-raw').href=rawDocumentHref(src);
    }
    const response=await fetch(src,{cache:'no-store'});
    if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
    if(!response.ok)throw new Error("HTTP "+response.status);
    if(pdf){
      const blob=await response.blob();
      if(!(await blob.slice(0,1024).text()).includes('%PDF-'))throw new Error('文件不是有效的 PDF');
      if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
      PDF_OBJECT_URL=URL.createObjectURL(new Blob([blob],{type:'application/pdf'}));
      setTitle(documentTitleFromSource(src));
      await renderPdfDocument(blob,body,sequence);
      if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
      exportButton.disabled=false;
      return;
    }
    const content=await response.text();
    if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
    setTitle(csv?documentTitleFromSource(src):(documentTitleFromBody(content)||documentTitleFromSource(src)));
    if(csv){
      const preview=renderCsvPreview(content);
      body.innerHTML=preview.html;
      root.querySelector(".doc-csv-meta").textContent=preview.meta;
      body.closest(".doc-scroll").scrollTop=0;
      exportButton.disabled=false;
      return;
    }
    DOC_SOURCE=src;
    body.innerHTML=mdBlock(content.replace(/\r/g,"").split("\n"),false,0)||
      '<div class="d-empty">（空文档）</div>';
    await renderMermaidIn(body);
    clampDocTableCells(body);
    DOC_SOURCE="";
    body.querySelectorAll("a").forEach(a=>{
      const href=a.getAttribute("href")||"";
      if(href.startsWith("#"))return;
      // 阅读页内引用的其它 Markdown 文档沿用当前 tab，浏览器历史才能表达 A→B→C；
      // 图片由站内浮层预览，其余外链和原始文件仍在新 tab 打开。
      if(a.classList.contains("md-imga")){a.removeAttribute("target");a.removeAttribute("rel");return;}
      if(isDocumentViewerHref(href)){a.removeAttribute("target");a.removeAttribute("rel");return;}
      a.target="_blank";a.rel="noopener";
    });
    body.closest(".doc-scroll").scrollTop=0;
    exportButton.disabled=false;
  }catch(error){
    if(sequence!==DOCUMENT_VIEW_SEQUENCE)return;
    stopPdfRendering();DOC_SOURCE="";
    const message=error.name==='PasswordException'?'PDF 已加密，请通过“查看原文”输入密码后阅读。':(error.message||error);
    body.innerHTML='<div class="doc-error">文档加载失败：'+esc(message)+'</div>';
  }
}
// 生命周期顺序 + 顺向流转到某状态时的展示词——统一 board 拖拽（写 "旧→新"）
// 和 CLI 命令（写裸词）两种来源的文案，让同一件事无论谁触发看起来都一样。
const LIFECYCLE=["idea","backlog","doing","done","archived"];
const STEP_WORD={backlog:"backlog",doing:"start",done:"done",archived:"archived"};
// 裸词 → 生命周期状态（用于推断"这条流转把任务带到了哪个状态"，好让后面的
// 进度笔记继承同一个状态的点位颜色，而不是一律用无意义的空心灰点）。
const WORD_STATE={start:"doing",done:"done",archived:"archived",backlog:"backlog"};
const RUN_CLASS={idea:"d-idea",backlog:"d-backlog",doing:"d-doing",done:"d-done",archived:"d-archived"};
// 与后端 cmd_note 的 "用户输入：{}\n  处理：{}" 拼接格式对应（--input 记录）：
// 渲染成 人形图标+「用户输入」/ 芯片图标+「处理」两段角色标签，正文字号/颜色不变，
// 只靠图标+12px 灰色小标签做视觉分隔。补充与进度日志正文都和任务描述共用
// mdBlock，标题/列表/引用等块级 Markdown 不再露出源码符号。
const ROLE_RE=/^用户输入：([\s\S]*?)\n处理：([\s\S]*)$/;
function roleBody(body){
  const render=txt=>mdBlock((txt||"").replace(/\r/g,"").split("\n"));
  const m=(body||"").match(ROLE_RE);
  if(!m)return render(body);
  const role=(ic,label,txt)=>`<div class="tl-role"><span class="ic">${ic}</span><span>${label}</span></div>`+
    `<div class="tl-role-body">${render(txt)}</div>`;
  return role(IC_ROLE_USER,"用户输入",m[1])+role(IC_ROLE_PROC,"处理",m[2]);
}
let COMMIT_SUBJECTS={};
function timeline(lines,ownerTool,deletable,anchors,milestones){
  const items=[];
  for(let raw of lines){
    const ln=raw.replace(/\s+$/,"");const m=ln.match(/^-\s+([\s\S]*)/);
    if(!m){// 缩进续行归并进上一条（多行粘贴的补充条目），孤行才单独成块
      // board_paste 给每条续行统一加两个存储缩进；这里只移除这两个字符，保留用户
      // 自己写的额外缩进与空行，嵌套列表/分段才能和任务描述走出同一份 Markdown 语义。
      const stored=raw.startsWith("  "),t=(stored?raw.slice(2):ln.trim()).replace(/\s+$/,"");
      const last=items[items.length-1];
      if(!t){if(stored&&last&&last.body!==undefined)last.body+="\n";continue;}
      if(last&&last.body!==undefined)last.body+="\n"+t;else items.push({raw:t});
      continue;}
    let rest=m[1],ts="",tool="";
    const tm=rest.match(/^(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}(?::\d{2})?)?)\s+([\s\S]*)$/);
    if(tm){ts=tm[1];rest=tm[2];}
    else{// 顶格 "- " 但没有时间戳：不是真条目（pins 落盘的条目一律带时间戳），是历史
         // note 正文里未缩进的 markdown 列表——保留 "- " 前缀归并进上一条
         // 正文按列表行展示；分组规则须与后端 parse_supplement_entries 保持一致
      const t=ln.trim(),last=items[items.length-1];
      if(last&&last.body!==undefined)last.body+="\n"+t;else items.push({raw:t});
      continue;}
    let bm;
    if(bm=rest.match(/^\[([^\]]+)\]\s+([\s\S]*)$/)){tool=bm[1];rest=bm[2];}
    else if(bm=rest.match(/^([A-Za-z][\w-]*):\s+([\s\S]*)$/)){tool=bm[1];rest=bm[2];}
    items.push({ts,tool,body:rest});
  }
  if(!items.length)return "";  // 正序：旧→新，不反转
  let cur=null;  // 追踪扫到这一条时任务实际所处的生命周期状态，好给中间的
                 // 进度笔记（非流转行）也上对应状态色，而不是一律空心灰点。
  // deletable 时 idx 与后端 parse_supplement_entries 的分组顺序一一对应，
  // 删除按钮直接把这里的下标传回去，两边分组规则必须保持一致（见该函数注释）。
  const delBtn=i=>deletable?`<button class="tl-del" data-idx="${i}" title="删除此条">${IC_TRASH}</button>`:"";
  const editBody=it=>roleBody(it.raw!==undefined?it.raw:it.body);
  const suppCls=deletable?" tl-supp":"";
  const normSay=s=>String(s||"").replace(/\[Image #\d+\]/g,"").replace(/!\[[^\]]*\]\([^)]*\)/g,"").replace(/…$/,"").replace(/\s+/g,"").slice(0,80);
  const anchorSays=new Set((anchors||[]).map(a=>normSay(a.text)).filter(Boolean));
  const anchorImgs=new Set((anchors||[]).flatMap(a=>a.images||[]));
  // 轮次时间窗 [say.ts, say.ts + 耗时 + 10 分钟]：AI 手抄的「用户输入」即使改写过原话也落在这一窗内
  const tsMs=s=>{const t=padTs(s);const d=new Date(t.replace(" ","T"));return isNaN(d)?null:d.getTime();};
  const anchorWins=(anchors||[]).map(a=>{const m=tsMs(a.ts);return m==null?null:[m,m+((a.duration_s||0)+600)*1000];}).filter(Boolean);
  const inAnchorWindow=ts=>{const m=tsMs(ts);return m!=null&&anchorWins.some(([a,b])=>m>=a&&m<=b);};
  // 骨架事件（!deletable 的进度日志里）降成单行细线；补充列表（deletable）保持原样。
  const SLIM=new Set(["move","start","done","archived","backlog","resume","switch","launch","handoff","delivery","maintenance","aggregate"]);
  const slimRow=(it,kind,detail,dc,tlp)=>{
    const first=(detail||"").split("\n")[0].trim(),more=(detail||"").includes("\n");
    return {slim:true,kind,html:`<div class="tl slim${dc}${more?" has-more":""}"><div class="tl-row"${more?' title="展开详情"':""}><span class="tl-ts">${esc(detailTime(it.ts))}</span>${tlp}<span class="tl-kind">${esc(kind)}</span>${first?`<span class="tl-l2"><span class="tl-brief">${esc(first)}</span></span>`:""}</div>`+
      (more?`<div class="tl-b">${roleBody(detail)}</div>`:"")+`</div>`};
  };
  // milestone 单行：[hash] message ＋ 文档 chip ＋ 图片计数 chip（点开就地一行缩略图）。
  // 正文（验证 / 根因等续行）折在行下，点击行展开；「**产物**」「**产物图片**」标题是旧 update 格式残留，不显示。
  const IMG_RE=/!\[[^\]\n]*\]\(([^)\s]+)\)/g,DOC_RE=/(?<!!)\[([^\]\n]+)\]\(((?:\.\.\/assets\/|pins-repo:\/\/)[^)\s]+)\)/g;
  const mileRow=(ts,tool,detail,opts)=>{
    opts=opts||{};
    // 个别旧条目把换行写成了字面 \n（AI 转义 bug），渲染前还原
    const text=String(detail||"").replace(/\\n/g,"\n");
    const imgs=[...text.matchAll(IMG_RE)].map(m=>m[1]).filter(u=>u.startsWith("../assets/"));
    const docs=[...text.matchAll(DOC_RE)].map(m=>`[${m[1]}](${m[2]})`).filter(d=>!/\.(png|jpe?g|gif|webp)\)$/i.test(d));
    const cm=text.match(/(?:\*\*提交\*\*|提交|[Cc]ommit)[^\n`]{0,8}`?\b([0-9a-f]{7,40})\b`?\s*([^\n]*)/);
    const hash=opts.commit||(cm?cm[1]:"");
    // 有 hash 就显示 git 提交主题（后端 commit_subjects），正文归对话视图；查不到主题才退回首行
    let msg=opts.msg||(hash&&COMMIT_SUBJECTS[hash])||"";
    const lines=text.split("\n").map(l=>l.trim()).filter(l=>l&&!/^\*\*产物/.test(l)&&!IMG_RE.test(l)&&!/^-?\s*\[[^\]]+\]\((?:\.\.\/assets\/|pins-repo:\/\/)/.test(l)&&!/^(?:\*\*提交\*\*|提交)\s*[：:]/.test(l));
    IMG_RE.lastIndex=0;
    if(!msg){msg=lines.length?lines[0]:(cm&&cm[2]?cm[2].replace(/`/g,"").trim():"");}
    const rest=lines.slice(msg&&lines[0]===msg?1:0);
    const tlp=tool?`<span class="tl-tool">${esc(tool)}</span>`:"";
    const side=(docs.length?`<span class="tl-docs">${docs.map(d=>mdLink(d)).join(" ")}</span>`:"")+
      (imgs.length?`<button type="button" class="tl-imgchip" title="产物图片 ${imgs.length} 张，点击展开">${IC_IMG}${imgs.length}</button>`:"");
    const thumbs=imgs.length?`<div class="tl-imgs">${imgs.map(u=>`<a class="md-imga" href="${assetSrc(u)}"><img class="tl-thumb" src="${assetSrc(u)}" alt="" loading="lazy"></a>`).join("")}</div>`:"";
    return {slim:false,kind:"milestone",html:`<div class="tl d-mile has-content tl-line${rest.length?" has-more":""}"><div class="tl-row"${rest.length?' title="展开详情"':""}><span class="tl-ts" title="${esc(ts||"")}">${esc(detailTime(ts))}</span>${tlp}<span class="tl-kind">milestone</span>`+
      `<span class="tl-l2">`+(hash?`<span class="chat-commit" title="提交">${esc(hash)}</span>`:"")+`<span class="tl-main" title="${esc(msg)}">${mdLink(msg)}</span>${side?`<span class="tl-side">${side}</span>`:""}</span></div>`+
      thumbs+(rest.length?`<div class="tl-b">${mdBlock(rest)}</div>`:"")+`</div>`};
  };
  const rendered=items.map((it,i)=>{
    if(it.raw!==undefined)return `<div class="tl${suppCls}"><div class="tl-b">${editBody(it,i)}</div>${delBtn(i)}</div>`;
    // 进度日志视图用短时间（MM-DD HH:MM，悬停看完整），补充列表保持完整时间戳
    const tsp=deletable?`<span class="tl-ts">${esc(it.ts||"")}</span>`:`<span class="tl-ts" title="${esc(it.ts||"")}">${esc(detailTime(it.ts))}</span>`;
    // 没显式记录来源工具的行（多是同工具续写的进度笔记），回退显示任务当前 owner_tool，
    // 避免同一条时间线里有的行有标签、有的没有。
    const tool=it.tool||ownerTool||"";
    const tlp=tool?`<span class="tl-tool">${esc(tool)}</span>`:"";
    let bd=(it.body||"").trim();
    // 新事件 schema：source: kind · detail。kind 永远在首行，detail 才进入正文；
    // 因此 start 即使带 session、普通 note 即使带多行用户输入，也稳定显示为
    // 「时间 + 工具 + start/update」，不再靠正文形状猜布局。
    const eventM=bd.match(/^(move|start|update|milestone|done|archived|backlog|resume|switch|launch|delivery|maintenance|aggregate)(?:\s*·\s*([\s\S]*))?$/);
    if(eventM){
      const kind=eventM[1],detail=(eventM[2]||"").trim();
      // 有对话锚点时，旧 update 里手抄的「用户输入：…」与锚点重复：原话已经在对话视图，
      // 这条整体不再渲染（它的「处理：」段正是对话里的前置声明）。按原话首行与锚点比对。
      if((kind==="update"||kind==="milestone")&&anchorSays.size&&/^用户输入：/.test(detail)){
        const first=normSay(detail.replace(/^用户输入：/,"").split("\n")[0]);
        if(first&&[...anchorSays].some(a=>first.startsWith(a)||a.startsWith(first)))return "";
        // 原话被 AI 改写过、对不上首行，但附带的截图就是某轮 say 里的那张：同样是手抄件
        const imgs=[...detail.matchAll(/\]\(\.\.\/assets\/([^)\s]+)\)/g)].map(m=>m[1]);
        if(imgs.length&&imgs.every(n=>anchorImgs.has(n)))return "";
        if(!/\*\*产物/.test(detail)&&inAnchorWindow(it.ts))return "";
      }
      // milestone / update 里的提交 hash 抽成 chip，放在首行
      const cm=(kind==="milestone"||kind==="update")&&detail.match(/(?:\*\*提交\*\*|提交)\s*[：:]\s*`?([0-9a-f]{7,40})\b/);
      const commitChip=cm?`<span class="chat-commit" title="本条提交">${esc(cm[1])}</span>`:"";
      let dc="";
      if(kind==="move"){cur="doing";}
      else if(kind==="start"){cur="doing";dc=" d-start";}
      else if(kind==="done"){cur="done";dc=" d-done";}
      else if(kind==="archived"){cur="archived";dc=" d-archived";}
      else if(kind==="backlog"){cur="backlog";}
      else if(kind==="milestone")dc=" d-mile";
      else if(cur)dc=" "+RUN_CLASS[cur];
      if(!deletable){
        // 进度日志视图：点只分「骨架 / 有内容 / 终态」，不再继承生命周期状态色
        if(!["done","archived"].includes(kind))dc="";
        if(SLIM.has(kind))return slimRow(it,kind,detail,dc,tlp);
        if(kind==="milestone")return mileRow(it.ts,tool,detail);
        dc=" tl-multi";
      }
      return `<div class="tl${dc}${suppCls}"><div class="tl-h">${tsp}${tlp}<span class="tl-status">${esc(kind)}</span>${commitChip}</div>`+
        (detail?`<div class="tl-b">${roleBody(detail)}</div>`:"")+delBtn(i)+`</div>`;
    }
    // 拖拽落到"进行中"那一刻的乐观状态变更（合并了唤起 Agent 信息，见后端
    // append_launch_log）：单独一种空心灰点样式，和随后真正的 "{tool}: start"
    // 蓝点区分开，避免两条都读成"开工"。不管来源是 backlog/done(重开)/清单项升级。
    const moveM=tool==="board"&&bd.match(/^move\s+(\S[\s\S]*?)\s*→\s*doing(?:\s*·\s*([\s\S]*))?$/);
    if(moveM){
      cur="doing";
      const detail=moveM[1]+" → doing"+(moveM[2]?(" · "+moveM[2]):"");
      if(!deletable)return slimRow(it,"move",detail,"",tlp);
      return `<div class="tl${suppCls}"><div class="tl-h">${tsp}${tlp}<span class="tl-status">move</span></div><div class="tl-b">${esc(detail)}</div>${delBtn(i)}</div>`;
    }
    // 补充里单独一条「p-xxxx」（引用其它任务）长得和裸状态词一样会被下面的正则
    // 误判成状态行，导致走 esc() 而不是 mdLink()，任务 id 就高亮/跳转不了。
    // 先排除掉这种情况，让它落到普通正文分支去过 linkIds。
    const isStatusLine=!/^p-[0-9a-z]{4}$/i.test(bd)&&/^[A-Za-z][\w-]*(\s*→\s*[\w-]+)?$/.test(bd);
    let stepTo=null;  // 这条流转真正落到的状态（不管展示文案是否被折叠）
    // "旧状态 → 新状态" 且确实是顺向流转（idea→backlog→doing→done→archived）时，
    // 折叠成目标状态的裸词——和 CLI 直接写的 start/done/archived 视觉统一，
    // 只有逆向流转才保留箭头以突出这是例外。
    const sm=bd.match(/^([A-Za-z][\w-]*)\s*→\s*([A-Za-z][\w-]*)$/);
    if(sm){
      const oi=LIFECYCLE.indexOf(sm[1]),ni=LIFECYCLE.indexOf(sm[2]);
      if(ni>=0)stepTo=sm[2];
      if(oi>=0&&ni>oi)bd=STEP_WORD[sm[2]]||sm[2];
    }else if(WORD_STATE[bd])stepTo=WORD_STATE[bd];
    const dc=isStatusLine
      ?(/^done\b/.test(bd)?" d-done":(/^start\b/.test(bd)?" d-start":(/^archived\b/.test(bd)?" d-archived":"")))
      :(cur?" "+RUN_CLASS[cur]:"");  // 非流转的进度笔记：继承当前所处状态的点位颜色
    if(stepTo)cur=stepTo;
    // start/done/archived 或 "X → Y" 这类短状态：跟时间同一行，不换行
    if(isStatusLine&&!deletable)return slimRow(it,bd,"",dc,tlp);
    if(isStatusLine)
      return `<div class="tl${dc}${suppCls}"><div class="tl-h">${tsp}${tlp}<span class="tl-status">${esc(bd)}</span></div>${delBtn(i)}</div>`;
    return `<div class="tl${dc}${suppCls}"><div class="tl-h">${tsp}${tlp}</div><div class="tl-b">${editBody(it,i)}</div>${delBtn(i)}</div>`;
  });
  // 对话锚点合流：按时间戳插在第一条晚于它的事件之前（两边都是本机 "YYYY-MM-DD HH:MM:SS"，
  // 旧数据可能只到分钟或日期，补齐后再比）。锚点不占 items 下标，deletable 的删除下标不受影响。
  // 从对话派生的 milestone（reply 里的 commit）：手写 milestone / 旧 update / delivery 正文里
  // 已经出现同一 hash 的不再重复——delivery / done 已表达的产物不重复记。
  const bodies=items.map(it=>String(it.body||it.raw||""));
  const derived=(milestones||[]).filter(m=>m.commit&&!bodies.some(b=>b.includes(m.commit)));
  const rows=[...(anchors||[]).map(a=>({kind:"anchor",ts:a.ts,a})),...derived.map(m=>({kind:"mile",ts:m.ts,m}))]
    .sort((x,y)=>padTs(x.ts)<padTs(y.ts)?-1:(padTs(x.ts)>padTs(y.ts)?1:0));
  const shortTs=ts=>`<span class="tl-ts" title="${esc(ts||"")}">${esc(detailTime(ts))}</span>`;
  // chat 锚点单行：时间 + 来源 + chat + 第 N 轮 + 原话（省略号截断）+ 耗时 + ›。无外壳，整行可点。
  const anchorHtml=a=>`<div class="tl tl-chat has-content tl-line"><button type="button" class="tl-row tl-anchor" data-turn="${a.n}" title="查看第 ${a.n} 轮对话">${shortTs(a.ts)}`+
    (a.tool?`<span class="tl-tool">${esc(a.tool)}</span>`:"")+`<span class="tl-kind">chat</span><span class="tl-l2"><span class="tl-anchor-n">第 ${a.n} 轮</span>`+
    `<span class="tl-main" title="${esc(a.text||"")}">${esc(a.text||"")}</span><span class="tl-side"><span class="tl-anchor-dur">${a.duration_s!=null?esc(durLabel(a.duration_s)):""}</span><span class="tl-anchor-go">›</span></span></span></button></div>`;
  const mileHtml=m=>mileRow(m.ts,m.tool,"",{commit:m.commit,msg:m.msg}).html;
  const rowHtml=r=>r.kind==="anchor"?anchorHtml(r.a):mileHtml(r.m);
  const merged=[];let ai=0;
  items.forEach((it,i)=>{
    if(it.ts){const key=padTs(it.ts);while(ai<rows.length&&padTs(rows[ai].ts)<=key)merged.push(rowHtml(rows[ai++]));}
    if(rendered[i])merged.push(rendered[i]);
  });
  while(ai<rows.length)merged.push(rowHtml(rows[ai++]));
  // 「board: resume · 请求恢复会话（tool=…, cwd=…）」紧跟「codex-cli: resume · 成功 · session=…」是同一次
  // 恢复的两步（两个进程各写一行，第二行可能是失败原因），展示上合成一行；落盘保持两行以便排障。
  for(let k=0;k+1<merged.length;k++){
    const a=merged[k],b=merged[k+1];
    if(typeof a==="string"||typeof b==="string"||!a.slim||!b.slim)continue;
    if(!["resume","switch","launch"].includes(a.kind)||a.kind!==b.kind)continue;
    if(!/tl-tool">board</.test(a.html)||!/成功/.test(b.html))continue;
    const paren=(a.html.match(/（[^）]*）/)||[""])[0];
    merged[k+1]={slim:true,kind:b.kind,html:b.html.replace(/(<span class="tl-brief">)([^<]*)(<\/span>)/,(m,x,txt,y)=>x+esc(txt)+esc(paren)+y)};
    merged.splice(k,1);k--;
  }
  return '<div class="tl-list">'+merged.map(r=>typeof r==="string"?r:r.html).join("")+'</div>';
}
function padTs(s){const t=String(s||"");return t.length===10?t+" 00:00:00":(t.length===16?t+":00":t);}
function durLabel(s){
  // 分钟级四舍五入：9 分 32 秒 → 10 分钟（锚点与轮次头共用，永远对得上）
  if(s==null)return "";
  if(s<60)return s+" 秒";
  const m=Math.round(s/60);
  if(m<60)return m+" 分钟";
  return Math.floor(m/60)+" 小时 "+(m%60)+" 分钟";
}
// ---- 进度日志区块内的视图切换（进度日志 | 对话），数据来自 /api/chat（chat_turns 的结果）----
// 视图记忆在 localStorage：看完一张卡的对话，下一张卡默认还停在对话视图。
function detailView(){
  // 打开详情固定进入进度日志视图，不记忆上次视图；只有深链 ?task=p-xxxx&tab=chat 例外，
  // 且只消费一次（随后从 URL 摘掉，不影响之后打开的其它任务）。
  try{
    const u=new URL(location.href),q=u.searchParams.get("tab");
    if(q){u.searchParams.delete("tab");history.replaceState(history.state,"",u);return q==="chat"?"chat":"log";}
  }catch(_){}
  return "log";
}
function progressHeadHtml(ctx){
  if(!ctx||!ctx.available)return "进度日志";
  const cnt=ctx.count?` <span class="cnt">${ctx.count} 轮</span>`:"";
  const btn=(t,view,extra)=>`<button type="button" class="${ctx.view===view?"on":""}" data-view="${view}">${t}${extra||""}</button>`;
  return `<span class="seg">${btn("进度日志","log")}${btn("对话","chat",cnt)}</span>`;
}
function chatFirstLine(text){for(const l of String(text||"").split("\n")){const t=l.trim();if(t)return t;}return "";}
function chatLines(text){return String(text||"").replace(/\r/g,"").split("\n");}
function chatUserLines(text){
  // 只在对话展示时转换完整的粘贴包装；原始记录和代码示例保持原样。
  const lines=chatLines(text),out=[];
  const tag=/^ {0,3}<(\/?)pasted_content(?:\s+id="([^"]+)")?\s*>\s*$/;
  let fence=false;
  for(let i=0;i<lines.length;i++){
    const line=lines[i];
    if(/^```/.test(line.trim())){fence=!fence;out.push(line);continue;}
    const open=!fence&&line.match(tag);
    if(open&&!open[1]){
      let end=-1,innerFence=false;
      for(let j=i+1;j<lines.length;j++){
        if(/^```/.test(lines[j].trim())){innerFence=!innerFence;continue;}
        const close=!innerFence&&lines[j].match(tag);
        if(!close)continue;
        // Claude 的历史消息也可能用 </pasted_content id="…"> 收口。
        if(close[1]&&(!close[2]||close[2]===open[2]))end=j;
        break;
      }
      if(end!==-1){
        if(out.length&&out[out.length-1].trim())out.push("");
        out.push(...lines.slice(i+1,end).map(s=>"> "+s));
        if(end+1<lines.length&&lines[end+1].trim())out.push("");
        i=end;continue;
      }
    }
    out.push(line);
  }
  return out;
}
function chatBotIcon(tool){
  const t=parseTool(tool);
  const img=t&&t.brand&&TOOL_IMG[t.brand]?`<img src="/icons/${TOOL_IMG[t.brand]}.png" alt="">`:"";
  return img||IC_ROLE_BOT;
}
function renderChatTurn(t){
  const hm=v=>(v||"").slice(11,16);
  // 轮次头不挂工具：跨工具接力时同一任务会换工具，工具挂在消息级（AI 角色行）才准。
  let html=`<section class="cturn" id="chat-turn-${t.n}" data-turn="${t.n}"><div class="cno">`+
    `<span class="cno-n">${t.n?`第 ${t.n} 轮`:"按描述执行"}</span><span class="cno-tm">${esc(detailTime(t.started_local))}</span>`+
    (t.duration_s!=null?`<span class="cno-tm">耗时 ${esc(durLabel(t.duration_s))}</span>`:"")+`</div>`;
  // 一轮可有多条发言（AI 答完前的连发、回合中途追加），共同对应本轮这一个输出
  (t.says||(t.say?[t.say]:[])).forEach(say=>{
    // 新条目的图片已内联在原话里（[Image #N] 占位处）；旧条目只有 images 列表，补在末尾
    const lines=chatUserLines(say.text);(say.images||[]).forEach(n=>{if(!say.text.includes("../assets/"+n))lines.push(`![图片](../assets/${n})`);});
    html+=`<div class="crole user"><span class="ic">${IC_ROLE_USER}</span><span class="nm">我</span><span class="t">${esc(hm(say.ts_local))}</span></div>`+
      `<div class="saybox">${mdBlock(lines)}</div>`;
  });
  const items=t.items||[];
  if(!items.length)return html+"</section>";
  // AI 角色行的时间 = 答复给出的时间（reply.ts）；没有 reply 时退回第一条 AI 消息。
  const reply=[...items].reverse().find(i=>i.kind==="reply")||null;
  const head=reply||items[0];
  html+=`<div class="crole bot"><span class="ic">${chatBotIcon(head.tool)}</span><span class="nm">${esc(toolLabel(head.tool)||"AI")}</span><span class="t">${esc(hm(head.ts_local))}</span></div><div class="aiblock">`;
  let i=0;
  while(i<items.length){
    const it=items[i];
    if(it.kind==="beat"){
      const beats=[];while(i<items.length&&items[i].kind==="beat")beats.push(items[i++]);
      const span=beats.length>1?`${hm(beats[0].ts_local)} – ${hm(beats[beats.length-1].ts_local)}`:hm(beats[0].ts_local);
      html+=`<div class="fold-wrap"><div class="fold" role="button" tabindex="0"><span class="chev">▸</span><span class="q">${beats.length} 条进度心跳 · ${esc(span)}</span></div><div class="fold-body"><ul class="beatlist">`+
        beats.map(b=>`<li><span class="bt">${esc(hm(b.ts_local))}</span><span class="bx">${mdBlock(chatLines(b.text))}</span></li>`).join("")+`</ul></div></div>`;
      continue;
    }
    if(it.kind==="ack"){
      html+=`<div class="fold-wrap fold-ack"><div class="fold" role="button" tabindex="0"><span class="chev">▸</span><span class="ft">前置声明 · ${esc(hm(it.ts_local))}</span><span class="sep">·</span><span class="q">${esc(chatFirstLine(it.text))}</span></div><div class="fold-body">${mdBlock(chatLines(it.text))}</div></div>`;
      i++;continue;
    }
    // reply：正文过 mdBlock；末尾一行放「展开全文」与 commit chip（hash + message）
    const cmt=it.commit?`<div class="cmt"><span class="hash">${esc(it.commit)}</span>${it.commit_msg?`<span class="msg">${esc(it.commit_msg)}</span>`:""}</div>`:"";
    html+=`<div class="rep-inner">${mdBlock(chatLines(it.text))}</div><div class="rep-foot">${cmt}</div>`;
    i++;
  }
  return html+"</div></section>";
}
function sectionLines(md,header){
  const lines=String(md||"").replace(/\r/g,"").split("\n");let inSec=false,out=[];
  for(const ln of lines){
    const m=ln.match(/^##\s+(.*)/);
    if(m&&KNOWN_SECS.includes(m[1].trim())){inSec=m[1].trim()===header;continue;}
    if(inSec)out.push(ln);
  }
  return out;
}
// 没有 sidecar 的历史任务（rollout 已被清理、回填捞不到）：对话视图退回渲染进度日志里的
// update 条目——那是 AI 手抄的二手摘要，但总比空白强。
function chatFallbackHtml(d){
  const kept=[];let keep=false;
  for(const ln of sectionLines(d.body,"进度日志")){
    const head=/^-\s+\d{4}-\d{2}-\d{2}/.test(ln);
    if(head)keep=/(?:^|\s)(?:update|milestone)(?:\s*·|$)/.test(ln)||ln.includes("用户输入：");
    if(keep)kept.push(ln);
  }
  const tl=kept.length?timeline(kept,d.owner_tool,true):"";
  if(!tl)return d.status==="doing"
    ?`<div class="chat-empty">还没有已结束的回合。对话按回合落盘：每一轮 AI 答复结束后自动同步（Claude 会话在文件停止写入约 2 分钟后计入），刷新即可看到。</div>`
    :`<div class="chat-empty">还没有对话记录。历史任务可用 <code>pins chat-import ${esc(d.id)}</code> 从会话文件抽取；会话文件已被清理则无法找回。</div>`;
  return `<div class="chat-fallback-note">没有抽取到会话原文（rollout 可能已被清理），以下是进度日志里记录的对话摘要</div>`+tl.replace(/ tl-supp/g,"").replace(/<button class="tl-del"[^>]*>[\s\S]*?<\/button>/g,"");
}
function chatPaneHtml(d,data){
  if(!data||!data.turns||!data.turns.length)return chatFallbackHtml(d);
  return data.turns.map(renderChatTurn).join("");
}
function renderChatPane(d,data){
  const el=document.querySelector("#detail .sec-progress .chat");if(!el)return;
  el.removeAttribute("data-loading");
  el.innerHTML=chatPaneHtml(d,data);
  applyReplyClamp(el);
  bindChatPane(el);
  locateMatches();
}
// 同一次打开内缓存对话数据：来回切换不再重新请求，也不会先空后满地抖一下；重绘（心跳/保存）时清掉。
async function fetchDetailChat(d){
  const detail=curDetail?.id===d.id?curDetail:null;
  if(detail?.chatLoaded)return detail.chatData;
  if(detail?.chatRequest)return detail.chatRequest;
  const request=(async()=>{
    let data=null;
    try{data=await api("/api/chat?id="+encodeURIComponent(d.id));}catch(_){data=null;}
    data=data&&!data.error?data:null;
    if(curDetail===detail&&detail){
      detail.chatData=data;detail.chatLoaded=true;
      // 对话请求会拉取源会话的新记录，侧栏必须采用这次同步后的计数。
      // 只更新仍在展示的详情，失败时保留原值，0 轮也必须能覆盖旧计数。
      if(Number.isInteger(data?.count)&&data.count>=0){
        d.turns=data.count;d.chat_turns=data.count;
        const tab=document.querySelector('#detail .sec-progress [data-view="chat"]');
        if(tab)tab.innerHTML='对话'+(data.count?` <span class="cnt">${data.count} 轮</span>`:"");
        const counter=document.querySelector("#detail .turn-count");
        if(counter?.firstChild)counter.firstChild.nodeValue=`${data.count} 轮`;
      }
    }
    return data;
  })();
  if(detail)detail.chatRequest=request;
  return request;
}
// 长回复折叠：按渲染高度而非字数（列表、代码块、表格的字数密度差好几倍）。只折 reply；不记状态。
function applyReplyClamp(root){
  root.querySelectorAll(".aiblock .rep-inner").forEach(inner=>{
    const full=inner.scrollHeight;
    if(full<=260)return;
    const lh=parseFloat(getComputedStyle(inner).lineHeight)||22;
    const rest=Math.max(1,Math.round((full-190)/lh));
    inner.classList.add("clamp");
    const btn=document.createElement("button");
    btn.type="button";btn.className="rep-expand";
    btn.innerHTML=`<span class="chev">⌄</span>展开全文<span class="cnt">还有 ${rest} 行</span>`;
    btn.onclick=()=>{inner.classList.remove("clamp");btn.remove();};
    const foot=inner.nextElementSibling;
    if(foot&&foot.classList.contains("rep-foot"))foot.prepend(btn);else inner.insertAdjacentElement("afterend",btn);
  });
}
function bindChatPane(el){
  el.querySelectorAll(".fold").forEach(a=>{
    const toggle=()=>a.closest(".fold-wrap").classList.toggle("open");
    a.onclick=toggle;a.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();toggle();}};
  });
}
// 轮次头吸顶要贴在吸顶标题下沿：把标题实际高度写进 CSS 变量 --title-h。抽屉刚 innerHTML 时
// 可能还没展开（量到 0），所以在下一帧再量，并用 ResizeObserver 跟随吸顶时的高度变化。
let titleRO=null;
function syncDetailTitleHeight(){
  const detail=document.getElementById("detail"),t=detail&&detail.querySelector(".d-title");
  if(!t)return;
  const apply=()=>{
    const h=t.offsetHeight;if(h>0)detail.style.setProperty("--title-h",h+"px");
    // 进度日志区块头也吸顶：量出它的高度，对话轮次头与锚点跳转都要让出这一段
    const seg=detail.querySelector(".sec-progress-h");
    if(seg&&seg.offsetHeight>0)detail.style.setProperty("--seg-h",seg.offsetHeight+"px");
  };
  apply();requestAnimationFrame(()=>requestAnimationFrame(apply));
  if(window.ResizeObserver){if(titleRO)titleRO.disconnect();titleRO=new ResizeObserver(apply);titleRO.observe(t);const seg=detail.querySelector(".sec-progress-h");if(seg)titleRO.observe(seg);}
}
function bindProgressSection(d){
  const sec=document.querySelector("#detail .sec-progress");if(!sec)return;
  sec.querySelectorAll(".seg button").forEach(b=>b.onclick=()=>{if(!b.classList.contains("on"))setDetailView(b.dataset.view);});
  sec.querySelectorAll(".tl-anchor").forEach(b=>b.onclick=()=>setDetailView("chat",+b.dataset.turn));
  sec.querySelectorAll(".tl.has-more > .tl-row").forEach(r=>r.onclick=e=>{if(e.target.closest("a,button"))return;r.closest(".tl").classList.toggle("open");});
  sec.querySelectorAll(".tl-imgchip").forEach(b=>b.onclick=e=>{e.stopPropagation();const row=b.closest(".tl");row.classList.toggle("imgs-open");b.classList.toggle("on",row.classList.contains("imgs-open"));});
  const turns=document.getElementById("d-turns");
  if(turns)turns.onclick=()=>setDetailView("chat",null,true);
}
let detailChatSeq=0;
async function loadDetailChat(d,turn){
  const seq=++detailChatSeq;
  const data=await fetchDetailChat(d);
  if(seq!==detailChatSeq||!curDetail||curDetail.id!==d.id)return;
  renderChatPane(d,data);
  syncDetailTitleHeight();
  if(turn!=null){
    const sec=document.getElementById("chat-turn-"+turn);
    if(sec){sec.scrollIntoView({block:"start"});sec.classList.remove("flash");void sec.offsetWidth;sec.classList.add("flash");}
  }
}
async function setDetailView(view,turn,scrollToSection,fromFind=false){
  view=view==="chat"?"chat":"log";
  const detail=curDetail,d=detail&&detail.data;if(!d)return;
  const find=detail.find,findSeq=find?.navSeq;
  const seq=++detailChatSeq;
  const sec=document.querySelector("#detail .sec-progress");if(!sec)return;
  // 切到对话：先把数据取回来再一次性换内容，中间不放占位——先空后满会让滚动位置跳一下（抖动）。
  let data=null;
  if(view==="chat"){
    data=await fetchDetailChat(d);
    if(seq!==detailChatSeq||curDetail!==detail)return;
    if(fromFind&&(detail.find!==find||find?.navSeq!==findSeq))return;
  }
  const ctx=detailChatCtx(d,view);
  const lines=sectionLines(d.body,"进度日志");
  sec.querySelector("h3").innerHTML=progressHeadHtml(ctx)+taskSpan(lines,d.status);
  const body=sec.querySelector(".sec-body");
  if(view==="chat"){
    body.innerHTML='<div class="chat">'+chatPaneHtml(d,data)+'</div>';
    const el=body.querySelector(".chat");applyReplyClamp(el);bindChatPane(el);
  }else{const tl=timeline(lines,d.owner_tool,false,ctx.anchors,ctx.milestones);body.innerHTML=tl||'<div class="tl-empty">暂无进度日志</div>';}
  bindProgressSection(d);
  syncDetailTitleHeight();
  if(detail.find&&!fromFind){detail.find.selected={section:view,offset:0};detail.find.at=null;}
  locateMatches(!fromFind);
  if(scrollToSection)sec.scrollIntoView({block:"start"});
  if(view==="chat"&&turn!=null){
    const t=document.getElementById("chat-turn-"+turn);
    if(t){t.scrollIntoView({block:"start"});t.classList.remove("flash");void t.offsetWidth;t.classList.add("flash");}
  }
}
function detailChatCtx(d,view){
  // 对话视图可用：有 sidecar 数据，或至少成功启动过（此时退回展示进度日志里的 update 摘要）。
  const available=!!(d.chat_turns||d.start_succeeded)&&!d.is_idea;
  COMMIT_SUBJECTS=d.commit_subjects||{};
  // 同一张卡打开期间（含心跳重绘）保持用户切过的视图；换一张卡或重新打开都回到进度日志。
  const sticky=(curDetail&&curDetail.id===d.id&&curDetail.view)||null;
  const v=view||sticky||detailView();
  if(curDetail&&curDetail.id===d.id)curDetail.view=v;
  return {available,count:d.chat_turns||0,view:available?v:"log",anchors:d.chat_anchors||[],milestones:d.chat_milestones||[]};
}
// 相对时间文案会随着时钟自然变化，不代表任务内容变化；其它字段（含正文、启动状态、
// 会话、父子任务派生结果）共同组成详情快照，用于避免其它任务更新时无意义地重绘当前抽屉。
const DETAIL_RELATIVE_KEYS=new Set(["created_rel","updated_rel","done_at_rel","archived_at_rel","time_rel"]);
function detailSnapshot(d){
  return JSON.stringify(d,(key,value)=>DETAIL_RELATIVE_KEYS.has(key)?undefined:value);
}
let curDetail=null;  // 详情抽屉当前任务 {id,status,snapshot}：全局粘贴与近实时同步的落点
let navStack=[];  // 详情内跳转的浏览历史：[{id,scrollTop},...]，驱动返回箭头，openDetail 统一维护
// 搜索只操作渲染后的文本节点；不改 Markdown 源码，也不碰编辑中的输入。
function clearFindMarks(){
  document.querySelectorAll('#detail mark.sm,#detail .t-txt mark').forEach(mark=>{
    const parent=mark.parentNode;mark.replaceWith(document.createTextNode(mark.textContent));parent.normalize();
  });
}
function unmountFindBar(){
  if(curDetail?.find)clearTimeout(curDetail.find.timer);
  if(curDetail)curDetail.find=null;
  document.querySelector('#detail .d-find-slot')?.remove();
  document.querySelector('#detail .title-find-text')?.remove();
  clearFindMarks();
}
function revealFindMatch(mark){
  for(let el=mark.parentElement;el&&el.id!=="detail";el=el.parentElement){
    if(el.matches('.tl.has-more,.fold-wrap'))el.classList.add('open');
    if(el.matches('.rep-inner.clamp')){el.classList.remove('clamp');el.nextElementSibling?.querySelector('.rep-expand')?.remove();}
    if(el.matches('.doc-side-subgroup,.doc-side-cluster,.s-grp')){
      el.classList.remove('collapsed');
      el.querySelector(':scope > * > button[aria-expanded]')?.setAttribute('aria-expanded','true');
    }
  }
}
// 同一个文本投影同时用于当前 DOM 与未显示视图，避免原文计数和可见命中混用。
function collectFindMarks(root,q){
  if(!q)return [];
  const groups=new Map();
  const roots=root.querySelectorAll('.pid,.t-txt,.title-find-text,.d-md .sec-body,.idea-detail-main.m-read .idea-detail-content,.doc-side-name');
  const seen=new Set();
  roots.forEach(root=>{
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()){
      const node=walker.currentNode,p=node.parentElement;
      if(seen.has(node)||p.closest('script,style,textarea,input,[contenteditable],.editing,.text-edit-msg,.fold-ack .fold,.tl.has-more .tl-brief,.cno,.crole,.rep-foot,.supp-empty,.supp-add,.sub-add,.chat-empty,button:not(.tl-anchor)'))continue;
      seen.add(node);
      // 同一段内跨 strong/code/链接、或文件名中段省略的两个 span 仍是一个可见词。
      const block=p.closest('.doc-side-name,.title-find-text,.t-txt,.pid,p,li,pre,td,th,h1,h2,h3,h4,div')||root;
      if(!groups.has(block))groups.set(block,[]);groups.get(block).push(node);
    }
  });
  let hitId=0;
  for(const nodes of groups.values()){
    const text=nodes.map(n=>n.data).join(''),lower=text.toLowerCase(),ranges=[];let pos=0,idx;
    while((idx=lower.indexOf(q,pos))>=0){ranges.push({start:idx,end:idx+q.length,id:++hitId});pos=idx+q.length;}
    let offset=0;
    for(const node of nodes){
      const end=offset+node.length,parts=ranges.filter(r=>r.start<end&&r.end>offset);
      if(parts.length){
        const frag=document.createDocumentFragment();let cursor=0;
        for(const r of parts){
          const start=Math.max(0,r.start-offset),stop=Math.min(node.length,r.end-offset);
          frag.append(document.createTextNode(node.data.slice(cursor,start)));
          const mark=document.createElement('mark');mark.className='sm';mark.dataset.findHit=r.id;
          if(r.start>=offset)mark.dataset.findStart='1';
          mark.textContent=node.data.slice(start,stop);frag.append(mark);cursor=stop;
        }
        frag.append(document.createTextNode(node.data.slice(cursor)));node.replaceWith(frag);
      }
      offset=end;
    }
  }
  return [...root.querySelectorAll('mark.sm[data-find-start]')];
}
function findSectionOf(el){return el.closest('.sec-progress')?(el.closest('.chat')?'chat':'log'):'body';}
function findItem(el,section,offset,visible){
  return {el:visible?el:null,section,offset,field:section==='chat'?'chat':el.closest('[data-search-field]')?.dataset.searchField,
    turn:el.closest('.cturn')?.dataset.turn,document:!!el.closest('.doc-side-name'),
    title:!!el.closest('.d-title'),id:!!el.closest('.pid')};
}
function paintDetailFind(scroll){
  const f=curDetail?.find;if(!f)return;
  const hits=f.hits||[],item=f.suspended?null:hits[f.index],mark=item?.el;
  document.querySelectorAll('#detail mark.sm').forEach(m=>m.classList.toggle('cur',!!mark&&m.dataset.findHit===mark.dataset.findHit));
  if(mark&&scroll){revealFindMatch(mark);mark.scrollIntoView({block:'center',inline:'nearest'});}
  const count=document.querySelector('.d-find-count');
  if(count)count.textContent=!f.q.trim()?'— / —':hits.length?`${f.suspended?'—':f.index+1} / ${hits.length}`:'0 处';
  document.querySelector('.d-find')?.classList.toggle('find-empty',!!f.q.trim()&&!hits.length);
  document.querySelectorAll('.d-find-prev,.d-find-next').forEach(b=>b.disabled=!hits.length);
  document.querySelectorAll('.d-find [data-section]').forEach(b=>{
    const n=hits.filter(h=>h.section===b.dataset.section).length;
    b.querySelector('b').textContent=n;b.disabled=!n;
    b.classList.toggle('on',!!item&&item.section===b.dataset.section);
    b.setAttribute('aria-pressed',String(!!item&&item.section===b.dataset.section));
  });
}
async function findNext(dir){
  const d=curDetail,f=d?.find;if(!f)return;
  const hits=f.hits||[];
  f.index=hits.length?(f.suspended&&dir?dir>0?0:hits.length-1:(f.index+dir+hits.length)%hits.length):0;
  f.suspended=false;
  const item=hits[f.index];
  if(!item){paintDetailFind(false);return;}
  f.selected={section:item.section,offset:item.offset};
  const seq=f.navSeq=(f.navSeq||0)+1;
  if(item.section!=='body'&&d.view!==item.section){
    await setDetailView(item.section,null,false,true);
    if(curDetail!==d||d.find!==f||f.navSeq!==seq)return;
  }
  paintDetailFind(true);
}
function locateMatches(scroll=true){
  const d=curDetail,f=d?.find,detail=document.getElementById('detail');
  if(!f||!detail.querySelector('.d-find'))return;
  clearFindMarks();
  const q=f.q.trim().toLowerCase(),sections={body:[],log:[],chat:[]};
  f.marks=collectFindMarks(detail,q);
  f.marks.forEach(el=>{
    const section=findSectionOf(el);sections[section].push(findItem(el,section,sections[section].length,true));
    revealFindMatch(el);
  });
  if(!d.data.is_idea&&q){
    // 不挂进页面的临时 DOM 使用同一渲染器和同一计数规则；不会切走用户当前视图。
    const other=d.view==='chat'?'log':'chat';
    if(other==='log'||d.chatLoaded){
      const scratch=document.createElement('div');scratch.className='d-md';
      const html=other==='chat'?'<div class="chat">'+chatPaneHtml(d.data,d.chatData)+'</div>'
        :timeline(sectionLines(d.data.body,'进度日志'),d.data.owner_tool,false,d.data.chat_anchors||[],d.data.chat_milestones||[]);
      scratch.innerHTML='<div class="sec-progress" data-search-field="进度日志"><div class="sec-body">'+html+'</div></div>';
      sections[other]=collectFindMarks(scratch,q).map((el,i)=>findItem(el,other,i,false));
    }else if(detailChatCtx(d.data).available){
      // 首次异步读取之前只借用同关键词的服务器出现次数，不能把轮次数当命中数。
      const n=SEARCH_RESULT_Q===f.q?(SEARCH_HITS?.get(d.id)?.field_counts?.chat||0):0;
      sections.chat=Array.from({length:n},(_,offset)=>({el:null,section:'chat',offset}));
    }
  }
  f.hits=[...sections.body,...sections.log,...sections.chat];
  if(f.at){
    const at=f.at;
    const idx=f.hits.findIndex(h=>at.field==='chat'?h.section==='chat'&&(at.turn==null||h.turn===String(at.turn))
      :at.field==='关联文档'?h.document:at.field==='title'?h.title:at.field==='id'?h.id:h.field===at.field);
    if(idx>=0){f.selected=f.hits[idx];f.at=null;}
  }
  if(f.selected){
    const candidates=f.hits.filter(h=>h.section===f.selected.section);
    const selected=candidates[Math.min(f.selected.offset,Math.max(0,candidates.length-1))];
    if(selected)f.index=f.hits.indexOf(selected);
  }
  f.index=Math.min(f.index,Math.max(0,f.hits.length-1));
  f.suspended=!!f.selected&&!f.hits.some(h=>h.section===f.selected.section);
  paintDetailFind(false);
  if(scroll&&!f.suspended)findNext(0);
}
async function refreshDetailFind(){
  const d=curDetail,f=d?.find;if(!f)return;
  locateMatches();
  if(detailChatCtx(d.data).available&&!d.chatLoaded){
    await fetchDetailChat(d.data);
    if(curDetail!==d||d.find!==f)return;
    locateMatches();
  }
}
function mountFindBar(){
  const d=curDetail,f=d?.find;if(!f)return;
  const detail=document.getElementById('detail');
  const slot=document.createElement('div');slot.className='d-find-slot';
  const bar=document.createElement('div');bar.className='d-find';
  bar.innerHTML='<label class="d-find-input">'+IC_SEARCH+'<input type="text" aria-label="在任务中查找" placeholder="在此任务内查找"></label><span class="d-find-count" aria-live="polite"></span>'+
    '<span class="d-find-nav"><button class="d-find-prev" title="上一处 (⇧Enter)" aria-label="上一处">↑</button><button class="d-find-next" title="下一处 (Enter)" aria-label="下一处">↓</button></span>'+
    '<span class="d-head-sep"></span><span class="seg" role="group" aria-label="命中分布">'+
    [['body','正文'],['log','进度日志'],['chat','对话']].map(([key,label])=>`<button type="button" data-section="${key}" aria-pressed="false">${label} <b>0</b></button>`).join('')+'</span>'+
    '<button class="d-find-close" type="button" title="关闭查找 (Esc)" aria-label="关闭查找">'+IC_X+'</button>';
  slot.append(bar);detail.querySelector('.d-head .crumb').after(slot);
  const title=detail.querySelector('.title-edit-wrap');
  if(title){const span=document.createElement('span');span.className='title-find-text';span.textContent=d.data.title;title.prepend(span);}
  const input=bar.querySelector('input');input.value=f.q;
  input.oninput=()=>{f.q=input.value;f.index=0;f.selected=null;f.at=null;f.navSeq=(f.navSeq||0)+1;clearTimeout(f.timer);
    f.timer=setTimeout(()=>{if(curDetail?.find===f)refreshDetailFind();},120);};
  bar.onkeydown=e=>{
    if(e.key==='Enter'&&e.target===input&&!isImeEnter(e)){e.preventDefault();e.stopPropagation();findNext(e.shiftKey?-1:1);}
    if(e.key==='Escape'&&e.target===input){e.preventDefault();e.stopPropagation();unmountFindBar();detail.querySelector('.d-close')?.focus();}
  };
  bar.querySelector('.d-find-prev').onclick=()=>findNext(-1);
  bar.querySelector('.d-find-next').onclick=()=>findNext(1);
  bar.querySelectorAll('[data-section]').forEach(b=>b.onclick=()=>{f.index=f.hits.findIndex(h=>h.section===b.dataset.section);findNext(0);});
  bar.querySelector('.d-find-close').onclick=()=>{unmountFindBar();detail.querySelector('.d-close')?.focus();};
  refreshDetailFind();
  // 深链/本地标题兜底打开时，搜索响应可能还在路上。
  if(!SEARCH_HITS&&searchQ)requestSearch();

}
document.addEventListener('keydown',e=>{
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='f'&&curDetail?.find){
    if(document.querySelector('#taxOverlay.show,#imgOverlay.show'))return;
    e.preventDefault();const input=document.querySelector('.d-find input');input?.focus();input?.select();
  }
});
function renderIdeaDetail(d){
  const active=d.status==="idea";
  const detail=document.getElementById("detail");detail.classList.add("idea-detail");
  const stateClass=active?"st-idea":"st-archived",stateLabel=active?"灵感":"已归档";
  detail.innerHTML=`<div class="d-head"><div class="crumb"><span class="stpill ${stateClass}">${stateLabel}</span><span class="sep">·</span>`+
    `<span class="id-pill"><span class="pid" title="点击复制 ID">${esc(d.id)}</span><button class="d-copy" title="复制 ID">${IC_COPY}</button></span>`+
    `<span class="sep">·</span><span class="idea-detail-time" title="${esc(d.created||d.updated||"")}">${esc(ideaTimeLabel(d.created||d.updated))}</span></div>`+
    (active?`<div class="tax-mode idea-detail-mode"><button class="on" data-m="read">阅读</button><button data-m="edit">编辑</button><button data-m="split">分屏</button></div>`:'<div></div>')+
    `<div class="d-head-actions">${active?`<button class="idea-promote">转为待办</button>`:""}`+
    `<button class="d-delete" type="button" title="删除灵感">${IC_TRASH}<span>删除</span></button><span class="d-head-sep" aria-hidden="true"></span>`+
    `<button class="d-close" title="关闭 (Esc)">${IC_X}</button></div></div>`+
    `<div class="d-body"><main class="idea-detail-main m-read"><div class="idea-detail-source">`+
    `<div class="idea-detail-save-error"><span>保存失败，请重试。</span><button type="button">重试</button></div>`+
    `<textarea class="idea-detail-ta" placeholder="写点什么 · 支持 Markdown · 可粘贴截图"></textarea></div>`+
    `<div class="idea-detail-split-line" aria-hidden="true"></div><div class="idea-detail-view">`+
    `<div class="idea-detail-rollback">灵感不能为空，已保留上一版</div><div class="idea-detail-content d-md"></div>`+
    `</div></main></div>`;
  const main=detail.querySelector(".idea-detail-main"),view=detail.querySelector(".idea-detail-view");
  const preview=detail.querySelector(".idea-detail-content");
  const ta=detail.querySelector(".idea-detail-ta"),error=detail.querySelector(".idea-detail-save-error"),rollback=detail.querySelector(".idea-detail-rollback");
  ta.value=d.idea_content||"";
  const uploaded=[];
  let mode="read",lastMode="edit",persisted=ta.value,saveTimer=null,saveChain=Promise.resolve(true),releaseGuard=null;
  try{lastMode=localStorage.getItem("pinsIdeaEditMode")||"edit";}catch(_){}
  if(!["edit","split"].includes(lastMode))lastMode="edit";
  const split=mdSplitController(ta,preview,{mode:"edit",emptyHtml:""});
  split.render();
  const resizeTa=()=>{
    if(mode==="split"){ta.style.height="100%";ta.style.overflowY="auto";return;}
    keepScroll(ta,()=>{
      ta.style.height="auto";ta.style.height=Math.max(120,ta.scrollHeight)+"px";ta.style.overflowY="hidden";
    });
  };
  const gcOrphan=()=>{if(uploaded.length){api("/api/asset-gc",{names:uploaded.splice(0)});}};
  const showError=()=>error.classList.add("show"),hideError=()=>error.classList.remove("show");
  const persist=()=>{
    const content=ta.value;
    saveChain=saveChain.then(async()=>{
      if(content===persisted){hideError();return true;}
      if(!content.trim())return true;
      try{
        const r=await api("/api/idea-edit",{id:d.id,text:content,raw:true});
        if(!r.ok)throw new Error(r.msg||"自动保存失败");
        persisted=content;hideError();return true;
      }catch(_){showError();return false;}
    });
    return saveChain;
  };
  const scheduleSave=()=>{
    clearTimeout(saveTimer);resizeTa();if(mode==="split")split.schedule();
    if(ta.value.trim())saveTimer=setTimeout(()=>{persist();},300);
  };
  const setMode=m=>{
    mode=m;main.className="idea-detail-main m-"+m;
    detail.querySelectorAll(".idea-detail-mode button").forEach(b=>b.classList.toggle("on",b.dataset.m===m));
    if(m==="read")split.render();
    split.setMode(m==="split"?"split":"edit");resizeTa();locateMatches();
  };
  const rollbackEmpty=()=>{
    if(ta.value.trim())return false;
    ta.value=persisted;hideError();split.render();rollback.classList.add("show");gcOrphan();return true;
  };
  const flushSave=async()=>{
    clearTimeout(saveTimer);
    if(rollbackEmpty()){setMode("read");return true;}
    return await persist();
  };
  const stopGuard=()=>{if(releaseGuard){releaseGuard();releaseGuard=null;}gcOrphan();};
  const startGuard=()=>{
    if(releaseGuard)return;
    let exitQueued=false;
    const beacon=()=>{
      if(exitQueued||!ta.value.trim()||ta.value===persisted)return;exitQueued=true;
      navigator.sendBeacon("/api/idea-edit",new Blob([JSON.stringify({id:d.id,text:ta.value,raw:true})],{type:"application/json"}));
    };
    releaseGuard=registerDetailEdit(()=>ta.value!==persisted,gcOrphan,flushSave,{autoSave:true,onBeacon:beacon,root:main});
  };
  const enterMode=(next,line)=>{
    if(!active)return;rollback.classList.remove("show");lastMode=next;startGuard();setMode(next);
    const target=typeof line==="number"?line:ta.value.split("\n").length-1;
    requestAnimationFrame(()=>{scrollTaToLine(ta,target,false,true);resizeTa();});
  };
  const leaveToRead=async()=>{
    if(mode==="read")return true;
    if(await flushSave()===false)return false;
    split.render();stopGuard();setMode("read");return true;
  };
  main.__ideaExit=leaveToRead;
  if(active){
    detail.querySelectorAll(".idea-detail-mode button").forEach(b=>b.onclick=async()=>{
      const next=b.dataset.m;if(next==="read"){await leaveToRead();return;}
      lastMode=next;try{localStorage.setItem("pinsIdeaEditMode",next);}catch(_){}enterMode(next);
    });
    view.onclick=e=>{
      if(mode!=="read"||e.target.closest("a,img,button")||!window.getSelection().isCollapsed)return;
      const blk=e.target.closest("[data-line]");let line=ta.value.split("\n").length-1;
      if(blk){
        const blocks=[...preview.querySelectorAll("[data-line]")],idx=blocks.indexOf(blk);
        line=idx>=0&&blocks[idx+1]?Math.max(+blk.dataset.line,+blocks[idx+1].dataset.line-1):line;
      }
      enterMode(lastMode,line);
    };
    attachImgPaste(ta,ta,uploaded,null,scheduleSave);
    ta.addEventListener("input",scheduleSave);
    ta.onkeydown=e=>{
      if(mdIndentKey(e,ta,scheduleSave))return;
      if(mdQuoteKey(e,ta,scheduleSave,true))return;
      mdHotkey(e,ta,scheduleSave);
    };
    error.querySelector("button").onclick=async()=>{if(await persist())hideError();};
  }
  const copyId=async anchor=>{await copyText(d.id);copyTip(anchor,"已复制 ID");};
  detail.querySelector(".id-pill .pid").onclick=e=>copyId(e.currentTarget);
  detail.querySelector(".id-pill .d-copy").onclick=e=>copyId(e.currentTarget);
  const promote=detail.querySelector(".idea-promote");if(promote)promote.onclick=async()=>{const fresh=await api("/api/task?id="+encodeURIComponent(d.id));openIdeaPromotion(fresh);};
  const removeIdea=async()=>{const r=await requestTaskRemoval(d);if(!r)return;if(!r.ok){alert((r.msg&&r.msg.msg)||r.msg||"删除失败");return;}closeDetail();load();};
  detail.querySelector(".d-delete").onclick=removeIdea;
  detail.querySelector(".d-close").onclick=requestCloseDetail;
  document.getElementById("overlay").classList.add("show");
}
async function openDetail(id,opts){
  opts=opts||{};
  // 全屏编辑弹层绑定的是当前详情里的那个输入框。详情 DOM 一旦重建（预览里点任务
  // 引用、状态/属性刷新等任何入口），弹层手里的就是一棵游离子树：之后 ✕ 收起时保存
  // 照样成功，但 syncRender 只更新了游离节点，页面上仍是重建那一刻的旧内容，直到
  // 再进一次编辑态退出才对上。所以重建前先按 ✕ 的语义收起弹层——自动保存
  // 场景等同保存——保存失败（弹层还开着）就放弃这次跳转，绝不带着游离编辑现场重建。
  if(document.getElementById("taxOverlay").classList.contains("show")){
    if(TAX_ONCLOSE)await TAX_ONCLOSE();
    if(document.getElementById("taxOverlay").classList.contains("show"))return;
  }
  // 详情内跳转/重载同样会销毁当前编辑 DOM，和点遮罩关闭具有相同的数据丢失风险。
  // 保存、显式取消会先注销 guard，因此正常流程不会多弹一次。
  if(DETAIL_EDIT_GUARDS.size){
    if(!await flushAutoDetailEdits())return;
    if(!await confirmDetailEditExit())return;
    discardDetailEdits();
  }
  if(!opts.data||!curDetail||curDetail.id!==id)await detectTools();
  const d=opts.data||await api("/api/task?id="+encodeURIComponent(id));
  if(!d||d.error){
    // 无效的深链任务 id（如 URL 里带的 ?task= 已被删除/打错）：清掉 URL 里的残留参数，
    // 避免用户之后刷新/分享这个链接又打到一个空结果
    const u=new URL(location.href);
    if(u.searchParams.get("task")===id){u.searchParams.delete("task");history.replaceState(history.state,"",u);}
    return;
  }
  // 返回栈在这里统一维护，调用方不用（也不应）自己压栈——新增跳转入口天然免疫遗漏：
  // - 返回箭头（back）：栈已由按钮自己 pop，这里不动；
  // - 抽屉已开且目标是另一个任务：必然是详情内跳转（全屏遮罩挡住了看板点击），压栈记录来路+滚动位置；
  // - 同任务刷新（状态/优先级/字段编辑后的 openDetail(d.id) 重渲染）：不算导航，保留栈；
  // - 抽屉未开（看板卡片/深链首次打开）：清空栈。
  // 同任务刷新（编辑标题/段落、改状态/优先级后的重渲染）：innerHTML 重建会把 .d-main
  // 滚动归零，先记住当前位置、渲染完恢复，避免每次保存都被弹回顶部
  let keepTop=null;
  if(!opts.back){
    if(curDetail&&curDetail.id!==id){
      const main=document.querySelector("#detail .d-main");
      navStack.push({id:curDetail.id,scrollTop:main?main.scrollTop:0});
    }else if(curDetail){
      const main=document.querySelector("#detail .d-main");
      if(main)keepTop=main.scrollTop;
    }else navStack=[];
  }
  const discardPending=d.discard_state==="pending";
  // 同一张卡的重绘（心跳/保存后刷新）保留用户切过的进度日志|对话视图；换卡即清零
  const sameDetail=curDetail&&curDetail.id===d.id;
  const find=Object.prototype.hasOwnProperty.call(opts,"q")
    ?(opts.q.trim()?{q:opts.q.trim(),index:0,at:opts.at||null}:null)
    :(sameDetail?curDetail.find:null);
  curDetail={find,id:d.id,status:d.status,discardPending,snapshot:detailSnapshot(d),data:d,
    view:sameDetail?curDetail.view:null,
    // 创建成功后清掉临时态，之后删光子任务时才能自然隐藏。
    subDraft:!!(sameDetail&&!d.has_children&&!d.parent&&!d.is_idea&&d.status!=="archived"&&!discardPending&&curDetail.subDraft)};
  if(d.is_idea){renderIdeaDetail(d);mountFindBar();return;}
  document.getElementById("detail").classList.remove("idea-detail");
  const proj=d.repo?esc(d.repo):"未分配";
  const readOnly=d.status==="archived"||discardPending;
  const showSub=!d.parent&&!d.is_idea&&(d.has_children||curDetail.subDraft);
  const lockTitle=d.status==="archived"?"归档任务不可编辑":"待废除任务已锁定；请先取消废除";
  const editLock=readOnly?` disabled aria-disabled="true" title="${lockTitle}"`:"";
  // 灵感/待办还没开工：不显示「未分配」占位，也不展示工作区/分支
  const started=!["idea","backlog"].includes(d.status);
  // 项目在开工前始终可改：已分配项目也要渲染成选择器，不能因为有值就退化成
  // 只读文本。进入 doing 后锁定，缺少工作区的异常恢复仍走下方专门的启动面板。
  const projectEditable=!started&&!readOnly;
  const ruVal=d.repo_url||d.eff_repo_url||"";
  const stLbl=(DATA.cols.find(([s])=>s===d.status)||[d.status,d.status])[1];
  const pcur=d.priority||"P1";
  const secondTimeLabel=d.status==="done"?"完成":(d.status==="archived"?"归档":"更新");
  const secondTimeValue=d.status==="done"?(d.done_at||d.updated):
    (d.status==="archived"?(d.archived_at||d.updated):(d.updated||d.created));
  // 选项文案：状态带列头同款彩色图标，优先级带色点+同色文字
  const prioOpt=p=>`<span class="pdot" style="background:${PColor[p]}"></span><span style="color:${PColor[p]}">${p}</span>`;
  const row=(k,v,cls="")=>`<div class="s-row${cls?` ${cls}`:""}"><span class="s-k">${k}</span><span class="s-v">${v}</span></div>`;
  // 父任务已有子任务，层级规则决定它不能再归属到其它需求，直接省略无效字段；
  // 其余任务把「当前归属」和「修改入口」拆开：标题只负责跳转，统一由下拉 icon 选择、更换或解除归属。
  const parentRow=d.has_children
    ? ""
    : row("归属需求",`<span class="parent-field">${d.parent
        ? `<button class="d-parent" id="d-parent-link" title="打开归属需求">🔗 ${esc(d.parent_title||d.parent)}（${esc(d.parent)}）</button>`
        : ""}<button class="d-parent-menu dd-trigger" id="d-parent"${editLock}${readOnly?'':` title="${d.parent?"更改":"设置"}归属需求"`} aria-label="${d.parent?"更改":"设置"}归属需求">${IC_EDIT}</button></span>`);
  const launchErr=d.launch_error||LAUNCH_FAIL.get(d.id)||"",launchPending=d.launch_state==="pending",needsWorkspace=!!d.needs_workspace;
  const availableTools=DATA.available_tools||[];
  const agentTool=d.owner_tool||d.launch_tool||"";
  const sessionToolRow=(t,kind)=>{
    const associationOnly=kind==="select"&&needsWorkspace;
    return `<span class="session-tool">${toolPickLabel(t)}</span>`+
      `<span class="session-kind ${kind}${associationOnly?" association":""}"${associationOnly?' aria-label="关联"':""}>${kind==="resume"?"恢复":(kind==="switch"?"切换":(needsWorkspace?IC_CHECK:(d.status==="doing"?"启动":"选择")))}</span>`;
  };
  // 工具行只负责选择 / 切换工具：已有工具时排除当前项，避免把「恢复当前会话」
  // 混进工具选择器；恢复动作只属于下方会话 ID。
  const toolAlternatives=availableTools=>agentTool
    ?availableTools.filter(t=>toolBase(t)!==toolBase(agentTool))
    :availableTools;
  const menuItemsFor=tools=>toolAlternatives(tools).map(t=>[
    d.session_id?`restart:${t}`:`select:${t}`,
    sessionToolRow(t,agentTool?"switch":"select")]);
  const needsTool=!!d.needs_tool&&!launchErr;
  const noTools=needsTool&&availableTools.length===0;
  // 交互轮次和产物只认后端从进度日志派生的 pins start 成功事实。doing、预选工具、
  // session 字段或轮次数都不在前端拼装成替代条件，避免再次漏掉未真正启动的状态。
  const showExecutionDetails=!!d.start_succeeded;
  // 对话视图可用：有 sidecar 数据，或至少成功启动过（此时退回展示进度日志里的 update 摘要）。
  const chatCtx=detailChatCtx(d);
  const showChatTab=chatCtx.available;
  const launchTool=d.launch_tool||d.owner_tool||"";
  // 失败面板的「切换」候选按本次失败的工具排除，不能复用按 owner_tool 过滤的
  // 常规工具切换候选：首次执行失败时任务还没成功 start，owner_tool 仍为空，
  // 失败工具会同时出现在「重试」和「切换」里。
  const launchDiagnostic=d.launch_log||launchErr;
  const launchClock=((String(d.launch_at||"").match(/\d{2}:\d{2}:\d{2}/)||[])[0]||"");
  const launchLogLines=launchDiagnostic?launchDiagnostic.split("\n").length:0;
  const hasFullLaunchLog=!!launchDiagnostic&&launchDiagnostic!==launchErr;
  const launchMeta=(launchTool||d.launch_at)?`<div class="launch-panel-meta">`+
    (launchTool?`<span class="launch-panel-tool"><strong>使用工具</strong>${toolPickLabel(launchTool)}</span>`:"")+
    (d.launch_at?`<span>尝试时间 ${esc(d.launch_at)}</span>`:"")+`</div>`:"";
  const launchPanel=discardPending
    ?`<section class="launch-panel discard"><span class="launch-mark">!</span><div><div class="launch-panel-title">${d.discard_error?"删除受阻":"待删除 · 等待会话退出"}</div><div class="launch-panel-msg">${d.discard_error?esc(d.discard_error)+"。":""}任务卡、worktree 与本地分支暂时保留。关闭所有关联会话后会自动执行；如需继续任务，请先取消废除。</div></div><div class="launch-panel-actions"><button id="d-cancel-discard" type="button">取消废除</button></div></section>`
    :launchPending
    ?`<section class="launch-panel pending"><span class="launch-mark">…</span><div><div class="launch-panel-title">Agent 正在启动</div><div class="launch-panel-msg">正在创建终端会话并等待 Agent 绑定任务。</div>${launchMeta}</div></section>`
    :(needsWorkspace?`<section class="launch-panel missing"><span class="launch-mark">!</span><div><div class="launch-panel-title">Agent 未启动</div><div class="launch-panel-msg">未分配仓库或工作区。选择一个工作区后即可启动 Agent 会话。</div></div><div class="launch-panel-actions"><button class="primary" id="d-pick-workspace" type="button">${IC_FOLDER} 选择工作区并启动</button></div></section>`
    :(noTools?`<section class="launch-panel missing"><span class="launch-mark">!</span><div><div class="launch-panel-title">未检测到可用的 AI 工具</div><div class="launch-panel-msg">本机没有找到 Claude Code、Codex、trae-cli 或 Antigravity CLI 的可执行文件。安装其一后回到这里启动。</div></div></section>`
    :(needsTool?`<section class="launch-panel missing"><span class="launch-mark">!</span><div><div class="launch-panel-title">Agent 未启动</div><div class="launch-panel-msg">还没有选择 AI 工具，Agent 尚未启动。选择工具即可启动会话。</div></div><div class="launch-panel-actions"><button class="primary dd-trigger" id="d-pick-tool" type="button">${IC_EDIT} 选择 AI 工具并启动</button></div></section>`:"")));
  const detailTagValues=d.tags||[];
  const detailTags=detailTagValues.map(tag=>tagChipHTML(tag,"",true)).join("")+
    (readOnly?"":`<button type="button" class="detail-field-edit dd-trigger" id="d-tags" title="编辑标签" aria-label="编辑标签">${IC_EDIT}</button>`);
  const propertyBody=
    row("优先级",`<button class="prio dd-trigger ${PClass[pcur]||"p1"}" id="d-prio"${editLock}>${pcur}</button>`)+
    row("标签",`<span class="detail-tags">${detailTags}</span>`)+
    parentRow;
  const worktreeValue=d.worktree||d.eff_worktree||"",branchValue=d.branch||d.eff_branch||"";
  const inheritedWorktree=!d.worktree&&!!d.eff_worktree,gitSlug=gitRemoteSlug(ruVal);
  const gitDisplay=branchValue?(gitSlug||ruVal):ruVal,gitCopyValue=ruVal+(branchValue?" @ "+branchValue:"");
  const worktreeStatusLabel=d.worktree_state==="pending"?"worktree 状态待确认":WORKTREE_STATUS_LABELS[d.worktree_state];
  const workspaceBody=
    (worktreeStatusLabel?row("清理状态",esc(worktreeStatusLabel))+(d.worktree_error?`<div class="worktree-detail">${esc(d.worktree_error)}</div>`:""):"")+
    ((ruVal||branchValue)?row("Git",`<span class="git-summary"><span class="field-copy git-copy"><span class="git-summary-value" title="${esc(gitCopyValue||branchValue)}">${IC_BRANCH}<span class="mono">${esc(gitDisplay)}${branchValue?` <span class="git-branch-inline">@ ${esc(branchValue)}</span>`:""}</span></span>${ruVal?`<button class="s-copy" id="d-repourl-copy" title="${branchValue?"复制 Git 地址与分支":"复制完整 Git 地址"}">${IC_COPY}</button>`:""}</span></span>`):"")+
    (worktreeValue?row("目录",`<span class="workspace-directory"><span class="mono workspace-link${inheritedWorktree?" muted":""}" id="d-worktree-open" role="link" tabindex="0" title="在 Finder 中打开：${esc(shortPath(worktreeValue))}" aria-label="在 Finder 中打开工作区">${inheritedWorktree?"继承父需求：":""}${esc(shortPath(worktreeValue))}</span></span>`):"");
  // 重开 / 切换已有任务失败时旧 session_id 会继续保留，供诊断和后续成功握手使用；
  // 但它不能盖住本轮 launch_error。失败入口优先占据会话行，成功后 launch_error 被
  // 清除，原会话 ID 与恢复动作才重新出现。
  const agentSessionValue=launchErr
    ?`<button class="agent-launch-alert dd-trigger" id="d-launch-alert" type="button" aria-label="查看 Agent 启动失败详情"><span class="agent-launch-alert-mark">!</span><span>启动失败</span></button>`
    :`<span class="agent-session-id"><span class="sess-id"><span class="mono" title="${esc(d.session_id)}">${esc(d.session_id)}</span><button class="s-copy" id="d-session-copy" title="复制会话 ID">${IC_COPY}</button></span></span>`;
  const agentToolValue=agentTool
    ?`<span class="agent-tool">${toolChip(agentTool)}<span class="agent-tool-label">${esc(toolLabel(agentTool))}</span></span>`
    :`<span class="s-empty">未选择</span>`;
  const agentToolAction=agentTool?"切换 AI 工具":"选择 AI 工具";
  const showAgentToolMenu=!launchErr&&!launchPending&&!needsTool;
  const agentToolMenu=showAgentToolMenu
    ?`<button class="${agentTool?"agent-action-menu":"detail-field-edit"} agent-tool-menu dd-trigger" id="d-agent-menu" title="${agentToolAction}" aria-label="${agentToolAction}"${discardPending?" disabled":""}>${agentTool?IC_SWITCH+"<span>切换</span>":IC_EDIT}</button>`
    :"";
  const agentSessionRow=(d.session_id||launchErr)
    ?row("会话",`<span class="agent-session-value">${agentSessionValue}${d.session_id&&!launchErr?`<button class="agent-action-menu agent-session-menu" id="d-agent-session-menu" title="${launchPending?"Agent 启动中，请稍候":"恢复当前会话"}" aria-label="恢复当前会话"${discardPending||launchPending?" disabled":""}>${IC_REFRESH}<span>恢复</span></button>`:""}</span>`)
    :"";
  const agentBody=row("工具",`<span class="agent-tool-value">${agentToolValue}${agentToolMenu}</span>`)+agentSessionRow+
    (showExecutionDetails?row("交互轮次",showChatTab
      ?`<button type="button" class="turn-count" id="d-turns" title="查看对话">${d.turns||0} 轮<span class="turn-go">›</span></button>`
      :`<span class="turn-count">${d.turns||0} 轮</span>`):"")+launchPanel;
  const repoInteractive=projectEditable||needsWorkspace;
  const repoLabel=d.repo?proj:"未分配项目";
  const repoControl=repoInteractive
    ?`<button class="repo-pill${d.repo?"":" unassigned"} dd-trigger" id="${projectEditable?"d-repo-pick":"d-nav-workspace-pick"}" title="${d.repo?"更改项目":"选择项目"}">${IC_FOLDER}<span>${repoLabel}</span><span class="repo-chev">${IC_CHEV}</span></button>`
    :`<span class="repo-pill${d.repo?"":" unassigned"}" id="d-repo-value" title="${esc(shortPath(worktreeValue)||"")}">${IC_FOLDER}<span>${repoLabel}</span></span>`;
  const docsHtml=renderTaskDocuments(d);
  hideLaunchTip();
  document.getElementById("detail").innerHTML=
    `<div class="d-head"><div class="crumb">`+
      (navStack.length?`<button class="d-back" title="返回上一个任务">${IC_ARROW_L}</button>`
        :DIAG_RETURN?`<button class="d-back d-back-diag" title="返回系统诊断">${IC_ARROW_L}</button>`:"")+
      `${repoControl}<span class="sep">·</span>`+
      `<span class="id-pill"><span class="pid" title="点击复制 ID">${d.id}</span><button class="d-copy" title="复制 ID">${IC_COPY}</button></span>`+
      `<span class="sep">·</span><button class="stpill dd-trigger ${STATUS_PILL[d.status]||"st-backlog"}" id="d-status"${editLock}>${esc(stLbl)}</button>`+
      `</div>`+
      `<div class="d-head-actions"><button class="d-delete" title="${discardPending?'待废除任务已锁定':'删除任务'}"${discardPending?' disabled':''}>${IC_TRASH}<span>删除</span></button>`+
      `<span class="d-head-sep" aria-hidden="true"></span><button class="d-close" title="关闭 (Esc)">${IC_X}</button></div></div>`+
    `<div class="d-body${readOnly?" detail-readonly":""}"><div class="d-main"><h2 class="d-title"><span class="d-title-line"><span class="d-title-copy">`+
      (readOnly?`<span class="t-txt">${titleHtml(d.title)}</span>`:`<span class="text-edit-wrap title-edit-wrap" data-kind="title" data-base-hash="${esc((d.text_fields&&d.text_fields.title&&d.text_fields.title.base_hash)||"")}"><span class="text-edit-msg"></span><input class="d-title-in existing-text" readonly value="${esc(d.title||"")}"><button type="button" class="text-edit-trigger" title="编辑标题" aria-label="编辑标题">${IC_EDIT}</button></span>`)+`</span>`+
      `<span class="d-title-times"><span class="d-title-time"><span class="time-label">创建</span><span class="time-value">${esc(detailTime(d.created))}</span></span>`+
      `<span class="d-title-time"><span class="time-label">${secondTimeLabel}</span><span class="time-value">${esc(detailTime(secondTimeValue))}</span></span></span></span></h2>`+
      `<div class="d-md">${renderBody(d.body,d.status,d.owner_tool,showSub?{stages:d.stages||[],done:d.children_done||0,total:d.children_total||0}:null,discardPending,d.text_fields,chatCtx)}</div></div>`+
    `<aside class="d-side">`+
      sideGroup("properties","属性",IC_PROPERTIES,propertyBody)+
      (workspaceBody?sideGroup("workspace","工作区",IC_WORKSPACE,workspaceBody):"")+
      sideGroup("agent","AI 工具",IC_AGENT,agentBody)+
      (showExecutionDetails?sideGroup("artifacts","产物",IC_ARTIFACTS,docsHtml,String(d.document_count||0),true,!d.document_count):"")+`</aside></div>`;
  document.querySelectorAll("#detail .s-group-toggle").forEach(button=>button.onclick=()=>{
    const group=button.closest(".s-grp"),title=button.dataset.title;
    group.classList.toggle("collapsed");
    const open=!group.classList.contains("collapsed");
    button.setAttribute("aria-expanded",String(open));
    button.setAttribute("aria-label",(open?"收起":"展开")+title);
  });
  document.querySelectorAll("#detail .doc-side-subtoggle").forEach(button=>button.onclick=()=>{
    const group=button.closest(".doc-side-subgroup"),title=button.dataset.title;
    group.classList.toggle("collapsed");
    const open=!group.classList.contains("collapsed");
    button.setAttribute("aria-expanded",String(open));
    button.setAttribute("aria-label",(open?"收起":"展开")+title);
  });
  document.querySelectorAll("#detail .doc-side-cluster-toggle").forEach(button=>button.onclick=()=>{
    const cluster=button.closest(".doc-side-cluster");cluster.classList.toggle("collapsed");
    const open=!cluster.classList.contains("collapsed");
    button.setAttribute("aria-expanded",String(open));button.setAttribute("aria-label",(open?"收起":"展开")+"图片");
  });
  document.querySelectorAll("#detail .doc-side-search-open").forEach(button=>button.onclick=()=>{
    const group=button.closest(".doc-side-subgroup"),wrap=group.querySelector(".doc-side-search-wrap"),toggle=group.querySelector(".doc-side-subtoggle");
    group.classList.remove("collapsed");toggle.setAttribute("aria-expanded","true");toggle.setAttribute("aria-label","收起"+button.dataset.title);
    button.hidden=true;wrap.hidden=false;wrap.querySelector(".doc-side-search").focus();
  });
  document.querySelectorAll("#detail .doc-side-search").forEach(input=>{
    const group=input.closest(".doc-side-subgroup"),empty=group.querySelector(".doc-side-filter-empty");
    const apply=()=>{
      const query=input.value.trim().toLocaleLowerCase();let visible=0;
      group.querySelectorAll(".doc-side-item").forEach(item=>{item.hidden=!!query&&!item.dataset.docSearch.includes(query);if(!item.hidden)visible++;});
      group.querySelectorAll(".doc-side-cluster").forEach(cluster=>{cluster.hidden=!Array.from(cluster.querySelectorAll(".doc-side-item")).some(item=>!item.hidden);});
      empty.hidden=!query||visible>0;
    };
    input.oninput=apply;
    const close=input.closest(".doc-side-search-wrap").querySelector(".doc-side-search-close");
    close.onclick=()=>{input.value="";apply();close.closest(".doc-side-search-wrap").hidden=true;group.querySelector(".doc-side-search-open").hidden=false;};
    input.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();close.click();}};
  });
  document.querySelector(".d-close").onclick=requestCloseDetail;
  syncDetailTitleHeight();
  bindProgressSection(d);
  if(chatCtx.available&&chatCtx.view==="chat")loadDetailChat(d);
  const detailDelete=document.querySelector("#detail .d-delete");
  detailDelete.onclick=async()=>{
    if(discardPending)return;
    if(DETAIL_EDIT_GUARDS.size){
      if(!await confirmDetailEditExit())return;
      discardDetailEdits();
      await openDetail(d.id);
    }
    const r=await requestTaskRemoval(d);
    if(!r)return;
    if(!r.ok){alert((r.msg&&r.msg.msg)||r.msg||"删除失败");return;}
    closeDetail();
    toast(r.msg.pending?"待删除 · 等待会话退出":"✓ 已删除"+(d.parent?"子任务":"任务"));
    await load();
  };
  const backBtn=document.querySelector("#detail .d-back");
  if(backBtn)backBtn.onclick=()=>{
    const prev=navStack.pop();
    if(prev)openDetail(prev.id,{back:true,scrollTop:prev.scrollTop});
    else closeDetail();   // .d-back-diag：由 closeDetail 统一负责回面板
  };
  if(opts.back&&typeof opts.scrollTop==="number"){
    const main=document.querySelector("#detail .d-main");
    if(main)main.scrollTop=opts.scrollTop;
  }else if(keepTop!=null){
    const main=document.querySelector("#detail .d-main");
    if(main)main.scrollTop=keepTop;  // 内容变短时浏览器自动收敛到最大可滚动值
  }
  // 标题吸顶状态：正文一滚动就加 .stuck（白底+分隔线+单行截断）。标题是滚动容器
  // 第一个子元素、盒子天然贴着容器顶缘（顶距在自己的 padding 里），所以判定就是 scrollTop>0。
  // 用 scroll 监听而不是 IntersectionObserver：handler 挂在节点上，innerHTML 重渲染随节点一起丢弃重建，无需 disconnect
  const dmain=document.querySelector("#detail .d-main"),dtitle=document.querySelector("#detail .d-title");
  if(dmain&&dtitle){
    const syncStuck=()=>dtitle.classList.toggle("stuck",dmain.scrollTop>2);
    dmain.onscroll=syncStuck;syncStuck();
  }
  const iconCopy=(b,text,msg)=>async()=>{
    await copyText(text);copyTip(b,msg);b.innerHTML=IC_CHECK;b.classList.add("done");
    setTimeout(()=>{b.innerHTML=IC_COPY;b.classList.remove("done");},1200);};
  const dcp=document.querySelector(".d-copy");dcp.onclick=iconCopy(dcp,d.id,"已复制 "+d.id);
  const pidEl=document.querySelector("#detail .pid");
  if(pidEl)pidEl.onclick=dcp.onclick;
  const scp=document.getElementById("d-session-copy");
  if(scp)scp.onclick=iconCopy(scp,d.session_id);
  const cancelDiscard=document.getElementById("d-cancel-discard");
  if(cancelDiscard)cancelDiscard.onclick=async()=>{
    cancelDiscard.disabled=true;
    const r=await api("/api/discard-cancel",{id:d.id});
    if(!r.ok){toast("⚠ "+(r.msg||"取消废除失败"));cancelDiscard.disabled=false;return;}
    toast("✓ 已取消废除，任务恢复为可操作状态");
    await loadWithDetail(d.id);
  };
  const agentMenu=document.getElementById("d-agent-menu");
  const agentSessionMenu=document.getElementById("d-agent-session-menu");
  // 「切换」与「恢复」都会新起一次启动：请求在途时两个入口一起锁住，避免交叉触发。
  // 请求返回后卡片已是启动中，重绘时「切换」隐藏、「恢复」按 launchPending 保持禁用。
  const lockAgentActions=on=>{for(const b of [agentMenu,agentSessionMenu])if(b)b.disabled=on;};
  if(agentMenu)agentMenu.onclick=async()=>{
    if(ddFor==="d-agent-menu"){closeDD();return;}
    const toolMenuItems=menuItemsFor(await detectTools());
    if(!agentMenu.isConnected)return;
    if(!toolMenuItems.length){toast(toolStatus==="error"?missingToolsMessage():"没有可切换的 AI 工具");return;}
    openMenu("d-agent-menu",agentMenu,toolMenuItems,"",async v=>{
      lockAgentActions(true);
      let r,launchFromSelection=false;
      if(v.startsWith("restart:"))r=await launchAgent(d.id,"restart",v.slice("restart:".length));
      else{
        const tool=v.slice("select:".length);
        launchFromSelection=d.status==="doing"&&!!worktreeValue&&!needsWorkspace;
        r=launchFromSelection?await launchAgent(d.id,"execute",tool):await api("/api/fields",{id:d.id,owner_tool:tool});
      }
      lockAgentActions(false);
      if(r.ok){
        if(v.startsWith("restart:")||launchFromSelection){
          const fallback=v.startsWith("restart:")?"已切换工具并新建会话":"正在启动 Agent";
          toast("✓ "+(r.msg&&r.msg!=="ok"?r.msg:fallback));
        }
        await load();openDetail(d.id);
      }else toast("⚠ "+(r.msg||"AI 工具操作失败"));
    },agentToolAction);
  };
  if(agentSessionMenu)agentSessionMenu.onclick=async()=>{
    if(ddFor==="d-agent-menu")closeDD();
    lockAgentActions(true);
    const r=await launchAgent(d.id,"resume","");
    lockAgentActions(false);
    if(r.ok){
      toast("✓ "+(r.msg&&r.msg!=="ok"?r.msg:"已在原工作区恢复会话"));
      await load();openDetail(d.id);
    }else toast("⚠ "+(r.msg||"恢复失败"));
  };
  const launchAlert=document.getElementById("d-launch-alert");
  if(launchAlert)launchAlert.onclick=async e=>{
    e.stopPropagation();
    if(ddFor==="d-launch-alert"){closeDD();return;}
    const availableTools=await detectTools();
    if(!launchAlert.isConnected)return;
    const launchSwitchTools=availableTools.filter(t=>toolBase(t)!==toolBase(launchTool));
    closeDD();ddFor="d-launch-alert";launchAlert.classList.add("open");
    const m=document.getElementById("ddMenu");
    m.className="launch-failure-menu show";
    m.innerHTML=`<div class="launch-failure-head">${IC_ALERT}<span>Agent 启动失败</span></div>`+
      ((launchTool||launchClock)?`<div class="launch-failure-context">${launchTool?`<span class="tool-context">${toolPickLabel(launchTool)}</span>`:""}${launchTool&&launchClock?'<span class="dotsep">·</span>':""}${launchClock?`<time title="${esc(d.launch_at||"")}">${esc(launchClock)}</time>`:""}</div>`:"")+
      `<div class="launch-diagnostic"><div class="launch-diagnostic-head"><span class="launch-diagnostic-title">诊断</span><button class="launch-diagnostic-copy" id="d-launch-log-copy" type="button">${IC_COPY}<span>复制</span></button></div>`+
      `<div class="launch-diagnostic-body">${esc(launchErr)}</div>`+
      (hasFullLaunchLog?`<button class="launch-log-more" id="d-launch-log-more" type="button" aria-expanded="false"><span>完整日志（${launchLogLines} 行）</span>${IC_CHEV}</button><pre class="launch-log-full">${esc(launchDiagnostic)}</pre>`:"")+`</div>`+
      (()=>{
        // 任务分支只在原电脑上：除了回原电脑 push，也允许放弃那部分工作从主干重新开始。
        const freshBranchBtn=d.launch_fix==="fresh_branch"&&launchTool
          ?`<button id="d-fresh-branch" class="launch-fresh-branch" type="button">${IC_BRANCH}<span>从主干重新开始</span></button>`:"";
        const switchList=(header,tools)=>`<div class="launch-switch-list" role="menu"><div class="mh">${header}</div>`+
          tools.map(t=>`<button role="menuitem" type="button" data-switch-tool="${esc(t)}">${toolPickImg(t)}<span>${esc(toolLabel(t))}</span></button>`).join("")+`</div>`;
        if(availableTools.includes(resumeTool(launchTool))){
          const label=esc(toolLabel(launchTool)),solo=launchSwitchTools.length?"":" solo";
          return `<div class="launch-failure-actions"><div class="launch-retry-split${solo}">`+
            `<button id="d-retry-current" class="launch-retry-main" type="button" aria-label="重试 ${label}">${IC_REFRESH}<span class="verb">重试</span><span class="sep"></span>${toolPickImg(launchTool)}<span class="nm">${label}</span></button>`+
            (launchSwitchTools.length?`<button class="launch-switch-toggle" id="d-switch-toggle" type="button" aria-label="切换工具" aria-expanded="false">${IC_CHEV}</button>`:"")+
            `</div>`+(launchSwitchTools.length?switchList("切换到",launchSwitchTools):"")+freshBranchBtn+`</div>`;
        }
        if(!availableTools.length)return `<div class="launch-failure-actions">${esc(missingToolsMessage())}</div>`;
        return `<div class="launch-failure-actions"><div class="launch-retry-split solo">`+
          `<button id="d-switch-toggle" class="launch-retry-main" type="button" aria-label="选择工具启动" aria-expanded="false">${IC_LAUNCH_PLAY}<span class="nm">选择工具启动</span><span style="margin-left:auto;display:inline-flex">${IC_CHEV}</span></button>`+
          `</div>`+switchList("启动工具",availableTools)+`</div>`;
      })();
    const r=launchAlert.getBoundingClientRect(),margin=8;
    const repositionLaunchMenu=()=>{
      const mw=m.offsetWidth,mh=m.offsetHeight;
      m.style.left=Math.max(margin,Math.min(r.right-mw,window.innerWidth-mw-margin))+"px";
      let top=r.bottom+6;if(top+mh>window.innerHeight-margin)top=Math.max(margin,r.top-mh-6);
      m.style.top=top+"px";
    };
    repositionLaunchMenu();
    const split=m.querySelector(".launch-retry-split");
    const switchList=m.querySelector(".launch-switch-list");
    const switchToggle=m.querySelector("#d-switch-toggle");
    const retryCurrent=m.querySelector("#d-retry-current");
    // 主体 = 有 launchTool 时的重试按钮，否则「选择工具启动」开关本身。
    const mainBtn=retryCurrent||switchToggle;
    const setBusy=tool=>{
      if(!split)return;
      split.classList.add("busy");
      if(retryCurrent)retryCurrent.disabled=true;
      if(switchToggle&&switchToggle!==retryCurrent)switchToggle.disabled=true;
      if(switchList)switchList.classList.remove("open");
      if(switchToggle&&switchToggle!==retryCurrent)switchToggle.setAttribute("aria-expanded","false");
      const target=retryCurrent?retryCurrent:switchToggle;
      // 进行中文案随动作变化：点主体是「重试中」，从列表切换是「切换中」，首次执行（无 launchTool）是「启动中」。
      const verb=!launchTool?"启动中":(tool===launchTool?"重试中":"切换中");
      if(target)target.innerHTML=`<span class="launch-retry-spin"></span><span class="verb">${verb}</span><span class="sep"></span>${toolPickImg(tool)}<span class="nm">${esc(toolLabel(tool))}</span>`;
    };
    const launchWith=async tool=>{
      setBusy(tool);
      const lr=await launchAgent(d.id,"execute",tool);
      toast(lr.ok?(tool===launchTool?"✓ 正在重试当前工具":`✓ 正在切换到 ${toolLabel(tool)}`):("⚠ "+(lr.msg||"启动失败")));
      closeDD();await load();if(curDetail&&curDetail.id===d.id)openDetail(d.id);
    };
    const toggleSwitchList=()=>{
      if(!switchList)return;
      const open=switchList.classList.toggle("open");
      if(switchToggle)switchToggle.setAttribute("aria-expanded",String(open));
      if(!open)switchList.querySelectorAll(".hl").forEach(el=>el.classList.remove("hl"));
      repositionLaunchMenu();
    };
    if(retryCurrent)retryCurrent.onclick=ev=>{ev.stopPropagation();launchWith(launchTool);};
    const freshBranch=m.querySelector("#d-fresh-branch");
    if(freshBranch)freshBranch.onclick=async ev=>{
      ev.stopPropagation();closeDD();
      if(!await confirmFreshBranch(d.branch||d.eff_branch))return;
      const lr=await launchAgent(d.id,"execute",launchTool,{fresh_branch:true});
      toast(lr.ok?"✓ 已从主干重新开始":("⚠ "+(lr.msg||"启动失败")));
      await load();if(curDetail&&curDetail.id===d.id)openDetail(d.id);
    };
    if(switchToggle)switchToggle.onclick=ev=>{ev.stopPropagation();toggleSwitchList();};
    // 无 launchTool 时主体即开关，聚焦后回车展开列表；有 launchTool 时回车直接重试。
    if(mainBtn)mainBtn.focus();
    m.querySelectorAll("[data-switch-tool]").forEach(item=>item.onclick=ev=>{
      ev.stopPropagation();launchWith(item.dataset.switchTool);
    });
    m.onkeydown=ev=>{
      const listOpen=switchList&&switchList.classList.contains("open");
      if(ev.key==="Escape"){
        // 全局 keydown 也在监听 Esc 并会 closeDD：这里必须截断冒泡，否则
        // 「先收起列表、再按一次才关弹层」的两段式会被一次 Esc 直接关掉。
        ev.preventDefault();ev.stopPropagation();
        if(listOpen){toggleSwitchList();if(switchToggle)switchToggle.focus();return;}
        closeDD();launchAlert.focus();return;
      }
      if(listOpen&&(ev.key==="ArrowDown"||ev.key==="ArrowUp"||ev.key==="Enter")){
        const items=[...switchList.querySelectorAll("[data-switch-tool]")];
        if(!items.length)return;
        let idx=items.findIndex(el=>el.classList.contains("hl"));
        if(ev.key==="Enter"){ev.preventDefault();(idx>=0?items[idx]:items[0]).click();return;}
        ev.preventDefault();
        idx=ev.key==="ArrowDown"?(idx+1)%items.length:(idx<=0?items.length-1:idx-1);
        items.forEach(el=>el.classList.remove("hl"));items[idx].classList.add("hl");
      }
    };
    const launchLogMore=m.querySelector("#d-launch-log-more");
    if(launchLogMore)launchLogMore.onclick=ev=>{
      ev.stopPropagation();const diagnostic=launchLogMore.closest(".launch-diagnostic");
      const open=diagnostic.classList.toggle("open");launchLogMore.setAttribute("aria-expanded",String(open));
      launchLogMore.querySelector("span").textContent=open?"收起完整日志":`完整日志（${launchLogLines} 行）`;
      repositionLaunchMenu();
    };
    const launchLogCopy=m.querySelector("#d-launch-log-copy");
    launchLogCopy.onclick=async ev=>{
      ev.preventDefault();ev.stopPropagation();
      await copyText(launchDiagnostic);copyTip(launchLogCopy,"已复制完整诊断日志");
    };
  };
  const pickWorkspace=document.getElementById("d-pick-workspace");
  if(pickWorkspace)pickWorkspace.onclick=e=>{
    e.stopPropagation();pickWorkspaceAndLaunch(d,pickWorkspace);
  };
  const navWorkspacePick=document.getElementById("d-nav-workspace-pick");
  if(navWorkspacePick)navWorkspacePick.onclick=e=>{
    e.stopPropagation();pickWorkspaceAndLaunch(d,navWorkspacePick);
  };
  const pickTool=document.getElementById("d-pick-tool");
  if(pickTool)pickTool.onclick=e=>{
    e.stopPropagation();
    pickToolAndLaunch(d.id,pickTool,"execute",null,"选择 AI 工具并启动","detail");
  };
  const rucp=document.getElementById("d-repourl-copy");
  if(rucp)rucp.onclick=iconCopy(rucp,gitCopyValue);
  const wtOpen=document.getElementById("d-worktree-open");
  if(wtOpen)wtOpen.onclick=async e=>{
    e.stopPropagation();
    const selection=window.getSelection();
    if((selection&&!selection.isCollapsed&&selection.containsNode(wtOpen,true))||wtOpen.getAttribute("aria-disabled")==="true")return;
    wtOpen.setAttribute("aria-disabled","true");
    try{
      const r=await api("/api/open-workspace",{id:d.id});
      toast((r.ok?"✓ ":"⚠ ")+(r.msg||"Finder 操作失败"));
    }catch(_){toast("⚠ Finder 操作失败，请重试");}
    finally{wtOpen.removeAttribute("aria-disabled");}
  };
  if(wtOpen)wtOpen.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();wtOpen.click();}};
  const stBtn=document.getElementById("d-status");
  // 状态下拉的候选与后端 board_set_status 的守卫对齐：便签期的 idea 只能去
  // 进行中/归档；「灵感」是出生类型不是可回退状态，只有 idea 出身的卡才保留该项
  stBtn.onclick=()=>ddFor==="d-status"?closeDD():openMenu("d-status",stBtn,
    DATA.cols.filter(([s])=>d.status==="idea"
        ?["idea","doing","archived"].includes(s)
        :(s!=="idea"||d.is_idea))
      .map(([s,l])=>[s,(STATUS_ICON[s]||"")+`<span>${esc(l)}</span>`]),d.status,
    async v=>{const r=await moveTask(d.id,v);
      if(!r.ok&&r.msg)toast("⚠ "+r.msg);
      else if(r.ok&&r.msg&&String(r.msg).startsWith("⚠"))toast(r.msg);
      await loadWithDetail(d.id);
      if(r.ok&&v==="doing"&&d.status!=="doing"){
        await launchDoingTaskFromDetail(d.id);
      }});
  const prBtn=document.getElementById("d-prio");
  prBtn.onclick=()=>ddFor==="d-prio"?closeDD():openMenu("d-prio",prBtn,
    ["P0","P1","P2","P3"].map(p=>[p,prioOpt(p)]),pcur,
    async v=>{await api("/api/priority",{id:d.id,level:v});load();openDetail(d.id);});
  document.querySelectorAll("#detail .task-tag[data-tag]").forEach(chip=>chip.onclick=e=>{e.stopPropagation();toggleTagFilter(chip.dataset.tag);});
  const detailTagEdit=document.getElementById("d-tags");
  if(detailTagEdit)detailTagEdit.onclick=()=>openTagPicker("d-tags",detailTagEdit,d.tags||[],"edit",async next=>{
    const r=await api("/api/tags",{id:d.id,tags:next});
    if(!r.ok)throw new Error(r.msg||"标签保存失败");
    d.tags=r.msg||[];const live=(DATA.tasks||[]).find(x=>x.id===d.id);if(live)live.tags=d.tags;
    await load();await openDetail(d.id,{data:d});return d.tags;
  });
  const pBtn=document.getElementById("d-parent");
  if(pBtn)pBtn.onclick=()=>ddFor==="d-parent"?closeDD():openParentMenu("d-parent",pBtn,d.id,d.parent||"",
    async v=>{
      if(v==="__split"){
        curDetail.subDraft=true;
        await openDetail(d.id,{data:d});
        const btn=document.querySelector("#detail .sub-add-btn");
        if(btn)btn.click();
        return;
      }
      await api("/api/parent",{id:d.id,parent:v});load();openDetail(d.id);
    },false,!d.parent&&!d.is_idea&&!readOnly);
  const pLink=document.getElementById("d-parent-link");
  if(pLink)pLink.onclick=()=>openDetail(d.parent);
  const rpBtn=document.getElementById("d-repo-pick");
  if(rpBtn)rpBtn.onclick=()=>ddFor==="d-repo-pick"?closeDD():openProjectPicker(
    "d-repo-pick",rpBtn,d.repo||"__none",
    async wt=>{await api("/api/fields",{id:d.id,worktree:wt});load();openDetail(d.id);});
  wireExistingTextEditors(d);
  document.querySelectorAll("#detail .doc-reveal").forEach(b=>b.onclick=async e=>{
    e.preventDefault();e.stopPropagation();
    if(b.disabled)return;
    b.disabled=true;
    try{
      const r=await api("/api/reveal-document",{id:d.id,ref:b.dataset.ref||""});
      toast((r.ok?"✓ ":"⚠ ")+(r.msg||(r.ok?"已在 Finder 中显示该文件":"Finder 操作失败")));
    }catch(_){toast("⚠ Finder 操作失败，请重试");}
    finally{b.disabled=false;}
  });
  document.querySelectorAll("#detail [data-file-path]").forEach(target=>{
    const show=()=>showTaskDocumentTip(target,target.dataset.filePath||"",target.dataset.fileRole||"",target.dataset.fileTime||"");
    target.onmouseenter=show;target.onfocus=show;
    target.onmouseleave=hideLaunchTip;target.onblur=hideLaunchTip;
  });
  document.querySelectorAll("#detail .doc-side-copy").forEach(button=>button.onclick=async e=>{
    e.preventDefault();e.stopPropagation();await copyText(button.dataset.copyDocumentPath||"");toast("✓ 已复制路径");
  });
  document.querySelectorAll("#detail .doc-side-more").forEach(button=>button.onclick=e=>{
    e.preventDefault();e.stopPropagation();
    const index=+button.dataset.docIndex,doc=(d.documents||[])[index];if(!doc)return;
    doc._index=index;
    if(ddFor==="doc-actions-"+index){closeDD();return;}
    openTaskDocumentMenu(d,doc,button);
  });
  document.querySelectorAll("#detail .tl-del").forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    const r=await api("/api/supp-del",{id:d.id,idx:+b.dataset.idx});
    if(!r.ok){alert(r.msg||"删除失败");b.disabled=false;return;}
    load();openDetail(d.id);
  });
  const suppBox=document.querySelector("#detail .supp-add, #detail .supp-empty");
  if(suppBox)wireSuppAdd(d,suppBox);
  wireSubAdd(d);
  document.getElementById("overlay").classList.add("show");
  mountFindBar();
  // URL 带上当前打开的任务 id，这样地址栏可以直接复制/分享/刷新定位到这张详情卡；
  // 用 replaceState 而非 pushState——只让 URL 镜像当前打开状态，不叠加浏览器历史栈
  // （详情间跳转的返回栈是另一个独立需求，这里不越界实现）
  const u=new URL(location.href);
  if(u.searchParams.get("task")!==d.id){
    u.searchParams.set("task",d.id);
    history.replaceState(history.state,"",u);
  }
}
function wireSubAdd(d){
  document.querySelectorAll("#detail .sub-add-btn").forEach(btn=>{
    btn.onclick=()=>showSubAdd(d,btn);
  });
  document.querySelectorAll("#detail .sub-row").forEach(row=>{
    const btn=row.querySelector(".sub-more");
    if(btn)btn.onclick=e=>{
      e.stopPropagation();
      const k=(d.children||[]).find(child=>child.id===row.dataset.id);
      if(!k)return;
      const key="sub-actions-"+k.id;
      if(ddFor===key){closeDD();return;}
      openMenu(key,btn,[
        ["detach",`<span class="sub-action-opt">${IC_UNLINK}<span>解除归属</span></span>`],
        ["delete",`<span class="sub-action-opt danger">${IC_TRASH}<span>删除子任务</span></span>`],
      ],"",async action=>{
        if(action==="detach"){
          if(!await showSubtaskDetachModal(k))return;
          const r=await api("/api/parent",{id:k.id,parent:""});
          if(!r.ok){toast("⚠ "+(r.msg||"解除归属失败"));return;}
          toast("✓ 已解除归属，任务保留为独立任务");
        }else if(action==="delete"){
          const r=await requestTaskRemoval(k);
          if(!r)return;
          if(!r.ok){toast("⚠ "+((r.msg&&r.msg.msg)||r.msg||"删除失败"));return;}
          toast(r.msg.pending?"待删除 · 等待会话退出":"✓ 已删除子任务");
        }
        await loadWithDetail(d.id);
      },"管理子任务");
    };
    row.onclick=()=>{
      // 行内有未折叠的文字选区 = 用户在选中/复制内容，不当作点击跳转
      const sel=window.getSelection();
      if(sel&&!sel.isCollapsed&&row.contains(sel.anchorNode))return;
      openDetail(row.dataset.id);
    };
  });
}
function showSubAdd(d,btn){
  const box=btn.closest(".sub-add");
  const seq=btn.dataset.seq||"";
  const createNoun=btn.dataset.addKind==="stage"?"阶段":"子任务";
  const saved=box.innerHTML;
  box.innerHTML='<div class="sub-add-tw"><input class="sub-add-title" placeholder="子任务标题"></div>'+
    '<div class="sub-desc-field" style="display:none"><div class="ta-wrap sub-desc-wrap"><textarea class="sub-add-desc" rows="2" placeholder="描述（可选）· 支持 Markdown · 可粘贴截图"></textarea>'+
    '<button type="button" class="ta-expand" title="全屏编辑" aria-label="全屏编辑">'+IC_EXPAND+'</button></div></div>'+
    '<div class="text-edit-msg sub-add-error"></div>'+
    '<div class="af-pills sub-add-pills"></div>'+
    '<div class="sec-btns"><button class="pri">添加 <span class="bk">⏎</span></button><button class="sub-add-cancel">取消</button><span class="text-input-hint">⇧⏎ 换行</span></div>';
  const inp=box.querySelector(".sub-add-title"),ta=box.querySelector(".sub-add-desc"),
        descWrap=box.querySelector(".sub-desc-field"),expandBtn=box.querySelector(".ta-expand"),
        pills=box.querySelector(".sub-add-pills");
  const SUB_MAXPX=220;
  const grow=()=>autoGrowTa(ta,SUB_MAXPX);
  ta.addEventListener("input",()=>{resetBlankTa(ta);grow();});
  let descOn=false;
  function pillsRender(){
    pills.innerHTML="";
    if(!descOn){
      const dp=document.createElement("button");
      dp.className="af-pill";dp.textContent="☰ 描述";
      dp.onclick=()=>{descOn=true;descWrap.style.display="";pillsRender();ta.focus();};
      pills.appendChild(dp);
    }
  }
  pillsRender();
  inp.focus();
  const uploaded=[];
  attachImgPaste(box,ta,uploaded,()=>{if(!descOn){descOn=true;descWrap.style.display="";pillsRender();}},grow);
  const gcOrphan=()=>{if(uploaded.length)api("/api/asset-gc",{names:uploaded});};
  let release=()=>{},closed=false;
  const restore=()=>{
    if(closed)return;closed=true;
    release();gcOrphan();
    box.innerHTML=saved;wireSubAdd(d);
    if(curDetail&&curDetail.id===d.id&&curDetail.subDraft&&!d.has_children){
      curDetail.subDraft=false;
      // 退出守卫也会调用 restore；只收回本段，保留其待回放的关闭/导航按钮。
      box.closest(".d-sec").remove();
    }
  };
  const isDirty=()=>!!(inp.value.trim()||ta.value.trim());
  const operationId=crypto.randomUUID?crypto.randomUUID():(Date.now()+"-"+Math.random());
  const add=async(fromExit=false)=>{
    const title=inp.value.trim();
    if(!title)return false;
    inp.disabled=true;ta.disabled=true;
    let r;try{r=await api("/api/sub",{parent:d.id,items:[{title,desc:ta.value.trim()}],seq,operation_id:operationId});}
    catch(_){r={ok:false,msg:"添加失败，请重试。"};}
    if(!r.ok){const err=box.querySelector(".sub-add-error");err.textContent=r.msg||"添加失败，请重试。";err.classList.add("show");inp.disabled=false;ta.disabled=false;return false;}
    closed=true;release();
    if(fromExit){box.innerHTML=saved;wireSubAdd(d);}
    else await loadWithDetail(d.id);
    return true;
  };
  let exitQueued=false;
  const beacon=()=>{if(exitQueued||!(inp.value.trim()||ta.value.trim()))return;exitQueued=true;navigator.sendBeacon("/api/sub",new Blob([JSON.stringify({parent:d.id,items:[{title:inp.value.trim(),desc:ta.value.trim()}],seq,operation_id:operationId})],{type:"application/json"}));};
  release=registerDetailEdit(isDirty,restore,add,{mode:"create",noun:createNoun,summary:()=>inp.value.trim()||ta.value.trim(),onBeacon:beacon,root:box});
  box.querySelector(".pri").onclick=()=>add();
  box.querySelector(".sub-add-cancel").onclick=restore;
  inp.onkeydown=async e=>{
    if(e.key==="Escape"){
      e.preventDefault();e.stopPropagation();restore();return;
    }
    if(e.key==="Enter"&&!isImeEnter(e)){e.preventDefault();add();}
  };
  ta.onkeydown=async e=>{
    if(e.key==="Escape"){
      e.preventDefault();e.stopPropagation();restore();return;
    }
    if(mdIndentKey(e,ta,grow))return;
    if(mdQuoteKey(e,ta,grow,e.shiftKey))return;
    if(mdHotkey(e,ta,grow))return;
    if(e.key==="Enter"&&!e.shiftKey&&!isImeEnter(e)){e.preventDefault();add();}
  };
  expandBtn.onclick=()=>openTaExpand(ta,{uploaded,title:"子任务描述",forceMax:true,hideMax:true,onSync:grow,onCollapse:grow,onAdd:add,onCancel:restore});
}
function wireSuppAdd(d,box){
  const btn=box.querySelector(".supp-add-btn");
  if(btn)btn.onclick=()=>showSuppAdd(d,box);
}
function showSuppAdd(d,box){
  // box 可能是常驻的 .supp-add，也可能是空状态的 .supp-empty（悬停才浮现按钮）——
  // 展开输入框时统一换成 .supp-add 的朴素样式，取消/添加成功后再各自还原。
  const savedHtml=box.innerHTML,savedCls=box.className;
  box.className="supp-add";
  box.innerHTML='<div class="ta-wrap"><textarea class="supp-ta" rows="2" placeholder="新增补充 · 支持 Markdown · 可粘贴截图"></textarea>'+
    '<button type="button" class="ta-expand" title="全屏编辑" aria-label="全屏编辑">'+IC_EXPAND+'</button></div>'+
    '<div class="text-edit-msg supp-add-error"></div>'+
    '<div class="sec-btns"><button class="pri">添加 <span class="bk">⏎</span></button><button class="supp-cancel">取消</button><span class="text-input-hint">⇧⏎ 换行</span></div>';
  const ta=box.querySelector(".supp-ta");ta.focus();
  const expandBtn=box.querySelector(".ta-expand");
  const SUPP_MAXPX=220;
  const grow=()=>autoGrowTa(ta,SUPP_MAXPX);
  ta.addEventListener("input",()=>{resetBlankTa(ta);grow();});
  const uploaded=[];attachImgPaste(ta,ta,uploaded,null,grow);
  const gcOrphan=()=>{if(uploaded.length)api("/api/asset-gc",{names:uploaded});};
  let release=()=>{},closed=false;
  const restore=()=>{
    if(closed)return;closed=true;
    release();gcOrphan();
    box.className=savedCls;box.innerHTML=savedHtml;wireSuppAdd(d,box);
  };
  const isDirty=()=>!!ta.value.trim();
  const operationId=crypto.randomUUID?crypto.randomUUID():(Date.now()+"-"+Math.random());
  const add=async(fromExit=false)=>{
    const v=ta.value.trim();
    if(!v)return false;
    ta.disabled=true;
    let r;try{r=await api("/api/paste",{id:d.id,text:v,operation_id:operationId});}
    catch(_){r={ok:false,msg:"添加失败，请重试。"};}
    if(!r.ok){const err=box.querySelector(".supp-add-error");err.textContent=r.msg||"添加失败，请重试。";err.classList.add("show");ta.disabled=false;return false;}
    closed=true;release();
    if(fromExit){box.className=savedCls;box.innerHTML=savedHtml;wireSuppAdd(d,box);}
    else await loadWithDetail(d.id);
    return true;
  };
  let exitQueued=false;
  const beacon=()=>{if(exitQueued||!ta.value.trim())return;exitQueued=true;navigator.sendBeacon("/api/paste",new Blob([JSON.stringify({id:d.id,text:ta.value.trim(),operation_id:operationId})],{type:"application/json"}));};
  release=registerDetailEdit(isDirty,restore,add,{mode:"create",noun:"补充",summary:()=>ta.value.trim(),onBeacon:beacon,root:box});
  box.querySelector(".pri").onclick=()=>add();
  box.querySelector(".supp-cancel").onclick=restore;
  ta.onkeydown=async e=>{
    if(e.key==="Escape"){
      e.preventDefault();e.stopPropagation();restore();return;
    }
    if(mdIndentKey(e,ta,grow))return;
    if(mdQuoteKey(e,ta,grow,e.shiftKey))return;
    if(mdHotkey(e,ta,grow))return;
    if(e.key==="Enter"&&!e.shiftKey&&!isImeEnter(e)){e.preventDefault();add();}
  };
  // 内容超过自动撑高上限才会显示「展开」按钮，点开用近全屏弹层编辑长内容，
  // 关闭弹层后 ta.value 已经同步，这里只需要重新跑一次 grow() 刷新内联框的高度/按钮显隐
  expandBtn.onclick=()=>openTaExpand(ta,{uploaded,forceMax:true,hideMax:true,onSync:grow,onCollapse:grow,onAdd:add,onCancel:restore});
}
function wireExistingTextEditors(d){
  document.querySelectorAll("#detail .text-edit-wrap[data-kind]").forEach(wrap=>{
    const input=wrap.querySelector("input,textarea");if(!input)return;
    const trigger=wrap.querySelector(".text-edit-trigger");if(!trigger)return;
    const msg=wrap.querySelector(".text-edit-msg");
    const expandBtn=wrap.querySelector(".ta-expand");
    let initial=input.value,baseHash=wrap.dataset.baseHash||"",serverContent="",conflictHash="",force=false,saving=false,exitQueued=false,expanding=false,release=()=>{};
    const grow=()=>{if(input.tagName==="TEXTAREA")autoGrowTa(input,360);};
    // 详情段落（任务描述）编辑态同样接受粘贴/拖入文件，和新增表单、补充框共用同一条
    // 上传管线。图片会先落一个「[上传中-xxxx…]」占位符，上传完才替换成 Markdown 引用，
    // 所以保存必须等在途上传结束，否则占位符会被当正文提交上去。
    let pendingUploads=0;const uploadWaiters=[];
    const uploadsIdle=()=>pendingUploads?new Promise(res=>uploadWaiters.push(res)):Promise.resolve();
    const uploadStart=()=>{pendingUploads++;};
    const uploadEnd=()=>{
      pendingUploads=Math.max(0,pendingUploads-1);grow();
      if(!pendingUploads)uploadWaiters.splice(0).forEach(res=>res());
    };
    // uploaded 传空数组：现有字段没有「取消」路径（Esc / 失焦都是保存），
    // 上传的资源必定随内容落盘，不需要新增表单那套孤儿回收。
    if(input.tagName==="TEXTAREA")attachFileInput(wrap.querySelector(".ta-wrap")||input,input,[],uploadStart,uploadEnd);
    const clearMsg=()=>{msg.classList.remove("show","conflict","micro","pending");msg.innerHTML="";wrap.querySelector(".text-edit-diff")?.remove();};
    const showFailure=(text)=>{msg.classList.remove("conflict","micro","pending");msg.innerHTML=esc(text||"保存失败，请重试。")+' <button data-act="retry">重试</button>';msg.classList.add("show");msg.querySelector("button").onclick=()=>save();};
    const showConflict=r=>{
      serverContent=r.server_content||"";conflictHash=r.server_hash||"";force=true;
      msg.innerHTML='正式内容已被其它会话修改。你的输入还在，提交会覆盖对方的版本。 '+
        '<button data-act="diff">查看差异</button><button data-act="server">改用对方的版本</button>';
      msg.classList.remove("micro","pending");msg.classList.add("show","conflict");
      msg.querySelector('[data-act="diff"]').onclick=()=>{
        let box=wrap.querySelector(".text-edit-diff");if(!box){box=document.createElement("div");box.className="text-edit-diff";box.innerHTML='<pre></pre><pre></pre>';wrap.appendChild(box);}
        const cells=box.querySelectorAll("pre");cells[0].textContent="你的输入\n"+input.value;cells[1].textContent="正式内容\n"+serverContent;box.classList.toggle("show");
      };
      msg.querySelector('[data-act="server"]').onclick=()=>{input.value=serverContent;initial=serverContent;baseHash=conflictHash;force=false;clearMsg();grow();input.focus();};
    };
    const payload=()=>({id:d.id,kind:wrap.dataset.kind,target:wrap.dataset.target||"",content:input.value,
      base_hash:baseHash,force,conflict_hash:force?conflictHash:""});
    const syncRender=()=>{const view=wrap.querySelector(".existing-text-render");if(view)view.innerHTML=mdBlock(input.value.replace(/\r/g,"").split("\n"));};
    const leave=()=>{syncRender();input.readOnly=true;wrap.classList.remove("editing");release();release=()=>{};input.blur();
      const title=wrap.querySelector('.title-find-text');if(title)title.textContent=input.value;
      locateMatches();};
    const save=async()=>{
      // 等在途上传结束再判断状态：并发的失焦保存/回车保存在这里排队，
      // 先完成的那次会置回 readOnly，后来的直接按 noop 返回。
      if(pendingUploads){
        clearMsg();msg.textContent="文件上传中，完成后自动保存…";msg.classList.add("show","pending");
        await uploadsIdle();
        if(msg.classList.contains("pending"))clearMsg();
      }
      if(input.readOnly)return true;
      if(saving)return false;
      if(wrap.dataset.kind==="title"&&!input.value.trim()){
        input.value=initial;clearMsg();msg.textContent="标题不能为空";msg.classList.add("show","micro");leave();return true;
      }
      if(input.value===initial){clearMsg();leave();return true;}
      saving=true;input.disabled=true;
      let r;
      try{r=await api("/api/text-commit",payload());}
      catch(_){saving=false;input.disabled=false;showFailure();input.focus();return false;}
      saving=false;input.disabled=false;
      if(!r.ok){if(r.code==="text_conflict")showConflict(r);else showFailure(r.msg);input.focus();return false;}
      initial=r.content??input.value;baseHash=r.base_hash||baseHash;force=false;clearMsg();leave();load();return true;
    };
    const beacon=()=>{if(exitQueued||input.readOnly||input.value===initial)return;exitQueued=true;navigator.sendBeacon("/api/text-commit",new Blob([JSON.stringify(payload())],{type:"application/json"}));};
    const activate=()=>{
      if(!input.readOnly)return;
      input.readOnly=false;wrap.classList.add("editing");grow();input.focus();
      const end=input.value.length;input.setSelectionRange(end,end);
      release=registerDetailEdit(()=>input.value!==initial,null,save,{mode:"existing",onBeacon:beacon,root:wrap});
    };
    trigger.onclick=e=>{e.preventDefault();e.stopPropagation();activate();};
    input.oninput=()=>{if(input.tagName==="TEXTAREA")resetBlankTa(input);grow();};
    input.onblur=()=>setTimeout(()=>{if(!expanding&&!input.readOnly&&!wrap.contains(document.activeElement))save();},0);
    input.onkeydown=e=>{
      if(isImeEnter(e))return;
      if(input.tagName==="TEXTAREA"&&mdIndentKey(e,input,grow))return;
      if(input.tagName==="TEXTAREA"&&mdQuoteKey(e,input,grow,e.shiftKey))return;
      if(input.tagName==="TEXTAREA"&&mdHotkey(e,input,grow))return;
      const finish=(input.tagName==="INPUT"&&e.key==="Enter")||(input.tagName==="TEXTAREA"&&e.key==="Enter"&&!e.shiftKey)||e.key==="Escape";
      if(finish){e.preventDefault();e.stopPropagation();save();}
    };
    if(expandBtn)expandBtn.onclick=e=>{
      e.preventDefault();e.stopPropagation();expanding=true;
      openTaExpand(input,{title:"任务描述",autoSave:true,forceMax:true,hideMax:true,onSync:grow,
        onCollapse:async()=>{
          // 全屏场景没有保存按钮，✕ 就是保存：不管弹层打开期间内联编辑态有没有被别的路径收掉
          // （例如预览里点开图片浮层再关闭会触发"操作前先保存"，把内联框置回只读），收起时都
          // 重新进入编辑态走一遍 save()，把弹层里的最新内容提交并刷新渲染。
          if(input.readOnly)activate();
          const ok=await save();if(ok)expanding=false;return ok;},onClosed:()=>{expanding=false;}});
    };
  });
}
function insertAtCursor(ta,text){
  const s=ta.selectionStart??ta.value.length,e=ta.selectionEnd??s;
  ta.value=ta.value.slice(0,s)+text+ta.value.slice(e);
  ta.selectionStart=ta.selectionEnd=s+text.length;
}
const TASK_DOC_EXTS=new Set(["md","markdown","txt","log","diff","patch","json","yaml","yml","toml","ini","csv","tsv","xml","html","htm","pdf"]);
const TASK_IMG_EXTS=new Set(["png","jpg","jpeg","gif","webp","heic","heif"]);
const CLIPBOARD_TASK_FILES=new WeakSet();
const CLIPBOARD_SOURCE_TOKENS=new WeakMap();
function clipboardTaskFiles(dataTransfer){
  const files=[...(dataTransfer&&dataTransfer.items||[])].filter(i=>i.kind==="file").map(i=>i.getAsFile()).filter(Boolean);
  if(files.length){
    const wantsSource=files.some(file=>["md","markdown","html","htm"].includes(fileExt(file)));
    const sourceToken=wantsSource?api("/api/clipboard-snapshot",{}).then(r=>r.ok?(r.token||""):"").catch(()=>""):Promise.resolve("");
    files.forEach(file=>{CLIPBOARD_TASK_FILES.add(file);CLIPBOARD_SOURCE_TOKENS.set(file,sourceToken);});
  }
  return files;
}
function fileExt(f){const p=(f&&f.name||"").split(".");return p.length>1?p.pop().toLowerCase():"";}
function taskFileKind(f){const ext=fileExt(f);return TASK_IMG_EXTS.has(ext)||String(f&&f.type||"").startsWith("image/")?"image":(TASK_DOC_EXTS.has(ext)?"document":"");}
function taskFileLimit(f){return taskFileKind(f)==="image"?15*1024*1024:50*1024*1024;}
function validateTaskFile(f){const kind=taskFileKind(f);if(!kind)return "不支持的文件类型："+(f.name||"未命名文件");if(f.size>taskFileLimit(f))return (kind==="image"?"图片超过 15MB 上限：":"文档超过 50MB 上限：")+(f.name||"");return "";}
async function droppedFilePath(f){
  // 浏览器隐藏本地路径。只传分块摘要，不把不支持的文件存为附件。
  const block=4*1024*1024,chunks=[];
  let path="";
  try{
    for(let offset=0;offset<f.size;offset+=block){
      const data=await f.slice(offset,offset+block).arrayBuffer();
      const digest=await crypto.subtle.digest("SHA-256",data);
      chunks.push(Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join(""));
    }
    const r=await api("/api/drop-path",{name:f.name,size:f.size,chunks});
    if(r.ok)path=r.path;
  }catch(_){}
  alert(validateTaskFile(f)+(path?"\n将插入本机完整路径，文件不会上传。":"\n无法确认完整路径，请手动粘贴文件路径。"));
  return path;
}
function uploadTaskFile(f){
  return new Promise(resolve=>{
    const error=validateTaskFile(f);if(error){resolve({ok:false,msg:error});return;}
    const rd=new FileReader();
    rd.onerror=()=>resolve({ok:false,msg:"文件读取失败："+(f.name||"")});
    rd.onload=async()=>{try{
      const sourceTokenPromise=CLIPBOARD_SOURCE_TOKENS.get(f);
      const sourceToken=sourceTokenPromise?await sourceTokenPromise:"";
      const result=await api("/api/upload",{data:rd.result,name:f.name||"",clipboard:CLIPBOARD_TASK_FILES.has(f),source_token:sourceToken});
      if(result.ok&&result.msg)toast((result.unresolved_images?"⚠ ":"✓ ")+result.msg);
      resolve(result);
    }catch(_){resolve({ok:false,msg:"文件上传失败："+(f.name||"")});}};
    rd.readAsDataURL(f);
  });
}
function uploadedMarkdown(r,f){
  if(r.kind==="image")return `![图片](${r.ref})`;
  const label=(r.label||f.name||"文档").replace(/\]/g,"）");
  return `[${label}](${r.ref})`;
}
function uploadFileToTa(f,ta,uploaded,onDone){
  // 文件统一落到 ta 光标处（先插占位符，上传完替换为标准 Markdown 引用）。
  // 上传是异步的，期间用户会继续打字/回车换行——直接整段替换 ta.value 会把光标弹到末尾，
  // 打断正在输入的位置，所以按占位符前后分段替换并按增量把光标/选区挪回原来的相对位置。
  const pathOnly=!taskFileKind(f)&&!CLIPBOARD_TASK_FILES.has(f);
  const err=validateTaskFile(f);
  if(err&&!pathOnly){alert(err);if(onDone)onDone();return;}
  const ph="[上传中-"+Math.random().toString(36).slice(2,6)+"…]";
  const selected=ta.value.slice(ta.selectionStart,ta.selectionEnd);
  insertAtCursor(ta,ph);ta.focus();
  const pending=pathOnly?droppedFilePath(f).then(path=>({path})):uploadTaskFile(f);
  pending.then(r=>{
    const idx=ta.value.indexOf(ph);
    let rep=r.ok?uploadedMarkdown(r,f):selected;
    if(pathOnly&&r.path){
      const before=ta.value[idx-1],after=ta.value[idx+ph.length];
      rep=(before&&before!=="\n"?"\n":"")+r.path+(after&&after!=="\n"?"\n":"");
    }
    if(idx===-1){
      ta.value=ta.value.replace(ph,rep);
    }else{
      const s=ta.selectionStart,e=ta.selectionEnd,delta=rep.length-ph.length;
      const adjust=pos=>pos>=idx+ph.length?pos+delta:(pos>idx?idx+rep.length:pos);
      ta.value=ta.value.slice(0,idx)+rep+ta.value.slice(idx+ph.length);
      ta.selectionStart=adjust(s);ta.selectionEnd=adjust(e);
    }
    if(!pathOnly){
      if(r.ok)uploaded.push(r.ref);else alert(r.msg||"文件上传失败");
      noteUploadWarn(ta,f,r);
    }
    if(onDone)onDone();
  });
}
// 文档存下了、但内嵌图片没能转存，是一种「半成功」：任务不该被打断，可也不能让它
// 悄悄过去。toast 几秒就飘走，实测很容易完全错过，所以在文本域下方留一条常驻警告，
// 随表单一起消失；同一个文本域里多份文档各占一行，重传补全后对应行自动撤掉。
// 补救提示按「来源有没有定位成功」分两种：定位失败才值得改用 ⌘V 重试；定位成功却
// 仍缺图，说明原文档目录里那张图真的不在，再粘贴多少次都一样。
const UP_WARN_HINTS={
  lost:'没能识别原文件位置。可改用 <b>⌘V 粘贴</b>重试，'+
       '或用 <code>pins doc &lt;任务id&gt; &lt;路径&gt;</code> 关联。',
  missing:'原文件已定位，但这些图片不在它所在的目录里（多半已移动或改名）。'+
          '补齐后重新粘贴，或用 <code>pins doc &lt;任务id&gt; &lt;路径&gt;</code> 关联。',
};
function noteUploadWarn(ta,f,r){
  const anchor=ta.closest(".ta-wrap")||ta,host=anchor.parentNode;
  if(!host)return;
  const missing=(r&&r.ok&&r.unresolved_images)||0;
  let box=host.querySelector(":scope > .up-warn");
  if(!box){
    if(!missing)return;
    box=document.createElement("div");box.className="up-warn";anchor.after(box);
  }
  const seen=box.__files||(box.__files=new Map()),name=(f&&f.name)||"文档";
  if(missing)seen.set(name,{n:missing,kind:r.source_resolved?"missing":"lost"});
  else seen.delete(name);
  if(!seen.size){box.remove();return;}
  const kinds=[...new Set([...seen.values()].map(v=>v.kind))];
  box.innerHTML=[...seen].map(([nm,v])=>
    '<div class="up-warn-row">⚠️ <b>'+esc(nm)+'</b> 有 '+v.n+' 张图片未转存，阅读器里会显示为缺失</div>').join("")+
    kinds.map(k=>'<div class="up-warn-hint">'+UP_WARN_HINTS[k]+'</div>').join("");
}
function uploadImgToTa(f,ta,uploaded,onDone){uploadFileToTa(f,ta,uploaded,onDone);}
function attachFileInput(el,ta,uploaded,onFile,onDone){
  // 文本域/表单同时接受粘贴与拖入；所有文件复用同一上传和取消回收管线。
  // 返回一个卸载函数：挂在**长驻** DOM（如全屏编辑弹层里那个复用的 textarea）上时，
  // 每次打开都 addEventListener 会累积监听，同一次粘贴被上传/插入多次；调用方在
  // 关闭时调用返回值即可摘干净。挂在随详情重建的临时节点上时可以忽略返回值。
  const onPaste=e=>{
    if(ta.readOnly||ta.disabled)return;   // 只读态（详情段落未进入编辑）不接管，交给全局粘贴 → 补充
    const files=clipboardTaskFiles(e.clipboardData);
    if(!files.length)return;
    e.preventDefault();
    files.forEach(f=>{if(onFile)onFile(f);uploadFileToTa(f,ta,uploaded,onDone);});
  };
  const onDragOver=e=>{if(ta.readOnly||ta.disabled)return;const files=[...(e.dataTransfer&&e.dataTransfer.items||[])].filter(i=>i.kind==="file");if(!files.length)return;e.preventDefault();e.dataTransfer.dropEffect="copy";ta.classList.add("file-drop");};
  const onDragLeave=e=>{if(!el.contains(e.relatedTarget))ta.classList.remove("file-drop");};
  const onDrop=e=>{if(ta.readOnly||ta.disabled)return;const files=[...(e.dataTransfer&&e.dataTransfer.files||[])];if(!files.length)return;e.preventDefault();e.stopPropagation();ta.classList.remove("file-drop");files.forEach(f=>{if(onFile)onFile(f);uploadFileToTa(f,ta,uploaded,onDone);});};
  el.addEventListener("paste",onPaste);
  el.addEventListener("dragover",onDragOver);
  el.addEventListener("dragleave",onDragLeave);
  el.addEventListener("drop",onDrop);
  return()=>{
    el.removeEventListener("paste",onPaste);
    el.removeEventListener("dragover",onDragOver);
    el.removeEventListener("dragleave",onDragLeave);
    el.removeEventListener("drop",onDrop);
  };
}
function attachImgPaste(el,ta,uploaded,onImg,onDone){return attachFileInput(el,ta,uploaded,onImg,onDone);}
// 只剩空格或空行时按真正的空值处理，让浏览器重新显示 textarea placeholder；
// 这也避免连续 Shift+Enter 留下不可见空行，让后续编辑看起来像“空白但没有提示”。
function resetBlankTa(ta){
  if(!ta.value||ta.value.trim())return false;
  ta.value="";ta.selectionStart=ta.selectionEnd=0;return true;
}
// 量 textarea 的内容高度必须先把 height 置成 auto，这会让它瞬间塌回 min-height：外层滚动
// 容器的内容随之变短，浏览器立刻把 scrollTop 钳到新上限，把高度写回去也不会还原滚动位置。
// 于是每敲一个字符画面先向上跳、再被光标滚回来，看起来就是上下抖动。整段测量在
// 同一个任务里同步完成、期间不会绘制，所以量完把祖先滚动容器的 scrollTop 原样写回即可，
// 不产生闪帧。只记录当前真的滚动过的祖先，避免无谓写回触发多余的 scroll 事件。
function keepScroll(el,measure){
  const saved=[];
  for(let p=el.parentElement;p;p=p.parentElement)if(p.scrollTop>0)saved.push([p,p.scrollTop]);
  const r=measure();
  for(const [p,top] of saved)if(p.scrollTop!==top)p.scrollTop=top;
  return r;
}
// textarea 自适应长高：按内容 scrollHeight 撑到 maxPx 上限，超出交给内部滚动条
// （「展开」按钮已改为常驻，返回值不再被使用，仅保留语义）
function autoGrowTa(ta,maxPx){
  return keepScroll(ta,()=>{
    ta.style.height="auto";
    const full=ta.scrollHeight;
    ta.style.height=Math.min(full,maxPx)+"px";
    ta.style.overflowY=full>maxPx?"auto":"hidden";
    return full>maxPx;
  });
}
// 长内容展开到近全屏弹层编辑：taxTa 的值与调用方传入的 ta 双向同步（打字/粘贴图片都实时回写）。
// 模态：只有 ✕ 才是「收起」——切回内联小框，内容已经同步不会丢，走 TAX_ONCLOSE；
// 遮罩点击、全局 Esc 均不关闭。
// 底部「添加/取消」两个按钮才是真正提交/放弃整条补充，直接复用调用方传入的 add/cancel 逻辑。
let TAX_ONCLOSE=null;
// 全屏编辑弹层的文件粘贴/拖入监听卸载函数（taxTa 长驻复用，见 openTaExpand 注释）
let TAX_DETACH_FILES=()=>{};
// 程序化编辑统一入口：直接赋值 ta.value 会清空浏览器为该 textarea 维护的原生撤销栈，
// ⌘B/⌘I、Tab 缩进、引用续行这些快捷键改完就再也 ⌘Z 不回来。execCommand 是
// 目前唯一能把程序化编辑并入原生撤销栈的入口——虽已标注 deprecated，主流浏览器对
// textarea 仍然支持。执行后比对实际结果，没生效就回退到直接赋值：撤销能力降级，
// 编辑行为本身不变。注意 execCommand 会触发一次原生 input 事件，与用户手输一致，
// 调用方的 onChange 因此可能被调用两次（都是同步预览/长高这类幂等操作）。
function taEdit(ta,start,end,text,selStart,selEnd){
  const v=ta.value,expected=v.slice(0,start)+text+v.slice(end);
  if(v!==expected){
    try{
      ta.setSelectionRange(start,end);
      // 空文本走 delete：execCommand("insertText",false,"") 在部分浏览器里不删除选区。
      if(text)document.execCommand("insertText",false,text);
      else document.execCommand("delete");
    }catch(err){}
    if(ta.value!==expected)ta.value=expected;
  }
  ta.setSelectionRange(selStart,selEnd);
}
// ⌘B/⌘I 在 **粗体**/*斜体* 间切换：选区外已有同类定界符时去掉，
// 否则包裹（无选区则插入定界符、光标落中间）。改写统一走 taEdit（保住原生撤销栈），
// 仍显式回调 onChange 同步/长高，不依赖 taEdit 是否触发了 input。
function mdWrap(ta,mark,onChange){
  const s=ta.selectionStart??ta.value.length,e=ta.selectionEnd??s,v=ta.value;
  const selected=v.slice(s,e);
  // 首次快捷键后选区仍保持在正文上，第二次便会命中选区外紧邻的定界符。
  // 无选区时也同样生效：在 **** 中间再按一次会恢复为空文本。
  if(s>=mark.length&&v.slice(s-mark.length,s)===mark&&v.slice(e,e+mark.length)===mark){
    taEdit(ta,s-mark.length,e+mark.length,selected,s-mark.length,e-mark.length);
    onChange&&onChange();return;
  }
  // Markdown 的强调定界符不能紧贴选区末尾的空白（`**文字 **` 不会被识别）。
  // 将选区两端的空白留在定界符外，同时继续选中真正被格式化的正文。
  const leading=(selected.match(/^\s+/)||[""])[0];
  const rest=selected.slice(leading.length);
  const trailing=(rest.match(/\s+$/)||[""])[0];
  const content=rest.slice(0,rest.length-trailing.length);
  if(content){
    const ns=s+leading.length+mark.length;
    taEdit(ta,s,e,leading+mark+content+mark+trailing,ns,ns+content.length);
  }else{
    taEdit(ta,s,e,mark+selected+mark,s+mark.length,e+mark.length);
  }
  onChange&&onChange();
}
function mdHotkey(e,ta,onChange){
  if(!(e.metaKey||e.ctrlKey)||e.altKey||e.shiftKey)return false;
  const k=e.key.toLowerCase();
  if(k!=="b"&&k!=="i")return false;
  e.preventDefault();mdWrap(ta,k==="b"?"**":"*",onChange);return true;
}
// Markdown 文本域接管 Tab：单光标插入两个空格，多行选区整体缩进；
// Shift+Tab 则从所在线（或选中各行）移除最多两个前导空格/一个真实 tab。
// 改写统一走 taEdit，调用方继续用 onChange 同步展开框、预览和自适应高度。
function mdIndentKey(e,ta,onChange){
  if(e.key!=="Tab"||e.metaKey||e.ctrlKey||e.altKey)return false;
  e.preventDefault();
  const unit="  ",v=ta.value;
  const s=ta.selectionStart??v.length,end=ta.selectionEnd??s;
  const scrollTop=ta.scrollTop;
  if(s===end&&!e.shiftKey){
    taEdit(ta,s,end,unit,s+unit.length,s+unit.length);
    ta.scrollTop=scrollTop;onChange&&onChange();return true;
  }
  const lineStart=v.lastIndexOf("\n",s-1)+1;
  if(s===end){
    const m=v.slice(lineStart).match(/^(?:\t| {1,2})/);
    if(m){
      const ns=Math.max(lineStart,s-m[0].length);
      taEdit(ta,lineStart,lineStart+m[0].length,"",ns,ns);
      ta.scrollTop=scrollTop;onChange&&onChange();
    }
    return true;
  }
  // 选区恰好结束在下一行行首时，不把那条尚未选中的行一并缩进。
  const effectiveEnd=end>s&&v[end-1]==="\n"?end-1:end;
  let lineEnd=v.indexOf("\n",effectiveEnd);
  if(lineEnd<0)lineEnd=v.length;
  const lines=v.slice(lineStart,lineEnd).split("\n");
  let firstDelta=unit.length,totalDelta=unit.length*lines.length;
  let changed;
  if(e.shiftKey){
    const removed=[];
    changed=lines.map(line=>{
      const m=line.match(/^(?:\t| {1,2})/),n=m?m[0].length:0;
      removed.push(n);return line.slice(n);
    });
    firstDelta=-(removed[0]||0);
    totalDelta=-removed.reduce((sum,n)=>sum+n,0);
  }else changed=lines.map(line=>unit+line);
  const ns=Math.max(lineStart,s+firstDelta);
  taEdit(ta,lineStart,lineEnd,changed.join("\n"),ns,Math.max(ns,end+totalDelta));
  ta.scrollTop=scrollTop;
  if(totalDelta)onChange&&onChange();
  return true;
}
// 引用块编辑续行：在 `> 文本` 行内换行时自动把同层级的 `> ` 带到下一行；
// 新行还没有正文时按一次 Backspace 会整段移除自动带下来的引用前缀，直接回到普通正文。
// continueOnEnter 由调用方决定：内联编辑仅 Shift+Enter 续行；全屏编辑把普通 Enter 也留给换行。
function mdQuoteKey(e,ta,onChange,continueOnEnter){
  if(isImeEnter(e)||e.metaKey||e.ctrlKey||e.altKey)return false;
  const s=ta.selectionStart??ta.value.length,end=ta.selectionEnd??s,v=ta.value;
  const lineStart=v.lastIndexOf("\n",s-1)+1;
  const before=v.slice(lineStart,s);
  if(e.key==="Backspace"&&s===end&&/^[ ]{0,3}(?:>[ ]+)+$/.test(before)){
    e.preventDefault();taEdit(ta,lineStart,s,"",lineStart,lineStart);
    onChange&&onChange();return true;
  }
  if(e.key!=="Enter"||!continueOnEnter)return false;
  const line=v.slice(lineStart,v.indexOf("\n",s)<0?v.length:v.indexOf("\n",s));
  const m=line.match(/^([ ]{0,3}(?:>[ ]+)+)/);
  if(!m)return false;
  const prefix=m[1].replace(/[ ]*$/,"")+" ";
  e.preventDefault();
  taEdit(ta,s,end,"\n"+prefix,s+1+prefix.length,s+1+prefix.length);
  onChange&&onChange();return true;
}
// 分屏滚动同步与预览点击跳转：源码栏是等宽字体固定行高的纯文本框，
// 逐行像素位置可以直接算，不需要真拿 mirror div 量高度；textarea 内部长行折行时
// 逻辑行会跨多个视觉行，算出来的位置会有偏差——一期接受这个简化（原始需求本就
// 是"按比例跟随"级别的轻量同步，不是精确到字符的双向绑定）。
function taLineHeight(ta){
  const lh=parseFloat(getComputedStyle(ta).lineHeight);
  return isNaN(lh)?parseFloat(getComputedStyle(ta).fontSize)*1.2:lh;
}
function lineStartPos(text,lineIdx){
  const lines=text.split("\n");let pos=0;
  for(let i=0;i<lineIdx&&i<lines.length;i++)pos+=lines[i].length+1;
  return pos;
}
function lineFromPos(text,pos){
  let n=0;for(let i=0;i<pos&&i<text.length;i++)if(text[i]==="\n")n++;
  return n;
}
// 光标跳到某行并居中滚动；select=true 顺带选中整行（预览区点击跳过来时用原生选区
// 呈现"这行被选中"的高亮态，比只闪烁一个光标更符合"点击命中"的直觉）
function scrollTaToLine(ta,idx,select,atEnd){
  const start=lineStartPos(ta.value,idx);
  const lineLen=(ta.value.split("\n")[idx]||"").length;
  const pos=atEnd?start+lineLen:start;
  ta.focus();ta.setSelectionRange(pos,select?start+lineLen:pos);
  const lh=taLineHeight(ta);
  ta.scrollTop=Math.max(0,Math.min(ta.scrollHeight-ta.clientHeight,idx*lh-ta.clientHeight/2+lh/2));
}
// Markdown 分屏的预览重渲、行高亮、双向滚动和点击对位由一个页面内控制器承载。
// 全屏长文本与灵感详情复用同一套交互，调用方只负责模式按钮和保存语义。
function mdSplitController(ta,prev,opts){
  opts=opts||{};
  let mode=opts.mode||"edit",prevTimer=null,curLine=null,syncing=false;
  const applyActive=()=>{
    prev.querySelectorAll(".active").forEach(x=>x.classList.remove("active"));
    if(curLine==null)return;
    let best=null;
    for(const b of prev.querySelectorAll("[data-line]")){
      if(+b.dataset.line<=curLine)best=b;else break;
    }
    if(best)best.classList.add("active");
  };
  const render=()=>{
    clearTimeout(prevTimer);
    const source=opts.source?opts.source():ta.value;
    prev.innerHTML=mdBlock(String(source||"").replace(/\r/g,"").split("\n"),true)||
      (opts.emptyHtml!==undefined?opts.emptyHtml:'<div class="d-empty">（暂无内容）</div>');
    applyActive();if(opts.afterRender)opts.afterRender();
  };
  const schedule=()=>{clearTimeout(prevTimer);prevTimer=setTimeout(render,opts.delay??200);};
  const mirror=(from,to)=>{
    if(syncing||mode!=="split")return;
    const max=from.scrollHeight-from.clientHeight,ratio=max>0?from.scrollTop/max:0;
    const tmax=to.scrollHeight-to.clientHeight;if(tmax<=0)return;
    syncing=true;to.scrollTop=ratio*tmax;syncing=false;
  };
  ta.onscroll=()=>mirror(ta,prev);prev.onscroll=()=>mirror(prev,ta);
  prev.onclick=e=>{
    if(e.target.closest("a,img,button"))return;
    const blk=e.target.closest("[data-line]");if(!blk)return;
    curLine=+blk.dataset.line;applyActive();scrollTaToLine(ta,curLine,true);
  };
  const NAV_KEYS=new Set(["ArrowUp","ArrowDown","ArrowLeft","ArrowRight","Home","End","PageUp","PageDown","Enter"]);
  const track=()=>{if(mode==="edit")return;curLine=lineFromPos(ta.value,ta.selectionStart);applyActive();};
  ta.onclick=track;ta.onkeyup=e=>{if(NAV_KEYS.has(e.key))track();};
  return{
    render,schedule,
    setMode(m){mode=m;clearTimeout(prevTimer);if(m!=="edit")render();},
    setLine(line){curLine=line;applyActive();},
    destroy(){clearTimeout(prevTimer);ta.onscroll=null;ta.onclick=null;ta.onkeyup=null;prev.onclick=null;prev.onscroll=null;},
  };
}
function openTaExpand(ta,opts){
  const panel=document.getElementById("taxPanel");
  const taxTa=panel.querySelector(".tax-ta");
  const prev=panel.querySelector(".tax-prev");
  const foot=panel.querySelector(".tax-foot");
  panel.querySelector(".tax-head span").textContent=opts.title||"补充";
  taxTa.value=ta.value;
  const body=panel.querySelector(".tax-body");
  // 编辑/分屏/预览三态：预览用与详情正文同一套 mdBlock 渲染；分屏下右栏跟随输入。
  let mode="edit";
  const split=mdSplitController(taxTa,prev,{mode});
  panel.__splitController=split;
  const sync=()=>{resetBlankTa(taxTa);ta.value=taxTa.value;if(opts.onSync)opts.onSync();
    if(mode!=="edit")split.schedule();};
  taxTa.oninput=sync;
  const uploaded=opts.uploaded||[];
  // taxTa 是弹层里长驻复用的节点：这里登记的监听必须在 closeTaExpand 里摘掉，
  // 否则第二次打开全屏编辑后，一次粘贴会被上传并插入多次。
  TAX_DETACH_FILES();
  TAX_DETACH_FILES=attachImgPaste(taxTa,taxTa,uploaded,null,sync);
  taxTa.onpaste=e=>{
    const files=clipboardTaskFiles(e.clipboardData);
    const text=(e.clipboardData&&e.clipboardData.getData("text/plain")||"").trim();
    // 默认粘贴要等当前事件返回后才会写入 textarea；下一 tick 先同步回原描述框，
    // 再把“纯文本粘贴”告诉新建表单。文件仍由 attachFileInput 的统一管线处理，
    // 避免一份文档同时触发文本和文档两轮标题生成。
    setTimeout(()=>{sync();if(text&&!files.length&&opts.onTextPaste)opts.onTextPaste();});
  };
  foot.hidden=!!opts.autoSave;
  foot.innerHTML=opts.autoSave?'':'<button class="pri">'+(opts.addLabel||"添加")+'</button><button class="tax-cancel">取消</button>';
  taxTa.placeholder=(ta.placeholder||"").replace("，可全屏编辑","");
  const modeBtns=panel.querySelectorAll(".tax-mode button");
  const setMode=(m,remember)=>{
    mode=m;
    body.className="tax-body m-"+m;
    modeBtns.forEach(b=>b.classList.toggle("on",b.dataset.m===m));
    split.setMode(m);
    if(m!=="prev")taxTa.focus();
    // 只有用户手动切换才记忆偏好；打开时的初始模式回放上次记忆（默认分屏）
    if(remember)try{localStorage.setItem("pinsTaxMode",m);}catch(_){}
  };
  modeBtns.forEach(b=>b.onclick=()=>setMode(b.dataset.m,true));
  let initMode=opts.initialMode||"split";
  if(!opts.initialMode)try{initMode=localStorage.getItem("pinsTaxMode")||"split";}catch(_){}
  if(!["edit","split","prev"].includes(initMode))initMode="split";
  setMode(initMode);
  // 部分入口直接进入全屏并隐藏尺寸切换；其它长文本入口继续回放用户的尺寸偏好。
  const maxBtn=panel.querySelector(".tax-max");
  const maxDiv=panel.querySelector(".tax-div");
  maxBtn.hidden=!!opts.hideMax;
  maxDiv.hidden=!!opts.hideMax;
  const setMax=(on,remember)=>{
    panel.classList.toggle("max",on);
    maxBtn.innerHTML=on?IC_MINIMIZE:IC_MAXIMIZE;maxBtn.title=on?"还原":"最大化";
    if(remember)try{localStorage.setItem("pinsTaxMax",on?"1":"0");}catch(_){}
  };
  maxBtn.onclick=()=>setMax(!panel.classList.contains("max"),true);
  let initMax;
  if(typeof opts.initialMax==="boolean")initMax=opts.initialMax;
  else{
    initMax=!!opts.forceMax;
    if(!opts.forceMax)try{initMax=localStorage.getItem("pinsTaxMax")==="1";}catch(_){}
  }
  setMax(initMax);
  const submitBtn=foot.querySelector(".pri");
  if(submitBtn){
    submitBtn.onclick=()=>{sync();closeTaExpand();opts.onAdd&&opts.onAdd();};
    foot.querySelector(".tax-cancel").onclick=()=>{closeTaExpand();opts.onCancel&&opts.onCancel();};
  }
  const closeBtn=panel.querySelector(".tax-close");
  closeBtn.title=opts.autoSave?"关闭（输入自动保存）":"收起（内容已同步）";
  TAX_ONCLOSE=opts.autoSave?async()=>{
    sync();
    if(opts.onCollapse&&await opts.onCollapse()===false)return;
    closeTaExpand();
    if(opts.onClosed)opts.onClosed();
  }:()=>{sync();closeTaExpand();opts.onCollapse&&opts.onCollapse();if(document.body.contains(ta)&&!ta.disabled)ta.focus();};
  taxTa.onkeydown=e=>{
    if(mdIndentKey(e,taxTa,sync))return;
    if(mdQuoteKey(e,taxTa,sync,true))return;
    mdHotkey(e,taxTa,sync);
  };
  document.getElementById("taxOverlay").classList.add("show");
  taxTa.focus();taxTa.selectionStart=taxTa.selectionEnd=taxTa.value.length;
}
function closeTaExpand(){
  const panel=document.getElementById("taxPanel");
  if(panel.__splitController){panel.__splitController.destroy();panel.__splitController=null;}
  const taxTa=panel.querySelector(".tax-ta");
  taxTa.oninput=null;taxTa.onpaste=null;taxTa.onscroll=null;taxTa.onclick=null;taxTa.onkeyup=null;
  TAX_DETACH_FILES();TAX_DETACH_FILES=()=>{};taxTa.classList.remove("file-drop");
  const prev=panel.querySelector(".tax-prev");
  prev.onclick=null;prev.onscroll=null;
  document.getElementById("taxOverlay").classList.remove("show");
  TAX_ONCLOSE=null;
}
function closeDetail(){
  hideLaunchTip();
  curDetail=null;
  navStack=[];
  document.getElementById("overlay").classList.remove("show");
  if(DIAG_RETURN){DIAG_RETURN=false;backToDiag();}
  const u=new URL(location.href);
  if(u.searchParams.has("task")){
    u.searchParams.delete("task");
    history.replaceState(history.state,"",u);
  }
}
// 新建表单的提交前自检：卡片写盘后看板按当前筛选重绘，属性对不上就一张也看不见
// （最典型的是仓库筛选着 pins、表单里却没选仓库）。用表单里的属性跑一遍筛选器，
// 逐条列出挡住它的条件，交给用户决定，而不是静默消失。
// 只查「仓库」和「优先级」两项：它们正好是表单里能直接预选/切换的属性，对不上是
// 用户改得动的。其余筛选（状态必然同列、时间必然是今天、分类/待验收/搜索不由表单
// 决定）弹出来只会打断新建，一律忽略。
const DRAFT_CHECK_FILTERS=["repo","prio","tags"];
function draftFilterConflicts(d){
  const draft={repo:d.repo,priority:d.prio,tags:d.tags||[]},out=[];
  for(const key of DRAFT_CHECK_FILTERS){
    const f=FILTERS[key];
    if(!f)continue;
    const v=f.get();
    if(v==="__all"||!f.test||f.test(draft,v))continue;
    const o=f.opts?f.opts().find(x=>x[0]===v):null;
    out.push({key,label:f.label,value:key==="tags"?tagSel.join(" + "):(o?o[1]:v)});
  }
  return out;
}
function clearDraftConflicts(list){
  for(const c of list)FILTERS[c.key].set("__all");
  saveFilters();renderPills();render();
}
// 两选一：创建（默认焦点；卡片建好但当前筛选下先不显示，去向交给创建后的 toast）
// / 返回修改（回表单补属性，例如选上仓库）。清筛选不在这里做——它是视图状态变更，
// 作用域是整块看板且无撤销，不该由一次「创建单张卡」在决策点上顺手触发。
function showFilterConflictModal(list){
  return new Promise(resolve=>{
    const wrap=document.createElement("div");wrap.className="delModalWrap filterConflictModal";
    const summary=list.map(c=>`「${esc(c.label)}：${esc(c.value)}」`).join("、");
    wrap.innerHTML='<div class="delModalBox" role="alertdialog" aria-modal="true" aria-labelledby="fcTitle" aria-describedby="fcBody">'+
      '<div class="delModalTitle" id="fcTitle">新任务会被筛选隐藏</div>'+
      `<div class="delModalBody" id="fcBody">不满足${summary}，创建后不显示在当前看板。</div>`+
      '<div class="delModalBtns"><button data-act="cancel">返回修改</button>'+
      '<button data-act="keep" class="primary">创建</button></div></div>';
    const done=v=>{if(wrap.parentNode)wrap.remove();resolve(v);};
    wrap.onclick=e=>{if(e.target===wrap)done("cancel");};
    wrap.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();done("cancel");}};
    wrap.querySelectorAll("[data-act]").forEach(b=>{b.onclick=()=>done(b.dataset.act);});
    document.body.appendChild(wrap);
    wrap.querySelector("button.primary").focus();
  });
}
function showIdeaQuickForm(body,prefill){
  const old=body.querySelector(".idea-quick");if(old){old.querySelector("textarea").focus();return;}
  const f=document.createElement("div");f.className="idea-quick";
  f.innerHTML='<textarea rows="4" placeholder="记下此刻的想法…"></textarea><div class="iq-foot"><span>⇧⏎ 换行</span><span class="iq-actions"><button class="iq-cancel">取消</button><button class="iq-ok" disabled>记下 <span class="bk">⏎</span></button></span></div>';
  body.prepend(f);const ta=f.querySelector("textarea"),ok=f.querySelector(".iq-ok"),uploaded=[];
  const pendingUpload=()=>ta.value.includes("[上传中-");
  const sync=()=>{autoGrowTa(ta,220);ok.disabled=!ta.value.trim()||pendingUpload();};ta.oninput=sync;
  attachFileInput(f,ta,uploaded,null,sync);
  if(prefill){if(prefill.text)ta.value=prefill.text;(prefill.files||[]).forEach(file=>uploadFileToTa(file,ta,uploaded,sync));}
  sync();ta.focus();ta.selectionStart=ta.selectionEnd=ta.value.length;
  const gc=()=>{if(uploaded.length)api("/api/asset-gc",{names:uploaded});};
  const cancel=()=>{f.remove();gc();};
  const submit=async()=>{
    const content=ta.value.trim();if(!content||pendingUpload())return;f.querySelectorAll("textarea,button").forEach(x=>x.disabled=true);
    const r=await api("/api/create",{status:"idea",desc:content});
    if(!r.ok){toast("⚠ "+(r.msg||"记录失败"));f.querySelectorAll("textarea,button").forEach(x=>x.disabled=false);ok.disabled=!ta.value.trim();return;}
    ta.value="";uploaded.length=0;toast("✓ 已记下");
    // 记下后收掉表单：过去靠 render() 整块重建顺手把它清掉，增量渲染保留列内节点后
    // 必须显式移除，否则会留下一张已禁用的空表单，还让 isBoardBusy() 一直压着心跳刷新。
    f.remove();
    await load();
  };
  ok.onclick=submit;f.querySelector(".iq-cancel").onclick=cancel;
  // 与新建任务卡同一套按键：小卡片的编辑目标是提交，回车即记下，⇧↵ 才换行；
  // 详情页正文编辑保持回车换行，二者按"编辑目的"区分而非按入口区分。
  f.onkeydown=e=>{
    if(e.key==="Escape"){e.preventDefault();cancel();return;}
    if(e.target!==ta)return;
    if(mdIndentKey(e,ta,sync)||mdQuoteKey(e,ta,sync,e.shiftKey)||mdHotkey(e,ta,sync))return;
    if(e.key==="Enter"&&!e.shiftKey&&!isImeEnter(e)){e.preventDefault();submit();}
  };
}
async function createIdeaFromDrop(text,files,anchor,quiet){
  const refs=[],uploaded=[];
  for(const file of files||[]){
    if(!taskFileKind(file)&&!CLIPBOARD_TASK_FILES.has(file)){
      const path=await droppedFilePath(file);
      if(path)refs.push(path);
      continue;
    }
    const r=await uploadTaskFile(file);if(!r.ok){if(uploaded.length)api("/api/asset-gc",{names:uploaded});copyTip(anchor,r.msg||"文件上传失败");return false;}uploaded.push(r.ref);refs.push(uploadedMarkdown(r,file));
  }
  const content=[text||"",...refs].filter(Boolean).join("\n").trim();if(!content)return false;
  const r=await api("/api/create",{status:"idea",desc:content});
  if(!r.ok){if(uploaded.length)api("/api/asset-gc",{names:uploaded});copyTip(anchor,r.msg||"记录失败");return false;}
  if(!quiet)copyTip(anchor,"已记为灵感 ✓");
  await load();return true;
}
// 顶层新建任务是一张独立草稿卡，不再充当整页操作锁。页面内重绘时保留同一个 DOM
// 实例；真正 reload 时只用当前 tab 的 sessionStorage 恢复非空输入，不写任务文件、
// 不跨 tab 共享，也绝不在 pagehide 里替用户自动创建。
const TASK_DRAFT_STORAGE_KEY="pins:new-task-draft:v1";
let ACTIVE_TASK_DRAFT=null;
function readStoredTaskDraft(){
  try{
    const raw=sessionStorage.getItem(TASK_DRAFT_STORAGE_KEY);if(!raw)return null;
    const d=JSON.parse(raw);
    if(!d||d.version!==1||(!String(d.title||"").trim()&&!String(d.desc||"").trim())){
      sessionStorage.removeItem(TASK_DRAFT_STORAGE_KEY);return null;
    }
    return d;
  }catch(_){clearStoredTaskDraft();return null;}
}
function clearStoredTaskDraft(){try{sessionStorage.removeItem(TASK_DRAFT_STORAGE_KEY);}catch(_){}}
function taskDraftBody(){return document.querySelector('.col-body[data-status="backlog"]');}
function mountActiveTaskDraft(focusState){
  const d=ACTIVE_TASK_DRAFT,body=taskDraftBody();if(!d||d.closed||!body)return false;
  if(d.form.parentNode!==body)body.prepend(d.form);
  if(focusState&&focusState.kind){
    const target=d.form.querySelector(focusState.kind==="desc"?".af-desc":".af-title");
    if(target){target.focus();if(Number.isInteger(focusState.start)){
      target.selectionStart=focusState.start;target.selectionEnd=Number.isInteger(focusState.end)?focusState.end:focusState.start;
    }}
  }
  return true;
}
function focusActiveTaskDraft(message="已有任务正在创建"){
  const d=ACTIVE_TASK_DRAFT;if(!d||d.closed)return false;
  mountActiveTaskDraft();
  const body=taskDraftBody();if(body)body.scrollTo({top:0,behavior:"smooth"});
  requestAnimationFrame(()=>{if(ACTIVE_TASK_DRAFT!==d||d.closed)return;d.focus();d.form.scrollIntoView({block:"nearest"});});
  toast(message);return true;
}
function detachTaskDraftForBoardRebuild(){
  const d=ACTIVE_TASK_DRAFT;if(!d||d.closed||!d.form.isConnected)return null;
  const ae=document.activeElement;
  const state=d.form.contains(ae)&&/INPUT|TEXTAREA/.test(ae.tagName)
    ?{kind:ae.classList.contains("af-desc")?"desc":"title",start:ae.selectionStart,end:ae.selectionEnd}:null;
  d.form.remove();return state;
}
function syncTaskDraftAfterRender(focusState){
  syncCreatedCards();
  if(ACTIVE_TASK_DRAFT){mountActiveTaskDraft(focusState);return;}
  const stored=readStoredTaskDraft(),body=taskDraftBody();
  if(stored&&body)showAddForm(body,"backlog",{restoredDraft:stored});
}
const titleSettings=(action,data={})=>api("/api/title-settings/"+action,data);
const titleServices={local:"本地提取",codex:"Codex",claude:"Claude"};
function titleCandidates(provider,info,extra){
  const ids=provider==="codex"?["",...info.models]:["haiku","sonnet","opus"];
  return [...new Set([...ids,...extra.filter(Boolean)])];
}
function titleBatchIds(ids,selected,actual){
  const seen=new Map();
  for(const id of ids){
    const key=id||actual;
    if(!seen.has(key)||id===selected)seen.set(key,id);
  }
  return [...seen.values()];
}
function openTitleSettings(trigger,config,onSave){
  const box=document.createElement("dialog");
  box.className="ts-panel";box.setAttribute("aria-label","标题自动生成");
  box.innerHTML=`<div class="ts-row"><b>标题自动生成</b><small>${config.isolated?"隔离任务库":"仅本机 · 所有仓库"}</small></div>
    <div class="ts-tabs">${Object.values(titleServices).map(x=>`<button>${x}</button>`).join("")}</div>
    <div class="ts-scroll"><div class="ts-explain"></div><div class="ts-picker">
    <div class="ts-row"><strong>选择模型</strong><button class="ts-link ts-compare">批量测试</button></div>
    <small class="ts-note"></small><div class="ts-list"></div>
    <button class="ts-link ts-add">＋ 自定义模型</button>
    <input class="ts-custom" aria-label="自定义模型 ID" placeholder="输入完整模型 ID" hidden>
    </div></div>
    <div class="ts-sample"><div class="ts-row"><strong>固定样例</strong><button class="ts-run">测试模型</button></div>
    ${esc(config.sample)}<br><small>只发样例，不发草稿。调用一次可能消耗额度。</small></div>
    <div role="status" class="ts-bad" hidden></div>
    <div class="ts-foot"><button class="ts-exit">取消</button><button class="ts-primary">保存</button></div>`;
  document.body.append(box);
  const q=s=>box.querySelector(s),tabs=[...box.querySelectorAll(".ts-tabs button")],
    list=q(".ts-list"),save=q(".ts-primary"),run=q(".ts-run"),compare=q(".ts-compare"),
    input=q(".ts-custom"),message=q("[role=status]"),exit=q(".ts-exit");
  let provider=titleServices[config.provider]?config.provider:"local",selected={codex:"",claude:"haiku"},
    info,history,loading=false,version=0,active=null,saving=false;
  if(provider!=="local")selected[provider]=config.model;
  const custom=()=>!input.hidden,model=()=>custom()?input.value.trim():selected[provider],
    valid=()=>provider==="local"||(!custom()&&provider==="codex"&&!model())||/^[A-Za-z0-9][A-Za-z0-9._:/@+\[\]-]{0,199}$/.test(model()),
    key=id=>id||info.default||"",record=id=>history.get(key(id)),
    label=id=>id||(loading||info.pending||info.default_pending?"跟随默认":"跟随默认"+(info.default?" · "+info.default:"（未解析）")),
    ids=()=>titleCandidates(provider,info,[selected[provider],config.provider===provider?config.model:""]),
    error=text=>{message.textContent=text;message.hidden=!text;};
  function position(){
    const r=trigger.getBoundingClientRect(),below=innerHeight-r.bottom-14,above=r.top-14;
    const up=below<430&&above>below;
    box.style.left=Math.max(6,Math.min(innerWidth-box.offsetWidth-6,r.right-box.offsetWidth))+"px";
    box.style.maxHeight=Math.min(innerHeight-12,Math.max(300,up?above:below))+"px";
    box.style.top=Math.max(6,Math.min(innerHeight-box.offsetHeight-6,up?r.top-5-box.offsetHeight:r.bottom+5))+"px";
  }
  function stop(){
    if(!active)return;
    const request=active;active=null;
    titleSettings("cancel",request).catch(()=>{});
  }
  function close(){
    if(saving)return;
    ++version;stop();box.close();box.remove();trigger.setAttribute("aria-expanded","false");
    window.removeEventListener("resize",position);trigger.focus();
  }
  function controls(){
    const local=provider==="local",r=record(model());
    save.disabled=config.readonly||saving||!!active||!valid();
    save.textContent=saving?"保存中…":loading||info.pending||local||r?.title?"保存":r?.error?"仍然保存":"直接保存";
    run.textContent=active?"取消测试":"测试模型";
    run.disabled=saving||loading||!valid()||info.installed===false;
    compare.disabled=saving||!!active||loading||info.installed===false;
    exit.disabled=saving;
    position();
  }
  function rows(){
    if(provider==="local")return;
    const choices=ids();
    if(custom()&&valid()&&!choices.includes(model()))choices.push(model());
    list.innerHTML=choices.map((id,i)=>{
      const r=record(id),busy=active?.model===id,cls=r?.error?"ts-bad":r?"ts-good":"";
      return `<label class="ts-item"><input type="radio" name="title-model" ${!custom()&&model()===id?"checked":""} ${config.readonly?"disabled":""}>
        <strong>${esc(label(id))}${i?"":'<em>默认</em>'}</strong>
        <small style="grid-column:auto" class="${cls}">${busy?"正在生成…":loading||info.pending||(!id&&info.default_pending)?"读取中…":r?.error?"测试失败":r?"✓ "+(r.duration_ms/1000).toFixed(1)+" 秒":"未测试"}</small>
        ${r?.error?`<small class="${cls}">${esc(r.error)}</small>`:""}</label>`;
    }).join("");
    list.querySelectorAll("input").forEach((radio,i)=>radio.onchange=()=>{
      stop();selected[provider]=choices[i];input.hidden=true;error("");rows();controls();
      list.querySelectorAll("input")[i]?.focus();
    });
  }
  async function choose(service){
    const current=++version;stop();provider=service;input.hidden=true;input.value="";
    history=new Map();info={models:[],default:""};error(config.warning);
    tabs.forEach((b,i)=>{
      b.setAttribute("aria-pressed",Object.keys(titleServices)[i]===service);
      b.disabled=config.readonly&&b.getAttribute("aria-pressed")!=="true";
    });
    const local=service==="local";
    q(".ts-explain").textContent=config.readonly?`由 ${config.source} 控制。移除该变量并重启看板后可修改。`:
      local?"从描述或文档名提取标题，无需安装 Agent。内容不会发送给模型。":"";
    q(".ts-picker").hidden=local;q(".ts-sample").hidden=compare.hidden=q(".ts-add").hidden=local||config.readonly;
    q(".ts-note").textContent="";
    loading=!local&&!config.readonly;rows();controls();
    if(local||config.readonly){q(".ts-note").textContent="";return;}
    try{
      const data=await titleSettings("models",{provider,quick:true});
      if(version!==current)return;
      if(!data.ok)throw Error();
      info=data;history=new Map(Object.entries(data.history));
      if(data.stale){
        titleSettings("models",{provider,refresh:true}).then(fresh=>{
          if(version!==current||!fresh.ok||active||saving||info!==data)return;
          if(!fresh.models.length&&info.models.length)fresh.models=info.models;
          info=fresh;history=new Map(Object.entries(fresh.history));
          q(".ts-note").textContent=fresh.warning||(service==="claude"?"haiku、sonnet、opus 为模型别名":"");
          rows();controls();
        }).catch(()=>{
          if(version!==current||info!==data)return;
          info.pending=false;info.default_pending=false;q(".ts-note").textContent="更新失败，暂用本机列表";rows();controls();
        });
      }
      q(".ts-note").textContent=data.warning||(service==="claude"?"haiku、sonnet、opus 为模型别名":"");
    }catch{
      if(version!==current)return;
      q(".ts-note").textContent="列表暂不可用，可选择已有项";
    }
    loading=false;rows();controls();
  }
  async function test(id){
    const request={provider,model:id,token:crypto.randomUUID()};
    info={...info,pending:false,default_pending:false}; // 后台目录刷新不得覆盖新测试结果。
    active=request;controls();rows();
    let response;
    try{response=await titleSettings("test",request);}catch{}
    if(active!==request)return null;
    active=null;
    const result=response?.record||{error:response?.msg||"测试失败，请重试"};
    if(response?.scope!==undefined&&response.scope!==info.scope){history.clear();info.scope=response.scope;}
    if(response?.default!==undefined)info.default=response.default;
    history.set(key(id),result);error(response?.warning||"");rows();controls();
    return result;
  }
  run.onclick=()=>{if(active){stop();rows();controls();}else test(model());};
  q(".ts-add").onclick=()=>{
    stop();input.hidden=false;input.focus();rows();controls();
  };
  input.oninput=()=>{stop();error(valid()?"":"请输入完整模型 ID，不能包含空格");rows();controls();};
  tabs.forEach((b,i)=>b.onclick=()=>choose(Object.keys(titleServices)[i]));
  exit.onclick=close;
  save.onclick=async()=>{
    if(save.disabled)return;
    saving=true;controls();box.querySelectorAll("button,input").forEach(b=>b.disabled=true);
    const request={provider,model:provider==="local"?"":model()};
    try{
      const data=await titleSettings("save",request);
      saving=false;
      if(data.ok){onSave(data);close();return;}
      error(data.msg);
    }catch{saving=false;error("保存失败，请重试");}
    box.querySelectorAll("button,input").forEach(b=>b.disabled=false);controls();
  };
  box.oncancel=e=>{e.preventDefault();close();};
  box.onkeydown=e=>e.stopPropagation();
  box.onpointerdown=e=>{
    const r=box.getBoundingClientRect();
    if(e.target===box&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))close();
  };
  trigger.setAttribute("aria-expanded","true");box.showModal();choose(provider);
  q('[aria-pressed="true"]').focus();window.addEventListener("resize",position);
  compare.onclick=()=>{
    const dialog=document.createElement("dialog");
    dialog.className="ts-panel ts-batch";dialog.setAttribute("aria-label","批量测试标题模型");
    const choices=titleBatchIds([...ids(),...(custom()&&valid()?[model()]:[])],model(),info.default);
    const checked=new Set(choices),results=new Map();
    let queue=[],running=false,epoch=0;
    dialog.innerHTML=`<div class="ts-row"><b>批量测试 · ${titleServices[provider]}</b><button>关闭</button></div>
      <div class="ts-sample">固定样例 · 不发送当前草稿<br>${esc(config.sample)}</div>
      <label><input type="checkbox"> 全选</label><div class="ts-scroll"></div>
      <small role="status"></small><div class="ts-foot"><button>重试失败项</button><button class="ts-primary"></button></div>`;
    document.body.append(dialog);
    const all=dialog.querySelector("input"),area=dialog.querySelector(".ts-scroll"),
      [back,retry,go]=dialog.querySelectorAll("button");
    const failures=()=>choices.filter(id=>results.get(id)?.error);
    function update(){
      const n=checked.size,bad=failures().length;
      all.checked=n===choices.length;all.indeterminate=n>0&&!all.checked;all.disabled=running;
      go.textContent=running?"停止测试":`开始测试（${n}）`;go.disabled=!running&&!n;
      retry.hidden=running||!bad;retry.textContent=`重试失败项（新增 ${bad} 次）`;
      dialog.querySelector("[role=status]").textContent=running?`待执行 ${queue.length} 项，可随时停止`:
        `已选 ${n} 项，预计调用 ${n} 次，可能消耗额度。单次结果仅供比较。`;
    }
    function draw(){
      area.innerHTML=choices.map(id=>{
        const r=results.get(id)||record(id),waiting=queue.includes(id),busy=running&&active?.model===id;
        return `<div class="ts-item"><input type="checkbox" aria-label="${esc(label(id))}" ${checked.has(id)?"checked":""} ${running?"disabled":""}>
          <strong>${esc(label(id))}</strong><span>${busy?"正在生成…":waiting?"等待中":r?.error?"测试失败":r?(r.duration_ms/1000).toFixed(1)+" 秒":"未测试"}</span>
          ${r&&!waiting&&!busy?`<small class="${r.error?"ts-bad":"ts-good"}">${esc(r.error||r.title)} ${!running&&r.title?'<button class="ts-link">选用</button>':""}</small>`:""}</div>`;
      }).join("");
      area.querySelectorAll(".ts-item").forEach((row,i)=>{
        const id=choices[i],check=row.querySelector("input"),use=row.querySelector("button");
        check.onchange=()=>{if(check.checked)checked.add(id);else checked.delete(id);update();};
        row.querySelector("strong").onclick=()=>check.click();
        if(use)use.onclick=()=>{selected[provider]=id;input.hidden=true;finish();};
      });
      update();
    }
    function halt(){++epoch;running=false;queue=[];stop();rows();controls();draw();}
    function finish(){halt();dialog.close();dialog.remove();compare.focus();}
    async function start(items){
      const round=++epoch;running=true;queue=items;
      while(queue.length){
        const id=queue.shift(),pending=test(id);draw();
        const result=await pending;
        if(epoch!==round||!result)return;
        results.set(id,result);
      }
      running=false;draw();
    }
    all.onchange=()=>{checked.clear();if(all.checked)choices.forEach(id=>checked.add(id));draw();};
    back.onclick=finish;dialog.oncancel=e=>{e.preventDefault();finish();};
    dialog.onkeydown=e=>e.stopPropagation();
    go.onclick=()=>running?halt():start(choices.filter(id=>checked.has(id)));
    retry.onclick=()=>start(failures());
    draw();dialog.showModal();
  };
}

// 时间均为从本次提交开始的毫秒偏移。双 rAF 只代表浏览器有过绘制机会。
function createTrace(op){
  const start=performance.now(),ms={};
  return {op,mark(key){ms[key]=Math.round(performance.now()-start);},
    report(id,result){
      fetch("/api/create-timing",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({op,id,result,ms}),keepalive:true}).catch(()=>{});
    }};
}
const pendingCreates=new Map();
function syncCreatedCards(){
  for(const [id,{el,trace}] of pendingCreates){
    if(!DATA.tasks.some(t=>t.id===id&&t.status!=="idea")){
      const body=taskDraftBody();
      if(body&&el.parentNode!==body)body.insertBefore(el,body.querySelector(".card,.empty"));
      continue;
    }
    el.remove();pendingCreates.delete(id);
    trace.mark("render");
    const card=document.querySelector('.card[data-id="'+CSS.escape(id)+'"]');
    if(!card){trace.report(id,"hidden");continue;}
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      trace.mark("frame");trace.report(id,"shown");
    }));
  }
}
async function refreshCreatedCard(form,id,title,trace){
  const el=document.createElement("div");
  el.className="created-pending";el.setAttribute("role","status");
  el.innerHTML='<strong></strong><small></small><button type="button" hidden>重新刷新</button>';
  el.querySelector("strong").textContent=title;
  const label=el.querySelector("small"),retry=el.querySelector("button");
  pendingCreates.set(id,{el,trace});
  form.replaceWith(el);
  trace.mark("placeholder");
  syncCreatedCards(); // 心跳可能已经拿到了新卡
  async function refresh(){
    retry.hidden=true;label.textContent="✓ 已创建 · 正在刷新…";
    try{await load(trace);}
    catch(e){
      if(!pendingCreates.has(id))return;
      trace.mark("failed");trace.report(id,"refresh_error");
      label.textContent="✓ 已创建 · 看板刷新失败";retry.hidden=false;
    }
  }
  retry.onclick=refresh;
  if(pendingCreates.has(id))await refresh();
}
function showAddForm(body,status,prefill){
  // prefill：空白区粘贴/拖入预填 {title, desc, files}；描述区常显，内容与属性选择分区。
  const promoteId=(prefill&&prefill.promoteId)||"";
  if(!promoteId&&focusActiveTaskDraft())return;
  const old=body.querySelector(".add-form");
  if(old){old.querySelector(".af-title").focus();return;}
  const f=document.createElement("div");f.className="add-form";
  if(promoteId)f.dataset.promoteId=promoteId;else f.dataset.taskDraft="1";
  f.innerHTML=
    '<div class="af-tw"><input type="text" class="af-title" placeholder="任务标题">'+
    '<div class="af-actions"><button type="button" class="af-title-gen" title="生成标题" aria-label="生成标题" hidden>✨</button>'+
    '<button type="button" class="af-settings" aria-label="标题生成设置" aria-expanded="false"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M10 2h4l.7 2.6 2.1 1.2 2.6-.7 2 3.5-1.9 1.9v3l1.9 1.9-2 3.5-2.6-.7-2.1 1.2L14 22h-4l-.7-2.6-2.1-1.2-2.6.7-2-3.5 1.9-1.9v-3L2.6 8.6l2-3.5 2.6.7 2.1-1.2Z"/><circle cx="12" cy="12" r="3.4"/></svg></button></div></div>'+
    '<div class="af-message" role="status" hidden></div>'+
    '<div class="ta-wrap af-desc-wrap"><textarea class="af-desc" rows="3" placeholder="支持 Markdown，可全屏编辑"></textarea>'+
    '<button type="button" class="ta-expand" title="全屏编辑" aria-label="全屏编辑">'+IC_EXPAND+'</button></div>'+
    '<div class="af-pills"></div>'+
    '<div class="af-parent-row"><button class="af-parent-btn dd-trigger">🔗 归属需求</button></div>'+
    `<div class="af-foot"><button class="af-cancel">取消</button><button class="af-ok" disabled>${promoteId?"转为待办":"创建"} <span class="bk">⏎</span></button></div>`;
  body.prepend(f);
  // 挂载后才设：promotingIdea() 以表单在页面上为准
  if(promoteId)setPromotingIdea(promoteId);
  const inp=f.querySelector(".af-title"),titleGen=f.querySelector(".af-title-gen"),ta=f.querySelector(".af-desc"),
        expandBtn=f.querySelector(".ta-expand"),
        pills=f.querySelector(".af-pills"),ok=f.querySelector(".af-ok"),
        parentBtn=f.querySelector(".af-parent-btn");
  const restored=(prefill&&prefill.restoredDraft)||null;
  const operationId=(restored&&restored.operation_id)||(crypto.randomUUID?crypto.randomUUID():(Date.now()+"-"+Math.random()));
  const referenceSource=(restored&&restored.reference_source)||(prefill&&prefill.referenceSource)||"";
  let persistDraft=()=>{},updateOk=()=>{},formClosed=false;
  const AF_MAXPX=220;
  const descGrow=()=>autoGrowTa(ta,AF_MAXPX);
  const descChanged=()=>{resetBlankTa(ta);descGrow();updateOk();persistDraft();};
  ta.addEventListener("input",descChanged);
  // 看板正按某仓库筛选时，新任务大概率属于它 → 预选该仓库；worktree 独立保存，
  // 这样目录浏览器选中的新仓库即使尚未进入 DATA.repos，也能原样提交给后端。
  // 预选不再要求 repoSel 出现在 DATA.repos 里：仓库选项是懒加载的（只有用户亲手
  // 点开选择器才拉 /api/repos），而筛选值可以来自 localStorage 记忆，于是「筛着
  // 某仓库直接新建」这条最常见的路径上 DATA.repos 往往还是空的，预选恒不生效，
  // 建出来的任务没有仓库、随即被同一个筛选挡在看板外（看着就是「点完创建就消失」）。
  let repo=(repoSel!=="__all"&&repoSel!=="__none")?repoSel:"";
  let repoWt=repo?((DATA.repo_wts||{})[repo]||""):"";
  const filteredTypes=tagSel.filter(tagTypeDef),filteredModules=tagSel.filter(x=>!tagTypeDef(x));
  const PRIOS=["P0","P1","P2","P3"];
  // 和仓库、标签一致，优先级筛选也预填进新卡；否则筛着 P0 会无意建出 P1，
  // 用户没有改过任何属性，卡片却会被当前筛选立刻藏掉。
  let prio=(prioSel!=="__all"&&PRIOS.includes(prioSel))?prioSel:"P1";
  let parentId="",ownerTool="",tags=(filteredTypes.length===1?filteredTypes:[]).concat(filteredModules);
  if(restored){
    repo=restored.repo||"";repoWt=restored.worktree||"";prio=restored.priority||"P1";
    parentId=restored.parent||"";ownerTool=restored.owner_tool||"";
    if(Array.isArray(restored.tags))tags=[...restored.tags];
  }
  if(prefill&&prefill.repo)repo=prefill.repo;
  if(prefill&&prefill.worktree)repoWt=prefill.worktree;
  if(prefill&&prefill.parent)parentId=prefill.parent;
  if(prefill&&Array.isArray(prefill.tags))tags=[...prefill.tags];
  // 归属需求：低频辅助入口，降级为分隔线下方的纯文字次要按钮，不与仓库/优先级/描述同排
  function parentRender(){
    const pTask=parentId?(DATA.tasks||[]).find(t=>t.id===parentId):null;
    parentBtn.className="af-parent-btn dd-trigger"+(parentId?" set":"");
    parentBtn.innerHTML=parentId?`🔗 ${esc(pTask?pTask.title:parentId)}（${esc(parentId)}） <span class="px" title="移除">✕</span>`:"🔗 + 归属需求";
  }
  parentBtn.onclick=e=>{
    if(parentId&&e.target.classList.contains("px")){parentId="";parentRender();persistDraft();return;}
    openParentMenu("af-parent",parentBtn,"",parentId,v=>{parentId=v;parentRender();persistDraft();});
  };
  parentRender();
  function pillsRender(){
    pills.innerHTML="";
    // 仓库：已有仓库与「选择仓库…」目录浏览复用项目选择器；新目录尚未出现在
    // DATA.repos 时用目录名作表单内标签，提交后由后端按真实 worktree 推导项目名。
    const rp=document.createElement("button");
    rp.className="af-pill af-repo-pill dd-trigger"+(repo?" set":"");
    rp.title=repoWt?shortPath(repoWt):"选择仓库";
    rp.innerHTML=repo?`${IC_FOLDER}<span>${esc(repo)}</span><span class="px" title="移除">✕</span>`:`${IC_FOLDER}<span>仓库</span>`;
    rp.onclick=e=>{
      if(repo&&e.target.classList.contains("px")){repo="";repoWt="";pillsRender();persistDraft();return;}
      if(ddFor==="af-repo"){closeDD();return;}
      openProjectPicker("af-repo",rp,repo||"__none",wt=>{
        repoWt=wt;repo=repoLabelForWorktree(wt);pillsRender();persistDraft();
      },"选择任务仓库");
    };
    pills.appendChild(rp);
    // 优先级：默认 P1 直接胶囊展示，点击循环切换
    const pp=document.createElement("button");
    pp.className="af-pill af-prio-pill "+(PClass[prio]||"p1");
    pp.textContent=prio;pp.title="点击切换优先级";
    pp.onclick=()=>{prio=PRIOS[(PRIOS.indexOf(prio)+1)%4];pillsRender();persistDraft();};
    pills.appendChild(pp);
    // 标签逐枚使用独立胶囊，与卡片/详情一致；末尾独立入口负责继续编辑。
    // 筛选中的模块全部预填；恰好一个类型时一并预填。多类型筛选不能静默猜。
    const needType=filteredTypes.length>1&&!tags.some(tagTypeDef);
    const openDraftTags=anchor=>openTagPicker("af-tags",anchor,tags,"draft",async next=>{tags=next;pillsRender();persistDraft();return tags;});
    tags.forEach(tag=>{
      const def=tagTypeDef(tag),chip=document.createElement("button");
      chip.type="button";chip.className=`chip sm task-tag af-tag-chip${def?" type":" module"} dd-trigger`;
      chip.innerHTML=(def?(TAG_TYPE_ICON[def.icon]||""):"")+`<span class="af-tag-name">${esc(tag)}</span><span class="px" title="移除">✕</span>`;
      chip.title="编辑任务标签";
      chip.onclick=e=>{
        if(e.target.classList.contains("px")){tags=tags.filter(x=>x!==tag);pillsRender();persistDraft();return;}
        openDraftTags(chip);
      };
      pills.appendChild(chip);
    });
    const tagp=document.createElement("button");
    tagp.type="button";tagp.className="af-pill af-tag-pill dd-trigger"+(tags.length&&!needType?" compact":"");
    tagp.innerHTML=tags.length&&!needType?"＋":`${IC_TAG}<span>${needType?"选择类型":"标签"}</span>`;
    tagp.title=needType?"当前筛选包含多个类型，请确认一个类型":"选择任务标签";
    tagp.onclick=()=>openDraftTags(tagp);pills.appendChild(tagp);
    const tools=DATA.available_tools||[];
    if(tools.length===1){
      const icon=document.createElement("span");
      icon.className="af-pill af-tool-pill set";
      icon.setAttribute("role","img");
      icon.title=toolLabel(tools[0]);icon.setAttribute("aria-label",icon.title);
      icon.innerHTML=toolPickImg(tools[0]);pills.appendChild(icon);
    }else if(tools.length>=2){
      const tp=document.createElement("button");
      tp.className="af-pill af-tool-pill dd-trigger"+(ownerTool?" set":"");
      tp.title=ownerTool?toolLabel(ownerTool)+" · 点击更换":"选择执行工具";
      tp.setAttribute("aria-label",tp.title);
      tp.innerHTML=ownerTool?toolPickImg(ownerTool)+' <span class="px" title="移除">✕</span>':IC_TOOL+"<span>工具</span>";
      tp.onclick=async e=>{
        if(ownerTool&&e.target.classList.contains("px")){ownerTool="";pillsRender();persistDraft();return;}
        if(performance.now()>=toolExpiry&&toolStatus!=="error"){
          await detectTools();
          const updated=pills.querySelector("button.af-tool-pill");
          if(updated&&updated!==tp)updated.click();
          return;
        }
        openMenu("af-tool",tp,DATA.available_tools.map(t=>[t,toolPickLabel(t)]),ownerTool,
          v=>{ownerTool=v;pillsRender();persistDraft();},"选择执行工具");
      };
      pills.appendChild(tp);
    }
    if(toolStatus==="error"||(!toolCheckedAt&&toolStatus!=="ready")){
      const state=document.createElement("span");
      state.className="af-tool-state";state.setAttribute("role","status");
      state.textContent=toolStatus==="error"?"工具检测失败":"正在检测工具…";
      if(toolStatus==="error"){
        const retry=document.createElement("button");retry.type="button";
        retry.textContent="重新检测";retry.onclick=()=>refreshDraftTools(true);state.appendChild(retry);
      }
      pills.appendChild(state);
    }
  }
  function updateDraftTools(){
    if(formClosed)return;
    if(toolStatus==="ready"&&ownerTool&&!DATA.available_tools.includes(ownerTool)){
      ownerTool="";persistDraft();toast("原选工具已不可用");
    }
    if(ddFor==="af-tool")closeDD();
    pillsRender();
  }
  function refreshDraftTools(force=false){
    detectTools(force);
    updateDraftTools();
  }
  f.addEventListener("toolupdate",updateDraftTools);
  refreshDraftTools();
  // 预选的仓库缺 worktree 映射（DATA.repo_wts 同样懒加载）：按需补拉一次 /api/repos。
  // 提交给后端的是 worktree 路径而不是仓库名，没有映射就等于没预选。拉完仍然没有
  // 说明这个仓库已经不存在（任务全删/目录没了），撤掉预选而不是提交空路径。
  if(repo&&!repoWt){
    const want=repo;
    refreshRepoOptions().then(()=>{
      if(formClosed||repo!==want||repoWt)return;  // 表单已关 / 用户自己改过
      const wt=(DATA.repo_wts||{})[want]||"";
      if(wt)repoWt=wt;else repo="";
      pillsRender();persistDraft();
    }).catch(()=>{});
  }
  // 表单任意处粘贴/拖入文件：直接落进常显的描述框。文档名会立刻进入标题上下文，
  // 不等待文件上传/解析完成；图片不触发自动标题。
  const uploaded=restored&&Array.isArray(restored.uploaded)?[...restored.uploaded]:[];
  const pendingUpload=()=>ta.value.includes("[上传中-");
  updateOk=()=>{ok.disabled=!inp.value.trim()||pendingUpload();};
  const titleDocuments=new Set((prefill&&prefill.documents)||[]);
  let createdId="",titleOwner=restored&&restored.title?"user":((prefill&&prefill.autoTitle)?"auto":"empty");
  let generationSeq=0,generation=null,autoGenerationBlocked=false,lastExplicitCancelAt=0;
  // 最近一次真正写进标题框的模型结果；提交时与最终标题比对，记录采纳还是改写。
  let lastGenerated=null;
  const settings=f.querySelector(".af-settings"),notice=f.querySelector(".af-message");
  let titleConfig=null;
  const enabled=()=>["codex","claude"].includes(titleConfig?.provider);
  const renderTitleGeneration=()=>{
    const running=!!generation;
    titleGen.classList.toggle("generating",running);
    titleGen.innerHTML=running?'✨ <span>生成中</span><span class="cancel-mark">×</span>':'✨';
    titleGen.title=running?"取消生成标题":"生成标题";
    titleGen.setAttribute("aria-label",titleGen.title);
    titleGen.hidden=!running&&!enabled();settings.hidden=running;
    settings.title=enabled()?titleServices[titleConfig.provider]+" · "+(titleConfig.model||"跟随默认"):"本地提取";
    inp.style.paddingRight=(settings.parentElement.offsetWidth+5)+"px";
  };
  const cancelTitleGeneration=(reason="",notifyBackend=true)=>{
    if(reason==="explicit_cancel"){
      autoGenerationBlocked=true;
      // 取消按钮和重新生成复用同一控件。拦住同一次双击的第二个 click，避免用户
      // 刚看到“已取消”就又启动一轮；稍后仍可按原约定再次手动触发。
      lastExplicitCancelAt=performance.now();
    }
    const active=generation;if(!active)return;
    generation=null;generationSeq++;
    active.controller.abort();renderTitleGeneration();
    // 本地状态和视觉反馈优先完成；终止后端进程只是尽力通知，不阻塞关闭手感。
    if(notifyBackend)api("/api/gen-title-cancel",{job_id:active.jobId,reason}).catch(()=>{});
  };
  const setGeneratedSeed=title=>{
    if(!title||titleOwner==="user")return;
    inp.value=title;titleOwner="auto";updateOk();persistDraft();
  };
  // 上传占位符替换为同一份文档的链接时，描述正文没有改变。
  const titleContext=raw=>String(raw).replace(/\[上传中-[0-9a-z]+…\]/g,"")
    .replace(/\[([^\]]+)\]\(\.\.\/assets\/[^)]+\)/g,(link,name)=>titleDocuments.has(name)?"":link).trim();
  const startTitleGeneration=({manual=false,seed="",source="unknown"}={})=>{
    if(formClosed||(!manual&&(titleOwner==="user"||autoGenerationBlocked)))return;
    if(manual)autoGenerationBlocked=false;
    const documents=[...titleDocuments],text=titleGenerationText(titleContext(ta.value));
    notice.hidden=true;
    if(!text&&!documents.length){if(manual)toast("先填写描述或加入文档，再生成标题");return;}
    cancelTitleGeneration("superseded");
    if(seed)setGeneratedSeed(source==="description_document"?(heuristicTitle(text)||seed):seed);
    if(manual&&titleOwner==="user"&&inp.value.trim()&&!confirm("用生成结果替换手写标题？"))return;
    if(manual&&!inp.value.trim())titleOwner="empty";
    if(!inp.value.trim())setGeneratedSeed(heuristicTitle(text)||documentTitle(documents));
    if(titleConfig&&!enabled()){
      if(!manual&&!seed)setGeneratedSeed(heuristicTitle(text)||documentTitle(documents));
      return;
    }
    const seq=++generationSeq,jobId=(crypto.randomUUID?crypto.randomUUID():(Date.now()+"-"+Math.random()));
    const controller=new AbortController();generation={seq,jobId,controller,expected:inp.value.trim(),desc:titleContext(ta.value)};renderTitleGeneration();
    api("/api/gen-title",{job_id:jobId,text,documents,current_title:generation.expected,source},{signal:controller.signal})
      .then(async r=>{
        if(!generation||generation.seq!==seq)return;
        const active=generation;generation=null;renderTitleGeneration();
        const title=((r&&r.ok&&r.title)||"").trim();
        if(!title){
          if(!formClosed&&r.message){
            notice.hidden=false;notice.textContent=r.message+"。已保留当前标题。";
            for(const [name,action] of [["重试",()=>activateTitleGeneration(1)],["修改设置",()=>settings.click()]]){
              const b=document.createElement("button");b.textContent=name;b.onclick=action;notice.append(b);
            }
          }else if(manual&&!formClosed){
            if(r.outcome==="local"||r.outcome==="disabled"){
              setGeneratedSeed(heuristicTitle(text)||documentTitle(documents));
              toast(titleOwner==="user"?"已保留手写标题，清空后可从描述或文档名提取":"已从描述或文档名提取标题");
            }else toast("模型未生成标题，已保留当前标题");
          }
          return;
        }
        if(title===active.expected||active.desc!==titleContext(ta.value))return;
        if(createdId){
          const applied=await api("/api/gen-title-apply",{id:createdId,expected:active.expected,title,source,text,documents,job_id:jobId,expected_desc:ta.value.trim()});
          if(!applied.ok||!applied.applied)return;
          await load();
          const card=document.querySelector(`.card[data-id="${createdId}"]`);
          if(card){card.classList.add("pasted");setTimeout(()=>card.classList.remove("pasted"),1200);}
          return;
        }
        if(formClosed||(!manual&&titleOwner==="user")||inp.value.trim()!==active.expected)return;
        inp.value=title;titleOwner="auto";updateOk();persistDraft();
        lastGenerated={title,source,text,documents,jobId};
        inp.classList.add("af-flash");setTimeout(()=>inp.classList.remove("af-flash"),1300);
      }).catch(e=>{if(e&&e.name==="AbortError")return;if(generation&&generation.seq===seq){generation=null;renderTitleGeneration();}});
  };
  const titleFileAdded=file=>{
    if(taskFileKind(file)!=="document")return;
    const name=file.name||"文档";if(titleDocuments.has(name))return;
    titleDocuments.add(name);
    if(titleOwner!=="user")startTitleGeneration({seed:documentTitle([...titleDocuments]),source:"description_document"});
  };
  let descriptionPasteSeq=0;
  const queueDescriptionTextTitle=()=>{
    const seq=++descriptionPasteSeq;
    // 让浏览器先完成默认粘贴和 input 事件，再基于描述框的完整新值生成标题。
    setTimeout(()=>{
      if(seq!==descriptionPasteSeq||formClosed||titleOwner==="user"||autoGenerationBlocked)return;
      startTitleGeneration({source:"paste_text"});
    });
  };
  ta.addEventListener("paste",e=>{
    const files=clipboardTaskFiles(e.clipboardData);
    const text=(e.clipboardData&&e.clipboardData.getData("text/plain")||"").trim();
    if(text&&!files.length)queueDescriptionTextTitle();
  });
  attachFileInput(f,ta,uploaded,titleFileAdded,descChanged);
  expandBtn.onclick=()=>openTaExpand(ta,{uploaded,addLabel:"完成",title:"描述",forceMax:true,hideMax:true,onSync:descChanged,onTextPaste:queueDescriptionTextTitle,onCollapse:descChanged,onAdd:descChanged,onCancel:descChanged});
  const gcOrphan=()=>{if(uploaded.length)api("/api/asset-gc",{names:uploaded});};
  if(restored){inp.value=restored.title||"";ta.value=restored.desc||"";descGrow();}
  if(prefill){
    if(prefill.title)inp.value=prefill.title;
    if(prefill.desc){ta.value=prefill.desc;descGrow();}
    (prefill.files||[]).forEach(file=>uploadFileToTa(file,ta,uploaded,descChanged));
  }
  if(!promoteId&&prefill&&(prefill.desc||(prefill.files||[]).length)){
    // 粘贴已经把描述占了位：光标默认落在描述框末尾新起一行，方便直接续写说明——
    // 这时标题多半还不稳定（图片待填 / 文本待 LLM 异步润色），不该抢焦点。
    if(!ta.value.endsWith("\n"))ta.value+="\n";
    ta.focus();ta.selectionStart=ta.selectionEnd=ta.value.length;
  }else inp.focus();
  updateOk();
  inp.oninput=()=>{titleOwner="user";cancelTitleGeneration("manual_edit");updateOk();persistDraft();};
  const activateTitleGeneration=detail=>{
    if(generation){cancelTitleGeneration("explicit_cancel");return;}
    // 只拦同一次双击里紧随取消而来的第二个 click。生成正常完成后的第一下，
    // 即使完成恰好发生在按下和 click 之间，也必须立即按“重新生成”处理。
    if(detail>1&&performance.now()-lastExplicitCancelAt<500)return;
    startTitleGeneration({manual:true,source:"manual"});
  };
  // 请求可能恰好在按下与抬起之间完成，按钮会从“生成中 ×”缩回 ✨，原生 click
  // 会因抬起点已落到按钮外而直接丢失。捕获 pointerup；若同位置抬起后没有正常
  // click，就在下一拍补做一次，正常 click 则携带 detail 走原有单击/双击语义。
  let titlePointer=null,titleClickTimer=0;
  titleGen.onpointerdown=e=>{
    if(e.button!==0)return;
    clearTimeout(titleClickTimer);titleClickTimer=0;
    titlePointer={id:e.pointerId,x:e.clientX,y:e.clientY};
    if(titleGen.setPointerCapture)titleGen.setPointerCapture(e.pointerId);
  };
  titleGen.onpointerup=e=>{
    const p=titlePointer;titlePointer=null;
    if(!p||p.id!==e.pointerId||Math.hypot(e.clientX-p.x,e.clientY-p.y)>8)return;
    titleClickTimer=setTimeout(()=>{titleClickTimer=0;activateTitleGeneration(1);},0);
  };
  titleGen.onpointercancel=()=>{titlePointer=null;clearTimeout(titleClickTimer);titleClickTimer=0;};
  titleGen.onclick=e=>{
    clearTimeout(titleClickTimer);titleClickTimer=0;
    activateTitleGeneration(e.detail);
  };
  const refreshTitleConfig=data=>{
    titleConfig=data;renderTitleGeneration();
    if(data.warning){notice.hidden=false;notice.textContent=data.warning;}
  };
  settings.onclick=async()=>{
    try{
      const data=await titleSettings("read");
      if(formClosed||!settings.isConnected||settings.getAttribute("aria-expanded")==="true")return;
      refreshTitleConfig(data);
      openTitleSettings(settings,data,next=>{
        cancelTitleGeneration("superseded");notice.hidden=true;refreshTitleConfig(next);
      });
    }catch{toast("无法读取标题设置，请重试");}
  };
  titleSettings("read").then(data=>{if(!titleConfig)refreshTitleConfig(data);}).catch(()=>{});
  renderTitleGeneration();
  if(prefill&&prefill.autoTitle)startTitleGeneration({seed:prefill.title||documentTitle([...titleDocuments]),source:prefill.titleSource||"unknown"});
  const setBusy=on=>f.querySelectorAll("input,textarea,select,button").forEach(x=>x.disabled=on);
  let releaseDraft=()=>{};
  const submit=async()=>{
    const v=inp.value.trim();if(!v||pendingUpload())return false;
    if(filteredTypes.length>1&&!tags.some(tag=>filteredTypes.includes(tag))){
      toast("⚠ 请先为新任务确认一个类型标签");
      const btn=f.querySelector(".af-tag-pill");openTagPicker("af-tags",btn,tags,"draft",async next=>{tags=next;pillsRender();return tags;});
      return false;
    }
    // 与当前筛选对不上就先告知结果；清筛选只作为创建成功 toast 的可选动作——它会
    // render() 重绘整块看板，必须等表单卸载后再由用户触发。创建失败时不显示补救动作，
    // 当前筛选也保持原样。
    const conflicts=draftFilterConflicts({repo,prio,tags});
    if(conflicts.length){
      const act=await showFilterConflictModal(conflicts);
      if(act!=="keep"){inp.focus();return false;}
    }
    setBusy(true);
    const trace=createTrace(operationId);
    let r;
    try{
      r=await api(promoteId?"/api/promote":"/api/create",{id:promoteId,title:v,status,
        desc:ta.value.trim(),
        worktree:repoWt,
        priority:prio,parent:parentId,owner_tool:ownerTool||((DATA.available_tools||[]).length===1?DATA.available_tools[0]:""),tags,
        reference_source:referenceSource,operation_id:operationId});
      trace.mark("response");
    }catch(e){
      trace.mark("failed");trace.report("","create_error");
      // 网络异常/连接中断（如服务端热重载瞬间掉线）：数据可能已经写盘成功，
      // 只是响应没送达——不能断言"创建失败"，提示用户刷新确认，并解除禁用让其可重试
      alert("网络异常，创建请求的响应丢失了——刷新页面确认一下是否已经创建成功，避免重复创建");
      setBusy(false);updateOk();return false;
    }
    if(!r.ok){trace.report("","create_error");alert(r.msg||"创建失败");setBusy(false);updateOk();return false;}
    createdId=r.msg||"";formClosed=true;  // 供 LLM 标题回填定位新卡片
    if(lastGenerated&&createdId){
      const g=lastGenerated;
      api("/api/title-feedback",{id:createdId,generated:g.title,source:g.source,text:g.text,documents:g.documents,job_id:g.jobId}).catch(()=>{});
    }
    releaseDraft();
    gcOrphan();  // 已写进描述的引用会被保留，只清粘贴后又删掉的
    // 写盘成功后立即结束本次表单；看板在后台刷新，不自动展开下一张空表单。
    await refreshCreatedCard(f,createdId,v,trace);
    // 灵感已转为待办，源卡随刷新离开灵感列；空槽保持到这里，不先弹回再消失
    if(promoteId)setPromotingIdea("");
    // 卡片确实建了、只是当前筛选下看不见：把去向和补救都交给创建成功回执。
    // 此时表单已经卸载，用户点动作触发 render() 不会打断提交流程。
    if(conflicts.length){
      toast("✓ 已创建 · 被"+conflicts.map(c=>`「${c.label}：${c.value}」`).join("、")+"筛选隐藏","ok",
            {label:"清除筛选",onClick:()=>clearDraftConflicts(conflicts)});
    }
    return true;
  };
  ok.onclick=()=>submit();
  const discard=()=>{if(formClosed)return;cancelTitleGeneration("form_discard");formClosed=true;releaseDraft();
    const from=promoteId?f.getBoundingClientRect():null;
    f.remove();
    // 取消转换：灵感卡从表单所在处飞回自己的空槽
    if(promoteId)flyIdeaHome(promoteId,from).then(()=>{if(!promotingIdea())setPromotingIdea("");});
    gcOrphan();};
  const isDraftDirty=()=>!!(inp.value.trim()||ta.value.trim());
  const draftSnapshot=()=>({version:1,title:inp.value,desc:ta.value,repo,worktree:repoWt,priority:prio,
    parent:parentId,owner_tool:ownerTool,tags:[...tags],uploaded:[...uploaded],reference_source:referenceSource,
    operation_id:operationId});
  if(!promoteId){
    let lastFocus=inp;
    f.addEventListener("focusin",e=>{if(e.target===inp||e.target===ta)lastFocus=e.target;});
    ACTIVE_TASK_DRAFT={form:f,closed:false,focus:()=>{
      const target=lastFocus&&f.contains(lastFocus)?lastFocus:inp;target.focus();
      if(target===inp||target===ta)target.selectionStart=target.selectionEnd=target.value.length;
    }};
    persistDraft=()=>{
      try{
        if(isDraftDirty())sessionStorage.setItem(TASK_DRAFT_STORAGE_KEY,JSON.stringify(draftSnapshot()));
        else sessionStorage.removeItem(TASK_DRAFT_STORAGE_KEY);
      }catch(_){}
    };
    releaseDraft=()=>{
      if(ACTIVE_TASK_DRAFT&&ACTIVE_TASK_DRAFT.form===f){ACTIVE_TASK_DRAFT.closed=true;ACTIVE_TASK_DRAFT=null;}
      clearStoredTaskDraft();
    };
    persistDraft();
    if(restored){toast("已恢复未创建的任务");requestAnimationFrame(()=>ACTIVE_TASK_DRAFT&&ACTIVE_TASK_DRAFT.form===f&&ACTIVE_TASK_DRAFT.focus());}
  }
  f.querySelector(".af-cancel").onclick=discard;
  f.onkeydown=async e=>{
    if(e.key==="Escape"){
      e.preventDefault();e.stopPropagation();discard();return;
    }
    if(e.target===ta&&mdIndentKey(e,ta,descGrow))return;
    if(e.target===ta&&mdQuoteKey(e,ta,descGrow,e.shiftKey))return;
    if(e.target===ta&&mdHotkey(e,ta,descGrow))return;
    if(e.key==="Enter"&&!isImeEnter(e)&&e.target===inp){e.preventDefault();submit();return;}
    if(e.key==="Enter"&&!e.shiftKey&&!isImeEnter(e)&&e.target===ta){e.preventDefault();submit();return;}
  };
}
function openIdeaPromotion(t){
  closeDetail();
  if(statusSel!=="__all"){statusSel="__all";saveFilters();renderPills();render();}
  const body=document.querySelector('.col-body[data-status="backlog"]');if(!body)return;
  const desc=t.idea_content||"",{text,documents}=ideaTitleContext(desc);
  showAddForm(body,"backlog",{promoteId:t.id,desc,title:heuristicTitle(text)||documentTitle(documents),
    autoTitle:!!text||documents.length>0,documents,titleSource:"idea"});body.scrollTo({top:0});
}
// 复用列结构和未修改的卡片，避免更新单张卡片时重建整个看板。
let BOARD_SHAPE="";                  // 上一次渲染的列结构键
const BOARD_COLS=new Map();          // status -> {folded, mount, el, body}
const CARD_CACHE=new Map();          // id -> {sig, el}
// 卡片是 (任务对象, 搜索态, 本地启动失败态, 标题里引用到的任务, 命中的已选标签) 的纯函数：签名一致
// 就直接复用旧节点。标题里的 p-xxxx 会按现存任务渲染成链接，所以被引用任务的存在性
// 与标题也要进签名，否则新建/改名后旧卡上的引用会停留在旧样子。
function cardRefSig(title){
  const ids=String(title||"").match(/p-[0-9a-z]{4}/gi);
  if(!ids)return "";
  const tasks=DATA.tasks||[];
  return ids.map(id=>{const r=tasks.find(x=>x.id===id);return id+":"+(r?(r.title||""):"\u0000");}).join("|");
}
function cardSig(t){
  return JSON.stringify(t)+"\u0001"+searchQ+
    "\u0001"+JSON.stringify((SEARCH_HITS&&SEARCH_HITS.get(t.id))||null)+
    "\u0001"+(LAUNCH_FAIL.get(t.id)||"")+
    "\u0001"+(t.status==="idea"&&promotingIdea()===t.id?"promoting":"")+
    "\u0001"+cardRefSig(t.title)+
    // 标签 chip 按筛选选中态渲染深色：只取本卡命中的已选标签，切换筛选时只重绘受影响的卡。
    "\u0001"+(t.tags||[]).filter(x=>tagSel.includes(x)).join("\u0002");
}
function cardFor(t){
  const hit=CARD_CACHE.get(t.id),sig=cardSig(t);
  if(hit&&hit.sig===sig)return hit.el;
  const el=card(t);CARD_CACHE.set(t.id,{sig,el});return el;
}
function pruneCardCache(){
  if(!CARD_CACHE.size)return;
  const alive=new Set((DATA.tasks||[]).map(t=>t.id));
  for(const id of [...CARD_CACHE.keys()])if(!alive.has(id))CARD_CACHE.delete(id);
}
// 结构键只描述"列骨架长什么样"：列集合、折叠态、空/非空（空列要放 .empty 占位、
// 计数胶囊也不渲染）、以及搜索态（空态文案不同）。键一致就只补卡片差异。
function boardShapeKey(plan,solo){
  return (solo?"solo:"+statusSel:"full")+"|"+(searchQ?"q":"")+"|"+
    plan.map(p=>p.status+(p.folded?"^":"")+(p.items.length?"":"0")).join(",");
}
// 只增删/移动真正变化的卡片节点：列骨架、遮罩、溢出胶囊、监听器和已解码的图片
// 全部原地保留，滚动位置也不需要另外存取。
function syncColumnCards(body,items){
  const want=items.map(cardFor),alive=new Set(want);
  const isCard=ch=>ch.classList&&ch.classList.contains("card");
  for(const ch of [...body.children])if(isCard(ch)&&!alive.has(ch))ch.remove();
  const cards=()=>[...body.children].filter(isCard);
  let cur=cards();
  for(let i=0;i<want.length;i++){
    if(cur[i]===want[i])continue;
    body.insertBefore(want[i],cur[i]||null);
    cur=cards();
  }
}
function renderIncremental(plan,solo){
  if(!BOARD_SHAPE||BOARD_SHAPE!==boardShapeKey(plan,solo))return false;
  for(const p of plan){
    const c=BOARD_COLS.get(p.status);
    if(!c||c.folded!==p.folded||!c.el.isConnected)return false;
  }
  for(const p of plan){
    const c=BOARD_COLS.get(p.status);
    if(p.folded){
      const count=c.el.querySelector(".fcnt");
      if(count)count.textContent=p.items.length;
      c.el.classList.toggle("f-empty",!p.items.length);
      continue;
    }
    const cnt=c.el.querySelector(".cnt");if(cnt)cnt.textContent=p.items.length;
    syncColumnCards(c.body,p.items);
  }
  return true;
}
function queuePendingPasteFx(){
  if([...PENDING_PASTE_FX.values()].some(fx=>fx.ready))requestAnimationFrame(()=>playPendingPasteFx());
}
// ── 系统诊断 ───────────────────────────────────────────────────
// 面板是两层同槽位：列表页做索引（三段吸顶、行统一「进入详情」语义），详情页给
// 全文、字段表、日志上下文和真按钮。列表层 DOM 始终保留，返回零成本。
// 「已读」是 localStorage 里的一个时间戳，仅用于算红点；丢了最多让红点重现一次。
// 方案见 docs/technical-system-diagnostics.md。
const DIAG_SEEN_KEY="pins.diag.seen";
// 本次任务详情是不是从诊断面板点进来的：决定详情关闭后是否回到面板。
// 只是一个来路标记，不是导航栈——详情内部继续跳任务由 navStack 负责。
let DIAG_RETURN=false;
let DIAG_DATA=null,DIAG_DAYS=7,DIAG_CUR=null,DIAG_ENV_BUSY=false;
// 进日志阅读器时的来路条目身份。记身份不记下标：返回时会重新取数，新事件插到
// 头部会让下标整体偏移，按下标恢复就会打开另一条。
let DIAG_LOG_FROM=null;
let DIAG_FOLD_OPEN=false;
const DIAG_ROWS={env:[],system:[],tasks:[]};
const DIAG_SEC_LABEL={orphans:"无任务卡的 worktree",env:"环境自检",system:"系统事件",tasks:"任务错误"};
const DIAG_SEC_SOURCE={orphans:"在已知项目中发现的、缺少任务卡的 Git worktree",env:"打开面板时实时探测本机，不落盘",
  system:"来自 ~/.pins/.logs/ui.log，按事件名后缀分级",
  tasks:"来自任务卡的 launch_error / archive_error / worktree_error 与进度日志"};
const IC_DG_OK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.6 2.6L16 9.6"/></svg>';
const IC_DG_CHECK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 8"/></svg>';
const IC_DG_WARN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4.5 21 19H3z"/><path d="M12 10v4"/><path d="M12 16.6v.1"/></svg>';
const IC_DG_ERR='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/></svg>';
const IC_DG_CHEV='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m9 6 6 6-6 6"/></svg>';
const IC_DG_BACK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m14 6-6 6 6 6"/></svg>';
const IC_DG_ENV='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="11" rx="1.8"/><path d="M9 20h6M12 16v4"/></svg>';
const IC_DG_TASK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M8 9h8M8 13h5"/></svg>';
const IC_DG_FILE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M13 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9z"/><path d="M13 3v6h6"/></svg>';
const IC_DG_COPY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5h10"/></svg>';
const IC_DG_PLAY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4.5 19 12 7 19.5z"/></svg>';
const IC_DG_REFRESH='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>';
const IC_DG_SEARCH='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/></svg>';
const IC_DG_DOWN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14m-6-6 6 6 6-6"/></svg>';
const IC_DG_WRAP='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h12a3 3 0 1 1 0 6h-3"/><path d="m14 15-2 3 2 3"/></svg>';
const IC_DG_FILTER='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16l-6.5 7.2V19l-3 1.5v-8.3z"/></svg>';
const DIAG_STATE_ICON={ok:IC_DG_OK,warn:IC_DG_WARN,err:IC_DG_ERR,stale:IC_DG_ERR,
  'stale rec':IC_DG_OK,'stale quiet':IC_DG_ERR};
const DIAG_STALE={recovered:{label:'已恢复',row:'rec',tag:'ok'},
  quiet:{label:'已静默',row:'quiet',tag:'quiet'},'task-deleted':{label:'任务已删除',row:'',tag:''}};
const DIAG_SEV_LABEL={err:"错误",warn:"警告",ok:"正常"};

function diagSeen(){try{return localStorage.getItem(DIAG_SEEN_KEY)||"";}catch(e){return "";}}
function diagSetSeen(v){try{localStorage.setItem(DIAG_SEEN_KEY,v||"");}catch(e){}}

// 有错误就常驻警示色（已读只是不再催，不掩盖问题仍然存在）；红点只数真错误。
function syncDiagBadge(){
  const btn=document.getElementById("diagBtn"),badge=document.getElementById("diagBadge");
  if(!btn||!badge)return;
  const d=(DATA&&DATA.diagnostics)||{},err=d.err||0,warn=d.warn||0,total=d.total||0;
  const unread=!!((d.env_bad?.err||0)||(err&&d.latest&&d.latest>diagSeen()));
  btn.classList.toggle("alert",total>0);
  badge.classList.toggle("show",unread);
  badge.textContent=unread?String(err):"";
  btn.title=total?("系统诊断 · "+err+" 错误 · "+warn+" 警告"+(d.latest?" · 最近 "+diagWhen(d.latest):"")):"系统诊断";
}

// 今天的事件只显示时分，更早的带日期——面板里绝大多数条目都是刚发生的。
function diagWhen(ts){
  if(!ts)return "";
  const today=new Date(),pad=n=>String(n).padStart(2,"0");
  const d=today.getFullYear()+"-"+pad(today.getMonth()+1)+"-"+pad(today.getDate());
  return ts.slice(0,10)===d?("今天 "+ts.slice(11,16)):(ts.slice(5,10)+" "+ts.slice(11,16));
}
// 同一分钟内的同一个事件合并成一行：一次操作连报两次是常态，列表不该为此翻倍。
// 明细在详情页按条列出，所以合并不丢信息。
function diagMergeSystem(list){
  const out=[],index={};
  for(const r of (list||[])){
    // 失效事件不能吞掉同分钟的有效失败；不同已删任务也保留各自的字段与结论。
    const key=JSON.stringify([r.event,(r.ts||"").slice(0,16),r.stale||"",r.stale?diagSystemSubject(r):""]);
    if(index[key]!==undefined){
      const row=out[index[key]];
      row.items.push(r);
      if(r.severity==="err")row.severity="err";
      if(r.recovered_ts&&(r.recovered_ts>(row.recovered_ts||""))){
        row.recovered_ts=r.recovered_ts;row.recovered_by=r.recovered_by;
      }
      continue;
    }
    index[key]=out.length;
    out.push(Object.assign({},r,{items:[r]}));
  }
  return out;
}
function diagSystemSubject(r){return r.task||(r.fields||{}).wt||(r.fields||{}).port||"";}
function diagCountDots(rows){
  const live=rows.filter(r=>!r.stale);
  if(rows.length&&!live.length)return '<i class="k"></i>无待处理';
  rows=live;
  const err=rows.filter(r=>r.severity==="err").length;
  const warn=rows.filter(r=>r.severity==="warn").length;
  const parts=[];
  if(err)parts.push('<i class="e"></i>'+err+" 错误");
  if(warn)parts.push('<i class="w"></i>'+warn+" 警告");
  return parts.join(" · ");
}
function diagEnvCount(env){
  const bad=env.filter(r=>r.state!=="ok");
  if(!env.length)return "探测失败";
  if(!bad.length)return '<i class="k"></i>'+"全部就绪";
  const parts=[];
  const miss=bad.filter(r=>r.state==="err").length,down=bad.filter(r=>r.state==="warn").length;
  if(miss)parts.push('<i class="e"></i>'+miss+" 项缺失");
  if(down)parts.push('<i class="w"></i>'+down+" 项降级");
  return parts.join(" · ");
}
// 指定了某个工具、还没做完的任务数——环境缺一个 CLI 到底影响多大，这是唯一能
// 当场答出来的口径。数据来自看板已有的任务快照，不为此加接口。
function diagAffectedTasks(toolKey){
  return (DATA.tasks||[]).filter(t=>t.owner_tool===toolKey&&(t.status==="doing"||t.status==="backlog"));
}

function diagSection(kind,icon,countHtml,action,rowsHtml,empty){
  const q='<span class="q" title="'+esc(DIAG_SEC_SOURCE[kind]||"")+'">i</span>';
  return '<section class="dg-sec" data-diag-section="'+kind+'"><div class="dg-sec-head"><span class="ic">'+icon+'</span>'+
    '<b>'+esc(DIAG_SEC_LABEL[kind])+'</b>'+
    (countHtml?'<span class="cnt">'+countHtml+'</span>':'')+q+
    (action||'')+'</div>'+
    (rowsHtml||('<div class="dg-empty">'+IC_DG_OK+esc(empty)+'</div>'))+'</section>';
}
function diagRow(kind,i,sev,titleHtml,descHtml,when,unread){
  return '<div class="dg-row '+sev+'" role="button" tabindex="0" aria-expanded="false" '+
    'data-diag-open="'+kind+':'+i+'" data-diag-item="'+kind+':'+i+'">'+
    '<span class="st">'+(DIAG_STATE_ICON[sev]||"")+'</span>'+
    '<div><div class="dg-title">'+titleHtml+'</div>'+
    (descHtml?'<div class="dg-desc">'+descHtml+'</div>':'')+'</div>'+
    '<span class="dg-when">'+(unread?'<span class="dg-unread"></span>':'')+esc(when||"")+'</span>'+
    '<span class="dg-chev">'+IC_DG_CHEV+'</span>'+
    '<div class="dg-exp"><div></div></div></div>';
}
function diagEnvItems(){return (DIAG_DATA?.env||[]).flatMap(c=>c.items||[]);}
function diagEnvChip(r,i){
  const active=r.state==='err'||r.state==='warn',tag=active?'button':'span';
  return '<'+tag+' class="dg-envchip '+(r.state==='ok'?'':r.state)+(r.kind==='browser'?' browser':'')+'"'+
    (active?' type="button" aria-expanded="false" data-diag-open="env:'+i+'"':'')+
    ' title="'+esc(r.note||r.detail||'')+'">'+(r.state==='ok'?IC_DG_CHECK:(DIAG_STATE_ICON[r.state]||''))+esc(r.label)+
    (r.missing||r.version?' <span class="version">'+esc(r.status_text||(r.missing?'未安装':r.version))+'</span>':'')+'</'+tag+'>';
}
function diagEnvBody(env){
  if(!env.length)return '<div class="dg-empty plain">本次探测未完成，点「重新探测」再试</div>';
  let i=0;
  return env.map(c=>{
    const items=(c.items||[]).map(r=>({r,i:i++}));
    const parts=(c.rule||'').split(' · '),prefix=parts.shift();
    const rule=esc(prefix)+(parts.length?' · <b>'+esc(parts.join(' · '))+'</b>':'');
    return '<div class="dg-envcat '+c.state+'" data-env-cat="'+esc(c.cat)+'">'+
      '<span class="st">'+(c.state==='ok'?IC_DG_CHECK:(DIAG_STATE_ICON[c.state]||''))+'</span><span class="nm">'+esc(c.label)+'</span>'+
      '<div class="bd"><div class="rule">'+rule+'</div><div class="chips">'+
      items.map(({r,i})=>diagEnvChip(r,i)).join('')+'</div></div></div>'+
      items.filter(({r})=>r.state==='err'||r.state==='warn').map(({r,i})=>
        diagRow('env',i,r.state,esc(r.label)+(r.missing?' '+esc(r.status_text||'未安装'):' · '+esc(DIAG_SEV_LABEL[r.state])),
          '', '刚刚探测',false).replace('class="dg-row ', 'class="dg-row dg-envdetail ')).join('');
  }).join('');
}
function diagEnvSection(){
  const env=DIAG_DATA?.env||[];
  return diagSection('env',IC_DG_ENV,diagEnvCount(env),
    '<button type="button" class="r" data-diag-reprobe'+(DIAG_ENV_BUSY?' disabled':'')+'>'+
    IC_DG_REFRESH+(DIAG_ENV_BUSY?'探测中…':'重新探测')+'</button>',diagEnvBody(env),'本机环境齐全');
}
function renderDiagEnv(){
  const section=document.querySelector('#diag [data-diag-section="env"]');
  if(section)section.outerHTML=diagEnvSection();
}
function diagSystemDesc(r){
  const f=r.fields||{};
  const prose=r.items.map(x=>((x.fields||{}).reason||(x.fields||{}).msg||(x.fields||{}).err||"")).filter(Boolean).join(" · ");
  const bits=[];
  if(r.task)bits.push('任务 <span class="dg-tid">'+esc(r.task)+'</span>');
  if(prose)bits.push(esc(prose));
  return bits.join(" · ");
}
function diagSystemBody(rows){
  const seen=diagSeen();
  const live=[],stale=[];
  rows.forEach((r,i)=>{
    const state=DIAG_STALE[r.stale];
    (r.stale?stale:live).push(diagRow("system",i,state?'stale'+(state.row?' '+state.row:''):r.severity,
    esc(r.message||r.event)+' <code>'+esc(r.event)+'</code>'+
      (r.items.length>1?'<span class="x2">×'+r.items.length+'</span>':"")+
      (state?'<span class="dg-tag '+state.tag+'">'+state.label+'</span>':""),
    diagSystemDesc(r),diagWhen(r.ts),!!(!r.stale&&r.ts&&r.ts>seen)));
  });
  if(!stale.length)return live.join("");
  const empty='<div class="dg-empty">'+IC_DG_OK+'近 '+DIAG_DATA.days+' 天没有待处理的系统级失败</div>';
  const counts=['recovered','quiet','task-deleted'].map(kind=>{
    const n=rows.filter(r=>r.stale===kind).length;
    return n?(kind==='task-deleted'?'已失效':DIAG_STALE[kind].label)+' '+n+' 条':'';
  }).filter(Boolean).join(' · ');
  const deletedOnly=rows.filter(r=>r.stale).every(r=>r.stale==='task-deleted');
  return (live.join("")||empty)+
    '<button type="button" class="dg-fold'+(DIAG_FOLD_OPEN?' open':'')+'" data-diag-fold '+
    'aria-expanded="'+DIAG_FOLD_OPEN+'" aria-controls="diagStaleRows"><b>'+counts+'</b>'+
    (deletedOnly?'<span>任务已删除，无需处理</span>':'')+IC_DG_CHEV+'</button>'+
    '<div class="dg-fold-body" id="diagStaleRows"'+(DIAG_FOLD_OPEN?'':' hidden')+'>'+stale.join("")+'</div>';
}
function diagSetFold(open){
  DIAG_FOLD_OPEN=open;
  const fold=document.querySelector('#diag [data-diag-fold]'),body=document.getElementById('diagStaleRows');
  if(!fold||!body)return;
  if(!open){
    body.querySelectorAll('.dg-row.open').forEach(diagCollapse);
    if(DIAG_CUR?.kind==='system'&&diagDetailItem('system',DIAG_CUR.i)?.stale)DIAG_CUR=null;
  }
  fold.classList.toggle('open',open);fold.setAttribute('aria-expanded',String(open));body.hidden=!open;
}
function diagTaskBody(rows){
  const seen=diagSeen();
  return rows.map((r,i)=>diagRow("tasks",i,r.severity,
    esc(r.label)+' · <span class="dg-tid">'+esc(r.tid)+'</span> '+esc(r.title),
    esc(r.message||""),diagWhen(r.ts),!!(r.ts&&r.ts>seen))).join("");
}

function orphanSection(rows){
  if(!rows.length)return "";
  return diagSection("orphans",IC_DG_WARN,String(rows.length),"",rows.map((p,i)=>
    '<div class="dg-orphan"><div><b>'+esc(p.branch)+'</b><div>'+esc(p.note||p.worktree)+'</div></div>'+
    (!p.note?'<button type="button" data-orphan="'+i+'">查看改动</button>':'')+'</div>').join(""),"");
}
async function inspectOrphan(row){
  const r=await api("/api/orphan-worktree",{worktree:row.worktree});
  if(!r.ok){toast(r.msg);return;}
  const p=r.msg;
  const confirm=await showTaskActionModal({title:"无任务卡的 worktree",body:deletionPlanHtml(p)+
    (p.diff?'<pre class="delete-changes">'+esc(p.diff)+'</pre>':'')+
    (p.truncated?'<div>差异仅显示前 64 KB</div>':''),
    confirmLabel:"丢弃改动并删除…",danger:true});
  if(!confirm||!await showTaskActionModal({title:"永久删除 "+p.branch+"？",
    body:"将丢弃预览中的改动并删除目录和本地分支。",confirmLabel:"永久删除",danger:true}))return;
  const result=await api("/api/orphan-worktree",{worktree:p.worktree,impact:p.impact});
  toast(result.ok?"已删除孤儿 worktree":result.msg);
  await openDiag(DIAG_DAYS);
}
function renderDiagList(){
  const page=document.querySelector("#diag .dg-page.list");
  if(!page)return;
  const d=DIAG_DATA;
  if(!d){page.innerHTML='<div class="dg-head"><h2>系统诊断</h2></div><div class="dg-loading">正在体检…</div>';return;}
  const env=d.env||[],sys=DIAG_ROWS.system,tasks=DIAG_ROWS.tasks;
  const seen=diagSeen(),latest=(d.counts&&d.counts.latest)||"";
  const unread=(sys.concat(tasks)).filter(r=>!r.stale&&r.ts&&r.ts>seen).length;
  const days=[7,30].map(n=>'<button type="button" data-diag-days="'+n+'"'+
    (DIAG_DAYS===n?' class="on"':'')+'>近 '+n+' 天</button>').join("<span>·</span>");
  page.innerHTML=
    '<div class="dg-head"><h2>系统诊断</h2><span class="dg-sub">'+days+'</span>'+
      '<span class="dg-spacer"></span>'+
      '<button type="button" class="dg-close" data-diag-close aria-label="关闭"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>'+
    '<div class="dg-body">'+
      orphanSection(d.orphans||[])+diagEnvSection()+
      diagSection("system",IC_DG_WARN,diagCountDots(sys),
        '<button type="button" class="r" data-diag-log="ui.log">打开 ui.log</button>',
        diagSystemBody(sys),"近 "+d.days+" 天没有系统级失败")+
      diagSection("tasks",IC_DG_TASK,diagCountDots(tasks),"",
        diagTaskBody(tasks),"没有任务处于失败状态")+
    '</div>'+
    '<div class="dg-foot">'+
      (latest?"最近事件 "+esc(diagWhen(latest)):"近 "+d.days+" 天没有问题")+
      (unread?' · '+unread+' 条未读<button type="button" data-diag-seen>全部标记已读</button>':'')+
    '</div>';
  page.querySelectorAll("[data-orphan]").forEach(btn=>{
    btn.onclick=()=>inspectOrphan(d.orphans[Number(btn.dataset.orphan)]);
  });
}

// 就地展开详情。局部 DOM 操作、不整体重绘——重绘会丢滚动位置和焦点。
function diagCollapse(row){
  if(!row)return;
  row.classList.remove("open");
  row.setAttribute("aria-expanded","false");
  const chip=document.querySelector('.dg-envchip[data-diag-open="'+row.getAttribute('data-diag-item')+'"]');
  if(chip)chip.setAttribute('aria-expanded','false');
  // 过渡跑完再清空内容：立刻清会让收起动画在半途丢掉高度、直接塌下去
  const box=row.querySelector(".dg-exp>div");
  if(box)setTimeout(()=>{if(!row.classList.contains("open"))box.innerHTML="";},200);
}
function toggleDiagExpand(key,opts){
  opts=opts||{};
  const row=document.querySelector('#diag [data-diag-item="'+key+'"]');
  if(!row)return;
  const wasOpen=row.classList.contains("open");
  // 同一时刻只开一条：诊断的典型动作是把三五条挨个看一遍，多条并开只会让
  // 列表越滚越长、展开的那条反而离开视野
  document.querySelectorAll("#diag .dg-row.open").forEach(x=>{if(x!==row)diagCollapse(x);});
  if(wasOpen&&!opts.keepOpen){diagCollapse(row);DIAG_CUR=null;return;}
  const parts=key.split(":"),kind=parts[0],i=Number(parts[1]);
  const item=diagDetailItem(kind,i);
  if(!item)return;
  if(kind==='system'&&item.stale)diagSetFold(true);
  DIAG_CUR={kind,i};
  row.querySelector(".dg-exp>div").innerHTML=diagExpandBody(kind,item);
  row.classList.add("open");
  row.setAttribute("aria-expanded","true");
  const chip=document.querySelector('.dg-envchip[data-diag-open="'+key+'"]');
  if(chip)chip.setAttribute('aria-expanded','true');
  if(kind==="system")diagLoadContext(item);
  if(!opts.noScroll)requestAnimationFrame(()=>row.scrollIntoView({block:"nearest"}));
}
function diagExpandBody(kind,item){
  if(kind==="system")return diagDetailSystem(item);
  if(kind==="tasks")return diagDetailTask(item);
  return diagDetailEnv(item);
}

// 条目身份：用来在重新取数后把「刚才看的是哪一条」找回来
function diagItemIdent(kind,item){
  if(!item)return "";
  if(kind==="system")return JSON.stringify([item.ts,item.event,item.stale||"",item.stale?diagSystemSubject(item):""]);
  if(kind==="tasks")return item.tid+"|"+item.kind;
  return item.key||"";
}
function diagIndexOfIdent(kind,ident){
  const list=kind==="env"?diagEnvItems():DIAG_ROWS[kind];
  return (list||[]).findIndex(x=>diagItemIdent(kind,x)===ident);
}
function diagDetailItem(kind,i){
  const list=kind==="env"?diagEnvItems():DIAG_ROWS[kind];
  return list?list[i]:null;
}
function dtSection(title,inner,right){
  return '<div class="dt-sec"><div class="h">'+esc(title)+(right||"")+'</div>'+inner+'</div>';
}
function dtKv(pairs){
  return '<div class="dt-kv">'+pairs.map(([k,v])=>'<span class="k">'+esc(k)+'</span><span class="v">'+v+'</span>').join("")+'</div>';
}
function dtActs(list){
  return '<div class="dt-acts">'+list.filter(Boolean).join("")+'</div>';
}
function dtBtn(attr,label,icon,cls){
  return '<button type="button" class="btn'+(cls?" "+cls:"")+'" '+attr+'>'+(icon||"")+esc(label)+'</button>';
}
// 日志行着色与阅读器同源：时间戳/pid 淡、事件名按严重度上色、k= 键名灰
function diagColorLogLine(text){
  const m=/^(\[[^\]]+\])(\s+\[pid \d+\])(\s+)([a-z0-9-]+)(.*)$/.exec(text||"");
  if(!m)return esc(text||"");
  const sev=/-(fail|error)$/.test(m[4])?"e":/-(refused|timeout)$/.test(m[4])?"w":"";
  const rest=esc(m[5]).replace(/([A-Za-z_][A-Za-z0-9_]*)=/g,'<span class="k">$1=</span>');
  return '<span class="ts">'+esc(m[1])+'</span><span class="pid">'+esc(m[2])+'</span>'+m[3]+
    '<span class="ev '+sev+'">'+esc(m[4])+'</span>'+rest;
}

const DIAG_RECOVERY_ACTION={
  'agent-handshake':'重试并握手成功','codex-thread-bind':'会话已绑定','codex-thread-adopt':'会话已绑定',
  'traex-thread-bind':'会话已绑定','codex-thread-name':'标题同步成功','traex-thread-name':'标题同步成功',
  'codex-thread-discover-ok':'会话查询恢复','traex-thread-discover-ok':'会话查询恢复',
  'codex-thread-discover-verified':'会话重新核验通过','traex-thread-discover-verified':'会话重新核验通过',
  'codex-trust':'信任条目已写入','codex-trust-remove':'信任条目已清理','chat-sync':'对话已落盘','serve':'看板服务已启动'};
function diagRecoveryProse(r){
  if(r.stale==='task-deleted')return '<div class="dt-prose muted">任务 '+esc(r.task)+' 已删除，这次失败无需处理；日志记录仍保留在 ui.log。</div>';
  if(r.stale==='quiet')return '<div class="dt-prose quiet">至少 30 分钟未再记录同类失败，任务仍有会话绑定且无启动错误。这是静默推断，未找到明确的恢复事件，不代表已经验证会话健康。</div>';
  if(r.stale!=='recovered')return '';
  if((r.recovered_by||'').endsWith('-discover-verified'))return '<div class="dt-prose rec">'+
    esc(r.recovered_ts)+' 重新核验通过，确认当前会话可定位。实际恢复时间未记录。 <span class="ev">'+esc(r.recovered_by)+'</span></div>';
  const seconds=Math.max(0,Math.round((Date.parse((r.recovered_ts||'').replace(' ','T'))-Date.parse(r.ts.replace(' ','T')))/1000));
  const elapsed=Number.isFinite(seconds)?(seconds<60?seconds+' 秒后':seconds<3600?Math.floor(seconds/60)+' 分钟后':
    seconds<86400?Math.floor(seconds/3600)+' 小时后':Math.floor(seconds/86400)+' 天后'):'';
  return '<div class="dt-prose rec">已于 '+esc(r.recovered_ts)+' 恢复 · '+elapsed+
    esc(DIAG_RECOVERY_ACTION[r.recovered_by]||'后续操作成功')+' <span class="ev">'+esc(r.recovered_by)+'</span></div>';
}
function diagDetailSystem(r){
  const first=r.items[0]||r;
  const prose=[...new Set(r.items.map(x=>((x.fields||{}).reason||(x.fields||{}).msg||(x.fields||{}).err||"")).filter(Boolean))];
  const canRecheck=!r.stale&&r.task&&['codex-thread-discover-fail','traex-thread-discover-fail'].includes(r.event);
  // 字段表第一行固定是 ts · pid：它们是「这条什么时候、谁写的」，和 fields 同级
  const kv=[["ts",esc(r.ts)+" · pid "+esc(first.pid)+
    (r.items.length>1?" · 同分钟 "+r.items.length+" 次":"")]];
  for(const [k,v] of Object.entries(first.fields||{})){
    kv.push([k,(k==="task"||k==="id")&&/^p-[0-9a-z]{4,}$/.test(v)
      ?(r.stale==='task-deleted'?'<span class="dg-tid dead">'+esc(v)+'</span> <small>已删除</small>'
        :r.stale==='recovered'?'<span class="dg-tid">'+esc(v)+'</span>'+diagTaskTitleSuffix(v)
        :'<button type="button" class="dg-tid" data-diag-task="'+esc(v)+'">'+esc(v)+'</button>'+diagTaskTitleSuffix(v))
      :esc(v)]);
  }
  const body='<div class="dt-body">'+
    diagRecoveryProse(r)+
    (prose.length?'<div class="dt-prose">'+prose.map(esc).join("<br>")+'</div>':"")+
    (canRecheck?'<div class="dt-prose" data-diag-recheck-result role="status" hidden></div>':'')+
    dtSection("字段",dtKv(kv))+
    dtSection("在 ui.log 中的位置",
      '<div class="dt-ctx" id="dt-ctx"><div class="dg-loading">正在定位…</div></div>',
      '<button type="button" class="r" data-diag-log="'+esc(r.ts)+'|'+esc(r.event)+'">打开完整文件</button>')+
    dtSection("原始行",r.items.map(x=>'<div class="dt-raw">'+esc(x.raw)+'</div>').join(""))+
    '</div>';
  return body+dtActs([
    canRecheck?dtBtn('data-diag-recheck="'+esc(r.task)+'" data-diag-event="'+esc(r.event)+'"',"重新核验",IC_DG_REFRESH,"primary"):'',
    r.task&&!r.stale?dtBtn('data-diag-task="'+esc(r.task)+'"',"打开任务 "+r.task,IC_DG_TASK,canRecheck?'':"primary")
          :dtBtn('data-diag-log="'+esc(r.ts)+'|'+esc(r.event)+'"',"在 ui.log 中查看",IC_DG_FILE,"primary"),
    r.task&&!r.stale?dtBtn('data-diag-log="'+esc(r.ts)+'|'+esc(r.event)+'"',"在 ui.log 中查看",IC_DG_FILE):"",
    r.stale==='recovered'?dtBtn('data-diag-log="'+esc(r.recovered_ts)+'|'+esc(r.recovered_by)+'"',"查看恢复那行",IC_DG_OK):'',
    r.stale==='quiet'&&r.task?dtBtn('data-diag-task="'+esc(r.task)+'"',"打开任务 "+r.task,IC_DG_TASK):'',
    dtBtn('data-diag-copy="raw"',"复制原始行",IC_DG_COPY,"ghost"),
  ]);
}
function diagTaskTitleSuffix(tid){
  const t=(DATA.tasks||[]).find(x=>x.id===tid);
  return t?' <span style="color:var(--text-2)">'+esc(t.title)+'</span>':"";
}
const DIAG_TASK_KIND_LABEL={launch:"launch_error",archive:"archive_error",worktree:"worktree_error",
  maintenance:"maintenance",delivery:"delivery"};
function diagDetailTask(r){
  const t=(DATA.tasks||[]).find(x=>x.id===r.tid)||{};
  const tool=r.tool||t.owner_tool||"";
  const kv=[["ts",esc(r.ts)],
            ["任务",'<button type="button" class="dg-tid" data-diag-task="'+esc(r.tid)+'">'+esc(r.tid)+
              '</button> '+esc(r.title)]];
  if(tool)kv.push(["工具",esc(toolLabel(tool))]);
  kv.push(["类型",'<code>'+esc(DIAG_TASK_KIND_LABEL[r.kind]||r.kind)+'</code>']);
  const body='<div class="dt-body">'+
    (r.message?'<div class="dt-prose">'+esc(r.message)+'</div>':"")+
    dtSection("字段",dtKv(kv))+
    // 完整启动日志：默认只露一屏、渐隐收口，「展开」看全。摘要一行看不出炸在哪，
    // 但整段日志几十行铺开又会把按钮挤出视野。
    (r.log?dtSection("启动日志",
      '<div class="dt-log"><div class="dt-raw">'+esc(r.log.trim())+'</div></div>'+
      '<button type="button" class="dt-log-more" data-diag-log-more>展开全部</button>'):"")+
    '</div>';
  return body+dtActs([
    dtBtn('data-diag-task="'+esc(r.tid)+'"',"打开任务详情",IC_DG_TASK,"primary"),
    (r.kind==="launch"&&tool)?dtBtn('data-diag-retry="'+esc(r.tid)+'|'+esc(tool)+'"',"重试 "+toolLabel(tool),IC_DG_PLAY):"",
    (r.log||r.message)?dtBtn('data-diag-copy="msg"',"复制启动日志",IC_DG_COPY,"ghost"):"",
  ]);
}
function diagDetailEnv(r){
  const affected=r.kind==="cli"?diagAffectedTasks(r.key):[];
  // 查过的位置沿用上下文块的等宽两列排版：左列写来源、右列写路径与命中与否，
  // 「装错地方」一眼能对照
  const probe=(r.searched||[]).map(x=>'<div class="ln'+(x.hit?" cur":" dim")+'">'+
    '<span class="no">'+esc(x.where==="PATH"?"PATH":"固定")+'</span>'+
    '<span class="tx">'+esc(x.path)+'　'+(x.hit?"✓":"✕")+'</span></div>').join("")
    ||'<div class="ln dim"><span class="no">—</span><span class="tx">本次没有记录探测位置</span></div>';
  const body='<div class="dt-body">'+
    '<div class="dt-prose">'+esc(r.label)+(r.version?' '+esc(r.version):'')+'：<code>'+esc(r.detail)+'</code></div>'+
    (r.impact||r.fix?'<div class="dt-prose">'+esc(r.impact||r.fix)+'</div>':'')+
    (r.note?'<div class="dt-prose">'+esc(r.note)+'</div>':'')+
    (r.function?dtSection("受影响功能",'<div class="dt-prose">'+esc(r.function)+'</div>'+(r.kind==="cli"?diagEnvImpact(affected):'')):"")+
    ((r.searched||[]).length?dtSection("查过的位置",'<div class="dt-ctx">'+probe+'</div>'):'')+
    (r.cmd?dtSection("修复",'<div class="dt-raw">'+esc(r.cmd)+'</div>'):"")+
    '</div>';
  return body+dtActs([
    r.cmd?dtBtn('data-diag-copy="cmd"',"复制安装命令",IC_DG_COPY,"primary"):"",
    dtBtn('data-diag-reprobe="'+esc(r.key)+'"',"重新探测",IC_DG_REFRESH,r.cmd?"":"primary"),
    (r.kind==="cli"&&affected.length)?dtBtn('data-diag-filter-tool="'+esc(r.key)+'"',"查看受影响任务",IC_DG_FILTER,"ghost"):"",
  ]);
}
// 受影响任务可能有几十张，全列出来会把「查过的位置」和「修复命令」挤出屏幕——
// 那两块才是这一页真正要回答的「怎么修」。所以先给一行汇总，再列头几张。
const DIAG_IMPACT_MAX=6;
function diagEnvImpact(list){
  if(!list.length)return '<div class="dt-probe miss">当前没有任务指定这个工具</div>';
  // 一状态一行；卡片可能有几十张，只列前几张的 id，其余用「等 N 张」收口——
  // 全列出来会把「查过的位置」和「修复命令」挤出视野，那两块才回答「怎么修」
  const rows=[];
  for(const [status,label] of [["doing","进行中"],["backlog","待办"]]){
    const group=list.filter(t=>t.status===status);
    if(!group.length)continue;
    const shown=group.slice(0,DIAG_IMPACT_MAX);
    const rest=group.length-shown.length;
    rows.push([label,group.length+" 张："+shown.map(t=>
      '<button type="button" class="dg-tid" data-diag-task="'+esc(t.id)+'">'+esc(t.id)+'</button> '+esc(t.title)
      ).join("　")+(rest?"　… 还有 "+rest+" 张":"")]);
  }
  return dtKv(rows);
}
function toolLabel(key){return TOOL_LBL[key]||key;}

async function diagLoadContext(r){
  const box=document.getElementById("dt-ctx");
  if(!box)return;
  let d=null;
  try{d=await api("/api/logfile/locate?ts="+encodeURIComponent(r.ts)+"&event="+encodeURIComponent(r.event));}
  catch(e){d=null;}
  if(!document.getElementById("dt-ctx"))return;
  if(!d||d.error||!d.lines){
    box.innerHTML='<div class="dg-loading">这条记录已随日志轮转清理，或读取上下文失败</div>';
    return;
  }
  box.innerHTML=d.lines.map(l=>'<div class="ln'+(l.n===d.current?" cur":"")+'">'+
    '<span class="no">'+l.n+'</span><span class="tx">'+diagColorLogLine(l.text)+'</span></div>').join("");
}

async function openDiag(days){
  if(days)DIAG_DAYS=days;
  const overlay=document.getElementById("diagOverlay"),el=document.getElementById("diag");
  overlay.classList.add("show");
  document.getElementById("diagBtn").setAttribute("aria-expanded","true");
  if(!el.querySelector(".dg-page"))
    el.innerHTML='<div class="dg-page list"></div>';
  DIAG_DATA=null;DIAG_CUR=null;renderDiagList();
  try{DIAG_DATA=await api("/api/diagnostics?days="+DIAG_DAYS);}
  catch(e){
    el.querySelector(".dg-page.list").innerHTML=
      '<div class="dg-head"><h2>系统诊断</h2></div><div class="dg-loading">读取诊断数据失败，看板服务可能已失联。</div>';
    return;
  }
  DATA.diagnostics=DIAG_DATA.counts;syncDiagBadge();
  DIAG_ROWS.system=diagMergeSystem(DIAG_DATA.system);
  DIAG_ROWS.tasks=(DIAG_DATA.tasks||[]).slice();
  renderDiagList();
}
function closeDiag(){
  DIAG_FOLD_OPEN=false;
  document.getElementById("diagOverlay").classList.remove("show");
  document.getElementById("diagBtn").setAttribute("aria-expanded","false");
}

// 面板 z-index 高于任务详情，Esc 也应该先关它；capture 阶段拦下，避免同一下
// 把底下的详情一起关掉。详情层先回列表层，列表层才关面板。
document.addEventListener("keydown",ev=>{
  if(ev.key!=="Escape")return;
  if(!document.getElementById("diagOverlay").classList.contains("show"))return;
  ev.preventDefault();ev.stopPropagation();
  closeDiag();
},true);
document.getElementById("diagOverlay").addEventListener("keydown",ev=>{
  if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){
    if(ev.target.closest('input,textarea,select,.dt-acts,.dt-body'))return;
    const rows=[...document.querySelectorAll('#diag .dg-row[role="button"],#diag .dg-envchip[data-diag-open],#diag [data-diag-fold]')].filter(r=>r.offsetParent);
    if(!rows.length)return;
    const index=rows.indexOf(ev.target),step=ev.key==="ArrowDown"?1:-1;
    ev.preventDefault();rows[index<0?(step>0?0:rows.length-1):(index+step+rows.length)%rows.length].focus();return;
  }
  if(ev.key!=="Enter"&&ev.key!==" ")return;
  const row=ev.target.closest('.dg-row[role="button"]');
  if(!row||ev.target!==row)return;
  ev.preventDefault();row.click();
});
document.getElementById("diagOverlay").addEventListener("click",async ev=>{
  if(ev.target.id==="diagOverlay"){closeDiag();return;}
  const t=ev.target;
  if(t.closest("[data-diag-close]")){closeDiag();return;}
  if(t.closest("[data-diag-fold]")){diagSetFold(!DIAG_FOLD_OPEN);return;}
  const days=t.closest("[data-diag-days]");
  if(days){openDiag(Number(days.getAttribute("data-diag-days")));return;}
  if(t.closest("[data-diag-seen]")){
    diagSetSeen((DIAG_DATA&&DIAG_DATA.counts&&DIAG_DATA.counts.latest)||"");
    syncDiagBadge();renderDiagList();return;
  }
  const reprobe=t.closest("[data-diag-reprobe]");
  if(reprobe){
    if(DIAG_ENV_BUSY)return;
    const key=reprobe.getAttribute("data-diag-reprobe")||"";
    const before=diagEnvItems().find(x=>x.key===key);
    DIAG_ENV_BUSY=true;renderDiagEnv();
    try{
      const fresh=await api("/api/diagnostics?days="+DIAG_DAYS);
      DIAG_DATA.env=fresh.env;DIAG_DATA.counts=fresh.counts;
      DATA.diagnostics=fresh.counts;syncDiagBadge();
    }catch(e){
      DIAG_ENV_BUSY=false;renderDiagEnv();toast("⚠ 环境探测失败，请重试");return;
    }
    DIAG_ENV_BUSY=false;if(DIAG_CUR?.kind==='env')DIAG_CUR=null;renderDiagEnv();
    const now=diagEnvItems().find(x=>x.key===key);
    if(before&&now&&before.state!=="ok"&&now.state==="ok"){toast("✓ "+now.label+" 已就绪");return;}
    if(now&&(now.state==="err"||now.state==="warn")){toast("⚠ "+now.label+" 仍有问题待确认");return;}
    const bad=(DIAG_DATA.env||[]).filter(x=>x.state!=="ok");
    toast(bad.length?("⚠ 仍有 "+bad.length+" 类环境需要处理"):"✓ 全部就绪");
    return;
  }
  const recheck=t.closest('[data-diag-recheck]');
  if(recheck){
    if(recheck.disabled)return;
    const id=recheck.getAttribute('data-diag-recheck'),event=recheck.getAttribute('data-diag-event');
    const original=recheck.innerHTML,feedback=recheck.closest('.dg-row').querySelector('[data-diag-recheck-result]');
    recheck.disabled=true;recheck.textContent='正在核验…';
    feedback.hidden=false;feedback.textContent='正在查询对应会话，核验成功后将移入已恢复。';
    try{
      const result=await api('/api/diagnostics/recheck',{id,event});
      if(!recheck.isConnected)return;
      if(!result.ok){feedback.textContent=result.msg||'核验未通过，原告警保留';return;}
      if(!document.getElementById('diagOverlay').classList.contains('show'))return;
      await openDiag(DIAG_DAYS);
      const i=DIAG_ROWS.system.findIndex(r=>r.task===id&&r.event===event&&r.stale==='recovered');
      if(i>=0)toggleDiagExpand('system:'+i);
      toast('✓ '+result.msg);
    }catch(e){
      feedback.textContent='核验请求失败，原告警保留，请稍后重试。';
    }finally{recheck.disabled=false;recheck.innerHTML=original;}
    return;
  }
  const logBtn=t.closest("[data-diag-log]");
  if(logBtn){
    const cur=DIAG_CUR&&document.querySelector("#diag .dg-row.open")?DIAG_CUR:null;
    DIAG_LOG_FROM=cur?{kind:cur.kind,ident:diagItemIdent(cur.kind,diagDetailItem(cur.kind,cur.i))}:null;
    const v=logBtn.getAttribute("data-diag-log");
    if(v.indexOf("|")>0){
      const [ts,event]=v.split("|");
      let hit=null;
      try{hit=await api("/api/logfile/locate?ts="+encodeURIComponent(ts)+"&event="+encodeURIComponent(event));}
      catch(e){hit=null;}
      closeDiag();
      openLogView("/log/"+((hit&&hit.name)||"ui.log")+(hit&&hit.current?"#L"+hit.current:""),true);
    }else{closeDiag();openLogView("/log/"+v,true);}
    return;
  }
  const retry=t.closest("[data-diag-retry]");
  if(retry){
    const [tid,tool]=retry.getAttribute("data-diag-retry").split("|");
    closeDiag();await launchAgent(tid,"execute",tool);return;
  }
  const filterTool=t.closest("[data-diag-filter-tool]");
  if(filterTool){
    closeDiag();
    for(const f of Object.values(FILTERS))f.set(defaultFilterValue(f));
    setSearch("",true);
    diagToolSel=filterTool.getAttribute("data-diag-filter-tool");optionalOn.add("diagTool");
    renderPills();render();toast("已筛选该工具的待办与进行中任务","info");
    return;
  }
  const logMore=t.closest("[data-diag-log-more]");
  if(logMore){
    const box=logMore.previousElementSibling;
    const all=box.classList.toggle("all");
    logMore.textContent=all?"收起":"展开全部";
    return;
  }
  const copy=t.closest("[data-diag-copy]");
  if(copy){
    const what=copy.getAttribute("data-diag-copy"),it=DIAG_CUR&&diagDetailItem(DIAG_CUR.kind,DIAG_CUR.i);
    if(!it)return;
    const text=what==="raw"?(it.items||[it]).map(x=>x.raw).join("\n")
      :what==="cmd"?it.cmd:((it.log||"").trim()||it.message||"");
    if(text)navigator.clipboard.writeText(text).then(()=>toast("✓ 已复制"),()=>toast("⚠ 复制失败"));
    return;
  }
  const jump=t.closest("[data-diag-task]");
  if(jump){
    ev.stopPropagation();
    const tid=jump.getAttribute("data-diag-task");
    // 日志会比任务卡保留更久；先读取详情，失败时保留当前事件与滚动位置。
    // 不能用 DATA.tasks 判断存在性：已归档任务可能不在当前看板快照里。
    let detail;
    try{detail=await api("/api/task?id="+encodeURIComponent(tid));}
    catch(e){toast("⚠ 读取任务 "+tid+" 失败，请重试");return;}
    if(!detail||detail.error){
      toast(detail?.error==="not found"
        ?"⚠ 任务 "+tid+" 已不存在，日志记录仍保留"
        :"⚠ 读取任务 "+tid+" 失败，请重试");
      return;
    }
    DIAG_RETURN=true;
    // 打开任务详情也走和日志阅读器同一套来路恢复：关掉详情回到面板时，
    // 刚才展开的那条还是展开的
    const cur=DIAG_CUR&&document.querySelector("#diag .dg-row.open")?DIAG_CUR:null;
    DIAG_LOG_FROM=cur?{kind:cur.kind,ident:diagItemIdent(cur.kind,diagDetailItem(cur.kind,cur.i))}:null;
    closeDiag();
    await openDetail(tid,{data:detail});
    return;
  }
  const row=t.closest("[data-diag-open]");
  if(row)toggleDiagExpand(row.getAttribute("data-diag-open"));
});

// ── 日志阅读器（复用 #docOverlay 全屏，src 形如 /log/ui.log#L123） ──────
// 只读 ui.log 系列，文件名由后端白名单决定；打开是回溯，不做实时 tail。
const LOG_STATE={name:"",files:[],from:1,total:0,size:0,lines:[],cur:0,
  filter:"all",search:"",wrap:true,fromDiag:false};
const LOG_PAGE=4000;

function logSeverityOf(text){
  const m=/^\[[^\]]+\] \[pid \d+\] ([a-z0-9-]+)/.exec(text||"");
  if(!m)return "";
  if(/-(fail|error)$/.test(m[1]))return "e";
  if(/-(refused|timeout)$/.test(m[1]))return "w";
  return "";
}
function logFmtSize(n){
  return n>=1048576?(n/1048576).toFixed(1)+" MB":Math.round(n/1024)+" KB";
}
function logMatches(text){
  if(!LOG_STATE.search)return true;
  return text.toLowerCase().includes(LOG_STATE.search.toLowerCase());
}
function logVisible(l){
  if(LOG_STATE.filter!=="all"&&logSeverityOf(l.text)!==LOG_STATE.filter)return false;
  return logMatches(l.text);
}
function logHighlight(html,text){
  if(!LOG_STATE.search)return html;
  // 只在已着色的 HTML 之外做标记不现实，改为在纯文本上标记后重新转义
  const q=LOG_STATE.search;
  const at=text.toLowerCase().indexOf(q.toLowerCase());
  if(at<0)return html;
  return esc(text.slice(0,at))+"<mark>"+esc(text.slice(at,at+q.length))+"</mark>"+esc(text.slice(at+q.length));
}

function renderLogView(){
  const root=document.getElementById("docOverlay"),body=root.querySelector(".doc-content");
  const s=LOG_STATE;
  const files=s.files.map(f=>'<button type="button" class="rd-file'+(f.name===s.name?" on":"")+
    '" data-log-file="'+esc(f.name)+'">'+IC_DG_FILE+esc(f.name)+
    '<span class="sz">'+logFmtSize(f.size)+'</span></button>').join("");
  const me=s.files.find(f=>f.name===s.name)||{err:0,warn:0,lines:0};
  const flt=[["all","a","全部",me.lines||0],["e","e","只看错误",me.err||0],["w","w","只看警告",me.warn||0]]
    .map(([k,c,label,n])=>'<button type="button" class="rd-flt'+(s.filter===k?" on":"")+
      '" data-log-filter="'+k+'"><i class="'+c+'"></i>'+label+'<span class="n">'+n+'</span></button>').join("");
  // 连续被过滤掉的行折叠成一条占位，点开就地展开该段
  const rows=[];
  let hidden=0,hiddenFrom=0;
  const flush=()=>{
    if(!hidden)return;
    rows.push('<button type="button" class="rd-fold" data-log-unfold="'+hiddenFrom+'">… '+hidden+' 行 …</button>');
    hidden=0;
  };
  for(const l of s.lines){
    if(!logVisible(l)){
      if(!hidden)hiddenFrom=l.n;
      hidden++;
      continue;
    }
    flush();
    const sev=logSeverityOf(l.text);
    rows.push('<div class="ln'+(l.n===s.cur?" cur":"")+(sev==="e"?" e":"")+'" id="rdL'+l.n+'">'+
      '<span class="no">'+l.n+'</span><span class="tx">'+
      (s.search?logHighlight("",l.text):diagColorLogLine(l.text))+'</span></div>');
  }
  flush();
  const more=[];
  if(s.from>1)more.unshift('<button type="button" class="rd-fold" data-log-more="up">↑ 加载更早的 '+
    Math.min(LOG_PAGE,s.from-1)+' 行</button>');
  const end=s.from+s.lines.length-1;
  if(end<s.total)more.push('<button type="button" class="rd-fold" data-log-more="down">↓ 加载更晚的 '+
    Math.min(LOG_PAGE,s.total-end)+' 行</button>');
  const partial=(s.from>1)||(s.from+s.lines.length-1<s.total);
  const note=(s.filter!=="all"&&partial)
    ?'<div class="rd-note">左侧计数是整个文件的口径；当前只加载了第 '+s.from+'–'+
      (s.from+s.lines.length-1)+' 行，更早的用上方「加载更早」按钮取。</div>':"";
  body.innerHTML='<div class="rd-wrap">'+
    '<div class="rd-bar">'+
      '<button type="button" class="dt-back" data-log-back>'+IC_DG_BACK+
        (s.fromDiag?'返回诊断':'返回看板')+'</button>'+
      '<span class="rd-path">'+esc(s.path||"")+' · '+logFmtSize(s.size)+' · '+s.total+' 行</span>'+
      '<label class="search">'+IC_DG_SEARCH+
        '<input id="rdSearch" type="search" placeholder="搜索事件名 / 任务 id / 文本" value="'+esc(s.search)+'">'+
        '<span class="hits"></span></label>'+
      '<button type="button" class="ib'+(s.wrap?" on":"")+'" data-log-wrap title="自动换行">'+IC_DG_WRAP+'</button>'+
      '<button type="button" class="ib" data-log-copy title="复制路径">'+IC_DG_COPY+'</button>'+
    '</div>'+
    note+
    '<div class="rd-main"><aside class="rd-side">'+
      '<div class="lb">日志文件</div>'+files+
      '<div class="lb lb2">过滤</div>'+flt+
    '</aside>'+
    '<div class="rd-code'+(s.wrap?" wrap":"")+'" id="rdCode">'+
      (more.length&&s.from>1?more[0]:"")+
      (rows.join("")||'<div class="dg-loading">没有匹配的行</div>')+
      (end<s.total?more[more.length-1]:"")+
    '</div></div>'+
    '<button type="button" class="rd-jump" data-log-end>'+IC_DG_DOWN+'跳到末尾</button>'+
    '</div>';
  const hits=body.querySelectorAll(".rd-code mark").length;
  const hitBox=body.querySelector(".search .hits");
  if(hitBox)hitBox.textContent=s.search?(hits+" 处"):"";
  root.querySelector(".doc-title-name").textContent=s.name||"日志";
}

async function logLoad(name,fromLine){
  const s=LOG_STATE;
  let d=null;
  try{d=await api("/api/logfile?name="+encodeURIComponent(name)+
    "&from="+Math.max(1,fromLine)+"&lines="+LOG_PAGE);}
  catch(e){d=null;}
  if(!d||d.error)return false;
  s.name=d.name;s.from=d.from;s.total=d.total;s.size=d.size;s.lines=d.lines;
  s.path="~/.pins/.logs/"+d.name;
  return true;
}

// 从阅读器回诊断：进来时在哪一层就回哪一层。日志是从详情页点进去的，
// 直接落回列表页会让人「刚才看的那条又要重新找」。
async function backToDiag(){
  const from=DIAG_LOG_FROM;
  DIAG_LOG_FROM=null;
  await openDiag();
  if(!from)return;
  const i=diagIndexOfIdent(from.kind,from.ident);
  if(i>=0)toggleDiagExpand(from.kind+":"+i,{keepOpen:true});
}

async function openLogView(src,fromDiag){
  const root=document.getElementById("docOverlay"),body=root.querySelector(".doc-content");
  const [pathPart,hash]=src.split("#");
  const name=decodeURIComponent(pathPart.replace(/^\/log\//,""))||"ui.log";
  const line=hash&&/^L\d+$/.test(hash)?Number(hash.slice(1)):0;
  root.classList.add("show","logview");
  body.classList.remove("d-md","d-csv");
  body.innerHTML='<div class="doc-loading">正在读取日志…</div>';
  renderDocumentBreadcrumb(root,"/");
  root.querySelector(".doc-export").disabled=true;
  root.querySelector(".doc-reveal-current").disabled=true;
  const raw=root.querySelector(".doc-raw");if(raw)raw.href="#";
  Object.assign(LOG_STATE,{filter:"all",search:"",cur:line,fromDiag:!!fromDiag});
  try{LOG_STATE.files=(await api("/api/logfile")).files||[];}catch(e){LOG_STATE.files=[];}
  // 定位行前留一屏上下文；没有定位就落在文件末尾——回溯最常看的是最近发生的事
  const known=LOG_STATE.files.find(f=>f.name===name);
  const start=line?Math.max(1,line-300)
    :(known?Math.max(1,(known.lines||1)-LOG_PAGE+1):1);
  const ok=await logLoad(name,start);
  if(!ok){body.innerHTML='<div class="doc-error">读取日志失败：'+esc(name)+'</div>';return;}
  renderLogView();
  document.title=name+" · Pins";
  if(line){
    const el=document.getElementById("rdL"+line);
    if(el)el.scrollIntoView({block:"center"});
    else body.querySelector(".rd-code").insertAdjacentHTML("afterbegin",
      '<div class="rd-note">这条记录已随日志轮转清理，下面是 '+esc(name)+' 的内容</div>');
  }else{
    const code=document.getElementById("rdCode");
    if(code)code.scrollTop=code.scrollHeight;
  }
}
function closeLogView(){
  const root=document.getElementById("docOverlay");
  root.classList.remove("show","logview");
  document.title="Pins 看板";
}

document.getElementById("docOverlay").addEventListener("click",async ev=>{
  if(!document.getElementById("docOverlay").classList.contains("logview"))return;
  const t=ev.target;
  if(t.closest("[data-log-back]")){
    closeLogView();
    if(LOG_STATE.fromDiag)await backToDiag();else location.href="/";
    return;
  }
  const file=t.closest("[data-log-file]");
  if(file){
    LOG_STATE.cur=0;
    const name=file.getAttribute("data-log-file");
    const known=LOG_STATE.files.find(f=>f.name===name);
    await logLoad(name,known?Math.max(1,(known.lines||1)-LOG_PAGE+1):1);
    renderLogView();
    const code=document.getElementById("rdCode");if(code)code.scrollTop=code.scrollHeight;
    return;
  }
  const flt=t.closest("[data-log-filter]");
  if(flt){LOG_STATE.filter=flt.getAttribute("data-log-filter");renderLogView();return;}
  if(t.closest("[data-log-wrap]")){LOG_STATE.wrap=!LOG_STATE.wrap;renderLogView();return;}
  if(t.closest("[data-log-copy]")){
    navigator.clipboard.writeText(LOG_STATE.path||"").then(()=>toast("✓ 已复制路径"),()=>toast("⚠ 复制失败"));
    return;
  }
  if(t.closest("[data-log-end]")){
    const s=LOG_STATE,end=s.from+s.lines.length-1;
    if(end<s.total){await logLoad(s.name,Math.max(1,s.total-LOG_PAGE+1));renderLogView();}
    const code=document.getElementById("rdCode");if(code)code.scrollTop=code.scrollHeight;
    return;
  }
  const unfold=t.closest("[data-log-unfold]");
  if(unfold){LOG_STATE.filter="all";LOG_STATE.search="";renderLogView();
    const el=document.getElementById("rdL"+unfold.getAttribute("data-log-unfold"));
    if(el)el.scrollIntoView({block:"center"});
    return;}
  const more=t.closest("[data-log-more]");
  if(more){
    const s=LOG_STATE,up=more.getAttribute("data-log-more")==="up";
    const anchor=up?s.from:(s.from+s.lines.length-1);
    await logLoad(s.name,up?Math.max(1,s.from-LOG_PAGE):s.from+s.lines.length);
    renderLogView();
    const el=document.getElementById("rdL"+anchor);
    if(el)el.scrollIntoView({block:up?"start":"end"});
    return;
  }
});
document.getElementById("docOverlay").addEventListener("input",ev=>{
  if(ev.target.id!=="rdSearch")return;
  LOG_STATE.search=ev.target.value;
  const at=ev.target.selectionStart;
  renderLogView();
  const box=document.getElementById("rdSearch");
  if(box){box.focus();box.setSelectionRange(at,at);}
});
window.addEventListener("keydown",ev=>{
  const root=document.getElementById("docOverlay");
  if(!root.classList.contains("logview"))return;
  if((ev.metaKey||ev.ctrlKey)&&ev.key==="f"){
    ev.preventDefault();const box=document.getElementById("rdSearch");if(box)box.focus();return;
  }
  if(ev.key==="Escape"){
    ev.preventDefault();
    if(LOG_STATE.fromDiag){closeLogView();backToDiag();}
    else{closeLogView();location.href="/";}
  }
});

function render(){
  syncDiagBadge();
  const board=document.getElementById("board");
  const solo=statusSel!=="__all";
  const colDefs=solo?DATA.cols.filter(([s])=>s===statusSel):DATA.cols;
  // 先把每列的可见卡片和折叠态算出来，再决定"整块重建"还是"只补差异"。
  const plan=colDefs.map(([status,label])=>{
    const items=DATA.tasks.filter(t=>cardColumnStatus(t)===status&&visible(t));
    const folded=!solo&&FOLDABLE.has(status)&&colFolded[status]===true;
    return {status,label,items,folded};
  });
  pruneCardCache();
  if(renderIncremental(plan,solo)){syncTaskDraftAfterRender();queuePendingPasteFx();return;}
  // 列结构真的变了（筛选/折叠/空列切换）才整块重建。
  // 重建前记住各列滚动位置：拖走/状态变更后下方卡片衔接上来，而不是列表回顶；
  // 内容变短时浏览器对 scrollTop 赋值自动收到最大值 = 最后一张卡托底
  const keepScroll={};
  board.querySelectorAll(".col-body").forEach(b=>{if(b.scrollTop)keepScroll[b.dataset.status]=b.scrollTop;});
  const draftFocus=detachTaskDraftForBoardRebuild();
  board.innerHTML="";BOARD_COLS.clear();BOARD_SHAPE="";
  for(const {status,label,items,folded} of plan){
    // 灵感和归档共用折叠竖条，固定槽位让相邻列保持原位。
    let mount=board;
    if(!solo&&FOLDABLE.has(status)){
      mount=document.createElement("div");
      mount.className="edge-slot"+(folded?"":" open");
      board.appendChild(mount);
    }
    if(folded){
      const fc=document.createElement("div");
      fc.className="col folded s-"+status+(items.length?"":" f-empty");
      fc.dataset.status=status;
      fc.title="展开「"+label+"」";
      fc.innerHTML=`<span class="fold-chev">${IC_DCHEV}</span><span class="flabel">${esc(label)}</span><span class="fcnt">${items.length}</span>`;
      if(status==="idea"){
        fc.tabIndex=0;
        fc.setAttribute("role","button");
        fc.insertAdjacentHTML("beforeend",`<button class="rail-add" type="button" title="记一条灵感">${IC_PLUS}</button>`);
        const expand=quick=>{
          if(quick&&searchQ)setSearch("");
          setFolded("idea",false);
          if(quick){const body=document.querySelector('.col-body[data-status="idea"]');if(body)showIdeaQuickForm(body);}
        };
        fc.onclick=()=>expand(false);
        fc.onkeydown=e=>{if(e.target===fc&&(e.key==="Enter"||e.key===" ")){e.preventDefault();expand(false);}};
        fc.querySelector(".rail-add").onclick=e=>{e.stopPropagation();expand(true);};
        const create=async(text,files)=>{
          if(await createIdeaFromDrop(text,files,fc,true)){toast("✓ 已记下");flashFoldedIdea();}
        };
        fc.addEventListener("dragover",e=>{
          if(document.querySelector(".dragging"))return;
          const types=e.dataTransfer?[...e.dataTransfer.types]:[];
          if(!types.includes("Files")&&!types.includes("text/plain"))return;
          e.preventDefault();e.dataTransfer.dropEffect="copy";fc.classList.add("drop");
        });
        fc.addEventListener("dragleave",e=>{if(!fc.contains(e.relatedTarget))fc.classList.remove("drop");});
        fc.addEventListener("drop",e=>{
          if(document.querySelector(".dragging"))return;
          e.preventDefault();fc.classList.remove("drop");
          const dt=e.dataTransfer;if(!dt)return;
          const files=[...(dt.files||[])],text=(dt.getData("text/plain")||"").trim();
          if(!files.length&&!text){copyTip(fc,"仅支持文档、图片或文本");return;}
          create(text,files);
        });
      }else{
        fc.onclick=()=>setFolded(status,false);
        // 折叠归档也要能直接接卡片：没有这组监听时浏览器不会 preventDefault，
        // 拖到折叠条上落点直接被拒绝，看起来像"拖不进去"。
        fc.addEventListener("dragover",e=>{
          if(!dropAllowed(fc))return;
          e.preventDefault();fc.classList.add("drop");
        });
        fc.addEventListener("dragleave",e=>{if(!fc.contains(e.relatedTarget))fc.classList.remove("drop");});
        fc.addEventListener("drop",async e=>{
          e.preventDefault();fc.classList.remove("drop");
          const drag=document.querySelector(".dragging");if(!drag||!dropAllowed(fc))return;
          const id=drag.dataset.id,st=fc.dataset.status;
          const r=await moveTask(id,st);
          if(!r.ok&&r.msg)toast("⚠ "+r.msg);
          else if(r.ok&&r.msg&&String(r.msg).startsWith("⚠"))toast(r.msg);
          load();
        });
      }
      mount.appendChild(fc);BOARD_COLS.set(status,{folded:true,mount,el:fc});continue;
    }
    const col=document.createElement("div");col.className="col s-"+status+(solo?" solo":"");
    const canAdd=status==="idea"||status==="backlog";
    const canFold=!solo&&FOLDABLE.has(status);
    col.innerHTML=`<div class="col-head"><span class="chd">${STATUS_ICON[status]||""}<span>${esc(label)}</span>${items.length?`<span class="cnt">${items.length}</span>`:""}</span>`+
      `<span class="chd-r">${canFold?`<button class="fold-btn" title="折叠「${esc(label)}」">${IC_DCHEV}</button>`:""}${canAdd?`<button class="add-card" title="新增${esc(label)}任务">${IC_PLUS}</button>`:""}</span></div>`;
    if(canFold)col.querySelector(".fold-btn").onclick=()=>setFolded(status,true);
    const body=document.createElement("div");body.className="col-body";body.dataset.status=status;
    // 灵感是生命周期最上游，任何卡片都拖不进来，不给「拖到这里」提示
    if(items.length===0){
      const e=document.createElement("div");e.className="empty";
      if(!searchQ&&status==="idea"){
        e.classList.add("rich-empty");
        e.innerHTML='<div class="em-idle">'+IC_EMPTY_CLIP+
          '<div class="em-main">还没有灵感</div>'+
          '<div class="em-sub">点 <kbd>＋</kbd> 记一条，或直接 <kbd>⌘V</kbd> 粘贴</div></div>'+
          '<div class="em-drop">'+IC_DROP_IN+
          '<div class="em-main">松手放入这里</div>'+
          '<div class="em-sub">将直接记为一条灵感</div></div>';
      }else if(!searchQ&&status==="backlog"){
        e.classList.add("rich-empty");
        e.innerHTML='<div class="em-idle">'+IC_DROP_IN+
          '<div class="em-main">拖入卡片，安排待办</div>'+
          '<div class="em-sub"><kbd>⌘V</kbd> 粘贴 · <kbd>＋</kbd> 新建</div></div>';
      }else if(!searchQ&&status==="doing"){
        e.classList.add("rich-empty");
        e.innerHTML='<div class="em-idle">'+IC_DROP_IN+
          '<div class="em-main">拖入卡片，开始推进</div></div>';
      }else e.textContent=searchQ?"无匹配":"拖到这里";
      body.appendChild(e);
    }
    // DATA.tasks 已是权威排序；直接按原序渲染。过去这里把同列子任务强制插到
    // 父任务后面，会让今天更新的子任务落到上周父任务的位置，破坏整列排序。
    for(const t of items){
      body.appendChild(cardFor(t));
    }
    body.addEventListener("dragover",e=>{
      if(!dropAllowed(body))return; // 不 preventDefault：浏览器显示禁止落点
      e.preventDefault();
      // 显式声明 move：松手才会被浏览器判为成功投放，不播放拖影飞回原处的取消动画
      if(e.dataTransfer)e.dataTransfer.dropEffect="move";
      const drag=document.querySelector(".dragging");
      if(!(status==="idea"&&drag&&drag.dataset.status==="idea"))body.classList.add("drop");
      else{
        // dragover 在指针静止时也会持续触发。这里只做读：算出落点后与现状比对，
        // 落点没变就不碰 DOM。早先每次都先删插入线、清合并高亮再重建，每个事件
        // 触发 3~4 次整板样式重算（约 10ms），原生拖拽事件因此积压：指针早已移到
        // 待办列，页面还在消化灵感列的旧事件，松手时浏览器拿到的仍是空隙处的
        // 「不可放置」结论，卡片回弹、灵感列残留高亮。
        const oldMerge=body.querySelector(".idea-merge-target"),oldMark=body.querySelector(".idea-insert");
        // 合并允许跨置顶分组（目标保留自己的置顶状态），所以先于同组排序判定
        const merge=ideaMergeTargetAt(body,e);
        if(merge){
          if(oldMark)oldMark.remove();
          if(oldMerge!==merge){if(oldMerge)oldMerge.classList.remove("idea-merge-target");merge.classList.add("idea-merge-target");}
          return;
        }
        if(oldMerge)oldMerge.classList.remove("idea-merge-target");
        const pin=drag.dataset.pinned||"0",candidates=[...body.querySelectorAll(`.idea-card[data-pinned="${pin}"]:not(.dragging)`)];
        const foreign=[...body.querySelectorAll(`.idea-card:not([data-pinned="${pin}"]):not(.dragging)`)];
        // 插入线留在原处时会把其后的卡片推下「线高 + 间距」。按没有插入线的几何判定，
        // 否则指针贴着卡片边缘时判定会随插入线进出来回翻转，松手恰好落在没线的那一拍。
        const shift=oldMark?oldMark.offsetHeight+(parseFloat(getComputedStyle(body).rowGap)||0):0;
        const box=c=>{const r=c.getBoundingClientRect(),d=shift&&(oldMark.compareDocumentPosition(c)&Node.DOCUMENT_POSITION_FOLLOWING)?shift:0;return{top:r.top-d,bottom:r.bottom-d,mid:r.top-d+r.height/2};};
        const outsideGroup=candidates.length
          ?(pin==="0"&&e.clientY<box(candidates[0]).top)||
           (pin==="1"&&e.clientY>box(candidates[candidates.length-1]).bottom)
          :foreign.length&&((pin==="0"&&e.clientY<box(foreign[foreign.length-1]).bottom)||
                            (pin==="1"&&e.clientY>box(foreign[0]).top));
        // 同列排序不给整列 .drop 虚线框：插入线和合并高亮已经说明落点，整列框只会让人
        // 以为要「放进另一个区域」。跨列投放才需要整列框。
        if(outsideGroup){if(oldMark)oldMark.remove();return;}
        const before=candidates.find(c=>e.clientY<box(c).mid)||
          (pin==="1"&&body.querySelector('.idea-card[data-pinned="0"]'))||null;
        // 落点就是源卡自己的位置（指针还停在源卡上、只挪了一点点）：不画插入线，
        // 松手即原地不动。否则源卡是分组最后一张时插入线会跑到列底，松手还会把
        // 源卡自己当成 after 参照发给服务端，被判成跨分组排序。
        let next=drag.nextElementSibling;while(next&&next.classList.contains("idea-insert"))next=next.nextElementSibling;
        if(next===before){if(oldMark)oldMark.remove();return;}
        if(oldMark&&oldMark.nextElementSibling===before)return;
        const mark=oldMark||document.createElement("div");mark.className="idea-insert";
        body.insertBefore(mark,before);
      }
      // 不在 dragover 阶段搬动真实 DOM。否则卡片一进入目标列就会看起来已经生效，
      // 而且拖回原列时原列因同状态不可 drop，无法把节点放回去。源卡留在原位、
      // 目标列只显示投放态，状态变更严格等到 drop（鼠标释放）后再提交。
    });
    body.addEventListener("dragleave",e=>{if(!body.contains(e.relatedTarget)){body.classList.remove("drop");body.querySelectorAll(".idea-insert").forEach(x=>x.remove());clearIdeaMergeTarget();}});
    body.addEventListener("drop",async e=>{e.preventDefault();body.classList.remove("drop");
      const drag=document.querySelector(".dragging");if(!drag||!dropAllowed(body))return;
      // 起点取松手瞬间拖影的位置，而不是源卡在原列的空槽：卡片从手里落进目标列，
      // 不是从原列横飞过来。
      const id=drag.dataset.id,status=body.dataset.status,origin=drag.getBoundingClientRect();
      const dropRect=CARD_DRAG_GRAB?{left:e.clientX-CARD_DRAG_GRAB.dx,top:e.clientY-CARD_DRAG_GRAB.dy}:origin;
      if(drag.dataset.status==="idea"&&status==="idea"){
        const merge=body.querySelector(".idea-merge-target");
        if(merge){const to=merge.dataset.id;clearIdeaMergeTarget();
          // 合并和卡片直接粘贴是同一类动作：往目标卡追加内容、目标随之冒泡到区域顶部。
          // 复用同一套四拍效果（先点亮目标 → 重排后 FLIP 归位 → 光圈停留 → 淡出），
          // 成功因此不再另发底部 toast，避免同一次操作出现两处空间不连续的回执。
          const snippet=(drag.querySelector(".idea-text")||{}).textContent||"";
          prepareCardPasteFx(to,[],snippet,merge);
          const r=await api("/api/idea-merge",{id,target:to});
          if(!r.ok&&!failCardPasteFx(to,r.msg||"合并失败",merge))toast("⚠ "+r.msg);
          if(r.ok)completeCardPasteFx(to);
          load();return;}
        const mark=body.querySelector(".idea-insert");let before="",after="";
        if(!mark)return;
        // 参照卡跳过源卡自己：服务端的分组列表不含源卡，拿它当参照会被判成跨分组
        const peer=n=>n.classList.contains("idea-card")&&n!==drag&&n.dataset.pinned===drag.dataset.pinned;
        if(mark){let n=mark.nextElementSibling;while(n&&!peer(n))n=n.nextElementSibling;if(n)before=n.dataset.id;
          let p=mark.previousElementSibling;while(p&&!peer(p))p=p.previousElementSibling;if(p)after=p.dataset.id;mark.remove();}
        const r=await api("/api/idea-order",{id,before,after});if(!r.ok)toast("⚠ "+r.msg);load();return;
      }
      if(drag.dataset.status==="idea"&&status==="backlog"){
        const t=(DATA.tasks||[]).find(x=>x.id===id);if(t)openIdeaPromotion(t);return;
      }
      // 松手即乐观落到目标列：否则 /api/move（及随后的启动请求）往返期间卡片先在原列
      // 露面（dragend 还会冲刷拖拽中延后的旧数据），然后才跳到目标列。
      CARD_MOVE_IN_FLIGHT++;
      try{
      if(status==="doing")await detectTools();
      optimisticMoveCard(id,status);
      const cardAnimation=animateCardIntoPlace(id,dropRect);
      const r=await moveTask(id,status);
      // 服务端守卫（如「还有未完成子任务」）拒绝时把原因亮出来，别让卡片默默弹回去
      if(!r.ok&&r.msg)toast("⚠ "+r.msg);
      else if(r.ok&&r.msg&&String(r.msg).startsWith("⚠"))toast(r.msg);
      // 拖入进行中 → 补齐工作区/工具并唤起终端。拖拽链任一步取消就退回原列；
      // 详情状态编辑与补充重开不是可整体撤销的拖拽手势，继续沿用各自的兜底状态。
      if(r.ok&&status==="doing"){
        const t=(DATA.tasks||[]).find(x=>x.id===id);
        const flow=draggedStartFlow(id,drag.dataset.status);
        if(!(DATA.available_tools||[]).length){flow.finish();toast(missingToolsMessage());await load();return;}
        if(t&&t.wt){
          if(!t.owner_tool&&(DATA.available_tools||[]).length>=2){
            await cardAnimation;
            const from=cardRect(id)||dropRect;await load();
            // 先动画到重排后的真实卡位（不假设是列顶），弹窗再以该最终节点为锚点。
            const anchor=await animateCardIntoPlace(id,from);
            pickToolAndLaunch(id,anchor,"execute",null,"选择 AI 工具","card",flow);return;
          }
          flow.finish();
          // move 已落 doing、launch 还没写 pending 的空档里，卡片会被判成「启动失败」
          // （doing 且无成功 start）并露出可点的重试按钮；先乐观置为启动中。
          const tool=t.owner_tool||(DATA.available_tools||[])[0]||"";
          optimisticDetailLaunch(id,tool);
          await launchAgent(id,"execute",tool);
        }else if(t){
          await cardAnimation;
          const from=cardRect(id)||dropRect;await load();
          const anchor=await animateCardIntoPlace(id,from);
          pickWorkspaceAndLaunch(t,anchor,flow);return;
        }
      }
      await cardAnimation;
      await load();
      }finally{CARD_MOVE_IN_FLIGHT--;}});
    // 灵感/待办列：从系统拖入受支持文件或选中文本 → 投放态高亮 + 松手弹预填表单。
    if(status==="idea"||status==="backlog"){
      body.addEventListener("dragover",e=>{
        if(document.querySelector(".dragging"))return;
        const ts=e.dataTransfer?[...e.dataTransfer.types]:[];
        if(!ts.includes("Files")&&!ts.includes("text/plain"))return;
        e.preventDefault();e.dataTransfer.dropEffect="copy";body.classList.add("file-drop");
      });
      body.addEventListener("dragleave",e=>{if(!body.contains(e.relatedTarget))body.classList.remove("file-drop");});
      body.addEventListener("drop",e=>{
        if(document.querySelector(".dragging"))return;
        e.preventDefault();  // 不管接不接，都别让浏览器打开拖入的文件跳走
        body.classList.remove("file-drop");
        const dt=e.dataTransfer;if(!dt)return;
        const files=[...(dt.files||[])];
        const text=(dt.getData("text/plain")||"").trim();
        if(!files.length&&!text){copyTip(body.querySelector(".empty")||body,"仅支持文档、图片或文本");return;}
        if(status==="backlog"&&focusActiveTaskDraft("已有任务正在创建，本次拖入内容未添加"))return;
        const exist=document.querySelector(status==="idea"?".idea-quick":".add-form");
        if(exist){exist.querySelector(status==="idea"?"textarea":".af-title").focus();return;}
        if(status==="idea")createIdeaFromDrop(text,files,body.querySelector(".empty")||body);
        else showAddForm(body,status,pastePrefill(status,text,files));
        body.scrollTo({top:0});
      });
    }
    if(canAdd)col.querySelector(".add-card").onclick=()=>status==="idea"?showIdeaQuickForm(body):showAddForm(body,status);
    col.appendChild(body);
    // 顶/底渐隐遮罩：贴着 col-body 边缘的纯装饰层，把被截断的卡片"融"进列背景
    const fadeT=document.createElement("div");fadeT.className="col-fade col-fade-t";
    const fadeB=document.createElement("div");fadeB.className="col-fade col-fade-b";
    // 溢出提示胶囊：顶/底各有多少张卡片被遮挡（完全移出可视区）就显示多少，点击平滑滚到列表顶/底
    const zt=document.createElement("div");zt.className="sn-zone sn-zt";zt.innerHTML='<span class="zpill">↑ 还有 <b class="zc">0</b> 张<span class="zx"> · 回到顶部</span></span>';
    const zb=document.createElement("div");zb.className="sn-zone sn-zb";zb.innerHTML='<span class="zpill">↓ 还有 <b class="zc">0</b> 张<span class="zx"> · 回到底部</span></span>';
    zt.onclick=()=>fastScroll(body,0);
    zb.onclick=()=>fastScroll(body,body.scrollHeight);
    const snUpd=()=>{
      // col-head 高度不固定写死，每次用实测的 col-body 位置定位胶囊/遮罩，使其贴在列表顶/底边缘
      zt.style.top=(body.offsetTop-11)+"px";
      zb.style.top=(body.offsetTop+body.offsetHeight-13)+"px";
      fadeT.style.top=body.offsetTop+"px";
      const top=body.scrollTop,bot=top+body.clientHeight;
      let above=0,below=0;
      for(const c of body.children){
        if(!c.classList||!c.classList.contains("card"))continue;
        if(c.offsetTop+c.offsetHeight<=top+1)above++;
        else if(c.offsetTop>=bot-1)below++;
      }
      zt.classList.toggle("show",above>0);zt.querySelector(".zc").textContent=above;
      zb.classList.toggle("show",below>0);zb.querySelector(".zc").textContent=below;
      // 遮罩比胶囊更敏感：哪怕只被遮住一点点（还能再滚动）就出现，不必等整卡消失
      fadeT.classList.toggle("show",top>1);
      fadeB.classList.toggle("show",bot<body.scrollHeight-1);
    };
    body.addEventListener("scroll",snUpd,{passive:true});
    new ResizeObserver(snUpd).observe(body);                                  // 首次布局 + 窗口高度变化
    new MutationObserver(snUpd).observe(body,{childList:true,subtree:true});  // 卡片增删/折叠/新增表单
    col.appendChild(fadeT);col.appendChild(fadeB);col.appendChild(zt);col.appendChild(zb);mount.appendChild(col);
    BOARD_COLS.set(status,{folded:false,mount,el:col,body});
  }
  board.querySelectorAll(".col-body").forEach(b=>{const s=keepScroll[b.dataset.status];if(s)b.scrollTop=s;});
  BOARD_SHAPE=boardShapeKey(plan,solo);
  syncTaskDraftAfterRender(draftFocus);
  queuePendingPasteFx();
}
function setOptionalFilter(key,on){
  const f=FILTERS[key];if(!f||f.pinned)return;
  if(on)optionalOn.add(key);
  else{optionalOn.delete(key);f.set("__all");}
  saveFilters();renderPills();render();
}
function positionFilterMenu(){
  const m=document.getElementById("filterMenu"),btn=document.getElementById("filterMore"),margin=8;
  const mw=m.offsetWidth,mh=m.offsetHeight,r=btn.getBoundingClientRect();
  const left=Math.max(margin,Math.min(r.right-mw,window.innerWidth-mw-margin));
  let top=r.bottom+6;if(top+mh>window.innerHeight-margin)top=Math.max(margin,r.top-mh-6);
  m.style.left=left+"px";m.style.top=top+"px";
}
function openMoreFilters(){
  const m=document.getElementById("filterMenu"),btn=document.getElementById("filterMore");
  if(ddFor==="filter-more"){closeDD();return;}
  closeDD();ddFor="filter-more";renderFilterMenu();
  m.style.left="0px";m.style.top="0px";m.classList.add("show");
  btn.classList.add("on");btn.setAttribute("aria-expanded","true");
  positionFilterMenu();
}
document.querySelectorAll(".filter-pills").forEach(group=>group.addEventListener("click",e=>{
  const pill=e.target.closest("[data-filter-key]");if(!pill)return;
  const key=pill.dataset.filterKey,f=FILTERS[key];
  if(e.target.closest(".px")){
    if(f.type==="toggle"||f.internal)setOptionalFilter(key,false);
    else{f.set(defaultFilterValue(f));saveFilters();renderPills();render();}
    closeDD();return;
  }
  if(f.type==="toggle"){closeDD();return;}
  if(ddFor===key)closeDD();else{closeDD();openDD(key);}
}));
document.getElementById("filterMore").addEventListener("click",openMoreFilters);
document.getElementById("filterMenu").addEventListener("click",e=>{
  e.stopPropagation();const sw=e.target.closest("[data-filter-toggle]");if(!sw)return;
  const key=sw.dataset.filterToggle;setOptionalFilter(key,!optionalOn.has(key));
});
document.getElementById("ddMenu").addEventListener("click",e=>{
  const o=e.target.closest(".opt");if(!o||!ddPick)return;
  const pick=ddPick;const v=o.dataset.v;MENU_PICK_IN_FLIGHT++;closeDD("pick");
  // pick() 可能同步再次 openMenu()（如「查看全部」展开）整体替换 #ddMenu 的 innerHTML，
  // 这会让本次点击的 .opt 节点失联（脱离文档树）；若不推迟，document 上「点击菜单外关闭」
  // 的监听会在同一轮事件冒泡里跑到，e.target.closest("#ddMenu") 对失联节点判定为假，
  // 误判成"点在菜单外"，把刚重开的菜单又关掉。setTimeout(...,0) 把 pick 推到本轮冒泡结束后执行。
  setTimeout(async()=>{
    try{await pick(v);}
    finally{MENU_PICK_IN_FLIGHT=Math.max(0,MENU_PICK_IN_FLIGHT-1);}
  },0);
});
document.getElementById("ddMenu").addEventListener("keydown",e=>{
  if(!DD_SPOTLIGHT)return;
  const opts=[...e.currentTarget.querySelectorAll(".opt")];if(!opts.length)return;
  const i=Math.max(0,opts.indexOf(document.activeElement));
  if(e.key==="ArrowDown"||e.key==="ArrowUp"){
    e.preventDefault();e.currentTarget.classList.add("keyboard-nav");
    opts[(i+(e.key==="ArrowDown"?1:opts.length-1))%opts.length].focus();
  }else if(e.key==="Enter"&&!isImeEnter(e)){
    e.preventDefault();opts[i].click();
  }
});
// 工具选择器打开后会先聚焦第一项，方便直接用键盘确认。鼠标移到其它项时同步转移
// 焦点，让 :hover 与 :focus 始终落在同一行，避免旧焦点和新悬停同时高亮、重复显示
// 「启动 ↵」。pointermove 用事件委托承接动态生成的选项；键盘操作后即使指针仍停在
// 同一行，只要再次移动也会立刻切回鼠标导航。
document.getElementById("ddMenu").addEventListener("pointermove",e=>{
  if(!DD_SPOTLIGHT)return;
  e.currentTarget.classList.remove("keyboard-nav");
  const o=e.target.closest(".opt");
  if(o&&document.activeElement!==o)o.focus();
});
// 工具选择弹框被点外/Esc 关闭 = 任务留在进行中但 Agent 没有启动；详情侧栏的
// 常驻缺口面板继续承担恢复入口，卡片只显示中性的「未启动」状态。
function warnToolPickDismissed(){
  if(DD_ON_DISMISS)return;
  if(ddFor==="tool-pick"||ddFor==="detail-tool-pick")
    toast("未选择 AI 工具，任务保持进行中；可在详情页继续启动");
}
document.addEventListener("click",e=>{
  if(ddFor&&!e.target.closest("#ddMenu")&&!e.target.closest("#tmMenu")&&!e.target.closest("#filterMenu")&&!e.target.closest("#filterMore")&&!e.target.closest(".pill")&&!e.target.closest(".dd-trigger")){warnToolPickDismissed();closeDD();}
});
// 正文/标题里的任务 id 引用链接（.ref-pill）：事件委托而非逐个绑定，因为它们会随
// 卡片/详情反复重渲染。用捕获阶段是因为链接可能嵌在卡片标题里，卡片自身也有一个
// 冒泡阶段的整卡点击跳转——不在捕获阶段拦截，卡片的监听会先跑一步，把详情错误地
// 翻到卡片自身的 id 上。
document.addEventListener("click",e=>{
  const rp=e.target.closest(".ref-pill");
  // 只接管无修饰键的主键点击；Command/Ctrl/Shift/Alt 点击继续交给原生链接，
  // 保留新标签页、新窗口等浏览器行为。
  if(rp&&e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey){
    e.preventDefault();
    e.stopPropagation();
    openDetail(rp.dataset.id);
  }
},true);
document.getElementById("resetFilters").addEventListener("click",()=>{
  for(const f of Object.values(FILTERS))if(f.type!=="toggle")f.set(defaultFilterValue(f));
  for(const k of OPTIONAL_FILTERS)if(FILTERS[k].internal)optionalOn.delete(k);
  setSearch("",true);saveFilters();closeDD();renderPills();render();
});
// 任务搜索：输入即过滤；Esc 或 × 清除；「/」快捷键聚焦
const searchInp=document.getElementById("searchInp"),searchWrap=document.getElementById("searchWrap");
document.getElementById("searchClr").innerHTML=IC_X;
// 正文匹配在服务端做（/api/search）：本地防抖 120ms，结果按序号确认，乱序返回的
// 旧结果直接丢弃。请求在途时保留上一批命中继续渲染，避免每敲一个字先闪成空列表。
let SEARCH_SEQ=0,searchTimer=null;
function requestSearch(){
  const q=searchQ,seq=++SEARCH_SEQ;
  if(!q){SEARCH_HITS=null;return;}
  api("/api/search?q="+encodeURIComponent(q)).then(r=>{
    if(seq!==SEARCH_SEQ||searchQ!==q)return;   // 用户已经改了关键词
    SEARCH_HITS=new Map(Object.entries((r&&r.hits)||{}));
    SEARCH_RESULT_Q=q;
    renderPills();render();
    refreshDetailFind();
  }).catch(()=>{});
}
function setSearch(v,quiet){
  searchQ=v.trim();
  if(searchInp.value!==v)searchInp.value=v;
  searchWrap.classList.toggle("on",!!searchQ);
  if(!searchQ){SEARCH_HITS=null;SEARCH_SEQ++;unmountFindBar();}
  clearTimeout(searchTimer);
  if(searchQ)searchTimer=setTimeout(requestSearch,120);
  if(!quiet){renderPills();render();}
}
searchInp.addEventListener("input",e=>setSearch(e.target.value));
searchInp.addEventListener("keydown",e=>{if(e.key==="Escape"&&searchInp.value){e.stopPropagation();setSearch("");}});
document.getElementById("searchClr").addEventListener("click",()=>{setSearch("");searchInp.focus();});
searchWrap.addEventListener("click",()=>searchInp.focus());
document.addEventListener("keydown",e=>{
  if(e.key==="/"&&!e.metaKey&&!e.ctrlKey&&!/INPUT|TEXTAREA|SELECT/.test((document.activeElement||{}).tagName||"")){e.preventDefault();searchInp.focus();}
});
// 粘贴补充：文本/图片直接落到任务「补充」段（带时间戳条目），免开编辑框。
// 请求发出前先点亮整卡；load 重渲染并归位后继续保留光圈，光圈结束才显示新的「补充于」。
// wasDone：粘贴前该卡是否处于「完成」列——完成卡粘贴只追加补充、不改状态、不唤起 Agent，
// 可以多次粘贴（先贴图再补文字都行）；准备好了要继续开发，拖到「进行中」（dropAllowed 单独
// 放行 done→doing 这一条）才是明确的重开动作，走那条路径统一唤起 Agent。
async function pasteToTask(id,files,text,anchor,wasDone){
  prepareCardPasteFx(id,files,text,anchor);
  const fail=msg=>{if(!failCardPasteFx(id,msg,anchor))copyTip(anchor,msg);};
  const fin=async r=>{
    if(!r.ok){fail(r.msg||"粘贴失败");return;}
    const cardFx=completeCardPasteFx(id);
    if(!cardFx)copyTip(anchor,wasDone?"已补充 ✓（拖到「进行中」可继续开发）":"已补充 ✓");
    await load();
    if(curDetail&&curDetail.id===id)openDetail(id);
  };
  const refs=[],uploaded=[];
  for(const f of files||[]){
    const r=await uploadTaskFile(f);
    if(!r.ok){if(uploaded.length)api("/api/asset-gc",{names:uploaded});fail(r.msg||"文件上传失败");return;}
    uploaded.push(r.ref);refs.push(uploadedMarkdown(r,f));
  }
  const content=[text||"",...refs].filter(Boolean).join("\n");
  const result=await api("/api/paste",{id,text:content});
  if(!result.ok&&uploaded.length)api("/api/asset-gc",{names:uploaded});
  await fin(result);
}
// 文本标题启发式清洗（描述保留原文，标题只做展示初值）：逐行找第一行清洗后非空的——
// 去终端提示符、去 [Image #N] 占位符、URL 只留 host:port、并空白；超 30 字优先断在标点/空格处。
// 洗完全空（如纯占位符）→ 返回空串，标题留给用户填（创建按钮必填约束兜底）。
function heuristicTitle(raw){
  for(const line of raw.split(/\n/)){
    let t=line
      .replace(/^[❯>$#\s]+/,"")
      .replace(/\[Image\s*#\d+\]/gi,"")
      .replace(/https?:\/\/([^\s\/]+)[^\s]*/g,"$1")
      .replace(/\s+/g," ").trim();
    if(!t)continue;
    if(t.length>30){
      const cut=t.slice(0,30);
      const p=Math.max(cut.lastIndexOf("，"),cut.lastIndexOf("。"),cut.lastIndexOf(" "));
      t=(p>15?cut.slice(0,p):cut)+"…";
    }
    return t;
  }
  return "";
}
function titleDocumentNames(files){return(files||[]).filter(f=>taskFileKind(f)==="document").map(f=>f.name||"文档");}
function ideaTitleContext(desc){
  const documents=[];
  const text=titleGenerationText(desc.replace(/\[([^\]]+)\]\(\.\.\/assets\/doc-[^)]+\)/g,(link,name)=>{
    if(taskFileKind({name})!=="document")return link;
    documents.push(name);return "";
  }));
  return{text,documents};
}
function documentTitle(names){
  // 同一主题常同时附上 Markdown 和 HTML，标题只取首个有效主题。
  let fallback="";
  for(const name of names||[]){
    const stem=String(name||"").split(/[\\/]/).pop().replace(/\.[^.]+$/,"").replace(/[_-]+/g," ").trim();
    if(!fallback)fallback=stem;
    // 只从末尾逐层去掉文档标记，保留“定稿流程”等主题词和产品名中的数字。
    let topic=stem;
    while(topic){
      const next=topic.replace(/(?:方案|设计稿|对比稿|定稿|终稿|最终版|已确认|第\d+版)$/,"")
        .replace(/(^|[^a-z0-9])v\d+(?:\.\d+)*$/i,"$1").trim();
      if(next===topic)break;
      topic=next;
    }
    if(topic)return topic;
  }
  return fallback;
}
function titleGenerationText(raw){
  return String(raw||"")
    .replace(/!\[[^\]]*\]\([^\s)]+\)/g,"")
    .replace(/\[([^\]]*)\]\([^\s)]+\)/g,"$1")
    .replace(/\[Image\s*#\d+\]/gi,"")
    .replace(/\s+/g," ").trim();
}
// 粘贴/拖入的内容 → 新增表单预填。非手动入口只要有文本或文档就立即给出
// 确定性标题并启动后台生成；纯图片仍留空标题，避免猜测图片内容。
function pastePrefill(status,text,files){
  const documents=titleDocumentNames(files),title=text?heuristicTitle(text):documentTitle(documents);
  const titleSource=text&&documents.length?"paste_mixed":(text?"paste_text":"paste_document");
  if(text||documents.length)return{title,desc:text||"",files:files||[],autoTitle:true,documents,titleSource};
  return{files:files||[]};
}
// 全局粘贴分流：详情抽屉开着 → 补充到当前任务；悬停卡片 → 补充到该卡；
// 悬停「灵感」列（含折叠竖条）或「待办」列 → 新建灵感或弹出预填表单
// （文本：全文进描述保持完整，标题经 heuristicTitle 清洗生成；图片：标题留空待用户填、走截图上传管线落进描述）。
// 其它区域的粘贴不响应；焦点在输入框/正在填新增表单时也不接管，避免和局部粘贴行为打架。
document.addEventListener("paste",async e=>{
  const ae=document.activeElement,tag=(ae&&ae.tagName)||"";
  if(/INPUT|TEXTAREA|SELECT/.test(tag)||(ae&&ae.isContentEditable))return;
  const cd=e.clipboardData;if(!cd)return;
  const files=clipboardTaskFiles(cd);
  const text=(cd.getData("text/plain")||"").trim();
  if(!files.length&&!text)return;
  // 详情抽屉：粘贴即补充到当前任务（归档不收，就地提示；完成的卡只追加补充、不自动重开，
  // 可以多次粘贴，攒够了再拖到「进行中」明确重开）
  if(document.getElementById("overlay").classList.contains("show")){
    if(!curDetail)return;
    e.preventDefault();
    const anchor=document.querySelector("#detail .d-title")||document.body;
    if(curDetail.status==="archived"){copyTip(anchor,"归档不支持粘贴");return;}
    if(curDetail.discardPending){copyTip(anchor,"待废除任务已锁定");return;}
    pasteToTask(curDetail.id,files,text,anchor,curDetail.status==="done");
    return;
  }
  // 悬停卡片：粘贴即补充到该卡（未升级清单子项由后端就地升级为独立任务承接；
  // 完成的卡同样只追加补充、不自动重开，见 pasteToTask 顶部注释）
  const hov=document.querySelector(".card:hover");
  if(hov){
    e.preventDefault();
    if(hov.dataset.status==="archived"){copyTip(hov,"归档不支持粘贴");return;}
    if(hov.dataset.discard==="pending"){copyTip(hov,"待废除任务已锁定");return;}
    pasteToTask(hov.dataset.id,files,text,hov,hov.dataset.status==="done");
    return;
  }
  if(taskDraftBody()&&focusActiveTaskDraft("已有任务正在创建")){e.preventDefault();return;}
  const exist=document.querySelector(".add-form,.idea-quick");
  if(exist){const target=exist.querySelector(".af-title,textarea");if(target)target.focus();return;}
  // 在灵感竖条上粘贴后保持折叠，更新计数并闪烁提示。
  const foldedIdea=document.querySelector(".col.folded.s-idea:hover");
  if(foldedIdea){
    e.preventDefault();
    if(await createIdeaFromDrop(text,files,foldedIdea,true)){
      toast("✓ 已记下");
      flashFoldedIdea();
    }
    return;
  }
  // 只有鼠标悬停在展开的「灵感」或「待办」列上时才接管，其它区域的粘贴不响应
  const st=["idea","backlog"].find(s=>document.querySelector(".col.s-"+s+":hover"));
  if(!st)return;
  e.preventDefault();
  const body=document.querySelector('.col-body[data-status="'+st+'"]');
  if(!body)return;
  if(st==="idea")createIdeaFromDrop(text,files,body.querySelector(".empty")||body);
  else showAddForm(body,st,pastePrefill(st,text,files));
  body.scrollTo({top:0});
});
// 时间面板统一委托：预设项 / 日历翻页 / 点日期选起止。stopPropagation 挡住 document 上
// 「点菜单外关闭」的监听——面板内点击会重建 innerHTML 让被点节点脱离文档树，冒泡到
// document 时 closest("#tmMenu") 判不出来会误关面板（同 #ddMenu 的已知坑，这里从源头掐掉）
document.getElementById("tmMenu").addEventListener("click",e=>{
  e.stopPropagation();
  const o=e.target.closest("#tmList .opt");
  if(o){
    const v=o.dataset.v;
    if(v==="custom"){const[f,ee]=timeRange(timeSel);dateFrom=f;dateTo=ee;} // 承接当前范围再微调
    FILTERS.time.set(v);tmAnchor();saveFilters();renderTmPanel();renderPills();render();
    return;
  }
  const nav=e.target.closest(".nav");
  if(nav){
    const t=tmView.y*12+tmView.m+Number(nav.dataset.nav);
    tmView={y:Math.floor(t/12),m:((t%12)+12)%12};
    renderTmCal();
    return;
  }
  const d=e.target.closest(".tm-grid .d:not(.out)");
  if(d)tmDayPick(d.dataset.d);
});
// 日历点日期：第一下定起点（早于起点的点击重新定起点），第二下定终点，即切「自定义」
function tmDayPick(dt){
  if(!tmPend||dt<dateFrom){dateFrom=dt;dateTo="";tmPend=true;}
  else{dateTo=dt;tmPend=false;}
  timeSel="custom";
  saveFilters();renderTmPanel();renderPills();render();
}
// 待选终点时鼠标划过预览范围（只切类名，不重建 DOM）
document.getElementById("tmMenu").addEventListener("mouseover",e=>{
  if(!tmPend)return;
  const d=e.target.closest(".tm-grid .d:not(.out)");
  if(!d)return;
  const h=d.dataset.d;
  document.querySelectorAll("#tmCal .tm-grid .d:not(.out)").forEach(c=>{
    const x=c.dataset.d;
    c.classList.toggle("ri",h>=dateFrom&&x>dateFrom&&x<h);
    c.classList.toggle("re",h>=dateFrom&&x===h);
  });
});
document.getElementById("toolPickScrim").addEventListener("click",()=>closeDD());
document.getElementById("overlay").addEventListener("click",e=>{if(e.target.id==="overlay")requestCloseDetail();});
document.getElementById("dbOverlay").addEventListener("click",e=>{if(e.target.id==="dbOverlay")dbCloseBrowser();});
document.addEventListener("click",event=>{
  const link=event.target.closest("a.md-imga");if(!link)return;
  event.preventDefault();openImagePreview(link);
});
const imageOverlay=document.getElementById("imageOverlay");
const imageViewport=imageOverlay.querySelector(".image-viewport");
imageOverlay.querySelector("[data-image-close]").onclick=closeImagePreview;
imageOverlay.querySelectorAll("[data-image-step]").forEach(button=>button.onclick=()=>imagePreviewStep(Number(button.dataset.imageStep)));
imageOverlay.querySelectorAll("[data-image-zoom]").forEach(button=>button.onclick=()=>imagePreviewZoom(button.dataset.imageZoom==="in"?.25:-.25));
imageOverlay.querySelector("[data-image-size]").onclick=imagePreviewSize;
imageOverlay.addEventListener("click",event=>{
  if(event.target===imageOverlay||event.target===imageViewport||
    (event.target.classList.contains("image-zoom-stage")&&IMAGE_ZOOM<=1))closeImagePreview();
});
const diagramOverlay=document.getElementById("diagramOverlay");
const diagramViewport=diagramOverlay.querySelector(".diagram-viewport");
diagramOverlay.querySelector("[data-diagram-close]").onclick=closeMermaidPreview;
document.querySelector("#docOverlay .doc-export").onclick=exportDocumentHtml;
diagramOverlay.querySelector("[data-diagram-fit]").onclick=diagramFit;
diagramOverlay.querySelectorAll("[data-diagram-zoom]").forEach(button=>button.onclick=()=>diagramZoom(button.dataset.diagramZoom==="in"?.25:-.25));
diagramOverlay.addEventListener("click",event=>{
  if(event.target!==diagramOverlay&&event.target!==diagramViewport)return;
  if(mermaidHasTextSelection())return;
  if(DIAGRAM_VIEW&&DIAGRAM_VIEW.dragged){DIAGRAM_VIEW.dragged=false;return;}
  closeMermaidPreview();
});
diagramViewport.addEventListener("wheel",event=>{event.preventDefault();diagramZoom(event.deltaY<0?.15:-.15,event.clientX,event.clientY);},{passive:false});
diagramViewport.addEventListener("pointerdown",event=>{
  if(!DIAGRAM_VIEW||event.button!==0||mermaidTextTarget(event.target))return;
  DIAGRAM_VIEW.pointer=event.pointerId;DIAGRAM_VIEW.lastX=event.clientX;DIAGRAM_VIEW.lastY=event.clientY;
  DIAGRAM_VIEW.dragged=false;
  diagramViewport.setPointerCapture(event.pointerId);diagramViewport.classList.add("dragging");
});
diagramViewport.addEventListener("pointermove",event=>{
  if(!DIAGRAM_VIEW||DIAGRAM_VIEW.pointer!==event.pointerId)return;
  const dx=event.clientX-DIAGRAM_VIEW.lastX,dy=event.clientY-DIAGRAM_VIEW.lastY;
  if(Math.abs(dx)+Math.abs(dy)>2)DIAGRAM_VIEW.dragged=true;
  DIAGRAM_VIEW.x+=dx;DIAGRAM_VIEW.y+=dy;
  DIAGRAM_VIEW.lastX=event.clientX;DIAGRAM_VIEW.lastY=event.clientY;diagramTransform();
});
function endDiagramDrag(event){
  if(!DIAGRAM_VIEW||DIAGRAM_VIEW.pointer!==event.pointerId)return;
  DIAGRAM_VIEW.pointer=null;diagramViewport.classList.remove("dragging");
}
diagramViewport.addEventListener("pointerup",endDiagramDrag);
diagramViewport.addEventListener("pointercancel",endDiagramDrag);
window.addEventListener("resize",()=>{if(DIAGRAM_VIEW)diagramFit();if(IMAGE_TRIGGER)imagePreviewFit();});
// 全屏编辑弹层是模态：选中文字时鼠标常滑出窗口再松开，浏览器会把这次
// mouseup 结算成对遮罩的一次 click，之前"点遮罩关闭"会把编辑内容误收起——
// 改成只认 ✕ / 取消按钮，遮罩点击和全局 Esc 都不再关闭（见下方 taxOverlay.show 判断）。
document.querySelector(".tax-close").onclick=()=>{if(TAX_ONCLOSE)TAX_ONCLOSE();};
document.querySelector(".db-up").onclick=()=>{if(DB_PARENT)dbNav(DB_PARENT);};
document.querySelector(".db-new").onclick=dbBeginNewFolder;
document.querySelector(".db-cancel").onclick=()=>dbCloseBrowser();
document.getElementById("dbPick").onclick=()=>{const pick=DB_PICK;dbCloseBrowser("pick");if(pick)pick(DB_PATH);};
document.getElementById("dbPathInp").addEventListener("keydown",e=>{if(e.key==="Enter"&&!isImeEnter(e))dbNav(e.target.value);});
document.addEventListener("keydown",e=>{
  if(IMAGE_TRIGGER&&(e.key==="ArrowLeft"||e.key==="ArrowRight")){e.preventDefault();imagePreviewStep(e.key==="ArrowLeft"?-1:1);return;}
  if(e.key==="Escape"){
  if(IMAGE_TRIGGER){closeImagePreview();return;}
  if(DIAGRAM_VIEW){closeMermaidPreview();return;}
  if(document.getElementById("taxOverlay").classList.contains("show"))return;  // 模态：Esc 不关闭，见上方 tax-close 注释
  if(document.getElementById("dbOverlay").classList.contains("show")){dbCloseBrowser();return;}
  const ideaMain=document.querySelector("#detail.idea-detail .idea-detail-main:not(.m-read)");
  if(ideaMain&&ideaMain.__ideaExit){e.preventDefault();e.stopPropagation();ideaMain.__ideaExit();return;}
  if(ddFor){warnToolPickDismissed();closeDD();return;}requestCloseDetail();}});
// 无定时轮询：页面重新被激活时自动拉一次最新数据，其余时候靠手动刷新。
// 激活场景：切回本 tab（visibilitychange）、浏览器从后台 App 切回前台（focus）、
// 前进/后退从 bfcache 恢复本页（pageshow.persisted）、断网恢复（online）。
// 正在拖拽/填灵感或转待办表单/开着详情抽屉时跳过；顶层新建任务草稿可跨重绘保留，
// 不再冻结看板同步。多个激活事件常连发，800ms 内只拉一次。
let lastActiveLoad=0;
function refreshOnActive(){
  if(document.hidden)return;
  if(isBoardBusy())return;
  const n=Date.now();if(n-lastActiveLoad<800)return;lastActiveLoad=n;
  // 走心跳同一条 boot_mtime 校验（beat()->onHeartbeat），而不是直接 load()：
  // 长期未激活的后台 tab 可能一直没机会走心跳发现代码已更新，若这里绕过校验直接
  // load()->renderPills()，会用这个 tab 里那份可能早已过时的旧代码渲染/落盘筛选状态，
  // 曾经因此把别的 tab 刚选好的仓库筛选器覆盖回旧值。boot_mtime 没变时
  // onHeartbeat 内部该 load() 的地方也会 load()，行为不变。
  beat();
}
document.addEventListener("visibilitychange",refreshOnActive);
window.addEventListener("focus",refreshOnActive);
window.addEventListener("pageshow",e=>{if(e.persisted)refreshOnActive();});
window.addEventListener("online",refreshOnActive);
// 生命周期心跳：daemon 跟随看板 tab 存活。心跳跑在 Web Worker 里——后台 tab 的窗口
// 定时器会被 Chrome 节流甚至暂停，Worker 定时器不受影响。整页被冻结（Energy/Memory
// Saver）时 Worker 也会停，所以 freeze 时先 sendBeacon 报备（服务端转入长期保活的
// ghosts，不算已关闭），resume/pageshow 立刻补一次心跳复活。只有真关 tab（pagehide
// 且非 bfcache）才报 bye，服务端 bye 清空注册表后短暂缓冲（容忍刷新）即自动退出。
const TAB=Math.random().toString(36).slice(2,10);
// 心跳合一：只有一条定时器（跑在 Worker 里，不受后台节流），身兼三职——
// tab 存活上报、代码热重载感知（boot_mtime）、任务数据新鲜度感知（tasks_version）。
// 服务端这两个值是后台 watchdog 线程每 2s 独立算好放内存的，心跳请求本身是 O(1) 读值，
// 心跳快慢只影响“多久才发现变化”，不影响检测开销。前台 5s、后台 20s——用 postMessage
// 告诉 worker 当前可见性，worker 内部切换 setInterval 间隔，而不是开两条定时器并行打。
let BOOT_MTIME=null,TASKS_VERSION=null;
function stampTasksVersion(v){
  if(v===undefined||v===null)return;
  if(TASKS_VERSION===null||v>TASKS_VERSION)TASKS_VERSION=v;
}
// 拖拽松手的乐观落列到它自己的最终 load() 之间：/api/move 已让任务版本前进，
// /api/launch 还在建 worktree、开终端（真实环境 1～3 秒）。这期间心跳拉到的是「已
// doing、还没写启动状态」的中间态，卡片会被画成未启动 / 启动失败再变回启动中，
// 高度一变同列卡片跟着跳。心跳在此期间跳过且不更新版本号，下一拍重试。
let CARD_MOVE_IN_FLIGHT=0;
function isBoardBusy(){
  return !!(CARD_MOVE_IN_FLIGHT||document.querySelector(".dragging")||document.querySelector(".idea-quick,.add-form:not([data-task-draft])")||
    document.getElementById("overlay").classList.contains("show")||IMAGE_TRIGGER||DIAGRAM_VIEW||ddFor||MENU_PICK_IN_FLIGHT);
}
// 代码热更新的整页刷新只避开真有现场的交互。单纯开着详情抽屉不算：?task= 深链会在
// 刷新后重开同一任务；若把它也算作忙，开着详情的页面会一直跑旧代码，后端已改的
// 交互（如分支缺失时的「从主干重新开始」）在这个页面上永远不出现。
function isCodeReloadBlocked(){
  return !!(CARD_MOVE_IN_FLIGHT||document.querySelector(".dragging")||document.querySelector(".idea-quick,.add-form:not([data-task-draft])")||
    IMAGE_TRIGGER||DIAGRAM_VIEW||ddFor||MENU_PICK_IN_FLIGHT||DETAIL_EDIT_GUARDS.size||document.querySelector(".delModalWrap"));
}
// 阅读页（/view/...）整页就是一篇文档，滚动位置是用户唯一的阅读进度。预览 daemon
// 跑在正在开发的 worktree 里时源码 mtime 频繁变化，每热重启一次就把正在读文档的人
// reload 回顶部。所以阅读期间只推迟整页刷新：离开阅读页本身就是一次真实
// 导航，自然带上新代码，不需要额外补刷；停留期间也不单独拉任务数据，避免旧代码渲染
// 新数据（例如 renderPills 覆盖筛选状态的问题）。
function isReaderOpen(){
  return document.getElementById("docOverlay").classList.contains("show");
}
function isDetailInteractionBusy(){
  return !!(DETAIL_EDIT_GUARDS.size||TEXT_OPERATION_BUSY||ddFor||MENU_PICK_IN_FLIGHT||
    document.getElementById("taxOverlay").classList.contains("show")||
    document.getElementById("dbOverlay").classList.contains("show"));
}
let DETAIL_SYNCING=false;
async function refreshOpenDetail(tasksVersion){
  // tasks_version 是全局信号：任一任务变化都会触发。详情与卡片数据并行取回，
  // 当前任务快照没变时只更新背后的看板，不重建抽屉 DOM，避免无关更新造成跳动。
  if(!curDetail||DETAIL_SYNCING||isDetailInteractionBusy())return;
  const id=curDetail.id;
  DETAIL_SYNCING=true;
  try{
    const [data,d]=await Promise.all([
      api("/api/tasks"),api("/api/task?id="+encodeURIComponent(id))
    ]);
    // 请求飞行期间用户可能已经开始编辑、打开菜单或跳到了另一张卡；此时不确认
    // 版本，让下一次心跳继续重试，绝不覆盖刚发生的交互。
    if(!curDetail||curDetail.id!==id||isDetailInteractionBusy())return;
    applyBoardData(data);
    if(!d||d.error){closeDetail();toast("⚠ 当前任务已不存在");stampTasksVersion(tasksVersion);return;}
    if(detailSnapshot(d)!==curDetail.snapshot)await openDetail(id,{data:d});
    stampTasksVersion(tasksVersion);
  }catch(_){
    // api() 已记录服务失联；保留旧版本号，心跳恢复后会再次同步。
  }finally{DETAIL_SYNCING=false;}
}
// 服务失联提示：心跳连续失败 ≥2 次才认定服务已退出（单次失败可能只是热重载 exec
// 重启的亚秒级瞬断），弹出顶部常驻提示条；心跳一恢复立即收起，并重拉一次数据对齐
// 状态——恢复的可能是重启后的新实例，本地快照未必还新鲜。
let HB_FAIL=0;
function setSvcDown(on){document.getElementById("svcDown").classList.toggle("show",on);}
function onHbError(){if(++HB_FAIL>=2)setSvcDown(true);}
function onHbRecover(){
  if(!HB_FAIL)return;
  HB_FAIL=0;
  if(document.getElementById("svcDown").classList.contains("show")){
    setSvcDown(false);
    if(!isBoardBusy())load();
  }
}
function onHeartbeat(j){
  if(!j)return;
  if(IS_INSIGHTS&&!document.hidden&&!INS_PENDING&&Date.now()-INS_LAST>20000)loadInsights();
  onHbRecover();
  if(BOOT_MTIME===null){BOOT_MTIME=j.boot_mtime;stampTasksVersion(j.tasks_version);return;}
  if(j.boot_mtime!=null&&j.boot_mtime!==BOOT_MTIME){
    if(!isCodeReloadBlocked()&&!isReaderOpen())location.reload();
    return;   // 代码要变了，数据没必要单独刷——reload 后自然是最新
  }
  if(j.tasks_version!==undefined&&TASKS_VERSION!==null&&(j.tasks_version>TASKS_VERSION||BOARD_LOAD_FAILED)){
    // 详情抽屉有自己的安全同步：无编辑操作时只在当前任务快照变化后重绘详情；
    // 编辑或菜单交互期间不更新 TASKS_VERSION，下一次心跳自然重试。
    if(curDetail){refreshOpenDetail(j.tasks_version);return;}
    // 拖拽、详情交互和详情内新建仍跳过；顶层任务草稿可安全随数据更新重绘。
    if(isBoardBusy())return;
    stampTasksVersion(j.tasks_version);
    load();   // 只重拉数据、局部重渲染，不整页刷新
  }
}
const beat=()=>{fetch("/api/hb?tab="+TAB).then(r=>r.json()).then(onHeartbeat).catch(onHbError);};
let syncVisibility=()=>{};
try{
  const hbUrl=location.origin+"/api/hb?tab="+TAB;
  const src="let t=null;function tick(){fetch("+JSON.stringify(hbUrl)+").then(r=>r.json()).then(postMessage).catch(()=>postMessage({__hbErr:1}));}"+
    "function setIv(ms){if(t)clearInterval(t);t=setInterval(tick,ms);tick();}"+
    "setIv(5000);onmessage=e=>{if(e&&e.data&&e.data.ms)setIv(e.data.ms);};";
  const w=new Worker(URL.createObjectURL(new Blob([src],{type:"text/javascript"})));
  w.onmessage=e=>{(e.data&&e.data.__hbErr)?onHbError():onHeartbeat(e.data);};
  syncVisibility=()=>w.postMessage({ms:document.hidden?20000:5000});
}catch(e){setInterval(beat,5000);}
syncVisibility();
document.addEventListener("visibilitychange",()=>{
  syncVisibility();
  if(document.hidden)for(const guard of DETAIL_EDIT_GUARDS){if(guard.mode==="existing"&&guard.onSave)guard.onSave();}
});
window.addEventListener("pageshow",beat);   // 含首次加载与 bfcache 前进/后退恢复
// 深度戳同样要跟着 pageshow 走：bfcache 恢复不重跑脚本，靠这一次把本条目的深度
// 重新写回 sessionStorage，之后从这里再点开的文档才不会把层级算错。
window.addEventListener("pageshow",stampNavDepth);
document.addEventListener("resume",beat);   // 冻结解除
document.addEventListener("freeze",()=>navigator.sendBeacon("/api/freeze?tab="+TAB,""));
window.addEventListener("pagehide",e=>{
  for(const guard of DETAIL_EDIT_GUARDS)if(guard.onBeacon)guard.onBeacon();
  navigator.sendBeacon((e.persisted?"/api/freeze":"/api/bye")+"?tab="+TAB,"");
});
// 数据洞察页；所有指标由 /api/insights 返回，图表不内置快照或结论。
const IS_INSIGHTS=location.pathname==='/insights';
let INS_DATA=null,INS_SEQ=0,INS_LAST=0,INS_PENDING=false,INS_ABORT=null,INS_OPTIONS={range:'30',repo:''};
try{const saved=JSON.parse(localStorage.getItem('pins-insights')||'{}');if(['7','30','90','all'].includes(saved.range))INS_OPTIONS.range=saved.range;if(typeof saved.repo==='string')INS_OPTIONS.repo=saved.repo;}catch(_){}
const INS_COLORS={'codex-cli':'#2a78d6','codex-desktop':'#7665b2','claude-cli':'#eb6834','claude-desktop':'#1baf7a','trae-cli':'#eda100','agy-cli':'#4f6ef7','agy-desktop':'#7c5ce6','未记录':'#a8a6a1'};
const insColor=k=>INS_COLORS[k]||'#8a8880';
const insKeys=o=>{const order=Object.keys(INS_COLORS),rank=k=>order.includes(k)?order.indexOf(k):99;return Object.keys(o).sort((a,b)=>rank(a)-rank(b)||a.localeCompare(b));};
const insTool=k=>{const original=({'claude-cli':'claude-code-cli','claude-desktop':'claude-code-desktop'})[k]||k;return `<span class="ins-tool">${toolChip(original)}${esc(k)}</span>`;};
const insDuration=s=>s==null?'—':s<60?`${Math.round(s)}秒`:s<3600?`${(s/60).toFixed(1)}分钟`:s<86400?`${(s/3600).toFixed(1)}小时`:`${(s/86400).toFixed(1)}天`;
const insNum=n=>n==null?'—':Number.isInteger(n)?String(n):n.toFixed(1);
const insTask=(r,chat=false)=>`<a class="ins-task" href="/?task=${encodeURIComponent(r.id)}${chat?'&tab=chat':''}"><code>${esc(r.id)}</code>${esc(r.title)}</a>`;
const insEmpty=message=>`<div class="ins-empty">${message||'这段时间没有记录'}</div>`;
const insKpi=(label,value,secondary=false)=>`<div class="ins-kpi ${secondary?'secondary':''}"><strong>${value}</strong><small>${label}</small></div>`;
function insTable(head,rows,numeric=head.map((_,i)=>i).slice(1)){return `<div class="ins-table-wrap"><table class="ins-table"><thead><tr>${head.map((h,i)=>`<th class="${numeric.includes(i)?'num':''}">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((c,i)=>`<td class="${numeric.includes(i)?'num':''}">${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;}
function insSection(id,title,note,content){return `<section class="ins-card" id="${id}"><div class="ins-head"><h2>${title}</h2><p>${note}</p></div>${content}</section>`;}
function insSvg(tag,attrs,parent){const node=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);if(parent)parent.appendChild(node);return node;}
function insText(svg,x,y,text,attrs={}){const node=insSvg('text',{x,y,...attrs},svg);node.textContent=text;return node;}
function insFigure(id,width=1000,height=205,responsive=true){const box=document.getElementById(id);if(responsive)width=Math.max(240,box.clientWidth);box.replaceChildren();const svg=insSvg('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':box.dataset.label||id},box);svg.style.height=height+'px';return {box,svg,W:width,H:height,L:42,R:14,T:18,B:29};}
function insAxis(f,max,steps=4){const raw=Math.max(1,max);steps=Math.min(steps,Math.ceil(raw));const m=Math.ceil(raw/steps)*steps;for(let i=0;i<=steps;i++){const y=f.H-f.B-(f.H-f.B-f.T)*i/steps;insSvg('line',{x1:f.L,x2:f.W-f.R,y1:y,y2:y,stroke:i===0?'#c3c2b7':'#e1e0d9'},f.svg);insText(f.svg,0,y+3,insNum(m*i/steps),{'text-anchor':'start'});}return v=>f.H-f.B-(f.H-f.B-f.T)*v/m;}
function insTip(node,text,activate){const show=e=>{const tip=document.getElementById('ins-tip');tip.textContent=text;tip.hidden=false;const b=node.getBoundingClientRect();const x=e.clientX||b.x,y=e.clientY||b.y;tip.style.left=Math.max(8,Math.min(x+14,innerWidth-tip.offsetWidth-12))+'px';tip.style.top=Math.max(8,Math.min(y+14,innerHeight-tip.offsetHeight-12))+'px';};const hide=()=>document.getElementById('ins-tip').hidden=true;node.addEventListener('mousemove',show);node.addEventListener('mouseleave',hide);node.setAttribute('tabindex','0');node.setAttribute('aria-label',text);node.addEventListener('focus',show);node.addEventListener('blur',hide);if(activate){node.addEventListener('click',activate);node.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();activate();}});}}
const INS_PALETTE=['#2a78d6','#eb6834','#1baf7a','#eda100','#c8c5bb'];
const INS_GROUPS={task:'all',duration:'all'};
const insHours=h=>insDuration(h==null?null:h*3600);
const insPctKpi=n=>n==null?'—':(n*100).toFixed(1)+'<span class="ins-pct">%</span>';
const insPct=n=>n==null?'—':(n*100).toFixed(1)+'%';
const insInfo=text=>`<button type="button" class="ins-info" aria-label="统计方式" aria-expanded="false" data-method="${esc(text)}">i</button>`;
const insTitle=(label,method,extra='')=>`<div class="ins-subhead"><h3>${label}${insInfo(method)}</h3>${extra}</div>`;
const insMethod=text=>text.replace(/`([^`]+)`/g,'<code>$1</code>');
const insInsight=text=>`<div class="ins-insight"><span>Insight</span><p>${text.split(/(\b\d+(?:\.\d+)?(?:%|[smhd])?)/g).map((part,i)=>i%2?'<b>'+esc(part)+'</b>':esc(part)).join('')}</p></div>`;
function insBlock(id,title,method,insight,body,extra=''){
  return insSection(id,title+insInfo(method),extra,insInsight(insight)+body);
}
function insLegendRows(keys){return `<div class="ins-legend">${keys.map(k=>`<span><i class="${k.line?'ln':''}" style="background:${k.color}"></i>${k.label}</span>`).join('')}</div>`;}
function insXLabels(f,rows,x){rows.forEach((r,i)=>{if(i%Math.max(1,Math.ceil(rows.length/7))===0||i===rows.length-1)insText(f.svg,x(i),f.H-8,r.date.slice(5),{'text-anchor':i===rows.length-1?'end':'middle'});});}
function insStacked(id,rows,keys){
  const box=document.getElementById(id);
  if(!rows.some(r=>keys.some(k=>r[k.key]>0))){box.innerHTML=insEmpty();return;}
  const f=insFigure(id,540,210),ys=insAxis(f,Math.max(...rows.map(r=>keys.reduce((s,k)=>s+(r[k.key]||0),0)))),step=(f.W-f.L-f.R)/rows.length,x=i=>f.L+step*(i+.5);
  const defs=insSvg('defs',{},f.svg);
  rows.forEach((r,i)=>{let sum=0;const w=Math.min(14,step*.72),total=keys.reduce((s,k)=>s+(r[k.key]||0),0),left=x(i)-w/2,top=ys(total),bottom=ys(0),radius=Math.min(4,w/2,(bottom-top)/2),clip=insSvg('clipPath',{id:id+'-bar-'+i},defs);
    insSvg('path',{d:`M${left},${bottom}V${top+radius}Q${left},${top} ${left+radius},${top}H${left+w-radius}Q${left+w},${top} ${left+w},${top+radius}V${bottom}Z`},clip);
    const stack=insSvg('g',{'clip-path':`url(#${id}-bar-${i})`,class:'ins-stack'},f.svg);
    keys.forEach(k=>{const v=r[k.key]||0;if(v){const h=ys(sum)-ys(sum+v);insSvg('rect',{x:left,y:ys(sum+v),width:w,height:h,fill:k.color},stack);if(sum)insSvg('line',{x1:left,x2:left+w,y1:ys(sum),y2:ys(sum),stroke:'white','stroke-width':Math.min(2,h)},stack);}sum+=v;});
    const hit=insSvg('rect',{x:x(i)-step/2,y:f.T,width:step,height:f.H-f.B-f.T,fill:'transparent'},f.svg);
    insTip(hit,[r.date,...keys.map(k=>`${k.name}：${r[k.key]||0}`)].join('\n'));
  });
  insXLabels(f,rows,x);box.insertAdjacentHTML('beforeend',insLegendRows(keys.map(k=>({label:k.label||k.name,color:k.color}))));
}
function insRepoBars(rows){
  const box=document.getElementById('ins-repos');
  if(!rows.length){box.innerHTML=insEmpty();return;}
  const total=rows.reduce((s,r)=>s+r.done+r.doing,0),max=Math.max(...rows.map(r=>r.done+r.doing));
  box.innerHTML=rows.map(r=>`<div class="ins-repo-row"><span title="${esc(r.k)}">${esc(r.k)}</span><div class="ins-repo-track"><div class="ins-repo-stack" style="width:calc(${(r.done+r.doing)/max*100}% - ${(r.done+r.doing)/max*100}px)">${r.done?`<i style="background:#15803d;flex-grow:${r.done}"></i>`:''}${r.doing?`<i style="background:#e8930c;flex-grow:${r.doing}"></i>`:''}</div><b>${r.done+r.doing}<small>${insPct((r.done+r.doing)/total)}</small></b></div></div>`).join('');
  box.querySelectorAll('.ins-repo-row').forEach((el,i)=>insTip(el,`${rows[i].k}\ndone：${rows[i].done}\ndoing：${rows[i].doing}\n占比：${insPct((rows[i].done+rows[i].doing)/total)}`));
}
function insCalendar(rows,big){
  const box=document.getElementById('ins-calendar');
  if(!rows.some(r=>r.n)){box.innerHTML=insEmpty('这段时间没有任务活动记录');return;}
  const ramp=['#f2f1ee','#cde2fb','#9ec5f4','#6da7ec','#3987e5','#256abf','#0d366b'],max=Math.max(...rows.map(r=>r.n));
  const pad=(new Date(rows[0].date+'T00:00:00').getDay()+6)%7,weeks=Math.ceil((rows.length+pad)/7),gap=3,oy=22,ox=34,months=rows.filter((r,i)=>i&&r.date.endsWith('-01')&&Math.floor((i+pad)/7)>0).length;
  const available=box.clientWidth,cs=big?Math.max(28,Math.min(40,(available-24)/7-6)):Math.max(14,Math.min(28,Math.floor((available-ox-8-months*6)/weeks)-gap)),dayStep=big?Math.max(cs+6,(available-24)/rows.length):0;
  const positions=[];let x=ox;
  for(let w=0;w<Math.ceil((rows.length+pad)/7);w++){
    if(w&&rows.some((r,i)=>Math.floor((i+pad)/7)===w&&r.date.endsWith('-01')))x+=6;
    positions.push(x);x+=cs+gap;
  }
  const width=big?rows.length*dayStep+24:x+8,height=big?cs+62:oy+7*(cs+gap)+8,f=insFigure('ins-calendar',width,height,false);
  f.svg.style.width=width+'px';f.svg.style.maxWidth='none';f.svg.style.height=height+'px';
  if(!big)positions.forEach((px,i)=>{if(i&&px-positions[i-1]>cs+gap)insSvg('line',{x1:px-5,x2:px-5,y1:oy,y2:height-8,stroke:'#c3c2b7','stroke-dasharray':'2 3'},f.svg);});
  if(!big)for(let j=0;j<7;j++)insText(f.svg,0,oy+j*(cs+gap)+11,'周'+'一二三四五六日'[j]);
  rows.forEach((r,i)=>{
    const cx=big?i*dayStep+12:positions[Math.floor((i+pad)/7)],cy=big?24:oy+(i+pad)%7*(cs+gap),color=r.n?ramp[Math.min(6,1+Math.floor((r.n-1)/max*6))]:ramp[0];
    const cell=insSvg('rect',{x:cx,y:cy,width:cs,height:cs,rx:2,fill:color},f.svg);insTip(cell,`${r.date}\n活跃任务：${r.n}`);
    if(big){insText(f.svg,cx+cs/2,12,'周'+'日一二三四五六'[new Date(r.date+'T00:00:00').getDay()],{'text-anchor':'middle'});insText(f.svg,cx+cs/2,cy+cs/2+4,r.n,{'text-anchor':'middle',style:`fill:${r.n>max*.45?'white':'#244b76'}`,'pointer-events':'none'});insText(f.svg,cx+cs/2,cy+cs+18,r.date.slice(5),{'text-anchor':'middle'});}
    else if(i===0||r.date.endsWith('-01')){const label=Number(r.date.slice(5,7))+'月';const prior=f.svg.querySelector('[data-month-x="'+cx+'"]');if(prior)prior.textContent=label;else insText(f.svg,cx,12,label,{'data-month-x':cx});}
  });
}
function insLine(id,rows,domain){
  const box=document.getElementById(id),keys=[{key:'p50',name:'P50',color:INS_PALETTE[0]},{key:'p90',name:'P90',color:INS_PALETTE[1]},{key:'p95',name:'P95',color:INS_PALETTE[2]}];
  if(!rows.some(r=>r.p50!=null)){box.innerHTML=insEmpty('这段时间没有完成记录');return;}
  const min=domain.min,max=domain.max,lo=Math.log10(min),hi=Math.log10(max),f=insFigure(id,540,215);
  f.L=64;const x=i=>f.L+(f.W-f.L-f.R)*(rows.length===1?.5:i/(rows.length-1)),ys=v=>f.H-f.B-(f.H-f.B-f.T)*(Math.log10(Math.max(v,10**lo))-lo)/(hi-lo);
  const ticks=[.5,2,8,24,72,168,720,2160,8760].filter(v=>v>=10**lo&&v<=10**hi);
  if(min<.25)ticks.unshift(min);
  ticks.forEach(v=>{const y=ys(v);insSvg('line',{x1:f.L,x2:f.W-f.R,y1:y,y2:y,stroke:'#e1e0d9'},f.svg);insText(f.svg,0,y+3,insHours(v).replace('.0',''),{'text-anchor':'start'});});
  insSvg('line',{x1:f.L,x2:f.W-f.R,y1:f.H-f.B,y2:f.H-f.B,stroke:'#c3c2b7'},f.svg);
  keys.forEach(k=>{let path='',previous=false;rows.forEach((r,i)=>{const v=r[k.key];if(v==null){previous=false;return;}path+=(previous?'L':'M')+x(i)+','+ys(v);previous=true;insSvg('circle',{cx:x(i),cy:ys(v),r:1.8,fill:k.color},f.svg);});insSvg('path',{d:path,fill:'none',stroke:k.color,'stroke-width':2},f.svg);});
  insXLabels(f,rows,x);
  rows.forEach((r,i)=>{const width=(f.W-f.L-f.R)/Math.max(1,rows.length),hit=insSvg('rect',{x:Math.max(f.L,x(i)-width/2),y:f.T,width,height:f.H-f.B-f.T,fill:'transparent'},f.svg);insTip(hit,`${r.date}\nP50：${insHours(r.p50)}\nP90：${insHours(r.p90)}\nP95：${insHours(r.p95)}`);});
  box.insertAdjacentHTML('beforeend',insLegendRows(keys.map(k=>({label:k.name==='P50'?'P50 中位':k.name,color:k.color,line:true}))));
}
function insDonut(id,rows,value,format,tool=false){
  const box=document.getElementById(id),nonzero=rows.filter(r=>r[value]>0);
  if(!nonzero.length){box.innerHTML=insEmpty('这段时间没有可统计记录');return;}
  const slices=nonzero.slice(0,4).map((r,i)=>({k:r.k,v:r[value],color:tool?insColor(r.k):INS_PALETTE[i]}));
  if(nonzero.length>4)slices.push({k:'其它',v:nonzero.slice(4).reduce((s,r)=>s+r[value],0),color:INS_PALETTE[4]});
  const total=slices.reduce((s,r)=>s+r.v,0);box.innerHTML='<div class="ins-donut-ring"></div><ul></ul>';
  const svg=insSvg('svg',{viewBox:'0 0 96 96',width:96,height:96,role:'img','aria-label':'总计 '+format(total)},box.firstChild),circ=2*Math.PI*39;let offset=0;
  slices.forEach(r=>{const len=r.v/total*circ,c=insSvg('circle',{cx:48,cy:48,r:39,fill:'none',stroke:r.color,'stroke-width':18,'stroke-dasharray':`${Math.max(.1,len-(slices.length>1?2:0))} ${circ}`,'stroke-dashoffset':-offset,transform:'rotate(-90 48 48)'},svg);insTip(c,`${r.k}\n${format(r.v)}\n占比：${insPct(r.v/total)}`);offset+=len;});
  const center=insText(svg,48,52,format(total),{'text-anchor':'middle',style:'font-size:15px;font-weight:600;fill:#1f2329'});if(center.getComputedTextLength()>58){center.setAttribute('textLength',58);center.setAttribute('lengthAdjust','spacingAndGlyphs');}
  box.lastChild.innerHTML=slices.map(r=>`<li><i style="background:${r.color}"></i>${tool&&r.k!=='其它'?insTool(r.k):`<span title="${esc(r.k)}">${esc(r.k)}</span>`}<b>${format(r.v)}</b><small>${insPct(r.v/total)}</small></li>`).join('');
}
function insMedians(id,rows,tool=false){
  const box=document.getElementById(id);if(!rows.length){box.innerHTML=insEmpty('这段时间没有完成记录');return;}
  const max=Math.log1p(Math.max(...rows.map(r=>r.p50)));
  box.innerHTML=rows.map(r=>`<div class="ins-median-row"><span title="${esc(r.k)}">${tool?insTool(r.k):esc(r.k)}</span><div><i style="background:${tool?insColor(r.k):'#2a78d6'};width:${max?Math.max(2,Math.log1p(r.p50)/max*100):2}%"></i></div><b>${insHours(r.p50)}<small>n=${r.n}</small></b></div>`).join('');
  box.querySelectorAll('.ins-median-row').forEach((el,i)=>insTip(el,`${rows[i].k}\nP50：${insHours(rows[i].p50)}`));
}
function insWarnings(u){
  const issues=u.issues||[];if(!issues.length)return '';
  // 只列排除样本：历史缺失与父任务无独立执行是数据事实，时间顺序异常才是字段错配。
  // reopened（完成后重开未再完成即归档）仍按已完成轮次计入，不是异常，不进告警框。
  const groups=[['missing_start','历史记录缺少开始时间'],['parent_no_start','父任务无独立执行记录'],['invalid_cycle','时间顺序异常（仅有的开始晚于完成）']];
  const lines=groups.map(([kind,label])=>{const rows=issues.filter(r=>r.kind===kind);return rows.length?`<p>${rows.length} 条${label}，未计入开始→完成：${rows.map(r=>`<a href="/?task=${encodeURIComponent(r.id)}" title="${esc(r.title)}">${esc(r.id)}</a>`).join('、')}。</p>`:'';}).join('');
  if(!lines)return '';
  return `<blockquote class="ins-warning"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" role="img" aria-label="统计异常"><path d="m12 3 10 18H2Z"/><path d="M12 9v5m0 3v1"/></svg><div>${lines}</div></blockquote>`;
}
function insWeeklyMarkdown(d){
  const w=d.weekly,clean=v=>String(v??'—').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\|/g,'&#124;').replace(/[\r\n]+/g,' ').replace(/([\\`*_\[\]#])/g,'\\$1'),names={done:'完成',doing:'进行中',backlog:'待办',archived:'归档'};
  const lines=[`# 周报 ${w.start} ~ ${w.end}`,'',`仓库：${clean(d.repo||'全部')} · 共 ${w.n} 条 · 完成 ${w.done} 条 · 进行中 ${w.doing} 条`,''];
  for(const g of w.repos){lines.push(`## ${clean(g.k)} · ${g.n} 条`,'','| 项目 | 任务 | 状态 | Agent | 创建 | 完成 | 开始→完成 | 轮次 |','| --- | --- | --- | --- | --- | --- | ---: | ---: |');for(const r of g.items)lines.push('| '+[g.k+' · '+g.n+' 条 · 完成 '+g.done,r.id+' '+r.title,names[r.status]||r.status,r.tool,r.created||'—',r.done||'—',insHours(r.cycle_h),r.turns].map(clean).join(' | ')+' |');lines.push('');}
  if(!w.n)lines.push('这段时间没有任务记录','');return lines.join('\n');
}
function insExportWeekly(){
  if(!INS_DATA)return;const d=INS_DATA,blob=new Blob([insWeeklyMarkdown(d)],{type:'text/markdown;charset=utf-8'}),url=URL.createObjectURL(blob),link=document.createElement('a');
  const repo=(d.repo||'全部仓库').replace(/[\\/:*?"<>|\x00-\x1f]/g,'_');link.href=url;link.download=`Pins周报-${repo}-${d.weekly.start}-${d.weekly.end}.md`;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function insStatsKpis(s){return `<div class="ins-kpis ins-duration-kpis">${['mean','p50','p90','p95'].map((k,i)=>insKpi(['平均','P50','P90','P95'][i],insHours(s[k]).replace(/(分钟|小时|天|秒)/,'<span class="ins-duration-unit">$1</span>'))).join('')}</div>`;}
function insTop(rows,duration=false){
  if(!rows.length)return insEmpty('这段时间没有完成记录');
  return duration?insTable(['#','开始→完成','创建→完成','任务','仓库','Agent','轮次'],rows.map((r,i)=>[i+1,'<b>'+insHours(r.cycle_h)+'</b>',insHours(r.lead_h),insTask(r),esc(r.repo),insTool(r.tool),r.turns]),[0,1,2,6]):insTable(['#','任务','仓库','Agent','轮次','开始→完成'],rows.map((r,i)=>[i+1,insTask(r,true),esc(r.repo),insTool(r.tool),'<b>'+r.turns+'</b>',insHours(r.cycle_h)]),[0,4,5]);
}
function insWeeklyTable(w){
  if(!w.n)return insEmpty('这段时间没有任务记录');
  const names={done:'完成',doing:'进行中',backlog:'待办',archived:'归档'};
  return `<div class="ins-table-wrap"><table class="ins-table ins-weekly-table"><thead><tr>${['项目','任务','状态','Agent','创建','完成','开始→完成','轮次'].map((h,i)=>`<th class="${i>5?'num':''}">${h}</th>`).join('')}</tr></thead>${w.repos.map(g=>`<tbody>${g.items.map((r,i)=>`<tr>${i===0?`<th class="ins-project" scope="rowgroup" rowspan="${g.items.length}"><strong>${esc(g.k)}</strong><small>${g.n} 条 · 完成 ${g.done}</small></th>`:''}<td>${insTask(r)}</td><td><span class="ins-status st-${esc(r.status)}">${names[r.status]||esc(r.status)}</span></td><td>${insTool(r.tool)}</td><td class="ins-date">${esc(r.created)||'—'}</td><td class="ins-date">${esc(r.done)||'—'}</td><td class="num">${insHours(r.cycle_h)}</td><td class="num">${r.turns}</td></tr>`).join('')}</tbody>`).join('')}</table></div>`;
}
function insGroupControl(which){return `<div class="ins-range ins-group" aria-label="${which==='task'?'任务轮次':'每轮耗时'}分组">${[['all','全部'],['by_repo','按仓库'],['by_tool','按 Agent']].map(([key,label])=>`<button type="button" data-group="${which}" data-value="${key}" aria-pressed="${INS_GROUPS[which]===key}">${label}</button>`).join('')}</div>`;}
function insGroupTable(which){
  const d=INS_DATA.turns,group=INS_GROUPS[which],prefix=which==='task'?'':'dur_',rows=group==='all'?[{k:'全部',...d[prefix+'all']}]:d[prefix+group],format=which==='task'?insNum:insDuration;
  document.getElementById('ins-group-'+which).innerHTML=rows.some(r=>r.n)?insTable(['分组','平均','P50','P90','P95'],rows.map(r=>[`${group==='by_tool'?insTool(r.k):esc(r.k)} <small class="ins-meta">n=${r.n}</small>`,...['mean','p50','p90','p95'].map(k=>k==='p50'?'<b>'+format(r[k])+'</b>':format(r[k]))])):insEmpty(which==='task'?'这段时间没有带对话的完成任务':'这段时间没有已回复的轮次');
}
function insRates(a,kind){
  return `<div class="ins-kpis ins-rate-kpis">${insKpi('全部 · '+a[kind+'_n']+'/'+a.started_n,insPctKpi(a[kind+'_rate']))}${insKeys(a.by_tool).map(k=>insKpi(insTool(k)+' · '+a.by_tool[k][kind]+'/'+a.by_tool[k].n,insPctKpi(a.by_tool[k][kind]/a.by_tool[k].n),true)).join('')}</div>`;
}
function renderInsights(d){
  DATA.diagnostics=d.diagnostics;syncDiagBadge();
  insCloseInfo();INS_DATA=d;const c=d.count,u=d.dur,a=d.agent,t=d.turns,w=d.weekly,rangeLabel=d.range.value==='all'?'全部时间':'近 '+d.range.value+' 天',root=document.getElementById('insights');
  const count=insBlock('ins-count','任务数量','灵感不参与；子任务与普通任务同权计数。',c.insight,`
    <div class="ins-grid ins-count-grid"><div>${insTitle('doing / done 数量','doing = 当日 24:00 进行中卡数，由最早开始证据（`started_at` 或首条 `start` / `move → doing`）与 `done_at | archived_at` 区间重建；今天截至当前时刻。done = 当天完成，且 `status ∈ {done, archived}`。',`<span class="ins-meta">当前 doing ${c.doing_now} · ${rangeLabel} done ${c.done_n}</span>`)}<div class="ins-chart" id="ins-count-daily" data-label="每日进行中与完成任务"></div></div>
    <div>${insTitle('仓库维度任务数','项目归属与看板一致：优先使用远程仓库名，否则使用本地工作区名；子任务继承父任务的工作区信息，均无才为未分配。doing 取当前状态；done 取范围内 `done_at`，按合计降序。绿色为 done，橙色为 doing；整条至少 40px，每个非零段至少 12px。')}<div id="ins-repos"></div></div>
    <div>${insTitle('任务热力图','每天有活动的任务数：`start | resume | switch | move | done | delivery | milestone` 或 `say`，同任务同日去重；`maintenance | aggregate` 不算。颜色由浅到深表示活跃任务由少到多，灰色表示当天无活动。')}<div class="ins-chart ins-calendar" id="ins-calendar" data-label="每日活跃任务日历"></div></div></div>`);
  const duration=insBlock('ins-duration','任务耗时','平均与线性插值分位数；样本少于 5 时 P90 / P95 显示 —。',u.insight,`
    <div class="ins-grid ins-duration-first">${[['lead','创建 → 完成','`done_at − created`'],['cycle','开始 → 完成','同一执行轮次内 `done − start`：`start` / `move → doing` / `started_at` 开轮，`done` / `done_at` 收轮，重复绑定不开新轮，打回待办或归档中断当前轮；多轮取最后一个完成的轮次']].map(([key,label,formula])=>`<div>${insTitle(label,formula+'。曲线以完成日为锚，取该日及前 6 天完成卡的 P50 / P90 / P95，对数 y 轴；零时长落在轴下限。')}${insStatsKpis(u[key])}<div class="ins-chart" id="ins-${key}-trend" data-label="${label}七日滚动分位数"></div></div>`).join('')}<div>${insTitle('返工率','完成卡中出现过不止一轮开始（含 `move · done → doing`）的卡数 / 范围内完成卡数。')}<div class="ins-kpis">${insKpi(u.rework_n+' / '+c.done_n+' 条',insPctKpi(u.rework_rate))}</div></div></div>
    ${insWarnings(u)}
    <div class="ins-duration-breakdown ins-spaced"><div class="ins-duration-metrics">
      <div class="ins-repo-total">${insTitle('项目总耗时','完成卡 `Σ(cycle_h)` 按 `repo` 分组，前四组以外合为其它。')}<div class="ins-donut" id="ins-pie-repo"></div></div>
      <div class="ins-repo-median">${insTitle('项目单任务耗时','`P50(cycle_h)` 按 `repo` 分组，升序，条长按 `log(1 + cycle_h)`。')}<div id="ins-median-repo"></div></div>
      <div class="ins-tool-total">${insTitle('Agent 总耗时','完成卡 `Σ(cycle_h)` 按最终 `owner_tool` 分组。')}<div class="ins-donut" id="ins-pie-tool"></div></div>
      <div class="ins-tool-median">${insTitle('Agent 单任务耗时','`P50(cycle_h)` 按最终 `owner_tool` 分组，升序，条长按 `log(1 + cycle_h)`。')}<div id="ins-median-tool"></div></div>
      </div><div class="ins-duration-top">${insTitle('Top 10 耗时需求','范围内完成卡按 `cycle_h` 降序前 10，列出 `lead_h` 和全任务 `say` 数。')}${insTop(u.top,true)}</div>
    </div>`);
  const agent=insBlock('ins-agent','Agent 使用','Agent 取最终 `owner_tool`；`claude-code / claude-code-cli` 合并为 claude-cli。',a.insight,`
    <div class="ins-grid ins-agent-first"><div>${insTitle('任务数占比','`count(最早开始证据 ∈ 范围)` 按最终 `owner_tool` 分组；开始证据同耗时区块。')}<div class="ins-donut" id="ins-pie-agent"></div></div><div>${insTitle('恢复率','范围内启动任务中，出现过 `resume` 的任务占比；按最终 `owner_tool` 分列。')}${insRates(a,'resume')}</div><div>${insTitle('切换率','范围内启动任务中，出现过 `switch` 的任务占比；按切换后最终 `owner_tool` 分列。')}${insRates(a,'switch')}</div></div>
    <div class="ins-spaced" id="ins-agent-trend" style="width:min(100%,${Math.max(360,a.daily.length*56+56)}px)">${insTitle('任务数趋势 · 按 Agent 堆叠','每张卡按最终 `owner_tool` 归属，落在最早开始证据所在日。',`<span class="ins-meta">${rangeLabel}启动 ${a.started_n}</span>`)}<div class="ins-chart" id="ins-agent-daily" data-label="每日启动任务按Agent堆叠"></div></div>`);
  const turns=insBlock('ins-turns','交互轮次','轮次 = `say` 数；老卡无 say 时回退进度日志用户输入计数。',t.insight,`
    <div class="ins-grid ins-turns-layout"><div class="ins-turns-summary"><div>${insTitle('任务的交互轮次','范围内完成且有对话的卡，计算全任务 `count(say)` 的平均 / P50 / P90 / P95。',insGroupControl('task'))}<div class="ins-turn-table" id="ins-group-task"></div></div><div>${insTitle('每轮的耗时','以 `say.ts` 落在范围内筛选，取同轮最后一条 `reply.ts − say.ts`；进行中的轮不计。按仓库或最终 Agent 分组。',insGroupControl('duration'))}<div class="ins-turn-table" id="ins-group-duration"></div></div></div>
    <div class="ins-turns-top">${insTitle('Top 10 交互轮次','范围内完成且有对话的卡按全任务 `count(say)` 降序前 10。')}${insTop(t.top)}</div></div>`);
  const weekly=insBlock('ins-weekly','周报','最近 7 天（含今天），`done_at` 或 `created` 落在窗口，加上当前所有 `doing` 任务（不限开始日期）。按仓库任务数降序，组内已完成在前，按完成日倒序。',w.insight,insWeeklyTable(w),`${w.start} ~ ${w.end} · 最近 7 天 + 当前进行中 · ${w.n} 条`);
  root.innerHTML=count+duration+agent+turns+weekly;
  const exportButton=document.createElement('button');exportButton.type='button';exportButton.id='ins-export';exportButton.className='ins-export';exportButton.title='导出周报为 Markdown（最近 7 天及当前进行中任务）';exportButton.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3v12m-4-4 4 4 4-4M5 16v5h14v-5"/></svg>导出';exportButton.onclick=insExportWeekly;
  const copyButton=document.createElement('button');copyButton.type='button';copyButton.id='ins-copy-markdown';copyButton.className='ins-export';copyButton.textContent='复制';copyButton.title='复制周报的 Markdown 文本';copyButton.onclick=async()=>{const text=insWeeklyMarkdown(INS_DATA);try{await navigator.clipboard.writeText(text);copyTip(copyButton,'已复制 Markdown');}catch(_){toast('复制失败，请重试或下载 .md 文件');}};
  const actions=document.createElement('div');actions.className='ins-export-actions';actions.append(exportButton,copyButton);root.querySelector('#ins-weekly .ins-head').append(actions);
  insDrawCharts(d);
  insGroupTable('task');insGroupTable('duration');
  root.querySelectorAll('[data-group]').forEach(button=>button.onclick=()=>{INS_GROUPS[button.dataset.group]=button.dataset.value;button.parentElement.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b===button));insGroupTable(button.dataset.group);});
  insBindInfo();
  document.getElementById('gen').textContent='更新于 '+nowHMS();
}
function insDrawCharts(d){
  const c=d.count,u=d.dur,a=d.agent;
  insStacked('ins-count-daily',c.daily,[{key:'doing',name:'doing',color:'#e8930c'},{key:'done',name:'done',color:'#15803d'}]);
  insRepoBars(c.repos);insCalendar(c.calendar,d.range.value==='7');
  const values=[...u.lead_trend,...u.cycle_trend].flatMap(r=>[r.p50,r.p90,r.p95]).filter(v=>v>0),domain={min:Math.max(.001,Math.min(.25,...values)),max:Math.max(720,...values)*1.02};
  insLine('ins-lead-trend',u.lead_trend,domain);insLine('ins-cycle-trend',u.cycle_trend,domain);
  insDonut('ins-pie-repo',u.pie_repo,'h',insHours);insDonut('ins-pie-tool',u.pie_tool,'h',insHours,true);
  insMedians('ins-median-repo',u.by_repo);insMedians('ins-median-tool',u.by_tool,true);
  insDonut('ins-pie-agent',a.pie,'n',insNum,true);
  insStacked('ins-agent-daily',a.daily,insKeys(a.by_tool).map(k=>({key:k,name:k,label:insTool(k),color:insColor(k)})));
}
let INS_RESIZE=null;
addEventListener('resize',()=>{if(!IS_INSIGHTS)return;insCloseInfo();clearTimeout(INS_RESIZE);INS_RESIZE=setTimeout(()=>{if(INS_DATA&&document.getElementById('ins-count-daily'))insDrawCharts(INS_DATA);},80);});
let INS_INFO_PIN=null;
function insCloseInfo(){INS_INFO_PIN=null;document.querySelectorAll('.ins-info[aria-expanded=true]').forEach(n=>n.setAttribute('aria-expanded','false'));const tip=document.getElementById('ins-method-tip');if(tip)tip.hidden=true;}
function insBindInfo(){
  let tip=document.getElementById('ins-method-tip');if(!tip){tip=document.createElement('div');tip.id='ins-method-tip';tip.className='ins-method-tip';tip.role='tooltip';tip.hidden=true;document.body.append(tip);document.addEventListener('click',e=>{if(!e.target.closest('.ins-info')&&!e.target.closest('#ins-method-tip'))insCloseInfo();});addEventListener('scroll',insCloseInfo,{passive:true});}
  document.querySelectorAll('.ins-info').forEach(button=>{
    const show=()=>{if(INS_INFO_PIN&&INS_INFO_PIN!==button)return;tip.innerHTML=insMethod(esc(button.dataset.method));tip.hidden=false;const r=button.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;let side=r.right+8+w<=innerWidth-8?'right':r.left-8-w>=8?'left':r.bottom+8+h<=innerHeight-8?'below':'above';let left=side==='right'?r.right+8:side==='left'?r.left-8-w:Math.max(8,Math.min(r.left,innerWidth-w-8)),top=side==='below'?r.bottom+8:side==='above'?r.top-h-8:Math.max(8,Math.min(r.top-9,innerHeight-h-8));tip.dataset.side=side;tip.style.left=left+'px';tip.style.top=top+'px';tip.style.setProperty('--arrow-y',Math.max(8,Math.min(h-16,r.top+r.height/2-top-4))+'px');tip.style.setProperty('--arrow-x',Math.max(8,Math.min(w-16,r.left+r.width/2-left-4))+'px');button.setAttribute('aria-describedby','ins-method-tip');};
    const hide=()=>{if(!INS_INFO_PIN)tip.hidden=true;};button.onmouseenter=show;button.onmousemove=show;button.onmouseleave=hide;button.onfocus=show;button.onblur=hide;
    button.onclick=()=>{if(INS_INFO_PIN===button){insCloseInfo();return;}insCloseInfo();INS_INFO_PIN=button;button.setAttribute('aria-expanded','true');show();};
  });
}
async function loadInsights(){if(!IS_INSIGHTS)return;const seq=++INS_SEQ;if(INS_ABORT)INS_ABORT.abort();INS_ABORT=new AbortController();INS_PENDING=true;document.getElementById('insights').setAttribute('aria-busy','true');document.getElementById('ins-tip').hidden=true;
try{const response=await fetch('/api/insights?'+new URLSearchParams(INS_OPTIONS),{signal:INS_ABORT.signal});if(!response.ok)throw new Error('HTTP '+response.status);const data=await response.json();if(seq!==INS_SEQ)return;renderInsights(data);stampTasksVersion(data.tasks_version);INS_LAST=Date.now();return true;}catch(e){if(e.name==='AbortError')return;if(seq===INS_SEQ){document.getElementById('insights').innerHTML=insSection('ins-failed','洞察加载失败','',`<p class="ins-error">暂时无法读取数据，请重试。</p><button id="ins-retry">重试</button>`);document.getElementById('ins-retry').onclick=()=>loadInsights();}return false;}finally{if(seq===INS_SEQ){INS_PENDING=false;document.getElementById('insights').setAttribute('aria-busy','false');}}}
function initInsights(){document.body.classList.add('insights-page');document.title='Pins · 数据洞察';document.querySelector('.page-tabs a[href="/"]').removeAttribute('aria-current');document.querySelector('.page-tabs a[href="/insights"]').setAttribute('aria-current','page');const controls=document.createElement('div');controls.className='ins-controls';controls.innerHTML=`<button id="ins-repo" class="dd-trigger" type="button" aria-label="洞察仓库筛选" aria-haspopup="true" aria-expanded="false">仓库 · ${esc(INS_OPTIONS.repo||'全部')} ▾</button><div class="ins-range" aria-label="时间范围">${['7','30','90','all'].map(v=>`<button type="button" data-range="${v}" aria-pressed="${v===INS_OPTIONS.range}">${v==='all'?'全部':v+' 天'}</button>`).join('')}</div>`;document.querySelector('body>header .page-sep').after(controls);
const setRange=value=>{INS_OPTIONS.range=value;controls.querySelectorAll('[data-range]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.range===value));save();};const save=()=>{try{localStorage.setItem('pins-insights',JSON.stringify(INS_OPTIONS));}catch(_){}loadInsights();};controls.querySelectorAll('[data-range]').forEach(b=>b.onclick=()=>setRange(b.dataset.range));const repo=document.getElementById('ins-repo');
repo.onclick=async()=>{
  if(ddFor==='ins-repo'){closeDD();repo.setAttribute('aria-expanded','false');return;}
  ddFor='ins-repo';repo.setAttribute('aria-busy','true');
  try{
    await refreshRepoOptions();
    if(ddFor!=='ins-repo'||!repo.isConnected)return;
    const names=[...new Set([...(DATA.repos||[]),'未分配',...(INS_OPTIONS.repo?[INS_OPTIONS.repo]:[])])];
    const items=[['','全部'],...names.map(n=>[n,n])].map(([v,label])=>[v,esc(label)+(v===INS_OPTIONS.repo?' '+IC_CHECK:''),'']);
    openMenu('ins-repo',repo,items,INS_OPTIONS.repo,v=>{INS_OPTIONS.repo=v;repo.textContent='仓库 · '+(v||'全部')+' ▾';repo.setAttribute('aria-expanded','false');repo.focus();save();},'选择仓库',{actionMenu:true,actionLabel:'',onDismiss:()=>repo.setAttribute('aria-expanded','false')});
    repo.setAttribute('aria-expanded','true');
  }catch(_){if(ddFor==='ins-repo')closeDD();toast('⚠ 仓库列表加载失败，请重试');}
  finally{repo.removeAttribute('aria-busy');}
};
document.addEventListener('keydown',e=>{if(!IS_INSIGHTS||e.metaKey||e.ctrlKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();if(INS_INFO_PIN||document.getElementById('ins-method-tip')?.hidden===false){insCloseInfo();return;}if(ddFor){closeDD();repo.focus();return;}location.assign('/');}else if(/^[1-4]$/.test(e.key)){e.preventDefault();e.stopImmediatePropagation();setRange(['7','30','90','all'][Number(e.key)-1]);}else if(e.key==='/'){e.preventDefault();e.stopImmediatePropagation();}},true);
document.getElementById('insights').innerHTML=insSection('ins-loading','正在读取洞察','',`<div class="ins-loading"></div>`);loadInsights();}

beat();
setInterval(updateLaunchTimers,1000);
stampNavDepth();
renderPills(); // 用已恢复的筛选状态先同步渲染一次，避免胶囊先出现空白再被 load() 填上文字的闪烁
const initialDoc=readerResource(location.pathname);
if(IS_INSIGHTS){
  initInsights();
}else if(initialDoc&&initialDoc.startsWith("/local/")){
  // pins view 的临时文档没有任务上下文，正文里也不会引用任务 id，直接开阅读器。
  openDocumentView(initialDoc);
}else load().then(()=>{
  // Markdown 文档在新标签页复用看板渲染器阅读；HTML 由受控路由直接渲染，
  // 并在响应层用 CSP sandbox 隔离看板同源能力。任务库文档正文里可能引用其它任务 id，
  // 需要先拿到任务列表才能把它们渲染成可跳转链接。
  if(initialDoc){openDocumentView(initialDoc);return;}
  // 支持直接用带 ?task=p-xxxx 的链接打开：首次进页面时若 URL 带了任务 id，自动展开详情抽屉
  const tid=QS.get("task");
  if(tid){
    const q=QS.get("q")||"";
    if(q){setSearch(q);const u=new URL(location.href);u.searchParams.delete("q");history.replaceState(history.state,"",u);}
    openDetail(tid,{q});
  }
});
</script>
</body>
</html>
"""
