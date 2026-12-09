# Pins 技术方案：Agent 任务执行

> 创建于 2026-07-11 09:39，最后更新于 2026-12-09 11:15。

## 方案摘要

看板把"建立交互式 Agent 会话"和"执行任务"拆成两件独立的事：

- **全新执行**：卡片从 backlog 进入 doing（拖拽或详情页状态下拉），或 done 卡带着未读补充回到 doing，触发自动唤起并立即让 Agent 开始干活。灵感必须先转为 backlog，不能直接启动。
- **恢复 / 切换**：详情侧栏「AI 工具」组拆成「工具」「会话」两条字段行，并按对象分离动作。工具行显示当前工具图标、完整工具名称与双向箭头切换入口；切换面板只列其它工具，排除当前工具。有会话时，会话行显示可截断的 11px 会话 ID、叠在 ID 右端的复制按钮和紧接其后的「恢复」按钮；恢复直接打开当前 ID 对应的原会话，不再展开工具菜单。切换只开目标工具的空会话，恢复与切换都不自动执行任务，也不改变任务状态；doing、done 状态下都可以使用，与“全新执行”互不干扰。尚未关联工具时，工具行继续用铅笔入口选择工具；启动中、缺工具和启动失败状态不额外显示重复的工具入口。
- **默认本机恢复**（p-t7rs）：看板普通恢复和切换不为这次启动拉取任务库或预取项目分支。使用本机任务绑定、会话记录和工作目录；已有活跃写入者直接激活原窗口，缺失会话记录明确报错，不自动推断接力或新开替代会话。`board_launch_async`仍先写pending并立即返回，后台失败照常落到任务卡。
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
| 批准策略 | `--permission-mode bypassPermissions` | 默认继承 Codex；可显式选 `on-request` / `never` / `untrusted` | 继承 TRAE CLI 用户配置 | 继承 Antigravity CLI 用户默认配置 |
| 安全护栏 | PreToolUse guard hook | OS 沙箱 + 显式写目录白名单 | OS 沙箱 + 显式写目录白名单 | 继承用户配置 |
| worktree 准备 | 唤起前由 Pins 预建（Claude 进程 cwd 在启动时固化，会话内建 worktree 搬不动进程） | 唤起前由 Pins 在沙箱外预建 | 唤起前由 Pins 在沙箱外预建 | 唤起前由 Pins 预建 |
| 目录信任 | 无额外处理 | 唤起前写入 Codex 项目信任配置 | 不写 Codex 或 TRAE 用户配置 | 无额外处理 |
| 会话标识 | `SessionStart` 经 `CLAUDE_ENV_FILE` 注入 `PINS_CLAUDE_SESSION_ID` | 优先读取 `CODEX_THREAD_ID` | `_traex-run` 落盘当前 controller 的 thread 事实 | 直接读取 `ANTIGRAVITY_CONVERSATION_ID` |
| 标题 | `--name` 立即命名 + `UserPromptSubmit` hook 自动同步/旧会话阻断 + `Stop` hook 回合结束落 `✅` | Codex 原生 spinner + Pins 任务状态标题 | TRAE CLI 原生 spinner + Pins 任务状态标题 | 沿用终端默认标题 |

`traex`、`traecli` 和 `trae-cli` 都归一为规范身份 `trae-cli`；`agy`、`antigravity`、`antigravity-cli` 和 `agy-cli` 归一为规范身份 `agy-cli`。未知历史工具值原样保存，仅公开 CLI 的精确别名可以归一为对应 CLI；不自动将历史工具改成可执行 CLI。

新增工具时，只有在能定义可执行文件定位、启动参数、Skill prompt、安全策略和前置准备后，才能进入 `AGENT_TOOLS`。

### 结束任务与自动审批

`pins done` 的提交、合并、已有 origin 推送与安全清理契约见 SKILL.md §0.6，Codex 首次升级请求应携带具体授权依据，见 §0.6.0。审批发生在命令执行前时，Pins 的交付函数尚未运行，不能归因于 Pins 交付门禁。

Claude 托管入口使用 `--permission-mode bypassPermissions`；Codex 保持继承用户审批策略，且 `approvals_reviewer` 是另一项配置。两者提示次数不能直接比较。Auto-review 接收压缩后的对话与具体请求，技能说明并不是额外权限授予；仅修订契约仍需真实 Codex 会话验证，不能保证消除所有拒绝。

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

**恢复原 thread 不传任何权限参数**（`_codex_resume_flags`，p-ukwq）：Codex 0.154 起，
`codex resume --remote …` 恢复 app-server 里的既有 thread 时，只要命令行带了权限覆盖，
TUI 就在 bootstrap 阶段退出并打印
`Error: Permission overrides are not supported when resuming a remote task.`。
实测（0.154.0，逐项单独传）会触发的有 `--sandbox`、`--ask-for-approval`、`--approve-for-me`、
`--add-dir`、`-c sandbox_mode=…`、`-c sandbox_workspace_write.network_access=…`；
`-c tui.terminal_title=…` 与 `-C`（线程原目录，或另一个已信任目录——任务 worktree 搬家后
仍能恢复）不触发，所以 TUI 侧直接去掉，不做版本探测。

**但被恢复的 thread 并不沿用创建时的沙箱**（p-0vk2）：p-ukwq 当时以为 rollout 里记着
`danger-full-access` 就会沿用，实测（0.154.0，隔离 `CODEX_HOME` 直接向 app-server 发
`thread/resume`）不带参数恢复时线程拿到的是 **app-server 进程的配置默认值**——用户
`config.toml` 的 `sandbox_mode = "workspace-write"`、`writable_roots = []`。现场：p-5biu
在 pins worktree 里全新执行是 full-access，10:50 从看板恢复后 `thread_settings_applied`
变成 managed/restricted（只放行 cwd 与 tmp），会话里 `pins show` 在打开
`~/.pins/.locks/task-store.lock` 时 `Operation not permitted`，Codex 只好向用户申请
沙箱外执行，看起来就是「结束任务还要权限」。同一实测还确认两条可用路径：app-server 进程
自己的 `-c sandbox_mode=…` / `sandbox_workspace_write.writable_roots=[…]` 会成为其托管
线程的默认值；`thread/resume` 请求带 `sandbox` 参数也能生效，且线程一旦加载后再次不带
参数恢复会沿用（binary 里的 `thread/resume overrides ignored for loaded thread`）。
取前者：`_codex-run` 起的 app-server 只托管本任务，`_start_codex_app_server` 通过
`_codex_app_server_flags` 把 `_codex_flags` 那套沙箱改写成等价配置注入——full-access
仓库是 `sandbox_mode="danger-full-access"`，其它仓库是 `workspace-write` +
`network_access=true` + `_codex_writable_dirs` 计算的 `writable_roots`，显式审批策略同样
以 `approval_policy` 注入。全新执行的 TUI 只传同一模式的 `--sandbox`（见下文 p-r6k0），
白名单与网络取这份配置；恢复的 TUI 不传权限参数。不需要新增任何状态或探测。
注意 Codex 0.160.1 实测恢复改为沿用 rollout 记录的线程沙箱（不再取 app-server 默认值），
所以全新执行时必须一次建对；p-r6k0 之前以只读建出的线程，恢复后仍是只读，需要重新执行。

Codex 0.157.1 起拒绝 TUI 同时传 `--add-dir` 和 `--remote`（p-0czh），因此
`_codex_flags` 不再传 `--add-dir`；可写目录统一由上述 app-server 配置提供。

**全新执行的 TUI 只传 `--sandbox <模式>`**（p-ujz1 → p-r6k0）。remote TUI 新建线程时总会把
自己解析出的沙箱模式随 `thread/start` 发给 app-server：

- 带任一 `-c sandbox_workspace_write.*`（p-0czh 之后的旧参数带了 `network_access=true`）：
  TUI 按本地配置重建整套 workspace-write 策略，服务端 `writable_roots` 整体丢失，会话写不了
  `~/.pins`，`pins show` 打开 `task-store.lock` 报 `Operation not permitted`（p-ujz1）。
- 什么沙箱参数都不传（p-ujz1 的修复）：TUI 发出本地默认的 `read-only`，线程只读、无网络，
  连 `git status` 写 `.git` 缓存都被拦，Codex 每次都申请沙箱外执行（p-r6k0）。p-ujz1 当时的
  「不传则保留」是直接对 app-server 发 `thread/start` 测得的，绕过了 TUI，所以没发现；
  09-29 修复后到 10-07 之间恰好没有看板唤起 Codex，问题直到 0.160.1 升级当天才暴露。
- 只传 `--sandbox <模式>`：线程拿到该模式，服务端 `writable_roots` 与 `network_access` 都保留。
- `-c …writable_roots=[…]` 直接报
  `writable_roots overrides are not supported with --remote. Configure additional workspace roots on the server.`。

经 relay 抓取 TUI 收到的 `thread/start` 响应，服务端均为 `workspace-write` + `network_access`
+ 额外 `writable_roots`（full-access 行服务端为 `danger-full-access`）：

| TUI 参数 | 0.158.0 | 0.159.0 | 0.160.1 |
|---|---|---|---|
| 不传沙箱参数 | readOnly、无网络 | readOnly、无网络 | readOnly、无网络 |
| `--sandbox workspace-write -c …network_access=true`（p-ujz1 前） | 白名单丢失 | — | 白名单丢失 |
| `-c …network_access=true` | readOnly | — | readOnly |
| `--sandbox workspace-write` | 白名单保留、网络开 | 同左 | 同左 |
| `-c sandbox_mode="workspace-write"` | 白名单保留、网络开 | 同左 | 同左 |
| `--sandbox danger-full-access` | dangerFullAccess | 同左 | 同左 |

所以 `_codex_flags` = 审批策略 + `--sandbox <_codex_sandbox_mode>` + `tui.terminal_title` + `-C`；
模式与 `_codex_app_server_flags` 共用 `_codex_sandbox_mode`，白名单与网络只由 app-server 承载。
恢复路径不变：0.160.1 下 `resume --remote` 带 `--sandbox` 仍报
`Permission overrides are not supported when resuming a remote task`。TRAE CLI 的参数保持不变。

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

**仓库级例外（`CODEX_FULL_ACCESS_REPOS`）**：用户明确授权 `pins`、`Snap`、`OnCue` 的托管会话使用 `danger-full-access`；其它项目仍使用默认 `workspace-write`。该名单影响整个仓库会话，不是 `pins done` 命令白名单。变更适用于后续按新名单启动的会话，不自动修改当前会话权限，也不作为已拒绝操作的重试通道。

一个关键性质：`danger-full-access` 不套 seatbelt，Codex 不向子进程注入 `CODEX_SANDBOX` 环境变量（该变量只在 workspace-write / read-only 沙箱生效时出现）。因此把 pins 加进白名单后，pins 会话里那些「检测到 `CODEX_SANDBOX` 就降级委托给 8787 主看板」的兼容分支（worktree 补扫、终端标题同步等）会自动走本地路径，无需删代码；这些分支对其它仍是 workspace-write 的仓库依旧必要，不能一并删除。看板预览曾据此把「只读、操作请到主看板」门禁从「端口是否 8787」改成「服务进程自身是否处于阻断型沙箱（`_agent_ops_blocked`）」，该门禁其后整体移除（p-ek42），`_agent_ops_blocked` 只保留为进程间的能力自述，详见 `technical-board.md`。

主仓库根目录的 `.git` 是 Codex 沙箱保护区，所以 Codex 任务在唤起前必须由 Pins 预先创建独立 worktree。会话启动后再执行 `pins start --auto-worktree` 会幂等复用已存在的 worktree。

具体机制（Codex 0.145 实测，取自会话 rollout 的 `turn_context.permission_profile`）：`workspace-write` 生成的 managed 权限档案先把 workspace root 设成 `write`，随后**再叠三条只读覆盖**——`<root>/.git`、`<root>/.agents`、`<root>/.codex` 一律 `access = read`。所以在主仓根目录里，凡是要写 `.git` 的操作都会失败，典型症状是 `git fetch` / `git push` 成功更新了远端、却写不进 `.git/refs/remotes/origin/<branch>`，本地 tracking ref 因此滞留在 ahead。`workspace-write` 只有 `writable_roots` / `exclude_tmpdir_env_var` / `exclude_slash_tmp` 三个开关，没有针对 `.git` 的放行项；新的 `[permissions.<profile>]` 档案理论上能把 `.git` 改回 `write`，但语法未公开、本机实测 `codex sandbox -P` 执行阶段直接 SIGABRT，不适合当长期方案。

这条限制**只影响用户手工裸跑的 `codex`**（rollout 里 `originator=codex-tui`、`sandbox_policy=workspace-write`），因为它走 `~/.codex/config.toml` 的全局 `sandbox_mode`。Pins 唤起的会话不受影响：白名单仓库走 `danger-full-access`（`permission_profile.type=disabled`，没有任何 `.git` 条目），非白名单仓库的 cwd 是任务 worktree，其 `.git` 只是指针文件、真正的元数据落在主仓 `.git/worktrees/<name>/`，不在只读覆盖范围内。手工会话确实需要在主仓根目录连着做 git 操作时，按需单次用 `codex --sandbox danger-full-access` 打开即可（CLI 的 `--sandbox` 优先级高于配置文件），不要去改全局 `sandbox_mode`——那会让所有仓库的手工会话一起失去 OS 级刹车，而 历史案例 p-0kju 记录的「带外 `git worktree remove` 秒删活会话脚下目录」正是 full-access 下才可能发生的事故。

Codex 首次进入新目录会要求信任确认。看板中的明确拖拽启动被视为用户授权，Pins 在唤起前幂等写入该 worktree 的项目信任配置，避免无人值守链路卡在确认页。不同 Pins CLI/看板进程可能同时为不同 worktree 修改 `~/.codex/config.toml`；若它们都基于旧内容执行“读取→追加→替换”，后写者会覆盖前写者，两个进程为同一路径写入时还可能形成重复 TOML table。Pins 因此在 `config.toml.pins.lock` 上使用跨进程 `flock`，锁内重新读取并原子替换；这个零字节文件只承担同步，不保存缓存或业务状态。worktree 删除成功后，Pins 在同一把锁下精确删除对应的信任条目；若删除动作发生在无权改写 `~/.codex` 的 Codex 沙箱内，则下一次 Codex 唤起会先在宿主进程中补扫已删除任务 worktree 的残留信任，再启动 Codex 加载 Skill，避免不存在的 `SKILL.md` 路径继续产生警告。

Claude Code 同样会做 workspace trust verification。它的长期命令批准按 Git 仓库归并，worktree 中“以后不再询问”的 Bash 规则写到主 checkout 的 `.claude/settings.local.json`，同一仓库的其它 worktree 共同使用；Pins 托管 Claude 显式使用 `--permission-mode bypassPermissions`，启动链路无需预写每个 worktree 的 trust 表。Codex 的 `projects.<path>.trust_level` 以项目/worktree 路径为键，并决定是否加载项目级 `.codex/` 配置、hooks 和 rules，所以 Pins 为每个 Codex worktree 单独准备和回收该条目。

```mermaid
flowchart LR
    A[Pins 启动任务 worktree] --> B{Agent 工具}
    B -->|Claude Code| C[使用 Claude workspace trust]
    C --> D[沿用主 checkout 的 settings.local.json]
    D --> E[托管进程使用 bypassPermissions]
    B -->|Codex| F[锁定 config.toml.pins.lock]
    F --> G[写入 projects.path.trust_level]
    G --> H[启动时加载该 worktree 配置]
    H --> I[worktree 删除后在同一把锁下回收条目]
```

### 网络：会话级策略可能覆盖 Pins 的显式请求

Pins 唤起 Codex 时已经在启动参数里显式传入 `sandbox_workspace_write.network_access=true`（见「工具适配表」），但这只是对 OS 沙箱写权限的请求，管不到更上层的会话级网络策略——Codex App/app-server 的托管权限档案可能在某次会话里注入环境变量 `CODEX_SANDBOX_NETWORK_DISABLED=1`，直接切断该会话的出网能力（含 DNS 解析）；显式 `never` 会自动拒绝审批，`on-request` 也不能保证宿主一定允许解除这类管理策略。这不是 Pins 配置回归，也不是 GitHub 故障，是 Codex 侧会话策略未稳定应用（历史现象与根因分析见 历史案例 p-z0pw 进度日志、历史案例 p-j1rf）。

命中这个场景最典型的表现是 `pins done` 的 merge 门禁（`_commit_push_main`，见规则 §0.6）里 push 失败：git 走 SSH 远程时，`Could not resolve hostname` 这类真正原因常常被 git 自身两行通用样板（`Please make sure you have the correct access rights` / `and the repository exists.`）挤到前面，只看最后一行会把根因吞掉。`_describe_git_failure` 过滤掉这两行样板、优先返回带信号的那一行；检测到 `CODEX_SANDBOX_NETWORK_DISABLED=1` 时还会在提示末尾追加一句「当前 Codex 会话网络受限…请在允许网络的会话/终端中重试 pins done」，避免误判成仓库权限或网络故障要去排查 GitHub。这条会话级策略本身不受 Pins 控制，出现时的正确应对是换一个允许网络的会话/终端重试，而不是反复调整 Pins 的启动参数。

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

AI 在任务 A 的会话里代用户建了任务 B，用户同意开工时，B 不能在 A 的会话里 `pins start`（见上面的一会话一任务闸门），而要在独立新会话里执行。`pins launch <id> [--tool <工具>]` 是这件事的正式 CLI 入口，语义与看板把卡拖入「进行中」完全相同：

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
- AI 调用 `pins launch` 前必须征得用户同意（SKILL.md §0.5），且不得直接 curl `/api/move`、`/api/launch` 代替这条命令。

## 终端标题

会话标题由任务状态、AI 原生会话名、TUI 的 OSC 动态标题和终端应用覆盖四层组成。标题结构、Claude / Codex 分通道链路、Ghostty / Terminal.app 差异、完成态边界与安全退化规则统一见 [Pins 技术方案：AI 会话标题](technical-session-title.md)。本节只保留与 Agent 执行控制器直接相关的实现约束。

- Pins 唤起 Claude Code CLI 时直接传 `--name "⏳ 任务标题（p-id）"`，并通过 `--settings` 注入 session-local `SessionStart`、`UserPromptSubmit` 与 `Stop` hooks；依次负责环境变量、标题与旧会话阻断、回合结束后落 `✅`。
- 8787 主看板还会在 `~/.claude/settings.json` 中幂等合并同样的 CLI/Desktop 共用 hooks，完整保留用户已有 hooks。写入内容对所有 Pins 进程都是同一份确定值，并使用临时文件 + `os.replace` 防止半截 JSON；该配置写入不创建额外锁文件。
- `SessionStart` 从官方 hook 输入取得 `session_id`，写入官方 `CLAUDE_ENV_FILE`，让后续 Bash/pins 子进程读取 `PINS_CLAUDE_SESSION_ID`；已绑定 session 在恢复时还会注入 `PINS_TASK_ID`，托管新会话则由看板从进程启动边界直接注入 task id。切换工具的空会话额外携带本次 `PINS_LAUNCH_ID`，hook 校验任务卡仍是同一次 pending restart 后，原子更新 `owner_tool` / `session_id` 并清除启动状态。这里不读取 transcript。
- `UserPromptSubmit` 遇到 `pins start <id>`（兼容 `/pins`、`$pins`）时，在 prompt 进入模型前立即返回 `hookSpecificOutput.sessionTitle=⏳ 任务标题（p-id）`。session 已绑定后，每次正常提交 prompt 都重读任务状态，将 doing/done 分别同步为 `⏳` / `✅`；若任务已经显式接管到另一个 session，则对旧会话返回 `decision=block`。普通标题同步不注入上下文；只有获准的显式接管会额外提醒模型在完成绑定后把旧会话处置方式告诉用户。
- 非 Pins 会话既没有明确 `pins start` prompt，也没有任务 session 绑定，hook 只返回空对象，不修改标题。hook 通过 `_persistent_hook_command()` 指向仓库主 worktree 的 `pins.py`，不会捕获任务预览路径。替换旧 Pins hook 时，同组其它命令、matcher 与附加字段保留。源码接入见 [安装说明](setup.md)。
- Claude Code 目前没有任意时刻向正在空闲的 TUI 推送会话标题的外部接口：若任务在空闲期间转为 done，标题在下一次用户正常提交 prompt 时自动补齐，不伪造输入来换取“即时”。
- Codex TUI 保留原生 `spinner`，仅用于表示当前 turn 正在执行；Pins 生命周期状态由 thread name 表达。
- **托管 / 手工的标题边界（谁可以写 Ghostty 持久 tab override）**：`_codex-run` 托管会话的 TUI 带 `--remote` + `tui.terminal_title=["spinner","thread"]`，终端标题由 Codex 自己按 OSC 实时刷新，形如 `⠹ ⏳ 任务标题（p-id）`；Ghostty 的 `set_tab_title` 是**持久 tab override**，一旦写入就永久压过 surface 的 OSC 标题，spinner 会整体消失。因此**托管会话只允许 `thread/name/set`，禁止写 tab override**，并且要在同步标题时用空标题的 `set_tab_title:` 主动清掉历史遗留或复用 tab 继承来的 override（Ghostty 官方语义：空标题即清除 override）；只有真正手工打开、没有控制器的 Codex CLI 才继续用 tab override 兜底。判定托管的依据分三层，见下一条。
- **托管判定必须落在「事实」上，而不是推断信号**：这条链路在 p-hhp2 里连续三轮复发，每轮换一个推断信号、每轮都被某个环境证伪——①`PINS_CODEX_SOCKET` 是否透传（它当时根本没给到 app-server）；②tmp 里哪个同前缀 socket 更新（会借到别的任务的控制器）；③控制器 pid 在不在当前进程祖先链上（`workspace-write` 沙箱拒绝 exec `/bin/ps`，从 Python 调用直接抛 `PermissionError: Operation not permitted`）。而"这个控制器托管着哪个 thread"是控制器**确知**的事实，只是从没落盘。现在 `_codex-run` 在绑定 thread 时写一份 `pins-codex-<tid>-<pid>.thread`（内容就是 thread id），判定顺序变成：`PINS_CODEX_SOCKET` 环境变量 → **控制器落盘的 thread 事实与当前 `CODEX_THREAD_ID` 相等** → 进程祖先链（只覆盖控制器尚未落盘的启动窗口）。事实文件是普通文件读，不依赖环境变量透传、不依赖 `ps`、不依赖进程树，在沙箱里同样成立（实测：`ps` 抛 `PermissionError`、环境变量为空，`_is_managed_codex_session` 仍返回 True）。控制器退出时连同 socket 一起清掉；被 SIGKILL 打断留下的孤儿事实文件，会在下一次扫描时按"没有对应 socket 文件"清理。
- **两个问题必须拆开**：「**哪个 socket 是我这条 surface 的**」需要祖先链（同一任务重开会话时旧控制器可能仍活着）；「**能不能写持久 tab override**」不需要——`_task_has_live_codex_controller()` 只问"这张卡此刻有没有活着的控制器"，看板、别的终端、沙箱内的会话问出来的答案必须一致，所以它刻意不看环境变量、不看进程树。这条判据被直接钉在 `_ghostty_set_tab_title()` 写非空标题的入口上：**只要控制器活着就拒绝写并记 `tab-override-refused`**。护栏放在真正造成损害的那一点，上游判定即使再次误判也不会重演同一个 bug；清除 override（空标题）不受限制——托管会话恰恰是唯一需要清的一方。
- **override 的写入与清除必须有埋点**：`_ghostty_set_tab_title()` 成功后统一记 `tab-override-set` / `tab-override-clear`。历史上这里成功不记、失败又常被归类成"Ghostty 未运行"被调用方显式忽略，三轮排查在 `ui.log` 里都拿不到任何证据，只能靠 AppleScript 现场读 tab/surface 标题对比。
- **「标题不显示 spinner」的三步判定（p-6vka）**：这个现象既可能是 Pins 写了 override（本页上面几条），也可能是 Codex TUI 自己那一次没输出 spinner 元素，两者外观完全一样，必须按证据分流，不要直接照着历史结论改代码。①**查埋点**：`grep tab-override ~/.pins/.logs/ui.log*`，该任务只有 `tab-override-clear`、没有 `tab-override-set` / `tab-override-refused`，就不是 Pins 写的 override。②**现场读两个标题**：AppleScript 里 `name of tab` 是 tab 标题（有 override 时被冻结）、`name of terminal` 是 surface 的实时 OSC 标题，两者不一致即存在 override；实测语义为 `perform action "set_tab_title:<非空>"` 冻结、`set_tab_title:`（空标题）恢复跟随 surface。③**确认当时真的在跑**：读 `~/.codex/sessions/**/rollout-*-<session-id>.jsonl`（时间戳是 UTC），看截图时刻是否落在某个 `task_started` 与 `task_complete` 之间——空闲期本来就没有 spinner。三步都指向「turn 在跑、无 override、标题里连占位字形都没有」时，就是 Codex TUI 侧的偶发丢失：同期其它托管会话不受影响，Pins 侧无可修之处。取证补充：截图可用「标题 ink 在 tab 内是否居中」区分“元素缺失”与“字形渲染成空白”——Ghostty 居中整串标题，若存在不可见但占宽的字形，ink 会整体右移约半个字形宽。另注意 Ghostty tab bar 用 UI 字体渲染 braille（`⠹`），出来只有几粒极细的点，容易被误读成“没有 spinner”，而 Claude 的 `◐` 则清晰可见。
- **`pins done` 的回合追尾进程要显式带上托管标记**：`_defer_manual_codex_done_title(..., managed_fallback=True)` 派生的 `_codex-done-title-wait` 是 detach 的后台进程，它刻意清掉 `PINS_CODEX_SOCKET`，而且等待期间父进程早已退出、被 launchd 收养——现场判定必然误判成手工 CLI 并在托管 tab 上写下 override。它自己手里就有 `--managed-fallback` 这个事实，因此直接透传给 `_sync_codex_thread_title(..., managed=True)`，不再现场重判。
- **`PINS_CODEX_SOCKET` 必须给 app-server，不能只给 TUI**：`--remote` 模式下 TUI 只负责界面，真正 fork/exec 工具命令的是控制器启动的 **app-server**（实测 `codex-code-mode-host`、`node_repl` 等工具进程的父进程都是 app-server，TUI 进程没有子进程）。因此会话里执行的 `pins start` 能不能读到这个环境变量，只取决于 app-server 的 env。早期实现把它写进 TUI 那份 `env`，而 app-server 早在几行之前就已用控制器原始环境启动——会话内的 pins 于是永远读不到，托管判定只能落到祖先链那条兜底路径上（p-hhp2）。现在由 `_codex_session_env()` 统一构造，app-server 与 TUI 共用同一份 env。
- **祖先链判定不能依赖 `ps`**：Codex 的 `workspace-write` seatbelt 沙箱**直接拒绝 exec `/bin/ps`**（实测 `ps -o ppid= -p $$` 退出码 126、无输出；`ps -axo ucomm=` 同样为空），但放行 libproc 的 `proc_pidinfo` 系统调用。旧的 `_codex_controller_socket_is_current()` 只会调 `ps`，于是在任何 workspace-write 托管会话里恒等于「查不到父进程」→ 托管判定退化成手工 CLI → Pins 反手写下持久 tab override，spinner 永久消失。这正是 p-hhp2 第二次复发的根因：pins 自己的仓库在 `CODEX_FULL_ACCESS_REPOS` 里跑 full-access（不套 seatbelt、`ps` 正常），所以第一轮修复的验收全程没覆盖到沙箱仓库。`_process_parent_pid()` 因此优先用 `proc_pidinfo`（`PROC_PIDT_SHORTBSDINFO`）取 ppid，非 macOS 或调用失败才回落 `ps`。
- **沙箱内的 Apple Events 一律走委托，并且要诚实报错**：`_ghostty_set_tab_title()` / `_terminal_app_set_tab_title()` 在 `_agent_ops_blocked()` 为真时直接返回 `SANDBOX_APPLE_EVENTS_ERROR`，不再往下走。旧实现会先撞上 `_terminal_app_process_running()`——它用 `ps -axo ucomm=`，沙箱里返回空，于是一切失败都被报成「Ghostty 未运行」，而这个字符串又被调用方显式当成可忽略，沙箱内的失败因此 100% 静默。`_clear_ghostty_tab_title_override()` 本地拿到该错误后把这次精确请求发给 8787 主看板的 `/api/session-title`（`action=clear`），与手工 CLI 写标题走同一条委托通道。
- **Claude 分支同样不能盖掉自己的 spinner**：Claude CLI 的 OSC surface 标题本身就带 loading spinner（实测 `⠐ ⏳ 任务标题（p-id）`），tab override 会把它一起压死——和 Codex 侧是同一类问题。因此 `_sync_task_session_title()` 按 `reason` 分流：`start` 时**清**掉 override（此刻 hook 刚在这条 prompt 上写过 OSC 标题，一定是新鲜的，清掉后 tab 跟随 surface，历史遗留 / 复用 tab 继承来的 override 也就地自愈）；`done` / `rename` 时才**写** override——Claude 空闲期不会重刷 OSC，只有 override 能让 `✅` 和新标题立刻出现在 tab 上。
- **Claude 的 `✅` 必须等回合结束，判据是 `Stop` hook**（p-fgg2）：`done` 写 override 的前提是"此时会话已收尾"，但最常见的流程恰恰不满足它——用户说"施工完再结束任务"，`pins done` 由拥有该任务的会话**在回合中途**执行。旧实现当场写 override，用户于是在最终总结还没输出时就看到 `✅`，而且这条 override 立刻压死了本回合剩余输出的 spinner（`ui.log` 现场：`tab-override-set id=p-eght name=✅ …` 出现在回合结束前）。修法与 Codex 侧等 `turn/completed` 同构：`_sync_task_session_title()` 只在 `os.environ[PINS_CLAUDE_SESSION_ID] == meta.session_id`（即 done 确实由持有该任务的会话自己执行）时改为 **arm 一个标记**，由官方 `Stop` hook（主 agent 回合结束）落盘。看板、别的工具或别的会话触发的 `done` 收不到这条会话的 `Stop`，保持原来的即时写入。
- **两个 Claude 标题标记的状态机**：都放在 `$TMPDIR/pins-runtime/` 下、以 session id 摘要命名，hook 因此不必反查任务库就能快速判定，普通会话只多一次文件判断。`claude-title-defer/` = "这条会话有一次待落盘的 `✅`"，由 `pins done` 写、`Stop` hook（或兜底进程）消费；`claude-title-override/` = "Pins 确实往这条会话的 tab 写过 override"，由写入方登记、下一条 `UserPromptSubmit` 消费——新回合开始前把 tab 交还给 surface，`done` 之后继续对话的回合因此重新有 spinner。落盘前会重读任务：状态不再是 done 或 session 换人就跳过，不补写过期的 `✅`。
- **`Stop` hook 对"升级前就开着的会话"无效，所以要有兜底**：Claude 在会话启动时固化 hooks，新装的 `Stop` 不会作用于当时已经运行的会话（本次升级的每一条托管会话都是），用户 Esc 打断的回合也可能收不到 `Stop`。`_arm_claude_done_title()` 因此可以 detach 一个 `_claude-done-title-wait`：每 3 秒看一次标记，宽限期（默认 90 秒，`PINS_CLAUDE_DONE_TITLE_FALLBACK` 可调）内被 `Stop` 消费就空转退出，否则自己补写并记 `source=fallback`。它只在真实 `~/.pins` 下启动，隔离测试与预览实例不留后台进程、也不碰用户终端。
- **兜底只给确认收不到 `Stop` 的会话，Stop hook 在的会话一律不起**（p-92nm）：宽限期是固定阈值，分不清「Stop 不会来」和「回合还没结束」。上线后 28 次落盘里 7 次是 `source=fallback`，间隔全卡在 90–91 秒——回合当时还在跑，`✅` 又抢在最终总结前出现，和 p-fgg2 现象一致、机制不同（上次是主路径写早了，这次是兜底误判）；「施工完再结束任务」的收尾回合本来就长（复核主仓前进、合并后全量单测、探测链接），调大阈值只是把误判往后推。判据是 `_claude_stop_hook_installed()`：延后分支已要求本会话带 `PINS_CLAUDE_SESSION_ID`（只由 `SessionStart` 注入），而 `SessionStart` / `UserPromptSubmit` / `Stop` 由 `_ensure_claude_global_title_hook` 同一批安装，所以只读一次 `~/.claude/settings.json`、`hooks.Stop` 里有 `_claude-stop-hook` 命令即认定本回合结束时 `Stop` 会来，跳过兜底并记 `claude-done-title-fallback-skip reason=stop-hook-installed`；settings 缺失、损坏或用户删掉 Stop 条目时按没装处理、照常兜底。不读 transcript 判活。判据不成立时最坏是标题停在 `⏳`，下一条 prompt 由 `UserPromptSubmit` 自愈——比显示一个错误的 `✅` 代价小。埋点：`claude-done-title-defer` / `claude-done-title-fallback-skip` / `claude-done-title-set`（带 `source=stop-hook|fallback`）/ `claude-done-title-skip`。
- **`thread/name/set` 只允许写本任务自己的 app-server**：`_codex_title_sockets_for()` 只返回 `pins-codex-<本任务 id>-<pid>.sock`，找不到就返回空表、由调用方起一次性 app-server（实测冷启动约 0.2 秒）。旧实现按 mtime 扫遍所有 `pins-codex-*.sock` 当兜底候选，结果是把写操作串到无关会话上——p-hhp2 实测手工会话 p-xjcy 的改名落到了 `pins-codex-p-0984-19610.sock`，共享数据库改了，而那条会话的 TUI 既不属于这个 App Server、也就收不到 `thread/name/updated`。候选筛选不把「当前进程必须是控制器的后代」当成硬条件，看板或别的终端触发的 `pins done` 同样能命中；但同一任务重开会话时旧控制器可能仍存活并留下同前缀 socket，所以存活候选里**优先取 `_codex_controller_socket_is_current()` 认可的那一份**（当前进程确实跑在它的进程树里），没有亲缘关系时才退回最新的存活 socket。存活判定用 `_unix_socket_alive()` 真的 connect 一次，跳过 app-server 崩溃后残留、不会被 unlink 的死 socket 文件（不能改判「文件名里的控制器 pid 还活着」——控制器退出后 app-server 会被 launchd 收养并继续服务）。
- **Ghostty tab 的定位锚点必须抗截断**：`_ghostty_set_tab_title()` 依次尝试「调用方给出的会话 tty 标记 → 前台已选中的同 cwd tab → 任意同 cwd tab → 标题末尾 `（p-xxxx）` → 唯一命中的标题前缀锚点」。Claude 分支传 `match_cwd=False` 跳过两级 cwd 匹配，只认 tty 标记与任务身份，见 [technical-session-title.md](technical-session-title.md)「Claude 会话按 tty 定位 tab」。前两级在 TUI tab 上基本不可用（Ghostty 对 Codex/Claude 的 TUI surface 固定返回空 `working directory`）；而 Codex 会按长度截断它写进终端标题的 thread name（实测 p-0984 的 surface 是 `⏳ pins list 在大任务库下要 20 秒：消除 CLI 路径的 n² 文件读（p-...`），`（p-xxxx）` 后缀于是对长标题永远匹配不上，长标题任务的 tab 会彻底定位不到（旧日志里的 `codex-tab-override-clear-skip … 没有找到对应 Ghostty tab`）。标题开头不会被截断，因此用任务标题前 12 个字符作为兜底锚点；标题短于 4 个字符时不启用，且**只在全局唯一命中时才采用**——宁可保持既有的静默失败，也不能把标题写到别的任务的 tab 上。Ghostty 自身不截断 tab 标题（实测写入 130 字符可完整读回），截断只发生在 Codex 的 OSC 输出侧。
- `pins _codex-run` 为每个看板会话启动独占 App Server，并通过 `thread/name/set` 将任务命名为 `⏳ 任务标题（p-id）`。若终端打开后任务 worktree 被旧清理进程拿走，控制器会先按确定性路径重建，再把 App Server 的 `cwd` 显式锚定到重建后的 worktree；不能只修复路径，因为控制器继承的 cwd 文件描述符仍可能指向已删除目录，Codex 会在解析 Unix socket 时以误导性的 `No such file or directory` 退出。启动 TUI 前先用 `thread/list` 记录同 cwd 的 thread 基线；发现新增顶层 thread 后可立即命名。`thread/list` 只列出已有用户消息的 thread，切换开出的空会话要等用户提交第一条输入才可见，因此发现循环随控制器同寿命、不设 120 秒上限（未绑定阶段前 120 秒每 0.5 秒查一次，之后 2 秒；p-jexw）。切换到空会话时控制器直接写回任务 `session_id`；全新执行仍由首条 `pins start` 完成绑定，以保留“Agent 未建立任务会话”的失败检测（TRAE CLI 分支另有 thread 出现 120 秒后仍未绑定的 `pins start` 代执行兜底，见 [technical-traex-cli.md](technical-traex-cli.md)「全新执行与会话绑定」）。手工打开的 Codex CLI/Desktop 不带 `_codex-run` 持续控制器，但一旦显式执行 `pins start <id>`，就算正式交给 Pins 管理：Pins 先经现有或短暂 App Server 对已绑定 `session_id` 执行 `thread/name/set`。这一步只保证共享持久化数据已改，不能冒充当前界面已收到另一个 App Server 的 notification。手工 CLI 还会把实时 tab 更新委托给沙箱外 8787 主看板：主看板按 session rollout 定位当前终端，Ghostty 使用不会被 Codex OSC 覆盖的 `set_tab_title`，Terminal.app 使用精确 tty 的 custom title；因此无需改全局 `tui.terminal_title`，普通非 Pins 会话不受影响。Desktop 没有 tty，则通过它的本机 IPC 失效 query cache，让正在运行的 Desktop 用自己的 App Server 重读新 thread name。`pins start` / `pins rename` 在状态落盘后立即复用同一路径；托管会话里的 `pins done` 只先落任务状态，标题更新由下一条规则接管。
- 控制器用 `_watch_codex_chat_turns` 持续增量观察当前 rollout，首次绑定先补齐已结束历史，随后在 `task_complete` / `turn_aborted` 完整写入后同步对话副本；不再依赖没有订阅具体会话的旁路 App Server 通知。任务先保持 `⏳`，只有当前回合真正结束才放行 `✅ 任务标题（p-id）`，不能用历史结束事件提前改名。`pins done` 仍从当前 rollout EOF 启动同一 `turn_id` 的独立追尾，兼顾控制器退出窗口；持续监听已改名时，独立追尾读取现有 thread name 后跳过重复写入。手工 CLI/Desktop 没有该持续监听控制器，完成标题仍使用独立 rollout 追尾；普通回合副本仍由既有 note/done/页面按需入口补齐。rollout/turn 无法定位或追尾无法启动时保留 `⏳` 并明确告警，不提前切换；控制器退出时仍保留最终状态兜底。
- **`trae-cli` 的完成标题只认 rollout**：TRAE CLI App Server 的 `turn/completed` 只推给持有该 turn 的连接，Pins 控制器的旁路监听连着也收不到，完成标题因此长期停在 `⏳`（p-rp81）。持有任务的 TRAE CLI 会话自己执行 `pins done` 时，改由 `pins done` 从当时的 rollout EOF 起追尾 `~/.trae/cli/sessions` 里同一 `turn_id` 的 `task_complete` / `turn_aborted`，与 Codex 手工会话共用 `_codex-done-title-wait`（`--brand trae-cli`）；控制器的 renamer 线程永不写 done 态标题。看板或别的进程触发的 `done` 立即写 `✅`。细节见 [technical-traex-cli.md](technical-traex-cli.md)「完成标题只认 rollout」。
- Codex 退出后，宿主控制器先等待 TUI 完整恢复终端，再清空仍滞留在 TTY 输入队列中的按键事件，然后停止 App Server、删除临时 socket。随后切出任务 worktree、定向执行清理，再用 OS 终端标题保留实际结果；废除成功使用删除前的标题快照，显示 `🗑️ 已废除 · 任务标题（p-id）`，清理失败显示 `⚠️ 废除失败 · 任务标题（p-id）`，仍有其它会话驻留则保留 `🗑️ 待清理 · 任务标题（p-id）`。Claude 和 TRAE CLI 的托管控制器复用同一收尾入口。控制器与 Codex 同处前台进程组，但等待期间由 Codex 独占 `Ctrl+C`：控制器临时吞掉自己的 `SIGINT`，避免先于子进程结束并把半截 CSI-u/Kitty key-release（例如 `9;5:3u`）交给 zsh。
  - **清空必须持续一个结算窗口，不能只在子进程退出瞬间刷一次**：`proc.wait()` 在内核回收子进程时立刻返回，而终端在这之前刚发出的 key-release 仍在 `terminal → pty master → pty slave` 途中。只刷一次会清掉「最后一次按键之前」排队的事件，却把在途的那一个留给 zsh——这正是首版修复后仍能看到单个 `9;5:3u` 的原因。`_drain_terminal_input_after_tui()` 因此在退出后按 `PINS_TUI_INPUT_SETTLE`（默认 0.3 秒）反复 `tcflush`，窗口结束即停止，之后用户真正的输入不会被吃掉；`SIGINT` 也保持吞掉直到窗口结束，避免清理被中途打断。非 TTY（重定向、CI）直接跳过，不引入额外延迟。
  - 这个清理只覆盖看板托管的 Codex CLI；手工直接运行 `codex`（Pins 不在进程链上）的退出行为仍由 Codex 自身负责。
- 上述 Claude 参数和 Codex 持续控制器由 Pins 的 `board_launch_agent` 启动链路装配。直接运行 `claude` / `codex` 但没有执行 `pins start` 的普通会话不受影响；手工 Codex CLI/Desktop 会话显式执行 `pins start` 后，当前 thread 会按 Pins 生命周期即时同步标题，但不伪造用户输入来强制刷新其它会话。

## 会话建立与失败恢复路径

Pins 严格区分"建立会话"和"执行任务"：只有全新执行会自动让 Agent 开始干活，恢复和重启只是打开一个空会话。

恢复前的 Git 分支检查和分支切换失败时，诊断保留失败操作、工作区、退出码与原始输出，不能统一判定为工作区不可用。明确命中 Xcode 未接受许可的错误时，摘要显示“Xcode 许可协议尚未接受”，并提示用户在终端运行 `sudo xcodebuild -license`、审阅并接受后再恢复。失败消息首段作为面板摘要，空行后的工作区、退出码和原始输出只进入完整日志，避免技术细节挤掉处理指引。摘要与完整日志继续使用既有 `launch_error` / `launch_log_b64` 通路，不增加状态字段；已记录的历史错误不会凭空补写原始原因。

| 路径 | 触发方式 | 门槛 | 建立后是否自动执行任务 | 是否改变 `status` |
|---|---|---|---|---|
| 全新执行 | backlog 拖入 doing 或在详情页改为 doing；done 卡带未读补充回到 doing | done 卡要求存在未读补充；idea 必须先转为 backlog | 是——首条消息注入 `pins start <id>`，Agent 立刻读描述/补充开工 | 是，变为 doing |
| 恢复 | 详情页会话行的「恢复」按钮 | `owner_tool` 品牌是 Codex、Claude Code 或 trae-cli，且任务记录了 `session_id` | 否——只重新打开原会话 | 否 |
| 切换 | 详情页工具行双向箭头面板中的其它工具 | 任务曾经建立过会话；doing、done 状态都可用 | 否——只新建一个空会话，不带原上下文；新 session 握手后只更新会话绑定 | 否 |
| 重新执行 | 启动失败卡片的工具选择，或详情失败面板的「重试 X / 切换 Y」 | `launch_state=error`；不要求 `session_id` | 是——重新注入 `pins start <id>` 并等待新会话握手 | 否，任务已经是 doing |

**切换出的空会话会被告知绑定了哪张卡**（p-ymcp）。会话绑定由控制器 / hook 在旁路完成，模型本身并不知情；用户问「当前任务进展」时曾被误解成汇总全部 Pins 任务。现在三个工具在切换空会话开场注入同一段任务身份（`_switch_session_context`）：当前绑定 `<id>《标题》`、这是空会话不要自动执行、「当前任务」指这张卡、接手前先 `pins show <id>`。不注入描述全文，任务内容以 `pins show` 的最新版本为准。

| 工具 | 注入方式 |
|---|---|
| Claude Code | `SessionStart` 在切换握手成功（`switched`）时返回 `hookSpecificOutput.additionalContext`；已绑定会话在 `/clear`、compact 后给一句简短提示，`resume` 不重复注入，未绑定会话仍输出 `{}` |
| Codex CLI | `_codex-run --empty` 给本控制器独占的 app-server 追加 `-c developer_instructions=...`：TUI 经 `--remote` 新建 thread 时不传 `developerInstructions`，取 app-server 配置默认值（实测 0.155.1，真实 TUI 新建的 thread 首条 developer 消息即为该文本） |
| TRAE CLI | `_traex-run --empty` 同构处理（0.205.1 `config/read` 回显该配置项） |

Codex / TRAE 控制器的会话环境同时补上 `PINS_TASK_ID`。全新执行已有 `$pins start` 首条消息、恢复的历史里已有任务上下文，这两条路径不注入。

恢复和切换解决的是"回到这个任务的工作区，用某个工具开一个交互式会话"，不等同于"重新执行任务"。正常任务通过拖拽或详情页状态下拉进入 doing 正式开工；只有已经进入 doing、但首次启动未建立会话的错误卡，才额外显示「重新执行」作为原地恢复入口。

### 恢复

- 显示条件：`owner_tool` 归一化到品牌（忽略 `-desktop` / `-cli` 等端后缀）后是 Codex、Claude Code 或 trae-cli，且任务记录了 `session_id`。
- 恢复固定使用对应品牌的 CLI 变体去 `--resume`，即便当初是用 Desktop 应用认领的——Desktop 应用不提供命令行续接能力。
- **Claude 原进程仍开着时不要重复点恢复**：当前恢复入口不会终止、聚焦或抢占原进程，而是再启动一个 `claude --resume <同一个 session_id>`。任务所有权没有变化，两个前端都被视为同一 session，接管 hook 不会阻断其中任何一个；Claude 官方只定义了按 ID 恢复，没有承诺同一 session 的两个交互进程可安全并发写入，因此只能使用一个窗口，误点后关闭新开的重复窗口。
- 按钮文案带工具名（例如"使用 Codex CLI 恢复会话"）；恢复成功后 `owner_tool` 覆盖为实际用于恢复的 CLI 值。
- **恢复成功 = 进程活过 bootstrap，不是 spawn 成功**：恢复没有 `pins start` 握手可等，旧实现在 `Popen` 之后立刻写「成功」，于是 `claude --resume` 已经在终端里报 `No conversation found with session ID`、进程退出，任务进度日志却记着 `resume · 成功 · session=…`（p-ug1d）。现在 `_agent-run --action resume` 改为等 `_RESUME_BOOTSTRAP_SECONDS`（8 秒，实测 Claude 的 bootstrap 失败约 2.3 秒）：期间非零退出记 `launch_state=error`，活过窗口或干净退出才 `_finish_launch` 写成功。这条判定抽成 `_settle_resume_launch`，`_agent-run` 与 `_codex-run` 的 `--resume` 共用；Codex 使用独立的 20 秒观察窗口（`_CODEX_RESUME_BOOTSTRAP_SECONDS`），覆盖实测约 15 秒才返回的路由发现超时，避免第 8 秒先报成功。观察不阻塞终端使用，耗时埋点扣除实际观察时长。窗口仍是有限观察，不保证捕获更晚的运行期故障。Codex 控制器原先在 `Popen` 后立刻写成功，`codex resume --remote` 被拒绝权限覆盖当场退出时，任务卡仍记着 `resume · 成功`（p-ukwq 现场，p-ukiz 卡）。启动前的可写 fd 检查（下一条）只拦「原会话还开着」，拦不住 TUI 自己启动失败。
- **恢复失败的归因只在失败之后做，绝不预先拦截**：`_resume_bootstrap_error` 在进程已经失败时才查 `~/.claude/projects/<cwd-slug>/<session>.jsonl`。找不到记录说明这是个从未提交过输入的空会话（切换工具开出空会话后直接关掉就会留下这样的 `session_id`），错误文案直接点明并引导改用「重新执行」或切换工具；找到记录则回落到「Agent 在恢复的启动阶段退出（退出码 N）」。这条路径故意不做启动前预检——Claude 换存储位置只会让归因回落成通用文案，不会把本来能成功的恢复拦下来。
- **Codex 原会话仍开着时，恢复会激活原窗口**：Codex 对同一 thread 只允许一个写入者，原会话没关就再 `codex resume` 同一 id，TUI 在 bootstrap 阶段就会失败（`thread ... already has an active writer`，code -32600）；用户看到的是一个刚 split 出来就死掉的 pane 加一行英文报错，任务侧没有任何解释（p-w872 现场：10:07 全新执行起的会话仍在跑，10:12 又对同一 thread 点了恢复）。因此 `board_launch_agent` 在起终端之前先检查 rollout 的可写 fd；命中时通过该 session 的 tty 判断宿主。Ghostty 先向精确 tty 写入一次唯一的临时 OSC surface 标题，再按该标题定位 terminal；若旧任务留下的持久 tab override 遮住 OSC，则只枚举绑定同一 `session_id` 的旧任务身份，命中后清掉这一张 terminal 的旧 override 并 `focus`，不触碰其它 tab。这让同一 session 迁移到新任务卡后仍可定位。Terminal.app 按精确 tty 选中 tab 和前置窗口。成功只激活原窗口，不创建 pane、不写 `launch_error`；定位失败仍保持单写者保护并给出中文回退提示。会话关闭后可写 fd 释放，下一次点击立即走正常恢复。这条拦 Codex 和 trae-cli（后者按 `~/.trae/cli/sessions` 里 rollout 的可写 fd 做同一判定，见 [TRAE CLI Agent 接入](technical-traex-cli.md)）；Claude 的重复恢复按上一条处理（不报错，但只该用一个窗口）。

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

- **Codex 恢复会 fork 出新 thread id**：Codex 在恢复的 TUI 里提交首条新消息时，不续写原 rollout，而是 fork 一个新 thread（新 rollout 的 `forked_from_id` 指向原 id），此后对话全部落在新 id 下。`_codex-run --resume` 的控制器因此在整个会话期间保持对同 cwd `thread/list` 的低频轮询（2 秒），出现基线（启动前快照 + 原 session id）以外的新顶层 thread 即视为本会话的延续：立即把任务 `session_id` 重绑到新 id、命名新 thread，并在进度日志落一条 `resume · 会话延续为新 thread：<新>（原 <旧>）`。这样下一次恢复才会拉起含最新对话的 fork，而不是回到 fork 前的旧会话（p-6c8r 的教训）。基线快照失败时，fork 监视会把首次成功列出的 threads 全部当作既有会话再开始监视，避免把恢复前就存在的旧 thread 误判成延续。

#### 脱管 fork：用户自行恢复的会话

上面的控制器只覆盖 Pins 自己唤起的恢复窗口。用户直接在 Codex CLI/Desktop 里 `codex resume`（或从历史列表点开）同样会 fork，但此时没有任何 Pins 进程在旁监视，任务 `session_id` 仍停在 fork 前的旧 thread；下一次从看板恢复自然打开旧对话，用户看到的就是"验收过的记录不见了"（p-6c8r 第二次复现）。fork 关系只能从 rollout 首行的 `forked_from_id` 读取——app-server `thread/list` 虽然有 `forkedFromId` 字段，实测恒为 `null`，不可作为判据。因此在控制器之外补两条自愈路径：

- **会话内自愈（前向）**：`pins note` / `pins desc` / `pins done` 执行时，若 `CODEX_THREAD_ID` 与任务 `session_id` 不同，就沿当前 thread 的 `forked_from_id` 链向上查；只有确认它是任务原 session 的 fork 后代才重绑（`_codex_adopt_current_thread`）。这条限制保证"在 A 任务的会话里给 B 任务记 note"不会把 B 误绑到 A 的 thread 上。只要用户在脱管 fork 里执行过任何一条任务级 pins 命令，绑定就已经跟上，不必等到下次恢复。
- **恢复前重定位（后向兜底）**：`_codex-run --resume` 在拉起 TUI 前扫一次 `~/.codex/sessions`，分两步把任务 `session_id` 落到 fork 树上真正在用的 thread（`_codex_advance_resume_session`）：先用 `_codex_resume_anchor` 沿 `forked_from_id` **向上**退回一个自己真有过对话的祖先，再用 `_codex_fork_successor` 从那里**向下**找最新的延续 thread；命中才重绑并恢复。向下推进落 `resume · 恢复前已推进到会话延续 thread：<新>（原 <旧>）`，只发生了向上退回时落 `resume · 恢复前已退回真实对话 thread：<新>（原 <旧> 是没有新对话的空壳 fork）`。

  向上退回这一步是必需的：控制器在 fork 刚出现、用户还没说话时就会重绑，用户随后一句话没说就离开，任务 `session_id` 就永久停在这个空壳上——只向下找的话空壳没有任何子 fork，自愈完全失效，真正在干活的兄弟分支再也接不回来（p-efrz 现场，p-6c8r 第三次复现）。

- **控制器不再用空壳按住绑定**：控制器每轮都会把任务 `session_id` 按回自己绑定的 thread（`_wait_and_name_codex_thread`，让任务始终指向活着的会话）。恢复到空壳 fork 时这个"按住"变成破坏性的：外部刚把 `session_id` 修回真正有对话的分支，几十毫秒内就被空壳按回去，任何修复都留不住——p-efrz 第一次修复后又被打回空壳就是这么发生的。因此加一道让路判定（`_codex_should_yield_binding`）：**自己这条 thread 从没有过对话、而任务指向的那条有**，就改为跟随任务的值并落 `codex-thread-yield` 日志。刚 fork 出来还没说话的新 thread 不受影响——那种情况下任务指向的正是它 fork 自的祖先，继续按住才能把绑定跟到新 thread 上。

##### 判据：什么算"这个 thread 自己的对话"

fork 时 Codex 会把父 thread 的历史整体重放进新 rollout，并把重放出来的每条记录都**重写成 fork 时刻的时间戳**。所以"最后一条用户消息"既证明不了真有人说过话，时间戳还天然比正在旁支里干活的兄弟 thread 更新——p-efrz 的空壳 fork 就是这样在排序里压过了含 07-27/07-28 全部对话的分支。

因此判据是内容而不是时间（`_codex_thread_new_user_ts`）：重放段一定是**父 thread 用户消息的前缀**，逐条比对内容指纹跳过这段前缀，剩下的才是本 thread 自己的新对话，它们的时间戳也才是真实的、可用来在兄弟之间排序。没有新对话的 fork 一律不算延续。父 rollout 已被清理时无从判定重放段，按"全是新对话"处理——宁可多推进一次 fork，也不要把有真实对话的分支误杀成空壳。同理不用文件 mtime 或 `updatedAt`：它们会被 Pins 自己的 `thread/name/set` 写入带偏。

rollout 首行内嵌几十 KB 的 `base_instructions`，所以元数据只读首行前 64KB 并正则取 `id` / `forked_from_id` / `cwd`，不做完整 JSON 解析；用户消息则逐行扫全文，只对含 `"user_message"` 的行做 JSON 解析（其余几 MB 模型输出直接跳过），正文只留 sha1 指纹，结果按 (路径, 大小, mtime) 缓存，同一棵 fork 树里反复比较的父 thread 不重复扫盘。

### 重启

- 显示条件：任务曾经建立过会话（有 `worktree`，状态历史上进入过 doing）；doing 和 done 状态下都可以使用。
- 候选取自本机可执行的 CLI，排除 `owner_tool` 当前对应的那个；每个候选直接成为会话操作菜单里的一条「使用 … 重启会话」，与恢复入口并列。
- 看板先保存 `launch_state=pending`、目标工具和本次 `launch_id`，旧 `owner_tool` / `session_id` 在握手前保持不变。Codex controller 发现新 thread，或 Claude `SessionStart` 收到官方 `session_id` 后，只有本次 `launch_id` 仍匹配 pending restart 才把目标工具和新 session 作为一对写回。终端或 CLI 仅仅 spawn 成功不算切换成功。
- 新工具完成握手后，仍存活的旧 Codex controller 一旦看到任务已经绑定到非 Codex 工具，就结束自己的任务同步职责，不能把映射抢回旧 thread。
- 复用与全新执行相同的权限参数。Claude 仍使用 `--permission-mode bypassPermissions`；Codex 则复用同一份 `inherit` / `on-request` / `never` 解析结果，但不下发首条任务消息——Agent 被放进正确的 worktree 和权限模式里等待后续指令，不会自己开始读任务描述干活。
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

「全新执行 / 恢复 / 切换」每次启动尝试在终点（成功握手、失败或超时）向 `~/.pins/.logs/ui.log` 写一条 `launch-timing`，用于事后分析启动慢在哪一段（p-a49e）：

```text
launch-timing id=p-a49e scene=new tool=claude-code-cli result=ok total=14.2s prep=0.8s term=0.6s ready=12.8s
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
- **Codex 原始启动错误透传**：`_codex-run` 对本次 TUI 的 stderr 做终端转发，标准输入、标准输出和控制终端保持原连接；stderr 原为 TTY 时使用 PTY 保留 `isatty` 和窗口尺寸（随 `SIGWINCH` 同步），非 TTY 时使用 pipe。仅在内存保留最后 20 KB，进程结束后回收，不从共享日志猜测任务归属。非零退出且尚未完成启动握手时，将中文摘要和去除 ANSI 控制序列的原始错误交给现有 `_fail_launch`，复用 `launch_error` / `launch_log_b64` 展示在卡片、详情和诊断面板；新建、重新执行与恢复共用此链路。`workspace routing discovery timed out` 提示“读取账号信息时，工作区路由发现超时，请检查网络和代理设置”，不能仅凭超时断言代理服务失效；未知错误保留原文和退出码，无输出时明确说明。正常退出但未绑定会话仍报告握手失败，已绑定会话后的退出不倒写启动失败。
- 新的重试会覆盖 `launch_id`；旧终端迟到的失败回调因 token 不匹配被忽略，不能把新会话重新打回错误态。
- Codex 环境缺少 `CODEX_THREAD_ID` 时，任务绑定回落到 worktree 和分支定位。

### Codex 控制器退出与孤立实例回收

每个新启动的 Codex 控制器在 app-server 的 Unix socket 就绪后，于同一实例目录写入 `owner.json`：记录控制器与服务的 PID、UID、启动时间、可执行文件，以及服务的规范化工作目录。已有 `thread` 文件继续保存本实例的线程事实；回收不读取任务卡当前的 `owner_tool` 或 `session_id`，因此切换工具不会使旧实例丢失归属依据。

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

### p-t7rs：长期分段诊断与观察窗口

新增计时均为长期低频诊断，写同一份`ui.log`，无新增任务持久字段：

- `agent-launch-phase`：`id/launch/phase/duration_ms/outcome`；包括活跃窗口检查、本机会话记录、目录重建、显式接力同步／预取等待、Codex app-server bootstrap、会话校正、thread基线、TUI spawn与恢复观察。阶段可能包含子调用，不应重复加总。
- `agent-osascript`追加`request_to_return_ms`和`launch`：从接收启动请求到终端操作返回，不声称等于屏幕首帧。
- `agent-launch-milestone milestone=tui-spawn`：从请求到TUI进程spawn的`elapsed_ms`，不代表账号就绪或握手成功，不清pending；旧launch id不能记录到新尝试。
- `launch-timing`保留原来的`total/prep/term/ready`，追加未扣观察的`raw_total`和`observation`，明确20秒只是后台验证。Codex恢复也写控制器回执，能拆出term；成功标准仍为活过观察窗。

默认轮转为2MB／3份备份，不保证覆盖整段观察期。后续待办p-f9t1承接日常效果复核与样本留存；测试输出和截图是临时产物，长期诊断不随任务结束删除。新增埋点不记录任务正文或完整命令。
