# Pins 技术方案：AI 会话记录

> 创建于 2026-09-02 16:40，最后更新于 2026-12-05 09:06。

## 1. 数据模型

### 1.1 AI 工具对话数据结构

以下为简化示例，路径、会话 id 和内容均为示意。JSONL 实际每行保存一个完整 JSON 对象；下方仅为方便阅读展开缩进。

**Codex · 数据结构**

`~/.codex/sessions/2026/09/19/rollout-时间-codex-1.jsonl`

```json
{
  "timestamp": "2026-09-19T08:00:00Z",
  "type": "response_item",
  "payload": {
    "type": "message", "role": "user",
    "content": [{"type": "input_text", "text": "增加问候接口"}]
  }
}
```

消息事件示例。其它行可记录回合上下文 `turn_context` 及结束事件 `task_complete` / `turn_aborted`，其中的 `turn_id` 用于判断回合是否结束。

**Claude · 数据结构**

`~/.claude/projects/项目目录标识/claude-1.jsonl`

```json
{
  "timestamp": "2026-09-19T08:00:00Z",
  "type": "user", "promptId": "turn-1",
  "message": {
    "role": "user",
    "content": [{"type": "text", "text": "增加问候接口"}]
  },
  "isMeta": false, "isSidechain": false
}
```

回复行的 `type` 为 `assistant`。Pins 读取正文与图片，过滤工具调用、思考内容、系统注入和子 agent 消息。

**TRAE CLI · 数据结构**

`~/.trae/cli/sessions/2026/09/19/rollout-时间-trae-1.jsonl`

```json
{
  "timestamp": "2026-09-19T08:00:05Z",
  "type": "response_item",
  "payload": {
    "type": "message", "role": "assistant",
    "content": [{"type": "output_text", "text": "问候接口已完成。"}]
  }
}
```

与 Codex 使用同类 rollout 事件结构。会话文件中还包含回合上下文与结束事件。

**TRAE CN 桌面端 · 数据结构**

当前 Pins 尚未接入对话抽取，未定义读取路径与数据结构案例。TRAE CLI 的示例不代表桌面端。

### 1.2 Pins 对话数据结构设计

**任务数据 · 保存会话关联**

`~/.pins/tasks/p-4k7m.md`

```markdown
---
id: p-4k7m
title: 为 HelloWorld 增加问候接口
status: doing
owner_tool: trae-cli
session_id: trae-0002
---

## 描述
为 HelloWorld 增加一个返回问候语的 HTTP 接口。

## 进度日志
- 2026-09-19 16:00 claude-code-cli: start · session=claude-1
- 2026-09-19 16:10 trae-cli: switch · session=trae-0002
```

- **当前会话：** `owner_tool` 和 `session_id` 指向当前工具与会话，示例中是 TRAE CLI 的 `trae-0002`。
- **历史会话：** 进度日志中的 `start`、`resume`、`switch` 记录保留历史关联，示例中包括 Claude 的 `claude-1`。
- **任务与副本：** 多个会话先关联同一张任务卡；同步程序读取这些关联，再将消息合并到该任务的一份 sidecar。不同任务分别保存各自的任务卡和 sidecar。

**对话副本（sidecar） · 保存消息**

`~/.pins/chats/p-4k7m.jsonl`

```json
{
  "ts": "2026-09-19T08:00:00Z",
  "tool": "claude-code-cli", "session": "claude-1",
  "kind": "say", "turn": "turn-1",
  "text": "按图增加接口 ![图片](../assets/img-example.png)",
  "images": ["img-example.png"]
}
{
  "ts": "2026-09-19T08:00:05Z",
  "tool": "claude-code-cli", "session": "claude-1",
  "kind": "reply", "turn": "turn-1",
  "text": "接口已完成。",
  "commit": "abc1234", "commit_msg": "增加问候接口"
}
```

**字段：**`ts` 时间，`tool` 来源工具，`session` 来源会话，`turn` 回合标识，`text` 正文；`images`、`commit`、`commit_msg` 按内容选填。

**消息类型：**`kind=say` 用户发言，`ack` AI 前置说明，`beat` 过程进展，`reply` 最终答复。

**显示方式：**页面把用户发言和后续回复排成一轮，不另外保存轮次文件。

**同步游标 · 保存读取进度**

`~/.pins/.cache/chat-sync/p-4k7m.json`

```json
{
  "version": 1,
  "sidecar": {"path": "~/.pins/chats/p-4k7m.jsonl", "dev": 1, "ino": 200, "size": 860, "mtime_ns": 1000000000},
  "sources": {
    "codex:codex-1": {
      "path": "~/.codex/sessions/2026/09/19/rollout-时间-codex-1.jsonl",
      "dev": 1, "ino": 300, "size": 112000, "mtime_ns": 1000000000,
      "offset": 112000, "turn": "turn-2", "completed": false,
      "anchor": "文件已读边界首尾片段的 SHA-256",
      "prints": ["用户发言的 SHA-1，用于识别 fork 重放前缀"],
      "pending": [{"start": 100000, "end": 110000, "turn": "turn-2"}]
    }
  }
}
```

- **读取位置：** 每个工具、会话分别记录 `offset`，单位为字节，不使用时间戳作为读取起点。示例路径作简写，实际保存绝对路径。
- **待完成回合：** `pending` 记录尚未写入完整回合的源文件区间。下次读取新增区间和这些待处理区间，旧回合缺少结束事件也不会卡住后续进度。`turn` / `completed` 保留读取边界的回合上下文。
- **恢复依据：** `dev` / `ino`、文件大小与 `anchor` 验证来源和边界。游标丢失、损坏、检测到替换／截断或副本丢失时，全量校验并去重重建；已保存的副本不会被覆盖。
- **写入顺序：** 先持久化图片和副本，再原子保存游标。失败时下次重试，已经写入的消息靠去重避免重复。
- **本机状态：** 游标可重建，不进入任务库 Git 同步；删除任务时随副本清除。它不是另一份对话内容。

### 1.3 数据拓扑图

```mermaid
flowchart LR
    subgraph AI["AI 工具 · 原始对话"]
        CX["<img src='/icons/codex.png' style='width:24px!important;height:24px!important;object-fit:contain;display:inline-block'/><br/><b>Codex 会话</b><br/>~/.codex/sessions/<br/>YYYY/MM/DD/rollout-*.jsonl"]
        CL["<img src='/icons/claude.png' style='width:24px!important;height:24px!important;object-fit:contain;display:inline-block'/><br/><b>Claude 会话</b><br/>~/.claude/projects/<br/>项目目录标识/会话ID.jsonl"]
        TR["<img src='/icons/trae.png' style='width:24px!important;height:24px!important;object-fit:contain;display:inline-block'/><br/><b>TRAE CLI 会话</b><br/>~/.trae/cli/sessions/<br/>YYYY/MM/DD/rollout-*.jsonl"]
        CN["<img src='/icons/trae.png' style='width:24px!important;height:24px!important;object-fit:contain;display:inline-block'/><br/><b>TRAE CN 桌面端</b><br/>未接入：无读取路径与关联线"]
    end
    subgraph PINS["Pins · ~/.pins/"]
        subgraph CASE_A["A · 尚未同步，没有副本"]
            A["<b>任务 A</b><br/>~/.pins/tasks/A.md"]
            NA["<b>副本尚不存在</b><br/>~/.pins/chats/A.jsonl"]
            A -.->|尚未创建| NA
        end
        subgraph CASE_B["B · 一个会话，一份副本"]
            B["<b>任务 B</b><br/>~/.pins/tasks/B.md"]
            SB["<b>对话副本 B</b><br/>~/.pins/chats/B.jsonl"]
            CB["<b>同步游标 B</b><br/>~/.pins/.cache/chat-sync/B.json"]
            B -->|同一任务 id| SB
            B ---|读取进度| CB
        end
        subgraph CASE_C["C · 多个会话，同一份副本"]
            C["<b>任务 C</b><br/>~/.pins/tasks/C.md"]
            SC["<b>对话副本 C</b><br/>~/.pins/chats/C.jsonl"]
            CC["<b>同步游标 C</b><br/>~/.pins/.cache/chat-sync/C.json"]
            C -->|同一任务 id| SC
            C ---|各来源独立进度| CC
        end
        IMG["<b>assets · 附件</b><br/>~/.pins/assets/<br/>图片、文档快照等"]
        SB -->|引用| IMG
        SC -->|引用| IMG
        C -->|文档附件引用| IMG
    end
    CX ---|会话关联| B
    CL ---|历史会话关联| C
    TR ---|当前会话关联| C
    CN ~~~ A
    classDef pins fill:#edf5ff,stroke:#6d96c5,color:#173c63;
    classDef tool fill:transparent,stroke:#a6adb5,color:#3f434a;
    class CX,CL,TR,CN tool;
    class A,B,C,SB,SC,CB,CC,IMG pins;
    style CASE_A fill:transparent,stroke:#c1d4e9,stroke-dasharray:3 3
    style CASE_B fill:#e7f6ee,stroke:#72ae8b,stroke-dasharray:3 3
    style CASE_C fill:#f3ebff,stroke:#aa86ce,stroke-dasharray:3 3
    style NA fill:#fafafa,stroke:#a6adb5,stroke-dasharray:4 4
    style CN stroke-dasharray:4 4
    style AI fill:#fafafa,stroke:#858b94,stroke-width:2px,stroke-dasharray:8 5
    style PINS fill:#f8fbff,stroke:#6d96c5,stroke-width:2px,stroke-dasharray:8 5
```

换工具只增加消息来源，不会为同一任务另建一份 sidecar。`assets` 是共享附件目录，可以保存图片和文档快照；对话同步当前自动转存的是图片，文档通过 `pins doc` 等入口关联，仓库内文档通常保留仓库链接。

## 2. 数据流向

圆角节点是运行中的程序，圆柱节点是保存的数据。实线表示读写或返回数据，虚线表示触发同步。

```mermaid
flowchart LR
    subgraph AI["AI 工具"]
        APP("<b>AI 工具进程</b><br/>Codex / Claude / TRAE CLI")
        RAW[("<b>原始会话文件</b><br/>sessions / projects 目录")]
        APP -->|保存对话与事件| RAW
    end
    subgraph PINS["Pins"]
        CMD("<b>Pins 命令与回合追尾</b><br/>note / done / chat-import")
        SYNC("<b>同步程序</b><br/>读取任务卡的会话关联<br/>过滤消息，与已有副本去重")
        COPY[("<b>对话副本与图片</b><br/>~/.pins/chats/任务ID.jsonl<br/>~/.pins/assets/")]
        BOARD("<b>看板服务</b><br/>响应查看对话 / 详情查找")
        WEB("<b>浏览器</b><br/>按轮展示 · 内存暂存")
        CMD -.->|触发同步；手动导入走全量| SYNC
        SYNC -->|追加新消息与图片| COPY
        CURSOR[("<b>同步游标</b><br/>~/.pins/.cache/chat-sync/任务ID.json")]
        CURSOR -->|读取位置与待完成区间| SYNC
        SYNC -->|副本写入成功后更新| CURSOR
        COPY -->|读取已保存消息| BOARD
        BOARD -->|按轮分组，返回| WEB
        BOARD -.->|doing 且源变化时增量同步| SYNC
    end
    RAW -->|默认增量；首次或恢复时全量| SYNC
    APP -.->|回合结束通知| SYNC
    classDef actor fill:#e8f5ee,stroke:#77a98f,color:#244b38;
    classDef raw fill:#f2edff,stroke:#a18acb,color:#4d3974;
    classDef data fill:#edf5ff,stroke:#6d96c5,color:#173c63;
    class APP,SYNC,BOARD,WEB,CMD actor;
    class RAW raw;
    class COPY,CURSOR data;
    style AI fill:#fafafa,stroke:#858b94,stroke-width:2px,stroke-dasharray:8 5
    style PINS fill:#f8fbff,stroke:#6d96c5,stroke-width:2px,stroke-dasharray:8 5
```

- **回合结束通知：** Claude Stop hook 或 Pins 已收到的 Codex 回合结束事件触发同步。
- **工具范围：** TRAE CN 桌面端尚未接入这条数据流。
- **看板同步条件：** 仅 `doing` 在首次查看或当前源文件变化时触发同步；Claude 从活跃转为静默后，也会重试末轮。其它任务状态查看历史只读副本。
- **会话关联：** 同步程序从 `~/.pins/tasks/任务ID.md` 读取当前与历史会话关联。
- **数据动作：** 自动同步默认按游标增量读取；首次关联、游标失效或手动 `chat-import` 才全量读取。两者都过滤、去重并追加，已有副本不会被全量覆盖。
- **变化判断：** 文件指纹决定是否需要同步，持久化字节偏移决定从哪里读取。未完成回合和半行保留到后续处理，读取副本本身不推进游标。

## 3. 数据生命周期

按任务卡的**启动、进行中、结束、完成、归档**归类。“启动”和“结束”是状态转换过程，实际保存的状态仍是 `backlog`、`doing`、`done`、`archived`；关闭 AI 会话本身不改变任务状态。

<!-- pins-table: merge=1; widths=10,20,16,54 -->
| 阶段 | 触发事件 | 副本状态 | 动作 |
|---|---|---|---|
| **启动** | `pins start` 成功 | **可无** | 任务进入 `doing`，保存任务与会话关联，对话入口可见。没有消息时显示空态，sidecar 可以尚不存在；首次成功启动前不显示对话入口、不加载对话列表。 |
| **进行中** | 用户开始聊天 | **待同步** | AI 工具先把发言、回复和事件写入自己的会话文件，Pins 此时不一定已有副本。 |
| **进行中** | 首次收到回合结束通知，或执行 `pins note` 等同步入口 | **创建／更新** | 首次全量读取关联源文件并建立游标；有完整回合时创建 sidecar，未完成区间单独保留。 |
| **进行中** | 继续聊天并再次触发同步 | **更新** | 从持久化游标读取新增数据，并重试待完成区间；去重追加消息和图片，成功后更新游标。 |
| **进行中** | 打开对话或使用详情查找 | **读取／可更新** | 源文件首次检查或变化时触发增量同步，再读取副本展示；未变化则只读副本。页面暂存结果，看板重启后从磁盘游标继续。旧任务无 sidecar 时可能回退显示进度日志摘要。 |
| **进行中** | 正常关闭或取消会话 | **保留** | 已保存的 sidecar 保留；取消回合若留下结束事件，后续增量同步时可将该回合追加到副本。 |
| **进行中** | 会话突然崩溃、中断 | **保留／可能缺末轮** | 已保存的历史不丢；缺失结束事件的末轮保留待处理区间，不能保证自动判定结束；后续正常回合仍能同步。副本已写入但游标未保存时，下次重放去重；半行等写完整后再读。Claude 由 Stop hook 或文件静默时间判断。 |
| **进行中** | 恢复原会话并继续聊天 | **更新** | 恢复本身不是统一同步入口；仍关联原任务且随后触发同步时，从上次游标继续写入原 sidecar。中断前末轮仍受结束判定约束。 |
| **进行中** | 切换工具或创建另一会话并关联原任务 | **更新** | 在任务卡中增加会话关联；新来源首次全量建立独立游标，后续增量同步，仍写入该任务原有的一份 sidecar；fork 的重放历史会过滤。 |
| **结束** | 成功执行 `pins done` | **更新** | 同步已有完整回合，任务进入 `done`。仅在聊天里说“任务结束”不会改变任务状态。 |
| **结束** | 最后总结所在回合结束 | **更新** | 再次增量同步，将执行 `pins done` 时尚未输出完的最后总结写入 sidecar。 |
| **完成** | 查看历史对话 | **只读** | 查看完成任务不再触发源文件同步，只读取已保存副本。 |
| **完成** | 在原关联会话继续聊天 | **更新** | 任务关联仍有效时，回合事件或 `note` 触发增量同步；手动导入可以全量校验。完成状态不会统一阻止真实新回合写入，单纯查看历史不触发同步。 |
| **归档** | 执行归档 | **保留** | 任务进入 `archived`，停止看板、hook 和命令附带的自动同步；需要补录时显式执行 `chat-import`。 |
| **归档** | 查看历史对话 | **只读** | 只读已保存的 sidecar，不读取 AI 源文件。 |
| **任意阶段** | AI 原始会话文件被删除或清理 | **保留／无法补齐** | Pins 已保存内容仍可读；从未复制到 Pins 的内容无法依靠 Pins 找回。 |
| **任意阶段** | 删除 Pins 任务 | **删除** | 删除对应 sidecar 和游标；不再被其它记录引用的附件进入回收流程。 |

## 4. 更新频率 review & 建议

已按定稿方案实施。**拉取动作**说明怎么读写，**触发方式**说明什么时候执行。

<!-- pins-table: merge=1; widths=12,23,32,33 -->
| 拉取动作 | 触发方式 | 当前行为 | review 结论 |
|---|---|---|---|
| **增量同步** | doing 中回合结束 | 从该会话游标读取新增内容和待完成区间，过滤后去重追加 | ✅ 已改为增量；不增加轮询 |
| **增量同步** | done 最后总结结束，或完成后继续聊天 | 收到回合事件后继续更新原副本 | ✅ 保留新回合写入，避免漏掉最后总结 |
| **增量同步** | doing 查看对话 / 详情查找 | 源文件变化时同步；首次无游标则建立全量基线 | ✅ 已改为增量；同步失败后仍可重试 |
| **增量同步** | `pins note` / `pins done` | 读取新增内容，未结束回合留待后续处理 | ✅ 已改为增量；归档任务跳过自动写入 |
| **全量同步** | 首次关联已有历史的会话 | 从头读取该来源，去重追加并建立独立游标 | ✅ 仅该来源首次建立基线 |
| **全量同步** | 手动执行 `chat-import` | 从头读取关联会话，去重追加并更新游标；doing 默认过滤未结束回合 | ✅ 保留显式全量校验，归档任务也可手动导入 |
| **全量同步** | 游标丢失、损坏或检测到源文件替换／截断 | 对失效来源重建基线；副本丢失时重新导入 | ✅ 异常恢复，不覆盖已保存历史 |
| **只读副本** | done / backlog / archived 查看历史 | 只读取 Pins 已保存消息，不读取 AI 源文件 | ✅ 已停止非 doing 浏览引发的同步 |
| **只读副本** | doing 查看，源文件无变化 | 使用已保存副本；Claude 静默末轮另行重试 | ✅ 避免重复解析 |
| **只读副本** | archived 会话继续触发自动同步 | 保留历史，自动入口不再写入 | ✅ 已统一归档限制；补录使用手动导入 |

增量针对 **AI 源文件的读取范围**。Pins 写入副本仍需读取已有消息做去重，页面展示也仍读取副本；当前不分页读取。

## 附录 A：实现细节

本附录说明字段、工具适配、界面与兼容规则。加载机制与生命周期见前四章。

### A.1 数据层

#### A.1.1 流 1 · 任务事件（任务文件 `## 进度日志`）

类型：`move / start / resume / switch / launch / delivery / done / archived / maintenance / aggregate / milestone`。
`update` 退役：`pins note` 只写 `milestone`（见 §A.8），存量 `update` 由 `pins chat-import --prune-log` 收敛。
全部机械生成，AI 不需要手抄对话。

#### A.1.2 流 2 · AI 对话（sidecar `~/.pins/chats/<id>.jsonl`）

一行一条 JSON，按去重结果追加。当前任务库 Git 自动同步白名单是 `tasks/`、`assets/` 与 `.gitignore`，不包含 `chats/`：

```jsonl
{"ts":"2026-08-28T09:54:58.323Z","tool":"codex-cli","session":"01a0479e-…","kind":"say","text":"保持当前的标签显示，看看效果\n![图片](../assets/img-20260828-175730-6561.png)","images":["img-20260828-175730-6561.png"],"turn":"01a047cb-…"}
{"ts":"2026-08-28T09:55:39.586Z","tool":"codex-cli","session":"01a0479e-…","kind":"ack","text":"我会继续记在当前任务…","turn":"01a047cb-…"}
{"ts":"2026-08-28T10:04:30.019Z","tool":"codex-cli","session":"01a0479e-…","kind":"reply","text":"现在的效果如上图…","commit":"d04231a","commit_msg":"style: 将标签筛选项收进统一标签栏","turn":"01a047cb-…"}
```

| `kind` | 含义 | 来源 |
|---|---|---|
| `say` | 用户发言 | `role == user` |
| `ack` | 前置声明「我会…」 | 紧跟 `say` 的第一条 assistant |
| `beat` | 进度心跳「我现在在做什么」 | 轮内中间的 assistant |
| `reply` | 最终答复 | 轮内最后一条 assistant；一轮只有一条 assistant 时记为 `reply` |

| 字段 | 含义 |
|---|---|
| `ts` | 会话存储的原始时间戳（ISO 8601，通常 UTC）；展示与合流时转本机时区 |
| `tool` / `session` | 产生这条消息的工具与会话 id（fork 链里每段各自的 thread id） |
| `text` | 正文，系统注入与工具回放已剔除；`say` 的图片以 `![图片](../assets/…)` 放在所属文案的下一行 |
| `images` | `say` 附带的图片文件名（已复制进 `assets/`） |
| `commit` / `commit_msg` | `reply` 里第一处提交的 hash 与 message（`_chat_commit_info`；旧条目缺 `commit_msg` 时读取侧派生） |
| `turn` | 来源回合 id（Codex `turn_id` / Claude `promptId`），只供实时同步判断回合是否结束 |
| `kind=meta` | 头部标记行，多行合并取最后值（预留；早期回填写过的 `incomplete` 已不再使用） |

| 函数 | 职责 |
|---|---|
| `read_chat(tid)` | 读全量消息，文件不存在或坏行安静跳过；剥旧条目残留的 `[Image #N]` 占位 |
| `append_chat(tid, entries, meta=None)` | 追加，文件级 `flock`，按 `(ts, 正文)` 去重——正文比较忽略图片占位与图片引用、空白（`_chat_key_text`），回合进行中被提前同步、回合结束后重同步的同一条消息不会落两次 |
| `chat_turns(tid | entries)` | 切成轮次：一轮 = 一个 AI 回合，`say` 只在上一轮已有 `reply` 时开新轮，否则并入当前轮的 `says`（AI 答完前的连发、回合中途追加共同对应这一个输出），轮内后续消息归属当前轮，首条 `say` 之前的消息归入 `n=0` 的「按描述执行」轮；每轮附 `started / ended / duration_s` 和各 kind 计数 |
| `chat_say_count` / `chat_meta` / `has_chat` | 计数与头部标记 |
| `remove_chat(tid)` | 任务删除时同删 sidecar 与同步游标，返回引用过的图片名供 `gc_assets` 判定 |

**为什么用 sidecar**：任务文件是可编辑文档，对话是只读追加流水；产物列表扫任务正文判定来源 / 产出，几十 KB
对话会污染扫描；`pins list` 扫全部任务文件，文件保持小是它快的原因；对话可独立回填、独立删除。

#### A.1.3 交互轮次口径

`count_user_turns` **= 有用户发言的轮数**（含 `$pins start`、`结束任务`；同一轮里的连发 / 中途追加只算一轮，与对话视图「对话 N 轮」一致）。没有 sidecar 的历史任务退回数进度日志里的
`用户输入：` 标记。侧栏「N 轮 ›」可点：滚到进度日志区块并切到对话视图。

### A.2 抽取（写入侧 adapter）

读取侧和 UI 完全不感知工具差异，差异全部收在写入侧。

#### A.2.1 会话范围

抽取范围是任务接触过的全部会话：进度日志里 `start / resume / switch` 记过的每个 `session=` 加当前 `session_id`
（`_task_session_history`），每个会话各自沿 fork 链抽，结果按时间归并、靠去重合并。用户说「任务被中断了」新开
的 thread 不是旧 thread 的 fork，只靠 fork 链会漏掉旧会话。会话文件已被清理
的那段抽不到，不影响其它会话。

#### A.2.2 Codex / TRAE CLI rollout

只取 `type == "response_item"` 且 `payload.type == "message"` 的行。剔除系统注入：`developer` 角色全部；`user`
角色正文以 `# AGENTS.md`、`<skill`、`<environment_context`、`<skills_instructions`、`<task-notification` 等开头
的消息。assistant 正文末尾的 `<oai-mem-citation>…</oai-mem-citation>` 记忆引用块删除。

回合结束事件 `task_complete` / `turn_aborted` 按 `turn_id` 记入 `completed_turns`，供实时同步判断。
`type == "compacted"` 只计数：上下文压缩重写的是喂给模型的历史，rollout 文件本身只追加、之前的消息一行不少
，不标「可能不完整」。

**fork 链去重**：Codex 恢复会话会 fork 出新 thread，并把父历史整体重放进新 rollout、时间戳重写为 fork 时刻。
`_rollout_chat_chain` 沿 `forked_from_id` 回溯到根、根在前逐级抽取；子级用用户消息指纹与父级比对，跳过前缀
重放段，只保留超出前缀的新对话。父 rollout 已被清理时从该处截断，按"全是新对话"处理。

#### A.2.3 Claude Code session

`~/.claude/projects/<cwd slug>/<session>.jsonl`，`type` 为 `user` / `assistant` 的行。`isMeta`（skill 展开等注入）、
`isSidechain`（子 agent）、`tool_result` / `tool_use` / `thinking` 块都不是对话。`isCompactSummary` 的续接摘要计入
compacted。斜杠命令在文件里是 `<command-name>/<command-args>` 标签，还原成用户敲的原文；`<system-reminder>`
块删除。

#### A.2.4 图片

rollout 把用户贴的图写成 `<image …>` 标签块 + base64 原图，正文里留 `[Image #N]` 占位标记插入位置（Codex 是
消息内 1..N，Claude 是会话级编号）；Claude session 的图片是 `{"type":"image","source":{"type":"base64",…}}` 块，
正文里带会话级编号的占位。抽取时解码原图落进 `assets/`（按内容复用已有副本 `_existing_image_asset`），占位编号
按升序对应图片块顺序，**图片放在占位所在文案的下一行**，占位本身去掉（原本两侧有空格的留一个空格）；正文没有
占位时补在末尾。临时路径 `/var/folders/…/codex-clipboard-*.png` 会被系统清理，靠内嵌 base64 兜底。

#### A.2.5 kind 分类

按轮：`user` 消息是 `say`；随后的 assistant 消息里，**紧跟 say 的第一条**是 `ack`，**轮内最后一条**是 `reply`，
其余是 `beat`；一轮只有一条 assistant 时记为 `reply`。**回合中途追加的输入**（Claude session 里不是 `user` 消息，
而是 `type=attachment` + `attachment.type=queued_command`，只认 `commandMode=prompt`、`origin.kind=human`，排除
`task-notification` 等后台通知）同样落成 `say`，时间取用户发出时刻（`attachment.timestamp`），但**不切断回合**：前后
assistant 仍按同一回合定 kind，只有回合真正结束的那条是 `reply`（p-mh5w）。`reply` 里第一处 `提交 / commit … <hash>` 抽成 `commit`，
同行或同一对反引号里的文字抽成 `commit_msg`。

### A.3 回填与实时落盘

| 入口 | 触发 | 范围 |
|---|---|---|
| `pins chat-import <id> [--dry-run] [--prune-log]` | 手动 | 单任务全量；任务仍 doing 时只落已结束回合；`--prune-log` 顺带收敛进度日志（§A.8.3） |
| `pins chat-import --all [--prune-log]` | 一次性回填 | 全部任务，捞不到的跳过并按「成功 / 无对话 / 无 session / 会话文件缺失 / 无 adapter」分类报告 |
| 托管 Codex 控制器 | rollout 首次绑定及新增 `task_complete` / `turn_aborted` | `_watch_codex_chat_turns` 补齐已结束历史并增量观察结束事件；done 后继续，archived 不自动写入 |
| Claude Code | 官方 `Stop` hook（`_claude-stop-hook`） | 回合真正结束，按持久化游标增量同步 |
| `pins done` | 命令开头 + 回合追尾结束（`_codex-done-title-wait`） | 结束前落已结束回合；「结束任务」这一轮由追尾 / Stop hook 补齐 |
| `pins note` | 命令末尾 | 顺手同步已结束回合 |
| 看板 `/api/chat` | 查看对话或详情内查找 | 仅 doing：源文件指纹没变就跳过，变了按游标同步；Claude 静默后可重试末轮 |

托管控制器不再用只初始化、未订阅具体 thread 的旁路 WebSocket 等待 `turn/completed`。
监听每 0.5 秒检查当前来源，只扫描新增完整行；普通输出不触发对话解析。新绑定、fork 换源、
来源替换或观察到截短时重建观察位置，复用现有同步游标补齐；失败不消费结束信号，
即使源没有新增字节也会重试。监听随控制器退出，不新增独立常驻进程或持久状态。
手工 Codex CLI/Desktop 没有该托管控制器，仍使用 note/done/按需拉取等既有入口。

手动入口 `chat_import_task` 全量读取；自动入口 `chat_sync_task` 以持久化游标读取新增区间与待完成区间。两者共用 `_chat_import_locked`，在单任务操作锁内执行，靠 `append_chat` 去重保证重跑安全；源文件只读，不写回。归档任务拒绝自动同步，手动导入仍允许。

游标位于 `~/.pins/.cache/chat-sync/<任务ID>.json`，按工具和会话分别保存路径、设备/inode、快照大小、mtime、字节偏移、首尾边界摘要、回合上下文、未完成区间及 fork 用户前缀摘要。每次读取限定在启动时捕获的文件大小内，末尾半行不消费。未完成区间单独重读，不阻止后续完整回合推进游标；没有结束事件的 Codex 回合仍不会被自动当作已结束。

首次或游标校验失败时重建该来源基线；副本丢失／截断会使关联游标失效。先持久化图片及副本，再用临时文件、fsync 和原子替换保存游标。中途失败不推进游标，重试去重；尾部半写的副本行在追加锁内修复。`--dry-run` 不写副本与游标。源文件遵循工具的追加写入约定，边界摘要不是对整份历史的逐字节校验；显式 `chat-import` 用于全量核对。

自动同步的统计包含本次解析区间 `bytes_read`、重建基线数量 `full_sources`、有效游标数量 `incremental_sources`；不包含固定大小的源身份校验、会话定位及副本去重读取。副本仍全量读入去重，增量范围仅限源文件读取。

`complete_only`（实时同步默认）只落已结束的回合，避免把进行中的心跳判成最终答复：Codex / TRAE 按
`completed_turns` 精确判定；Claude session 没有回合结束标记，文件 120 秒内仍在写入时丢掉最后一轮，由 Stop hook
补齐。看板按需拉取让手工 Codex / TRAE、没装 hook 的旧 Claude 会话都不需要常驻追尾进程。
打开进行中任务的详情时，先按源指纹检查并增量同步，再生成交互轮次、对话锚点与里程碑；
默认停留在进度日志也能拿到已结束回合的计数，无需先切换到对话。对话接口继续复用同一同步入口，
源未变化时不重复同步。非 doing 状态仍不因浏览详情触发自动同步。

### A.4 看板布局

![进度日志视图：分段控件、两行事件、三档点](img/technical-chat/01-progress-view.png)

**切换发生在进度日志区块内，不做顶层 tab。** 详情页保持单栏滚动流 `描述 → 补充 → 子任务 → 进度日志｜对话`：
与「对话」构成选择关系的是进度日志，不是整个任务。

| 元素 | 规格 |
|---|---|
| 切换控件 | 分段胶囊 `[进度日志][对话 99 轮] ──── ⏱ 16天2小时`：容器 `#f2f1ee` 圆角 8 内距 2；激活项白底 + `0 1px 2px rgba(20,23,28,.07)` 13.5px/600 `#1f2329`；未激活 13.5px/400 `#6f6a63`；轮次计数 11px，激活 `#0f766e`；右侧横线与任务耗时两个视图共用 |
| 显示条件 | 有 sidecar 数据或成功 `start` 过的任务才显示切换 |
| 默认视图 | **打开详情固定进入进度日志**，不记忆；同一张卡打开期间的心跳重绘保持当前视图；深链 `?task=p-xxxx&tab=chat` 只消费一次 |
| 渲染 | 互斥——看进度日志时对话一条不渲染，反之亦然；切到对话先取回数据再一次性换内容，同一次打开内缓存对话数据，来回切换不重新请求也不抖动 |
| 吸顶 | 区块头贴在吸顶标题下沿（`--title-h`），对话轮次头再吸在区块头下沿（`--seg-h`，由 ResizeObserver 跟随）；锚点跳转与轮次滚动都让出这两段 |

### A.5 进度日志视图

一件事两行：**首行 `时间 + 来源 + 类型`，第二行内容（单行截断）**，行距 14px，统一显示 `MM-DD HH:MM`、悬停看完整
时间戳。

#### A.5.1 点只回答「这行有没有东西可读」

| 类别 | 点 | 事件 |
|---|---|---|
| 骨架 | 7px 空心，1.5px `#c2c6cd` 边框 | `move / start / resume / switch / launch / delivery / maintenance / aggregate` |
| 有内容 | 7px 实心 `#a8a6a1` | `chat` / `milestone` |
| 终态 | 7px 实心 `#15803d`（done）/ `#8a8880`（archived） | 唯一颜色例外 |

生命周期继承色取消——状态在文字里已经写了，分类交给文字，点只开一个通道（填充）。补充列表不受影响。

#### A.5.2 行

| 行 | 第二行内容 |
|---|---|
| 骨架事件 | 详情摘要；多行详情点击展开。「board: resume · 请求恢复会话（tool, cwd）」紧跟「codex-cli: resume · 成功 · session=…」是同一次恢复的两步（两个进程各写一行、第二行也可能是失败原因），渲染期合成一行，落盘保持两行以便排障；switch / launch 同理 |
| `chat` 锚点 | `第 N 轮`（11px 橙字无底 `#b7791f`）+ 用户原话首行 + 耗时 + `›`。无卡片外壳，整行 hover 变 `#f6f9fe`、`›` 变蓝；点击切到对话视图并滚到 `#chat-turn-N`。AI 的输出一个字都不在这里。来源取该轮 reply 的工具 |
| `milestone` | `[hash]` chip + commit message + 文档 chip + 图片计数 chip。正文（验证 / 根因等续行）折在行下点击展开；「**产物** / **产物图片**」标题不显示；个别旧条目的字面 `\n` 渲染前还原 |

![milestone 图片计数 chip 点开一行缩略图](img/technical-chat/02-milestone-images.png)

**锚点与派生 milestone 都不落盘**：`board_detail.chat_anchors` / `chat_milestones` 渲染期从 chats 按时间戳合流，
插在第一条晚于它的事件之前；对话被删或重新回填时进度日志自动跟着变。`chat` 标这一轮的起点（提了什么），
`milestone` 标落点（产出了什么），两者夹住的区间就是这一轮；连续问答轮之间没有 milestone，正确地表达了「这段
时间在讨论，没有改东西」。

有锚点时，旧 `update` / `milestone` 里以「用户输入：」开头的手抄件不再渲染——按原话首行对上、附带截图全在该轮
say 的图片里、或落在该轮 `[say.ts, 轮末 + 10 分钟]` 时间窗内三种方式判定，原话与前置声明都在对话视图。

#### A.5.3 三处各司其职

| 位置 | 图片怎么显示 | 职责 |
|---|---|---|
| 进度日志 milestone 行 | 计数 chip，点击就地展开一行 34×26 缩略图（点缩略图进预览浮层） | 索引——「这一步产出了什么」 |
| 对话视图 say / reply | 所属文案的下一行 | 原始现场 |
| 侧栏「产物」区 | 现有列表 | 归档清单 |

用户发的图（`say.images`）只进对话视图，不进 milestone——它是输入，不是产物。

### A.6 对话视图

用户消息中独占一行、完整配对的 `<pasted_content>` 包装在展示时转为引用块，复用现有 Markdown
引用样式；兼容 `</pasted_content>` 和带相同 `id` 的历史闭合标签。原始消息与 sidecar 不改写，
代码围栏内的标签、未闭合或 id 不匹配的包装保留原样，内容仍经过现有 HTML 转义。

![对话视图：无外层时间轴、轮次分割线、AI 消息块](img/technical-chat/03-chat-view.png)

对话不是事件流。外层时间轴去掉，内容左对齐到区块边缘——进度日志有轴，对话没有。AI 答复左侧的 `2px #d9e6e3`
是界定「这一整段都是 AI 说的」的 rail，不是时间轴。

| 手段 | 规格 |
|---|---|
| 轮次头 | `第 N 轮　08-28 17:54　耗时 10 分钟`；13px/600 `#24231f` + 11.5px `#a8a6a1`；不挂工具 chip（工具挂在消息级） |
| 吸顶 | 贴在进度日志区块头下沿 |
| 分割线 | 轮次之间 1px `var(--line)`，线上下各 14px |
| 用户角色行 | 人形 13px `#9aa0ab` + **「我」** 12px/600 + `say.ts` |
| AI 角色行 | 品牌 icon 14px（`/icons/<brand>.png`，与侧栏 `toolChip` 同源，不带端 icon）+ 工具显示名（`Codex CLI` / `Claude Code` / `trae-cli`）+ **`reply.ts`** |
| `say` | 蓝底气泡 `#eef4fe`，圆角 9，内距 9/12，行高 1.62，完整显示不折叠；图片在所属文案的下一行 |
| `ack` / `beat` | 同一种折叠行：`▸` + 12.5px `#a8a6a1`，单行截断，各带自己的时间（「▸ 前置声明 · 17:55 · …」/「▸ N 条进度心跳 · 11:28 – 11:31」）；展开后 ack 摘要行只留「前置声明 · 时间」，正文只出现一份；不用虚线框 |
| `reply` | 13.5px / 1.65 `#3f434a`，过 `mdBlock`（表格 / 引用 / 代码块与任务正文同一套样式），无底色；末尾一行放「展开全文」与 commit chip（hash + message） |
| 长回复折叠 | 渲染高度 > 260px 收到 190px + 底部 64px 白色渐隐，按钮 `⌄ 展开全文（还有 N 行）`；只折 reply；不记状态 |
| 图片 | 沿用 Markdown 图片预览浮层 |
| 本机路径链接 | AI 回复里的 `[文件](/abs/path)` 渲染成路径胶囊，点击调 `/api/reveal-path` 在 Finder 中定位；后端只放行任务正文 / 对话里出现过的路径，任务 worktree 已清理时回落到 `<repo>/同路径`，仍不存在则复制路径并说明 |
| 历史兼容 | 没有 sidecar 的任务对话视图退回渲染进度日志里的 `update` / `milestone` 条目，并注明是二手摘要 |

![前置声明展开：摘要行只留标签，正文只在下方出现一份](img/technical-chat/04-ack-expanded.png)

### A.7 时间口径

| 位置 | 取值 |
|---|---|
| 进度日志 `chat` 行时间 | 该轮 `say.ts`（用户开口那一刻，不是旧 update 的落盘时间） |
| `chat` 行耗时 / 对话轮次头耗时 | 轮内最后一条消息 `ts` − `say.ts`，分钟级四舍五入（9 分 32 秒 → 10 分钟）；两个视图共用 |
| 进度日志 `milestone` 行时间 | 产生它的 `reply.ts` |
| 对话 · 用户角色行 | `say.ts` |
| 对话 · AI 角色行 | `reply.ts` |
| `ack` / `beat` 折叠行 | 各自的 `ts` |

### A.8 milestone

#### A.8.1 定义

**`reply` 是「话」，`milestone` 是「物」。** milestone 记录这一轮产生了什么可回溯的产物——一个 commit、一份文档、
一张方案图。它是产物的索引，不是 reply 的摘要，一个字都不复制正文。一轮可以有 0～N 条。

#### A.8.2 来源

| 内容 | 来源 |
|---|---|
| commit | 从 `reply` 正文解析派生（不落盘）。答复里只写了 hash 没写 message 时，从任务仓库（worktree → 主仓）读 `git log -1 --format=%s`（`_git_commit_subject`，结果缓存）；仓库也查不到再退回答复首行。进度日志里手写 / 转换来的只写 hash 的 milestone 同样由 `board_detail.commit_subjects` 换成提交主题 |
| 文档 / 图片产物 | `pins note --output-doc / --output-image` 落成 `milestone` |
| 阶段结论 | AI 显式写的一句话（根因 / 决策 / 验证结果），低频 |

**边界**：`delivery` / `done` 已经表达的产物（合并提交）不重复记；手写 milestone / 旧 update / delivery 正文里已
出现的 hash 不再派生。

#### A.8.3 存量任务的进度日志收敛（`prune_progress_log`，`chat-import --prune-log`）

只动 `update`，其它事件原样保留；幂等，写回时追加一条 `maintenance` 记录删除 / 转换数量：

| 条目 | 处理 |
|---|---|
| 「用户输入」且原话与某轮 `say` 对上（首行 / 截图 / 落在该轮时间窗内）、无产物 | 删除，原文已在对话 |
| 含产物引用（图片 / 文档） | 改为 `milestone`，只留「处理」首行 + 产物块；「处理」为空时用产物文件名当标题；对话里没有的来源图片保留 |
| 含提交 hash 且对话 reply 里已有 | 删除，派生 milestone 覆盖 |
| 其余纯文字 update | 对话覆盖到该时间段（不早于第一条 `say`）时删除，否则改为 `milestone` 保留；对不上任何一轮的「用户输入」同样保留 |

### A.9 下游

| 下游 | 现在 |
|---|---|
| 侧栏「交互轮次」 | 数 sidecar 里有 `say` 的轮数（连发 / 中途追加并入同一轮）；无 sidecar 退回旧口径 |
| 父任务聚合小结 `last_note_summary(body, tid)` | 取进度日志最近一条 milestone / update 首行（「用户输入 / 处理」条目取「处理：」首行）；没有可用条目时退回 sidecar 最后一条 `reply` 首行；`pins done --summary` 显式覆盖不变 |
| 产物列表来源 / 产出 | sidecar 里 `say` 附带的图片作为来源出现；正文已引用同一文件时只累加出现次数 |
| `SKILL.md` | 不再要求 AI 手抄对话；`pins note` 只在有产出时记 `milestone`，提交写清 `**提交**：<hash> <message>` |

### A.10 删除与回收

任务删除时 `remove_chat` 同删 sidecar 与同步游标；`gc_assets` 把全部 sidecar 引用的图片当作活引用，只有任务正文和对话都
不再引用的图片才进入 `assets/.trash/`。

这一步要全量读每份 sidecar，数据量上来后单次要好几秒（p-a49e 实测 549 份对话约 2.1s），
所以看板删除（`board_remove`）只同步删任务文件与 sidecar 就返回，`gc_assets` 交给 daemon
里串行化的后台线程执行，结果记 `ui.log` 的 `asset-gc-async`；回收本来就是软删除，延后
几秒或被热重载打断都不丢数据。CLI `pins remove` 进程随命令退出，仍同步回收。

### A.11 CLI

| 命令 | 作用 |
|---|---|
| `pins chat <id> [--full]` | 终端按同一套轮次看对话 |
| `pins chat-import <id> [--dry-run] [--prune-log]` | 单任务抽取，可顺带收敛进度日志 |
| `pins chat-import --all [--prune-log]` | 全库回填 |

对话与进度配图使用隔离任务库中的虚构任务、会话 ID 和消息，源稿保存在 `img/technical-chat/src/`，可用仓库无头浏览器重新渲染。
