"""File-backed host adapter: real persistence for hosts without their own store.

``FileHostAdapter`` extends the in-memory mock with a per-host JSONL directory:
graphs and questions (the versioned causal-graph library) survive a process
restart. Outcomes/ITT counters stay in-memory per session (runtime statistics,
not the reusable library). Deterministic, stdlib-only.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .mock_host import MockHostAdapter

_COLLECTIONS = ("graphs", "questions")


class FileHostAdapter(MockHostAdapter):
    """In-memory adapter persisted to ``<data_dir>/<collection>.jsonl``."""

    def __init__(self, data_dir: str | Path):
        super().__init__()
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for collection in _COLLECTIONS:
            path = self.data_dir / f"{collection}.jsonl"
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                key, value = json.loads(line)
                self._store.setdefault(collection, {})[key] = value

    def persist(self, collection: str, key: str, value: dict[str, Any]) -> None:
        super().persist(collection, key, value)
        if collection in _COLLECTIONS:
            self._flush(collection)

    def _flush(self, collection: str) -> None:
        path = self.data_dir / f"{collection}.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for key, value in self._store.get(collection, {}).items():
                handle.write(json.dumps([key, value], ensure_ascii=False) + "\n")
