# Pins 技术方案：数据存储与运行状态

> 创建于 2026-08-09 14:56，最后更新于 2026-09-20 09:50。

Pins 的数据设计分为四个部分：**任务数据、任务执行、任务库同步和本机状态**。任务数据保存长期事实。任务执行保存可恢复的执行状态。任务库同步使用 Git 传递任务文件和附件。本机状态只服务当前机器的协调、诊断、加速和临时通信。

## 文件结构

以主仓 `~/workspace/HelloWorld/` 和任务 `p-4k7m` 为例。标准 Markdown 不能可靠指定标题颜色，不同预览器也可能使用不同主题，因此每个编号使用独立标题和代码块，不依赖颜色表达层级。

### ① 任务库

**所有权**：Pins 自有

**生命周期**：长期保留，其中任务数据支持跨设备同步

```bash
$PINS_DIR/                                  # 默认 ~/.pins
├── tasks/
│   └── p-4k7m.md                           # 任务文件
├── assets/
│   ├── img-20260811-080000-a1b2c3.png      # 任务图片
│   ├── doc-20260813-151000-c3d4-analysis.md # 任务过程文档
│   └── .trash/                             # 30 天软删除恢复区
├── chats/
│   └── p-4k7m.jsonl                        # AI 对话 sidecar（见 technical-session-records.md）
├── .cache/
│   └── chat-sync/
│       └── p-4k7m.json                     # 对话读取游标，可重建，不同步
├── .locks/                                 # 本机锁，不同步
│   ├── task-store.lock                     # 任务文件提交锁
│   ├── idea-order.lock                     # 灵感全局 seq 计算与写回锁
│   ├── git-sync.lock                       # 任务库 Git 操作锁
│   └── tasks/
│       └── p-4k7m.lock                     # 单任务操作锁
├── .logs/                                  # 本机诊断日志，不同步
│   ├── ui.log
│   ├── codex-app-server.log
│   └── tool-detect.log
├── .gitignore
└── .git/                                   # 可选：pins git-init 创建
```

普通任务使用完整 frontmatter 和“描述 / 补充 / 关联文档 / 进度日志”正文骨架。处于
`idea` 状态的灵感使用极简格式：frontmatter 仅保留 `id/status/kind/seq/created/updated`
与可选 `pinned`，正文就是未经分段的文本和 Markdown 图片引用。全部灵感共用一条整数
`seq` 数轴：值越小越靠前，置顶卡的值整体小于普通卡；初始重排使用步长 100，插入优先取
相邻值中点，整数空位耗尽时才按当前视觉顺序重排全列表。新建或正文更新进入所属区域顶部，
置顶进入置顶区顶部，取消置顶进入普通区顶部；拖动只能在相同 `pinned` 状态内发生。
跨任务的序号计算和写回由 `.locks/idea-order.lock` 串行化。`pinned` 取消时直接删字段。转为待办时原地补齐正式字段、把原文包入“描述”，
删除 `kind/seq/pinned` 并开始进度日志；id、created 与附件引用不变。
完整排序算法和操作案例见 [Pins 技术方案：灵感列表排序](technical-idea-ordering.md)。

旧版“随心记”存放在 `~/.pins/drafts.md`。内部命令 `_migrate-drafts-to-ideas` 在旧草稿锁和
任务库写锁内解析全部条目，把每条原文中的 `assets/` 引用转换为任务正文使用的
`../assets/`，并保留原时间戳作为 `created/updated`。本批 idea 全部写入成功后才删除
`drafts.md`；解析、写入或删除任一步失败都会补偿删除本批新建卡并保留旧文件。成功后旧文件
不存在，重复执行不会生成重复 idea。

### ② 用户主仓

**所有权**：用户项目

**生命周期**：随项目仓库长期保留。Pins 通过 Git 创建 worktree 注册，并调用用户提供的可选清理 hook

```bash
~/workspace/HelloWorld/                     # 主仓
├── .git/
│   └── worktrees/HelloWorld_p-4k7m/        # Git worktree 注册信息
└── .pins/hooks/worktree-cleanup            # 可选的项目资源清理入口
```

#### `.pins/hooks/deliver`

CLI 的 `pins done` 和看板「完成」在 Git 交付成功之后、写入 done 之前，执行主 worktree 内这个可选的可执行文件。工作目录为主 worktree，环境变量 `PINS_TASK_ID` 为任务 ID，`PINS_WORKTREE` 为任务工作目录。Git Host 也使用同一入口。项目可在这里构建合入后的代码、安装并核验交付产物。返回 0 表示交付完成，最后一行输出进入任务日志。非零退出时任务保持原状态，并保留任务 worktree 以便重试。同一仓库的 Pins 交付串行执行；项目脚本需支持重新执行。

#### `.pins/hooks/worktree-cleanup`

这是项目可选提供的可执行文件，用于在 Pins 删除任务 worktree 前清理项目产生、但不一定存放在 worktree 目录内的资源。例如停止该任务启动的开发服务，删除任务专属容器，释放端口，或清理项目工具写到共享目录中的临时状态。没有这个文件时，Pins 直接执行标准 worktree 清理流程。

它位于用户主仓，原因是：

- **归项目所有**：清理什么资源由项目决定，不属于全局任务库 `$PINS_DIR` 的职责。
- **入口稳定**：主仓在任务 worktree 删除后仍然存在，delivery、deferred、orphan 和 discard 四条清理路径都能找到同一个入口。
- **所有任务共享**：一个项目的全部任务 worktree 复用同一份清理协议，不在每个临时 worktree 中复制脚本。
- **可以审查和版本管理**：hook 能随项目代码提交、评审和演进。
- **避免执行待删除目录中的脚本**：Pins 只从主仓固定路径读取 hook，并校验 `realpath` 仍位于主仓内部，避免任务 worktree 中的临时改动替换清理入口。

进入下面的资源回收流程前，Pins 已确认 worktree 干净、任务分支已经合入主仓，并且任务记录中的 worktree 与 branch 没有变化。

```mermaid
flowchart LR
    Delivered[通过 worktree 清理门禁]
    Resident{仍有会话驻留？}
    Deferred([等待后续 sweep])
    StopPreview([停止任务预览 daemon])
    Recheck{再次确认无人驻留？}
    Hook[(主仓 .pins/hooks/worktree-cleanup)]
    Exists{hook 存在且安全可执行？}
    Run([直接执行 hook，最长 30 秒])
    Env[("PINS_TASK_ID<br/>PINS_WORKTREE<br/>PINS_CLEANUP_REASON")]:::ephemeral
    Success{exit 0？}
    Preserve[[保留任务 worktree 与分支]]
    Remove([git worktree remove])
    Finish([删除 Codex 信任、预览软链和任务分支])

    classDef ephemeral stroke-dasharray: 6 4

    Delivered --> Resident
    Resident -->|是| Deferred
    Deferred -->|后续 sweep 重试| Resident
    Resident -->|否| StopPreview
    StopPreview --> Recheck
    Recheck -->|又有进程进入| Deferred
    Recheck -->|无人驻留| Exists
    Hook --> Exists
    Exists -->|不存在| Remove
    Exists -->|存在且校验通过| Run
    Env --> Run
    Exists -->|路径逃逸 / 不可执行| Preserve
    Run --> Success
    Success -->|否 / 超时| Preserve
    Success -->|是| Remove
    Remove --> Finish
```

Pins 使用单个 argv 直接执行 hook，不经过 shell，工作目录固定为主仓，并注入：

> ```properties
> PINS_TASK_ID: p-4k7m
> PINS_WORKTREE: /Users/example/workspace/HelloWorld_p-4k7m
> PINS_CLEANUP_REASON: delivery
> ```

`PINS_CLEANUP_REASON` 的值为 `delivery`、`deferred`、`orphan` 或 `discard`。hook 必须幂等，因为失败或超时后，后续 sweep 或显式废除重试会再次执行。只有 30 秒内返回 0，Pins 才继续删除 worktree。路径逃逸主仓、不是普通文件、不可执行、启动失败、返回非 0 或超时，都会保留 worktree 和任务分支，并记录 maintenance，等待后续重试。

完整的 worktree 交付与延迟清理契约见 [Pins 技术方案：任务 Worktree](technical-worktree.md)。

### ③ 任务 worktree

**所有权**：项目 Git 管理，Pins 创建和清理

**生命周期**：任务执行期间存在，交付并完成安全检查后删除

```bash
~/workspace/HelloWorld_p-4k7m/              # 任务 worktree
```

### ④ AI 工具配置

**所有权**：Codex 和 Claude

**生命周期**：随工具配置长期保留，Pins 只写自己负责的配置项

```bash
~/.codex/config.toml                        # worktree 配置 Codex 信任
~/.codex/config.toml.pins.lock              # Codex 配置写入锁
~/.claude/settings.json                     # Claude 会话环境与标题 hooks
$CLAUDE_ENV_FILE                            # Claude 官方会话环境文件
```

trae-cli 没有对应条目：Pins 不写入 `~/.trae/traecli.toml` 的长期配置，它的会话控制资源全部属于 ⑤ 运行时。

### ⑤ 运行时

**所有权**：当前机器上的 Pins 进程

**生命周期**：由资源 owner 的进程决定；owner 正常退出时删除自己的那一份，全部 owner 退出后整个根目录都可以删除并在下次运行时重建

```bash
$TMPDIR/pins-runtime/                       # Pins 本机运行时资源根目录
├── isolate-8799-<run-id>/                  # 单次隔离测试任务库，8799 是 UI 端口
├── locks/worktree/
│   ├── cleanup-worker-by-store/
│   │   └── <pins-dir-hash>.lock            # 每份 PINS_DIR 最多一个清理 worker
│   └── operation-by-repo/
│       └── <repo-hash>.lock                # 每个 Git 主仓串行执行 worktree 操作
├── codex/
│   └── p-4k7m-<controller-pid>/            # 一次 controller 运行实例
│       ├── control.sock                    # Pins、app-server 与 TUI 的通信通道
│       └── thread                          # 该 socket 当前托管的 Codex thread id
└── traex/
    └── p-4k7m-<controller-pid>/            # 一次 TRAE CLI controller 运行实例
        ├── endpoint                        # 独占 App Server 的回环 ws:// 地址
        └── thread                          # 该 App Server 当前托管的 TRAE CLI thread id
```

隔离测试任务库使用与①相同的内部结构（`tasks/`、`assets/`、`.locks/`、`.logs/`），但它不是 `~/.pins` 的镜像，也不是 Git 仓库：启动时不复制真实任务，退出时整体删除。因此 `--isolate` 测试的读写完全落在本次运行目录内。

`$PINS_DIR/.locks/` 不迁入这里。两者所有权不同：`.locks/` 属于某一份任务库，随任务库一起存在；`pins-runtime/locks/` 协调的是跨任务库共享的 Git 主仓和清理 worker，键分别是 `realpath(PINS_DIR)` 和 `realpath(Git 主仓)` 的哈希。不同 `PINS_DIR` 操作同一个 Git 主仓时，任务库内部锁不同，但 repo operation 锁相同。

`PINS_RUNTIME_ROOT` 可以把整棵树搬到别处，作用与 `PINS_DIR` 之于任务库相同。单元测试用它把锁和 socket 关进各自的临时目录，teardown 时整体删除，因此测试不会在真实 `$TMPDIR` 里留下无人认领的锁文件。

运行时资源的完整目录契约、锁语义和清理触发见 [Pins 技术方案：运行时资源](technical-runtime-resources.md)；本文只约束归属与边界，不重复调度细节。

### ⑥ 浏览器偏好

**所有权**：当前浏览器

**生命周期**：本机界面状态，可随时删除并恢复默认值

```bash
Browser localStorage                        # 看板展示偏好
```

任务库的 `.gitignore` 保存以下内容：

> ```text
> .locks/
> .logs/
> ```

`tasks/`、`assets/`、`chats/` 和 `.gitignore` 进入任务库 Git。`.locks/` 与 `.logs/` 只留在当前机器。主仓、任务 worktree、工具配置、系统临时文件和浏览器偏好分别由各自的系统管理。

## 设计模型

本文统一使用一套图例：矩形表示外部主体，圆角框表示动作，实线圆柱表示能够跨进程重启保留的持久化存储，虚线圆柱表示随进程退出或临时目录清理而丢失的本机状态，双边框表示项目工作区，菱形表示条件判断。触发事件不使用独立图形，直接写成箭头上的文字。实线圆柱既可以是任务数据，也可以是长期保留的本机缓存；是否参与任务库同步由节点文字和所在章节判断。虚线不表示异常。这是本文的表达约定，不是 Mermaid 或行业强制标准。圆柱、菱形等形状沿用了常见流程图习惯。

```mermaid
flowchart LR
    Entry[CLI / Board / AI 工具]
    ReadWrite([读写任务])
    Execute([启动或交付任务])
    Reconcile([执行 git_reconcile])

    Tasks[(tasks/*.md)]
    Assets[(assets/)]
    TaskGit[(任务库 Git)]
    Project[[主仓 / worktree / branch]]
    DurableLocal[(日志、浏览器偏好)]
    EphemeralLocal[("锁状态、进程内缓存、临时通信")]:::ephemeral

    classDef ephemeral stroke-dasharray: 6 4

    Entry --> ReadWrite
    ReadWrite --> Tasks
    ReadWrite --> Assets
    Entry --> Execute
    Execute --> Tasks
    Execute --> Project
    Tasks --> Reconcile
    Assets --> Reconcile
    Reconcile --> TaskGit
    DurableLocal -.观测 / 偏好.-> ReadWrite
    EphemeralLocal -.协调 / 加速.-> ReadWrite
    EphemeralLocal -.协调.-> Execute
    EphemeralLocal -.互斥.-> Reconcile
```

数据归属使用四条规则判断：

- 如果数据丢失后无法根据其它数据重新生成，就写入任务文件或附件，并纳入任务库 Git。
- 如果进程中断后需要依靠该数据恢复操作，就写入任务 frontmatter。
- 如果数据需要跨进程重启保留、但只属于当前机器，就写入本机持久化存储，不进入任务库同步。
- 如果数据可以确定性重新计算，或只服务当前进程和临时通信，就保存在内存、锁或系统临时目录中。

## 任务数据

任务数据由任务文件和附件组成。一张任务卡使用 frontmatter 保存结构化字段，使用 Markdown 正文保存描述、补充和进度日志。

下面是 `tasks/p-4k7m.md` 可直接落盘的完整示例。代码围栏使用 `properties` 只为让字段名和值采用不同且稳定的语法高亮，不会改变实际文件内容。Pins 仍按行解析 frontmatter，不使用 Java Properties 或完整 YAML 语义。

> ```properties
> ---
> id: p-4k7m
> title: 为 HelloWorld 增加问候接口
> status: doing
> priority: P1
> parent: p-2h8n
> seq: 2
> owner_tool: claude-code-cli
> session_id: claude-session-example
> worktree: /Users/example/workspace/HelloWorld_p-4k7m
> branch: pins_p-4k7m
> repo_url: git@github.com:example/HelloWorld.git
> created: 2026-08-11 08:00:00
> updated: 2026-08-11 08:10:00
> started_at: 2026-08-11 08:05:00
> ---
>
> ## 描述
> 为 HelloWorld 增加一个返回问候语的 HTTP 接口。
> ```

字段按用途分组：

- `id`、`status`、`priority`、`parent`、`seq` 保存任务身份、生命周期和编排关系。
- `owner_tool`、`session_id` 保存任务与 AI 会话的长期绑定。
- `worktree`、`branch`、`repo_url` 保存任务与项目代码的关联。
- `created`、`updated`、`started_at`、`done_at`、`archived_at` 保存生命周期时间点。
- `launch_*` 与 `delivery_*` 保存进程中断后仍需恢复的执行状态，具体值见“任务执行”。

### 文件版本与原子写入

任务文件的 `etag` 是完整文件内容的 SHA-256，不写入 frontmatter，也不保存到其它磁盘文件。Pins 读取任务时即时计算它，并放在当前进程的 `TaskRecord` / `TaskMeta` 以及解析缓存中。调用方保存修改时把读到的值作为 `expected_etag` 传回。进程退出后这些值自然消失，下次读取重新计算。上面完整示例的精确值是：

> ```properties
> etag: 89ba8b058d69e881c1e037de9a7c721a3ad0f44aa527bb55146d9ec16cca931b
> ```

调用方读取任务时同时取得内容和 `etag`。保存时提交当时读取到的 `expected_etag`。

```mermaid
sequenceDiagram
    actor Caller as 外部主体：CLI / Board
    participant Store as 动作：TaskStore.save
    participant Lock as 本机状态：task-store.lock
    participant File as 持久化数据：tasks/p-4k7m.md

    Caller->>Store: 提交修改 + expected_etag
    Store->>Lock: 获取 LOCK_EX
    Store->>File: 读取并计算当前 etag
    alt 当前 etag 等于 expected_etag
        Store->>File: 临时文件 + fsync + os.replace
        Store-->>Caller: TaskRecord + 新 etag
    else etag 不一致
        Store-->>Caller: TaskConflict
    end
    Store->>Lock: 释放 LOCK_EX
```

`.locks/task-store.lock` 的实际数据形态是：

> ```properties
> 文件内容：0 bytes
> 持锁状态：版本校验与 os.replace 期间由一个进程持有 LOCK_EX
> 文件存在：不代表当前有进程持锁
> ```

锁定状态不写进文件内容，而是由操作系统内核记录在“进程打开的文件描述符 + 锁文件 inode”上。进程 A 对该文件描述符调用 `flock(LOCK_EX)` 后，进程 B 对同一文件申请冲突锁时会等待。进程 A 调用 `LOCK_UN`、关闭文件描述符或退出后，内核自动释放锁。因此，0 bytes 的锁文件只是所有进程约定使用的锁定对象。

同一任务发生并发修改时，Pins 返回冲突，由调用方刷新后重新应用修改，不推测两次修改能否自动合并。完整协议见 [Pins 技术方案：任务状态与并发控制](technical-task-state.md)。

### 正文与附件

⚠️ 任务正文使用标准 Markdown 图片语法引用附件。下面展示的是写入任务文件的语法源码，代码围栏用于介绍语法，因此这里不会把它渲染成图片：

> ```markdown
> ![问候接口响应](../assets/img-20260811-080000-a1b2c3.png)
> ```

图片和 repo 外的任务过程文档存入 `assets/`，正文只保存标准 Markdown 相对引用。Pins
看板会内联显示图片，并在「关联文档」段提供任务文档的打开/下载入口。仍被任意任务引用的附件保留原位。无引用附件进入 `assets/.trash/`，30 天后才物理删除。任务库移动或同步到其它机器后，相对引用仍然有效。

从 macOS Finder 粘贴 Markdown 或 HTML 文件时，paste 事件开始即请求本机 Pins daemon 快照剪贴板
文件列表。daemon 优先读取现代 `public.file-url`，并兼容旧 `NSFilenamesPboardType`；绝对路径只保留在
daemon 的 120 秒内存记录中，浏览器仅取得短期 token。文件内容读取完成后，上传请求携带该 token，
daemon 仍要求候选原文件的 basename 和完整内容都与上传字节一致；token 失效时回退为上传当刻再读
一次剪贴板。

匹配后按文档类型解析相对引用：Markdown 解析行内图片、显式 reference-style 图片和 HTML `img`；
独立 HTML 文档解析 `<img src>`。两者共用同一套定位、转存与计数逻辑——HTML 文档存进 `assets/`
后同样脱离原目录，`<img src="img/a.png">` 会解析成 `/assets/img/a.png` 而 404，因此必须一起转存。
`srcset` 与 CSS `url()` 不在改写范围。

引用的 realpath 必须仍位于原文档目录内。支持的图片转存为幂等的 `img-*` 资产，存入任务库的文档
改写为 `../assets/img-*`；HTTP/HTTPS 外链、`data:` 内嵌图、绝对路径、目录逃逸、Markdown 代码围栏
和不支持的图片类型保持原样。目标既不存在、也不带受支持图片扩展名的引用不视为图片引用——技术
文档正文里的 `![图片](…)` 是语法示例，不能报成丢图。部分图片缺失不回滚文档，上传响应返回已转存
与未转存数量，并附带来源是否定位成功：来源未定位时界面提示改用 ⌘V 重新粘贴，来源已定位则说明
图片确实不在原文档目录里、重试无效。CLI 从已知本地路径复制文档时直接复用同一规则，无需读取剪贴板。

对已经属于项目终稿的 `docs/` 文档，任务不重复复制，而是保存：

> ```markdown
> [数据存储方案](pins-repo://p-4k7m/docs/technical-persistence.md)
> ```

该引用只能解析到任务所属仓库的 `docs/` 内，并要求它确实存在当前任务的
「关联文档」段。任务 worktree 存在时优先读该版本；`pins done` 清理 worktree 后，
回退到同仓库主 worktree 的同一相对路径。任务文档不因 worktree 被删除而断链。

## 任务执行

任务执行把会话身份、任务卡和项目工作区关联起来。运行时环境负责传递当前会话身份，任务文件负责保存长期绑定，项目 Git 负责保存代码。

```mermaid
flowchart LR
    Claude[Claude]
    Inject([写入 CLAUDE_ENV_FILE])
    ClaudeIdentity[("PINS_CLAUDE_SESSION_ID<br/>PINS_TASK_ID")]:::ephemeral

    Codex[Codex]
    CodexIdentity[("CODEX_THREAD_ID")]:::ephemeral

    Start([执行 pins start])
    Card[(tasks/p-4k7m.md)]
    Main[[主仓 HelloWorld]]
    Worktree[[任务 worktree HelloWorld_p-4k7m]]

    classDef ephemeral stroke-dasharray: 6 4

    Claude -->|SessionStart| Inject
    Inject --> ClaudeIdentity
    Codex --> CodexIdentity
    ClaudeIdentity -->|读取会话身份| Start
    CodexIdentity -->|读取会话身份| Start
    Main -->|作为代码基线| Start
    Start -->|写入 owner_tool / session_id| Card
    Start -->|创建或复用| Worktree
    Worktree -->|回写 worktree / branch| Card
```

一次会话启动时可见的环境值例如：

> ```properties
> PINS_CLAUDE_SESSION_ID=claude-session-example
> PINS_TASK_ID=p-4k7m
> CODEX_THREAD_ID=019fea10-4c9d-7b21-a7f1-112233445566
> ```

Claude 的全局配置只增加 Pins 自己的两个 hook，相关内容形态如下：

> ```json
> {
>   "hooks": {
>     "SessionStart": [{
>       "matcher": "",
>       "hooks": [{"type": "command", "command": "python3 /Users/example/.agents/skills/pins/pins.py _claude-session-env-hook", "timeout": 5}]
>     }],
>     "UserPromptSubmit": [{
>       "matcher": "",
>       "hooks": [{"type": "command", "command": "python3 /Users/example/.agents/skills/pins/pins.py _claude-title-hook --auto", "timeout": 5}]
>     }]
>   }
> }
> ```

### Agent 启动状态

看板接受启动请求后，任务 frontmatter 保存一次启动尝试。等待握手时的实际字段形态是：

> ```properties
> launch_state: pending
> launch_tool: codex-cli
> launch_action: execute
> launch_at: 2026-08-11 09:45:30
> launch_id: 18caa07c2b2ffca8-72c0
> launch_session: thread-old
> launch_controller_at: 2026-08-11 09:45:31
> ```

启动失败时会写入可展示的单行错误和可复制的完整诊断：

> ```properties
> launch_state: error
> launch_error: 未建立任务会话，Agent 进程退出码 1
> launch_log_b64: dGFza19pZD1wLTRrN20KbGF1bmNoX2FjdGlvbj1leGVjdXRlCmxhdW5jaF90b29sPWNvZGV4LWNsaQoK5pyq5bu656uL5Lu75Yqh5Lya6K+d77yMQWdlbnQg6L+b56iL6YCA5Ye656CBIDE=
> ```

`launch_id` 用于拒绝旧启动尝试迟到的回调。全新执行由 `pins start` 完成握手；切换工具打开空会话时，Codex controller 发现新 thread，Claude `SessionStart` 读取官方 `session_id`，并与启动边界注入的 task id、`launch_id` 一起校验本次 pending restart。校验成功后，目标工具和新 session 作为一对写入 `owner_tool` / `session_id`，同时清除本次 `launch_*`；终端或 CLI 仅仅 spawn 成功不改变长期绑定，也不记录切换成功。

### 任务交付状态

`pins done` 在执行 commit、merge 和 push 前先保存 delivery claim：

> ```properties
> delivery_state: running
> delivery_id: d-1786416657366-a1b2c3
> delivery_started_at: 2026-08-11 09:50:57
> ```

Git 交付完成并成功保存 `status: done` 后，这三个字段清除。进程中断或最终状态写入冲突时，claim 保留，下一次 `pins done` 复用同一个 `delivery_id` 继续执行。

高危废除的二次确认若命中活会话，会在任务 frontmatter 写入一次性操作事实：

> ```properties
> discard_state: pending
> discard_id: x-1786416657366-a1b2c3
> discard_root: p-4k7m
> discard_mode: single
> discard_targets: p-4k7m
> discard_requested_at: 2026-08-19 10:20:30
> ```

这些字段不是业务生命周期。`status` 保持不变，普通写 API 在锁内读到 pending 后统一拒绝；
只有取消废除和会话退出后的废除消费器可用内部权限修改或删除它。父任务批量废除时，目标
子任务共享同一 `discard_id`/`discard_root`；`discard_targets` 只在根任务记录，用于退出时
复核删除范围没有变化。取消操作清除整组字段并保留原状态。

同一任务的启动、交付、删除和接管由 `.locks/tasks/p-4k7m.lock` 串行化：

> ```properties
> 文件内容：0 bytes
> 持锁范围：一次完整的 start / done / remove / takeover
> 并发关系：其它任务使用各自的锁，可以并行执行
> ```

任务代码由项目 Git 管理。任务卡只保存关联。主仓、任务分支和 worktree 注册信息保存代码事实。`pins done` 先完成代码交付，再保存 done，最后清理或延迟清理 worktree。

### worktree 配置 Codex 信任

这里的信任主体是 Codex，被信任对象是 Pins 创建的任务 worktree。Codex 首次进入一个新项目目录时会要求用户确认是否信任该目录。确认后才会加载目录中的项目级 `.codex/` 配置、hooks 和 rules。用户从 Pins 看板启动任务已经表达了进入该 worktree 的意图，因此 Pins 在启动 Codex 前写入以完整 worktree 路径为键的 TOML 配置段，避免托管启动停在二次确认页。其它配置段保持不变：

> ```toml
> [projects."/Users/example/workspace/HelloWorld_p-4k7m"]
> trust_level = "trusted"
> ```

`config.toml.pins.lock` 保护这份外部配置的“读取、修改、原子替换”：

> ```properties
> 文件内容：0 bytes
> 锁位置：~/.codex/config.toml.pins.lock
> 保护对象：~/.codex/config.toml
> ```

任务执行与项目工作区的完整契约分别见 [Pins 技术方案：Agent 任务执行](technical-agent-execution.md) 和 [Pins 技术方案：任务 Worktree](technical-worktree.md)。

## 任务库同步

任务库同步使用 Git 在不同设备间传递任务文件和附件。`pins git-init` 把 `$PINS_DIR` 初始化为独立 Git 仓库。普通任务写入只完成文件原子替换，`git_reconcile` 根据 Git 的真实状态批量 commit 和 push。

```mermaid
flowchart LR
    Change[任务写入 / 附件写入 / 人工编辑]
    Tree[(任务库 working tree)]
    Board[Board]
    CLI[写入型 CLI]
    Lock[(".locks/git-sync.lock<br/>0 bytes")]:::ephemeral
    Reconcile([执行 git_reconcile])
    Dirty{working tree 或 index 有差异？}
    Commit([git add 白名单 + commit])
    LocalGit[(任务库本地 Git)]
    Ahead{HEAD 领先 upstream？}
    Push([异步 push])
    Upstream[(任务库 upstream)]

    classDef ephemeral stroke-dasharray: 6 4

    Change --> Tree
    Board -->|每 20 秒 / 正常退出| Reconcile
    CLI -->|写入命令收尾| Reconcile
    Lock -.跨进程互斥.-> Reconcile
    Tree --> Dirty
    Reconcile --> Dirty
    Dirty -->|是| Commit
    Dirty -->|否| Ahead
    Commit --> LocalGit
    LocalGit --> Ahead
    Ahead -->|是| Push
    Push --> Upstream
```

一次待同步状态可以表示为：

> ```properties
> working tree: M tasks/p-4k7m.md
> HEAD: 7d4c2a1
> upstream: origin/main
> ahead: 1
> ```

Git working tree 与 index 决定是否需要 commit。HEAD 最近提交时间用于 CLI commit 限频。HEAD 与 upstream 的关系决定是否需要 push 或重试。磁盘上不保存额外同步日志或节流缓存。

`.locks/git-sync.lock` 的数据形态是：

> ```properties
> 文件内容：0 bytes
> 持锁范围：git status → git add 白名单 → git commit
> 协调对象：使用同一个 PINS_DIR 的所有 Pins 进程
> ```

reconcile 能力属于 Pins 进程，不属于主仓或任务 worktree。进程只要使用同一个 `$PINS_DIR` 并运行同一套协议，就可以执行 reconcile，并由同一把锁协调任务库 Git index。

## 本机状态

本机状态用于并发协调、故障诊断、性能加速和临时通信，不作为任务事实，也不进入任务库 Git。

```mermaid
flowchart LR
    Processes[多个 Pins 进程]
    Browser[Board 浏览器]

    Coordinate([互斥协调])
    Diagnose([记录诊断])
    Calculate([按需计算 Repo 列表顺序])
    Communicate([临时通信])
    Remember([保存展示偏好])

    Locks[(".locks 与 pins-runtime/locks")]:::ephemeral
    Logs[(.logs)]
    Cache[("进程内 Repo 列表顺序缓存")]:::ephemeral
    Temp[("pins-runtime/codex 中的 socket 与 thread")]:::ephemeral
    LocalStorage[(Browser localStorage)]

    classDef ephemeral stroke-dasharray: 6 4

    Processes --> Coordinate
    Coordinate --> Locks
    Processes --> Diagnose
    Diagnose --> Logs
    Browser -->|打开仓库选择器| Calculate
    Calculate --> Cache
    Processes --> Communicate
    Communicate --> Temp
    Browser --> Remember
    Remember --> LocalStorage
```

### 诊断日志

`.logs/` 保存看板生命周期、Codex App Server 输出和工具识别信息。日志行包含时间、进程和事件，例如：

> ```text
> [2026-08-11 09:45:31] [pid 31415] agent-controller-ready id=p-4k7m
> ```

日志不参与任务恢复。删除日志只减少排障证据，不改变任务、会话绑定、代码交付或同步状态。

三个日志都是追加写入，按大小轮转，容量因此有确定上限：

> ```properties
> 单文件上限：2 MB（PINS_LOG_MAX_BYTES 覆盖，设为 0 关闭轮转）
> 保留份数：3（PINS_LOG_BACKUPS 覆盖）
> 单个日志封顶：8 MB；三个日志合计封顶：24 MB
> ```

阈值取自实测：真实任务库里 `ui.log` 与 `codex-app-server.log` 各约 1 MB/月，`tool-detect.log` 更慢，因此这套参数能保留大半年的排障窗口。

轮转使用 copy-truncate，而不是把当前文件改名：`codex-app-server.log` 由长驻 app-server 子进程以追加方式持有，看板 daemon 同样长期持有 `ui.log` 的文件描述符。改名后这些进程会继续写进被改名的 inode，新文件永远是空的；copy-truncate 保住 inode，追加写入者在截断后自然从偏移 0 继续。

判定点唯一：所有写入者都从同一个函数取日志路径，取路径时顺带检查大小。`.locks/logs.lock` 保证同一时刻只有一个进程执行轮转，抢不到锁的进程本次直接写原文件，等下一次再轮转，不阻塞也不丢内容。

### Repo 列表顺序

仓库选择器首次请求 `/api/repos` 时，根据当前 `TaskQuery` 计算顺序，并按 `PINS_DIR` 保存在当前进程：

> ```python
> _REPOSITORY_ORDER_CACHE = {
>     "/Users/example/.pins": ["HelloWorld", "Pins"]
> }
> ```

后续请求过滤已消失的仓库，把新仓库追加到列表末尾。进程退出后缓存自然消失，下一次请求从任务数据重新计算。

### 系统临时状态

`$TMPDIR/pins-runtime/` 中不同对象保存不同的本机状态：

> ```properties
> locks/worktree/operation-by-repo/294062face29743b.lock
>   锁 key：realpath(Git 主仓)，哈希取 SHA-256 前 16 位
>   文件内容：0 bytes
>   状态：同一 Git 主仓的 worktree 创建、恢复或删除期间持有 LOCK_EX
>
> locks/worktree/cleanup-worker-by-store/2bf880bab2817965.lock
>   锁 key：realpath(PINS_DIR)，哈希取 SHA-256 前 16 位
>   文件内容：0 bytes
>   状态：一份任务库同时最多一个 worktree 清理 worker，拿不到就跳过本轮
>
> codex/p-4k7m-31415/thread
>   文件内容：019fea10-4c9d-7b21-a7f1-112233445566
>
> codex/p-4k7m-31415/control.sock
>   文件类型：Unix socket
>   活性判断：实际 connect 成功，不根据文件是否存在推断
> ```

锁文件的锁定状态同样不写进内容，由内核记录在文件描述符和 inode 上，规则与 `.locks/task-store.lock` 一致。`control.sock` 与同目录的 `thread` 生命周期一致，由同一个 controller 创建和删除；任务与会话的长期绑定保存在任务卡 `session_id`，不依赖这个临时目录。

这些资源都可以重建，但删除时机由 owner 决定：看板 daemon、任务预览 daemon、detached 清理 worker 和被系统收养的 Codex app-server 都可能在 AI 会话关闭后继续存活，因此不能凭可见窗口数量判断已经没有 owner，也不删除整个系统 `$TMPDIR`。

回收由 `pins gc runtime` 显式触发，判活口径按对象类型区分：锁文件非阻塞抢一次，抢到才算无人持有；socket 真的 `connect` 一次；隔离任务库、当前共享锁、单任务锁和 quarantine 批次还要超过 24 小时保留期。`pins gc worktrees` 则等待 cleanup worker 锁后运行一次完整 worktree 清理。完整回收入口见 [Pins 技术方案：运行时资源](technical-runtime-resources.md)。

### 浏览器展示偏好

看板筛选器保存在 `localStorage` 的 `pins-filters` 键中。它是能够跨页面刷新、浏览器关闭和 Pins 进程重启继续使用的本机长期缓存，因此在图中使用实线圆柱。它不参与任务库同步，也不是任务事实。实际值形态是：

> ```json
> {
>   "repo": "HelloWorld",
>   "status": "doing",
>   "kind": "__all",
>   "prio": "P1",
>   "time": "__all",
>   "dateFrom": "",
>   "dateTo": "",
>   "optionalOn": []
> }
> ```

列折叠状态保存在 `pins-col-folded`，例如：

> ```json
> {"idea": false, "archived": true}
> ```

`archived` 是跨刷新保留的手动展示偏好。`idea` 只表示当前仓库筛选下的临时手动覆盖：仓库筛选变化时立即删除该键，随后按“全部仓库展开、具体仓库或未分配折叠”重新派生。搜索只临时覆盖渲染结果，不改写这个键。

删除这些键只会恢复默认展示，不修改任何任务文件。

## 设计约束

- `tasks/*.md` 和 `assets/` 保存任务数据。
- 会话环境只传递当前身份，长期绑定写入任务 frontmatter。
- 启动与交付的可恢复暂态写入任务 frontmatter，成功闭环后清除。
- Git working tree、index、HEAD 和 upstream 直接驱动任务库同步。
- 可以从任务数据重新计算的排序只留在进程内。
- 本机锁、日志、临时通信和浏览器偏好不进入任务库 Git。
- 任务库私有锁留在 `$PINS_DIR/.locks/`，跨任务库共享的 worktree 锁和临时通信留在 `$TMPDIR/pins-runtime/`，两者不合并。
- 运行时资源只保存可重建内容，删除由资源 owner 判活后决定，不按 AI 窗口数量推断。
- 外部配置只修改 Pins 自己拥有的精确条目，不接管整份 Codex、Claude 或项目 Git 配置。
