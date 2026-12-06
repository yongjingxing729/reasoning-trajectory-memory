# Hermes 适配器 · 待核验清单

本目录是第三宿主 Hermes 的**薄适配器脚手架**，复用 `dsh/python/reasoning_memory_core/` 的同一份因果核心。**尚未接入 Hermes 真实 SDK，也未在 Hermes 上运行过**。

> 注：本项目里的 "Hermes" 是研究报告 §4.5 所提的第三个宿主；其确切的 SDK/插件机制需以实际宿主为准核验，本文不预设任何具体 API。

## 需调研/核验的宿主能力

| # | 能力 | 核心需要 | 核验点（以 Hermes 实际 SDK 为准） |
|---|---|---|---|
| 1 | 事件捕获 | `normalize_events` | Hermes 的 agent/tool 事件结构；工具调用/结果/状态观察字段 |
| 2 | 上下文注入 | `inject_context` | Hermes 是否支持程序化注入；位置与预算 |
| 3 | 工具注册 | `register_tool` | Hermes 的插件/工具注册机制；schema 兼容性 |
| 4 | 持久化 | `persist/load/list_keys` | Hermes 的存储接口；跨会话语义 |
| 5 | LLM | `call_llm` | Hermes 的模型调用接口（仅 `proposeBy='llm'` 需要） |
| 6 | 版本与配置 | — | 记录 core_version/schema_version/adapter_version |

## 诚实边界

- `adapter.py` 当前用 `MockHostAdapter` 作为默认，只能证明**因果核心可在任意宿主上跑通**，**不能**证明 Hermes 集成可用。
- 核验完成前，本目录任何"支持 Hermes"的表述都视为未成立。
