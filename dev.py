"""One-command import + smoke test across all four host plugins.

DSH is an npm/Cordis bundle (import via `dsh plugin add` / `npm`, covered by
dsh's own node tests); Trae/Codex/Hermes are Python packages importing the
same core. Usage: `python dev.py`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("REASONING_MEMORY_DATA_DIR", str(ROOT / ".dev-data"))
sys.path.insert(0, str(ROOT / "dsh" / "python"))
sys.path.insert(0, str(ROOT / "trae" / "src"))
sys.path.insert(0, str(ROOT / "codex" / "src"))
sys.path.insert(0, str(ROOT / "hermes" / "src"))

HOSTS = [
    ("dsh", None),
    ("trae", "trae_reasoning_memory"),
    ("codex", "codex_reasoning_memory"),
    ("hermes", "hermes_reasoning_memory"),
]


def smoke(module):
    plugin = module.build_plugin()
    proposed = plugin.memory_scm_propose(
        [{"stepIndex": 0, "text": "read config", "kind": "action"},
         {"stepIndex": 1, "text": "raise timeout", "kind": "action"}],
        graph_id="g-smoke", verifierText="ok", outcome="success")
    return proposed["validation"]["ok"]


def main() -> int:
    print(f"{'host':8} {'import':10} pipeline")
    failed = False
    for name, module_name in HOSTS:
        if module_name is None:
            print(f"{name:8} {'npm':10} DSH bundle — dsh plugin add / npm run test")
            continue
        try:
            module = __import__(module_name)
            ok = smoke(module)
            print(f"{name:8} {'OK':10} scm_propose validation ok={ok}")
            failed = failed or not ok
        except Exception as error:  # noqa: BLE001
            print(f"{name:8} {'FAIL':10} {error}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
