"""stdio MCP server exposing the full ``memory_*`` tool surface.

One server body, three hosts: Trae / Codex / Hermes (and any MCP client, e.g.
Claude Code / Cursor) load this server and receive the complete host-neutral
reasoning-memory surface over the shared core. Implements the MCP JSON-RPC 2.0
stdio subset — ``initialize``, ``tools/list``, ``tools/call``, and
``notifications/initialized``.

The authoritative per-tool parameter schemas live in the DSH TypeScript layer
(``dsh/src/tool-schemas.ts``); this server carries the same tool NAMES and a
conservative input schema per tool (fields are validated by the core on call).
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .host_adapter import HostAdapter
from .host_plugin import CORE_OPERATIONS, SCM_OPERATIONS, HostPlugin
from .mock_host import MockHostAdapter

PROTOCOL_VERSION = "2024-11-05"

# Conservative input schemas: the core re-validates every argument, so an
# over-permissive schema here is safe (the core raises a readable error on
# malformed input rather than crashing).
_OBJECT_SCHEMA = {"type": "object", "additionalProperties": True}


def _tool_input_schema(name: str) -> dict[str, Any]:
    if name == "memory_retrieve":
        return {"type": "object", "properties": {"query": {"type": "string"}, "k": {"type": "integer"}}}
    if name == "memory_plan_task":
        return {"type": "object", "properties": {"task_desc": {"type": "string"}}}
    if name == "memory_feedback":
        return {"type": "object", "properties": {"memory_ids": {"type": "array"}, "rating": {"type": "string"}}}
    if name == "memory_scm_propose":
        return {"type": "object", "properties": {"events": {"type": "array"}, "graph_id": {"type": "string"}}}
    return _OBJECT_SCHEMA


class McpServer:
    """Minimal MCP stdio server over a :class:`HostPlugin`."""

    def __init__(self, plugin: HostPlugin):
        self.plugin = plugin

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method = message.get("method")
        params = message.get("params") or {}
        message_id = message.get("id")
        if method == "initialize":
            return self._result(message_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "reasoning-memory", "version": "0.9.0"},
            })
        if method == "tools/list":
            tools = []
            for name, _op, summary in CORE_OPERATIONS:
                tools.append({"name": name, "description": summary, "inputSchema": _tool_input_schema(name)})
            for name, _op, summary in SCM_OPERATIONS:
                tools.append({"name": name, "description": summary, "inputSchema": _tool_input_schema(name)})
            return self._result(message_id, {"tools": tools})
        if method == "tools/call":
            return self._call(message_id, params)
        if method == "notifications/initialized":
            return None  # notification: no response
        if message_id is not None:
            return self._error(message_id, -32601, f"method not found: {method}")
        return None

    def _call(self, message_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            text = self._dispatch(name, arguments)
            return self._result(message_id, {"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as error:  # noqa: BLE001 — surface a readable tool error
            return self._result(message_id, {
                "content": [{"type": "text", "text": f"{type(error).__name__}: {error}"}],
                "isError": True,
            })

    def _dispatch(self, name: str, arguments: dict[str, Any]) -> str:
        core_ops = {op_name for op_name, _op, _summary in CORE_OPERATIONS}
        scm_methods = {f"memory_scm_{method}": method for _n, method, _s in SCM_OPERATIONS}
        if name in core_ops:
            operation = next(op for op_name, op, _s in CORE_OPERATIONS if op_name == name)
            result = self.plugin.call(operation, **arguments)
            return json.dumps(result, ensure_ascii=False)
        if name in scm_methods:
            method = scm_methods[name]
            handler = getattr(self.plugin, name)
            if method == "propose":
                result = handler(arguments.get("events", []), arguments.get("graph_id", "mcp"))
            elif method == "validate":
                result = handler(arguments.get("graph", {}))
            elif method == "review":
                result = handler(arguments.get("graph_id", ""), arguments.get("decisions", []))
            elif method == "answer":
                result = handler(arguments.get("question_id", ""), arguments.get("choice", -1), arguments.get("rationale", ""))
            elif method == "freeze":
                result = handler(arguments.get("graph_id", ""), arguments.get("threshold", 0.6), arguments.get("test_mode", False))
            elif method == "match":
                result = handler(arguments.get("task", {}), arguments.get("limit", 5))
            elif method == "derive":
                result = handler(arguments.get("graph_id", ""), arguments.get("derange", "none"))
            elif method == "adherence":
                result = handler(arguments.get("planned", []), arguments.get("actual", []))
            elif method == "record_outcome":
                result = handler(arguments.get("graph_id", ""), arguments.get("arm", "scm"), arguments.get("outcome", "success"))
            elif method == "stats":
                result = handler(arguments.get("graph_id", ""))
            else:
                result = {}
            return json.dumps(result, ensure_ascii=False, default=str)
        raise ValueError(f"unknown tool: {name}")

    @staticmethod
    def _result(message_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": message_id, "result": result}

    @staticmethod
    def _error(message_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": message}}

    def serve(self, stdin: Any, stdout: Any) -> None:
        """Read JSON-RPC messages line by line and write responses."""
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            response = self.handle(message)
            if response is not None:
                stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                stdout.flush()


def serve_stdio(adapter: HostAdapter | None = None) -> None:
    McpServer(HostPlugin(adapter or MockHostAdapter())).serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    serve_stdio()
