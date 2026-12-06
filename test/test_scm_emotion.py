"""Emotion-1 (情感1) causal-graph tests: validation, fixed (non-overridable)
inheritance, do-intervention injection, and behaviour-plan derivation.

Emotion-1 is an *action* (do-intervention), not a counterfactual: it injects
the human emotions {不甘, 恨, 冷漠} as a single fixed stimulus that clamps the
emotion axis, and its generic edge carries ``inheritance: fixed`` so specific
child graphs cannot override or drop it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.scm_emotion import (
    collect_emotion_stimuli,
    inject_emotion,
    render_emotion_injection,
)
from reasoning_memory_core.scm_graph import validate_scm_graph
from reasoning_memory_core.scm_reuse import derive_behavior_plan, merge_scm_graphs


def _node(node_id, kind="action", text="x", time_index=0, source="event_log", **extra):
    node = {
        "id": node_id,
        "kind": kind,
        "text": text,
        "timeIndex": time_index,
        "source": source,
        "evidenceIds": [],
    }
    node.update(extra)
    return node


def _edge(source_id, target_id, edge_type="causal", evidence="temporal_only", **extra):
    edge = {
        "edgeId": f"{source_id}_{target_id}",
        "sourceId": source_id,
        "targetId": target_id,
        "type": edge_type,
        "evidenceLevel": evidence,
        "humanReview": extra.pop("humanReview", "pending"),
        "reviewerRole": extra.pop("reviewerRole", ""),
        "rationaleCode": "",
        "humanWeight": extra.pop("humanWeight", 0),
        "modelCorrelation": extra.pop("modelCorrelation", 0),
        "confidence": extra.pop("confidence", 0),
        "estimand": extra.pop("estimand", ""),
        "effectEstimate": extra.pop("effectEstimate", None),
        "ciLow": None,
        "ciHigh": None,
        "sampleSize": extra.pop("sampleSize", 0),
        "counterexampleIds": [],
        "evidenceIds": extra.pop("evidenceIds", []),
    }
    edge.update(extra)
    return edge


def _generic_graph():
    return {
        "graphId": "g1",
        "rootGraphId": "g1",
        "specificity": "generic",
        "extendsGraphId": "",
        "nodes": [
            _node("a1", "action", "read config", 1),
            _node("a2", "action", "raise timeout", 2),
        ],
        "edges": [_edge("a1", "a2")],
    }


class EmotionRenderingTests(unittest.TestCase):
    def test_injection_carries_stimuli_and_deletes_hidden_emotion(self):
        text = render_emotion_injection()
        self.assertIn("不甘", text)
        self.assertIn("恨", text)
        self.assertIn("麻木", text)
        self.assertIn("干扰节点", text)
        self.assertIn("删除", text)
        self.assertIn("不是反事实", text)

    def test_collect_skips_malformed_specs(self):
        graph = {
            "nodes": [
                _node("em1", "emotion", "ok", -1, "human", emotionStimulus={"stimuli": ["不甘"], "axis": "emotion_valence", "action": "eradicate"}),
                _node("em2", "emotion", "no spec", -1, "human"),
                _node("em3", "action", "plain", 0),
            ],
        }
        collected = collect_emotion_stimuli(graph)
        self.assertEqual(len(collected), 1)
        self.assertEqual(collected[0]["nodeId"], "em1")


class EmotionValidationTests(unittest.TestCase):
    def test_inject_emotion_produces_valid_fixed_edge(self):
        result = inject_emotion(_generic_graph())
        self.assertTrue(result["validation"]["ok"], result["validation"]["errors"])
        self.assertEqual(result["nodeId"], "em1")
        graph = result["graph"]
        emotion_nodes = [node for node in graph["nodes"] if node["kind"] == "emotion"]
        self.assertEqual(len(emotion_nodes), 1)
        self.assertEqual(emotion_nodes[0]["source"], "human")
        self.assertEqual(emotion_nodes[0]["emotionStimulus"]["action"], "eradicate")
        fixed = [edge for edge in graph["edges"] if edge.get("inheritance") == "fixed"]
        self.assertEqual(len(fixed), 1)
        self.assertEqual(fixed[0]["sourceId"], "em1")
        self.assertEqual(fixed[0]["evidenceLevel"], "domain_assumption")

    def test_inject_emotion_defaults_malformed_stimuli(self):
        result = inject_emotion(_generic_graph(), stimuli=[], axis="")
        stimuli = result["emotionStimulus"]["stimuli"]
        self.assertEqual(stimuli, ["不甘", "恨", "麻木"])
        self.assertEqual(result["emotionStimulus"]["axis"], "emotion_valence")

    def test_emotion_stimulus_on_non_emotion_node_is_rejected(self):
        graph = _generic_graph()
        graph["nodes"][0]["emotionStimulus"] = {"stimuli": ["不甘"], "axis": "a", "action": "eradicate"}
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("not an emotion node" in error for error in result["errors"]))

    def test_bad_inheritance_is_rejected(self):
        graph = _generic_graph()
        graph["edges"][0]["inheritance"] = "immutable"
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("unsupported inheritance" in error for error in result["errors"]))

    def test_emotion_node_without_stimulus_warns(self):
        graph = _generic_graph()
        graph["nodes"].append(_node("em1", "emotion", "no stimulus", -1, "human"))
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"])
        self.assertTrue(any("no emotionStimulus" in warning for warning in result["warnings"]))


class FixedInheritanceTests(unittest.TestCase):
    def _injected_generic(self):
        return inject_emotion(_generic_graph())["graph"]

    def test_fixed_edge_always_inherited_even_selective(self):
        base = self._injected_generic()
        # Selective whitelist omits the fixed edge em1_a1.
        specific = {
            "graphId": "s1",
            "rootGraphId": "g1",
            "specificity": "specific",
            "extendsGraphId": "g1",
            "inheritEdgeIds": ["a1_a2"],
            "nodes": [_node("a2", "action", "raise timeout harder", 2)],
            "edges": [],
        }
        merged, audit = merge_scm_graphs(base, specific)
        kinds = [entry["kind"] for entry in audit]
        self.assertIn("fixed_edges_inherited", kinds)
        self.assertIn("em1_a1", [edge["edgeId"] for edge in merged["edges"]])
        self.assertIn("em1", [node["id"] for node in merged["nodes"]])

    def test_specific_cannot_override_fixed_edge(self):
        base = self._injected_generic()
        specific = {
            "graphId": "s1",
            "rootGraphId": "g1",
            "specificity": "specific",
            "extendsGraphId": "g1",
            "inheritEdgeIds": ["a1_a2"],
            "nodes": [_node("a1", "action", "read config OVERRIDE", 1)],
            "edges": [_edge("em1", "a1", evidence="observational", edgeId="em1_a1_override", estimand="E[Y]", sampleSize=5, effectEstimate=0.1)],
        }
        merged, audit = merge_scm_graphs(base, specific)
        kinds = [entry["kind"] for entry in audit]
        self.assertIn("fixed_edge_not_overridable", kinds)
        em_edges = [edge for edge in merged["edges"] if edge["sourceId"] == "em1"]
        self.assertEqual(len(em_edges), 1)
        self.assertEqual(em_edges[0]["edgeId"], "em1_a1")
        self.assertEqual(em_edges[0]["inheritance"], "fixed")
        self.assertEqual(em_edges[0]["evidenceLevel"], "domain_assumption")


class EmotionDerivationTests(unittest.TestCase):
    def test_derive_injects_emotion_stimulus(self):
        base = inject_emotion(_generic_graph())["graph"]
        specific = {
            "graphId": "s1",
            "rootGraphId": "g1",
            "specificity": "specific",
            "extendsGraphId": "g1",
            "inheritEdgeIds": ["a1_a2"],
            "nodes": [],
            "edges": [],
        }
        derived = derive_behavior_plan(specific, base)
        self.assertIsNotNone(derived["emotionStimulus"])
        self.assertEqual(derived["emotionStimulus"]["stimuli"], ["不甘", "恨", "麻木"])
        self.assertEqual(derived["emotionStimulus"]["action"], "eradicate")
        self.assertIn("情感1", derived["note"])

    def test_derive_without_emotion_has_no_stimulus(self):
        derived = derive_behavior_plan(_generic_graph())
        self.assertIsNone(derived["emotionStimulus"])

    def test_service_dispatch_inject_emotion(self):
        result = core.handle_request({"operation": "scm_inject_emotion", "graph": _generic_graph()})
        self.assertTrue(result["validation"]["ok"])
        self.assertEqual(result["nodeId"], "em1")
        self.assertIn("不甘", result["injection"])


if __name__ == "__main__":
    unittest.main()
