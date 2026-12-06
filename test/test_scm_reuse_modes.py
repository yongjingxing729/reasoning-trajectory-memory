"""match structureMatch (kind-level edge structure) and derive reuse_mode
(select / adapt) tests — the two core fixes for the transfer-ladder reuse."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.scm_reuse import (
    _edge_kind_pairs,
    _multiset_jaccard,
    derive_behavior_plan,
    match_scm_graphs,
)

KINDS = {"x": "task_condition", "s0": "initial_state", "a1": "action",
         "s1": "environment_state", "a2": "action", "v": "validation", "y": "outcome"}
TIDX = {"x": -1, "s0": 0, "a1": 1, "s1": 2, "a2": 3, "v": 4, "y": 5}


def _edge(src, tgt, edge_type):
    return {
        "edgeId": f"{src}_{tgt}", "sourceId": src, "targetId": tgt, "type": edge_type,
        "evidenceLevel": "intervention_supported" if edge_type == "causal" else "domain_assumption",
        "humanReview": "approved_hypothesis", "reviewerRole": "b", "rationaleCode": "",
        "humanWeight": 1.0, "modelCorrelation": 0.0, "confidence": 0.7, "inheritance": "overridable",
        "estimand": "", "effectEstimate": None, "ciLow": None, "ciHigh": None, "sampleSize": 0,
        "counterexampleIds": [], "evidenceIds": [],
    }


def _graph(graph_id, causal_edges):
    nodes = [
        {"id": node_id, "kind": KINDS[node_id], "text": node_id, "timeIndex": TIDX[node_id],
         "source": "event_log", "evidenceIds": []}
        for node_id in ("x", "s0", "a1", "s1", "a2", "v", "y")
    ]
    edges = [_edge(src, tgt, "causal") for src, tgt in causal_edges] + [_edge("v", "y", "definitional")]
    return {
        "graphId": graph_id, "rootGraphId": graph_id, "specificity": "generic", "extendsGraphId": "",
        "inheritEdgeIds": [], "nodes": nodes, "edges": edges,
        "scope": {"taskPatterns": ["code_synthesis"], "versions": [], "permissions": [], "tools": [], "statePreconditions": []},
        "humanReview": "approved_hypothesis", "frozenAt": 1,
        "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 0},
        "causalFrame": {"observer": "benchmark-author", "basis": "projection", "note": ""},
    }


CODE = _graph("code", [("a1", "s1"), ("s1", "a2"), ("a2", "v")])
TOOL = _graph("tool", [("a1", "s1"), ("a1", "a2"), ("a2", "v")])


class MatchStructureTests(unittest.TestCase):
    def test_edge_kind_pairs_are_renaming_invariant(self):
        # s1 -> s1p keeps the same kind, so the signature is stable under rewire.
        pairs = _edge_kind_pairs(CODE)
        self.assertIn(("action", "environment_state"), pairs)
        self.assertIn(("environment_state", "action"), pairs)

    def test_multiset_jaccard(self):
        self.assertEqual(_multiset_jaccard([("a", "b"), ("b", "c")], [("a", "b"), ("b", "c")]), 1.0)
        self.assertEqual(_multiset_jaccard([("a", "b")], [("c", "d")]), 0.0)

    def test_match_discriminates_same_skeleton_by_edge_structure(self):
        observed = [("action", "environment_state"), ("environment_state", "action"), ("action", "validation")]
        matched = match_scm_graphs(
            [CODE, TOOL],
            {"taskPatterns": ["code_synthesis"], "kindSequence": list(KINDS.values()), "edgeKindPairs": observed},
            limit=5,
        )
        top = matched["candidates"][0]
        self.assertEqual(top["graphId"], "code")
        self.assertEqual(top["structureMatch"], 1.0)
        tool = next(c for c in matched["candidates"] if c["graphId"] == "tool")
        self.assertLess(tool["structureMatch"], 1.0)

    def test_match_falls_back_to_kind_lcs_without_edge_pairs(self):
        matched = match_scm_graphs(
            [CODE, TOOL],
            {"taskPatterns": ["code_synthesis"], "kindSequence": list(KINDS.values())},
            limit=5,
        )
        self.assertIsNone(matched["candidates"][0]["structureMatch"])


class DeriveReuseModeTests(unittest.TestCase):
    def test_verbatim_projects_all_causal_edges(self):
        plan = derive_behavior_plan(CODE)
        a1 = next(s for s in plan["steps"] if s["nodeId"] == "a1")
        a2 = next(s for s in plan["steps"] if s["nodeId"] == "a2")
        self.assertEqual(len(a1["expectedChanges"]), 1)  # a1 -> s1
        self.assertEqual(len(a2["expectedChanges"]), 1)  # a2 -> v

    def test_select_projects_only_shared_backbone(self):
        plan = derive_behavior_plan(CODE, reuse_mode="select", shared_edge_ids=["a1_s1"])
        a1 = next(s for s in plan["steps"] if s["nodeId"] == "a1")
        a2 = next(s for s in plan["steps"] if s["nodeId"] == "a2")
        self.assertEqual(a1["expectedChanges"], ["s1"])  # shared edge projected
        self.assertEqual(a2["expectedChanges"], [])      # a2_v not shared -> dropped

    def test_adapt_rewires_s_variable(self):
        plan = derive_behavior_plan(
            CODE, reuse_mode="adapt",
            edit_plan=[{"edgeId": "a1_s1", "newSourceId": "a1", "newTargetId": "s1p"}],
        )
        a1 = next(s for s in plan["steps"] if s["nodeId"] == "a1")
        self.assertTrue(a1["expectedChanges"])
        self.assertIn("目标环境变体", a1["expectedChanges"][0])


if __name__ == "__main__":
    unittest.main()
