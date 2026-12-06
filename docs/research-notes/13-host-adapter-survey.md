# 13 · 三宿主集成面核实：Trae / Codex / Hermes

> 核实方式：逐宿主 `web_fetch` 打开官方文档、GitHub 仓库/API、npm registry、官方帮助中心，逐个事实给 URL 与核实状态。核实状态约定：
> - ✅ **已打开核实**：本调研直接抓取该 URL 并读到原文/元数据。
> - ⚠️ **二手转述**：内容来自可信二手来源或搜索引擎返回的官方页面片段，本调研未能直接打开该页面全文。
> - ❌ **查无出处/查无此物**：宣称的出处不存在（HTTP 404）或官方文档无该机制。
> 抓取时间：2026-12-01（Asia/Shanghai）。
>
> 结论速览：**Codex 是唯一"五件事都有官方机制、可无源码改动接入"的宿主**（MCP + TypeScript/Python/Rust SDK + `codex exec` headless + `app-server` 协议 + AGENTS.md/`config.toml`，Apache-2.0）。**Trae 只有 MCP 工具注册一条官方可核实通道**，事件捕获/上下文注入/LLM/持久化均无官方文档化机制；网传"Trae 插件 SDK / Trae 开源版"经核实**不存在**（`github.com/bytedance/trae-opensource` 与 `@volcengine/trae-plugin-sdk` 均 404）。**Hermes 在项目文档里未定义**，最可能的宿主是 Nous Research 的 **Hermes Agent**（真实 agent 运行时，MIT，有 CLI/Desktop/MCP/ACP/Python SDK），但"Hermes"同时是 Nous 的**模型系列**（模型≠宿主），故 Hermes 一节只能给出候选与歧义说明，不强行指定。

---

## 背景：HostAdapter SPI 需要宿主提供的五件事

来自 [`dsh/python/reasoning_memory_core/host_adapter.py`](../../dsh/python/reasoning_memory_core/host_adapter.py) 的 `HostAdapter` Protocol，五个方法是本调研的核对口径：

| # | SPI 方法 | 语义 |
|---|---|---|
| ① | `normalize_events(raw_events)` | 事件捕获：把宿主原始 agent/工具事件流归一化为 `{stepIndex,text,kind?,source?}` |
| ② | `inject_context(text)` | 上下文注入：向活动 agent 会话追加文本 |
| ③ | `register_tool(name, schema, handler)` | 工具注册：注册一个模型可见工具 |
| ④ | `persist/load/list_keys` | 持久化存储：按 `collection/key` 存取 |
| ⑤ | `call_llm(prompt)` | 可选 LLM 调用（仅 `proposeBy='llm'` 需要，规则路径不需要） |

---

## 1. Trae（字节跳动 AI IDE）

### 1.1 官方出处（本调研实际打开）

| 出处 | 状态 | 说明 |
|---|---|---|
| [Trae 官方文档 MCP 概览](https://docs.trae.ai/ide/model-context-protocol) | ✅ 存在（HTTP 200） | 页面为 JS 渲染，正文被截断，仅确认该页面存在、标题为 "MCP overview"。 |
| [Trae 文档「添加 MCP Server」](https://docs.trae.ai/ide/add-mcp-servers) | ⚠️ 搜索片段 | 项目级 MCP：项目根目录 `.trae/mcp.json`。 |
| [Trae 文档 MCP 概览（中文镜像 docs.trae.cn）](https://docs.trae.cn/ide_model-context-protocol.md) | ⚠️ 搜索片段 | "TRAE 支持以下两类 MCP Server"：stdio（本地）、HTTP（SSE / Streamable HTTP，本地/远程）。 |
| [TRAE CN 官方论坛 FAQ（MCP 工具）](https://forum.trae.cn/t/topic/65/3) | ⚠️ 搜索片段 | 官方账号 "TRAE_小菠"："MCP Server 支持三种传输类型：stdio、SSE、Streamable HTTP"。 |
| [火山引擎 TRAE CN 文档 · MCP](https://docs.volcengine.com/docs/trae-cn/model-context-protocol) | ✅ 存在（HTTP 200） | JS 渲染，正文显示 "This page in your local language is currently not available"，仅确认该文档条目存在（挂在「成员个人设置」下）。 |
| [`github.com/bytedance/trae-opensource`](https://api.github.com/repos/bytedance/trae-opensource) | ❌ HTTP 404 | **不存在**。 |
| [`@volcengine/trae-plugin-sdk`（npm）](https://registry.npmjs.org/@volcengine/trae-plugin-sdk) | ❌ HTTP 404 | **不存在**。 |

### 1.2 可用集成机制（五件事各对应什么）

**工具注册 ③ —— 唯一官方可核实的通道是 MCP。** Trae 作为 MCP 客户端，Agent 可调用 MCP Server 提供的工具；传输类型为 stdio / SSE / Streamable HTTP；项目级配置在 `.trae/mcp.json`，全局在 IDE 设置。出处见 1.1 表。这是 Trae 与 `register_tool` 之间**唯一有官方文档**的映射（通过"写一个 MCP Server"实现，而非原生插件 SDK）。

**事件捕获 ① —— 未核实，官方文档未发现 agent/tool 事件流接口。** Trae 官方文档（docs.trae.ai 目录结构）没有面向开发者的 agent 事件/会话钩子文档。社区反馈佐证（⚠️ 二手）：[forum.trae.cn/t/topic/19862](https://forum.trae.cn/t/topic/19862/2) 有用户请求"开放任务对话流监控、token 用量"等 API，并称"现在貌似没有办法做插件开发，只能用 vscode 插件……没有官方 API，走的是实时拦截 TRAE 日志的野路子"。**不能据此断言 Trae 存在或不存在事件流 API，只能标"官方未文档化、未核实"。**

**上下文注入 ② —— 未核实。** 未发现 Trae 官方文档提供"向活动 agent 会话程序化注入文本"的接口。MCP 协议本身不提供向宿主会话注入上下文的机制（MCP 是工具调用协议，方向相反）。

**持久化存储 ④ —— 未核实。** Trae 官方文档未提供面向第三方集成的跨会话存储接口。若走 MCP 路线，持久化落在 MCP Server 自己的进程/文件里，与 Trae 无关。

**LLM 调用 ⑤ —— 未核实。** Trae 内置模型（豆包/DeepSeek/GPT/Claude 等）未发现公开的程序化调用 API。

**插件/扩展 SDK —— 未核实，且网络流传的"官方插件 SDK"出处查无此物。** 多篇火山引擎博客文章（如 [《TRAE云上专享版自定义插件开发》](https://www.volcengine.com/article/2838715)、[《TRAE版本功能对比及开源版自定义开发实操指南》](https://www.volcengine.com/article/2838985)）声称存在 "TRAE 插件 SDK（Node v1.2.0 / Python v1.1.0）"、"`github.com/bytedance/trae-opensource`"、"`@volcengine/trae-plugin-sdk`"。本调研逐一核实：**该 GitHub 仓库与 npm 包均 404 不存在**（见 1.1），且这些文章为个人署名的营销博客、含大量无法复核的"37%/20%/1000QPS"等精确数字，**不可作为事实来源**。Trae 是 VS Code/Code OSS 的 fork（⚠️ 二手，[The Register 2025-07-28](https://www.theregister.com/2025/07/28/bytedance_trae_telemetry/)、[Visual Studio Magazine 2025-01-27](https://visualstudiomagazine.com/articles/2025/01/27/ai-powered-trae-ide-ships.aspx)），因此 VS Code 扩展 API"大概率可用"，但**没有官方文档确认、没有官方插件 SDK**，标"未核实"。

### 1.3 许可

未核实。Trae 本体是闭源产品；作为 VS Code fork 的派生部分适用 VS Code 的 MIT 许可（⚠️ 二手推断，未找到 Trae 官方开源仓库与官方许可声明）。**Trae 不提供可核实的官方开源许可证。**

### 1.4 HostAdapter SPI 五件事 → Trae 映射表

| SPI | Trae 官方机制 | 出处 | 结论 |
|---|---|---|---|
| ① 事件捕获 `normalize_events` | 未发现官方 agent/tool 事件流 API | — | 未核实/不存在（官方未文档化） |
| ② 上下文注入 `inject_context` | 未发现官方接口 | — | 未核实/不存在 |
| ③ 工具注册 `register_tool` | **MCP**（stdio/SSE/Streamable HTTP，`.trae/mcp.json`） | docs.trae.ai/ide/model-context-protocol | ✅ 可对应（经 MCP Server） |
| ④ 持久化 `persist/load/list_keys` | 未发现官方存储接口 | — | 未核实/不存在（须自建存储） |
| ⑤ LLM `call_llm` | 未发现公开模型调用 API | — | 未核实/不存在 |

---

## 2. Codex（OpenAI Codex CLI，`openai/codex`）

### 2.1 官方出处（本调研实际打开）

| 出处 | 状态 | 关键事实 |
|---|---|---|
| [GitHub API `openai/codex`](https://api.github.com/repos/openai/codex) | ✅ | description "Lightweight coding agent that runs in your terminal"；language **Rust**（codex-rs 已是主线）；license **Apache-2.0**；default_branch `main`。 |
| [README.md（base64 解码）](https://github.com/openai/codex/blob/main/README.md) | ✅ | 安装 `npm install -g @openai/codex` / `brew install --cask codex`；文档指向 https://developers.openai.com/codex；"licensed under the Apache-2.0 License"。 |
| [npm `@openai/codex`](https://registry.npmjs.org/@openai/codex) | ✅ | license Apache-2.0；bin `codex`；latest `0.172.0`。 |
| [仓库 `docs/` 目录](https://github.com/openai/codex/tree/main/docs) | ✅ | 现有 `config.md`、`exec.md`、`agents_md.md`、`execpolicy.md`、`sandbox.md`、`skills.md`、`slash_commands.md`（均为指向 developers.openai.com 的指针文件）。 |
| [`docs/config.md`（解码）](https://github.com/openai/codex/blob/main/docs/config.md) | ✅ | 指向 `config-basic/config-advanced/config-reference`；并记录 `allow_managed_hooks_only`（Lifecycle hooks，`requirements.toml`）。 |
| [`docs/exec.md`（解码）](https://github.com/openai/codex/blob/main/docs/exec.md) | ✅ | "Non-interactive mode" → developers.openai.com/codex/noninteractive（即 `codex exec`）。 |
| [`docs/agents_md.md`（解码）](https://github.com/openai/codex/blob/main/docs/agents_md.md) | ✅ | "AGENTS.md" → developers.openai.com/codex/guides/agents-md。 |
| [`docs/execpolicy.md`（解码）](https://github.com/openai/codex/blob/main/docs/execpolicy.md) | ✅ | "Execution policy" → developers.openai.com/codex/exec-policy。 |
| [`docs/sandbox.md`（解码）](https://github.com/openai/codex/blob/main/docs/sandbox.md) | ✅ | "Sandbox & approvals" → developers.openai.com/codex/security。 |
| [`codex-rs/` 工作区](https://github.com/openai/codex/tree/main/codex-rs) | ✅ | 多 crate：`protocol`、`app-server`、`app-server-protocol`、`thread-store`、`rmcp-client`、`tools`、`skills`、`sandboxing`、`tui` 等。 |
| [`codex-rs/protocol/README.md`（解码）](https://github.com/openai/codex/blob/main/codex-rs/protocol/README.md) | ✅ | "defines the 'types' for the protocol used by Codex CLI … internal types (codex-core ↔ codex-tui) + **external types used with `codex app-server`**"。 |
| [`codex-rs/thread-manager-sample/README.md`（解码）](https://github.com/openai/codex/blob/main/codex-rs/thread-manager-sample/README.md) | ✅ | "starts a Codex thread with `ThreadManager` from **`codex-core-api`**, submits a single user turn, and prints the final assistant message"（Rust SDK 示例）。 |
| [OpenAI 帮助中心：Using Daybreak in Codex CLI](https://help.openai.com/en/articles/20001607-using-daybreak-in-codex-cli) | ✅ | TS SDK `import { Codex } from "@openai/codex-sdk"`（`new Codex({config})` → `codex.startThread()` → `thread.run()` → `result.finalResponse`）；Python SDK `from openai_codex.client import CodexClient`（`initialize/thread_start/turn_start/wait_for_turn_completed`）；headless `codex exec -c daybreak=true "..."`；配置 `~/.codex/config.toml`（或 `$CODEX_HOME/config.toml`），含 `[model_providers.<id>]`、`[features]`、`model_catalog_json`；另有 `@openai/codex-security`。 |

### 2.2 可用集成机制（五件事各对应什么）

**事件捕获 ① —— `codex app-server` 外部协议 + 协议 crate。** codex-rs `protocol` crate 定义了 "external types used with `codex app-server`"（✅ 上文），即 IDE/外部程序通过 app-server JSON-RPC 协议驱动 Codex 并接收回合事件；协议层含 `InitEvent`、`ExecApproval`（shell 命令审批）、`PatchApproval`（文件补丁审批）等事件类型（⚠️ 二手，来自 [DeepWiki 对 codex-rs/protocol.rs 的索引](https://deepwiki.com/openai/codex/2.1-agent-system-and-session-management)，字段级细节未逐条核实）。headless 侧 `codex exec` 提供非交互式执行（✅）。

**上下文注入 ② —— AGENTS.md + `config.toml` + SDK 会话构造。** AGENTS.md 是官方文档化的仓库/项目指令注入机制（✅ `docs/agents_md.md`）；`config.toml` 提供模型/提供商/特性配置（✅ Daybreak 文章、`docs/config.md`）；SDK 的 `thread.run(prompt)` 可编程构造会话输入（✅ Daybreak 文章 TS 示例）。"向活动会话追加文本"的步级注入位置与预算，官方文档是否精确承诺，**未核实**（developers.openai.com 本调研 403）。

**工具注册 ③ —— MCP + Skills + 内置工具。** `~/.codex/config.toml` 的 `mcp_servers` 段注册 MCP Server（⚠️ 二手：搜索引擎返回的 [官方 README 历史版本](https://github.com/openai/codex/tree/1930ee720ac4c8873d68c1b046de055755369332) 片段 "configured … `mcp_servers` section in `~/.codex/config.toml`"，字段名 `command/args/env`）；codex-rs `rmcp-client` crate 佐证 MCP 客户端为官方组件（✅ 目录列表）；另有 `skills`（✅ `codex-rs/skills` + `docs/skills.md`）。工具 schema 是否兼容 JSON Schema 未逐字核实。

**持久化 ④ —— `thread-store` + 会话存储。** codex-rs `thread-store` crate 存在（✅ 目录列表）；会话/线程落盘机制（rollout/session 文件）在官方文档的具体路径**未核实**。

**LLM ⑤ —— `config.toml` 的 `model_providers` + 模型选择。** `[model_providers.<id>]`（含 `base_url`、`env_key` 等，⚠️ 字段级细节以官方 config-reference 为准，本调研 403 未能打开）与模型选择（Daybreak 文章确认 `-c` 覆盖与模型目录）✅。

**SDK（可编程性）—— 三套官方 SDK。** ① TypeScript：`@openai/codex-sdk`（✅ Daybreak 文章）；② Python：`openai-codex`（✅ Daybreak 文章，`from openai_codex.client import CodexClient`）；③ Rust：`codex-core-api` 的 `ThreadManager`（✅ thread-manager-sample）。另保留旧 JS CLI 包 `@openai/codex`（✅ npm）。审批：`docs/execpolicy.md`（Execution policy）与 `docs/sandbox.md`（Sandbox & approvals）确认存在官方"执行策略/审批"与"沙箱"机制（✅），但 `approval_policy` 字段的确切取值**未核实**（developers.openai.com 403）。

### 2.3 许可

**Apache-2.0**。✅ [GitHub API license 字段](https://api.github.com/repos/openai/codex) 与 [npm `@openai/codex` license 字段](https://registry.npmjs.org/@openai/codex) 均返回 Apache-2.0；README 亦写明 "licensed under the Apache-2.0 License"。

### 2.4 HostAdapter SPI 五件事 → Codex 映射表

| SPI | Codex 官方机制 | 出处 | 结论 |
|---|---|---|---|
| ① 事件捕获 `normalize_events` | `codex app-server` 外部协议类型（protocol crate）；`codex exec` headless | codex-rs/protocol/README、docs/exec.md | ✅ 可对应 |
| ② 上下文注入 `inject_context` | AGENTS.md + `config.toml` + SDK `thread.run()` | docs/agents_md.md、config 文档、Daybreak 文章 | ✅ 可对应（步级位置/预算细节未核实） |
| ③ 工具注册 `register_tool` | MCP（`mcp_servers`）+ Skills | README 历史版、codex-rs/rmcp-client、codex-rs/skills | ✅ 可对应 |
| ④ 持久化 `persist/load/list_keys` | `thread-store`（会话落盘） | codex-rs/thread-store（目录列表） | ⚠️ 机制存在，落盘路径/接口未核实 |
| ⑤ LLM `call_llm` | `model_providers` + 模型选择 | Daybreak 文章、docs/config.md | ✅ 可对应 |

---

## 3. Hermes（指代待核实）

### 3.1 项目语境中的歧义

项目文档**从未定义 "Hermes" 具体指哪个产品**。证据：

- [`docs/research-report-causal-trajectory-reuse.md` §4.5](../../docs/research-report-causal-trajectory-reuse.md#L183) 仅把它与 Trae、Codex 并列称"宿主"（"Trae、Codex、Hermes 共用核心"），无出处、无链接。
- [`hermes/HOST_NOTES.md`](../../hermes/HOST_NOTES.md) 自己声明："本项目里的 'Hermes' 是研究报告 §4.5 所提的第三个宿主；其确切的 SDK/插件机制需以实际宿主为准核验，本文不预设任何具体 API。"
- 同一项目其它文档又把四个宿主写作 "GPT/Claude/DSH/Trae"（[`docs/step1-r1-dsh-plugin-design.md`](../../docs/step1-r1-dsh-plugin-design.md) §1.3）或 "GPT/Claude/DSH/Trae"（[`docs/experiment-design.md`](../../docs/experiment-design.md) E1.2），与 §4.5 的 "Trae/Codex/Hermes" 不一致——进一步说明 "Hermes" 未被统一定义。

**结论：无法从项目文档确定 "Hermes" 是哪个公开产品；本节只列候选，不强行指定。**

### 3.2 候选

| 候选 | 是什么 | 是"宿主"吗 | 出处 |
|---|---|---|---|
| **Hermes Agent（Nous Research）** | 个人 agent 运行时：CLI + Desktop + 消息平台（Telegram/Discord/Slack/…）+ MCP + ACP + 持久记忆 + 沙箱 | **是**（最符合"宿主"） | [官网](https://hermes-agent.nousresearch.com/) ✅；[GitHub `NousResearch/hermes-agent`](https://api.github.com/repos/NousResearch/hermes-agent) ✅（MIT，Python） |
| **Nous Research Hermes 模型系列**（Hermes 1/2/3/4、Hermes-4-70B/405B/14B、Hermes-4.3） | 微调 LLM 权重 | **否**（是模型，不是宿主） | [Nous Research releases](https://nousresearch.com/releases) ⚠️ 二手 |
| 其它同名框架（若干 GitHub 上的 "hermes" agent 脚手架） | 良莠不齐 | 不确定 | 未逐一核实 |

> 说明：Nous Research 的 "Hermes" 一词同时覆盖**模型系列**与 **Hermes Agent 运行时**两件事，容易混淆。把 §4.5 的 "Hermes" 当作"宿主"时，唯一自洽的解释是 **Hermes Agent**；但它与 Trae（IDE）、Codex（CLI 编码代理）并非同一品类（Hermes Agent 是通用个人 agent，编码只是其中一面），这也是 §4.5 把三者并列的隐患之一（见 §6）。

### 3.3 Hermes Agent 的可用集成机制（按此候选调研，五件事各对应什么）

官方出处（本调研实际打开）：

| 出处 | 状态 | 关键事实 |
|---|---|---|
| [官网](https://hermes-agent.nousresearch.com/) | ✅ | "Hermes AI Agent by Nous Research"；终端安装 `curl install.sh`；Desktop（Win/Mac/Linux）；功能：消息平台、持久记忆、调度自动化、子代理、沙箱（local/Docker/SSH/Singularity/Modal）、Web 搜索。 |
| [GitHub API `NousResearch/hermes-agent`](https://api.github.com/repos/NousResearch/hermes-agent) | ✅ | description "The agent that grows with you"；license **MIT**；language Python；homepage hermes-agent.nousresearch.com。 |
| [文档：MCP](https://hermes-agent.nousresearch.com/docs/user-guide/features/mcp) | ✅ | `mcp_servers` 在 `~/.hermes/config.yaml`；stdio（`command/args/env`）与 HTTP（`url/headers`）；OAuth 2.1、mTLS、按服务器工具过滤、`events` 标志（"experimental MCP events tools"）、`hermes mcp add/install/configure`；`hermes import-agent claude-code`。 |
| [文档：ACP Host Integration](https://hermes-agent.nousresearch.com/docs/user-guide/features/acp) | ✅ | `hermes acp` 以 **ACP server** 走 stdio JSON-RPC；暴露 **chat messages、tool activity、file diffs、terminal commands、approval prompts、streamed thinking/response chunks**；`~/.hermes/config.yaml` / `.env` / `skills/` / `state.db`；approvals（`approvals.mode`、`approvals.timeout` 默认 300s，allow_once/allow_session/allow_always/deny）；会话可 list/load/resume/fork。 |

**事件捕获 ① —— ACP 协议（✅）。** `hermes acp` 暴露的 ACP 事件流覆盖 chat/tool/diff/terminal/approval/thinking，正是 `normalize_events` 需要的原始事件面。

**上下文注入 ② —— 会话构造 + 自身即 agent。** Hermes Agent 本身是 agent（不是"宿主内的插件"），"注入上下文"语义上变为"把文本交给 Hermes 的会话"（ACP 的 `session/new`、CLI、消息平台），✅ 机制存在；但与 DSH/Trae 里"宿主跑 agent、插件旁路注入"的拓扑不同。

**工具注册 ③ —— MCP + Skills + 插件 toolsets（✅）。** `mcp_servers`（stdio/HTTP/OAuth）、`~/.hermes/skills/`、插件 toolsets（`platform_toolsets`、`agent.disabled_toolsets`）。

**持久化 ④ —— `~/.hermes/state.db` + 会话库（✅）。** 会话持久化、可 list/load/resume/fork。

**LLM ⑤ —— 多提供商 + 模型选择（✅）。** `~/.hermes/.env` / `config.yaml` 配 provider，`hermes model` 选择，200+ 模型（官网/ACP 文档的 model picker）。

### 3.4 许可（Hermes Agent）

**MIT**。✅ [GitHub API license 字段](https://api.github.com/repos/NousResearch/hermes-agent) = MIT；文档页脚 "MIT License"。

### 3.5 HostAdapter SPI 五件事 → Hermes Agent 映射表

| SPI | Hermes Agent 官方机制 | 出处 | 结论 |
|---|---|---|---|
| ① 事件捕获 `normalize_events` | ACP（chat/tool/diff/terminal/approval/thinking 事件流） | docs/user-guide/features/acp | ✅ 可对应 |
| ② 上下文注入 `inject_context` | 会话构造（ACP `session/new`、CLI、消息平台） | docs/user-guide/features/acp | ✅ 可对应（拓扑与 DSH 不同） |
| ③ 工具注册 `register_tool` | MCP（`mcp_servers`）+ Skills + 插件 toolsets | docs/user-guide/features/mcp | ✅ 可对应 |
| ④ 持久化 `persist/load/list_keys` | `~/.hermes/state.db` + 会话库（list/load/resume/fork） | docs/user-guide/features/acp | ✅ 可对应 |
| ⑤ LLM `call_llm` | 多 provider + `hermes model` | 官网 + docs（model picker） | ✅ 可对应 |

---

## 4. 接入可行性结论

1. **Codex —— 唯一"五件事都有官方机制、可无源码改动接入"的宿主。** 事件（`app-server` 协议 + `codex exec`）、注入（AGENTS.md/`config.toml`/SDK）、工具（MCP + Skills）、存储（`thread-store`）、LLM（`model_providers`）各有官方通道，且提供 TS/Python/Rust 三套 SDK，Apache-2.0 无许可障碍。适配器最可能走 **MCP Server + `codex exec`/SDK 驱动** 的组合。

2. **Trae —— 只能无源码改动接入"工具注册"一项（经 MCP）。** 事件捕获、上下文注入、持久化、LLM 调用均无官方文档化机制，**需等待 Trae 官方开放 SDK/事件 API**，或走 VS Code 扩展 API 这条**非官方、未文档化**的路径（且 Trae 的 agent 会话未必暴露给 VS Code 扩展）。网传"Trae 插件 SDK/开源版"经核实**不存在**，不得作为接入依据。

3. **Hermes —— 是"真实宿主"还是"模型"取决于指代，无法在项目文档内确定。** 若指 Nous Research **Hermes Agent**，则它是 MIT 许可的真实 agent 运行时，五件事在 MCP/ACP/CLI/state.db 上**全部可对应、可无源码改动接入**；若指 **Hermes 模型系列**，则**根本是模型而非宿主**，不能作为 HostAdapter 宿主。**在项目文档给出 Hermes 的准确定义前，不应把 `hermes/` 适配器写成"已接入某宿主"。**

---

## 5. 待核实清单

按宿主列，未在本轮打开全文/字段级核实的项：

**Trae**
- [ ] `docs.trae.ai/ide/model-context-protocol` 全文（本轮仅确认页面存在，传输类型/`.trae/mcp.json` 结构来自中文镜像与官方论坛 FAQ 的搜索片段）。
- [ ] Trae 是否提供任何 agent 事件/会话钩子（官方渠道逐一确认；目前只有社区"无官方 API"的二手说法）。
- [ ] Trae 是否提供向活动 agent 会话注入文本的官方接口。
- [ ] Trae 内置模型的程序化调用接口（是否存在、是否企业版专有）。
- [ ] Trae 对 VS Code 扩展（`workspaceState`/`globalState`/extension API）的兼容性与许可声明。

**Codex**
- [ ] `developers.openai.com/codex/config-reference`（本调研 403）：`mcp_servers`、`model_providers`、`approval_policy`、`sandbox_mode` 等字段的**确切键名与取值**。
- [ ] `approval_policy` 精确取值（on-request / on-failure / never 等，二手来源见之，未核实）。
- [ ] `codex app-server` 协议的事件类型清单与 JSON-RPC 方法签名（本轮只核实到 protocol crate 声明"external types"，字段级靠 DeepWiki 二手索引）。
- [ ] 会话/线程落盘的官方路径与格式（`thread-store` crate 存在，但官方文档化的目录/JSON 结构未核实）。

**Hermes**
- [ ] 项目文档对 "Hermes" 的**正式定义**（目前 §4.5 无出处，`hermes/HOST_NOTES.md` 自认未定义）。
- [ ] 若采用 Hermes Agent 假设：ACP 协议的事件 schema 字段级细节（`acp-internals` 文档）与本调研未打开部分（docs/developer-guide/acp-internals、tools-runtime、provider-runtime）。

**跨宿主（通用）**
- [ ] 三个宿主的工具 schema 是否都接受 JSON Schema（`register_tool(name, schema, handler)` 的 `schema` 参数兼容性）；本轮未逐宿主核实 schema 方言。
- [ ] 三个宿主的"步级上下文注入位置与 token 预算"是否可程序化控制（研究报告 §4.5 要求记录注入位置/预算）。

---

## 6. 与 `docs/research-report` §4.5 已有假设的差异

§4.5（[原文](../../docs/research-report-causal-trajectory-reuse.md#L183-L197)）的假设与本调研核实的差异：

| §4.5 隐含假设 | 本调研核实结果 |
|---|---|
| "Trae / Codex / Hermes 事件与工具接口" —— 默认三者都有事件面与工具面 | **不成立**。Trae 只有工具面（MCP），无官方事件面；Codex 两者都有；Hermes 指代未定（Hermes Agent 有，模型系列则两者皆无）。 |
| 三个宿主都"能接同一份 Python 核心，宿主差异只在薄适配层" | **部分成立，但接入难度极不对称**。Codex/Hermes Agent 有 SDK/协议可薄适配；Trae 五件事里四件缺官方机制，薄适配无从下手。 |
| 默认三宿主提供可用的"插件/工具注册、事件捕获、上下文注入、结果回调、存储接口"（§4.5 明确说"不假定三个宿主具备相同 API"） | 调研确认这份保守假设正确：**三者 API 面完全不同，且 Trae 大部分为空**。§4.5 的"不假定"应升级为"已核实 Trae 缺 4/5"。 |
| "Hermes" 是确定的第三个宿主 | **未定义**。§4.5 无出处；`hermes/` 目录自认未预设 API。且"Hermes"有"模型 vs 宿主"歧义，模型系列不能作宿主。 |
| 与项目其它文档一致 | **不一致**。§4.5 说 "Trae/Codex/Hermes"，而 `step1`/`experiment-design` 写 "GPT/Claude/DSH/Trae"；三宿主清单在项目内部未对齐。 |

**给 §4.5 的最低限度修订建议（不改因果方法，只改宿主事实表述）：**
- Trae：由"待核实的三个宿主之一"改为"仅 MCP 工具注册可核实；事件/注入/存储/LLM 无官方机制，接入前需等待官方 SDK 或明确走 VS Code 扩展非官方路径"。
- Codex：可标注为"唯一五件事全有官方通道的宿主（MCP + SDK + app-server + AGENTS.md + config.toml）"。
- Hermes：注明"指代待定；若为 Nous Research Hermes Agent 则五件事可对应（MIT），若为 Hermes 模型系列则非宿主"。
- 三宿主清单与 `step1`/`experiment-design` 的 "GPT/Claude/DSH/Trae" 对齐或显式说明差异，避免同一报告内宿主集合自相矛盾。

---

## 附：本轮抓取的权威出处清单（URL 汇总）

**Trae**
- https://docs.trae.ai/ide/model-context-protocol
- https://docs.trae.ai/ide/add-mcp-servers
- https://docs.trae.cn/ide_model-context-protocol.md
- https://forum.trae.cn/t/topic/65/3
- https://docs.volcengine.com/docs/trae-cn/model-context-protocol
- https://forum.trae.cn/t/topic/19862/2
- https://www.theregister.com/2025/07/28/bytedance_trae_telemetry/
- https://visualstudiomagazine.com/articles/2025/01/27/ai-powered-trae-ide-ships.aspx
- https://api.github.com/repos/bytedance/trae-opensource （404）
- https://registry.npmjs.org/@volcengine/trae-plugin-sdk （404）

**Codex**
- https://api.github.com/repos/openai/codex
- https://github.com/openai/codex/blob/main/README.md
- https://github.com/openai/codex/tree/main/docs
- https://github.com/openai/codex/tree/main/codex-rs
- https://github.com/openai/codex/blob/main/codex-rs/protocol/README.md
- https://github.com/openai/codex/blob/main/codex-rs/thread-manager-sample/README.md
- https://registry.npmjs.org/@openai/codex
- https://help.openai.com/en/articles/20001607-using-daybreak-in-codex-cli

**Hermes**
- https://hermes-agent.nousresearch.com/
- https://api.github.com/repos/NousResearch/hermes-agent
- https://hermes-agent.nousresearch.com/docs/user-guide/features/mcp
- https://hermes-agent.nousresearch.com/docs/user-guide/features/acp
- https://nousresearch.com/releases
