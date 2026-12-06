"""Codex's host adapter: real persistence + host-specific glue.

Persistence is real (``FileHostAdapter`` → ``~/.codex-reasoning-memory`` or
``$REASONING_MEMORY_DATA_DIR``). Codex is the one host with full official
channels (survey §2): event capture via ``codex app-server``/``codex exec`` +
the ``capture_hook.py`` in this folder, context injection via ``AGENTS.md``,
tool registration via MCP (``config.toml`` ``mcp_servers``), LLM via
``model_providers``. Those host bindings are wired where the mechanism is
callable; the SDK-level field details remain pending (developers.openai.com
was 403 in this sandbox).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from reasoning_memory_core.storage import FileHostAdapter


class CodexHostAdapter(FileHostAdapter):
    HOST = "codex"

    def __init__(self, data_dir: str | Path | None = None):
        if data_dir is None:
            data_dir = os.environ.get("REASONING_MEMORY_DATA_DIR") or str(Path.home() / ".codex-reasoning-memory")
        super().__init__(data_dir)

    def normalize_events(self, raw_events: list[Any]) -> list[dict[str, Any]]:
        # Codex events arrive via capture_hook.py's JSONL or app-server; the
        # core shape is {stepIndex, text, kind, source}.
        return super().normalize_events(raw_events)

    def inject_context(self, text: str) -> None:
        # Codex context injection is AGENTS.md (static) — dynamic injection
        # into an active session is not documented here; surface via MCP note.
        super().inject_context(text)

    def register_tool(self, name: str, schema: dict[str, Any], handler: Any) -> None:
        # Codex tool registration = MCP (config.toml mcp_servers).
        super().register_tool(name, schema, handler)

    def call_llm(self, prompt: str) -> str | None:
        # Codex model call = model_providers config; the rules path needs none.
        return super().call_llm(prompt)
