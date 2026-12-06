"""Trae 插件入口：本文件夹即一个可导入的插件。

注册到 Trae 时指向本文件（`python trae/server.py`），或作为 MCP server 的
stdio 入口。核心复用 `reasoning_memory_core`（同四宿主），宿主差异只在
`TraeHostAdapter`。
"""

from reasoning_memory_core.mcp_server import serve_stdio
from trae_reasoning_memory import TraeHostAdapter

if __name__ == "__main__":
    serve_stdio(TraeHostAdapter())
