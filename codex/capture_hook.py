"""Codex lifecycle hook: capture tool events into the reasoning-memory core.

Codex CLI supports Claude-Code-style lifecycle hooks (``~/.codex/hooks.json``,
``{hooks: {PreToolUse|PostToolUse: [...]}}``): the hook receives one JSON object
on stdin describing the tool call / result, and its stdout ``hookSpecificOutput``
is fed back to Codex. This hook normalizes that payload into the core's event
shape (``{stepIndex, text, kind, source}``) and appends it to a JSONL capture
file, so ``memory_scm_propose`` / ``memory_begin_task`` can later read the
trajectory.

Defensive by design: the exact Codex stdin field names could not be verified
here (developers.openai.com/codex/hooks returned 403 in the sandbox), so the
hook extracts ``tool_name``/``tool_input``/``tool_response`` when present and
degrades to an unlabelled event otherwise. It never crashes the host (exit 0).

Capture file: ``$CAPTURE_FILE`` or ``~/.reasoning-memory/capture.jsonl``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_SEQ = "seq"


def _capture_path() -> Path:
    override = os.environ.get("CAPTURE_FILE")
    if override:
        return Path(override)
    return Path.home() / ".reasoning-memory" / "capture.jsonl"


def _extract(payload: dict) -> str:
    # tool_result wins (PostToolUse); tool_input next (PreToolUse); tool_name as fallback.
    for key in ("tool_response", "tool_input", "tool_name", "command", "input"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value[:400]
        if value is not None:
            return json.dumps(value, ensure_ascii=False)[:400]
    return "（未命名工具事件）"


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0

    event = {
        "seq": int(payload.get("seq", 0)),
        "text": _extract(payload),
        "kind": "action",
        "source": "event_log",
        "tool": payload.get("tool_name", payload.get("name", "")),
        "hookEvent": payload.get("hook_event_name", ""),
    }
    path = _capture_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
