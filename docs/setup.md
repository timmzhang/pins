# Pins 安装、运行与卸载

> 创建于 2026-09-21 10:07，最后更新于 2026-12-08 15:09。

## 1. 环境要求

![环境要求：macOS、Python 3.9+，推荐使用 Ghostty](img/readme/environment.png)

Pins 目前没有声明最低 macOS 版本。

## 2. 安装

仓库公开并发布脚本后可使用方式 1。目前持有包含安装脚本的源码时，可直接使用方式 2。

### 方式 1：直接安装

在终端运行：

```sh
curl -fsSL https://raw.githubusercontent.com/timmzhang/pins/main/install.sh | sh
```

安装器会把完整 Git 仓库克隆到 `~/.local/share/pins`。你可以在该目录创建分支、修改代码。

### 方式 2：手动安装

在希望存放源码的目录运行：

```sh
git clone https://github.com/timmzhang/pins.git
cd pins
sh install.sh
```

已经克隆过仓库的用户，在仓库根目录运行最后一行即可。安装后，`pins` 使用这份源码，请保留该目录。

## 3. 运行

安装完成后打开一个新终端。

### 使用 Pins UI 面板

```sh
pins ui
```

浏览器会打开看板。若只想在终端获取访问地址，可以运行 `pins ui --no-open`。

![终端运行 Pins UI 并显示本地面板地址](img/readme/ui-cli.png)

### 使用 Pins CLI

```sh
pins backlog "我的第一个任务"
pins list
```

第一行创建待办，第二行列出任务。运行 `pins help` 查看更多命令。

![从终端创建待办并列出任务](img/readme/cli-example.png)

## 4. 本地任务数据

默认情况下，Pins 把任务卡、附件、方案文档和已记录的 AI 对话保存在本机的 `~/.pins/`。设置环境变量 `PINS_DIR` 可以指定其他数据目录。

每张任务卡对应一个 Markdown 文件。文件开头记录任务 ID、状态和执行工具，正文保留需求描述与进度日志。

| 本地数据目录树 | 任务 Markdown 文件 |
| --- | --- |
| ![本地任务数据目录树](img/readme/task-directories.png) | ![待办任务 Markdown 文件中的元数据、描述和进度日志](img/readme/task-markdown.png) |

要为任务数据启用 Git 版本管理，运行：

```sh
pins git-init
```

Pins 会在数据目录初始化 Git 仓库，自动分批提交变更。需要跨设备同步时，可为这个数据仓库配置自己的私有 `origin`；配置后 Pins 会尝试同步任务数据，包括附件和对话。

## 5. 卸载

退出正在使用 Pins 的会话与看板，在安装所用的源码目录运行：

```sh
sh uninstall.sh
```

直接安装的默认源码目录是 `~/.local/share/pins`；手动安装使用你自己的克隆目录。脚本清理本次安装的命令和工具接入，保留源码、任务、附件与对话。

## 6. 常见问题

| 遇到的问题 | 怎么处理 |
|---|---|
| 终端提示 `pins: command not found` | 打开新终端再试。如果仍找不到，运行 `type -a pins` 核对入口，并检查 PATH 是否包含 `~/.local/bin`。 |
| 提示缺少模块或资源文件 | 确认保留了完整的源码目录。源码不完整时，重新克隆到新目录。 |
| Python 版本过低 | 运行 `python3 --version`；升级到 3.9 或更高版本后重新安装。 |
| 安装时提示已有其他来源或文件被修改 | 根据提示核对文件路径，先备份自己的修改，再决定保留哪个版本。 |
| Claude Code 会话接入被跳过 | 需要 Claude 全局会话接入时，在源码目录运行 `sh install.sh --claude-hooks`。若提示已禁用，请核对 `PINS_SKIP_CLAUDE_HOOK_INSTALL` 设置。 |
| 看板找不到 AI 工具，或会话启动失败 | 在终端运行对应的 `codex`、`claude` 或 `traex` 并确认已登录，再查看看板诊断面板中的错误。 |
| 终端未启动或提示权限被拒 | 确认 Terminal.app 或 Ghostty 可用，并在 macOS「系统设置 → 隐私与安全性 → 自动化」中允许启动看板的应用控制终端。 |
| 浏览器连不上看板 | 打开 `pins ui` 输出的地址。若提示端口已占用，先核对占用该端口的服务。 |
| 我的任务存在哪里？ | 默认保存在 `~/.pins/`。自定义过 `PINS_DIR` 时，数据保存在该目录。 |
| 如何更新源码？ | 先备份任务数据。在源码目录确认工作区干净、分支和远端正确后运行 `git pull --ff-only`。按版本说明更新接入后，用 `pins --version` 和 `pins list` 核验。 |
