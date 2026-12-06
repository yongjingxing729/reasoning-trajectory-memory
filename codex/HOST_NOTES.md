# Codex 适配器 · 待核验清单

本目录是 OpenAI Codex 宿主的**薄适配器脚手架**，复用 `dsh/python/reasoning_memory_core/` 的同一份因果核心。**尚未接入 Codex 真实 SDK，也未在 Codex 上运行过**。以下每一项都必须在声称"Codex 已可用"之前逐项核验。

## 需调研/核验的宿主能力

| # | 能力 | 核心需要 | 核验点（以 Codex 实际 SDK 为准） |
|---|---|---|---|
| 1 | 事件捕获 | `normalize_events` | Codex 的会话/回合事件结构；工具调用、工具输出、审批、状态观察的字段 |
| 2 | 上下文注入 | `inject_context` | Codex 是否支持程序化注入上下文；注入位置与预算 |
| 3 | 工具注册 | `register_tool` | Codex 的工具/MCP 注册机制；schema 兼容性 |
| 4 | 持久化 | `persist/load/list_keys` | Codex 的存储接口；跨会话语义 |
| 5 | LLM | `call_llm` | Codex 的模型调用接口（仅 `proposeBy='llm'` 需要） |
| 6 | 版本与配置 | — | 记录 core_version/schema_version/adapter_version |

## 诚实边界

- `adapter.py` 当前用 `MockHostAdapter` 作为默认，只能证明**因果核心可在任意宿主上跑通**，**不能**证明 Codex 集成可用。
- 核验完成前，本目录任何"支持 Codex"的表述都视为未成立。
