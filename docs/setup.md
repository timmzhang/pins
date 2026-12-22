# Pins 安装、运行与卸载

> 创建于 2026-09-21 10:07，最后更新于 2026-12-15 16:32。

## 1. 环境要求

![环境要求：macOS、Python 3.9+，推荐使用 Ghostty](img/readme/environment.png)

Pins 目前没有声明最低 macOS 版本。

## 2. 安装

可以直接安装，也可以先克隆仓库，再从本地源码安装。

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

### 设置自动标题

在「待办」列点加号，或把灵感转为待办。点任务标题右侧的齿轮打开设置。启用模型后，点 ✨ 处理当前描述。

- **本地提取**为默认选项。无需安装 Agent，粘贴描述或加入文档即可提取标题。
- **Codex** 复用本机 Codex CLI，先在终端运行 `codex login`。可以跟随默认、点选列表中的模型或输入自定义 ID。
- **Claude** 复用本机 Claude Code，先在终端运行 `claude auth login`。首次选择 Claude 时预选 `haiku`，也可以改用 `sonnet`、`opus` 或自定义 ID。

选好后可直接保存。保存不会把当前草稿发送给模型。启用后粘贴描述、加入文档、灵感转待办或点击 ✨ 时，会向所选服务发送标题指令、描述前 4000 字和最多 20 个文档名，不上传文档本身。普通键入不触发。选回「本地提取」并保存即可停止外发。

「测试模型」只发送固定搜索样例和标题指令。打开批量测试时默认全选，可取消勾选。点击「开始测试」后按列表顺序逐项调用，每个不同模型一次，可能消耗额度。停止会取消当前项并跳过未执行项，重试会新增调用。测试结果仅供比较，点「选用」后还需保存。

偏好和测试记录分别位于本机 `~/.config/pins/title.json` 与 `~/.config/pins/title-tests.json`，所有仓库共用。隔离看板只写隔离库。若显示环境变量控制，按提示移除相应变量并重启看板。更多细节见[看板技术说明](technical-board.md)。

## 4. 本地任务数据

默认情况下，Pins 把任务卡、附件、方案文档和已记录的 AI 对话保存在本机的 `~/.pins/`。设置环境变量 `PINS_DIR` 可以指定其他数据目录。

每张任务卡对应一个 Markdown 文件。文件开头记录任务 ID、状态和执行工具，正文保留需求描述与进度日志。

```text
~/.pins/
├── tasks/    任务卡和进度日志
├── assets/   附件与文档
└── chats/    已记录的对话
```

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

## 本机权限

默认情况下，Pins 对 Codex 和 TRAE 请求 `workspace-write`，不按仓库名称提权。工作区模式会请求网络及任务库、预览命令目录和主仓父目录的写权限，父目录为家目录或根目录时跳过。Claude 和 Antigravity 沿用各自的权限设置。

需要例外时，可在用户自己的 `~/.config/pins/permissions.json` 创建以下配置。两个列表默认都为空。

```json
{
  "full_access": [],
  "codex_trust": [],
  "codex_trust_tasks": false
}
```

- `full_access` 使 Codex 和 TRAE 对列出的仓库请求完整本机权限。仅用于完全可信的项目。
- `codex_trust` 允许 Pins 在 Codex 用户配置中为列出的仓库添加项目信任。已有条目不会被覆盖。移除列表项不会撤销已存在的信任设置。
- 将 `codex_trust_tasks` 设为 `true`，Pins 启动 Codex 时会为任意仓库中已登记、目录和分支符合任务命名且带 Pins 锁的工作树添加信任。仅在信任这些项目的配置和自动执行代码时开启。此开关不授予完整访问，也不涵盖 Host。

两个路径列表的每项是 Git 主工作树的规范绝对路径，在主仓根目录运行 `pwd -P` 可查看。授权范围包括该主仓注册的工作树。不要将配置放入项目或共享任务库。配置缺失、格式异常、目录未注册时不会授予额外权限。修改后新建会话验证，已有会话可能沿用原设置。

Claude 全局接入可用 `pins setup --apply --claude-hooks` 显式安装。直接运行未由安装器管理的源码时，也可选择设置 `PINS_INSTALL_CLAUDE_HOOKS=1`。隔离任务库不会触发自动安装。

设备集成为可选功能，使用前将 `iphone-use` 加入 PATH。项目如有构建、安装等交付步骤，可在主工作树提供可执行的 `.pins/hooks/deliver`。启用前审阅项目钩子的内容。
