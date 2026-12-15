# Third-party notices

Pins 自有代码与文档采用 `LICENSE` 中的 MIT License。以下第三方组件继续适用各自许可；自有 MIT 不替代第三方的原始版权、许可或声明，也不授予第三方品牌图标的使用权。

## 源码资源

源码运行使用用户自行提供的 Python 解释器。当前仓库保留的本地运行资源包括 Mermaid 11.16.0（`assets/vendor/mermaid-11.16.0.min.js`，许可见 `licenses/Mermaid-LICENSE.txt`）和 PDF.js 资源。

Mermaid 固定发布包：[mermaid-11.16.0.tgz](https://registry.npmjs.org/mermaid/-/mermaid-11.16.0.tgz)。本地 JS 与该包的 `dist/mermaid.min.js` 字节一致，两份本地 Mermaid 许可与包内 `LICENSE` 字节一致。包完整性：`sha512-Zvm3kbstgdpvIJPPItlL7fppIZ3kibvc1oZIGxdvk9t6UFz6flv+Jw7FtRGKwfcI8OckmH04LqG6LlS6X4B1pA==`。

Mermaid bundle 自带的第三方声明保留在 JS 尾部，不应在复制或处理文件时剥除。另依据同一固定发布包的 `dist/mermaid.min.js.map`，识别出实际内嵌的 54 个依赖包、59 个包版本（含多版本依赖）；全部固定 npm 发布包均已校验完整性，其原始许可/声明全文汇集在 `licenses/Mermaid-bundled-LICENSES.txt`。每段记录准确版本、原始包 URL 和完整性摘要，保留各自版权人。DOMPurify 保留上游双许可原文，其余组件按各自 MIT、BSD-3-Clause 或 ISC 原文保留，不统一改为 Pins 的 MIT。

这份清单按实际 bundle 的 source map 生成，不把 Mermaid 开发依赖或未内嵌的运行依赖列为随附组件。

PDF 阅读资源位于 `assets/vendor/pdfjs-6.3.289/`；版本及原始来源见该目录的 `README.md`。许可索引如下：

| 组件 | 许可路径（相对 `assets/vendor/pdfjs-6.3.289/`） |
|---|---|
| PDF.js 6.3.289 | `LICENSE`（Apache-2.0） |
| CMaps | `cmaps/LICENSE` |
| ICC profiles | `iccs/LICENSE` |
| Foxit / Liberation 标准字体 | `standard_fonts/LICENSE_FOXIT`、`standard_fonts/LICENSE_LIBERATION` |
| JBIG2 及 PDF.js 适配 | `wasm/LICENSE_JBIG2`、`wasm/LICENSE_PDFJS_JBIG2` |
| OpenJPEG 及适配 | `wasm/LICENSE_OPENJPEG`、`wasm/LICENSE_PDFJS_OPENJPEG` |
| QCMS 及适配 | `wasm/LICENSE_QCMS`、`wasm/LICENSE_PDFJS_QCMS` |
| QuickJS 及 PDF.js 适配 | `wasm/LICENSE_QUICKJS`、`wasm/LICENSE_PDFJS_QUICKJS`（MIT） |

PDF.js viewer CSS 作容器作用域适配，补齐 QuickJS 上游原文许可，其余运行资源与许可按供应目录说明保留。2026-10-22 重新下载固定 npm 包并验证 README 中的 sha512：按 `build/`、`web/` 的路径映射后，286 个原始文件字节一致；CSS 仅增加修改说明及 `.doc-pdf-container` 外层作用域，并将 `:root` 改为 `&`；两份补充 QuickJS 许可与 README 所列固定上游 commit 原文字节一致。上游包未包含名为 NOTICE 的文件。

## 保留的历史许可材料

`licenses/` 中 Python、OpenSSL、PyInstaller 与 XZ 的原始文本来自旧二进制构建使用的组件，保留原件以供追溯；它们不表示当前源码附带 Python Framework、bootloader 或这些动态库。第三方许可独立授予的权利保持不变。

## 工具名称与标识

Claude、Codex、TRAE、Antigravity 及其标识归各自权利人所有，仅用于识别用户选择的工具，不表示这些厂商为 Pins 背书或与 Pins 存在合作关系。

当前仓库的四张工具 PNG（`assets/cli-icons/claude.png`、`codex.png`、`trae.png`、`agy.png`）中，前三张原始下载来源未知，`agy.png` 导出自本机 macOS `Antigravity.app` 图标资源；Git 记录均未附再分发授权材料。四张图标及其现有引用保留，用于识别对应工具；其使用、再分发依据未登记为已核验。品牌名称的归属说明不构成图标授权，自有 MIT 也不适用于这些品牌图形。含相同图形的文档配图适用相同的权利边界。

核查入口：[Anthropic Trademark Guidelines](https://www.anthropic.com/legal/trademark-guidelines)、[Claude Code 法律说明](https://code.claude.com/docs/en/legal-and-compliance)、[OpenAI Design Guidelines](https://openai.com/brand/)、[TRAE 服务条款](https://www.trae.ai/terms-of-service)。Anthropic 对标识使用要求事先批准；OpenAI 的使用许可受其品牌条款约束，并非可转授的 MIT 许可；本轮未取得 TRAE 条款的可核验相关正文。以上入口不代表已取得本项目所需许可。

## 原始来源

- [Python 3.13 许可说明](https://docs.python.org/3.13/license.html)
- [Python 3.13.15 macOS 构建配方](https://github.com/python/cpython/blob/v3.13.15/Mac/BuildScript/build-installer.py)
- [PyInstaller 许可与 bootloader 例外](https://pyinstaller.org/en/stable/license.html)
- [OpenSSL 3.0.21 许可](https://github.com/openssl/openssl/blob/openssl-3.0.21/LICENSE.txt)
- [XZ 5.2.3 许可](https://github.com/tukaani-project/xz/blob/v5.2.3/COPYING)

`licenses/` 的 Python 文本来自旧构建使用的官方 3.13.15 安装包，PyInstaller 文本来自固定的 6.22.3 wheel，Mermaid 文本保留仓库现有原件，其余来自上述固定版本的官方仓库。
