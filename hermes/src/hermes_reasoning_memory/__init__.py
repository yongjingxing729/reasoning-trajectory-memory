"""Hermes host adapter for the causal reasoning-memory core.

Importable package: ``import hermes_reasoning_memory``. Mirrors the DSH plugin's
thin-glue-over-shared-core architecture at the Python level. ``build_engine()``
returns a :class:`CausalReuseEngine` bound to Hermes's adapter (mock-backed
until the real Hermes SDK is verified — see HOST_NOTES.md).
"""

from __future__ import annotations

from reasoning_memory_core.host_adapter import CausalReuseEngine
from reasoning_memory_core.host_plugin import HostPlugin

from .adapter import HermesHostAdapter

__all__ = ["build_engine", "build_plugin", "HermesHostAdapter", "CausalReuseEngine", "HostPlugin"]

__version__ = "0.9.0"


def build_engine(adapter=None):
    """Build the shared causal engine over the given adapter (Hermes's by default)."""
    return CausalReuseEngine(adapter or HermesHostAdapter())


def build_plugin(adapter=None):
    """Build the full host-neutral tool surface over the given adapter."""
    return HostPlugin(adapter or HermesHostAdapter())
