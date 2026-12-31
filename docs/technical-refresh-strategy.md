# Pins 技术方案：定时刷新策略

> 创建于 2026-08-16 16:56，最后更新于 2026-08-16 16:56。

## 刷新参与者

```mermaid
flowchart LR
    CLI[CLI 短进程]
    Store[(任务文件<br/>~/.pins/tasks)]
    Daemon[[Board Daemon<br/>HTTP + watchdog]]
    Browser([Browser Tab<br/>页面 + Worker])

    CLI -->|每次命令直接读写| Store
    CLI -->|仅 pins ui：启动或复用| Daemon
    CLI -.->|pins ui 默认打开页面| Browser
    Browser -->|HTTP：hb / tasks / task / 写操作| Daemon
    Daemon -->|heartbeat 响应 / 任务数据| Browser
    Daemon -->|读取、写入、fingerprint| Store
    Store -->|文件变化| Daemon
```

**定时监测结论：正常打开 Board 时，共有 2 个持续运行的周期定时器。**

1. **Browser heartbeat 定时器**：前台每 5 秒、后台每 20 秒执行；这是同一个定时器切换间隔，不是两条并行定时器。Worker 创建失败时，主线程每 5 秒的兜底定时器替代它，也不增加数量。
2. **Daemon watchdog 定时器**：每 2 秒执行一次；任务文件变化、源码变化、Tab 生命周期和约 20 秒一次的 Git reconcile 都复用这一条循环，不各自创建定时器。

CLI 没有持续定时器。60 秒 Git cooldown、800ms 激活合并、120ms 搜索防抖、350ms 刷新反馈都是命令或事件触发的一次性判断，不计入周期监测；自动归档同样没有每日定时器。

## 全景时序图

```mermaid
sequenceDiagram
    autonumber
    actor User as 用户 / 终端
    participant CLI as CLI 短进程
    participant Store as ~/.pins 任务文件
    participant Daemon as Board Daemon
    participant Browser as Browser Tab

    rect rgb(245, 245, 245)
        Note over User,Store: 没有打开 Board UI
        User->>CLI: ◆ C1　pins list / show
        CLI->>Store: ◆ C1　当次读取最新任务
        Store-->>CLI: 返回任务数据
        CLI-->>User: 输出结果并退出

        User->>CLI: ◆ C2　pins note / backlog / 其它写命令
        CLI->>Store: ◆ C2　当次写入任务
        opt Git sync cooldown 允许
            CLI->>Store: ◆ C3　命令结束时单次 Git reconcile
        end
        CLI-->>User: 命令完成并退出
        Note over CLI,Daemon: 普通 CLI 命令不会启动 Daemon
    end

    rect rgb(240, 248, 255)
        Note over User,Browser: 打开 Board UI
        User->>CLI: pins ui
        CLI->>Daemon: 启动或复用 Daemon
        CLI->>Browser: 默认打开 Board 页面
        CLI-->>User: 启动动作完成，CLI 退出

        Browser->>Daemon: ◆ B1　首次 GET /api/tasks
        Daemon->>Daemon: ◆ D5　当天首次请求检查自动归档门控
        Daemon->>Store: 读取当前任务快照
        Store-->>Daemon: 任务数据
        Daemon-->>Browser: 列表 + tasks_version
    end

    loop Daemon 每 2 秒
        Daemon->>Store: ◆ D1　比较任务目录 fingerprint
        alt fingerprint 变化
            Daemon->>Daemon: tasks_version + 1
        else 没变化
            Daemon->>Daemon: 保持当前版本
        end
        Daemon->>Daemon: ◆ D2　检查源码 mtime，稳定后热重载
        Daemon->>Daemon: ◆ D4　检查 Tab / ghost / 退出阈值
        opt 距上次任务库 Git 同步约 20 秒
            Daemon->>Store: ◆ D3　Git reconcile
        end
    end

    loop Browser 前台 5 秒 / 后台 20 秒
        Browser->>Daemon: ◆ B2　前台 5s / ◆ B3　后台 20s：GET /api/hb
        Daemon->>Daemon: ◆ D4　更新当前 Tab 最近存活时间
        Daemon-->>Browser: boot_mtime + tasks_version
        alt boot_mtime 变化
            Browser->>Browser: ◆ D2　页面空闲时整页 reload（阅读页推迟）
        else tasks_version 增大
            Browser->>Daemon: ◆ D1　GET /api/tasks
            opt 当前详情已打开
                Browser->>Daemon: ◆ B8　并行 GET /api/task?id=...
            end
            Daemon->>Store: 读取最新任务快照
            Store-->>Daemon: 最新任务数据
            Daemon-->>Browser: 返回列表 / 详情
            Browser->>Browser: 应用数据并重绘
        else 没有变化
            Browser->>Browser: 结束，不拉完整任务数据
        end
    end

    rect rgb(255, 250, 240)
        Note over Store,Browser: Board 写操作
        Browser->>Daemon: ◆ B6　POST 新建 / 编辑 / 拖拽等操作
        Daemon->>Store: 写任务文件
        Daemon-->>Browser: 写入成功
        Browser->>Daemon: ◆ B6　立即 GET /api/tasks
        Daemon-->>Browser: 返回写后最新数据
    end

    Browser->>Daemon: ◆ B7　手动刷新：立即 GET /api/tasks
    Daemon-->>Browser: 返回最新列表
    Browser->>Daemon: ◆ B9　输入停止 120ms 后 GET /api/search
    Daemon-->>Browser: 返回搜索命中

    Note over Daemon,Browser: ◆ B4　Worker 创建失败：主线程每 5 秒 heartbeat
    Note over Daemon,Browser: ◆ B5　切前台、focus、pageshow、online、resume：即时补 heartbeat
```

## 刷新策略介绍

### CLI

CLI 是按命令启动的短进程，每条 `pins ...` 命令直接读取或写入持久化任务文件 `~/.pins/tasks/*.md`，命令结束后立即退出，自身不保留定时刷新。普通 CLI 命令不经过 Daemon；只有 `pins ui` 会启动或复用 Daemon，并默认打开 Browser，启动动作完成后该 CLI 进程同样退出。

#### ◆ C1　命令读取

- 触发：执行 `pins list`、`pins show` 等读取命令。
- 流程：新建 CLI 短进程，直接读取任务文件，组织并输出结果。
- 结果：输出完成后 CLI 退出，不启动 Daemon，也不保留定时器。

```mermaid
flowchart LR
    A[执行读取命令] --> B[启动 CLI 短进程] --> C[(读取任务文件)] --> D[输出结果] --> E([CLI 退出])
```

#### ◆ C2　命令写入

- 触发：执行 `pins note`、`pins backlog`、`pins priority` 等写命令。
- 流程：CLI 直接修改任务文件并完成该命令的结束处理。
- 结果：写入可被后续 D1 检测；普通写命令本身不会启动 Daemon。

```mermaid
flowchart LR
    A[执行写命令] --> B[启动 CLI 短进程] --> C[(写任务文件)] --> D[结束处理] --> E([CLI 退出])
```

#### ◆ C3　CLI 写后 Git reconcile

- 触发：会产生写入的 CLI 命令结束。
- 流程：按最近一次提交时间执行默认 60 秒 cooldown；允许时做一次 reconcile。
- 结果：有 diff 时 commit，需要时异步 push；这是命令结束事件，不是后台 60 秒轮询。

```mermaid
flowchart LR
    A[写命令结束] --> B{60s cooldown 允许?}
    B -->|否| C[跳过本次]
    B -->|是| D[Git reconcile] --> E{需要 push?} -->|是| F[异步 push]
    E -->|否| G[结束]
```

### Browser

Browser Tab 通过 127.0.0.1 HTTP 与 Daemon 通信：用 `/api/hb` 探测版本，用 `/api/tasks`、`/api/task` 拉取数据，并通过各写接口修改任务。页面存在期间运行同一个 heartbeat 周期定时器，前台间隔 5 秒、后台间隔 20 秒；页面冻结时定时器暂停，恢复后立即补一次 heartbeat，关闭时上报 `/api/bye`。

#### ◆ B1　页面首次加载

- 触发：Board 页面初始化。
- 流程：Browser 请求 `/api/tasks`，Daemon 读取任务快照并返回列表与 `tasks_version`。
- 结果：页面获得首份完整数据并建立版本基线。

```mermaid
flowchart LR
    A[页面初始化] --> B[GET /api/tasks] --> C[Daemon 读取快照] --> D[返回列表 + tasks_version] --> E[首次渲染]
```

#### ◆ B2　前台自动同步

- 触发：页面可见时由 Worker 周期运行。
- 流程：每 5 秒请求 `/api/hb`，比较 `tasks_version` 与 `boot_mtime`。
- 结果：无变化时结束；有变化时进入 D1 或 D2 对应刷新路径。

```mermaid
flowchart LR
    A[页面前台] --> B[Worker 每 5s heartbeat] --> C{版本变化?}
    C -->|否| D[结束]
    C -->|是| E[拉任务或 reload]
```

#### ◆ B3　后台自动同步

- 触发：页面进入后台。
- 流程：同一个 Worker 清除 5 秒 interval，改用 20 秒 interval；不会并行运行两条定时器。
- 结果：继续维持 Tab 存活并降低后台请求频率。

```mermaid
flowchart LR
    A[页面进入后台] --> B[清除 5s interval] --> C[设置 20s interval] --> D[每 20s heartbeat]
```

#### ◆ B4　Worker 失败兜底

- 触发：Web Worker 创建失败。
- 流程：页面主线程改用 `setInterval(beat, 5000)`。
- 结果：保留 5 秒 heartbeat 能力，但不再进行前台 5 秒 / 后台 20 秒自适应切换。

```mermaid
flowchart LR
    A[创建 Worker] --> B{成功?}
    B -->|是| C[Worker 自适应 heartbeat]
    B -->|否| D[主线程每 5s beat]
```

#### ◆ B5　页面重新激活

- 触发：`visibilitychange`、`focus`、`pageshow.persisted`、`online` 或 `resume`。
- 流程：激活类事件在 800ms 内合并；随后即时发送一次 heartbeat。
- 结果：不等待下一次 5 秒 / 20 秒周期即可追赶最新版本；不新增周期定时器。

```mermaid
flowchart LR
    A[页面激活相关事件] --> B{800ms 内重复?}
    B -->|是| C[合并]
    B -->|否| D[即时 heartbeat]
    C --> D
```

#### ◆ B6　Board 写后刷新

- 触发：新建、编辑、拖拽、优先级等 Board 写接口成功。
- 流程：Daemon 先写任务文件；Browser 随后立即调用 `load()`，详情场景同时刷新列表和详情。
- 结果：本页面无需等待 D1 + heartbeat 周期即可显示写后状态。

```mermaid
flowchart LR
    A[Board 写操作] --> B[POST API] --> C[(Daemon 写任务文件)] --> D[返回成功] --> E[立即 load / loadWithDetail]
```

#### ◆ B7　手动刷新

- 触发：用户点击刷新按钮。
- 流程：立即请求 `/api/tasks`；按钮保持至少 350ms 的可感知加载反馈。
- 结果：不依赖版本信号，直接取得当前完整列表。

```mermaid
flowchart LR
    A[点击刷新] --> B[GET /api/tasks] --> C[应用最新列表] --> D[满足至少 350ms 反馈] --> E[提示完成]
```

#### ◆ B8　详情自动同步

- 触发：heartbeat 发现 `tasks_version` 增大，且详情已打开、当前没有编辑或菜单交互。
- 流程：并行请求 `/api/tasks` 与 `/api/task?id=...`。
- 结果：列表更新；当前详情快照真正变化时才重绘详情。

```mermaid
flowchart LR
    A[发现任务版本变化] --> B{详情可安全同步?}
    B -->|否| C[保留版本，后续重试]
    B -->|是| D[并行请求列表与详情] --> E{详情快照变化?}
    E -->|是| F[重绘详情]
    E -->|否| G[只更新列表]
```

#### ◆ B9　搜索结果刷新

- 触发：用户修改搜索关键词。
- 流程：输入停止约 120ms 后请求 `/api/search`；使用序号丢弃乱序返回的旧响应。
- 结果：刷新正文搜索命中，不改变任务列表版本。

```mermaid
flowchart LR
    A[输入关键词] --> B[等待 120ms 防抖] --> C[GET /api/search] --> D{响应仍是最新序号?}
    D -->|否| E[丢弃]
    D -->|是| F[应用搜索命中]
```

### Daemon

Board Daemon 由 `pins ui` 按需启动或复用，通过 127.0.0.1 HTTP 为 Browser 提供 Board API，并直接读取、写入和计算任务文件 fingerprint。它只有一条每 2 秒运行的 watchdog 周期循环，统一承担任务变化检测、源码热重载检查、Tab/ghost 生命周期检查，并按约 20 秒门控触发 Git reconcile。启动后 10 分钟没有首个 Tab 会退出；全部 Tab 明确离场后宽限 12 秒；Tab 心跳失联 150 秒转 ghost，ghost 最长保留 2 小时；此外还可由 `/api/quit`、SIGTERM 或 `PINS_UI_IDLE` 进入关闭流程。

#### ◆ D1　跨进程任务变化检测

- 触发：Daemon watchdog 每 2 秒运行。
- 流程：比较任务目录 fingerprint；变化时将内存 `tasks_version` 加一。
- 结果：后续 heartbeat 把新版本告诉 Browser，Browser 才拉取完整任务数据。

```mermaid
flowchart LR
    A[watchdog 2s tick] --> B[计算目录 fingerprint] --> C{与上次相同?}
    C -->|是| D[版本不变]
    C -->|否| E[tasks_version + 1] --> F[等待 Browser heartbeat 感知]
```

#### ◆ D2　源码热重载

- 适用范围：源码运行。heartbeat 的 `boot_mtime` 使用源码 mtime 指纹；热重载前检查源码，D1 任务同步、D3 Git reconcile 和 Tab/ghost 生命周期照常运行。
- 触发：watchdog 每 2 秒检查 `pins.py`、`board_html.py`、`insights.py`、`browser_runtime.py` 与 vendor 资源 mtime。
- 流程：同一变化连续两轮稳定后执行源码自检，等待在途请求，随后 `execve` 替换 Daemon。
- 结果：Browser 后续 heartbeat 发现 `boot_mtime` 变化，在页面空闲时整页 reload；阅读页（`/view/...`）例外，只推迟这次 reload。
- 阅读页例外的理由：整页就是一篇文档，reload 会重新渲染正文并把 `.doc-scroll` 归零，用户的阅读位置直接丢失。任务预览 Daemon 常跑在正在开发的 worktree 里，源码 mtime 频繁变化，每热重启一次就把正在读文档的人弹回顶部。离开阅读页本身就是一次真实导航，自然带上新代码，不需要额外补刷；推迟期间也不单独走 D1 拉任务数据，避免旧代码渲染新数据。

```mermaid
flowchart LR
    A[2s 检查源码 mtime] --> B{连续两轮稳定?}
    B -->|否| C[继续等待]
    B -->|是| D[源码自检] --> E[execve Daemon] --> F[heartbeat 感知 boot_mtime] --> G{阅读页?}
    G -->|否| H[页面 reload]
    G -->|是| I[推迟，保留阅读位置]
```

#### ◆ D3　任务库 Git reconcile

- 触发：watchdog 发现距上次同步达到默认 20 秒。
- 流程：检查任务库 Git 状态，有白名单 diff 时 commit，需要时异步 push。
- 结果：它不直接刷新 Browser；文件变化继续通过 D1 → B2 / B3 链路传播。

```mermaid
flowchart LR
    A[达到约 20s] --> B[Git reconcile] --> C{存在 diff?}
    C -->|否| D[结束]
    C -->|是| E[commit] --> F{领先远端?} -->|是| G[异步 push]
    F -->|否| H[结束]
```

#### ◆ D4　Tab 与 heartbeat 生命周期

- 触发：每次 `/api/hb` 更新 Tab 最近存活时间；watchdog 每 2 秒检查生命周期阈值。
- 流程：活跃 Tab 超过 150 秒无 heartbeat 时转入 ghost；ghost 最长保活 2 小时；明确关闭走 12 秒宽限。
- 结果：决定 Daemon 继续提供刷新服务还是退出，不产生另一套任务数据刷新。

```mermaid
flowchart LR
    A[收到 heartbeat] --> B[更新 Tab 存活时间]
    B --> C{持续有 heartbeat?}
    C -->|是| B
    C -->|150s 失联| D[转 ghost] --> E{2h 内恢复?}
    E -->|是| B
    E -->|否| F[移除 ghost] --> G{还有 Tab / ghost?}
    G -->|否| H[Daemon 退出]
```

#### ◆ D5　自动归档

- 触发：当天第一次 `/api/tasks`，或 `pick`、`list`、`active`、`report`、`dashboard` 等聚合 CLI 调用。
- 流程：每日门控允许时扫描 `done` 任务，把没有未处理补充且完成满 7 个自然日的任务归档。
- 结果：可能写任务文件并进入 D1 刷新链路；没有独立的每日定时器。

```mermaid
flowchart LR
    A[业务读取到来] --> B{今天已经扫描?}
    B -->|是| C[跳过]
    B -->|否| D[扫描 done 任务] --> E{有未处理补充?}
    E -->|是| F[保持 done]
    E -->|否| G{完成满 7 天?}
    G -->|否| F
    G -->|是| H[写为 archived] --> I[进入 D1 变化检测]
```

### 创建待办后的反馈与耗时

新建待办或将灵感转为待办成功后，表单原位显示标题和「已创建」。占位按任务 ID 保存，整板重建时重新挂载。任意一次已应用的快照包含该 ID 且已离开灵感列时，移除占位，按现有筛选展示。列表请求失败时保留回执，「重新刷新」只读列表，心跳也可恢复。

在 `~/.pins/.logs/ui.log` 中按 `op=` 关联同一次提交。计时不记录标题或正文。

- `create-server` 的 `phase=create` 或 `promote` 记录处理总耗时 `operation_ms`，其中 `write_ms` 为持久化调用耗时。幂等命中没有再次写入。关联列表请求的 `phase=tasks` 分列版本同步、构建整板、编码和发送耗时。
- `create-client` 各值是从提交请求起算的毫秒偏移。依次记录创建响应、占位、发起刷新、响应头、解析完成、卡片渲染和双 rAF 绘制机会。相邻偏移相减可估算阶段耗时。绘制机会不保证卡片在视口内，后台标签页也会延迟回调。若心跳先更新看板，部分列表阶段可能缺失。未渲染卡片记为 `hidden`，创建或刷新失败分别记为 `create_error`、`refresh_error`。

## Heartbeat 与 Daemon 生命周期

### `/api/hb`：轻量心跳与版本探测

`hb` 是 heartbeat 的缩写。Browser 周期调用：

```text
GET /api/hb?tab=<当前页面随机 tab id>
```

| 数据 / 行为 | 含义 |
|---|---|
| `tab` | 更新当前 Browser Tab 的最近存活时间 |
| `tasks_version` | 表示任务目录是否变化；只有版本增大才请求完整任务数据 |
| `boot_mtime` | 表示 Daemon 代码或静态资源是否换代；变化时安全 reload，阅读页推迟到离开为止 |

`/api/hb` 不返回完整任务列表。无变化时请求到此结束；有变化时 Browser 才继续请求 `/api/tasks` 或 `/api/task`。

### Daemon 生命周期：Tab、ghost 与退出

普通 `pins list`、`pins show`、`pins note`、`pins dashboard` 不会启动 Daemon。只有 `pins ui` 会启动或复用 Daemon；完成启动动作后，`pins ui` 的 CLI 进程仍会退出。

| 生命周期条件 | 默认阈值 | 结果 |
|---|---:|---|
| `pins ui --no-open` 或浏览器未成功打开 | 启动后 10 分钟没有首个 Tab | Daemon 退出 |
| 全部 Tab 明确 `/api/bye` | 12s 宽限 | 没有 Tab / ghost 时退出；页面刷新可以在宽限内回来 |
| Tab heartbeat 失联 | 150s | 转入 ghost，暂不退出 |
| ghost 一直不回来 | 2h | 移除 ghost；没有其它 Tab 时退出 |
| 系统睡眠后恢复，watchdog 发现间隔超过 30s | 下一轮 2s tick | 重置 Tab / ghost 时间，给页面重新 heartbeat 的机会 |
| `/api/quit` 或 SIGTERM | 事件发生时 | 进入关闭流程 |
| `PINS_UI_IDLE` | 默认关闭；可配置秒数 | 无任何请求超过阈值时退出 |

这些生命周期规则只管理 heartbeat 服务的存活，不是另一套任务数据刷新机制。
