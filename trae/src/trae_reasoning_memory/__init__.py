"""Trae host adapter for the causal reasoning-memory core.

Importable package: ``import trae_reasoning_memory``. Mirrors the DSH plugin's
thin-glue-over-shared-core architecture at the Python level: the causal logic
lives in the shared ``reasoning_memory_core``, this package only binds Trae's
host contract and exposes the same engine surface.

``build_engine()`` returns a :class:`CausalReuseEngine` bound to Trae's adapter
(mock-backed until the real Trae SDK is verified — see HOST_NOTES.md).
"""

from __future__ import annotations

from reasoning_memory_core.host_adapter import CausalReuseEngine
from reasoning_memory_core.host_plugin import HostPlugin

from .adapter import TraeHostAdapter

__all__ = ["build_engine", "build_plugin", "TraeHostAdapter", "CausalReuseEngine", "HostPlugin"]

__version__ = "0.9.0"


def build_engine(adapter=None):
    """Build the shared causal engine over the given adapter (Trae's by default)."""
    return CausalReuseEngine(adapter or TraeHostAdapter())


def build_plugin(adapter=None):
    """Build the full host-neutral tool surface over the given adapter."""
    return HostPlugin(adapter or TraeHostAdapter())
