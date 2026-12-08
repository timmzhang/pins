# Pins 技术方案：任务 Worktree

> 创建于 2026-07-09 17:15，最后更新于 2026-08-03 15:00。

## 方案摘要

Pins 为需要隔离的任务创建独立 Git worktree 和本地分支，用确定性命名实现创建、复用、重建、合并和清理。任务分支不单独 push；任务完成时先合并回主目录，再清理临时工作区。

`branch` 为空的任务不属于本文的独立 Worktree 资源，而是用户自有的 Host 目录：不加 lock、不建预览软链、不运行清理 Hook、不进入 deferred/orphan sweep，任何时候都不删除。Host 的启动、Git 初始化与交付契约见 [Pins 技术方案：Host 工作区](technical-host-mode.md)。

## 确定性命名

给定主 worktree 根目录 `main_root` 和任务 id：

```text
name          = basename(main_root) + "_" + task_id
worktree_path = dirname(main_root) + "/" + name
branch        = name
```

例如主目录 `~/.agents/skills/pins`、任务 `p-abcd`，对应路径和分支都为 `pins_p-abcd`。

主目录通过 `git rev-parse --git-common-dir` 判定，因此无论命令从主目录还是任意 linked worktree 调用，都能得到同一个命名结果。

## 创建、复用与重建

`pins start <id> --auto-worktree --repo <path>` 按以下顺序处理：

1. 任务卡已经记录仓库时，先把卡片路径和本次目标路径归一到各自的主 worktree 根；两者不同则在写入任务状态、会话或工作区之前拒绝，并展示两边仓库供用户修正。主目录、子目录和 linked worktree 属于同一仓库，不会误拦。
2. worktree 已注册且目录存在：直接复用。
3. Git 仍有注册记录但目录不存在：先 prune 无效记录。
4. 任务分支存在但没有关联 worktree：用现有分支重建目录。
5. 分支也不存在：从当前主目录 HEAD 创建同名分支和 worktree。

成功后将 worktree 和 branch 写回任务。重复调用是幂等的。

### 开发环境复用

Worktree 首次创建和后续复用时，Pins 都会幂等地补齐两类不进 Git 的本地环境：

1. 主 worktree 存在 `.claude/settings.local.json`，任务 worktree 不存在时，
   复制到对应位置。任务目录已有设置时不覆盖。
2. 通过 `git ls-files` 查找仓库任意层级已跟踪的 `package.json`。对每个包目录，
   主 worktree 已有 `node_modules` 时，在任务 worktree 的对应位置建立指向
   主 worktree 的软链接。因此仓库根没有 `package.json`、前端在 `frontend/`
   子目录的 monorepo 也能命中，不会为每个任务重复复制整份依赖。

软链接只复用主 worktree **已经安装**的依赖，Pins 不会在创建 worktree
时擅自执行 `npm install` 或修改主目录。任务 worktree 已有实体
`node_modules` 时视为该任务明确选择独立依赖，一律保留；已有软链接若
指向其它任务 worktree，则改指主 worktree，避免上游任务清理后悬空。

共享 `node_modules` 意味着多个 worktree 使用同一份本地依赖。如果某任务要
修改 `package.json` / lockfile 或执行会改写 `node_modules` 的安装命令，应先
删除该软链接，再在任务 worktree 安装独立依赖，避免影响主目录和并行任务。

#### 软链接必须顺手补 exclude

`.gitignore` 里带尾斜杠的 `node_modules/` **只匹配目录**，而 git 眼里软链接是
文件，规则命不中。所以在这类仓库里，Pins 自建的共享依赖软链恒被报成 untracked：

```
?? cli/node_modules
?? cli/runtime/windows/sidecar/node_modules
```

后果有两层：`_sweep_one_task_worktree` 的 dirty 闸门永远不通过，worktree 在
任务 done/archived 后无限期滞留；`git add -A` 还会把软链接暂存成 mode 120000，
把一条**绝对路径**软链提交进共享仓库。用户手工 `npm install` 出来的实体目录不受
影响——只有 Pins 建的任务 worktree 会踩。

因此 `_prepare_task_worktree` 建完软链后调用 `_exclude_task_worktree_symlinks`：
先用 `git check-ignore --stdin` 判断这些路径是否已被忽略，只对**尚未被忽略**的
路径，往仓库级 `$GIT_COMMON_DIR/info/exclude` 追加一条锚定到仓库根的 pattern
（如 `/cli/node_modules`），带一行 `PINS_EXCLUDE_MARKER` 注释标明来源。写入幂等，
路径里的通配字符由 `_gitignore_escape` 逐个转义，保证 pattern 只命中这一条路径。

落点为什么是仓库级而不是 worktree 局部：

| 候选 | 实测结论 |
|---|---|
| `$GIT_DIR/info/exclude`（`.git/worktrees/<name>/info/exclude`） | **git 根本不读**（git 2.50.1 实测），linked worktree 的 exclude 只认 common dir |
| `git config --worktree core.excludesFile` | 有效且真正 worktree 局部，但要开 `extensions.worktreeConfig`（仓库级扩展标志，有 `core.bare` / `core.worktree` 迁移注意事项），且会顶掉用户的全局 excludes 文件 |
| `$GIT_COMMON_DIR/info/exclude` | 有效；不随 clone/push 外传，对主 worktree 无副作用（那里 `node_modules` 是实体目录，本来就被 `.gitignore` 命中），对同仓其它任务 worktree 同样正确 |

`.gitignore` 写法正确（无尾斜杠）的仓库因为 `check-ignore` 已经命中，一行都不会被
写入。整个流程 best effort：任何一步失败都直接返回，不影响已经建好的 worktree。

这条修复只在 worktree **创建/复用**时生效。修复之前就已经存在、且属于不会再被
`pins start` 的任务的残留 worktree，要等同仓库下一次有任务 start 写入 exclude 后才
被追认为干净（exclude 是仓库级的，一次写入对该仓库所有 worktree 生效）。

确保存在后，Pins 一律对该任务 worktree 执行 `git worktree lock`（幂等，已锁再锁只是
无害的非零返回），lock reason 写明正确的删除方式。目的：`CODEX_FULL_ACCESS_REPOS`
白名单里的仓库（含 pins 自身）用 `danger-full-access` 运行，无 OS 级沙箱刹车，会话里
随手一句 `git worktree remove <任务worktree>` 会秒删活会话脚下的目录，让仍在运行的
codex 会话 cwd 悬空、重载 config/skills 时报 `No such file or directory`（现象见 p-0kju）。
上锁后裸 `git worktree remove` 会被 Git 直接拒绝——连单个 `--force` 都不够，必须
`remove -f -f` 或先 `git worktree unlock`——把「静默秒删」变成「明确报错并提示改走
`pins done` / 先关会话」。这是减速带而非硬锁：`remove -f -f`、先 unlock、`rm -rf` 仍可
绕过，full-access 下没有能真正兜底的护栏。Pins 自己的清理会在删除前先 unlock，不受影响
（见「清理与会话安全」）。

## 完成与合并

用户明确结束任务时，`pins done` 对独立 worktree 执行以下流程：

1. 确认任务 worktree 无未提交改动。
2. 确认仓库主目录无未提交改动。
3. 在主目录执行 `git merge --no-edit <task-branch>`。
4. 合并失败或冲突时先读取尚未合并的 index，输出冲突双方、冲突类型与完整文件列表，
   再执行 `git merge --abort` 让主目录回到合并前状态。建议分两条命令给出：第一条是
   **只读查看**——在主目录执行 `git merge-tree --write-tree HEAD <任务分支>` 取回冲突树 oid，
   再对每个冲突文件 `git show <tree>:<path>` 打印带冲突标记的合并结果，只往对象库写临时对象，
   不碰任何工作区和索引，所以“只想看一眼”不会把任务 worktree 留在冲突态、反过来卡住下一次
   `pins done` 的干净检查；第二条是**动手解决**——在任务 worktree 合入最新主分支，用 `;` 与带
   冲突文件 pathspec 的 `git diff --cc` 合并成一条可直接复制执行的复合命令，重现冲突现场。
   用户查看后再解决冲突、测试提交并重试 `pins done`。Pins 不静默代替用户选择
   冲突内容。这一步产出的冲突双方、文件清单和两条命令是确定性证据，AI 必须按 `SKILL.md`
   §0.6.1 完整转达给用户，不得概括成一句摘要。
5. 合并成功后，如果主目录仍有变更则执行兜底 commit。
6. 仓库配置了 `origin` 时 push 当前主分支；无远程表示没有远程交付项。
7. 上述交付步骤全部成功后，才把任务状态写为 `done`。

任意工作区不干净时都不自动合并，Pins 不会为了推进流程自动决定未提交内容应该如何提交。
分支不匹配、合并冲突、兜底提交失败或 push 失败也都会拒绝状态转换：任务保持原状态，
不写 `done_at`，不向父任务发送完成通知。看板拖拽和 CLI 使用同一条门禁。

push 失败发生在本地 merge 之后时，不回滚已经安全完成的本地合并；任务仍不进入 done，
并保留 worktree/分支。修复远程问题后重试，merge 会是 up-to-date，再次 push 成功后完成状态转换。

### 交付事件的正文排版

一次 `pins done` 会同时产生「合并、推送、清理、主仓已前进需复核」多条事实。这些事实
落进任务进度日志的 `pins: delivery` 条目时使用结构化多行，而不是用 `；` 串成一整行：

```
- 2026-07-30 08:32:06 pins: delivery · ✓ 交付完成：分支 <branch> 已合并回主目录 <main>
**推送**：✓ 已 push 到 origin/<branch>
**清理**：worktree 仍有会话驻留，暂不清理，之后的 pins 调用会在其空闲后自动收尾
**复核提醒**：⚠ 主仓在此任务分叉后已前进 3 个提交，合并前建议重新 review：…
```

约定：

- 首行只放一句话结论（`✓ 交付完成` / `⚠ 交付未完成` + 主要事实），扫一眼就知道成败。
- 次要事实各占一行，`**小标题**：` 起头，标签取自固定集合：`推送` / `阻塞` / `清理` /
  `手动处理` / `下一步` / `复核提醒`；为空的段落直接不输出。
- 续行不能以 `- <时间戳> ` 开头，否则会被解析成另一条事件——进度日志按行分组时，只有
  「`- ` + 时间戳」才算新事件的首行（`board_html.py` 的 `timeline()`、`pins.py` 的
  `_PROGRESS_HEAD_RE` / `last_note_summary()` 共用该判定）；不带时间戳的裸 `- ` 行和空行
  都会正常归并进同一条。
- 进度日志正文与描述/补充共用块级 Markdown（`mdBlock`）：`**小标题**` 加粗，`- ` / `1.`
  列表、`##` 标题、代码围栏都会正常渲染。交付事件固定用小标题而不是列表，因为它是
  「标签 + 一句话」的结构，小标题比项目符号更紧凑。
- 只有一句话的短失败提示（worktree 不存在、工作区不干净等）保持单行，不强行拆段。
- 看板 toast 这类只能显示一行的出口用 `flatten_progress_detail()` 压回单行。

历史上这些事实是单行 `；` 串起来的，长到读不动（历史案例 p-de6n）；
`_migrate-progress-events` 会把存量 delivery 条目按同一套规则重排，只动排版、不改事实，
遇到认不出的分句则整条保留原样。

## 清理与会话安全

合并成功后，Pins 尝试：

1. 停止任务专属预览 daemon。
2. 再次复核没有其它会话或进程驻留。
3. 如果仓库提供资源清理 hook，执行 hook。
4. 先 `git worktree unlock`（解除创建时加的保护锁，best effort，未上锁时忽略），再
   `git worktree move` 到同级隐藏路径 `.<原目录名>.pins-removing-<pid>`，最后在该隐藏
   路径上执行 `git worktree remove`。unlock 只发生在上面无人驻留/干净/已合入等守卫
   全部通过之后。
5. 精确删除 `~/.codex/config.toml` 中该 worktree 的信任条目；若本次清理由 Codex
   workspace-write 沙箱内的 CLI 触发而无权改写配置，则在下一次 Codex 唤起的
   沙箱外前置阶段、加载 Skill 之前补扫所有已删除任务 worktree 的残留条目。
6. 删除任务预览命令软链。
7. 用 `git branch -d` 安全删除已合并的任务分支。
8. 向全部仍在监听的 Pins 托管 Codex app-server 发送
   `skills/list(cwds=[对应任务工作区], forceReload=true)`，让长驻进程从磁盘重建
   Skill 缓存；单条刷新失败只记日志，不反转已经完成的 Git 收尾。

### 隐藏删除与 Skill 缓存失效

`~/.agents/skills/` 这类目录同时是 AI 工具的 Skill 扫描根，而任务 worktree 按确定性命名
建在主仓同级，每个都带一份仓库根的 `SKILL.md`，于是被扫描器当成 Skill 候选。递归删除一个
worktree 要几百毫秒（pins 仓库 4200 个文件实测约 780ms，而改名只要 0.4ms），这段时间目录
一直以可扫描的名字暴露着：扫描器只要在其中完成
「readdir 已列出目录 → 打开 `SKILL.md`」，就会报
`failed to read file: No such file or directory`。

因此清理分两层。删除前先 `git worktree move` 到同级的 `.` 前缀隐藏路径（一次 rename
系统调用，Git 注册元数据同步跟着走，后续 remove 的干净度检查与错误信息全部照旧），再在
隐藏路径上递归删除；这把当场扫描竞态的暴露窗口从「删除耗时」缩短到「检查与打开之间」。

目录真正删除后，再通过每个 Pins 托管控制器的 Unix socket 调用 Codex app-server 官方
`skills/list` 接口并设置 `forceReload=true`。app-server 会按 cwd 复用 Skill 列表缓存，目录
消失本身不会让所有长驻实例自动失效；主动重载才会把已经删除的 `SKILL.md` 路径从这些实例
的缓存中移除。Pins 只使用任务卡片中仍存在的 worktree 作为 `cwds`，并刷新所有当前能发现
的托管 socket，而不把已删除目录再次传给 app-server。接口语义见
[Codex app-server 文档](https://learn.chatgpt.com/docs/app-server)。

这两层一起覆盖 Pins 能控制的删除竞态与长驻缓存。手工启动或 Desktop 内部、没有 Pins
控制器 socket 的 app-server 不在可发现边界内；刷新失败也不能让已经成功的 worktree 删除
变成失败。

上面两层只是让「已删除的 worktree 尽快从扫描结果里消失」，**活跃**任务 worktree 各贡献一条
同名 Skill 的重复问题，只能靠仓库实体本身不落在扫描根里来解决。pins 仓库因此迁到
`~/workspace/pins`，`~/.agents/skills/pins` 只保留一条软链（p-fdhn）。软链保留后
存在一个复发口子：`_main_worktree_root()` 只做 `abspath`，传入软链路径时会把软链前缀原样带
出来，dest 于是又落回扫描根。`_ensure_task_worktree()` 因此对 `main_root` 取一次
`os.path.realpath()`，保证 worktree 永远落在主仓实体的同级目录。

任一步失败都退回「原样保留、下次重试」：`move` 失败就按老路径直接删；`remove` 失败就把
目录 `move` 回原路径后再返回失败。只有连移回都失败时，才会在同级留下一个隐藏的
`.<原目录名>.pins-removing-<pid>`，此时返回的错误信息里直接给出该路径。

历史教训：同一现象在 历史案例 p-3z91 被归因到
`~/.codex/config.toml` 中的 trusted project 记录，但信任表不参与 Skill 扫描；清理信任条目
本身仍有价值（不让配置堆积死条目），却不能让 app-server 的 Skill 缓存失效。p-ekuc 的受控
实验进一步区分了两个阶段：删除瞬间可能撞上文件竞态，删除完成后仍重复告警则来自长驻
app-server 复用旧缓存；`skills/list(forceReload=true)` 会立即移除旧路径。

### 仓库资源清理 Hook

仓库可在主 worktree 中提供以下可执行文件：

```text
.pins/hooks/worktree-cleanup
```

Pins 只认这一个固定入口。执行前会取 `realpath`，要求最终文件仍位于主 worktree
内部、是普通文件且可执行；因此不能用软链把 hook 指到仓库外。hook 以
`[绝对 hook 路径]` 的 argv 直接执行，禁止 `shell=True`，工作目录是主 worktree，
超时固定为 30 秒，并注入：

```text
PINS_TASK_ID=<p-xxxx>
PINS_WORKTREE=<即将删除的任务 worktree 绝对路径>
PINS_CLEANUP_REASON=<delivery|deferred|orphan|discard>
```

- `delivery`：显式 `pins done` 交付完成后，当场尝试删除。
- `deferred`：交付时仍有会话驻留，之后的 sweep 在空闲后重试；也用于已失去
  Git 注册、但仍通过严格内容复核的历史残留目录。
- `orphan`：任务卡片已被物理删除，孤儿 sweep 准备删除对应 worktree。

hook 必须幂等：可能因为上一次失败/超时，在之后任意一次 deferred/orphan sweep
再次执行。返回 0 才继续删除 worktree；非 0、启动失败、超时、不可执行或路径校验
失败都会停止本轮资源回收，保留 worktree 和任务分支。任务仍存在时，失败原因写入
任务的 `maintenance` 进度日志；孤儿任务已无正文可写，则写入全局 `ui.log` 的
`worktree-maintenance` 事件。`pins done` 的 merge/push 已完成时，hook 失败只延迟
资源回收，不把已交付任务退回 `doing`。

任务预览 daemon 由 Pins 自己管理，不交给仓库 hook：调用方先按“忽略预览 daemon”
的规则确认没有真实会话驻留，最终清理入口再停止预览 daemon、第二次复核无人驻留，
之后才执行仓库 hook。hook 成功后才执行 `git worktree remove` 或残留目录删除。
delivery、deferred、orphan、discard 四条最终删除路径都复用这个入口；没有 hook 的仓库直接
沿用原清理流程。

如果仍有 AI 或其它进程以该 worktree 为 cwd，立即删除会使存活会话变成悬空目录。因此清理会延迟，之后的 Pins CLI 调用在确认以下条件后补做。普通 CLI 命令继续同步兜底；`pins ui` 及任务预览命令先完成 daemon 启动和浏览器打开，再启动独立后台进程补扫，避免大型 worktree 的目录删除阻塞当前页面启动：

- 没有进程驻留。
- worktree 干净。
- 当前分支仍是任务分支。
- 分支已完全合并进主目录。

这些条件保证清理只删除已安全落地的临时资源。Codex 信任补扫还会同时要求路径符合
`<repo>_p-xxxx`、目标目录已不存在且同级主仓库仍存在，避免触碰普通 project 配置。

Codex workspace-write 沙箱可能允许 Git 修改主仓 `.git/worktrees/<name>`，却不允许删除
当前白名单外的 sibling worktree 目录。直接在这种环境补扫会形成“Git 注册已解除、完整目录
仍残留”的半清理状态。因此沙箱内 CLI 不再直接执行全局补扫，而是通过 8787 主看板把请求
交给普通终端宿主进程；主看板不存在时只延后，不冒险修改 Git 元数据。历史半清理目录仍可
自愈：必须是任务记录中的 done/archived 确定性路径、`.git` 精确指向已经消失的对应注册目录、
任务分支已合入主分支，并用任务分支构造临时 index 验证残留目录无 tracked 改动和 untracked
文件，全部满足后才递归删除目录并安全删除分支。

UI 后台补扫按 `PINS_DIR` 使用非阻塞文件锁去重：同一份任务数据已有 worker 时，新启动
只记录 `ui-sweep-skip reason=worker-running`，不会堆积重复扫描进程。真实 UI 的生命周期
日志依次记录 `ui-command-end`、`ui-sweep-spawn`、`ui-sweep-worker-start/end` 和
`sweep-worktrees-async` 分段耗时。只有真实 `~/.pins` 才能从 `pins.py` 所在主仓及预览软链
扩展全局孤儿扫描；`--isolate` 或任何非默认 `PINS_DIR` 即使直接调用内部 sweep，也只处理
其任务数据明确记录的延迟收尾，不扫真实全局 worktree。这防止全量单测的临时任务
集合把正在运行的 worktree 误判为孤儿（p-0kx2）。

## 归档前置检查

`archived` 是终态，归档后 worktree 只剩「延迟清理」一条出路，而清理侧的两道闸门
（未提交改动、分支未合入主仓）会让脏 worktree 永久滞留且用户无感——p-cq5w 正是
done 之后 resume/switch 重建了 worktree、又留下未提交改动，7 天后被自动归档静默放行。
因此归档前统一跑一次只读检查 `_task_worktree_archive_precheck(tid, meta)`：

- **零成本跳过顺序**与 `_sweep_one_task_worktree` 一致：`worktree`/`branch` 都存在 →
  目录名以 `_<任务id>` 结尾 → 目录仍在磁盘上，全部通过才起 git 子进程。Host、老式
  「worktree=主仓目录」的任务和已清理的目录一个 git 都不 fork（p-26sp）。
- 判据只有两条：`git status --porcelain` 非空（记录条数）、`merge-base --is-ancestor`
  失败（分支未合入）。任一命中即返回 `{worktree, branch, dirty, dirty_count, unmerged,
  reason}`；不查会话驻留（lsof 太贵，真要删目录时 `_discard_task_worktree` 自己复核）。
- `_archive_blocked_worktrees(tid, meta)` 把任务本身和将被级联归档的子任务一起检查。

三条归档路径按同一结果分流：

| 入口 | 命中后的行为 |
|---|---|
| 看板 `/api/move {status:"archived"}` | `_board_set_status_locked` 返回 `ok=false` + `{"msg", "archive_check"}`，前端弹确认框；确认后带 `confirm_dirty:true` 重放，任务进度日志追加 `pins: maintenance · 用户确认在 worktree 仍有未落地工作时归档：…`。勾选「同时删除 worktree」再带 `discard_worktree:true`，归档落盘后由 `_board_status_followups` 对每个被拦条目走 `_discard_task_worktree` 强删（含本地分支）；删除失败不反转归档，回 `⚠ 已归档，但 worktree 未删除：…`。 |
| CLI `pins archive <id>` | 直接报错并给出 `pins archive <id> --force`；`--force` 归档并保留目录，同样写入确认事件。 |
| 自动归档 `_auto_archive_completed_tasks` | 无人在场确认，终止本次归档：任务保持 `done`，写 `archive_state: blocked` + `archive_error: <单行原因>`，追加一条 `自动归档终止` 进度日志，`ui.log` 记 `auto-archive-blocked`。卡片据此显示可点击的「归档失败」。 |

`archive_state` / `archive_error` 是可丢弃的派生状态：每日门控让被拦的卡次日重扫，原因
没变就不重复写盘、不重复追加进度日志；用户清干净 worktree 后下一次扫描正常归档并清掉
两个字段；任务任何一次状态变化（看板改状态、`pins backlog`、归档成功）也都会清掉。

清理侧 `_sweep_one_task_worktree` 的两道闸门判定不变，只各补一条 `ui.log`
`worktree-sweep-skip task=<id> reason=dirty|unmerged`，事后能查到谁被卡在哪一关。

## 清理受阻：占用进程、卡片标记与其它仓库遗留（p-jm9x）

**背景**：示例日历（iOS 工程）的 6 张 done 卡全部残留 worktree。会话退出时 `_agent-run`
确实做了定向清理，但 Agent 会话里跑过的 Xcode 工具链（`DTServiceHub`、`xcodebuild`、
`simctl`）以 worktree 为 cwd 存活、被 launchd 收养，`_worktree_in_use()` 判定仍被占用后
**静默返回**：卡片、诊断面板都没有任何事实可展示；补扫又只在 `pins ui` 启动时派发，8787
常驻几天就一次也不扫。另有任务改绑仓库后，旧仓库里的 `<旧仓库>_<任务id>` worktree 既不是
任务记录的 worktree、任务文件又还在（孤儿扫描拒绝），两条入口都认领不到。

**占用进程分类**（`_worktree_holders` + `_classify_worktree_holders`）：`lsof -F pf +d` 取
占用者，`ps -o pid,uid,tty,comm` 补身份，分三类：

| 类别 | 判定 | 处理 |
|---|---|---|
| 会话 | 当前进程及祖先、有控制终端、或可执行名是 `claude`/`codex`/`traecli` 等 Agent 本体（Codex app-server 以 `start_new_session` 启动、没有终端） | 延迟清理并显示「worktree 待清理 · 会话占用」，不告警、不结束任何进程；无终端 Codex 另核验托管证据 |
| 可结束的后台残留 | 同一用户、无控制终端、不在 `.app/Contents/MacOS/` 下、以 worktree 为 cwd | 仅当**没有任何会话类占用者**时发 `SIGTERM`，宽限 3 秒后对仍存活的同一批进程补 `SIGKILL`（实测 Xcode 的 `DTServiceHub` 忽略 SIGTERM），`ui.log` 记 `worktree-holder-terminate` / `worktree-holder-kill` |
| 其它 | App 主进程、别的用户、只持有打开文件、`ps` 查不到身份 | 不动，列进卡片原因交给用户 |

「有会话就一个都不结束」是关键约束：会话还在时，同目录下 Claude 的后台 shell、正在编译的
`xcodebuild` 都是会话正在用的进程，同样表现为「无终端的后台进程」。

**结束后的状态**：沿用 `worktree_state` / `worktree_error`，不新增存储文件或缓存。
`done` / `archived` 卡片只在仍需清理或检查时，在仓库与时间行之间独立显示 worktree 状态，
不被新补充、归档失败遮盖；已清理及不适用不占卡片行。详情页「清理状态」保留所有状态及完整原因。

| 状态 | 卡片文案 | 诊断 |
|---|---|---|
| `cleaned` | 不显示（详情保留「worktree 已清理」） | 无 |
| `waiting` | worktree 待清理 · 会话占用（琥珀色 `#C89B3C`） | 正常等待，不计异常 |
| `blocked` | worktree 清理受阻 | 任务错误一条，含路径、进程或 Git 原因及处理办法 |
| `not_applicable` | 不显示（详情说明无需清理及目录保留） | Host / 未使用独立 worktree，目录不会自动删除 |
| `pending`（只读派生） | worktree 状态待确认 · 点击检查（琥珀色 `#C89B3C`） | 旧卡目录仍存在但还没补扫，不臆测占用与 Git 状态 |

补扫、控制器退出与 done 即时清理共用 `_sweep_one_task_worktree`。等待和受阻汇总各个目录，
受阻优先，但保留其它目录的等待详情。原因不变不写盘、不重复记日志，不修改卡片活动时间。
正常结束的目录已不存在时，列表以廉价文件系统事实派生已清理；Host 派生不适用，两者仅在详情展示。旧卡仍通过
启动 / 周期 / 显式补扫更新；重开后清除结束状态。等待、受阻、待检查均可点击安全重试。

**无终端 Codex**：进程名只能决定保护边界，不能证明它是正常活跃会话。另核对本任务仍监听的
控制器 socket、控制器落盘的 thread 与卡片 session 绑定、占用者进程祖先链是否包含该控制器。
三者匹配才作为正常等待；缺失或不匹配则显示身份无法确认、可能是切换工具后的残留，计入任务
错误并保留进程。PPID=1、无终端或缺控制器都不单独构成自动结束 Codex 的授权。
`lsof` 查询失败或无法复核进程身份也保留目录并提示恢复查询权限。

**错误收口**：身份核验、Git 查询/删除、残留目录与 hook 失败都写 `blocked`，不再静默返回。
诊断只读当前状态，同一事实的 `worktree-sweep-skip` 不重复显示；进度日志中的
`worktree 清理受阻` / `worktree 资源清理暂停` 是历史事实，不再重复充当当前告警。
清理成功后撤销当前错误，历史记录保留。诊断缓存随任务库切换失效，不能跨库复用恰好相同的 snapshot 代号。

**路径身份**（p-dteq）：注册判断、删除锁内的任务路径复核和主次 worktree 去重使用
`os.path.samefile`，按实际文件系统判断大小写和软链别名，不对路径统一转小写。
传给 Git `worktree move/remove` 的参数使用注册路径的原始拼写。已解除注册的
`.git` 指针仍须指向对应的确定性 Git 元数据目录；目标已消失时，只允许缺失尾部
逐级同名、已有祖先指向同一目录，不能把其它目录或任务分支认作当前任务。
身份、内容复核或删除失败会沿用上述受阻字段落卡，原因不变不重复记录；会话占用
继续保留目录，不结束会话，并在 `ui.log` 留下 `worktree-sweep-skip reason=session`。

**其它仓库遗留**：`_task_secondary_worktrees` 在任务记录的 worktree 所在目录里找同 id 后缀、
`.git` 为文件的兄弟目录（纯文件系统，不起 git）。它们走同一套闸门，检出分支必须以
`_<任务id>` 结尾，由 `_cleanup_task_worktree(mode="secondary")` 在锁内复核「任务仍
done/archived、目标不是当前记录的 worktree」后删除；仓库 hook 收到的原因仍是 `deferred`。
多仓库任务未合入的那一侧不会被删，而是在卡片标出「分支 … 尚未合进主仓」。

**补扫时机**：除 `pins ui` 启动、会话控制器退出、`pins gc worktrees` 外，看板 `board_data()`
在真实任务库上按 `PINS_PERIODIC_SWEEP`（默认 3600 秒，`0` 关闭）派发异步 worker；首次
请求只记时间（启动时已派发过），worker 的跨进程锁保证多个 daemon 到期也只扫一次。
`pins done` 后的即时清理也改用同一套占用处理：被非会话进程占用时直接在卡片标记。

## 孤儿 Worktree

任务文件被物理删除后，与之对应的 worktree 可能仍存在。Pins 会在已知仓库中发现符合 `<repo>_p-xxxx` 命名的孤儿 worktree，只在它无人驻留、干净且分支已合并时清理。未合并提交或未提交改动会让它被保留。

孤儿扫描得到的任务 id 集合只是快照，不能单独作为删除依据。任务 worktree 的创建、重建和删除共用一个按 Git 主仓库根隔离的跨进程文件锁（即使进程使用不同 `PINS_DIR` 也会互斥）；删除前必须在锁内重新读取对应任务文件：

- `orphan` 清理只允许任务文件实时不存在。
- `deferred` 清理只允许任务实时处于 `done` 或 `archived`，且记录的 worktree/branch 仍与候选一致。
- `delivery` 清理由显式 `pins done` 链路调用，任务此时可以仍是 `doing`，但记录的 worktree/branch 也必须一致。

锁同时覆盖 `git worktree add` 和 `git worktree remove`，因此“清理进程先判断为孤儿、启动进程随后刚创建同名 worktree”的交错顺序也不会误删新目录。历史故障 p-knay 中，p-giv5 的 worktree 已创建、终端 shell 已就绪，却在 Codex 子进程使用 `cwd` 前消失；旧逻辑只依赖提前收集的 `task_ids` 快照，缺少删除瞬间的任务状态校验和跨进程互斥。

Codex 的 `_codex-run` 控制器另有最后一道自愈：启动时以及真正 spawn Codex 前各检查一次 cwd；若目录被手动删除，或被系统中尚未退出的旧版 Pins 清理进程拿走，则按确定性命名原址重建、刷新任务绑定与信任配置，并记录 `worktree-recreate reason=codex-run-cwd-missing`。无法重建时才返回明确错误。

## 显式废除任务

`pins remove <id> --discard-worktree` 是高危废除 API 的预览入口。默认只读取任务与 Git
现场，输出 `PINS_CONFIRMATION_REQUIRED`、目标 worktree/本地分支以及未提交或未合并风险，
不做任何写入。AI surface 必须把这份影响放进第二次确认对话框；用户确认后才可调用同一命令
加 `--yes`。Skill 明确禁止 Agent 为跳过门禁自行添加 `--yes`。

执行链固定为：

```text
任务卡仍存在
    → 校验 worktree 路径、任务 id、当前分支与主仓身份
    → 若仍有 Agent/终端驻留：写 discard_state=pending 并锁定任务卡
    → Pins 托管控制器退出，先把自身 cwd 切出任务目录，再定向消费 pending
    → 再次校验任务范围、worktree 身份与无人驻留
    → 停止任务预览并执行 cleanup hook（reason=discard）
    → git worktree remove --force 丢弃未提交修改
    → git branch -D 删除本地任务分支
    → 清理预览软链、Codex trust 与 Skill cache
    → 最后删除任务卡和附件引用
```

默认 `pins remove` 不走这条路径，仍只删除任务记录，并让干净且已合并的孤儿 worktree
按保守规则清理。废除 API 不 merge、不 push、不删除远端分支；Host/主目录没有独立任务分支，
因此保持目录原样，只删除任务卡。路径/分支身份不一致时拒绝猜测。若 worktree 已删但
`git branch -D` 失败，任务卡继续保留；重试会从现存分支继续，不需要额外恢复状态或缓存。

`discard_state` 不是新的任务生命周期列，而是二次确认后的内部瞬态。pending 卡仍保留原
`status`，看板原列展示“待废除”徽标并进入只读态；允许查看详情、复制任务信息和
`pins remove <id> --cancel-discard`，不允许改状态、优先级、标题、正文、归属、子任务或再次
启动会话。控制器退出回调是主路径；看板后台 worktree sweep 是进程异常后的恢复路径。

废除会话标题与正常完成分开表示：

| 时机 | 终端标题 |
| --- | --- |
| 只预览、尚未确认 | 保持原有标题 |
| 已确认，当前回合输出结束 | `🗑️ 待清理 · 任务标题（p-id）` |
| 控制器退出，资源与任务卡实际删除成功 | `🗑️ 已废除 · 任务标题（p-id）` |
| 清理失败，任务卡保留 | `⚠️ 废除失败 · 任务标题（p-id）` |

待清理的 CLI 提示明确说明可以关闭窗口，关联会话退出后再执行清理。其它会话仍驻留属于
等待，不算失败。真正失败时在现有 pending 卡上保存 `discard_error`，`pins show` 可查看原因；
取消废除会同时清除此字段并恢复原生命周期标题，重试成功才删除任务卡。

Codex / TRAE CLI 复用现有 rollout 回合结束追尾器，Claude 复用 Stop hook。延迟回调携带
现有 `discard_id`，只接受同一任务、同一 session、同一次废除操作，取消后的旧回调不会覆盖
恢复后的标题。控制器的轮询命名不抢先写入待清理标题。Claude 废除路径不使用固定时间的
兜底：缺少 Stop hook 时保留原标题，退出时仍按清理结果更新。

三种托管控制器统一在 TUI 退出、切出任务目录并执行清理后写最终 OSC 标题。删除前只在
控制器内保存标题快照，不新增已删除任务的持久记录；不会因为卡片删除而把窗口标题退化为
任务 id。Claude 留下的 tab override 会在此时释放，避免遮住最终标题。

## 任务预览

每个任务 worktree 可以拥有一条 `~/.local/bin/<repo>_<task-id>` 软链，指向该 worktree 内的 `pins.py`。运行：

```text
<repo>_<task-id> ui
```

即可在合并前打开当前分支的看板预览。

- 预览端口根据任务 id 稳定派生，可与正式 8787 看板并存。
- 默认使用真实 `~/.pins` 数据；自动化测试必须显式传 `--isolate --no-open`。
- 合并清理 worktree 时，同步停止预览服务并删除软链。
- 预览 daemon 在启动时保存软链解析后的源码路径；若清理竞态导致源码先于 daemon
  消失，watchdog 会自行退出。它在退出前若刚好收到 Agent 启动请求，内部控制器也
  不再复用可能已删除的 `~/.local/bin/<repo>_<task-id>` 路径，而会回退到同级主
  worktree 的 `pins.py`，避免终端打开后因悬空软链立即退出。

## 安全不变式

- 不代替用户提交任务 worktree 中语义不明的改动。
- 不让主目录停留在冲突状态。
- 不删除带未提交改动或未合并提交的 worktree/分支。
- 不依据过期任务快照删除 worktree；创建/删除互斥，删除前实时校验任务存在性、状态和绑定。
- Codex 信任配置缺失、条目不存在或清理失败时，不阻塞 Git 收尾。
- 配置了 `origin` 时，push 失败不回滚本地合并，但必须阻止任务进入 done。
- `done` 只表示所有适用的代码交付步骤已完成；资源清理可因活跃会话安全延迟。
- 不对没有使用独立 worktree 的历史任务执行额外 Git 操作。
