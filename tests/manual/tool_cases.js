// Loaded only by the isolated manual acceptance runner.
const testCases={
  local:["本机实测","展开「工具」，核对本机可用的 CLI。"],
  empty:["零个工具","标签右侧应留空。可直接创建待办，详情里工具为「未选择」。"],
  single:["仅 Codex","悬停品牌图标应显示 Codex CLI。创建待办后，在详情里核对工具。"],
  three:["三个工具","展开「工具」，依次查看 Claude Code CLI、Codex CLI、trae-cli。可以更换或清除选择。"],
  retry:["首次检测失败","先编辑标题或描述，再点「重新检测」。检测成功后应显示 Codex 图标，并保留输入。"],
  removed:["预选工具卸载","点「模拟卸载 Claude」。页面底部应短暂显示「原选工具已不可用」，表单中只剩 Codex 图标。"],
  stale:["后台刷新失败","点「模拟刷新失败」。Claude 图标旁应出现「工具检测失败」和「重新检测」。点「重新检测」后，提示消失，Claude 仍被选中。"]
};
const caseParam=new URLSearchParams(location.search).get("case");
const testCase=Object.hasOwn(testCases,caseParam)?caseParam:"local";
const originalApi=api;
let attempts=0,oldTools=null,checkedAt=0,simulateChange=false;
const noTerminal="验收看板仅用于试建待办和检查工具选择。";
api=async function(path,...args){
  if(path==="/api/launch")return {ok:false,msg:noTerminal};
  if(testCase==="local")return originalApi(path,...args);
  if(path==="/api/tasks"){
    const board=await originalApi(path,...args);
    return {...board,available_tools:oldTools||[],tool_checked_at:checkedAt,
      tool_status:oldTools?"ready":"idle",tool_ttl:300};
  }
  if(!path.startsWith("/api/agent-tools"))return originalApi(path,...args);
  const first=++attempts===1;
  await new Promise(resolve=>setTimeout(resolve,testCase==="retry"?1200:180));
  if((testCase==="retry"&&first)||(testCase==="stale"&&simulateChange)){
    simulateChange=false;
    return {available_tools:oldTools||[],tool_status:"error",tool_checked_at:checkedAt,tool_ttl:0};
  }
  const toolsByCase={empty:[],single:["codex-cli"],three:["claude-code-cli","codex-cli","trae-cli"],
    retry:["codex-cli"],removed:simulateChange?["codex-cli"]:["claude-code-cli","codex-cli"],
    stale:["claude-code-cli","codex-cli"]};
  oldTools=toolsByCase[testCase];checkedAt=Date.now()/1000;
  return {available_tools:oldTools,tool_status:"ready",tool_checked_at:checkedAt,tool_ttl:300};
};
clearStoredTaskDraft();
async function openTestDraft(){
  const body=taskDraftBody();
  if(!body||QS.has("task"))return;
  const [title,hint]=testCases[testCase];
  const panel=document.createElement("aside");
  panel.style.cssText="position:fixed;bottom:16px;right:16px;z-index:20;box-sizing:border-box;max-width:min(375px,90vw);padding:12px 16px;background:white;border:1px solid #ccd3df;border-radius:12px;box-shadow:0 3px 15px #182f4b18;font-size:13px;";
  panel.innerHTML='<label>隔离验收 <select aria-label="切换验收场景"></select></label><p></p>';
  const select=panel.querySelector("select");
  for(const [key,[label]] of Object.entries(testCases))select.add(new Option(label,key));
  select.value=testCase;
  select.onchange=()=>location.assign("/?case="+select.value);
  panel.querySelector("p").textContent=hint;
  document.body.appendChild(panel);
  const preset=["removed","stale"].includes(testCase);
  const draft={title:"验收 · "+title,desc:"这段描述可编辑，用来核对检测前后的草稿。"};
  showAddForm(body,"backlog",draft);
  if(preset){
    const button=document.createElement("button");
    button.textContent=testCase==="removed"?"模拟卸载 Claude":"模拟刷新失败";
    panel.appendChild(button);
    button.disabled=true;
    // Seed the selection through the picker so the draft starts like a newly
    // edited form. Restoring a saved draft also emits a separate recovery toast.
    await detectTools();
    const form=body.querySelector(".add-form");
    const picker=form?.querySelector("button.af-tool-pill");
    if(!picker)return;
    picker.click();
    const claude=document.querySelector('#ddMenu.show .opt[data-v="claude-code-cli"]');
    if(!claude)return;
    claude.click();
    button.disabled=false;
    button.onclick=async()=>{
      button.disabled=true;simulateChange=true;
      await detectTools(true);
      if(testCase==="removed"){
        const notice=document.querySelector("#toast.show");
        if(notice)panel.querySelector("p").textContent="刚才的页面提示：「"+notice.textContent+"」。";
      }
    };
  }
}
