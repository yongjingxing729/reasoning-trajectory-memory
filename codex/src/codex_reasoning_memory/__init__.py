"""Codex host adapter for the causal reasoning-memory core.

Importable package: ``import codex_reasoning_memory``. Mirrors the DSH plugin's
thin-glue-over-shared-core architecture at the Python level. ``build_engine()``
returns a :class:`CausalReuseEngine` bound to Codex's adapter (mock-backed
until the real Codex SDK is verified — see HOST_NOTES.md).
"""

from __future__ import annotations

from reasoning_memory_core.host_adapter import CausalReuseEngine
from reasoning_memory_core.host_plugin import HostPlugin

from .adapter import CodexHostAdapter

__all__ = ["build_engine", "build_plugin", "CodexHostAdapter", "CausalReuseEngine", "HostPlugin"]

__version__ = "0.9.0"


def build_engine(adapter=None):
    """Build the shared causal engine over the given adapter (Codex's by default)."""
    return CausalReuseEngine(adapter or CodexHostAdapter())


def build_plugin(adapter=None):
    """Build the full host-neutral tool surface over the given adapter."""
    return HostPlugin(adapter or CodexHostAdapter())
