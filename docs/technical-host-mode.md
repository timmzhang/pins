# Pins 技术方案：Host 工作区

> 创建于 2026-08-02 16:58，最后更新于 2026-09-09 14:55。

## 方案摘要

Pins 支持独立 Worktree、Git Host 和非 Git Host 三种任务工作区。Host 指用户选择的原始目录：它既可以是 Git 主仓，也可以是尚未初始化 Git 的普通目录。

工作区形态不新增枚举字段，而是由任务已有的 `worktree` 和 `branch` 实时推导：`pins start` 根据目标目录是否属于 Git 仓库选择启动路径，`pins done` 根据任务是否有独立分支选择交付路径。看板不增加模式选择组件。

## 工作区形态

| 形态 | `worktree` | `branch` | 进入方式 |
|---|---|---|---|
| 独立 Worktree | `<repo>_<id>` | `<repo>_<id>` | Git 仓库默认使用 `pins start --auto-worktree` |
| Git Host | Git 主仓目录 | 空 | Git 仓库显式使用 `pins start --host` |
| 非 Git Host | 用户选择的普通目录 | 空 | `--auto-worktree` 检测到非 Git 目录后自动使用 Host |

形态始终由字段组合推导。非 Git Host 初始化 Git 后自然变成 Git Host，不需要迁移任务状态。

## 启动路径

`pins start <id> --auto-worktree --repo <path>` 在目标目录执行 `git rev-parse --git-common-dir`：

```mermaid
flowchart LR
    Start["pins start --auto-worktree --repo &lt;path&gt;"] --> Probe{"git rev-parse --git-common-dir<br/>目标目录属于 Git 仓库？"}
    Probe -->|是| WT["独立 Worktree：创建或复用 &lt;repo&gt;_&lt;id&gt;<br/>目录与同名分支"]
    Probe -->|否| Host["非 Git Host：直接使用该目录<br/>branch 留空"]
    Explicit["pins start --host"] --> GitHost["Git Host：使用 Git 主仓目录<br/>branch 留空"]
```

独立 Worktree 继续执行完整的目录与分支创建、`git worktree lock`、预览软链、Codex 信任和孤儿清理流程。完整契约见 [Pins 技术方案：任务 Worktree](technical-worktree.md)。

Host 工作区不创建目录或分支，不增加 worktree lock，不创建任务预览软链，也不进入孤儿 Worktree 扫描。Git 仓库需要直接在主仓开发时显式传入 `--host`；Worktree 创建失败不能静默降级为 Host。

不带 `--auto-worktree` 或 `--host` 时，`pins start` 只记录显式传入的工作区信息，不主动创建 Git 资源。

### 未分配工作区

任务没有 repo 或 worktree 时，继续通过详情页的“选择工作区并启动”选择目录。目录浏览器允许选择 Git 仓库和普通目录；选择完成后由启动逻辑决定使用独立 Worktree 还是非 Git Host。

### 目录删除边界

`branch` 为空表示 `worktree` 指向用户自己的 Host 目录。Pins 在任何情况下都不删除该目录，也不对它执行仓库资源清理 Hook 或 `git worktree remove`。

## 非 Git Host 的版本管理询问

### 触发条件

以下条件同时成立时，AI 在会话中询问是否初始化 Git；每个任务最多询问一次：

1. 本任务尚未询问过。
2. Host 工作区不是 Git 仓库。
3. 当前轮次产生了文件写入。

```mermaid
flowchart LR
    Begin["开始任务"] --> Turn{"本轮是否产生文件写入？"}
    Turn -->|否：讨论或只读轮次| Silent["不询问"]
    Silent --> Turn
    Turn -->|是：首次产生文件改动| Ask{"询问是否初始化 Git<br/>每个任务最多一次"}
    Ask -->|初始化 Git| GitHost["进入 Git Host"]
    Ask -->|不使用版本管理| Never["本任务不再询问"]
```

询问发生在第一次文件写入之后，而不是任务刚启动时。这样既能在产生代码后尽早获得 diff、回滚和分步提交能力，也不会打断只读分析或方案讨论。

### 身份选择

交互提供三个选择：

1. 使用全局默认身份初始化。
2. 选择其他身份初始化。
3. 本任务不使用版本管理。

其他身份来自看板已知仓库的 `git config user.name` 和 `user.email`，按身份去重；全局默认身份置顶。选择非默认身份时只写当前仓库的 `.git/config`，不修改全局 Git 配置。

会话在首次写文件后先执行 `pins git-init <id> --prompt`：该命令在任务元数据写入 `git_init_prompted_at`，再输出上述选项。重复调用只返回“已询问过”，因此跨会话也不会重复打扰。用户拒绝时执行 `pins git-init <id> --decline`，并记录 `git_init_declined_at`。

### 初始化内容

初始化后直接提交当前批次的实际改动，不创建空提交：

```text
git init
git config user.name <name>      # 仅非默认身份
git config user.email <email>    # 仅非默认身份
git add -A
git commit -m "<本轮改动摘要> (<task-id>)"
```

Pins 不自动生成 `.gitignore`，不创建远程，也不主动 push。完成初始化后，后续提交和任务收尾按 Git Host 处理。

### Codex 沙箱委托

统一使用 `pins git-init <id> [--name <name> --email <email>]` 执行初始化：

- 当前会话具备所需文件权限时，在 Host 目录就地执行。
- 当前会话受沙箱限制时，通过本地看板服务的宿主进程执行，并把结果返回会话。

宿主委托使用 8787 主看板的 `POST /api/host-git-init`；Git Host 在 `pins done` 时的 commit/push 使用 `POST /api/host-delivery`。两个端点都会检查承接 daemon 本身不在阻断型 Codex 沙箱中；不具备宿主权限时明确失败，不在会话内偷偷降级。

Git Host 的完成提交和 push 使用相同的宿主委托边界。独立 Worktree 的 Git 元数据位于主仓 `.git/worktrees/`，继续沿用原有交付流程。

## 完成与交付

`pins done` 按 `branch` 和工作区 Git 状态选择交付路径：

| 步骤 | 独立 Worktree | Git Host | 非 Git Host |
|---|---|---|---|
| 检查任务工作区干净 | 必须 | 不单独检查 | 不适用 |
| 检查主仓干净 | 必须 | 不适用 | 不适用 |
| commit | 必要时兜底 | 有改动则必须 | 不执行 |
| merge 回主仓 | 必须 | 不执行 | 不执行 |
| push 已配置的 `origin` | 必须 | 必须 | 不执行 |
| 清理目录与分支 | 可以安全延迟 | 不执行 | 不执行 |
| 失败是否阻止进入 done | 是 | commit 或 push 失败时阻止 | 否 |

Git Host 没有分支合并，因此不使用为 merge 安全设置的“工作区必须干净”前置门禁；Pins 把当前改动作为本任务提交。非 Git Host 没有 Git 交付步骤，可以直接完成任务。

Git Host 和非 Git Host 在完成时重新探测 `remote.origin.url` 并回写 `repo_url`，从而识别任务过程中新增的远程仓库。

交付事件继续遵守 [任务 Worktree 的交付事件排版](technical-worktree.md#交付事件的正文排版)：首行只写结论，其余事实使用带小标题的独立行。

```text
✓ 交付完成：分支 pins_p-abcd 已合并回主目录 ~/.agents/skills/pins
✓ 交付完成：~/.agents/skills/pins 已提交 3 个文件
✓ 已完成：~/Projects/example 是非 Git 目录，无代码交付步骤
```

## Host 工作区的固有边界

Host 模式明确接受以下限制，不额外模拟 Worktree 能力：

- **没有并发隔离**：多个任务可以同时使用同一 Host 目录，Pins 不额外加锁。
- **子任务共享目录**：子任务继承父任务的 Host 工作区，不能依靠独立目录并行开发。
- **没有任务预览入口**：任务专属预览软链只属于独立 Worktree；Host 直接使用主入口。
- **Codex 信任长期保留**：Host 是用户的真实项目目录，不按临时任务目录回收信任配置。

## 安全不变式

- Git 仓库默认使用独立 Worktree；只有显式 `--host` 才直接使用主仓。
- 非 Git 目录自动使用 Host，不把“不是 Git 仓库”当作 Worktree 创建失败。
- Worktree 创建失败不能自动降级到 Host。
- `branch` 为空的 Host 目录永不由 Pins 删除。
- Git Host 的 commit 或必要 push 失败时，任务不能进入 done。
- 非 Git Host 不伪造 Git 交付结果，完成事件明确说明没有 Git 交付步骤。
