# Trae 适配器 · 待核验清单

本目录是 Trae 宿主的**薄适配器脚手架**，复用 `dsh/python/reasoning_memory_core/` 的同一份因果核心（`CausalReuseEngine`）。**尚未接入 Trae 真实 SDK，也未在 Trae 上运行过**。以下每一项都必须在声称"Trae 已可用"之前逐项核验；未核验的接口不得写进"已实现"。

## 需调研/核验的宿主能力

| # | 能力 | 核心需要 | 核验点（以 Trae 实际 SDK 为准） |
|---|---|---|---|
| 1 | 事件捕获 | `normalize_events` | Trae 是否暴露 agent/tool 事件流；工具调用/结果/状态观察的事件结构与字段名 |
| 2 | 上下文注入 | `inject_context` | Trae 是否支持向活动 agent 会话注入文本；注入位置与 token 预算 |
| 3 | 工具注册 | `register_tool` | Trae 的插件/工具注册机制；工具 schema 格式（是否兼容 JSON Schema） |
| 4 | 持久化 | `persist/load/list_keys` | Trae 提供的存储接口；跨会话持久化语义 |
| 5 | LLM | `call_llm` | Trae 的 LLM 调用接口（仅 `proposeBy='llm'` 需要；规则路径不需要） |
| 6 | 版本与配置 | — | 记录 core_version/schema_version/adapter_version（研究报告 §4.5 的宿主记录要求） |

## 诚实边界

- `adapter.py` 当前用 `MockHostAdapter` 作为默认，只能证明**因果核心可在任意宿主上跑通**（见 `test/test_host_adapters.py`），**不能**证明 Trae 集成可用。
- 在核验完成前，本目录任何"支持 Trae"的表述都视为未成立。
