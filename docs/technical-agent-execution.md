# Pins 技术方案：Agent 任务执行

> 创建于 2026-07-11 09:39，最后更新于 2026-12-16 19:39。

## 方案摘要

看板把"建立交互式 Agent 会话"和"执行任务"拆成两件独立的事：

- **全新执行**：卡片从 backlog 进入 doing（拖拽或详情页状态下拉），或 done 卡带着未读补充回到 doing，触发自动唤起并立即让 Agent 开始干活。灵感必须先转为 backlog，不能直接启动。
- **恢复 / 切换**：详情侧栏「AI 工具」组拆成「工具」「会话」两条字段行，并按对象分离动作。工具行显示当前工具图标、完整工具名称与双向箭头切换入口；切换面板只列其它工具，排除当前工具。有会话时，会话行显示可截断的 11px 会话 ID、叠在 ID 右端的复制按钮和紧接其后的「恢复」按钮；恢复直接打开当前 ID 对应的原会话，不再展开工具菜单。切换只开目标工具的空会话，恢复与切换都不自动执行任务，也不改变任务状态；doing、done 状态下都可以使用，与“全新执行”互不干扰。尚未关联工具时，工具行继续用铅笔入口选择工具；启动中、缺工具和启动失败状态不额外显示重复的工具入口。
- **默认本机恢复**：看板普通恢复和切换不为这次启动拉取任务库或预取项目分支。使用本机任务绑定、会话记录和工作目录；已有活跃写入者直接激活原窗口，缺失会话记录明确报错，不自动推断接力或新开替代会话。`board_launch_async`仍先写pending并立即返回，后台失败照常落到任务卡。
- **显式跨电脑接力**：用户明确提出接力且授权另开会话时，执行`pins launch <id> --handoff`。该入口向`/api/launch`传`handoff:true`；有原session则恢复，无本地会话时按接力逻辑新建。只有该模式同步任务库和项目分支，任务库冲突拒绝继续，断网沿用已有回退规则。同步后重读会话和工作区；新会话保留历史上下文提示。
  - **目录或分支缺失**：默认仅查本地，未完成任务缺分支时拒绝静默从主干覆盖原成果，给出显式接力或“从主干重新开始”的二次确认出口。显式接力才查origin并创建跟踪分支；已完成任务允许从主干重建。控制器兜底重建同样默认不fetch。
  - **上下文**：接力新会话的`pins start`输出已有其它会话的对话提示。任务库同步不等于复制原生Agent会话文件。
- **开工握手**：入口`SKILL.md`保留最小绑定与安全约束，原完整规则保存在`docs/agent-guide.md`，身份绑定后按动作读取。长技术文档和业务调查不再作为握手前置。`skills/pins/SKILL.md`保持便携入口的相同顺序。
- **拖拽请求**：卡片落位动画与`/api/move`并行；请求成功且工作区／工具齐全时立即进入launch，不先等待260ms动画。需要打开工作区或工具菜单时仍等待动画结束定位锚点，失败则按既有load回读状态恢复。

三条路径共用同一套终端唤起管线（worktree 定位/重建、终端 tab、权限沙箱），工具差异收敛在 `AGENT_TOOLS` 适配表。

```mermaid
flowchart LR
    A[卡片进入 doing] --> B[解析 owner_tool 与工具适配]
    B --> C[准备 worktree、trust 与 sandbox]
    C --> D[打开 Ghostty tab 或 Terminal.app 窗口]
    D --> E[首条消息显式调用 pins start]
    E --> F[绑定任务与会话]
    F --> G[重新读取描述和补充]
    G --> H[Agent 开工]
```

## 字段语义

| 字段 | 语义 | 更新时机 |
|---|---|---|
| `owner_tool` | 唯一的工具字段。任务还没建立过会话时，它是用户预设的意图；一旦真正建立会话（全新执行、恢复或重启），就代表这次会话实际使用的工具 | 创建卡片时可预选；首次建立会话的选择器选中后写回；此后每次真正建立新会话都会覆盖为解析出的具体值 |
| `session_id` | `owner_tool` 的从属字段，单值，代表当前唯一可恢复的会话标识 | 建立会话时从参数或工具环境读取；同一时刻只保留最新一个，旧值靠进度日志留痕，结构化字段不做历史 |
| `launch_state` / `launch_error` | 尚未完成 `pins start` 握手的启动状态；失败信息会持久化并驱动卡片、详情页的重试入口 | `/api/launch` 接受后写 `pending`；终端或 Agent 进程失败写 `error`；控制器未出现超过 60 秒，或控制器出现后仍长期没有握手时，由看板 watchdog 写 `error`；成功后清除 |
| `launch_controller_at` | 本次启动的终端侧控制器已经运行，可证明终端命令不是悬空或未执行 | `_agent-run` / `_codex-run` / `_traex-run` 在拉起目标 CLI 前写入；目标进程启动失败会立即覆盖为错误，`pins start` 握手时随启动状态一起清除 |
| `launch_id` / `launch_tool` / `launch_action` / `launch_at` / `launch_session` | 一次启动尝试的关联标识和现场信息；`launch_id` 用于拒绝旧尝试迟到的异步回调，`launch_session` 记录启动前的会话，用于识别新会话握手 | 每次全新执行、恢复或切换时覆盖，成功握手后随状态一并清除 |
| `worktree` / `branch` | 任务代码工作区 | 自动或手动绑定时写入 |

不再有单独的"执行工具"字段。过去 `exec_tool`（下次唤起意图）与 `owner_tool`（认领事实）并存，两个字段都叫"工具"，会让人误以为某条进展是由 `exec_tool` 指定的工具做的。现在只保留 `owner_tool`，靠生命周期自然区分"意图"和"事实"：没建立过会话之前是预设，建立会话之后就是事实，不需要两个字段互相佐证。

看板按注册顺序列出本机可执行的 CLI。第一次使用工具列表时异步探测，成功结果（包括零项）由同一服务进程共享 5 分钟。启动、恢复前再检查所选工具，历史卡片保留原工具记录。

## 工具选择的两个时机

1. **创建卡片时预选**：单工具显示品牌图标并默认使用。多工具可预选或清除，零工具也可创建待办。
2. **首次建立会话时弹框**：`owner_tool` 为空且 本机有多个可用候选时，全新执行落地会在触发入口原地弹出选择器，选中后写回 `owner_tool` 再建立会话；`owner_tool` 已有值时直接复用。详情页缺少仓库或工作区时例外：工具选择仅关联 `owner_tool`，勾选图标只在悬停候选时出现，表达「可关联」而不是多个候选已同时选中，也不显示「启动」；成功后不弹 toast。只有 doing 且工作区有效时，选择工具才直接接续全新执行。
3. **未分配工作区时补绑并启动**：拖入 doing 后若没有有效工作区且尚未建立会话，落位动画结束即打开仓库聚光选择器；仓库列表已在 `dragstart` 预取，启动语境省略“无”，空列表直接进入目录浏览器。已有/唯一工具时写入 `worktree` 后立即执行；多工具且未预选时显示两步标题，接续工具选择后建立完整执行会话。仓库步骤或工具步骤取消、仓库列表加载失败时都退回拖拽前状态，已选仓库保留。详情状态编辑和补充重开不回滚，继续使用派生的 `needs_workspace` / `needs_tool` 恢复入口。
4. **启动失败后重新执行**：卡片的「重新执行」继续打开工具选择器；详情页错误入口先展示默认展开的诊断摘要，完整日志二级展开，再把当前两个工具平铺为同权「重试 X / 切换 Y」按钮。两条路径都建立新的完整执行会话，不依赖旧 `session_id`。

## 工具适配表

| 能力 | Claude Code CLI | Codex CLI | `trae-cli` | Antigravity CLI (`agy-cli`) |
|---|---|---|---|---|
| 适配键 | `claude-code-cli` | `codex-cli` | `trae-cli` | `agy-cli` |
| Skill 首条消息（仅全新执行下发） | `/pins start --takeover <id>` | `$pins start <id>` | `$pins start <id>` | `-i "/pins start <id>"` |
| 批准策略 | 继承 Claude 设置 | 默认继承 Codex，支持显式指定 | 继承 TRAE 配置 | 继承工具配置 |
| 安全护栏 | PreToolUse guard hook | OS 沙箱 + 显式写目录白名单 | OS 沙箱 + 显式写目录白名单 | 继承用户配置 |
| worktree 准备 | 唤起前由 Pins 预建（Claude 进程 cwd 在启动时固化，会话内建 worktree 搬不动进程） | 唤起前由 Pins 在沙箱外预建 | 唤起前由 Pins 在沙箱外预建 | 唤起前由 Pins 预建 |
| 目录信任 | 由工具处理 | 仅在本机单独授权后写入 | 由工具处理 | 由工具处理 |
| 会话标识 | `SessionStart` 经 `CLAUDE_ENV_FILE` 注入 `PINS_CLAUDE_SESSION_ID` | 优先读取 `CODEX_THREAD_ID` | `_traex-run` 落盘当前 controller 的 thread 事实 | 直接读取 `ANTIGRAVITY_CONVERSATION_ID` |
| 标题 | `--name` 立即命名 + `UserPromptSubmit` hook 自动同步/旧会话阻断 + `Stop` hook 回合结束落 `✅` | Codex 原生 spinner + Pins 任务状态标题 | TRAE CLI 原生 spinner + Pins 任务状态标题 | 沿用终端默认标题 |

`traex`、`traecli` 和 `trae-cli` 都归一为规范身份 `trae-cli`；`agy`、`antigravity`、`antigravity-cli` 和 `agy-cli` 归一为规范身份 `agy-cli`。未知历史工具值原样保存，仅公开 CLI 的精确别名可以归一为对应 CLI；不自动将历史工具改成可执行 CLI。

新增工具时，只有在能定义可执行文件定位、启动参数、Skill prompt、安全策略和前置准备后，才能进入 `AGENT_TOOLS`。

### 结束任务与自动审批

交付时检查主仓状态、合并和推送结果。命令需要额外权限时，只申请当前步骤所需的权限。

Claude 新建和恢复会话均沿用工具自身的权限设置。Codex 默认继承用户审批策略。

现有 Host 宿主代理用于受限沙箱下的 Git 写入，不是审批拒绝后的备用通道；独立 worktree 则直接走 `_merge_task_worktree`。保留这些分流，不新增交付代理，也不改全局审批/沙箱默认值。

参考：[OpenAI Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)（2026-11-01 核对）。它区分沙箱与审核，说明审核可见上下文、显式拒绝后的限制及 `/approve` 的单次重试入口。

### Codex 批准策略

Pins 不再无条件传 `--ask-for-approval never`。默认值是 `inherit`：`_codex_flags`
完全省略 `--ask-for-approval`，让 Codex 按自身的用户配置、profile、宿主管理策略或
客户端默认值决定。Codex 官方配置参考把 `on-request` 定义为交互运行策略，`never`
用于非交互运行；`on-failure` 已废弃。

来源优先级从高到低：

1. `pins ui --codex-approval-policy <值>`：本次显式选择，自动重启看板 daemon，确保
   新环境从下一次启动生效。
2. `PINS_CODEX_APPROVAL_POLICY=<值>`：Pins 看板级配置，适合写入启动看板的 shell、
   LaunchAgent 或其它宿主环境。
3. 两者都没有，或值为 `inherit`：Pins 不传批准参数，继承 Codex 用户默认。

可选值为 `inherit`、`untrusted`、`on-request`、`never`。日常交互和需要 Computer
Use / MCP elicitation 的会话使用 `inherit`（用户默认已是按请求时）或显式
`on-request`；只有调用方明确确认无人值守、不允许弹出审批时才用 `never`。例如：

```bash
pins ui --codex-approval-policy on-request
PINS_CODEX_APPROVAL_POLICY=never pins ui --restart
```

看板 daemon 在跨越 Terminal.app / Ghostty 进程边界时，会把解析后的策略显式传给
`_codex-run` 控制器。全新执行与切换为空会话都调用同一份 `_codex_flags`，因此不会
出现首次启动是 `on-request`、切换后又变成 `never` 的分叉。
Codex 的 OS 沙箱仍由 Pins 单独控制（见下文 app-server 配置）；批准策略与 OS 沙箱是两个维度。

恢复远程会话时，TUI 只传恢复命令、标题与工作目录，不附加权限参数。新会话通过 `--sandbox` 指定模式；控制器使用 `_codex_app_server_flags` 传入同一模式和额外可写目录。恢复时旧线程也可能保留原有沙箱。在改变授权后，请新开会话并核验实际权限。
## 本机终端层

交互式 Agent 必须拥有真实 TTY，不能由 HTTP daemon 用普通后台 `Popen` 长期承载。Pins 通过 AppleScript 在本机终端中启动 Agent：

1. `PINS_AGENT_TERM` 显式指定 `ghostty` 或 `terminal` 时优先使用。
2. 未指定时，安装了 Ghostty 则在最前窗口最右侧创建新 tab（没有窗口则新建窗口），一任务一 tab。
3. 否则回落到 macOS Terminal.app 新窗口。
4. 目标 shell 使用 `zsh -lc`，避免加载非必要的交互式 shell 插件。

这条链路当前是 macOS 实现；其它系统需要新的终端表面适配。

## Codex 沙箱与信任

Codex 自动执行默认不关闭沙箱（`workspace-write`）。写入范围只包含：

- 任务 worktree（当前工作目录）。
- `~/.pins`（任务、资产和日志）。
- `~/.local/bin`（任务预览命令软链）。
- 仓库主目录的父目录（创建同级 worktree 和合并回主目录）。

默认没有完整权限例外。仅当用户在[本机权限配置](setup.md#本机权限)中明确列出主仓规范绝对路径，且当前目录属于该仓库登记的工作树时，Codex 和 TRAE 才请求 `danger-full-access`。同名仓库互不授权。配置不可用时回退到 `workspace-write`。

Codex 项目信任与沙箱权限分别配置。只有启用 `codex_trust` 后，Pins 才会尝试添加工作树信任项。已有配置保留。清理只处理带 Pins 标记的条目。Claude 的全局钩子需要用户主动安装，启动任务不会自动跳过权限检查。
### 网络：会话级策略可能覆盖 Pins 的显式请求

工具的网络请求仍可能受到宿主环境限制。推送失败时保留原始 Git 错误，明确区分网络故障、身份验证和合并冲突。

## Codex 常驻服务复用

默认情况下，`workspace-write` 任务先探测当前用户 `CODEX_HOME`（默认 `~/.codex`）中的 `app-server-control/app-server-control.sock`。要求本机同 UID 的 Unix socket、服务版本至少 0.178、`account/read` 可用。未满足条件、完全访问仓库或设置 `PINS_CODEX_SHARED=0` 时，沿用独立服务。Pins 不启动、升级、重启或接管常驻服务。

每个控制器保留自己的 `control.sock`。共享模式下，该入口把终端的 WebSocket 请求转给常驻服务，按线程设置工作目录、可写目录、网络访问和显式批准策略。切换空会话时还传入任务说明。控制器在转交线程结果之前核对返回的权限和目录，首次恢复还核对目标 ID。条件不符时终止本次连接，避免在未知状态下再次发送任务。

线程绑定仅使用本连接中创建、恢复和分叉请求的对应应答，不从同目录的其他会话推断。恢复等待目标线程确认，停留在 CLI 更新提示不算成功。新任务仍需 `pins start` 握手。工具通过 `CODEX_THREAD_ID` 与实例的线程文件识别控制器。退出只回收本地连接和实例目录。独立服务仍使用原有进程归属检查和清理流程。

## 任务启动与绑定

终端启动只是链路的开始。Agent 进入会话后必须：

1. 显式执行 Pins Skill 的 `start <id>` 流程，把工具、会话、worktree 和分支绑定到任务；同一时刻把 `session_id` 一并写入进度日志（例如 `工具: start · session=xxx`），即使这个字段之后被新会话覆盖，历史仍然可从进度日志追溯。
2. 重新读取任务的描述和补充，避免错过唤起期间的新输入。
3. 按任务内容真正开工，不得把 `pins start` CLI 成功当成任务已执行。

Claude 的会话所有权是单值，不允许普通 `pins start` 在两个活会话之间来回抢占：

```mermaid
flowchart LR
    A[Claude SessionStart] --> B[读取官方 session_id]
    B --> C[写入 CLAUDE_ENV_FILE]
    C --> D[后续 Bash 与 pins 获得 PINS_CLAUDE_SESSION_ID]
    D --> E[pins start task-id]
    E --> S{当前会话是否已持有别的任务}
    S -->|"是，且没传 --switch"| S1[拒绝并给出出口：<br/>pins launch id 或看板拖入进行中另开会话，<br/>或 pins start id --switch 改持]
    S -->|"否，或已传 --switch"| F{任务 session_id}
    F -->|为空或等于当前 session| G[正常绑定并进入 doing]
    F -->|属于其它 session| H{是否显式 takeover}
    H -->|否| I[拒绝绑定并提示接管命令]
    H -->|是| J[把任务 session_id 改为当前 session]
    J --> K[提醒关闭旧终端]
    K --> L[旧托管会话下一条 prompt 被阻断]
```

绑定前还有一道反向闸门：**一个会话同一时刻只持有一个任务**。当前会话已经绑在别的任务上时，裸 `pins start <id>` 直接拒绝，并给出两条出口——用 `pins launch <id>` 或把目标任务从看板拖进「进行中」另开会话（另开一个终端 tab），或者显式 `pins start <id> --switch` 让当前会话改持，旧卡只解除会话绑定、状态和 worktree 不变。这道闸门管的是「会话 → 任务」，下面的接管判断管的是「任务 → 会话」，两者方向相反、互不替代。

接管不会远程杀死旧 Claude 进程：Claude 没有提供安全终止另一个交互会话的 API。旧会话也不会自动反抢；只有用户在那个会话再次显式执行 `--takeover`，所有权才会再次变更。Pins 看板的新建/重新执行入口带 `--takeover`，因为点击该入口本身就是显式选择新会话。恢复原 session 不需要接管。

通过 Pins 看板恢复 `session_id` 时，`SessionStart` hook 会重新注入环境变量；仍然开着、但没有 `PINS_CLAUDE_SESSION_ID` 的会话不能可靠绑定任务，`pins start` 会要求关闭后从 Pins 恢复或新开。任务卡是唯一真相源，hook 需要反查时直接按 `session_id` 扫任务。运行时不维护 Claude 会话索引，不读取 transcript，也没有索引迁移、过期时间或 GC。

```mermaid
sequenceDiagram
    actor User as 用户
    participant Board as Pins 看板
    participant Claude as Claude Code
    participant Hook as SessionStart Hook
    participant Env as CLAUDE_ENV_FILE
    participant Task as Pins 任务卡

    User->>Board: 全新执行任务
    Board->>Claude: 注入 PINS_TASK_ID 并启动
    Claude->>Hook: SessionStart(session_id)
    Hook->>Env: 写入 PINS_CLAUDE_SESSION_ID
    Board->>Claude: /pins start --takeover task-id
    Claude->>Task: 绑定 session_id 并进入 doing
    Claude->>Task: 执行中持续写进展
    User->>Claude: 明确要求结束任务
    Claude->>Task: pins done 通过交付门禁
    Claude-->>User: 输出最终总结
    Hook->>Task: 下一次正常 prompt 重读状态
    Hook-->>Claude: 同步完成标题
```

### 从别的会话启动任务：`pins launch`

AI 在任务 A 的会话里代用户建了任务 B，用户同意开工时，B 不能在 A 的会话里 `pins start`，而要在独立新会话里执行。`pins launch <id> [--tool <工具>]` 是这件事的正式 CLI 入口，语义与看板把卡拖入「进行中」完全相同：

```mermaid
flowchart LR
    A[pins launch B] --> V{本地校验}
    V -->|idea / 归档 / 调用方自己持有 / 已在执行 / 启动中| X[报错退出，不改任何字段]
    V -->|缺工作区 / 工具无法确定| X
    V -->|通过| M{主看板 8787 可用}
    M -->|隔离任务库 / 受限沙箱 / 端口不可用| X
    M -->|可用| D[POST /api/move doing]
    D --> L[POST /api/launch execute + tool]
    L --> T[看板预建 worktree、开新终端 tab、新会话执行 pins start B]
```

- **启动只委托给主看板**：CLI 不在自己进程里直接唤起终端。看板 daemon 是唯一有完整能力的启动宿主（沙箱外、持有 inflight 去重与 launch watchdog），CLI 自己唤起会在受限沙箱里失败，也会在进程退出后丢掉启动失败回执。主看板不在跑时沿用 `_ensure_main_board()` 自动拉起；隔离任务库、阻断型沙箱或端口被占用时明确报错，提示在普通终端运行 `pins ui` 后重试。
- **工具**：`--tool` 优先，其次任务 `owner_tool`，最后是调用方当前会话的工具；桌面端值按品牌回落到可唤起的 `-cli` 入口（未知历史值不顶替公开 CLI）。
- **不碰调用方会话**：命令只读调用方的 `CODEX_THREAD_ID` / `PINS_CLAUDE_SESSION_ID` 用来拒绝「为自己持有的任务另开会话」，不写调用方任务的任何字段，也不同步标题。
- **输出**：启动是异步的，命令在看板接受启动请求后打印「启动中」、工作区与任务详情链接；新会话执行 `pins start` 后 session 才落卡，用 `pins show` 查看。启动失败与拖卡一样写入 `launch_error`，在详情页「启动失败」面板可见。
- AI 调用 `pins launch` 前必须征得用户同意，且不得直接 curl `/api/move`、`/api/launch` 代替这条命令。

## 终端标题

会话标题由任务状态、AI 原生会话名、TUI 的 OSC 动态标题和终端应用覆盖四层组成。标题结构、Claude / Codex 分通道链路、Ghostty / Terminal.app 差异、完成态边界与安全退化规则统一见 [Pins 技术方案：AI 会话标题](technical-session-title.md)。本节只保留与 Agent 执行控制器直接相关的实现约束。

- Pins 唤起 Claude Code CLI 时直接传 `--name "⏳ 任务标题（p-id）"`，并通过 `--settings` 注入 session-local `SessionStart`、`UserPromptSubmit` 与 `Stop` hooks；依次负责环境变量、标题与旧会话阻断、回合结束后落 `✅`。
- 安装全局 Claude hooks 后，手动启动的 CLI 和 Desktop 会话也可使用共享钩子。启用方式见[安装指南](setup.md)。
- `SessionStart` 从官方 hook 输入取得 `session_id`，写入官方 `CLAUDE_ENV_FILE`，让后续 Bash/pins 子进程读取 `PINS_CLAUDE_SESSION_ID`；已绑定 session 在恢复时还会注入 `PINS_TASK_ID`，托管新会话则由看板从进程启动边界直接注入 task id。切换工具的空会话额外携带本次 `PINS_LAUNCH_ID`，hook 校验任务卡仍是同一次 pending restart 后，原子更新 `owner_tool` / `session_id` 并清除启动状态。这里不读取 transcript。
- `UserPromptSubmit` 遇到 `pins start <id>`（兼容 `/pins`、`$pins`）时，在 prompt 进入模型前立即返回 `hookSpecificOutput.sessionTitle=⏳ 任务标题（p-id）`。session 已绑定后，每次正常提交 prompt 都重读任务状态，将 doing/done 分别同步为 `⏳` / `✅`；若任务已经显式接管到另一个 session，则对旧会话返回 `decision=block`。普通标题同步不注入上下文；只有获准的显式接管会额外提醒模型在完成绑定后把旧会话处置方式告诉用户。
- 非 Pins 会话既没有明确 `pins start` prompt，也没有任务 session 绑定，hook 只返回空对象，不修改标题。hook 通过 `_persistent_hook_command()` 指向仓库主 worktree 的 `pins.py`，不会捕获任务预览路径。替换旧 Pins hook 时，同组其它命令、matcher 与附加字段保留。源码接入见 [安装说明](setup.md)。
- Claude Code 目前没有任意时刻向正在空闲的 TUI 推送会话标题的外部接口：若任务在空闲期间转为 done，标题在下一次用户正常提交 prompt 时自动补齐，不伪造输入来换取“即时”。
- Codex TUI 保留原生 `spinner`，仅用于表示当前 turn 正在执行；Pins 生命周期状态由 thread name 表达。
托管会话通过控制器记录确认归属。仅向当前任务的控制器写入标题，避免影响其他会话。工具提供原生运行状态时，不用持久标题覆盖它。Claude 的完成标记在 Stop 事件后写入；旧会话缺少事件时由回退机制处理。
## 会话建立与失败恢复路径

Pins 严格区分"建立会话"和"执行任务"：只有全新执行会自动让 Agent 开始干活，恢复和重启只是打开一个空会话。

恢复前的 Git 分支检查和分支切换失败时，诊断保留失败操作、工作区、退出码与原始输出，不能统一判定为工作区不可用。明确命中 Xcode 未接受许可的错误时，摘要显示“Xcode 许可协议尚未接受”，并提示用户在终端运行 `sudo xcodebuild -license`、审阅并接受后再恢复。失败消息首段作为面板摘要，空行后的工作区、退出码和原始输出只进入完整日志，避免技术细节挤掉处理指引。摘要与完整日志继续使用既有 `launch_error` / `launch_log_b64` 通路，不增加状态字段；已记录的历史错误不会凭空补写原始原因。

| 路径 | 触发方式 | 门槛 | 建立后是否自动执行任务 | 是否改变 `status` |
|---|---|---|---|---|
| 全新执行 | backlog 拖入 doing 或在详情页改为 doing；done 卡带未读补充回到 doing | done 卡要求存在未读补充；idea 必须先转为 backlog | 是——首条消息注入 `pins start <id>`，Agent 立刻读描述/补充开工 | 是，变为 doing |
| 恢复 | 详情页会话行的「恢复」按钮 | `owner_tool` 品牌是 Codex、Claude Code 或 trae-cli，且任务记录了 `session_id` | 否——只重新打开原会话 | 否 |
| 切换 | 详情页工具行双向箭头面板中的其它工具 | 任务曾经建立过会话；doing、done 状态都可用 | 否——只新建一个空会话，不带原上下文；新 session 握手后只更新会话绑定 | 否 |
| 重新执行 | 启动失败卡片的工具选择，或详情失败面板的「重试 X / 切换 Y」 | `launch_state=error`；不要求 `session_id` | 是——重新注入 `pins start <id>` 并等待新会话握手 | 否，任务已经是 doing |

**切换出的空会话会被告知绑定了哪张卡**。会话绑定由控制器 / hook 在旁路完成，模型本身并不知情；用户问「当前任务进展」时曾被误解成汇总全部 Pins 任务。现在三个工具在切换空会话开场注入同一段任务身份（`_switch_session_context`）：当前绑定 `<id>《标题》`、这是空会话不要自动执行、「当前任务」指这张卡、接手前先 `pins show <id>`。不注入描述全文，任务内容以 `pins show` 的最新版本为准。

| 工具 | 注入方式 |
|---|---|
| Claude Code | `SessionStart` 在切换握手成功（`switched`）时返回 `hookSpecificOutput.additionalContext`；已绑定会话在 `/clear`、compact 后给一句简短提示，`resume` 不重复注入，未绑定会话仍输出 `{}` |
| Codex CLI | `_codex-run --empty` 在共享模式下按线程传入 `developerInstructions`，在独立模式下给 app-server 追加 `-c developer_instructions=...`：TUI 经 `--remote` 新建 thread 时不传 `developerInstructions`，取 app-server 配置默认值（实测 0.155.1，真实 TUI 新建的 thread 首条 developer 消息即为该文本） |
| TRAE CLI | `_traex-run --empty` 同构处理（0.205.1 `config/read` 回显该配置项） |

Codex / TRAE 控制器的会话环境同时补上 `PINS_TASK_ID`。全新执行已有 `$pins start` 首条消息、恢复的历史里已有任务上下文，这两条路径不注入。

恢复和切换解决的是"回到这个任务的工作区，用某个工具开一个交互式会话"，不等同于"重新执行任务"。正常任务通过拖拽或详情页状态下拉进入 doing 正式开工；只有已经进入 doing、但首次启动未建立会话的错误卡，才额外显示「重新执行」作为原地恢复入口。

### 恢复

- 显示条件：`owner_tool` 归一化到品牌（忽略 `-desktop` / `-cli` 等端后缀）后是 Codex、Claude Code 或 trae-cli，且任务记录了 `session_id`。
- 恢复固定使用对应品牌的 CLI 变体去 `--resume`，即便当初是用 Desktop 应用认领的——Desktop 应用不提供命令行续接能力。
- **Claude 原进程仍开着时不要重复点恢复**：当前恢复入口不会终止、聚焦或抢占原进程，而是再启动一个 `claude --resume <同一个 session_id>`。任务所有权没有变化，两个前端都被视为同一 session，接管 hook 不会阻断其中任何一个；Claude 官方只定义了按 ID 恢复，没有承诺同一 session 的两个交互进程可安全并发写入，因此只能使用一个窗口，误点后关闭新开的重复窗口。
- 按钮文案带工具名（例如"使用 Codex CLI 恢复会话"）；恢复成功后 `owner_tool` 覆盖为实际用于恢复的 CLI 值。
- 恢复没有新的 start 握手。进程必须活过启动观察窗口才记录成功。
- **恢复失败的归因只在失败之后做，绝不预先拦截**：`_resume_bootstrap_error` 在进程已经失败时才查 `~/.claude/projects/<cwd-slug>/<session>.jsonl`。找不到记录说明这是个从未提交过输入的空会话（切换工具开出空会话后直接关掉就会留下这样的 `session_id`），错误文案直接点明并引导改用「重新执行」或切换工具；找到记录则回落到「Agent 在恢复的启动阶段退出（退出码 N）」。这条路径故意不做启动前预检——Claude 换存储位置只会让归因回落成通用文案，不会把本来能成功的恢复拦下来。
- **Codex 活跃写入者**：同一 thread 只能有一个活跃写入者。检测到占用时优先激活原窗口。

  占用判据是 **rollout 文件上有没有可写 fd**（`_codex_thread_active_writer`，`lsof -nP -F pcfa <rollout>`），因为这是对两种入口都成立的唯一事实：托管会话的写入者是控制器起的 app-server（实测 fd `61u`），手工 `codex resume` 则是 codex 进程自己；只看 Pins 控制器 socket 会漏掉后者。只读打开不算写入者（实测第三方工具 example-observer 以 `12r` 跟读 rollout），否则会把本来能成功的恢复也拦下来。判据没有任何持久状态或超时：会话一关，fd 随进程释放，下一次点恢复立刻放行。

```mermaid
flowchart LR
    A[用户点击恢复 Claude 会话] --> B{原 Claude 进程是否仍在使用}
    B -->|否| C[启动 claude --resume 同一 session_id]
    C --> W{bootstrap 阶段是否存活}
    W -->|"退出"| X[恢复失败：按退出码归因<br/>空会话无对话记录则提示改用重新执行]
    W -->|存活| D[SessionStart 重新注入环境变量]
    D --> E[继续原会话]
    B -->|是| F[再启动一个相同 session_id 的前端]
    F --> G[不会中断、聚焦或接管原进程]
    G --> H[关闭重复窗口，只保留一个前端]
```

- **Codex 新任务启动**。普通执行使用独占服务时，控制器显示启动提示，服务就绪后直接启动 TUI。后台取同目录顶层会话与本服务已加载会话的交集，用于提前命名。正式绑定仍等 `pins start`。此路径省去启动前的 `thread-baseline` 查询，切换空会话与恢复仍保留快照。
- **Codex 恢复会 fork 出新 thread id**：Codex 在恢复的 TUI 里提交首条新消息时，不续写原 rollout，而是 fork 一个新 thread（新 rollout 的 `forked_from_id` 指向原 id），此后对话全部落在新 id 下。使用独立服务时，`_codex-run --resume` 的控制器因此在整个会话期间保持对同 cwd `thread/list` 的低频轮询（2 秒），出现基线（启动前快照 + 原 session id）以外的新顶层 thread 即视为本会话的延续：立即把任务 `session_id` 重绑到新 id、命名新 thread，并在进度日志落一条 `resume · 会话延续为新 thread：<新>（原 <旧>）`。这样下一次恢复才会拉起含最新对话的 fork，而不是回到 fork 前的旧会话。基线快照失败时，fork 监视会把首次成功列出的 threads 全部当作既有会话再开始监视，避免把恢复前就存在的旧 thread 误判成延续。

#### 脱管 fork：用户自行恢复的会话

上面的控制器只覆盖 Pins 自己唤起的恢复窗口。用户直接在 Codex CLI/Desktop 里 `codex resume`（或从历史列表点开）同样会 fork，但此时没有任何 Pins 进程在旁监视，任务 `session_id` 仍停在 fork 前的旧 thread；下一次从看板恢复自然打开旧对话，用户看到的就是"验收过的记录不见了"。fork 关系只能从 rollout 首行的 `forked_from_id` 读取——app-server `thread/list` 虽然有 `forkedFromId` 字段，实测恒为 `null`，不可作为判据。因此在控制器之外补两条自愈路径：

- **会话内自愈（前向）**：`pins note` / `pins desc` / `pins done` 执行时，若 `CODEX_THREAD_ID` 与任务 `session_id` 不同，就沿当前 thread 的 `forked_from_id` 链向上查；只有确认它是任务原 session 的 fork 后代才重绑（`_codex_adopt_current_thread`）。这条限制保证"在 A 任务的会话里给 B 任务记 note"不会把 B 误绑到 A 的 thread 上。只要用户在脱管 fork 里执行过任何一条任务级 pins 命令，绑定就已经跟上，不必等到下次恢复。
- **恢复前重定位（后向兜底）**：`_codex-run --resume` 在拉起 TUI 前扫一次 `~/.codex/sessions`，分两步把任务 `session_id` 落到 fork 树上真正在用的 thread（`_codex_advance_resume_session`）：先用 `_codex_resume_anchor` 沿 `forked_from_id` **向上**退回一个自己真有过对话的祖先，再用 `_codex_fork_successor` 从那里**向下**找最新的延续 thread；命中才重绑并恢复。向下推进落 `resume · 恢复前已推进到会话延续 thread：<新>（原 <旧>）`，只发生了向上退回时落 `resume · 恢复前已退回真实对话 thread：<新>（原 <旧> 是没有新对话的空壳 fork）`。

  向上退回这一步是必需的：控制器在 fork 刚出现、用户还没说话时就会重绑，用户随后一句话没说就离开，任务 `session_id` 就永久停在这个空壳上——只向下找的话空壳没有任何子 fork，自愈完全失效，真正在干活的兄弟分支再也接不回来。

- **控制器绑定**：重绑前确认会话归属和新用户消息，避免旧控制器覆盖已更新的绑定。

##### 判据：什么算"这个 thread 自己的对话"

fork 的 rollout 可能重放父线程历史并改写时间戳，不能单靠时间排序认定新线程接收过用户输入。

因此判据是内容而不是时间（`_codex_thread_new_user_ts`）：重放段一定是**父 thread 用户消息的前缀**，逐条比对内容指纹跳过这段前缀，剩下的才是本 thread 自己的新对话，它们的时间戳也才是真实的、可用来在兄弟之间排序。没有新对话的 fork 一律不算延续。父 rollout 已被清理时无从判定重放段，按"全是新对话"处理——宁可多推进一次 fork，也不要把有真实对话的分支误杀成空壳。同理不用文件 mtime 或 `updatedAt`：它们会被 Pins 自己的 `thread/name/set` 写入带偏。

rollout 首行内嵌几十 KB 的 `base_instructions`，所以元数据只读首行前 64KB 并正则取 `id` / `forked_from_id` / `cwd`，不做完整 JSON 解析；用户消息则逐行扫全文，只对含 `"user_message"` 的行做 JSON 解析（其余几 MB 模型输出直接跳过），正文只留 sha1 指纹，结果按 (路径, 大小, mtime) 缓存，同一棵 fork 树里反复比较的父 thread 不重复扫盘。

### 重启

- 显示条件：任务曾经建立过会话（有 `worktree`，状态历史上进入过 doing）；doing 和 done 状态下都可以使用。
- 候选取自本机可执行的 CLI，排除 `owner_tool` 当前对应的那个；每个候选直接成为会话操作菜单里的一条「使用 … 重启会话」，与恢复入口并列。
- 看板先保存 `launch_state=pending`、目标工具和本次 `launch_id`，旧 `owner_tool` / `session_id` 在握手前保持不变。Codex controller 发现新 thread，或 Claude `SessionStart` 收到官方 `session_id` 后，只有本次 `launch_id` 仍匹配 pending restart 才把目标工具和新 session 作为一对写回。终端或 CLI 仅仅 spawn 成功不算切换成功。
- 新工具完成握手后，仍存活的旧 Codex controller 一旦看到任务已经绑定到非 Codex 工具，就结束自己的任务同步职责，不能把映射抢回旧 thread。
- 恢复会话遵循各工具的权限配置。Claude 沿用用户设置，Codex 不在恢复命令中传权限覆盖参数。
- worktree 若已被 `pins done` 合并清理，按既有的确定性约定原址重建后再唤起，与全新执行、恢复共用同一段重建逻辑。

```mermaid
sequenceDiagram
    actor User as 用户
    participant Board as Pins 看板
    participant Task as Pins 任务卡
    participant Claude as Claude Code
    participant Hook as SessionStart Hook

    User->>Board: 从 Codex 切换到 Claude
    Board->>Task: pending restart + launch_id<br/>保留旧 Codex 绑定
    Board->>Claude: 启动空会话<br/>注入 task_id + launch_id
    Claude->>Hook: SessionStart(new session_id)
    Hook->>Task: 校验 task_id + launch_id + 目标工具
    alt 仍是本次 pending restart
        Hook->>Task: 原子写入 Claude owner/session<br/>清除 launch_* 并记录成功
    else 旧回调或普通会话
        Hook-->>Task: 不修改绑定
    end
```

## 启动速度埋点

「全新执行 / 恢复 / 切换」每次启动尝试在终点（成功握手、失败或超时）向 `~/.pins/.logs/ui.log` 写一条 `launch-timing`，用于事后分析启动慢在哪一段：

```text
launch-timing id=p-demo scene=new tool=claude-code-cli result=ok total=14.2s prep=0.8s term=0.6s ready=12.8s
```

| 字段 | 含义 |
|---|---|
| `scene` | `new` 全新执行（拖入进行中 / 重新执行 / `pins launch`），`resume` 恢复，`switch` 切换工具 |
| `result` | `ok` 成功，`fail` 失败或超时，`activated` 恢复时原会话仍开着、只把窗口切到前台 |
| `total` | 看板收到 `/api/launch` 请求 → 会话可用 |
| `prep` | 请求 → 写入 pending 准备开终端：拉任务库、重建 / 预建 worktree、改绑 Claude 续写副本 |
| `term` | 开终端 tab → 终端侧控制器跑起来（osascript 本身的耗时另见同 id 的 `agent-osascript`） |
| `ready` | 控制器 → 会话可用：全新执行是 `pins start` 绑定，切换是新会话握手，恢复是 TUI 进程起来 |

- 负载采集不进入启动或握手关键路径：终端 worker 在开终端结束、释放在途占用后，单独写 `agent-launch-load id=… launch=… sample=… load=…`。`sample` 使用单调时钟记录采集耗时；空结果写 `load=unavailable`。这是终端操作结束后的采样，不代表点击瞬间的负载。
- `agent-launch` / `agent-resume` / `agent-restart` 增加 `launch` 关联标识、`prepare`（进入启动函数到准备写 pending）、`pending_write`（任务写盘）耗时；`agent-terminal-spawn` 记录同一标识下的 `worker_wait`（线程调度）、`argv`（终端命令生成）、`spawn`（创建终端进程）耗时，全部使用单调时钟。`agent-osascript` 的 `dur` 保留线程等待到终端操作结束的口径。这样可区分开 tab 前的延迟与终端自身耗时，无须新增任务字段。
- 全部由任务卡上已有的瞬时启动字段推出，只新增一个随 `launch_*` 一起清除的 `launch_req_at`（请求到达的 epoch 秒），不另建存储。
- 恢复以「进程活过确认窗口（普通 CLI 8 秒，Codex 20 秒）」判定成功，这段固定等待从终点扣除，`ready` 反映 TUI 真正起来的时间；Codex 恢复没有控制器回执，`term` 记 `-`，`ready` 从开终端算起。
- 切换到空会话的工具若要等用户首条输入才能列出 thread（TRAE CLI），`ready` 会包含这段等待，分析时按工具区分。
- 同步校验失败（缺工作区、缺 CLI）发生在写入 pending 之前，不记 `launch-timing`，原因见 `agent-launch-fail`。
- 已有的 `agent-launch` / `agent-resume` / `agent-restart`（请求）、`agent-osascript`（开终端）、`agent-controller-ready`、`agent-handshake` 保持不变；`launch-timing` 是把它们串成一行的汇总。

快速汇总：

```bash
grep launch-timing ~/.pins/.logs/ui.log* | grep -o 'scene=[a-z]* .*ready=[0-9.s-]*'
```

## 失败与退化

- 目标 CLI 不存在时，不打开终端；错误写入任务 frontmatter，卡片和详情页持续展示并允许换工具重新执行。候选列表本身不做本机安装探测。
- `/api/launch` 只代表请求已接受，任务先进入 `launch_state=pending`。AppleScript、终端内控制器或目标 CLI 启动失败时，错误同时写入任务和 `~/.pins/.logs/ui.log`，不再只留在终端 stderr。
- `pending` 使用两阶段超时。终端侧控制器在 60 秒内没有出现（可用 `PINS_AGENT_LAUNCH_TIMEOUT` 调整，最小 5 秒），说明脚本可能悬空或终端命令没有执行；控制器已经出现、但注入的 `pins start` 仍未完成时，改用 600 秒握手上限（可用 `PINS_AGENT_HANDSHAKE_TIMEOUT` 调整）。这样 Codex thread 已建立、初始 prompt 仍在处理时不会被 60 秒门限误报为启动失败，同时真正卡死的会话仍会得到可重试错误。两类超时回写都校验 `launch_id`，不会覆盖成功握手或更新的一次重试。
- `launch_state=error` 的卡片统一临时展示在「进行中」列，便于直接发现并点击重试；这只是看板归列，不修改任务真实生命周期（例如恢复失败的 `done` 任务仍保持 `done`）。失败角标存在时隐藏同卡的「新补充」徽标，避免同时出现两个行动信号；补充内容不丢失，启动错误清除、卡片回到真实完成列后照常显示。
- Claude Code 等普通 CLI 由 `_agent-run` 作为轻量父进程承载；Codex 继续由 `_codex-run` 管理 App Server。两者都继承真实 TTY，并在全新执行或切换进程退出时检查相同 `launch_id` 是否仍为 pending：全新执行仍未经过 `pins start` 时写成「未建立任务会话」，切换仍未经过新 session 握手时写成「未建立切换后的新会话」。
- **Codex 账号路由超时重试**：直接运行 Codex CLI 可能复用常驻服务。Pins 回退到独立 app-server 时，首次 `account/read` 可能等待约 15 秒后超时。若 TUI 在启动观察期内以退出码 1 结束，且末行明确为 `account/read` 的 `workspace routing discovery timed out (code -32603)`，控制器会检查原启动仍为 pending、会话未变、尚未记录本次 thread 且服务存活，然后以相同参数重连同一服务一次。保留原权限、工作目录及启动标识。重试期间不写入失败，最终仍按原握手或恢复规则结算。持续超时、取消或其他错误不会循环重试。
- **Codex 原始启动错误透传**：`_codex-run` 对本次 TUI 的 stderr 做终端转发，标准输入、标准输出和控制终端保持原连接；stderr 原为 TTY 时使用 PTY 保留 `isatty` 和窗口尺寸（随 `SIGWINCH` 同步），非 TTY 时使用 pipe。仅在内存保留最后 20 KB，进程结束后回收，不从共享日志猜测任务归属。非零退出且尚未完成启动握手时，将中文摘要和去除 ANSI 控制序列的原始错误交给现有 `_fail_launch`，复用 `launch_error` / `launch_log_b64` 展示在卡片、详情和诊断面板；新建、重新执行与恢复共用此链路。`workspace routing discovery timed out` 提示“读取账号信息时，工作区路由发现超时，请检查网络和代理设置”，不能仅凭超时断言代理服务失效；未知错误保留原文和退出码，无输出时明确说明。正常退出但未绑定会话仍报告握手失败，已绑定会话后的退出不倒写启动失败。
- 新的重试会覆盖 `launch_id`；旧终端迟到的失败回调因 token 不匹配被忽略，不能把新会话重新打回错误态。
- Codex 环境缺少 `CODEX_THREAD_ID` 时，任务绑定回落到 worktree 和分支定位。

### Codex 控制器退出与孤立实例回收

使用独立服务的 Codex 控制器在 app-server 的 Unix socket 就绪后，于同一实例目录写入 `owner.json`：记录控制器与服务的 PID、UID、启动时间、可执行文件，以及服务的规范化工作目录。已有 `thread` 文件继续保存本实例的线程事实；回收不读取任务卡当前的 `owner_tool` 或 `session_id`，因此切换工具不会使旧实例丢失归属依据。

控制器捕获 SIGHUP / SIGTERM，统一进入退出收尾：先结束仍存活的 TUI，再停止 watcher、app-server 和已核验归属的后代，最后清理实例目录。清理期间忽略重复退出信号，结束后恢复原处理器。原有 SIGINT / Ctrl+C 仍交给前台 TUI，保留原来的等待及终端输入排空逻辑。

控制器另启动实例专属的 `_codex-reap` 监护进程。它只持有匿名管道读端，写端只由控制器持有，服务与 TUI 不继承。控制器存活时监护进程阻塞等待 EOF，不轮询、不建立网络连接；正常退出或 SIGKILL 都会关闭写端。收到 EOF 后，每 5 秒尝试一次保守回收，实例目录消失或已完成回收后退出。显式 `pins gc runtime`、`pins gc worktrees` 和真实任务库的异步 worktree 清理 worker 也会复用相同门禁；普通 CLI 不增加全局补扫。

孤立实例必须同时满足以下条件才会收到信号：

- 控制器 PID 确实已不存在；UID 与服务 PID / 启动时间 / 可执行文件均与记录一致。
- 服务没有外部 Unix socket 客户端。macOS 的服务内部 socket pair 只有在两个端点都属于服务本体时才忽略；接受连接后重复出现的 listener 路径也按客户端占用处理；无法读取或解释的结果视为仍被占用。
- 通过服务自身的 `thread/loaded/list` 和 `thread/read` 核验全部已加载线程空闲，所有回合均已结束；分页、未知状态和协议错误均保留实例。
- 查询结束后再次核验客户端和控制器状态，服务 cwd 与记录一致。
- 后代均能沿服务进程的父子链核验，且为同用户的 `codex-code-mode-host`；存在未知后代或执行中的工具时不回收。

每次发送 SIGTERM 或升级 SIGKILL 前重新核验身份，避免 PID 重用误伤；不按进程名批量结束，也不向整个进程组发信号。缺少 `owner.json` 的历史实例、身份不符及活跃实例继续保留。保留事件记为 `codex-orphan-retained`，成功核验后的回收记为 `codex-orphan-recovery`。监护进程成功回收后派发既有 worktree 清理 worker；任务状态不变，目录仍须通过无人驻留、干净、已合入及仓库 hook 等原有门禁。

该机制只覆盖新控制器记录过的实例。启动 socket 尚未就绪即遭强制结束、历史实例没有身份记录，以及脱离可核验父子链的未知进程，均保守保留，不据此扩大自动强杀范围。

验证：`python3 -m unittest discover -s tests -p test_codex_recovery.py` 覆盖身份和回收门禁；macOS 安装 Codex 后可运行 `python3 scripts/test-codex-recovery.py`，使用隔离 `CODEX_HOME` / 任务库和真实 app-server 验证强退控制器、保留连接中的客户端、断开后自动回收。脚本不运行模型回合。

### 启动分段诊断

新增计时均为长期低频诊断，写同一份`ui.log`，无新增任务持久字段：

- `agent-launch-phase`：`id/launch/phase/duration_ms/outcome`；包括活跃窗口检查、本机会话记录、目录重建、显式接力同步／预取等待、Codex app-server bootstrap、会话校正、thread基线、TUI spawn与恢复观察。阶段可能包含子调用，不应重复加总。
- `agent-osascript`追加`request_to_return_ms`和`launch`：从接收启动请求到终端操作返回，不声称等于屏幕首帧。
- `agent-launch-milestone milestone=tui-spawn`：从请求到TUI进程spawn的`elapsed_ms`，不代表账号就绪或握手成功，不清pending；旧launch id不能记录到新尝试。
- `launch-timing`保留原来的`total/prep/term/ready`，追加未扣观察的`raw_total`和`observation`，明确20秒只是后台验证。Codex恢复也写控制器回执，能拆出term；成功标准仍为活过观察窗。

日志默认按 2 MB 轮转，保留三份备份。埋点不记录任务正文或完整命令。
