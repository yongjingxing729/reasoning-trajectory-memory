# Hermes 宿主适配器

复用 `dsh/python/reasoning_memory_core/` 因果核心的薄适配器。当前为脚手架：`adapter.py` 通过 `CausalReuseEngine` 驱动完整因果管线，但真实 Hermes SDK 尚未核验，默认落在 `MockHostAdapter`。

- `adapter.py`：`HermesHostAdapter` + `build_engine()`。
- `HOST_NOTES.md`：接入真实 SDK 前必须逐项核验的清单。

状态：**未接入真实宿主**，仅供核心复用演示与测试。
