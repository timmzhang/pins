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

<img src="docs/img/readme/archive.png" width="660" alt="看板中完成和归档两列的实际任务卡">

[查看归档原图](docs/img/readme/archive.png)

### 数据洞察

打开「洞察」，按时间范围和仓库查看任务趋势、耗时、工具使用情况和交互轮次。需要排查启动或执行失败时，可以从看板右上角打开「系统诊断」查看环境自检和错误记录。

<img src="docs/img/readme/insights.png" width="680" alt="洞察面板中的任务趋势、活跃日历和耗时统计">

[查看洞察原图](docs/img/readme/insights.png)

## 3. 安装和运行

[阅读安装、运行与卸载指南](docs/setup.md)

## 4. 贡献与维护

问题反馈与代码贡献见 [贡献指南](CONTRIBUTING.md)，漏洞报告见 [安全说明](SECURITY.md)，维护与源码发版见 [发版指南](docs/releasing.md)。

## 5. 版本记录

[查看版本记录](CHANGELOG.md)

## 6. 许可

Pins 自有代码与文档采用 [MIT License](LICENSE)，允许商用、修改和再分发，并须保留版权及许可声明。第三方组件与工具标识适用各自的许可和权利声明。

第三方组件见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
