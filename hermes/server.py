"""Hermes 插件入口：本文件夹即一个可导入的插件。

注册到 Hermes Agent 时指向本文件（`python hermes/server.py`）。核心复用
`reasoning_memory_core`，宿主差异只在 `HermesHostAdapter`。
"""

from reasoning_memory_core.mcp_server import serve_stdio
from hermes_reasoning_memory import HermesHostAdapter

if __name__ == "__main__":
    serve_stdio(HermesHostAdapter())
