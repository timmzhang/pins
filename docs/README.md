# Pins 文档导航

> 创建于 2026-07-11 09:43，最后更新于 2026-12-15 16:32。

## 使用 Pins

- [产品介绍与核心功能](../README.md)：了解 Pins 能管理哪些任务，查看看板和终端示例。
- [Agent 操作指南](agent-guide.md) · 选择任务、拆分、记录和交付。
- [安装、运行与卸载](setup.md)：环境要求、安装方式、看板和命令行用法、本地任务数据及卸载。

## 了解设计与实现

1. [Pins 产品设计：任务与协作模型](product-design.md)：了解任务卡如何从灵感走到归档，以及不同工具如何接手同一项任务。
2. [Pins 技术架构：整体架构](technical-architecture.md)：理解数据、CLI、看板、Git 和 Agent 的关系。

### 按模块查阅技术方案

#### 看板与交互

- [Pins 技术方案：看板与本地服务](technical-board.md)
- [Pins 技术方案：看板卡片](technical-board-cards.md)
- [Pins 技术方案：看板搜索定位](technical-board-search.md)
- [Pins 技术方案：灵感列表排序](technical-idea-ordering.md)
- [Pins 技术方案：灵感详情编辑](technical-idea-detail-editing.md)
- [Pins 技术方案：定时刷新策略](technical-refresh-strategy.md)
- [Pins 技术方案：文本输入自动保存](technical-text-input-autosave.md)
- [Pins 技术方案：看板筛选栏](technical-filters.md)
- [Pins 技术方案：任务标签](technical-task-tags.md)

#### 任务数据与阅读

- [Pins 技术方案：任务产物](technical-task-artifacts.md)
- [Pins 技术方案：AI 会话记录](technical-session-records.md)
- [Pins 技术方案：数据洞察](technical-insights.md)
- [Pins 技术方案：文档阅读器](technical-reader.md)
- [Pins 技术方案：数据存储与运行状态](technical-persistence.md)
- [Pins 技术方案：任务状态与并发控制](technical-task-state.md)

#### Agent 与开发环境

- [Pins 技术方案：Agent 任务执行](technical-agent-execution.md)
- [Pins 技术方案：TRAE CLI Agent 接入](technical-traex-cli.md)
- [Pins 技术方案：AI 会话标题](technical-session-title.md)
- [Pins 技术方案：任务 Worktree](technical-worktree.md)
- [Pins 技术方案：运行时资源](technical-runtime-resources.md)
- [Pins 技术方案：系统诊断面板](technical-system-diagnostics.md)
- [Pins 技术方案：Host 工作区](technical-host-mode.md)

## 贡献与维护

- [贡献指南](../CONTRIBUTING.md)：问题复现、隔离验证、审查与合入。
- [安全报告](../SECURITY.md)：私密渠道状态与安全维护范围。
- [发版与维护](releasing.md)：版本候选、发布检查与回退。
