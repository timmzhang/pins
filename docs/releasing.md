# Pins 维护指南：发版与维护

> 创建于 2026-10-23 14:23，最后更新于 2026-12-08 15:04。

Pins 在唯一上游仓库 `timmzhang/pins` 维护，贡献分支经审查合入 main，再以版本 tag 标记源码发布。采用手工检查清单，不依赖额外同步平台或长期 dev/release 分支。

## 日常维护

普通问题通过 GitHub Issues 收集，安全问题按 [安全说明](../SECURITY.md) 私密处理。贡献准备、审查和隔离验证见 [贡献指南](../CONTRIBUTING.md)。维护者检查范围、许可、敏感信息和验证证据，确认通过后合入 main；不承诺固定响应时限或历史版本回补。

## 日常源码发版

1. 确认工作区干净，main 包含本次待交付改动。审查从上个版本以来的变化、许可与数据兼容影响，不把合并成功等同于语义验收。
2. 核对 `version.txt`、CLI `--version`、CHANGELOG 中的版本一致。将待发布条目的 Unreleased 改为真实发布日期，整理用户可理解的变化、兼容限制与恢复方法；这些改动也须审查并合入 main。
3. 在隔离环境执行 `python3 -m unittest discover -s tests`，按改动运行浏览器和相关专项。记录实际环境、通过结果及跳过项；不把未运行的 Agent 端到端或其它平台视为已验证。
4. 锁定候选 SHA、版本号、完整文件范围及验证证据，请发布负责人确认本次发布。首次公开还必须先满足下一节的专门条件。
5. 在经确认的准确提交创建注释 tag（版本号使用 `v` 前缀），推送该 tag 并以同一 tag 编写 GitHub Release 说明。发布源码，不附未经验收的二进制或 Homebrew 产物。发布前后核对远端 main、tag 指向与确认的候选一致；不要用未核对的当前 HEAD 代替候选 SHA。
6. 从干净临时目录、不使用维护者凭证，匿名 clone 并 checkout 该 tag，按 [安装说明](setup.md) 验证 CLI、隔离任务生命周期和可用的看板功能，再按同页的「卸载」章节验证用户数据保留。不要覆盖维护者自己的命令入口、Skill、hooks 或用户数据。
7. 检查 Release、tag、版本说明、贡献和安全入口对公众可访问。保留验证结果及明确的未验证环境；若失败，暂停宣布发布完成并按下节处理。

正式 tag 一经发布不移动、不覆盖。若发布过程中网络或权限失败，先核对远端已有状态，避免重复创建或把本地成功误记为远端交付成功。

## 首次公开的额外门禁

- 核对候选提交、分支、标签、许可及公开文件范围，由发布负责人确认。
- 核对当前 GitHub 功能与权限。私密漏洞报告面向公开仓库，公开前不能把尚未开放的入口记作已验证。取得公开授权后，公开并立即启用 Private Vulnerability Reporting，在仓库 Settings → Advanced Security 中核对开关，并通过 API 状态和非管理员账号确认 Security → Report a vulnerability 可进入私密报告表单；不为验收发送虚假漏洞报告。
- 验证通过后更新 [SECURITY.md](../SECURITY.md) 为正式入口说明，将此更新纳入最终版本候选，重新核对 SHA 和相应验证。若无法启用或验证，停止 tag/Release 与完成公告；先请负责人指定并确认另一条私密渠道，或决定恢复私有状态。恢复私有不能撤回已经被复制的内容。
- Issues 配置启用不等于公众可达；公开后检查普通问题入口、Issue 表单、PR 模板、文档及匿名 clone。全部检查通过后才宣布首次发布完成。

GitHub 官方参考：[配置私密漏洞报告](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository)、[研究者报告流程](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)。实际启用前重新核对平台现行行为。

## 失败处理与回退

未发布的文档和配置可通过普通审查提交修正或撤回。发现测试、匿名安装或安全渠道失败时，保留现场与证据，暂停后续发布，不隐去失败或把跳过记成通过。

已发布版本存在问题时，修复后发布新版本；在原 Release 说明中标注问题和升级方法，不重写已发布 tag。涉及用户数据时先备份，不用删除 `~/.pins/` 作为通用恢复办法。
