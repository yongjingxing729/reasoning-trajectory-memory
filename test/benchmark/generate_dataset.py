"""CLI: generate the synthetic causal-reuse benchmark dataset.

Usage (from repo root):
  python test/benchmark/generate_dataset.py --seed 2026 --episodes 3 \
      --split train --out test/benchmark/data/synthetic-train.jsonl

Deterministic; same seed reproduces the same bytes. Writes one JSON record
per line plus a sidecar manifest.json describing counts and the mechanism
library provenance.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "dsh" / "python"))

from synthetic_scm import MECHANISMS, generate_episodes  # noqa: E402
from validate_benchmark import validate_records  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the synthetic causal-reuse benchmark")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--episodes", type=int, default=3, help="episodes per mechanism (each yields source+compatible+mismatch)")
    parser.add_argument("--split", default="train", choices=["train", "dev", "test"])
    parser.add_argument("--out", default="test/benchmark/data/synthetic.jsonl")
    args = parser.parse_args()

    records = generate_episodes(seed=args.seed, mechanisms=MECHANISMS, episodes_per_mechanism=args.episodes, split=args.split)
    report = validate_records(records)
    if report["invalid"]:
        for episode_id, problems in report["problems"].items():
            print(f"INVALID {episode_id}: {problems}", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    manifest = {
        "schemaVersion": 1,
        "seed": args.seed,
        "split": args.split,
        "episodesPerMechanism": args.episodes,
        "recordCount": len(records),
        "roleCounts": {role: sum(1 for r in records if r["record"]["role"] == role)
                       for role in ("source", "target_compatible", "target_mismatch")},
        "levelCounts": {level: sum(1 for r in records if r["record"]["transferSpec"]["level"] == level)
                        for level in ("direct", "select", "adapt")},
        "abstractionCounts": {abs_: sum(1 for r in records if r["record"]["abstraction"] == abs_)
                              for abs_ in ("concrete", "partial", "abstract")},
        "mechanisms": [{"mechanismId": m.mechanism_id, "pattern": m.pattern,
                        "pCorrect": m.p_correct, "pMismatch": m.p_mismatch} for m in MECHANISMS],
    }
    manifest_path = out_path.with_suffix(".manifest.json")
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)

    print(f"wrote {len(records)} records to {out_path}")
    print(f"wrote manifest to {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
