"""Hermes Agent's host adapter: real persistence + host-specific glue.

Persistence is real (``FileHostAdapter`` → ``~/.hermes-reasoning-memory`` or
``$REASONING_MEMORY_DATA_DIR``). Hermes = Nous Research Hermes Agent (survey §3):
event capture via ACP, context via session construction, tools via
MCP/Skills/toolsets, storage via state.db, LLM via model providers. Those are
documented channels; field-level details remain pending (ACP internals not
fully opened in this sandbox).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from reasoning_memory_core.storage import FileHostAdapter


class HermesHostAdapter(FileHostAdapter):
    HOST = "hermes"

    def __init__(self, data_dir: str | Path | None = None):
        if data_dir is None:
            data_dir = os.environ.get("REASONING_MEMORY_DATA_DIR") or str(Path.home() / ".hermes-reasoning-memory")
        super().__init__(data_dir)

    def normalize_events(self, raw_events: list[Any]) -> list[dict[str, Any]]:
        # Hermes ACP exposes chat/tool/diff/terminal/approval/thinking events.
        return super().normalize_events(raw_events)

    def inject_context(self, text: str) -> None:
        # Hermes is itself the agent; context goes through session construction.
        super().inject_context(text)

    def register_tool(self, name: str, schema: dict[str, Any], handler: Any) -> None:
        # Hermes tool registration = MCP (config.yaml mcp_servers) / toolsets.
        super().register_tool(name, schema, handler)

    def call_llm(self, prompt: str) -> str | None:
        # Hermes model call = provider config; the rules path needs none.
        return super().call_llm(prompt)
