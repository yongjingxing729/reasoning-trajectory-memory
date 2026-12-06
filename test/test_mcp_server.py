"""MCP server tests: the one server body all three hosts load."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.host_plugin import HostPlugin
from reasoning_memory_core.mcp_server import McpServer
from reasoning_memory_core.mock_host import MockHostAdapter


def _server():
    return McpServer(HostPlugin(MockHostAdapter()))


class McpServerTests(unittest.TestCase):
    def test_initialize_returns_protocol_and_capabilities(self):
        response = _server().handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(response["result"]["serverInfo"]["name"], "reasoning-memory")

    def test_tools_list_exposes_full_memory_surface(self):
        response = _server().handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertEqual(len(names), 23)
        self.assertIn("memory_retrieve", names)
        self.assertIn("memory_scm_propose", names)
        self.assertTrue(all(name.startswith("memory_") for name in names))

    def test_tools_call_core_operation(self):
        response = _server().handle({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "memory_builtin_templates", "arguments": {}},
        })
        self.assertFalse(response["result"]["isError"])
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(len(payload["templates"]), 5)

    def test_tools_call_scm_pipeline(self):
        server = _server()
        response = server.handle({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "memory_scm_propose", "arguments": {
                "events": [{"stepIndex": 0, "text": "read config", "kind": "action"},
                           {"stepIndex": 1, "text": "raise timeout", "kind": "action"}],
                "graph_id": "g-mcp",
            }},
        })
        self.assertFalse(response["result"]["isError"])
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertTrue(payload["validation"]["ok"])

    def test_unknown_tool_returns_error(self):
        response = _server().handle({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "memory_nope", "arguments": {}},
        })
        self.assertTrue(response["result"]["isError"])

    def test_notification_needs_no_response(self):
        self.assertIsNone(_server().handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_serve_roundtrip_over_stdio(self):
        import io
        server = _server()
        input_stream = io.StringIO(
            '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n'
            '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}\n'
        )
        output_stream = io.StringIO()
        server.serve(input_stream, output_stream)
        lines = [line for line in output_stream.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["id"], 1)


if __name__ == "__main__":
    unittest.main()
