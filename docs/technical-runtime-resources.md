# Pins 技术方案：运行时资源

> 创建于 2026-08-11 17:37，最后更新于 2026-09-11 17:30。

## 1. 目录结构

```bash
$TMPDIR/pins-runtime/                                      # Pins 本机运行时资源根目录
├── isolate-8799-<run-id>/                                 # 单次隔离测试任务库，8799 是 UI 端口
│   ├── tasks/                                             # 本次测试创建的任务 Markdown
│   ├── assets/                                            # 本次测试上传的图片和附件
│   ├── .locks/                                            # 只协调这份隔离任务库的内部锁
│   └── .logs/                                             # 本次测试的 UI 和诊断日志
│
├── locks/                                                 # 跨 Pins 进程共享的运行时锁
│   └── worktree/                                          # Git worktree 生命周期相关锁
│       ├── cleanup-worker-by-store/                       # 每份 PINS_DIR 最多一个清理 worker
│       │   └── <pins-dir-hash>.lock                       # key = realpath(PINS_DIR)
│       └── operation-by-repo/                             # 每个 Git 主仓串行执行 worktree 操作
│           └── <repo-hash>.lock                           # key = realpath(Git 主仓)
│
├── codex/                                                 # Pins 托管 Codex 会话的本机通信资源
│   └── <task-id>-<controller-pid>/                        # 一次 controller 运行实例
│       ├── control.sock                                   # Pins、app-server、TUI 的 Unix socket
│       └── thread                                         # control.sock 当前托管的 Codex thread id
│
├── traex/                                                 # Pins 托管 TRAE CLI 会话的本机通信资源
│   └── <task-id>-<controller-pid>/                        # 一次 controller 运行实例
│       ├── endpoint                                       # 独占 App Server 的回环 ws:// 地址
│       └── thread                                         # 该 App Server 当前托管的 TRAE CLI thread id
│
└── quarantine/<timestamp>/                                # 来历不明的旧目录，删除前的可恢复暂存区
```

`PINS_RUNTIME_ROOT` 可以把整棵树搬到别处，作用与 `PINS_DIR` 之于任务库相同。单元测试用它把锁和 socket 关进各自的临时目录，teardown 时整体删除，因此测试不会在真实 `$TMPDIR` 里留下无人认领的锁文件。

`$PINS_DIR/.locks/` 不迁入 `$TMPDIR/pins-runtime/locks/`。两者的所有权不同：

```bash
$PINS_DIR/.locks/                                          # 一份任务库私有的锁
├── task-store.lock                                        # 任务文件版本检查与原子提交锁
├── git-sync.lock                                          # 该任务库 Git index/commit 锁
└── tasks/
    └── <task-id>.lock                                     # 该任务完整 start/done/remove 操作锁
```

| 锁路径 | 锁 key | 被保护资源 |
|---|---|---|
| `$PINS_DIR/.locks/task-store.lock` | `PINS_DIR` | 一份任务库的任务文件提交 |
| `$PINS_DIR/.locks/tasks/<task-id>.lock` | `PINS_DIR + task-id` | 一份任务库中的一个任务 |
| `$PINS_DIR/.locks/git-sync.lock` | `PINS_DIR` | 一份任务库自己的 Git index/commit |
| `cleanup-worker-by-store/<pins-dir-hash>.lock` | `PINS_DIR` | 一整轮 deferred/orphan worktree 清理 worker |
| `operation-by-repo/<repo-hash>.lock` | Git 主仓 | 同一 Git 仓库的 worktree 创建、恢复和删除 |

同一个 Git 主仓始终映射到同一个 `operation-by-repo` 锁，不区分真实任务库、隔离任务库、主仓代码或任务 worktree 代码。不同 `PINS_DIR` 操作同一个 Git 主仓时，任务库内部锁不同，但 repo operation 锁相同。

## 2. 运行时资源设计

### 2.1 隔离测试任务库

#### 功能

隔离测试任务库为一次 `pins ui --isolate` 或黑盒测试提供独立的 `PINS_DIR`。测试创建、删除任务或触发附件 GC 时，只读写本次运行目录，不接触真实 `~/.pins`。

它不是 `~/.pins` 的镜像，也不是 Git 仓库。启动时不会复制或同步真实任务。端口用于定位对应 UI 实例，`run-id` 用于区分同一端口的不同测试批次。

正常退出时删除整个目录。异常退出时由 runtime janitor 根据 owner 存活性和时间兜底清理。

#### Demo 数据

**目录实例**

```text
isolate-8799-20260811T163012-76472-a1b2/
```

**字段实例**

```properties
port: 8799
run-id: 20260811T163012-76472-a1b2
started-at: 2026-08-11 16:30:12
owner-pid: 76472
random: a1b2
```

**目录内容**

```bash
isolate-8799-20260811T163012-76472-a1b2/
├── tasks/                                                  # 本次测试创建的任务 Markdown
│   └── p-demo.md
├── assets/                                                 # 本次测试上传的附件
│   └── img-20260811-163100-a1b2c3.png
├── .locks/                                                 # 隔离任务库内部锁
│   ├── task-store.lock
│   └── tasks/p-demo.lock
└── .logs/ui.log                                            # UI 和诊断日志
```

### 2.2 Worktree 清理 worker 去重锁

#### 功能

`cleanup-worker-by-store` 保证同一份 `PINS_DIR` 同时最多运行一个 worktree 清理 worker。

清理 worker 处理两类候选：

- deferred worktree：任务已经完成或归档，但完成时仍有会话驻留，因此延迟删除。
- orphan worktree：任务文件已经被删除，但 Git 注册或 worktree 目录仍然存在。

该锁只负责避免重复清理 worker。它不直接保护某个 Git 仓库的创建或删除，也不表示所有候选都会被删除。拿不到锁的自动维护入口直接跳过，不排队堆积 worker。

#### Deferred 与 orphan 的区别

| 对比项 | Deferred worktree | Orphan worktree |
|---|---|---|
| 任务卡片 | 仍然存在 | 已经不存在 |
| 任务状态 | 必须实时为 `done` 或 `archived` | 无状态可读；锁内必须再次确认任务文件不存在 |
| worktree 来源 | 任务卡仍记录 `worktree` 和 `branch` | 从已知 Git 主仓的 worktree 注册和 `<repo>_p-xxxx` 目录名反查 |
| 常见产生方式 | `pins done` 已完成 merge/push，但会话仍以该目录为 cwd，或清理 hook 暂时失败 | `pins remove`、人工删除任务文件、旧版本异常退出后，任务记录消失但 worktree 未同步删除 |
| 恢复依据 | 任务卡中的确定性路径、分支和完成状态 | Git 注册、目录命名、实时任务文件不存在及仓库安全检查 |
| 最终删除条件 | 无人驻留、工作区干净、任务分支未变化且已合入主仓 | 无人驻留、工作区干净、任务文件仍不存在、分支名匹配目录且已合入主仓 |

两者的产生过程与共同的删除入口：

```mermaid
flowchart LR
    subgraph Deferred["Deferred：任务事实还在"]
        direction LR
        D1["任务 worktree 中执行 pins done"] --> D2["merge / push 已完成<br/>任务可以安全进入 done"]
        D2 --> D3{"当前 Codex / Claude 进程<br/>仍以该 worktree 为 cwd？"}
        D3 -->|"是：立即删除会让活会话 cwd 悬空"| D4["保留任务卡中的 worktree / branch<br/>标记等待定向清理或 worker 重试"]
    end
    subgraph Orphan["Orphan：任务事实已不在"]
        direction LR
        O1["tasks/p-demo.md 被 pins remove<br/>或外部操作删除"] --> O2["Git 仍注册 HelloWorld_p-demo worktree<br/>或对应目录仍存在"]
        O2 --> O3["cleanup worker 从已知主仓<br/>发现目录名中的 p-demo"]
    end
    D3 -->|否| Gate
    D4 --> Gate
    O3 --> Gate["取得 repo operation 锁<br/>锁内复核任务事实"]
    Gate --> Del["无人驻留 + 工作区干净<br/>+ 分支已合入主仓 → 删除"]
```

Deferred 代表“任务事实还在，只是资源晚一点收尾”；orphan 代表“任务事实已经不在，只剩无法由任务卡直接认领的项目资源”。二者最终删除都进入同一个 repo operation 锁和安全检查入口。

#### Demo 数据

**锁路径**

```text
locks/worktree/cleanup-worker-by-store/2bf880bab2817965.lock
```

**锁字段**

```properties
pins-dir: /Users/example/.pins
pins-dir-hash: 2bf880bab2817965
hash-rule: SHA-256(realpath(PINS_DIR)) 的前 16 位
file-size: 0 bytes
lock-mode: LOCK_EX | LOCK_NB
file-content: 空
lock-owner: 由内核记录在进程文件描述符和 inode 上
```

### 2.3 Worktree 仓库操作锁

#### 功能

`operation-by-repo` 串行化一个 Git 主仓中的 worktree 创建、复用、恢复、解锁和删除。

取得这把锁的调用方不限定为 worker：

- `pins start --auto-worktree` 创建或复用任务 worktree。
- `pins done` 直接清理已交付任务的 worktree。
- controller 退出时定向补清理当前任务。
- cleanup worker 删除 deferred 或 orphan worktree。

同一个 Git 主仓只有一个 repo operation 锁。不同 Git 主仓使用不同锁，可以并行操作。

#### Demo 数据

**锁路径**

```text
locks/worktree/operation-by-repo/294062face29743b.lock
```

**锁字段**

```properties
repo-path: /Users/example/.agents/skills/pins
repo-hash: 294062face29743b
hash-rule: SHA-256(realpath(Git 主仓)) 的前 16 位
file-size: 0 bytes
lock-mode: LOCK_EX
file-content: 空
lock-owner: 由内核记录在进程文件描述符和 inode 上
```

**其它仓库 hash**

```properties
1111111111111111: /Users/example/workspace/demo-editor
2222222222222222: /Users/example/workspace/demo-game
3333333333333333: /Users/example/workspace/demo-service
```

### 2.4 Worktree 清理逻辑

清理 worker 先取得 `cleanup-worker-by-store`，成为这份任务库唯一的清理 worker。扫描到具体候选并准备修改某个 Git 仓库时，再取得该仓库的 `operation-by-repo`，并在 repo 锁内重新读取任务和 Git 状态。

```mermaid
flowchart LR
    Trigger[Board 启动、显式维护<br/>或任务归档时的前置检查]
    WorkerLock[(cleanup-worker-by-store)]
    Scan([扫描 deferred 和 orphan 候选])
    Candidate{发现候选?}
    RepoLock[(operation-by-repo)]
    Recheck([锁内实时重读任务和 Git 状态])
    Safe{"仍满足安全条件?<br/>干净判定忽略 Pins 自建的共享依赖软链"}
    Delete([删除 worktree 并安全删除分支])
    Keep([保留并等待下次清理])

    Trigger -->|非阻塞申请| WorkerLock
    WorkerLock --> Scan
    Scan --> Candidate
    Candidate -->|否| Keep
    Candidate -->|是| RepoLock
    RepoLock --> Recheck
    Recheck --> Safe
    Safe -->|是| Delete
    Safe -->|否| Keep
```

清理时的并发边界：

- worker 锁避免同一任务库重复扫描、重复 `lsof` 和重复 Git 查询。
- repo operation 锁避免创建、恢复和删除同一 Git 仓库的 worktree 发生竞态。
- sweep 期间不批量持有所有 repo 锁；只有处理到某个候选时才取得对应 repo 锁。
- `pins start` 和 `pins done` 不取得 worker 锁，只取得目标 repo operation 锁。

### 2.5 Worktree 清理触发

#### Startup maintenance

`startup maintenance` 不是操作系统启动，也不是启动 Pins daemon。它是每次 `pins <command>` 解析完命令参数后、真正执行子命令前的一段通用前置维护。

这段维护只做轻量、与命令直接相关的自愈，不含全局 worktree 清理：

1. 跳过 hook、内部 worker 和 `_serve` 等内部命令，避免递归维护。
2. `pins ui` 只扫描 `doing` 任务，为仍存在的任务 worktree 补齐 `~/.local/bin/<repo>_<task-id>` 预览命令软链，然后返回；看板后续自行安排异步清理。
3. `show`、`note`、`start`、`done` 等定向命令不执行整库启动维护。只读写目标任务的路径使用 `refresh_task()`；`show` 这类需要父子关系的查询则填充一次 `TaskSnapshot`，目标任务、子任务和关系索引全部复用同一代内存快照，不再另起 frontmatter 扫描路径。
4. `pick`、`list`、`active`、`report`、`dashboard` 等本来就读取整库的聚合命令顺手检查 `done` 任务是否已满 7 个自然日；满足条件时改为 `archived`。整库读取对独立 Markdown 文件使用有界线程池并行完成，解析结果仍只保留在当前进程的 `TaskSnapshot` 中。预览软链回填仍由 `pins ui` 承担，不再让每条 CLI 重复扫描。

```mermaid
flowchart LR
    CLI[解析 pins 子命令]
    Route{命令类型?}
    Archive[检查满 7 天的 done 任务]
    Command[执行用户子命令]

    CLI --> Route
    Route -->|内部或定向命令| Command
    Route -->|ui| UiLinks[补齐 doing worktree 命令软链]
    UiLinks --> Command
    Route -->|聚合命令| Archive
    Archive --> Command
```

全局 sweep 曾经挂在这里：真实 `~/.pins` 的普通 CLI 在当前进程同步跑完一次 worktree sweep 才进入命令正文，`CODEX_SANDBOX` 会话则委托 8787 主看板异步执行。它已被移除，改由下面的目标触发契约承担；`show/list/note` 因此不再与所有 Git 仓库、`lsof` 和 cleanup hook 的现场绑定。委托 8787 的分支只保留在看板侧，服务运行在 `workspace-write` 或 `read-only` 沙箱中的会话。

#### Sweep 扫描与删除

Worktree sweep 分为便宜筛选和昂贵复核：

```mermaid
flowchart LR
    Tasks[读取任务快照]
    Cheap{done 或 archived<br/>有 worktree 和 branch<br/>目录名以 task id 结尾<br/>目录存在?}
    Registered{仍在 Git worktree 注册中?}
    Resident{lsof 或进程检查发现驻留?}
    GitSafe{当前分支匹配<br/>工作区干净<br/>分支已合入主仓?}
    RepoLock[取得 operation-by-repo]
    Recheck[锁内重读任务和 Git 状态]
    Hook[停止预览 daemon<br/>执行仓库 cleanup hook]
    Remove[git worktree remove<br/>删除分支与预览软链]
    Orphan[从已知主仓扫描<br/>任务文件不存在的注册 worktree]
    Keep[保留，等待下次维护]

    Tasks --> Cheap
    Cheap -->|否| Orphan
    Cheap -->|是| Registered
    Registered -->|否| RepoLock
    Registered -->|是| Resident
    Resident -->|是| Keep
    Resident -->|否| GitSafe
    GitSafe -->|否| Keep
    GitSafe -->|是| RepoLock
    RepoLock --> Recheck
    Recheck -->|状态变化或不安全| Keep
    Recheck -->|仍安全| Hook --> Remove
    Orphan --> Resident
```

没有 deferred 候选时，主要成本是读取任务、字符串筛选和 `os.path.isdir`；真实 `~/.pins` 还会整理已知主仓并扫描 orphan worktree。只有进入候选复核后才运行 Git 和驻留进程检查。仓库 cleanup hook 只在所有安全条件成立、已经准备删除时执行，并不是“发现候选就执行”。任何状态不明、有人驻留、工作区不干净、分支未合入或 hook 失败的候选都会保留。

#### 必要性评估

| 前置维护 | 是否仍在每条 CLI 前执行 | 当前入口 |
|---|---|---|
| 补齐 worktree 预览命令软链 | 否 | `pins ui` 启动时同步回填，后续由看板维护 |
| 自动归档满 7 天任务 | 仅聚合命令 | `pick` / `list` / `active` / `report` / `dashboard` 及看板读取 |
| 全局 worktree sweep | 否 | controller 退出时定向清理、Board 启动后异步清理、`pins gc worktrees` 显式清理 |

定向命令不为历史自愈扫描整库。全局 sweep 还需要跑 Git、`lsof` 和仓库 cleanup hook，因此继续只由去重 worker 或显式命令触发，不把 `show/list/note` 的响应时间和正确执行绑在所有 Git 仓库的现场上。

#### 目标触发契约

普通任务读写命令不执行全局 worktree 清理。目标触发关系如下：

| 事件 | 清理范围 | 是否全局扫描 | 是否阻塞普通命令 |
|---|---|---:|---:|
| `pins start --auto-worktree` | 创建或恢复目标 worktree | 否 | 仅等待目标 repo operation 锁 |
| `pins done` | 立即尝试清理目标任务 | 否 | 仅等待目标 repo operation 锁 |
| Codex / Claude / TRAE CLI controller 退出 | 定向补清理当前任务 | 否 | 否 |
| 真实 Board 启动完成 | 异步运行一个 cleanup worker | 是 | 否 |
| `pins gc worktrees` | 显式完整清理 | 是 | 用户明确等待 |
| `show/list/note/priority/...` | 不清理 | 否 | 否 |
| Board 退出 | 不执行同步全局清理 | 否 | 否 |

`pins done` 在活跃 AI 会话中执行时，当前会话往往仍以任务 worktree 为 cwd，因此只能完成 Git 交付并记录 deferred。Pins 托管 controller 退出时已经知道当前 task id，此时只定向重试该任务，不扫描整库。

真实 Board 成功监听并可用后，异步运行一次全局 cleanup worker，用于恢复 controller 异常退出、机器重启或旧版本遗留的 deferred/orphan 状态。Board 退出不执行同步全局清理，避免大目录操作拖慢服务退出；异常退出也不依赖 finally 保证 GC。

`pins gc worktrees` 作为 CLI-only 用户和故障排查的显式兜底，等待 worker 锁并输出扫描、保留、清理和失败数量。

### 2.6 Codex controller 运行实例

#### 功能

每个 Pins 托管的 Codex controller 创建一对生命周期一致的运行时资源：

- `control.sock`：Pins controller、Codex app-server 与 Codex TUI 的 Unix socket 通道。
- `thread`：声明同目录 socket 当前托管的 Codex thread id。

两者使用同一个 `<task-id>-<controller-pid>` 目录，不单独扫描或迁移。controller 正常退出时停止 app-server 并删除整个实例目录。长期任务绑定保存在任务卡 `session_id`，不依赖该临时目录。

#### Demo 数据

**controller 目录与 socket/thread 关系**

```bash
codex/p-3bh2-76472/                                        # task-id=p-3bh2，controller-pid=76472
├── control.sock                                           # Unix domain socket，无普通文件内容
│   ├── app-server-pid: 76509                              # 当前监听该 socket 的 app-server
│   ├── connectable: yes                                   # 当前可以建立 Unix socket 连接
│   └── file-content: none                                 # socket 不是保存正文的普通文件
└── thread                                                 # 普通文件，大小 36 bytes
    └── content: 019fef89-2dec-79e3-94ae-a3e4dc3a6768      # 当前 socket 承载的 Codex thread UUID
```

**controller 字段**

```properties
task-id: p-3bh2
controller-pid: 76472
app-server-pid: 76509
socket-type: Unix domain socket
socket-connectable: yes
thread-id: 019fef89-2dec-79e3-94ae-a3e4dc3a6768
thread-file-size: 36 bytes
```

**thread 文件内容**

```text
019fef89-2dec-79e3-94ae-a3e4dc3a6768
```

### 2.7 TRAE CLI controller 运行实例

#### 功能

Pins 托管的 `trae-cli` 会话由 `_traex-run` 控制器承载，与 Codex 同构但通道不同：TRAE CLI 的独占 App Server 监听动态回环 WebSocket，而不是 Unix socket。每个 controller 创建一对生命周期一致的运行时资源：

- `endpoint`：该 App Server 的回环 `ws://127.0.0.1:<port>` 地址，Pins 用它做 `thread/list`、`thread/name/set` 与判活。
- `thread`：声明该 App Server 当前托管的 TRAE CLI thread id，是 `pins start` 绑定 `session_id` 的事实来源。

两者放在同一个 `traex/<task-id>-<controller-pid>/` 目录，controller 正常退出时停止 App Server 并整目录删除。`pins gc runtime` 对 `endpoint` 里的地址真的 `connect` 一次，连不上才连同 `thread` 删除整个实例目录。长期任务绑定仍保存在任务卡 `session_id`。

#### Demo 数据

```bash
traex/p-3bh2-76472/                                        # task-id=p-3bh2，controller-pid=76472
├── endpoint                                               # 普通文件
│   └── content: ws://127.0.0.1:52144                      # 独占 App Server 的回环地址
└── thread                                                 # 普通文件
    └── content: 019fef89-2dec-79e3-94ae-a3e4dc3a6768      # 当前托管的 TRAE CLI thread UUID
```


## 3. 资源回收

### 3.1 整体删除边界

`$TMPDIR/pins-runtime/` 只保存可重建的 Pins 运行时资源，不保存任务卡、Git 提交或长期 Codex / TRAE CLI `session_id`。在所有资源 owner 都已经退出后，可以删除整个目录，下一次运行会重新创建。

但是“关闭当前可见的两个 AI 会话”不等于 owner 已全部退出。以下进程可能独立存活：

- 8787 主看板 daemon。
- 任务 worktree 的预览 daemon。
- detached worktree cleanup worker。
- controller 已退出但仍由 `launchd` 或 PPID 1 托管的 Codex / TRAE CLI app-server。

因此不能仅凭 AI 窗口数量无脑删除，也不能删除整个系统 `$TMPDIR`。回收只针对 Pins 明确拥有的对象，并且每一类都有自己的判活口径：

| 对象 | 判活方式 | 判定为空闲后 |
|---|---|---|
| 旧版本遗留锁文件 | 非阻塞抢一次 `flock`，抢到即无人持有 | 直接删除 |
| 当前共享 worktree 锁 | 同上，再叠 24 小时保留期 | 直接删除 |
| 单任务锁 `.locks/tasks/*.lock` | 同上 | 直接删除 |
| Codex `control.sock` | 真的 `connect` 一次 | 连同 `thread` 删除整个实例目录 |
| TRAE CLI `endpoint` | 按文件里的回环 `ws://` 地址真的 `connect` 一次 | 连同 `thread` 删除整个实例目录 |
| 隔离测试任务库 | 内部锁全部空闲，且超过 24 小时保留期 | 删除整个目录 |
| 来历不明的旧目录 | 同上 | 先移入 `quarantine/<timestamp>/`，再择期物理删除 |
| `quarantine/<timestamp>/` 批次 | 内部锁全部空闲，且超过 24 小时保留期 | 删除整个批次目录 |

锁定状态由内核记录在“进程打开的文件描述符 + inode”上，因此抢锁是唯一可靠的判据；按文件名里的 pid 或按 mtime 推断都会误删仍在使用的锁。socket 同理不能按文件是否存在推断：app-server 崩溃不会 unlink，controller 退出后 app-server 还可能被 `launchd` 收养继续服务。

单任务锁与共享锁同一套判据。任务归档或删除后，`.locks/tasks/<id>.lock` 再也不会被打开，但回收不看任务状态：只要此刻抢得到锁、且闲置超过保留期就删，下次写该任务时按原路径重建。`task-store.lock` 与 `git-sync.lock` 不参与回收——它们是长期复用的单例，删了只会立刻重建。

`quarantine/<timestamp>/` 是“先隔离再删”的前一半。只有隔离没有回收，等于把堆积从 `$TMPDIR` 顶层挪进 quarantine，因此批次目录同样按保留期回收；搬进来之前虽已判过活，删除前仍再查一次内部锁。

当前共享锁多一层保留期，是因为它们的 key 仍可能被随时命中。仓库被删除、任务库换路径后，对应锁文件再也不会被用到，只会一直留着，所以仍然需要回收入口。残留竞态：进程 A 打开锁文件、尚未 `flock` 时若正好被删除，进程 B 会新建一个 inode，两者可能各自持有不同 inode 的锁。窗口是微秒级，且要求恰好命中同一个闲置超过保留期的 key；因此这项回收只发生在显式 `pins gc runtime`，不放进任何自动路径。

### 3.2 旧版本遗留对象

旧版本把运行时对象直接写在 `$TMPDIR` 顶层：`pins-test-*`、`pins-worktree-*.lock`、`pins-ui-sweep-*.lock`、`pins-auto-archive-*.lock`、`pins-maintenance-*.lock`、`pins-codex-*.sock` 与 `pins-codex-*.thread`。当前代码不再创建这些名字，因此不存在“刚删完又被重新创建”的竞态；`pins gc runtime` 仍按上表逐个判活后才删除。

旧 `pins-test-*` 不改名成新的 `isolate-<port>-<run-id>/`。这些目录没有可靠的 `run-id` 和 owner，改名会把未知旧现场伪装成一次新运行实例；它们走 quarantine，比直接 `rm -rf` 可恢复。

回收不做双锁兼容过渡。兼容窗口保护的是“旧协议进程仍在运行”，而切换发生在没有存活 daemon、worker 和 controller 的时刻；只要不存在只认旧锁的进程，新旧锁互斥就没有保护对象。

### 3.3 活跃 Unix socket

活跃 socket 不能在线移动：路径已经写进 app-server 和 TUI 的连接参数，改名后旧连接不会自动切换。因此 controller 实例目录只在创建时决定路径，controller 正常退出时连目录一起删除；没有 listener 的死 socket 与同目录 `thread` 成对清理。

### 3.4 GC 入口

不增加常驻 GC daemon：

- isolate owner（看板 daemon）正常退出：删除自己的隔离任务库。
- Codex / TRAE CLI controller 正常退出：删除自己的实例目录，并定向补清理当前任务 worktree。
- 其它工具（如 Claude Code）的 `_agent-run` 父进程退出：同样定向补清理当前任务 worktree。
- 真实 Board 启动完成：异步运行一次 cleanup worker。
- `pins gc worktrees`：等待 cleanup worker 锁后运行一次完整 worktree 清理，并报出扫描、清理与保留数量。
- `pins gc runtime`：显式清理隔离任务库、死 socket 实例、闲置超过保留期的共享锁与单任务锁、迁移遗留的日志副本、旧版本遗留对象和过期的 quarantine 批次；`--dry-run` 只报告不删除。
- 诊断日志不走 GC：它们按大小自轮转，容量上限见 [Pins 技术方案：数据存储与运行状态](technical-persistence.md)。

### 3.5 验收标准

并发：

- 两个不同 `PINS_DIR` 操作同一 Git 主仓时，竞争同一个 `operation-by-repo` 锁。
- 同一 `PINS_DIR` 同时启动两个 cleanup worker 时，只有一个执行扫描。
- 不同 Git 主仓的 worktree 操作可以并行。
- cleanup worker 与 `pins start` 同时命中同一仓库时，由 repo operation 锁串行，并在锁内重新读取任务状态。

性能：

- `pins show/list/note/priority/...` 不触发全局 worktree 清理。
- Board 页面先可用，再异步启动 cleanup worker。
- controller 退出只定向处理当前任务，不扫描整库。

生命周期：

- 同一端口连续两次 isolate 使用不同 `run-id`，不复用任务、附件、锁或日志。
- 活跃 Unix socket 不迁移、不误删。
- 死 socket/thread 成对清理。
- 旧版本遗留对象只在判活为空闲后删除，来历不明的目录先进 quarantine。

可观测性：

```properties
runtime-gc-start: trigger=cli target=runtime
runtime-gc-end: target=runtime isolates=3 dead-sockets=1 idle-locks=12 log-copies=2 old-objects=9548
runtime-gc-end: target=worktrees scanned=4 removed=3 kept=1
ui-sweep-skip: reason=worker-running
```
