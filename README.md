# Pins

## 1. 产品介绍

Pins 是 macOS 上统一管理多个 AI Agent CLI 开发任务的本地看板。无论任务在哪个终端、由哪个工具执行，都可以在一张任务卡里找到需求、方案、进度、已记录的对话和代码变更。如果你对当前 Agent CLI 的执行效果不满意，可以无缝切换到另一个工具，让新会话复用任务记录继续工作。

![展开全部五列的 Pins 看板，展示 Codex CLI、Claude Code 和已归档的任务卡](docs/img/readme/board.png)

Pins 管理从灵感到归档的工作流，开发仍在你自己的 Agent CLI 中进行。除了终端里的对话，你还可以从任务卡打开文档、查看图片、回看会话，对照代码 diff 和合并冲突。

下面用两轮 Agent CLI 对话演示一次交付。输入 `$pins start p-310b` 后，Agent 接手调整搜索结果数量的任务，并在开发结束时给出方案和 diff 供审阅。确认后输入「结束任务」，即可看到合并结果和任务状态。

<img src="docs/img/readme/agent-session.png" width="800" alt="Agent CLI 两轮对话示例，从启动任务、审阅文档和 diff 到确认完成">

### 支持的 AI 工具

<img src="docs/img/readme/agent-cli-badges.png" width="404" alt="Codex CLI、Claude Code CLI 和 TRAE CLI">

## 2. 核心功能介绍

### 工作流

一张任务卡贯穿五个阶段。先把想法记为灵感，决定推进时转为待办，开工后进入「进行中」，验收完成后归档。有明确需求时也可以直接创建待办。

![灵感、待办、进行中、完成和归档之间的流转，以及直接创建、重开和归档灵感的路径](docs/img/readme/lifecycle.png)

### 创建任务

#### 灵感

在「灵感」列写下想法，也可以直接粘贴图片。例如，贴一张搜索结果高亮的效果图，写明希望突出命中的词。保存后打开灵感卡，即可回看文字和原图。

| 粘贴效果图 | 查看灵感详情 |
| --- | --- |
| ![粘贴效果图](docs/img/readme/idea-create.png) | ![查看灵感详情](docs/img/readme/idea-detail.png) |

#### 待办

目标明确时，可以直接在「待办」列新建任务。已有灵感时，把卡片拖到「待办」，补上标题、方案或验收条件。打开待办卡可查看完整需求，也可以把较大的需求拆成子任务。

| 从灵感创建待办 | 查看待办详情 | 跟踪父子任务 |
| --- | --- | --- |
| ![从灵感创建待办](docs/img/readme/create.png) | ![查看待办详情](docs/img/readme/backlog.png) | ![跟踪父子任务](docs/img/readme/detail.png) |

### 开发任务

把卡片从「待办」拖到「进行中」即可启动任务。打开卡片看进度日志和会话记录，了解执行到了哪一步。在终端用 `pins doc` 阅读方案、用 `pins diff` 核对改动；发生合并冲突时，`pins conflict` 会给出冲突解决链接。点击下方缩略图可查看细节。

| 拖动卡片 | 进度日志 | 会话记录 |
| --- | --- | --- |
| ![拖动卡片](docs/img/readme/drag.png) | ![进度日志](docs/img/readme/progress.png) | ![会话记录](docs/img/readme/chat.png) |

| 终端入口 | 代码差异 | 合并冲突 |
| --- | --- | --- |
| ![终端入口](docs/img/readme/terminal.png) | ![代码差异](docs/img/readme/diff.png) | ![合并冲突](docs/img/readme/conflict.png) |

### 完成归档

验收通过后，运行 `pins done <任务 ID>`，或把卡片从「进行中」拖到「完成」。收尾后再拖到「归档」。展开归档列仍可打开任务，回看交付摘要、文档和会话。

<img src="docs/img/readme/archive.png" width="760" alt="看板中完成和归档两列的实际任务卡">

### 数据洞察

打开「洞察」，按时间范围和仓库查看任务趋势、耗时、工具使用情况和交互轮次。需要排查启动或执行失败时，可以从看板右上角打开「系统诊断」查看环境自检和错误记录。

<img src="docs/img/readme/insights.png" width="760" alt="洞察面板中的任务趋势、活跃日历和耗时统计">

## 3. 安装和运行

### 环境要求

![环境要求：macOS、Python 3.9+，推荐使用 Ghostty](docs/img/readme/environment.png)

Pins 需要 macOS 和 Python 3.9 或更新版本，推荐使用 Ghostty 终端。Pins 目前没有声明最低 macOS 版本。

### 安装

可以直接安装，也可以先克隆仓库，再从本地源码安装。

#### 方式 1：直接安装

在终端运行：

```sh
curl -fsSL https://raw.githubusercontent.com/timmzhang/pins/main/install.sh | sh
```

安装器会把完整 Git 仓库克隆到 `~/.local/share/pins`。你可以在该目录创建分支、修改代码。

#### 方式 2：手动安装

在希望存放源码的目录运行：

```sh
git clone https://github.com/timmzhang/pins.git
cd pins
sh install.sh
```

已经克隆过仓库的用户，在仓库根目录运行最后一行即可。安装后，`pins` 使用这份源码，请保留该目录。

### 运行

安装完成后打开一个新终端。

#### 使用 Pins UI 面板

```sh
pins ui
```

浏览器会打开看板。若只想在终端获取访问地址，可以运行 `pins ui --no-open`。

![终端运行 Pins UI 并显示本地面板地址](docs/img/readme/ui-cli.png)

#### 使用 Pins CLI

```sh
pins backlog "我的第一个任务"
pins list
```

第一行创建待办，第二行列出任务。运行 `pins help` 查看更多命令。

![从终端创建待办并列出任务](docs/img/readme/cli-example.png)

### 本地任务数据

默认情况下，Pins 把任务卡、附件、方案文档和已记录的 AI 对话保存在本机的 `~/.pins/`。设置环境变量 `PINS_DIR` 可以指定其他数据目录。

每张任务卡对应一个 Markdown 文件。文件开头记录任务 ID、状态和执行工具，正文保留需求描述与进度日志。

| 本地数据目录树 | 任务 Markdown 文件 |
| --- | --- |
| ![本地任务数据目录树](docs/img/readme/task-directories.png) | ![待办任务 Markdown 文件中的元数据、描述和进度日志](docs/img/readme/task-markdown.png) |

要为任务数据启用 Git 版本管理，运行：

```sh
pins git-init
```

Pins 会在数据目录初始化 Git 仓库，自动分批提交变更。需要跨设备同步时，可为这个数据仓库配置自己的私有 `origin`；配置后 Pins 会尝试同步任务数据，包括附件和对话。

### 卸载

退出正在使用 Pins 的会话与看板，在安装所用的源码目录运行：

```sh
sh uninstall.sh
```

直接安装的默认源码目录是 `~/.local/share/pins`；手动安装使用你自己的克隆目录。脚本清理本次安装的命令和工具接入，保留源码、任务、附件与对话。

### 常见问题

| 遇到的问题 | 怎么处理 |
|---|---|
| 终端提示 `pins: command not found` | 打开新终端再试。如果仍找不到，运行 `type -a pins` 核对入口，并检查 PATH 是否包含 `~/.local/bin`。 |
| 提示缺少模块或资源文件 | 确认保留了完整的源码目录。源码不完整时，重新克隆到新目录。 |
| Python 版本过低 | 运行 `python3 --version`；升级到 3.9 或更高版本后重新安装。 |
| 安装时提示已有其他来源或文件被修改 | 根据提示核对文件路径，先备份自己的修改，再决定保留哪个版本。 |
| Claude Code 会话接入被跳过 | 需要 Claude 全局会话接入时，在源码目录运行 `sh install.sh --claude-hooks`。若提示已禁用，请核对 `PINS_SKIP_CLAUDE_HOOK_INSTALL` 设置。 |
| 看板找不到 AI 工具，或会话启动失败 | 在终端运行对应的 `codex`、`claude`、`traex` 或 `agy` 并确认已登录，再查看看板诊断面板中的错误。 |
| 终端未启动或提示权限被拒 | 确认 Terminal.app 或 Ghostty 可用，并在 macOS「系统设置 → 隐私与安全性 → 自动化」中允许启动看板的应用控制终端。 |
| 浏览器连不上看板 | 打开 `pins ui` 输出的地址。若提示端口已占用，先核对占用该端口的服务。 |
| 我的任务存在哪里？ | 默认保存在 `~/.pins/`。自定义过 `PINS_DIR` 时，数据保存在该目录。 |
| 如何更新源码？ | 先备份任务数据。在源码目录确认工作区干净、分支和远端正确后运行 `git pull --ff-only`。按版本说明更新接入后，用 `pins --version` 和 `pins list` 核验。 |

## 4. 贡献与维护

问题反馈与代码贡献见 [贡献指南](CONTRIBUTING.md)，漏洞报告见 [安全说明](SECURITY.md)，维护与源码发版见 [发版指南](docs/releasing.md)。

## 5. 版本记录

[查看版本记录](CHANGELOG.md)

## 6. 许可

Pins 自有代码与文档采用 [MIT License](LICENSE)，允许商用、修改和再分发，并须保留版权及许可声明。第三方组件与工具标识适用各自的许可和权利声明。

第三方组件见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
