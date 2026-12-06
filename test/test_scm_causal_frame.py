"""causalFrame tests: the causal graph is an observer-imposed projection
(因向量), not a discovered objective truth. Verifies the frame is emitted on
propose, validated, additive (legacy graphs stay valid), and carried through
the layered-graph merge."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.scm_graph import propose_scm_graph, validate_scm_graph
from reasoning_memory_core.scm_reuse import merge_scm_graphs


def _graph():
    return {
        "graphId": "g1",
        "rootGraphId": "g1",
        "specificity": "generic",
        "extendsGraphId": "",
        "nodes": [{"id": "a1", "kind": "action", "text": "read", "timeIndex": 1, "source": "event_log", "evidenceIds": []}],
        "edges": [],
    }


class CausalFrameTests(unittest.TestCase):
    def test_propose_emits_projection_frame(self):
        result = propose_scm_graph({"events": [{"stepIndex": 0, "text": "read"}], "graphId": "g"})
        frame = result["graph"]["causalFrame"]
        self.assertEqual(frame["basis"], "projection")
        self.assertTrue(frame["observer"])

    def test_validate_accepts_projection_frame(self):
        graph = _graph()
        graph["causalFrame"] = {"observer": "agent", "basis": "projection", "note": ""}
        self.assertTrue(validate_scm_graph(graph)["ok"])

    def test_validate_rejects_non_projection_basis(self):
        graph = _graph()
        graph["causalFrame"] = {"observer": "agent", "basis": "discovery"}
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("causalFrame.basis" in error for error in result["errors"]))

    def test_validate_accepts_missing_frame(self):
        # Legacy graphs without causalFrame stay valid (additive law).
        self.assertTrue(validate_scm_graph(_graph())["ok"])

    def test_merge_carries_frame_from_base(self):
        base = _graph()
        base["causalFrame"] = {"observer": "human", "basis": "projection", "note": "n"}
        specific = {
            "graphId": "s1", "rootGraphId": "g1", "specificity": "specific", "extendsGraphId": "g1",
            "inheritEdgeIds": [], "nodes": [], "edges": [],
        }
        merged, _ = merge_scm_graphs(base, specific)
        self.assertEqual(merged["causalFrame"]["observer"], "human")
        self.assertEqual(merged["causalFrame"]["basis"], "projection")


if __name__ == "__main__":
    unittest.main()
