"""Rule nodes (规则) tests: deontic necessity (required/optional) in the causal
graph and its projection into the derived behaviour plan as hard constraints."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.scm_graph import validate_scm_graph
from reasoning_memory_core.scm_reuse import derive_behavior_plan
from reasoning_memory_core.scm_rule import collect_rules, inject_rule, verify_rule_necessity


def _graph():
    return {
        "graphId": "g1",
        "rootGraphId": "g1",
        "specificity": "generic",
        "extendsGraphId": "",
        "nodes": [{"id": "a1", "kind": "action", "text": "run tests", "timeIndex": 1, "source": "event_log", "evidenceIds": []}],
        "edges": [],
    }


class RuleInjectionTests(unittest.TestCase):
    def test_inject_rule_produces_valid_required_rule(self):
        result = inject_rule(_graph(), "禁止在生产环境部署")
        self.assertTrue(result["validation"]["ok"], result["validation"]["errors"])
        self.assertEqual(result["nodeId"], "r1")
        rule = next(node for node in result["graph"]["nodes"] if node["kind"] == "rule")
        self.assertEqual(rule["necessity"], "required")
        self.assertEqual(rule["modality"], "obligatory")
        self.assertEqual(rule["timeIndex"], -1)

    def test_inject_rule_forbidden_modality(self):
        result = inject_rule(_graph(), "禁止部署到生产", modality="forbidden")
        rule = next(node for node in result["graph"]["nodes"] if node["kind"] == "rule")
        self.assertEqual(rule["modality"], "forbidden")
        self.assertEqual(rule["necessity"], "required")

    def test_inject_rule_with_necessity_evidence(self):
        evidence = {"estimand": "E[Y|do(移除规则)] - E[Y]", "evidenceLevel": "intervention_supported", "evidenceIds": ["ev1"]}
        result = inject_rule(_graph(), "禁止部署", necessity_evidence=evidence)
        rule = next(node for node in result["graph"]["nodes"] if node["kind"] == "rule")
        self.assertEqual(rule["necessityEvidence"]["evidenceLevel"], "intervention_supported")

    def test_inject_rule_optional(self):
        result = inject_rule(_graph(), "建议先读 README", necessity="optional")
        rule = next(node for node in result["graph"]["nodes"] if node["kind"] == "rule")
        self.assertEqual(rule["necessity"], "optional")

    def test_bad_necessity_falls_back_to_required(self):
        result = inject_rule(_graph(), "x", necessity="maybe")
        self.assertEqual(result["necessity"], "required")


class RuleValidationTests(unittest.TestCase):
    def test_validate_rejects_unknown_necessity(self):
        graph = _graph()
        graph["nodes"].append({
            "id": "r1", "kind": "rule", "text": "x", "timeIndex": -1, "source": "human",
            "evidenceIds": [], "necessity": "maybe",
        })
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("necessity" in error for error in result["errors"]))

    def test_validate_rejects_unknown_modality(self):
        graph = _graph()
        graph["nodes"].append({
            "id": "r1", "kind": "rule", "text": "x", "timeIndex": -1, "source": "human",
            "evidenceIds": [], "necessity": "required", "modality": "maybe",
        })
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("modality" in error for error in result["errors"]))

    def test_required_rule_without_evidence_warns(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"])
        self.assertTrue(any("necessityEvidence" in warning for warning in result["warnings"]))

    def test_validate_warns_rule_without_necessity(self):
        graph = _graph()
        graph["nodes"].append({
            "id": "r1", "kind": "rule", "text": "x", "timeIndex": -1, "source": "human", "evidenceIds": [],
        })
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"])
        self.assertTrue(any("defaults to 'required'" in warning for warning in result["warnings"]))


class RuleDerivationTests(unittest.TestCase):
    def test_derive_emits_only_required_constraints(self):
        graph = inject_rule(_graph(), "禁止在生产环境部署", modality="forbidden")["graph"]
        graph = inject_rule(graph, "建议先读 README", necessity="optional")["graph"]
        plan = derive_behavior_plan(graph)
        self.assertEqual(len(plan["constraints"]), 1)
        self.assertEqual(plan["constraints"][0]["necessity"], "required")
        self.assertEqual(plan["constraints"][0]["modality"], "forbidden")
        self.assertIn("必要规则", plan["note"])

    def test_collect_rules(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        rules = collect_rules(graph)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0]["necessity"], "required")

    def test_service_dispatch_inject_rule(self):
        result = core.handle_request({
            "operation": "scm_inject_rule", "graph": _graph(),
            "ruleText": "禁止部署", "necessity": "required",
        })
        self.assertTrue(result["validation"]["ok"])
        self.assertEqual(result["nodeId"], "r1")


class RuleNecessityVerificationTests(unittest.TestCase):
    def _events(self):
        return [
            {"arm": "rule_kept", "outcome": "success", "eventId": "e1"},
            {"arm": "rule_kept", "outcome": "success", "eventId": "e2"},
            {"arm": "rule_kept", "outcome": "fail", "eventId": "e3"},
            {"arm": "rule_removed", "outcome": "fail", "eventId": "e4"},
            {"arm": "rule_removed", "outcome": "fail", "eventId": "e5"},
            {"arm": "rule_removed", "outcome": "success", "eventId": "e6"},
        ]

    def test_verify_rule_necessity_effect_and_ci(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        result = verify_rule_necessity(graph, "r1", self._events())
        self.assertTrue(result["found"])
        self.assertEqual(result["keptRate"], round(2 / 3, 4))
        self.assertEqual(result["removedRate"], round(1 / 3, 4))
        self.assertEqual(result["effect"], round(1 / 3, 4))
        self.assertTrue(result["necessary"])
        self.assertEqual(result["necessityEvidence"]["evidenceLevel"], "intervention_supported")
        self.assertEqual(result["necessityEvidence"]["evidenceIds"], ["e1", "e2", "e3", "e4", "e5", "e6"])
        self.assertLessEqual(result["ciLow"], result["effect"])
        self.assertGreaterEqual(result["ciHigh"], result["effect"])

    def test_verify_attaches_evidence_to_rule_node(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        result = verify_rule_necessity(graph, "r1", self._events())
        rule = next(node for node in result["graph"]["nodes"] if node["kind"] == "rule")
        self.assertEqual(rule["necessityEvidence"]["evidenceLevel"], "intervention_supported")
        self.assertTrue(result["validation"]["ok"])

    def test_verify_insufficient_arms_is_observational(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        result = verify_rule_necessity(graph, "r1", [{"arm": "rule_kept", "outcome": "success"}])
        self.assertFalse(result["necessary"])
        self.assertEqual(result["necessityEvidence"]["evidenceLevel"], "observational")

    def test_service_dispatch_verify_rule_necessity(self):
        graph = inject_rule(_graph(), "禁止部署")["graph"]
        result = core.handle_request({
            "operation": "scm_verify_rule_necessity", "graph": graph, "ruleId": "r1",
            "events": self._events(),
        })
        self.assertTrue(result["necessary"])
        self.assertEqual(result["effect"], round(1 / 3, 4))


if __name__ == "__main__":
    unittest.main()
