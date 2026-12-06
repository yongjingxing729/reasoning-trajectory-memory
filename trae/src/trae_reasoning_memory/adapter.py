"""Trae's host adapter: real persistence + host-specific glue stubs.

Persistence is real (``FileHostAdapter`` writes to ``~/.trae-reasoning-memory``
or ``$REASONING_MEMORY_DATA_DIR``); event capture / context injection / tool
registration / LLM target Trae's SDK, which is MCP-only per the verified survey
(docs/research-notes/13-host-adapter-survey.md §1): tool registration happens
through the MCP server, the other three have no documented channel.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from reasoning_memory_core.storage import FileHostAdapter


class TraeHostAdapter(FileHostAdapter):
    HOST = "trae"

    def __init__(self, data_dir: str | Path | None = None):
        if data_dir is None:
            data_dir = os.environ.get("REASONING_MEMORY_DATA_DIR") or str(Path.home() / ".trae-reasoning-memory")
        super().__init__(data_dir)

    def normalize_events(self, raw_events: list[Any]) -> list[dict[str, Any]]:
        # Trae has no documented agent event stream (survey §1): capture is
        # not available; events arrive via the MCP server call arguments.
        return super().normalize_events(raw_events)

    def inject_context(self, text: str) -> None:
        # Trae has no documented context-injection API; MCP is tool-only.
        super().inject_context(text)

    def register_tool(self, name: str, schema: dict[str, Any], handler: Any) -> None:
        # Trae tool registration = MCP server's tools/list (no native SDK).
        super().register_tool(name, schema, handler)

    def call_llm(self, prompt: str) -> str | None:
        # Trae exposes no programmatic model-call API; the rules path needs none.
        return super().call_llm(prompt)
