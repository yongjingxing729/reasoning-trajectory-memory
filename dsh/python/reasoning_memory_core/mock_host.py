"""In-memory host adapter used by tests and by host scaffolds.

``MockHostAdapter`` satisfies every :class:`HostAdapter` method with an
in-memory store and a no-op LLM, so the shared :class:`CausalReuseEngine` can
run end-to-end with zero host SDK. Host scaffolds (``trae/``, ``codex/``,
``hermes/``) subclass it and override only the host-specific primitives once
the real SDK is verified.
"""

from __future__ import annotations

from typing import Any


class MockHostAdapter:
    """Deterministic in-memory :class:`HostAdapter`."""

    def __init__(self) -> None:
        self._store: dict[str, dict[str, dict[str, Any]]] = {}
        self._injected: list[str] = []
        self._tools: dict[str, Any] = {}

    def normalize_events(self, raw_events: list[Any]) -> list[dict[str, Any]]:
        return [event for event in raw_events if isinstance(event, dict)]

    def inject_context(self, text: str) -> None:
        self._injected.append(text)

    def register_tool(self, name: str, schema: dict[str, Any], handler: Any) -> None:
        self._tools[name] = (schema, handler)

    def persist(self, collection: str, key: str, value: dict[str, Any]) -> None:
        self._store.setdefault(collection, {})[key] = value

    def load(self, collection: str, key: str) -> dict[str, Any] | None:
        return self._store.get(collection, {}).get(key)

    def list_keys(self, collection: str) -> list[str]:
        return list(self._store.get(collection, {}).keys())

    def call_llm(self, prompt: str) -> str | None:
        return None
