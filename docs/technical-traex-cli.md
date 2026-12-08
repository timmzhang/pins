# Pins 技术方案：TRAE CLI Agent 接入

> 创建于 2026-08-31 16:54，最后更新于 2026-09-11 17:30。

## 方案摘要

Pins 将 TRAE CLI 作为第三个独立的交互式 Agent 工具接入，规范值和界面展示值统一为 `trae-cli`。使用 TRAE 品牌图标，并保持独立的会话目录和运行时逻辑。

TRAE CLI fork 自 Codex，且 App Server 提供与 Pins 已使用的 `thread/list`、`thread/name/set` 和 `turn/completed` 同构的协议。因此，接入复用现有任务字段、终端编排、worktree、安全参数和标题语义，只新增一个轻量的 TRAE CLI 控制器。现有 Codex 控制器不能原样复用：它还耦合了 `~/.codex` 信任配置、Unix socket、Codex rollout、Desktop IPC 和 Codex 单写者定位，这些都不是 TRAE CLI 的稳定契约。

本方案不增加任务状态，不增加持久化索引，不迁移其它产品专属资源，也不把 TRAE CLI 伪装成 Codex。

## 用户结果与范围

用户可以在 Pins 看板中完成以下操作：

- 创建任务时预选 **`trae-cli`**。
- 将卡片拖入进行中后，用 TRAE CLI 在任务 worktree 中开始执行。
- 在详情页恢复原 TRAE CLI 会话。
- 从 Claude Code CLI 或 Codex CLI 切换到 TRAE CLI 空会话，也可以从 TRAE CLI 切换到其它工具。
- 在卡片、详情和终端标题中看到正确的 TRAE 品牌、CLI 运行端与 Pins 生命周期状态。
- 继续使用同一套 `owner_tool`、`session_id`、`launch_*` 和成功 `pins start` 事实判断。

本次不包含：

- TRAE CLI 的安装、登录、模型配置或升级。
- TRAE CLI Web、IDE 插件、ACP、远程开发机或 CI 场景。
- 为 TRAE CLI 新增任务字段、数据库、长期缓存或全局后台服务。

## 公开依据与当前验证边界

2026-10-23 核对[官方参数文档](https://docs.trae.cn/cli_command-line-parameters)：公开支持 `traecli`、`--remote`、`--sandbox`、`--cd`、`--add-dir`、`--config`、`resume` 与 `app-server`。[官方 2.0 升级说明](https://docs.trae.cn/cli_get-started-with-trae-cli)提供公开发行入口。

下表和后文中的 RPC、rollout、事件语义记录既有实现与历史验证，不代表官方对协议兼容性的承诺。本轮从官方公开发行清单下载 0.209.1 到临时目录，核对 macOS arm64 压缩包 SHA-256 `16f35e5bf7c5f8aa53783e40eef99c96dd9208227084c2fabd0029cb97b4d813`。已实测版本/help、动态回环 WebSocket App Server、初始化与 `thread/list`，退出后服务已停止。隔离 HOME 未登录，`thread/start` 返回缺少 TRAE 登录令牌，因此命名、恢复与 TUI 完整流程仍待已登录环境验收；没有借用用户凭据或替换本机安装。公开发行清单：[stable/latest.json](https://lf-cdn.trae.com.cn/obj/trae-com-cn/trae-cli/v2/public/stable/latest.json)。

## 既有集成使用的外部能力

下表记录既有实现采用的能力，当前验证边界以上节为准：

| 能力 | 结论 | Pins 用途 |
|---|---|---|
| 产品关系 | TRAE CLI fork 自 Codex，但 TUI 和存储已有独立演进 | 复用协议，不复用产品私有路径 |
| 启动命令 | `traex` 与 `traecli` 是同一 CLI 的入口 | `_find_traex()` 优先找 `traex`，再找 `traecli` |
| App Server | 支持 `ws://127.0.0.1:0`，可由系统分配回环端口 | 每个 Pins 托管会话启动独占 WebSocket App Server |
| 会话协议 | 支持 `thread/list`、`thread/name/set`、`thread/resume` | 会话发现、命名和恢复 |
| 回合事件 | `turn/completed` 只推给持有该 turn 的连接 | 完成标题改追尾 rollout，见「标题同步」 |
| 终端标题 | 支持 `tui.terminal_title` | 沿用原生 spinner 与 thread name 组合 |
| Skills | 默认扫描 `~/.trae/skills` 与 `~/.agents/skills` | Pins Skill 通过通用目录直接可见 |
| 用户配置 | 使用 `~/.trae/traecli.toml` | Pins 不写入 Codex 的 `~/.codex/config.toml` |
| 会话存储 | 使用 `~/.trae/cli/sessions` | 不从 `~/.codex/sessions` 猜 TRAE CLI 会话 |

协议兼容只表示消息结构可复用，不表示生命周期实现可以共享所有分支。Pins 对每项能力都按 TRAE CLI 自身的实时协议和存储边界验证。

## 工具身份模型

规范值为 `trae-cli`。未知历史工具值保持原样，不迁移既有任务，也不自动映射为公开 CLI。

为避免 `base_tool()` 机械去掉 `-cli` 后把两个产品压成同一个 `trae`，完整规范值使用精确分支：`base_tool("trae-cli")` 返回 `trae-cli`，未知值仍返回自身。品牌图标由独立映射共享，不能把“同图标”当成“同工具身份”。

| 场景 | `owner_tool` | 实体键 | 展示名 | 图标 | 运行端 |
|---|---|---|---|---|---|
| TRAE CLI | `trae-cli` | `trae-cli` | `trae-cli` | `assets/cli-icons/trae.png` | CLI |
| Codex CLI | `codex-cli` | `codex` | Codex CLI | Codex 图标 | CLI |
| Claude Code CLI | `claude-code-cli` | `claude-code` | Claude Code CLI | Claude 图标 | CLI |

`norm_agent_tool()` 把 `traex`、`traecli` 和 `trae-cli` 都归一到同一个实体 `trae-cli`，写回任务时只持久化 `owner_tool: trae-cli`。其中 `traex` / `traecli` 是可执行入口别名，`trae-cli` 是 Pins 的规范身份和界面展示值；它们不产生多个任务实体或多个会话类型。未知历史值不迁移，避免 CLI 错误接管其它工具的任务。

托管启动始终注入 `PINS_TOOL=trae-cli`，并在首条 Skill 调用中显式携带 `--tool trae-cli`。TRAE App Server 若没有把父进程环境继续透传给模型 shell，或旧版 Skill 仍提交 `--tool trae`，`pins start` 只在当前 `_traex-run` 注入且通过任务 id 与 runtime 路径校验的 thread 事实存在时，把本次绑定收敛回 `trae-cli`。手工 TRAE CLI 会话只有在能识别到 TRAE CLI 明确注入的环境事实时才自动判定；否则由 Skill 显式传 `--tool trae-cli`，不根据模糊的 `TRAE*` 前缀猜测，品牌变量并不能证明 CLI 进程身份。

## Skill 与软链

通用 Skill 的唯一实体继续位于 `~/.agents/skills/<skill-name>/`，或由该目录中的入口链接到项目独有的实体目录。TRAE CLI 默认扫描 `~/.agents/skills`，因此不需要为了 TRAE CLI 再复制一份 Skill。

```mermaid
flowchart LR
    Entity[通用 Skill 实体<br/>~/.agents/skills/name] --> Traex[TRAE CLI<br/>直接扫描 .agents]
    Entity --> Claude[~/.claude/skills/name<br/>符号链接]
    Entity --> Codex[~/.codex/skills/name<br/>符号链接]
```

具体规则：

- 已经指向 `~/.agents/skills` 或同一项目实体的链接保持原样。
- `~/.trae/skills` 可继续承载 TRAE CLI 专属 Skill，但 Pins 不为通用 Skill 强制创建重复入口。
- 创建或替换任何 Skill 链接前必须检查现有目标；真实目录、文件或指向其它来源的链接一律保留并请求用户判断。
- Claude、Codex 入口分别保持指向通用实体目录的符号链接；TRAE CLI 直接从 `~/.agents/skills/pins/SKILL.md` 发现同一实体。

Pins 不主动清理用户已有的其它 Skill 链接；是否整理重复入口由用户决定。

## 总体架构

```mermaid
flowchart LR
    Board[Pins 看板] --> Tools[AGENT_TOOLS]
    Tools -->|trae-cli| Prepare[准备 worktree 与安全参数]
    Prepare --> Terminal[Ghostty / Terminal.app]
    Terminal --> Runner[_traex-run]
    Runner --> Server[独占 TRAE App Server<br/>ws://127.0.0.1:动态端口]
    Runner --> TUI[TRAE CLI TUI<br/>--remote WebSocket]
    Server <--> TUI
    Runner --> Watcher[thread 与 turn 监听]
    Watcher --> Task[任务卡<br/>owner/session/launch]
    TUI --> Prompt[首条任务消息]
    Prompt --> Start[pins start]
    Start --> Task
```

`_traex-run` 只负责 TRAE CLI 的会话边界：启动、发现、命名、恢复、回合结束和退出清理。worktree 创建、终端 tab 唤起、看板 launch 状态、失败面板和任务状态机继续复用现有实现。

## 工具适配表

在 `AGENT_TOOLS` 中新增 `trae-cli`：

| 适配项 | 设计 |
|---|---|
| `label` | `trae-cli` |
| `find_exe` | `_find_traex`：PATH → `~/.local/bin/traex` → `~/.local/bin/traecli` |
| `prompt` | `$pins start <id>`，显式要求使用 Pins Skill 执行任务启动 |
| `env` | `PINS_TOOL=trae-cli`、任务 id、launch id、控制器实例路径 |
| `flags` | `_traex_flags(worktree)` |
| `prepare` | 只做 TRAE CLI 必需的能力检查，不写 `~/.codex/config.toml` |
| `pre_worktree` | `true`，由 Pins 在终端外预建任务 worktree |
| `runner` | `traex`，取代现有只区分 `auto_title=true/false` 的布尔分支 |
| `resume_args` | TRAE CLI 自身的 `resume` 子命令与同一套安全参数 |

`runner` 是一个有限枚举，而不是通用插件框架：`plain` 对应现有 `_agent-run`，`codex` 对应 `_codex-run`，`traex` 对应 `_traex-run`。这消除 `auto_title=True` 实际等于“硬编码启动 Codex”的隐含语义，同时不引入动态插件加载、注册表文件或新的持久配置。

## 启动参数与安全策略

TRAE CLI 与 Codex 都需要在任务 worktree 外写入 Pins 任务库和 Git 公共元数据。`_traex_flags()` 复用已有目录计算，但使用 TRAE CLI 自己的 CLI 参数和配置根：

- 默认省略 `--ask-for-approval` 和 `--permission-mode`，继承用户的 TRAE CLI 配置。
- 默认使用 `--sandbox workspace-write`。
- 显式启用 workspace-write 下的网络访问，确保 `pins done` 可以推送。
- 将 `~/.pins`、`~/.local/bin` 和仓库主目录的父目录加入可写目录。
- 用 `-C <任务 worktree>` 固定任务根目录。
- 设置 `tui.terminal_title=["spinner","thread"]`，让 TRAE CLI 保留原生运行态动画。
- 对确实需要完整本机能力的仓库沿用现有受控白名单；白名单仍需逐仓审查，不能因为 TRAE CLI 支持 `danger-full-access` 就自动扩大。

Pins 不写入 `~/.trae/traecli.toml` 的长期权限、模型或登录配置。目录信任若无法由一次性启动参数安全表达，启动保留 TRAE CLI 原生确认屏，不静默修改用户配置。

## 全新执行与会话绑定

```mermaid
sequenceDiagram
    actor User as 用户
    participant Board as Pins 看板
    participant Runner as _traex-run
    participant Server as TRAE App Server
    participant TUI as TRAE CLI TUI
    participant Start as pins start
    participant Task as 任务卡

    User->>Board: 选择 TRAE CLI 并启动
    Board->>Task: launch_state=pending + launch_id
    Board->>Runner: 在任务 worktree 启动
    Runner->>Server: ws://127.0.0.1:0
    Server-->>Runner: 实际回环端口
    Runner->>Server: thread/list 记录基线
    Runner->>TUI: --remote ws://127.0.0.1:port + 任务 prompt
    TUI->>Server: 创建 thread
    Runner->>Server: thread/list 发现新增 thread
    Runner->>Runner: 写入控制器 thread 事实
    Runner->>Server: thread/name/set 为 ⏳ 任务标题
    TUI->>Start: 使用 Pins Skill 执行 start
    Start->>Runner: 读取当前控制器 thread 事实
    Start->>Task: owner_tool=trae-cli + session_id + start 事件
    Task-->>Board: 清除 launch_*，启动成功
    Note over Runner,Start: thread 出现 120 秒后任务仍未绑定到它，Runner 代为执行同一条 pins start --session
```

**thread 发现与控制器同寿命。** TRAE App Server 的 `thread/list` 只列出已有用户消息的
thread：`thread/start` 刚建出的空 thread 不在列表里（用临时 App Server 实测：`thread/start`
后 `thread/list` 仍返回空，见 p-jexw）。全新执行的 prompt 在 TUI 加载完模型列表后才提交
（本机实测约 50 秒，机器负载高时更久），切换工具开出的空会话更要等用户敲下第一条输入。
旧实现只找 120 秒就退出发现循环，p-33p5 的用户第一条输入晚了 14 秒，控制器已经放弃，
10 分钟后卡片报「启动失败」而终端里的会话一直正常。现在发现循环一直跑到控制器退出：
未绑定阶段前 120 秒每 0.5 秒查一次，之后降到 2 秒。Codex 控制器同规则。

**全新执行的 `pins start` 兜底。** 注入 `$pins start --tool trae-cli <id>` 后，模型应当在会话里
执行 `pins start` 完成握手，但 TRAE CLI 的模型看到 `pins show` 里 `status: doing`、已有
worktree/branch，就可能认定「任务已经启动」而只读描述、直接干活（p-mq31 现场：Skill →
`pins show` → 读设计稿 → 开始改代码，全程没有 `pins start`），任务于是永远停在
`launch_state=pending`，600 秒后被记成「启动失败」，`session_id` 也不会绑定。控制器因此在
execute 模式下（有 `launch_id`、不是切换或恢复）多做一件事：注入 prompt 的 thread 出现后
120 秒（`TRAEX_START_FALLBACK_GRACE`），若任务仍未绑定到这条 thread（`session_id` 为空，
或仍是重新执行前的 `launch_session`），就以子进程执行同一条真实
`pins start <id> --tool trae-cli --session <thread>`。这不是伪造成功：这条 thread 由本次独占
App Server 承载、首条用户消息就是任务 prompt，按定义就是任务会话；走真实 `pins start`
让 start 事件、session、启动状态清除和标题同步与模型自己执行完全一致，模型之后再执行
`pins start` 只是同 session 的幂等重绑。子进程输出全部捕获，不写到 TUI 占用的终端；
结果记 `ui.log` 的 `traex-start-fallback` / `traex-start-fallback-fail`。切换工具的空会话没有
任务 prompt，仍走「发现后直接写回 session」的原规则，不触发这条兜底。

控制器运行时目录位于 `$TMPDIR/pins-runtime/traex/<task-id>-<pid>/`，只保存当前实例的 endpoint 与 thread 事实。它是可丢弃派生状态：控制器退出即删除，异常残留由现有 runtime GC 按进程存活情况回收，不进入任务库、Git 或长期配置。

`pins start` 对托管 TRAE CLI 的绑定规则：

1. 显式 `--session` 始终优先。
2. 当前进程存在由 `_traex-run` 注入且路径归属当前任务实例的 `PINS_TRAEX_THREAD_FILE` 时，短暂等待控制器写入 thread 事实并读取；该精确事实同时覆盖旧 Skill 误传的 `--tool trae`，只把本次托管绑定收敛为 `trae-cli`。
3. 只有 task id、launch id、目标工具和控制器实例全部匹配时才绑定，防止旧启动尝试覆盖新重试。
4. 无控制器事实时不从 `~/.trae/cli/sessions` 按时间猜最近会话；手工会话需由确认过的 TRAE CLI 环境标识或显式 `--session` 提供。
5. 成功的 `pins start` 进度事件仍是唯一启动成功事实。提前发现 thread、写入 `session_id` 或终端已经打开都不能替代它；控制器的兜底也是通过执行真实 `pins start` 产生这条事件，而不是绕过它。

## 恢复与跨工具切换

恢复继续使用任务当前的 `owner_tool` 和 `session_id`：

- `base_tool(owner_tool) == "trae-cli"` 时，`_task_resume_tool()` 返回 `trae-cli`；未知历史工具没有专属恢复入口。
- 点击恢复时先在 `~/.trae/cli/sessions` 定位该 thread 的 rollout，并用 `lsof` 检查 `traex` 可写 fd；原会话仍有写入者时直接聚焦它所在的终端，不再启动第二个 pane。
- 原会话已经关闭时，`_traex-run --resume <session>` 才启动独占 App Server，再让 TRAE CLI TUI 通过 WebSocket 恢复对应 thread。
- 恢复前沿用 `_ensure_resume_branch()`，拒绝在错误分支启动。
- 恢复不下发任务 prompt，不自动执行任务，也不改变任务状态。
- rollout 只用于核验已知 `session_id` 当前是否有写入者、以及反查其精确 tty；不按目录时间猜最近会话，也不从内容推导任务归属。
- 新 App Server 必须真正取得该 rollout 的写入权，才记录“恢复成功”；仅仅 spawn TUI 不算成功。

```mermaid
flowchart LR
    A[点击恢复] --> B[在 ~/.trae/cli/sessions 定位该 thread 的 rollout]
    B --> C{lsof 是否有 traex 可写 fd}
    C -->|"有：原会话还活着"| D[反查精确 tty<br/>聚焦它所在的终端]
    D --> E[不创建第二个 pane<br/>不写 launch_error]
    C -->|"没有：原会话已关闭"| F[_ensure_resume_branch 校验分支]
    F --> G[_traex-run --resume 起独占 App Server]
    G --> H{是否真正取得 rollout 写入权}
    H -->|否| I[恢复失败，不记成功]
    H -->|是| J[TUI 经 WebSocket 恢复 thread<br/>不下发 prompt、不改任务状态]
```

切换到 TRAE CLI 时：

- 保留旧 `owner_tool` 和 `session_id`，先写 `pending restart + launch_id + launch_tool=trae-cli`。
- TRAE 控制器发现新的空 thread 后，只有 launch id 仍匹配才原子写回 `owner_tool=trae-cli` 与新 `session_id`。「新的空 thread」要等用户提交第一条输入才会出现在 `thread/list` 里，所以发现循环不设上限、随控制器同寿命（见上文）。
- 仅仅 spawn 终端或 App Server 不算切换成功。
- 旧 Codex 控制器看到任务已绑定到 `owner_tool=trae-cli` 后，沿用现有“让出同步职责”规则。

从 TRAE CLI 切换到 Claude 或 Codex 使用同一套机制，不需要新增“来源工具”字段。

## 标题同步

TRAE CLI 使用与 Codex 相同的可见语义：

| 时机 | thread name | 终端表现 |
|---|---|---|
| `pins start` 成功 | `⏳ 任务标题（p-id）` | TRAE 原生 spinner + thread name |
| `pins rename` | `⏳/✅ 新标题（p-id）` | 当前 App Server 推送更新 |
| `pins done` 执行中 | 保持 `⏳` | 不在最终总结前提前显示完成 |
| rollout 写入 `task_complete` / `turn_aborted` | `✅ 任务标题（p-id）` | 最终总结结束后切换 |
| TUI 退出 | 按任务最终状态写一次普通 OSC 标题 | 退出后的静态标签仍可识别 |

托管 TRAE CLI 与托管 Codex 一样，不写 Ghostty 持久 tab override。App Server 控制器活着时，TUI 会自己持续输出带 spinner 的 surface title；tab override 会永久遮住它。TRAE CLI 只发现同任务的独占 endpoint，不能借用其它任务或其它品牌的 App Server。

### 完成标题只认 rollout（p-rp81 修正）

最初的方案把完成标题挂在 App Server 的 `turn/completed` 上，并明确不读 TRAE rollout。实测这条通知
**只推给持有该 turn 的连接**——也就是 TUI 自己的 `--remote` 连接；Pins 控制器另开的旁路监听连上、
`initialize` 成功、连接全程不断，却一条 `turn/completed` 都收不到。结果是任务已经 `done`、
最终总结也输出完了，thread name 仍停在 `⏳`（现场：`ui.log` 有 `traex-thread-name-defer`，
之后既没有 `traex-done-title-ready` 也没有 `traex-turn-watch-fail`）。同一份日志里 Codex 侧的
`codex-done-title-ready` 同样从未出现过一次，Codex 的 `✅` 全部由它自己的 rollout 兜底写出——
两个品牌的旁路监听都不可用，只是 Codex 有兜底、TRAE CLI 没有。

因此完成标题改为**只认 rollout**，并复用 Codex 已有的追尾实现：

- `pins done` 若由持有该任务的 TRAE CLI 会话自己执行（环境里有本任务的 `PINS_TRAEX_ENDPOINT_FILE`），
  先记下当时的 rollout EOF 与当前 `turn_id`，再 detach 一个 `_codex-done-title-wait --brand trae-cli`
  进程；它等到同一 `turn_id` 的 `task_complete` / `turn_aborted` 写盘后，才通过控制器 endpoint
  `thread/name/set` 写 `✅`。
- 看板或别的进程触发的 `done`（环境里没有本任务的控制器事实）立即写 `✅`，不需要等待。
- 控制器的 renamer 线程**永不写 done 态标题**：它 0.1 秒轮询任务文件，任务一落 `done` 就会抢在最终
  总结前改名（p-fgg2）。改名职责整体交给上面的追尾进程，`turn/completed` 监听线程随之删除。
- 定位不到 rollout 或当前回合时保留 `⏳`，并在 `pins done` 输出里明确告警，绝不提前切换。

`~/.trae/cli/sessions` 与 `~/.codex/sessions` 的 rollout JSONL 事件同构（`turn_context` /
`task_started` / `task_complete` / `turn_aborted`），所以 `_codex_rollout_path`、
`_codex_current_turn_id`、`_wait_for_codex_rollout_turn_end` 直接按 `THREAD_STORE_BRANDS` 的
品牌参数复用，只新增 TRAE 侧的写名字函数 `_sync_traex_thread_title`。

托管 TRAE CLI 与托管 Codex 一样，不写 Ghostty 持久 tab override。

## 看板交互与视觉

看板不增加新入口或新弹层，只把 TRAE CLI 加入现有工具候选：

- `TOOL_LBL["trae-cli"] = "trae-cli"`。
- `TOOL_ICON_FILE["trae-cli"] = "trae"`，复用 `assets/cli-icons/trae.png`。
- `parseTool("trae-cli")` 必须先做完整值精确匹配，再处理其它工具；展示为 `trae-cli`。
- `norm_agent_tool()` 先把 `traex` / `traecli` 归一为 `trae-cli`，`resumeTool()` 只处理规范值 `trae-cli`。
- 创建表单、首次启动、失败重试、详情切换和卡片运行行共享同一映射。
- 当前工具为 `trae-cli` 时，切换菜单按实体键排除 `traex` / `traecli` 别名对应的同一实体，但继续显示 Claude 与 Codex。
- “未检测到可用的 AI 工具”文案扩展为 Claude Code、Codex 或 `trae-cli`。

![视觉稿：首次启动与详情切换中的 TRAE CLI 候选](img/technical-traex-cli/01-tool-picker.png)

视觉稿源码保存在 [docs/img/technical-traex-cli/src/01-tool-picker.html](img/technical-traex-cli/src/01-tool-picker.html)。

## 失败与恢复边界

| 失败点 | 用户结果 | 持久状态 |
|---|---|---|
| 未找到 `traex` / `traecli` | 启动失败面板提示安装 TRAE CLI | `launch_state=error` |
| App Server 未输出可用端口 | 展示启动日志与重试/切换按钮 | 旧 owner/session 不变 |
| WebSocket 初始化失败 | 不启动 TUI，避免无控制器会话 | 当前 launch 失败 |
| 新 thread 未出现 | 进入握手超时，不能伪装成功；控制器仍在，用户之后提交首条输入时照常发现并绑定，卡片自愈 | `session_id` 不覆盖 |
| thread 已出现、模型 120 秒内未执行 `pins start` | 控制器代为执行真实 `pins start --session`，卡片正常进入已启动 | 与模型自己执行一致 |
| `pins start` 未成功（含兜底子进程失败） | doing 卡保持“启动失败”，`ui.log` 记 `traex-start-fallback-fail` | `start_succeeded=false` |
| `thread/name/set` 失败 | 任务执行继续，记录标题同步告警 | 生命周期不回滚 |
| rollout 回合无法定位 | 保留 `⏳` 并在 `pins done` 输出告警，退出时再写静态标题 | 不提前显示 `✅` |
| TUI/App Server 异常退出 | 控制器写 launch error，并清理实例目录 | worktree 保留 |
| 恢复时分支不匹配 | 拒绝启动并提示分支问题 | 原会话绑定保留 |
| 恢复时原 thread 仍有写入者 | 聚焦原终端，不创建第二个 pane | 不新增恢复日志或 launch 状态 |
| 恢复 TUI 未取得 thread 写入权 | 明确记录恢复失败，不误报成功 | 原 owner/session 保留 |

所有异步回调继续校验 `launch_id`。旧启动的迟到失败、迟到 thread 或迟到完成事件都不能覆盖更新的一次启动。

## 最小复杂度与升级条件

本方案复用已有任务真源、launch 状态、终端唤起、worktree 和 App Server 协议，只增加一个产品边界清晰的控制器。明确放弃以下低价值复杂度：

- 不做其它产品到 TRAE CLI 的全量迁移器。
- 不维护跨产品 Skill 索引或同步缓存。
- 不给任务新增 `trae_cli_session_id`。
- 不用最近修改时间猜 session。
- 不抽象成可动态加载的任意 Agent 插件系统。

~~不读取 TRAE rollout 兜 `turn/completed`~~ 这条已在 2026-09-01 按下面的升级条件废除：
`turn/completed` 在托管会话中真实漏报（p-rp81），完成标题因此长期错误，改为只认 rollout。

只有出现以下真实证据才升级：

- TRAE App Server 的协议与 Codex 持续分叉，且适配分支开始重复故障。
- ~~`turn/completed` 在托管会话中真实漏报，导致完成标题长期错误。~~（已发生，见「完成标题只认 rollout」）
- 用户明确需要手工打开的 TRAE CLI 会话自动绑定，而当前环境没有稳定 session 事实。
- 多个新 Agent 工具继续加入，有限 `runner` 枚举明显重复到难以维护。

在这些条件出现前，不增加迁移服务、全局 hook、长期 daemon、额外缓存或通用插件框架。
