# Pins 技术方案：任务状态与并发控制

> 创建于 2026-08-08 21:59，最后更新于 2026-09-10 15:20。

## 设计目标

Pins 以 `~/.pins/tasks/*.md` 作为任务状态的持久化真源。CLI、Board daemon 和 AI 工具可以在不同进程中同时访问任务库，不依赖数据库或中心状态服务。

状态层提供以下保证：

- 一个 Pins 进程只维护一份完整任务快照。
- 一次 CLI 命令或 HTTP 请求只读取同一代任务数据。
- 多个 Pins 进程写同一任务时不会静默覆盖彼此的修改。
- 任务文件始终以完整 Markdown 形式原子替换。
- `pins done` 在交付中断或状态冲突后保留恢复入口。

## 组件模型

| 组件 | 生命周期 | 职责 |
|---|---|---|
| `PinsApp` | 每个 Pins 进程一个 | 统一组织任务查询和修改 |
| `TaskSnapshot` | 每个 Pins 进程一个 | 保存当前完整任务表、文件版本和父子索引 |
| `TaskQuery` | 每次命令或 HTTP 请求一个 | 固定本次请求读取的数据版本 |
| `TaskStore` | 每个 Pins 进程一个 | 读取、校验和持久化任务文件 |
| `CliPresenter` | 每次 CLI 展示创建 | 将查询结果转换为终端文本 |
| `BoardPresenter` | 每次 Board 请求创建 | 将查询结果转换为 Board JSON |

```mermaid
flowchart LR
    subgraph Entry[入口]
        CLI[CLI commands]
        HTTP[Board HTTP routes]
        Worker[后台维护]
    end

    subgraph Presentation[展示层]
        CliPresenter
        BoardPresenter
    end

    subgraph Application[应用与状态层]
        PinsApp[PinsApp]
        TaskQuery[TaskQuery]
        Snapshot[TaskSnapshot]
        Store[TaskStore]
    end

    Files[(~/.pins/tasks/*.md)]

    CLI --> CliPresenter
    HTTP --> BoardPresenter
    Worker --> PinsApp
    CliPresenter --> PinsApp
    BoardPresenter --> PinsApp
    PinsApp --> TaskQuery
    PinsApp --> Snapshot
    PinsApp --> Store
    TaskQuery --> Snapshot
    Snapshot --> Store
    Store --> Files
```

Presenter 只负责输出格式，不直接访问任务文件。`TaskStore` 只负责持久化，不包含 CLI 或 Board 的展示规则。

## 多进程状态模型

每个运行实例都有独立的 `PinsApp`、`TaskSnapshot` 和 `TaskStore`。不同进程不共享 Python 内存，只共享任务文件与锁文件。

下图以主看板 Main 和两个 worktree 预览实例 A、B 为例：

```mermaid
flowchart TB
    MainUI[Main Board :8787] --> MainApp[PinsApp Main]
    AUI[A Preview] --> AApp[PinsApp A]
    BUI[B Preview] --> BApp[PinsApp B]

    MainApp --> MainSnapshot[TaskSnapshot Main]
    AApp --> ASnapshot[TaskSnapshot A]
    BApp --> BSnapshot[TaskSnapshot B]

    MainApp --> MainStore[TaskStore Main]
    AApp --> AStore[TaskStore A]
    BApp --> BStore[TaskStore B]

    MainStore --> DataLock[.locks/task-store.lock]
    AStore --> DataLock
    BStore --> DataLock

    MainApp --> TaskLocks[.locks/tasks/p-id.lock]
    AApp --> TaskLocks
    BApp --> TaskLocks

    DataLock --> Files[(~/.pins/tasks/*.md)]
    TaskLocks --> Files
```

任务源码 worktree 和任务库是两个独立概念：worktree 保存项目代码，`~/.pins/tasks` 保存跨工具共享的任务卡。

## 读取设计

`TaskSnapshot` 保存本进程当前看到的完整任务表。`TaskQuery` 从 snapshot 捕获一次请求所需的稳定只读视图，确保一个响应不会混用刷新前后的数据。

snapshot 的完整性与新鲜度只使用既有的 `generation` 和 `directory_fingerprint` 表达，
不维护额外布尔状态：

| 状态 | `generation` | `directory_fingerprint` | 含义 |
|---|---:|---|---|
| 未加载 | `0` | `None` | 尚未全量发现任务；单任务操作不填充 snapshot |
| 完整且已验证 | `> 0` | 当前目录指纹 | 完整任务表与当前任务目录一致，可以创建 `TaskQuery` |
| 完整但待复核 | `> 0` | `None` | 完整任务表已被本进程局部同步，但其它文件的新鲜度未知 |

只有一次完整加载可以让 `generation` 从 `0` 变为正数。此后单任务读取、创建、更新或
删除可以同步修改这份完整内存表，并将目录指纹置空；它们不会把完整 snapshot 退化成
部分集合。`TaskQuery` 只允许从“完整且已验证”状态创建。

```mermaid
flowchart LR
    Request[CLI 命令或 Board 请求] --> Scope{需要单任务还是完整任务集}
    Scope -->|单任务| Single[PinsApp.read_task]
    Single --> Loaded{generation 大于 0}
    Loaded -->|否| Direct[只读取并返回目标 TaskRecord]
    Direct --> Unloaded[保持未加载 不填充 snapshot]
    Loaded -->|是且目标未变化| Keep[复用 snapshot 中的目标记录]
    Loaded -->|是且目标变化| Patch[局部更新完整任务表和父子索引]
    Patch --> Dirty[目录 fingerprint 置空]
    Scope -->|完整任务集或关系| Query[PinsApp.query]
    Query --> Check{目录 fingerprint 是否变化}
    Check -->|否| Reuse[复用当前 TaskSnapshot]
    Check -->|是或尚未加载| Enumerate[枚举全部任务文件]
    Enumerate --> FileCheck{单文件 fingerprint 是否变化}
    FileCheck -->|否| Cache[复用解析缓存]
    FileCheck -->|是| Parse[重新读取并解析]
    Cache --> Replace[整体替换 TaskSnapshot 并重建索引]
    Parse --> Replace
    Reuse --> Capture[创建 TaskQuery]
    Replace --> Capture
    Capture --> CLIView[CLI 输出]
    Capture --> BoardView[Board JSON]
```

目录变化时，状态层会重新枚举所有任务并重建完整任务表。未变化文件继续复用按 `(mtime_ns, size)` 标识的解析缓存，避免重复打开和解析。

单任务读取只检查目标文件。snapshot 尚未全量加载时，该记录仅作为本次操作的返回值；
已经全量加载时，目标变化会同步更新 snapshot 中对应记录和父子索引，并要求下一次完整
查询重新核对任务目录。完整查询始终以本轮 `TaskStore.load_all()` 的结果整体替换任务表；
某任务此前被单独刷新过，不会阻止它在后续全量刷新中再次更新。

### Board 跨进程刷新

Board daemon 周期检查任务目录。页面通过心跳读取 `tasks_version`；版本变化后重新请求任务列表。

```mermaid
sequenceDiagram
    participant A as 进程 A
    participant Disk as ~/.pins/tasks
    participant Watch as B daemon watchdog
    participant Page as B Board
    participant B as PinsApp B

    A->>Disk: 创建或更新任务文件
    Watch->>Disk: 比较目录 fingerprint
    Disk-->>Watch: 目录已变化
    Watch->>Watch: tasks_version 增加
    Page->>Watch: 心跳读取版本
    Watch-->>Page: 返回新版本
    Page->>B: GET /api/tasks
    B->>Disk: 刷新 TaskSnapshot
    B-->>Page: 返回最新 Board JSON
```

写入进程已有完整 snapshot 时会立即同步目标记录；尚未全量加载时只完成目标文件写入，
不为此构造部分 snapshot。其他进程在下一次查询时从任务文件刷新，不存在跨进程内存推送。

## 写入设计

任务文件的 `etag` 是完整文件内容的 SHA-256。读取结果携带当时的 `etag`；保存时，`TaskStore` 在锁内重新读取文件并比较版本。

```mermaid
sequenceDiagram
    participant Caller as CLI 或 Board
    participant App as PinsApp
    participant TaskLock as p-1234 操作锁
    participant Store as TaskStore
    participant DataLock as .locks/task-store.lock
    participant File as p-1234.md
    participant Snapshot as TaskSnapshot

    Caller->>App: 修改基于 etag E1 的任务
    App->>TaskLock: 获取同任务操作锁
    App->>Store: update expected_etag=E1
    Store->>DataLock: 获取提交锁
    Store->>File: 重新读取当前 etag
    alt 当前 etag 等于 E1
        Store->>File: 写临时文件并 fsync
        Store->>File: os.replace 并 fsync 目录
        Store-->>App: 返回 etag E2
        App->>Snapshot: 已有完整 snapshot 时更新记录并清空目录指纹
        App-->>Caller: 成功
    else 当前 etag 不等于 E1
        Store-->>App: TaskConflict
        App-->>Caller: CLI 非零退出或 Board HTTP 409
    end
    App->>TaskLock: 释放操作锁
```

删除同样遵循定向操作边界：底层删除只读取并校验目标任务，不为维护 snapshot 强制扫描
全库；若上层业务需要判断父子关系，应先通过 `TaskQuery` 获取完整关系。删除成功后，已有
完整 snapshot 会移除目标并进入“完整但待复核”状态，未加载 snapshot 则保持未加载。

锁分为两个粒度：

- `.locks/task-store.lock` 保护一次文件版本检查和提交。
- `.locks/tasks/<id>.lock` 串行化同一任务的完整修改；不同任务仍可并行。

Pins 不自动合并同一任务的并发修改。版本冲突后，调用方需要刷新最新任务，再重新应用自己的修改。

## pins done 交付协议

`pins done` 可能执行 commit、merge、push 和 worktree 清理。状态层使用持久化 delivery claim 记录正在进行的交付：

- `delivery_state=running`
- `delivery_id`
- `delivery_started_at`

```mermaid
stateDiagram-v2
    [*] --> Doing: status=doing
    Doing --> Claimed: 保存 delivery claim
    Claimed --> Delivering: 持有同任务操作锁\n执行 commit merge push
    Delivering --> Doing: 交付失败\n清 claim 并记录错误
    Delivering --> Finalizing: Git 交付成功
    Finalizing --> Claimed: 状态写入冲突\n保留 claim 和 worktree
    Claimed --> Delivering: 再次 pins done\n复用 delivery_id
    Finalizing --> Done: 保存 status=done\n清除 claim
    Done --> Cleanup: 清理或延迟清理 worktree
    Cleanup --> [*]
```

交付期间，对同一任务的普通修改和删除会等待或返回 `task_conflict`。worktree 只在任务成功写成 `done` 后清理。

子任务完成后的父任务聚合基于最新父任务内容重算，最多重试三次。聚合持续冲突时，子任务保持 `done`，CLI 和 Board 返回明确的部分成功提示。

子任务状态提交后先释放子任务锁，再执行父任务聚合；完成后的 worktree 清理会重新获取并校验子任务锁。跨任务操作不同时持有父、子两把锁，避免父任务级联操作与子任务完成互相等待。

### 会话归属与标题同步

`pins done` 允许在 A 会话里结束 B 任务（收尾、代跑都是合法用法），交付协议本身不区分执行者。但**标题同步**必须区分：`defer_codex_done` 那套「等本回合结束再写 ✅」的机制从任务自己的 rollout 里取当前 turn id，只有持有者在自己的回合中途执行 `done` 时才成立；不是持有者时那个 turn 要么是早已结束的旧回合、要么根本不存在，追尾器会挂在一条永不到来的信号上。Ghostty 分支同理会从当前进程去改另一张卡的 tab override。

判定用 `_executed_by_owner_session(meta)`，三态：

| 返回 | 含义 | 行为 |
|---|---|---|
| `True` | 当前进程就是卡片绑定的那个会话 | 正常同步（含回合追尾延后） |
| `False` | 明确是另一个会话 | 跳过标题同步并打印提示；持有者下一次提交 prompt 时自行刷新 |
| `None` | 无法判断（卡片没绑会话、看板 daemon、普通终端、拿不到会话身份的工具） | 按 `True` 走，保持原行为 |

`None` 和 `False` 必须分开：只在明确的 `False` 上收敛行为，否则看板拖拽完成、普通终端 `pins done` 这些没有会话身份的正常路径会被一起误伤。

交付、`done_at`、父任务聚合和 worktree 清理都不受这个判定影响——它只关系到"往谁的终端上写字"。

## 持久化与恢复

```mermaid
flowchart LR
    Serialize[序列化完整任务] --> Temp[写入同目录临时文件]
    Temp --> SyncFile[flush + fsync 文件]
    SyncFile --> Replace[os.replace 正式文件]
    Replace --> SyncDir[fsync tasks 目录]
    SyncDir --> Publish[更新 snapshot 并返回成功]
```

- 临时文件写完前退出时，正式任务文件保持原样。
- `os.replace` 后退出时，正式文件已经是完整新版本。
- daemon 重启后从 Markdown 重建 snapshot，不依赖旧进程内存。
- 进程退出时，系统关闭文件描述符并释放 `flock`。
- 无法解析的外部修改保留在磁盘；状态层不会拿旧快照覆盖异常文件。

## 设计边界

- Markdown 文件允许被外部工具直接读取和编辑；外部写入者不一定遵守 Pins 锁，因此 Pins 在自己的提交前仍必须比较 `etag`。
- 父子归属、级联归档等多文件操作按文件分别提交，不提供跨文件回滚事务。
- 批量删除在删除任何文件前校验全部目标版本。
- `.locks/` 是本机运行时锁目录，由 `~/.pins/.gitignore` 整体忽略，不参与任务库同步。
- `TaskConflict` 在 CLI 中返回非零退出，在 Board 中返回 HTTP 409 和可见提示。
- 任务成功保存为 `done` 之前不得删除对应 worktree。
