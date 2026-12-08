# Pins 技术方案：AI 会话标题

> 创建于 2026-08-12 14:22，最后更新于 2026-09-08 11:05。

## 一句话

任务卡是标题的唯一真相源；Pins 把它算成一个标题字符串，交给 Claude、Codex 或 `trae-cli` 写进自己的原生会话名，再由 AI TUI 通过 OSC 把它显示到终端标签上。终端 override 只是原生通道够不着时的兜底。

## 标题长什么样

```text
⠹ ⏳ 分析会话标题方案（p-xxxx）
│  │  └───────────┬────────────┘
│  │              ├─ 任务标题：任务卡 title
│  │              └─ 任务 id：避免同名任务混淆
│  └─ 生命周期：doing 为 ⏳；最终回复输出完毕后才是 ✅
└─ AI TUI 的原生 spinner：只在 AI 工作时出现，不写进任何持久存储
```

写进 Claude session title、Codex / TRAE CLI thread name 的只有 `⏳ 分析会话标题方案（p-xxxx）` 这一段。

### 标题不标注父子角色

父任务和它的子任务各占一个终端 tab；要在这些 tab 之间分辨父子，靠的是**任务标题本身**——子任务在创建时就带上父任务的主题词作统一前缀（SKILL.md 规则 5「子任务标题统一前缀」）。

运行时不往标题里注入 `◆` / `↳` 之类的角色符号：那只是把命名问题换个地方解决，标题变长、多一层要维护的派生逻辑，而标题写得好的任务本来就不需要它。这条是刻意的取舍，不是遗漏。

标题末尾的规范任务身份 `（p-xxxx）` 是 tab 定位的匹配依据（`_ghostty_set_tab_title` 的 `wantedSuffix`、`_codex_activate_existing_session` 同理），任何时候都不能改动或往后追加内容。

## 一个会话只持有一个任务

`session_id` 在一次会话里恒定，所以「在父任务会话里 `pins start <子id>`」会把同一个 thread 写进第二张卡。这不是理论风险，是两条确定的故障链：

```mermaid
flowchart TD
  A["父任务会话执行<br/>pins start p-esc9"] --> B["同一个 session_id<br/>落进第二张卡"]
  B --> C1["Codex：从子卡『恢复』<br/>already has an active writer"]
  B --> C2["Claude：_task_for_claude_session<br/>映射不再唯一"]
  C2 --> D1["标题同步降级"]
  C2 --> D2["旧会话 prompt 阻断降级"]
  C2 --> D3["takeover 判定降级"]
```

`cmd_start` 因此有两道方向相反的会话闸门：

| 闸门 | 防的是 | 触发条件 | 出口 |
|---|---|---|---|
| `--takeover` | 别的会话来抢**这张**卡 | 卡片已绑另一个 Claude session 且仍在 doing | `pins start <id> --takeover` |
| `--switch` | 这个会话去绑**另一张**卡 | 当前 `(工具, session)` 已持有其它 doing 卡 | `pins start <id> --switch` |

`--switch` 只清旧卡的 `session_id` 并写一条 `pins: maintenance · 会话已切换到 <新id>，本卡解除会话绑定`；状态、worktree、`owner_tool` 都保留——它们仍是那张卡的真实事实。已经 `done` 的卡不算持有，「做完一张接着做下一张」照常可用。

`UserPromptSubmit` hook 看到提交方 session 与卡片 `session_id` 不一致时，默认按「已被另一个会话接管」阻断。但 Claude Code 会把正在进行的同一对话**续写成新 session**（例如转成后台会话，新 transcript 标 `sessionKind: bg`）：对话历史整份搬进新 id，卡片上仍是旧 id，于是用户自己的会话被误拦（p-t1qc）。判别依据是 Claude 自己落盘的事实——旧 transcript 尾部的 `{"type":"continued-in","continuedInSessionId":<新 id>}`：

- **同一会话可能被续写多次**：原终端转后台一次、看板「恢复」旧 id 后又转后台一次，旧 transcript 会留下两条 `continued-in`，产生两份一模一样的兄弟副本。被恢复过的会话会在第一条记录之后继续追加对话，所以 `_claude_session_children(session)` 逐行扫全文件（只解析含标记的行，1 MB 级 transcript 约 2 ms），返回全部子会话；`_claude_session_continued_into(old, new)` 沿续接树最多展开 5 层；`_claude_session_tip(session)` 每层取最后一次续写，得到最新副本。不建索引、不缓存，只在会话不一致或看板恢复时调用。
- **只认最新副本**：提交方正是卡片会话的最新副本时，把卡片 `session_id` 改成它，写一条 `pins: maintenance · Claude 会话续接：<旧> → <新>`，`ui.log` 记 `claude-session-continued`，本次 prompt 放行。改绑写盘失败也放行，只记 `claude-session-continued-fail`。若两份兄弟副本都放行，谁先提交谁就抢走卡片。
- **较早的兄弟副本**：提交方是续写树里的较早副本时，卡片顺手改绑到最新副本，本次输入被阻断，文案说明这是转后台复制出的较早副本、最新副本是谁、怎么关掉（后台会话在 `claude agents` 面板按 Ctrl+X，终端会话直接关终端）。
- 续写前的旧副本（例如从别处恢复了旧 id）再提交时，反向查到续接链，阻断文案指向续写后的会话。其余不一致（无法从续接树认出的兄弟副本、真正被 `--takeover` 的旧会话）统一摆出两边 session id 和关闭方法，不再断言「被另一个会话接管」。
- **看板「恢复」不再打开被续写过的旧 id**：`board_launch_agent` 对 Claude 先用 `_claude_session_tip` 走到最新副本并改绑，从源头上不再分出兄弟副本。最新副本仍在 Claude 后台运行时（`~/.claude/sessions/<pid>.json` 中 `kind=bg` 且 pid 存活，见 `_claude_live_background_job`），改用 `claude attach <job>` 把它接回终端，而不是 `--resume` 另开一个写入者；attach 不带 `--name` / `--settings`，后台会话本身已带着 hooks 和标题在跑。
- 真正的 `--takeover` 不会留下 `continued-in`，判定不变。

存量脏数据（闸门之前留下的父子共享 thread）不会被自动修复，只在读取侧退化：`_task_for_claude_session` 在映射不唯一时先取仍在 doing 的、再取 `started_at` 最新的，并写一行 `claude-session-ambiguous` 到 `ui.log`。旧实现在这里直接返回 `None`，标题就此静默停住且无迹可查。

## 数据流向总图

```mermaid
flowchart LR
    subgraph P["① Pins（真相源）"]
        direction TB
        Card["任务卡<br/>title / status / session_id"]
        Board["看板 · CLI<br/>算出期望标题"]
        Card -->|"读任务卡"| Board
    end

    subgraph A["② AI 会话进程"]
        direction TB
        subgraph CL["Claude：只有 TUI 一个常驻进程"]
            direction TB
            CHook["Hook 子进程（每次触发起停）<br/>SessionStart / UserPromptSubmit / Stop"]
            CTUI["claude TUI<br/>持久 session title"]
            CHook -->|"返回 sessionTitle"| CTUI
        end
        subgraph CX["Codex：控制器 + App Server + TUI 三个进程"]
            direction TB
            Ctrl["_codex-run 控制器"]
            Srv["codex app-server<br/>持久 thread name / turn 事件"]
            XTUI["codex TUI（--remote）"]
            Ctrl -->|"启动并独占"| Srv
            Ctrl -->|"启动"| XTUI
            Srv <-->|"RPC + thread/name/updated"| XTUI
        end
    end

    subgraph T["③ 终端应用（Ghostty / Terminal.app）"]
        direction TB
        Surf["Terminal Surface / Tab<br/>显示动态标题"]
        Ovr["Tab override / custom title<br/>持久覆盖，优先级更高"]
    end

    Board -->|"启动会话 --name 首屏标题"| CTUI
    Board -->|"启动会话"| Ctrl
    Card -->|"Hook 读任务卡"| CHook
    Board -->|"thread/name/set"| Srv
    Ctrl -->|"rollout 回合结束后写 ✅"| Srv
    CTUI -->|"OSC：spinner + 会话名"| Surf
    XTUI -->|"OSC：spinner + thread name"| Surf
    Board -.->|"osascript 兜底<br/>仅原生通道够不着时"| Ovr
    Ovr -.->|"存在时压住 OSC"| Surf

    style P fill:#fafafa,stroke:#d4d4d8,stroke-width:1px,color:#52525b
    style A fill:#fafafa,stroke:#d4d4d8,stroke-width:1px,color:#52525b
    style T fill:#fafafa,stroke:#d4d4d8,stroke-width:1px,color:#52525b
    style CL fill:#ffffff,stroke:#e4e4e7,stroke-width:1px,color:#71717a
    style CX fill:#ffffff,stroke:#e4e4e7,stroke-width:1px,color:#71717a
```

图里三段实线主链路即：**Pins → Claude / Codex → 终端**；虚线是原生通道够不着时的终端兜底，不是主路径。

反方向只有一条：会话里执行 `pins start` / `pins done` 时，由 pins 命令自己回写任务卡，标题随后按同一条主链路重新流一遍。

## 名词速查

| 名词 | 简单解释 | 在标题链路中的职责 |
| --- | --- | --- |
| TUI | Terminal User Interface，运行在终端里的交互界面进程 | 接收输入、渲染 spinner 和会话名，并通过 OSC 请求终端更新标题 |
| PTY | Pseudo Terminal，内核提供的一对伪终端端点 | TUI 连接 slave，终端模拟器持有 master；两端转发输入、输出和 OSC 字节 |
| OSC | Operating System Command，嵌入终端输出流的控制序列 | 请求终端更新当前 Terminal Surface 的动态标题，不是普通日志，也不是 macOS API |
| App Server | Codex 的会话控制进程 | 管理 thread、turn、工具和审批；托管模式下 TUI 通过 `--remote` 连接它，Claude 链路没有这一层 |
| Hook | Claude 在特定事件点 fork 的短命子进程 | 读任务卡并返回 `sessionTitle`；执行完即退出，不是常驻服务 |
| Ghostty / Terminal.app | 终端模拟器应用 | 读取 PTY master，渲染字符并解释 OSC |
| Tab | 终端应用中的导航与布局容器 | 承载一个或多个 Terminal Surface；Ghostty 的一个 Tab 可以拆分多个 Surface |
| Terminal Surface / Pane | 真正绑定 PTY、显示 TUI 的终端视口 | 接收动态 OSC 标题；同一 Tab 内不同 Surface 可以拥有不同标题状态 |
| Override | 终端应用保存的持久标题覆盖 | 优先级高于动态 OSC，只作为受控兜底使用 |

## Claude 和 Codex 的进程差别

这是两条链路唯一的结构性差异：

| | Claude | Codex |
|---|---|---|
| 常驻进程 | 只有 TUI 一个 | `_codex-run` 控制器 + `app-server` + TUI 三个 |
| 谁存持久标题 | TUI 自己（session title） | app-server（thread name），落在共享数据库 |
| Pins 怎么写标题 | 只能间接：Hook 在 `UserPromptSubmit` 返回 `sessionTitle` | 直接：连 app-server 的 Unix socket 调 `thread/name/set` |
| 空闲时能否改名 | 不能，等下一次 prompt 或 resume 补齐 | 能，app-server 常驻并把 `thread/name/updated` 推给 TUI |
| 完成信号 | `Stop` Hook（缺席时 90 秒宽限期兜底） | rollout 的 `task_complete` / `turn_aborted`（托管持续监听，手工会话用独立追尾） |

要点：**Claude 没有 server 进程**，它的 Hook 是每次事件 fork 出来、执行完就退出的短命子进程，不是常驻服务，所以 Pins 无法在会话空闲时主动推标题。Codex 的 app-server 才是常驻会话控制面（管 thread / turn / 工具 / 审批），托管会话的 TUI 用 `--remote` 连它；只有**当前 TUI 连着的那个** app-server 写名字才会实时刷新界面，别的 app-server 只能改到共享数据。

## OSC 与 override 的关系

OSC（Operating System Command）是 TUI 写进 PTY 输出流的一段控制序列（`ESC ] 0 ; <title> BEL`），终端解析后更新当前 surface 的标题，不是日志也不是 macOS API。它的三个性质决定了整套设计：

- **动态**：AI 能持续刷新 spinner 帧和会话名，所以主链路必须留给 OSC。
- **surface 级**：每个 TUI 各自拥有所在 surface 的标题。
- **可被覆盖**：Ghostty `set_tab_title` / Terminal.app custom title 是持久 override，写下去就永久压过 OSC，spinner 从此不可见。

所以托管会话运行期间禁止写非空 override，并主动清理历史 override；`✅` 这类"会话已空闲、原生通道推不动"的场景才允许写 override，而且下一次 `UserPromptSubmit` 前要收回。Ghostty 的 override 作用于整个 tab，会连带遮住同 tab 其它 pane，定位不到唯一 tab 时宁可跳过。

## Claude 会话按 tty 定位 tab

Claude 分支写或清 override 时，**不按工作目录匹配 tab**（p-ecnu）。Claude TUI 的 surface 不上报 cwd，用户在同一 worktree 另开的普通 shell tab 反而总能按 cwd 命中。p-8h0c 的 `✅` 就这样写到了隔壁 tab，日志是 `tab-override-set … hit=cwd-selected|…/ClashX_p-8h0c`。

定位顺序改为：

1. **会话 tty 标记**：`_claude_session_tty()` 沿父进程链找第一个带 tty 的祖先，也就是 Claude 进程本身。AppleScript 向这个 tty 写一次临时 OSC 标题，紧接着扫描同名 terminal，最多重试 5 次。回合进行中 Claude 每帧都在重绘 spinner，写入和扫描必须挨在一起，从 Python 写完再起 osascript 实测会被覆盖。定位后立刻把 surface 还原成任务标题。
2. **任务身份标题**：标题末尾的 `（p-xxxx）`，再退到全局唯一命中的标题前缀锚点。

tty 只在确定运行于持有该任务的 Claude 会话里时才探测：

| 入口 | tty 来源 |
|---|---|
| 持有者会话执行 `pins start` / `rename` | 现场探测 |
| 持有者会话执行 `pins done` | 写入延后标记，交给 `Stop` hook |
| `Stop` hook | 现场探测，取不到时用延后标记里的值 |
| `UserPromptSubmit` 收回 override / 后台清理 | hook 进程探测后传给 detach 的子进程 |
| 看板或别的会话触发 | 不探测，只按任务身份标题 |

日志里 `hit=tty-marker` 表示按 tty 命中。Codex 分支的定位规则不变。

## 完成态边界

`pins done` 落盘、最终回复输出完毕、标题变 `✅` 是三个不同时刻，必须按这个顺序：

1. `pins done` 通过交付门禁，任务状态落盘，**标题仍是 `⏳`**；
2. Claude 收到 `Stop` / Codex rollout 写入回合结束事件，说明用户已经看完最终回复；
3. 这时才写 `✅`。

提前显示 `✅` 会让用户以为结束了而 Ctrl+C 掐掉还没输出完的回复。看板或其它会话触发的 `done` 等不到目标会话的回合结束信号，允许立即写。

## 支持边界

| 场景 | 持久标题 | 终端显示 | 完成信号 |
|---|---|---|---|
| Pins 托管 Claude | `--name` + `sessionTitle` | 回合中原生 OSC；完成后受控 override | `Stop`，缺席则宽限期兜底 |
| 手工 Claude CLI / Desktop | `UserPromptSubmit.sessionTitle` | 下次 prompt 时刷新 | `Stop` |
| Pins 托管 Codex | `thread/name/set` | 原生 `spinner + thread` | rollout 回合结束信号 |
| 手工 Codex CLI / Desktop | `thread/name/set` | 原生刷新或受控兜底 | rollout 回合结束信号 |
| Pins 托管 `trae-cli` | `thread/name/set` | 原生 `spinner + thread` | rollout 回合结束信号 |
| 非 Pins 会话 | 不改 | 不改 | 不适用 |

## 退化规则

- 标题同步失败不阻断 `pins start`、任务执行、Git 交付或状态落盘。
- 定位不到唯一 tab 就跳过，不做模糊写入；Ghostty / Terminal.app 未运行时不唤起它们。
- 沙箱内 Apple Events 不可用时委托主看板执行，并如实报错，不静默吞掉。
- 持久会话名写成功 ≠ 当前终端已刷新，日志必须区分两者。
- 终端 override 只保存派生显示结果，不能反向覆盖任务卡的标题、状态或会话归属。

Agent 启动、恢复与工具切换规则见 [Pins 技术方案：Agent 任务执行](technical-agent-execution.md)。
