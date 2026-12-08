# Pins 技术架构：整体架构

> 创建于 2026-07-11 09:43，最后更新于 2026-09-20 09:50。

## 架构目标

Pins 优先选择本地文件、可读格式和标准工具，不依赖数据库或常驻后端。任务文件是持久化真源；每个 Pins 运行进程通过唯一 `TaskSnapshot`、`PinsApp` 和 `TaskStore` 访问任务，CLI、看板和 AI 工具只是同一领域模型的不同入口。

```mermaid
flowchart TB
    Store[(~/.pins<br/>tasks + assets + chats)]
    CLI[Pins CLI]
    Board[Board UI + local HTTP]
    Agents[AI tools]
    Git[Git + worktree]

    Store --> CLI
    Store --> Board
    Store --> Agents
    CLI --> Git
    Board --> Git
    Agents --> Git
```

## 源码组织

| 文件 | 职责 |
|---|---|
| `pins.py` | 任务状态接口、领域规则、CLI、看板 API、HTTP daemon、Git/worktree 和 Agent 唤起 |
| `board_html.py` | 无构建步骤的单文件 SPA，以 `BOARD_HTML` 字符串对外提供 HTML/CSS/JS，并调用本地 Mermaid 依赖渲染图表 |
| `SKILL.md` | AI 在什么时候如何使用 Pins 的操作规则 |
| `docs/` | 当前产品设计和技术终稿 |
| `tests/` | 核心数据层、CLI 和后端行为验证 |

前端和后端分文件且不引入打包步骤。官方 Mermaid 以固定版本的浏览器 bundle 存在
`assets/vendor/`，由本地 `/vendor/*` 白名单路由提供，不依赖 CDN 或运行时网络。

## 数据存储

```text
~/.pins/
├── tasks/
│   └── p-xxxx.md
├── assets/
│   ├── img-<timestamp>-<random>.<ext>
│   ├── doc-<timestamp>-<random>-<name>.<ext>
│   └── .trash/
├── chats/
│   └── p-xxxx.jsonl                  # AI 对话 sidecar，一行一条消息
├── .locks/
│   ├── task-store.lock
│   ├── git-sync.lock
│   └── tasks/
│       └── p-xxxx.lock
└── .logs/
    ├── ui.log
    ├── codex-app-server.log
    └── tool-detect.log
```

每个任务是一个 Markdown 文件：

- frontmatter 存状态、优先级、父子归属、时间、工具、会话、worktree 和分支等结构化字段。
- Markdown 正文存描述、补充、关联文档和进度日志。
- 子任务是独立文件，通过 `parent` 和 `seq` 形成两层关系。

`.locks/task-store.lock` 串行化短时文件提交；`.locks/tasks/p-xxxx.lock` 串行化同一任务的完整操作，尤其覆盖 `pins done` 的读取、Git 交付和最终状态落盘。`.locks/` 与 `.logs/` 都由任务库 `.gitignore` 整体忽略，不进入任务库同步。

任务文件可以被人、CLI 和 AI 直接读取；没有额外索引数据库需要同步。

目录中的任务、资产、锁和日志具有不同生命周期。只有任务、资产和软删除恢复区属于
跨设备任务数据；其余均为本机状态。完整归属、同步与清理规则见
[Pins 技术方案：数据存储与运行状态](technical-persistence.md)。

### 任务状态层

每个 Pins 进程通过一个 `PinsApp` 访问任务状态：

- `TaskSnapshot` 保存本进程当前看到的完整任务表与派生索引。
- `TaskQuery` 固定一次命令或 HTTP 请求读取的数据版本。
- `TaskStore` 负责 Markdown 持久化、文件版本校验、锁和原子替换。
- 单文件解析缓存按文件指纹复用未变化任务的解析结果。

`TaskSnapshot.generation == 0` 表示尚未完成全量加载，单任务操作不会向其中填入局部记录；
完成过全量加载后，局部读写可同步目标记录并清空目录指纹，下一次完整查询再整体核对全库。
只有 generation 为正且目录指纹有效的 snapshot 可以生成 `TaskQuery`。状态只存在当前进程
内，不落盘，也不维护跨进程快照缓存。

多个进程共享任务文件，不共享内存。完整的读取、写入、冲突和 `pins done` 恢复协议见 [Pins 技术方案：任务状态与并发控制](technical-task-state.md)。

### 完成卡自动归档

`done` 卡片完成满 7 个自然日后由 `_auto_archive_completed_tasks()` 自动转为
`archived`。带未处理补充的完成卡继续保留在 `done`，等待用户重开处理；完成时间只认
`done_at`，拿不到就保持原状，不从进度日志或 `updated` 猜。

- 看板的 `board_data()`（即每次 `/api/tasks`）维护一次，已打开页面会在轮询刷新时看到状态变化。
- `pick` / `list` / `active` / `report` / `dashboard` 这类本来就读整库的聚合 CLI 顺手维护一次；`show` / `note` / `start` / `done` 等定向命令不为自动归档扫描整库。`pins ui` 交给它拉起的 daemon，显式 `pins archive` 由命令自己处理。
- 年龄按自然日算，不要求满 7×24 小时：同一天完成的一批卡统一在第 7 天归档，忽略几小时几分。
- 是否有未处理补充复用 `has_unread_supplement()` 的完成卡重开判定，不新增归档专用字段；补充被下一轮 `done_at` 盖过后才恢复自动归档资格。
- 自动归档与普通写入共用 `TaskStore` 的目录锁和 `etag` 校验。扫描后任务已被其它进程或人工修改时跳过本次归档，保留新版本并等待下一次维护，不重复追加进展，也不阻断 `/api/tasks` 或 CLI。
- 自动归档保留 `owner_tool` 和 `updated`，只写 `archived_at` 与明确的系统进度事件；Git reconcile 会从工作区真实 diff 中发现这次变化。
- 隔离 daemon 只处理自己的测试任务库，不触碰真实 `~/.pins`。

#### 每日门控

`_AUTO_ARCHIVE_LAST_DAY` 在进程内记录每个 `PINS_DIR` 当天是否已经扫描。Board daemon 同一天内复用门控结果；CLI 进程在启动维护时执行扫描。门控不落盘，不进入任务库同步。

### Repo 列表顺序

`/api/tasks` 不计算也不返回 Repo 列表顺序。只有用户真正点击顶部仓库筛选、详情导航栏项目胶囊、
缺工作区恢复入口或新建任务的仓库胶囊时，浏览器才请求 `/api/repos`。后端直接复用
当前 `TaskQuery` 的内存快照，不为排序重新读取任务文件：

1. 主键是该仓库最近一次卡片活动的**日期**（卡片取 `updated`，缺失回落 `created`；
   子任务继承父任务的仓库）。不设时间窗口，也不排除今天，窗口外的老仓库同样按
   真实新旧排序。
2. 次键是最近 7 个自然日（含今天，窗口为 `[今天 - 6 天, 今天]`）的卡片数量，倒序。
   它只在同一天的桶内生效，用来把主力仓库排在当天顺手碰一下的仓库前面。
3. 末键是仓库名 casefold 升序。只有最近活动同一天、窗口内卡片数也相同时才会用到。
4. 每次请求都完整重算，不做进程内缓存。

主键只比日期不比时刻，是这里唯一的防抖机制。反复更新一张**已经落在次键窗口内**的
卡片（`note` / `start` / 拖拽 / 编辑，日常绝大多数操作）既不改主键也不改次键，顺序
纹丝不动。日内仍会换位的只有四种真实事件：新建卡片、今天首次碰一张 7 天以上没动过
的老卡、删除卡片，以及某个仓库当天首次被碰到而跳桶。重放真实进度日志实测每天换位
3~8 次（平均 4.4 次，约一半来自桶内次键变化）；主键若精确到秒则是每天 10~47 次。

跨桶与桶内是两件事：**跳桶靠主键，落位靠次键**。例如某仓库昨天最后活动、今天被更新
一次，它会先跳进今天的桶，再按窗口内卡片数在桶内定位——卡片数多的主力仓库因此会
一次性越过若干张卡片少但今天碰过的仓库。

桶宽固定为 1 天，不是可调参数。加宽到 3 天或 7 天会同时损坏两端：活跃区里最近几天
有活动的仓库被塞进同一个桶，主键失效、整体退化成纯频次排序；而尾部相邻天数（如 9
天前与 10 天前）也会落进同一个桶，那里次键卡片数恒为 0，于是只能靠仓库名排序，
"最近动过的反而排在更久没动的后面"这个原始问题会原样复发。1 天是唯一能让日期这个
键在全区间始终有效的宽度。

排序只看任务卡的 `updated`/`created`，不读进度日志。自动归档这类系统事件会写进度
日志但不 bump `updated`，因此不会把仓库顶进今天的桶——它不是"用户在这个仓库干活"。

`repo_wts` 与 Repo 列表顺序由同一个按需接口返回。整条路径只使用任务快照，不维护
进程内缓存、磁盘派生缓存、文件锁、跨日心跳预检或原子快照写入。

`repo_wts` 给出的是仓库的**主 worktree 根**，不是任何一条任务专属 worktree。候选路径
全部来自任务卡的 `worktree` 字段，而启用自动 Worktree 的仓库里每张卡记的都是
`<仓库名>_<任务id>`，主仓根可能一次都没有被记录过；这些目录又随 `pins done` 一起
删除，直接拿来当仓库的代表路径必然周期性失效。因此候选先经归一：按命名约定剥掉
`_<任务id>` 后缀取同级主目录，只有目录名带任务后缀却在同级找不到主目录这种非常规
布局，才回落到一次 `git --git-common-dir`。归一顺序刻意把纯字符串判定放在 Git 之前，
避免在排序比较里重新引入 Git 子进程。

「哪条是主目录」按同一套命名约定判定，不比对目录名与仓库名是否相等：仓库名取自
remote 短名，而本地目录名未必与之相同，相等判定在这类仓库上恒为假。

同理，`worktree` 写入时抓取 `repo_url` 的动作在目录已被清理时，也按命名约定退到同级
主仓目录再抓一次；否则 `repo_url` 会永久空缺，展示层只能回落成目录名，凭空产生一个
`<仓库名>_<任务id>` 形态的假仓库。

## 领域规则边界

CLI 命令和看板 HTTP API 并列使用同一组任务读写和校验函数。

- 前端的禁用状态、拖拽反馈和按钮隐藏只是交互优化。
- 状态流转、层级限制、未完成子任务保护和字段合法性必须在 Python 后端再次判定。
- 任何其它工具直接改动任务文件后，看板会通过文件指纹检测变化并刷新。

## AI 对话流

进度日志只记任务事件；AI 对话全量落在 `chats/<id>.jsonl`，由 Pins 从 Codex / TRAE CLI rollout 或
Claude Code session 抽取（回填 + 回合结束实时同步），看板详情页以「对话」tab 展示并在进度日志里
按时间戳插入对话锚点。格式、抽取规则与触发点见 [technical-session-records.md](technical-session-records.md)。

## 任务附件

图片由看板上传，或通过 `pins note --input-image` / `--output-image` 写入
`~/.pins/assets/`，任务正文使用 `../assets/<name>` 相对引用。`--input-image`
属于用户输入，`--output-image` 属于 AI/工具处理产物；两种语义分开存入同一条进展。

任务过程文档通过 `pins doc <id> <PATH>...` 关联：

- 文件位于任务所属仓库的 `docs/` 下时，任务只保存 `pins-repo://<id>/docs/...`
  稳定引用。看板打开时优先从存活的任务 worktree 读取，worktree 在 done
  后清理则回退到主 worktree。
- 其它位置的过程文档复制为 `assets/doc-*`，任务正文使用标准 Markdown
  链接 `../assets/<name>`，不再依赖会随任务结束丢失的 `/tmp` 路径。
- 看板只暴露已绑定的 repo `docs/` 文件和 `doc-*` 任务附件。HTML/XML 按纯文本
  提供，其它未知格式下载，避免同源脚本执行。单文档上限 50 MB。

与任务无关的本地 Markdown 走独立的 `pins view <PATH>...`（可一次传多份，逐份登记、
各自独立 token）：CLI 在当前 Pins 入口对应的
daemon 内存中登记真实文件，浏览器只获得 `/view-doc/<token>` 临时 capability。该路径
不写任务正文、不复制到 `assets/`，也不建立仓库或任务关系；daemon 退出后映射自然消失。
相对资源只能解析到入口文档所在目录内，后端以 realpath 再次阻止目录逃逸。

回收采用“全任务引用扫描 + 30 天软删除”：

1. 任务删除或编辑取消时，将候选附件与所有任务正文中的引用求差集。
2. 仍被任意任务引用的附件不做处理。
3. 无引用附件先移入 `assets/.trash/`，不立即物理删除。
4. 超过 30 天的回收站文件在下一次 GC 时清理。

单个图片上限 15 MB，支持 PNG、JPEG、GIF 和 WebP。自动化测试必须显式启用 `--isolate`，以避免操作真实任务和附件。

## 任务库同步（git-init）

`pins git-init` 把 `~/.pins` 变成一个独立 Git 仓库，与被管理项目的主仓和任务 worktree 相互独立。任务写入和 Git 同步解耦：业务操作只完成任务、资产或配置文件落盘，不在写路径中执行 `git add`、commit 或 push，避免 Git I/O 和网络状态阻塞任务操作，也避免受限 Agent 沙箱写不进 `.git/index.lock` 时反过来让任务写入失败。

同步只认 Git 自身状态，不维护额外同步缓存：

- working tree 与 index 表示是否有内容需要 commit。
- HEAD 最近提交时间用于普通 CLI 的 60 秒 commit 限频。
- HEAD 与 upstream（缺失时回落到 `origin` 同名分支）的关系表示是否需要 push。
- `.locks/git-sync.lock` 只串行化跨进程的 `git add` / commit 临界区，不保存同步状态；Board 定时器也只存在于进程内。
- **「恢复」前先拉取**（p-9i8i）：看板「恢复」调用 `git_reconcile(pull=True)`——锁外先 `git fetch origin`（10 秒超时，断网静默跳过），commit 之后、push 之前，本机落后远端就持任务写锁 `git rebase` 上去；工作区又有新写入时留给下一轮，冲突则 `rebase --abort` 保持本地原样，记 `step=rebase`。这样另一台电脑接力过的任务，本机才拿得到新的会话 id。Board 定时同步和 CLI 收尾都不拉取、不碰网络。

同步只认白名单 `tasks/`、`assets/`、`chats/` 和 `.gitignore`——任务库的真源就是这四项。`chats/` 是 AI 对话 sidecar：虽然从会话文件抽取，但 Codex / Claude 的会话文件会被各自清理，抽取后它就是唯一留存的原文（p-q431 起纳入）。status 和 add 都带上这组 pathspec，`~/.pins` 里的其它文件既不会让工作区显示为 dirty，也不会被 commit。选白名单而不是 `git add -A` + `.gitignore`，是因为忽略规则只挡得住写文件时**已经知道**要挡的名字：旧版本代码、别的工具或人工放进任务库的产物没有对应规则，`add -A` 会直接把它们推到任务库远端。add 分两步执行：`add -u` 只更新已跟踪文件（含删除，未跟踪产物进不来，也兜住整个 `assets/` 被删光的情况），随后 `add -A -- <白名单中此刻真实存在的路径>` 收目录内新增的未跟踪文件；pathspec 必须先过滤存在性，因为 `git add` 匹配不到任何文件时会直接 fatal，而新任务库在建第一个任务、存第一张图之前没有这些目录。

任务创建、状态变化、补充、进展、图片、自动归档、迁移以及人工直接编辑只是产生文件 diff 的变更来源，不是 commit 入口。运行期只有 Board 与 CLI 两类执行入口：

| 入口 | 默认时机 | commit 限频 | 作用 |
|---|---|---:|---|
| Board daemon | 每 `PINS_GIT_SYNC_INTERVAL=20s` | 无额外限频 | 活跃看板期间批量收敛工作区变更 |
| 会产生写入的 CLI 收尾 | 任务、资产或维护命令结束 | `PINS_CLI_GIT_SYNC_COOLDOWN=60s` | 覆盖从不打开 Board 的纯 CLI 使用；纯读命令不 fork Git |
| Board daemon 收尾 | `_serve` 正常退出 | 0s | 浏览器全部关闭后提交不足 60 秒的最后变更 |

`pins ui` 的启动 CLI 只负责拉起独立的 `pins _serve` 进程后退出；Board daemon 本身仍是一个 CLI 子命令。因此关闭全部浏览器 tab 后，daemon 经过 tab 空闲缓冲退出，并由 `_serve` 的 CLI 收尾执行不限频的最后一次 reconcile，不需要第三个同步执行者。`pins git-init` 初始化时立即产生首个 commit，属于一次性初始化，不计入上述运行期入口。

```mermaid
flowchart LR
    Changes[任务/资产/人工编辑<br/>产生真实 Git diff]
    Board[Board 每 20 秒]
    CLI[写入型 CLI 收尾<br/>HEAD 60 秒限频]
    Serve[Board _serve 收尾<br/>不限频]
    Lock[.locks/git-sync.lock]
    Status{Git status}
    Commit[git add 白名单 + commit]
    Ahead{HEAD 是否领先远端}
    Push[异步 push]

    Changes --> Status
    Board --> Lock
    CLI --> Lock
    Serve --> Lock
    Lock --> Status
    Status -->|有 diff 且通过限频| Commit
    Status -->|无 diff| Ahead
    Commit --> Ahead
    Ahead -->|是| Push
```

reconcile 在同步锁内补齐运行时 `.gitignore`、读取 `git status`，有真实 diff 且满足本入口限频时执行一次批量 commit。commit 使用稳定的通用消息，不再依赖操作日志拼接描述。之后只要本地 HEAD 领先远端，就发起异步 push；push 失败不会阻塞当前命令，ahead 状态仍留在 Git 中，下一次 Board 或写入型 CLI reconcile 会继续重试。人工直接编辑产生的 diff 也会在这些入口一并收敛，不需要读命令额外执行 Git。

push 单飞：`git_push_async` 先非阻塞抢 `.locks/git-push.lock`，抢到后把这把 flock 传给 `git push` 子进程持有到退出；抢不到说明上一次 push 仍在上传，直接跳过。否则 Board 每 20 秒叠一个 push，一次大 push（积压附件）期间会有十几个进程上传同一个 pack、互相抢带宽（p-q431 实测 18 个并发）。

**失败可见性与锁残留自愈**（p-q431）：

- Git 在进程被强杀、断电时来不及删除自己的锁文件。`.git/HEAD.lock` 残留后每次 commit 都以 `Unable to create '.git/HEAD.lock': File exists` 失败，而 `add` 用的是 `index.lock`，照样成功——改动越积越多地躺在 index 里，同步静默停了 25 天。reconcile 在同步锁内先删除存在超过 10 分钟（`GIT_STALE_LOCK_SECONDS`）的 `index.lock`、`HEAD.lock` 和当前分支 ref 锁，并记 `git-sync-stale-lock-removed`。任务库的 add/commit 已由 `git-sync.lock` 串行，正常 Git 操作只持续几秒，超过阈值的锁只可能是崩溃残留。
- reconcile 把失败步骤和 Git stderr 记在进程内的 `_git_sync_error`；HEAD 领先远端超过 30 分钟（`GIT_PUSH_STALE_SECONDS`）视为 push 一直失败。
- 只有 Board daemon 上报：失败原因变化时写一行 `git-sync-fail store=… step=… err=…`，诊断面板按 `-fail` 后缀收成错误；恢复后写 `git-sync-ok` 解除告警（`DIAG_RECOVERY`），daemon 启动后的首次成功也会补写一次，覆盖热重启前留下的失败。受限沙箱里的 CLI 本来就写不进 `.git`，它们的失败是预期内的，不上报。

**手工 Git 操作进行中让路**（p-siai）：用户在 `~/.pins` 里手工 merge 解冲突到一半时，定时 reconcile 的 `add -u` 会把带 `<<<<<<<` 的冲突文件当成已解决暂存，commit 再把 merge 连同冲突标记一起提交并 push 出去。现在三个入口（Board 定时、CLI 收尾、`_serve` 退出）共用的 `git_reconcile` 在同步锁内、读 status 之前先判定：

- `.git` 下存在 `MERGE_HEAD`、`rebase-merge/`、`rebase-apply/`、`CHERRY_PICK_HEAD`、`REVERT_HEAD`，或 `git ls-files --unmerged` 非空时，本轮整轮跳过（不 add、不 commit、不 push），失败原因记 `step=in-progress err=<merge|rebase|cherry-pick|revert|unmerged> in progress, sync paused`。
- 没有进行中状态但已暂存的 `tasks/` 文件同时含行首 `<<<<<<< ` 与 `>>>>>>> ` 时拒绝 commit，记 `step=conflict-markers err=<路径…>`。只查 `tasks/`：chats 是 JSONL，assets 里的冲突分析文档可以合法引用标记。

两者都复用上面的上报：daemon 只在原因变化时写一次 `git-sync-fail`，状态恢复后写 `git-sync-ok`，下一轮照常提交。不新增持久状态。

commit 失败时 working tree/index 仍保持脏状态；进程崩溃、强杀或断电来不及执行 `_serve` 收尾时，磁盘 diff 同样保留，下一次入口直接恢复。正常 Board 与写入型 CLI 使用下，分别最多约每 20 秒和每 60 秒产生一个 commit；人工直接编辑也会被 working tree diff 覆盖，失败 push 则由 ahead 状态驱动后续重试。

## Git 与任务工作区

Pins 可以为任务创建独立 Git worktree，并在用户确认完成后合并回主目录。任务文件保存 worktree、分支和仓库关联，但命名和清理由确定性规则控制。详见 [Pins 技术方案：任务 Worktree](technical-worktree.md)。

## 本地看板与 Agent

- `pins ui` 启动只绑定 `127.0.0.1` 的 HTTP 服务，在浏览器中展示和编辑同一批任务文件。
- 看板服务跟随浏览器 tab 生命周期，不是系统常驻服务。
- 任务拖入 doing 时，看板可以在本机终端唤起 Claude Code CLI、Codex CLI 或 trae-cli，并让它在任务 worktree 中开工。

详见 [看板与本地服务](technical-board.md)、[Agent 任务执行](technical-agent-execution.md) 和 [AI 会话标题](technical-session-title.md)。

## 安全原则

- 任务和资产的物理删除都有显式用户意图或软删除缓冲。
- Git 合并只在主目录和任务 worktree 都干净时执行，冲突后立即回滚。
- 看板只绑定本机，不对外网暴露。
- 自动唤起的 Agent 按工具使用独立安全策略，不将某个工具的权限模型套用到另一个工具。
