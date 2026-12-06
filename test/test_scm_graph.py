"""causalModel (SCM) validator and rules-based proposer boundary tests."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.scm_graph import (
    apply_scm_review,
    composite_confidence,
    freeze_scm_graph,
    jaccard,
    propose_scm_graph,
    submit_scm_answer,
    validate_scm_graph,
)
from reasoning_memory_core.scm_reuse import (
    adherence_ratio,
    derive_behavior_plan,
    match_scm_graphs,
    merge_scm_graphs,
)


def _node(node_id, kind="action", text="x", time_index=0, source="event_log"):
    return {
        "id": node_id,
        "kind": kind,
        "text": text,
        "timeIndex": time_index,
        "source": source,
        "evidenceIds": [],
    }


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
    return edge


class ScmValidationTests(unittest.TestCase):
    def test_valid_proposed_graph_passes(self):
        result = propose_scm_graph({
            "events": [
                {"stepIndex": 0, "text": "read config"},
                {"stepIndex": 1, "text": "raise timeout"},
            ],
            "verifierText": "tests pass",
            "outcome": "success",
        })
        self.assertTrue(result["validation"]["ok"], result["validation"]["errors"])
        self.assertEqual(len(result["graph"]["nodes"]), 4)
        kinds = [node["kind"] for node in result["graph"]["nodes"]]
        self.assertEqual(kinds, ["action", "action", "validation", "outcome"])

    def test_cycle_is_rejected(self):
        graph = {
            "nodes": [_node("a", time_index=0), _node("b", time_index=1)],
            "edges": [_edge("a", "b"), _edge("b", "a")],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("cycle" in error for error in result["errors"]))
        self.assertTrue(any("time-monotone" in error for error in result["errors"]))

    def test_time_monotone_causal_edges_are_required(self):
        graph = {
            "nodes": [_node("a", time_index=1), _node("b", time_index=0)],
            "edges": [_edge("a", "b")],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("time-monotone" in error for error in result["errors"]))

    def test_task_condition_may_use_negative_time_and_skip_monotonicity(self):
        graph = {
            "nodes": [
                _node("x", kind="task_condition", time_index=-1),
                _node("a", time_index=0),
            ],
            "edges": [_edge("x", "a")],
        }
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"], result["errors"])

    def test_definitional_edge_must_target_outcome(self):
        graph = {
            "nodes": [_node("a", time_index=0), _node("b", time_index=1)],
            "edges": [_edge("a", "b", edge_type="definitional")],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("must target an outcome" in error for error in result["errors"]))

    def test_definitional_edge_cannot_carry_effect_estimate(self):
        graph = {
            "nodes": [
                _node("v", kind="validation", time_index=0),
                _node("y", kind="outcome", time_index=1),
            ],
            "edges": [_edge("v", "y", edge_type="definitional", effectEstimate=0.3)],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("must not carry an effectEstimate" in error for error in result["errors"]))

    def test_intervention_supported_requires_evidence(self):
        graph = {
            "nodes": [_node("a", time_index=0), _node("b", time_index=1)],
            "edges": [{
                **_edge("a", "b", evidence="intervention_supported"),
                "estimand": "E[Y|do(A)]-E[Y|do(A')]",
                "effectEstimate": 0.2,
                "sampleSize": 10,
                "evidenceIds": ["ev1"],
            }],
        }
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"], result["errors"])

    def test_observational_without_estimate_is_rejected(self):
        graph = {
            "nodes": [_node("a", time_index=0), _node("b", time_index=1)],
            "edges": [_edge("a", "b", evidence="observational")],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("requires estimand" in error for error in result["errors"]))

    def test_domain_assumption_needs_review_before_freeze_not_error(self):
        graph = {
            "nodes": [
                _node("v", kind="validation", time_index=0),
                _node("y", kind="outcome", time_index=1),
            ],
            "edges": [_edge("v", "y", edge_type="definitional", evidence="domain_assumption")],
        }
        result = validate_scm_graph(graph)
        self.assertTrue(result["ok"], result["errors"])
        self.assertTrue(any("awaits a human review" in warning for warning in result["warnings"]))

    def test_confidence_must_equal_composite(self):
        graph = {
            "nodes": [_node("a", time_index=0), _node("b", time_index=1)],
            "edges": [_edge("a", "b", humanWeight=1.0, modelCorrelation=1.0, confidence=0.5)],
        }
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("must equal the composite" in error for error in result["errors"]))

    def test_composite_confidence_bounds(self):
        self.assertEqual(composite_confidence(1.0, 1.0), 1.0)
        self.assertEqual(composite_confidence(0.0, 0.0), 0.0)
        self.assertAlmostEqual(composite_confidence(1.0, 0.0), 0.7)
        self.assertAlmostEqual(composite_confidence(0.0, 1.0), 0.3)

    def test_jaccard_zero_for_disjoint_texts(self):
        self.assertEqual(jaccard("read config file", "zzzz yyyy"), 0.0)

    def test_propose_is_deterministic_and_emits_questions_within_budget(self):
        events = [
            {"stepIndex": 0, "text": "alpha beta"},
            {"stepIndex": 1, "text": "gamma delta"},
            {"stepIndex": 2, "text": "epsilon zeta"},
        ]
        first = propose_scm_graph({"events": events, "questionBudget": 1})
        second = propose_scm_graph({"events": events, "questionBudget": 1})
        self.assertEqual(first, second)
        self.assertEqual(len(first["questions"]), 1)
        self.assertEqual(first["questions"][0]["type"], "T1_direction")


def _proposed_two_edges():
    return propose_scm_graph({
        "events": [
            {"stepIndex": 0, "text": "alpha beta"},
            {"stepIndex": 1, "text": "gamma delta"},
        ],
    })["graph"]


class ScmReviewTests(unittest.TestCase):
    def test_review_updates_human_channel_without_touching_evidence(self):
        graph = _proposed_two_edges()
        edge_id = graph["edges"][0]["edgeId"]
        result = apply_scm_review(graph, [{"edgeId": edge_id, "decision": "approve"}])
        self.assertTrue(result["validation"]["ok"], result["validation"]["errors"])
        edge = next(edge for edge in result["graph"]["edges"] if edge["edgeId"] == edge_id)
        self.assertEqual(edge["humanReview"], "approved_hypothesis")
        self.assertEqual(edge["humanWeight"], 1.0)
        self.assertEqual(edge["evidenceLevel"], "temporal_only")
        self.assertAlmostEqual(edge["confidence"], composite_confidence(1.0, edge["modelCorrelation"]))

    def test_reject_never_upgrades_evidence_and_counts_rejected(self):
        graph = _proposed_two_edges()
        result = apply_scm_review(graph, [
            {"edgeId": graph["edges"][0]["edgeId"], "decision": "reject"},
        ])
        self.assertEqual(result["applied"][0]["humanReview"], "rejected")
        self.assertEqual(result["applied"][0]["humanWeight"], 0.0)
        edge = next(edge for edge in result["graph"]["edges"] if edge["edgeId"] == graph["edges"][0]["edgeId"])
        self.assertEqual(edge["evidenceLevel"], "temporal_only")

    def test_next_action_hints_freeze_when_all_approved(self):
        graph = _proposed_two_edges()
        result = apply_scm_review(graph, [
            {"edgeId": edge["edgeId"], "decision": "approve"} for edge in graph["edges"]
        ])
        self.assertEqual(result["nextAction"], "freeze")

    def test_unknown_decisions_are_ignored(self):
        graph = _proposed_two_edges()
        result = apply_scm_review(graph, [
            {"edgeId": "nope", "decision": "approve"},
            {"edgeId": graph["edges"][0]["edgeId"], "decision": "bogus"},
        ])
        self.assertEqual(result["applied"], [])

    def test_answer_choice_zero_approves_edge(self):
        graph = _proposed_two_edges()
        edge_id = graph["edges"][0]["edgeId"]
        question = {"questionId": "q1", "type": "T1_direction", "edgeIds": [edge_id]}
        answer = submit_scm_answer(graph, question, 0, "the user confirmed the direction")
        self.assertEqual(answer["applied"][0]["humanReview"], "approved_hypothesis")
        self.assertEqual(answer["applied"][0]["humanWeight"], 1.0)
        edge = next(edge for edge in graph["edges"] if edge["edgeId"] == edge_id)
        self.assertEqual(edge["evidenceLevel"], "temporal_only")

    def test_answer_reverse_direction_keeps_needs_more_evidence(self):
        graph = _proposed_two_edges()
        edge_id = graph["edges"][0]["edgeId"]
        question = {"questionId": "q1", "type": "T1_direction", "edgeIds": [edge_id]}
        answer = submit_scm_answer(graph, question, 1, "")
        self.assertEqual(answer["applied"][0]["humanReview"], "needs_more_evidence")
        self.assertIn("时间单调性", answer["note"])

    def test_answer_confounder_choice_keeps_edge_unapproved(self):
        graph = _proposed_two_edges()
        edge_id = graph["edges"][0]["edgeId"]
        question = {"questionId": "q1", "type": "T2_confounder", "edgeIds": [edge_id]}
        answer = submit_scm_answer(graph, question, 0, "difficulty differs")
        self.assertEqual(answer["applied"][0]["humanReview"], "needs_more_evidence")

    def test_answer_unknown_leaves_weight_unchanged(self):
        graph = _proposed_two_edges()
        edge_id = graph["edges"][0]["edgeId"]
        before = next(edge for edge in graph["edges"] if edge["edgeId"] == edge_id)["humanWeight"]
        question = {"questionId": "q1", "type": "T1_direction", "edgeIds": [edge_id]}
        submit_scm_answer(graph, question, -1, "")
        after = next(edge for edge in graph["edges"] if edge["edgeId"] == edge_id)
        self.assertEqual(after["humanWeight"], before)
        self.assertEqual(after["humanReview"], "needs_more_evidence")


class ScmFreezeTests(unittest.TestCase):
    def test_freeze_requires_all_edges_approved_above_threshold(self):
        graph = _proposed_two_edges()
        result = freeze_scm_graph(graph, 0.6, False)
        self.assertFalse(result["frozen"])
        self.assertEqual(result["reason"], "blocked")
        self.assertTrue(result["blocking"])

    def test_freeze_succeeds_after_full_approval(self):
        graph = _proposed_two_edges()
        apply_scm_review(graph, [
            {"edgeId": edge["edgeId"], "decision": "approve"} for edge in graph["edges"]
        ])
        result = freeze_scm_graph(graph, 0.6, False)
        self.assertTrue(result["frozen"], result)
        self.assertIsNotNone(result["frozenAt"])

    def test_freeze_rejected_in_test_mode(self):
        graph = _proposed_two_edges()
        apply_scm_review(graph, [
            {"edgeId": edge["edgeId"], "decision": "approve"} for edge in graph["edges"]
        ])
        result = freeze_scm_graph(graph, 0.6, True)
        self.assertFalse(result["frozen"])
        self.assertEqual(result["reason"], "testMode")


def _match_graph(graph_id, versions=(), permissions=(), tools=(), preconditions=(),
                 evidence="temporal_only", confidence=0.5, patterns=(), frozen=False,
                 review="approved_hypothesis", kinds=("action", "action")):
    nodes = [
        {"id": f"{graph_id}_n{i}", "kind": kind, "text": f"t{i}", "timeIndex": i,
         "source": "event_log", "evidenceIds": []}
        for i, kind in enumerate(kinds)
    ]
    edge = {
        "edgeId": f"{graph_id}_e0", "sourceId": f"{graph_id}_n0", "targetId": f"{graph_id}_n1",
        "type": "causal", "evidenceLevel": evidence, "humanReview": review,
        "reviewerRole": "user", "rationaleCode": "", "humanWeight": confidence,
        "modelCorrelation": 0, "confidence": confidence, "estimand": "", "effectEstimate": None,
        "ciLow": None, "ciHigh": None, "sampleSize": 0, "counterexampleIds": [], "evidenceIds": [],
    }
    scope = {
        "taskPatterns": list(patterns), "structuralAxes": {"stateRichness": 0, "planningComplexity": 0},
        "sVariables": [], "invariance": [], "toolsRequired": list(tools), "permissions": list(permissions),
        "statePreconditions": list(preconditions), "modelHosts": [], "versions": list(versions),
    }
    return {
        "graphId": graph_id, "rootGraphId": graph_id, "nodes": nodes, "edges": [edge],
        "scope": scope, "humanReview": "approved_hypothesis",
        "frozenAt": 1 if frozen else None,
        "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 1},
    }


class ScmMatchTests(unittest.TestCase):
    def test_version_hard_gate_rejects(self):
        graphs = [_match_graph("g1", versions=("tool@2",))]
        result = match_scm_graphs(graphs, {"versions": ["tool@1"]})
        self.assertEqual(result["candidates"][0]["gate"], "reject")
        self.assertIn("version", result["candidates"][0]["gateReason"])

    def test_permission_and_tool_hard_gates_reject(self):
        graphs = [
            _match_graph("g1", permissions=("deploy",)),
            _match_graph("g2", tools=("git",)),
        ]
        result = match_scm_graphs(graphs, {"permissions": [], "tools": ["git"]})
        gates = {candidate["graphId"]: candidate["gate"] for candidate in result["candidates"]}
        self.assertEqual(gates["g1"], "reject")
        self.assertEqual(gates["g2"], "pass")

    def test_unassessed_preconditions_ask(self):
        graphs = [_match_graph("g1", preconditions=("config has timeout field",))]
        result = match_scm_graphs(graphs, {"stateObservations": ["nothing here"]})
        self.assertEqual(result["candidates"][0]["gate"], "ask")
        result_assessed = match_scm_graphs(graphs, {"stateObservations": ["config has timeout field"]})
        self.assertEqual(result_assessed["candidates"][0]["gate"], "pass")

    def test_evidence_ranking_puts_intervention_first(self):
        graphs = [
            _match_graph("temporal", confidence=0.9),
            _match_graph("intervention", evidence="intervention_supported", confidence=0.6),
        ]
        result = match_scm_graphs(graphs, {})
        self.assertEqual(result["candidates"][0]["graphId"], "intervention")
        self.assertEqual(result["candidates"][0]["interventionEdges"], 1)

    def test_fully_rejected_graph_never_matches(self):
        graphs = [
            _match_graph("ok", review="approved_hypothesis"),
            _match_graph("dead", review="rejected"),
        ]
        result = match_scm_graphs(graphs, {})
        self.assertEqual([candidate["graphId"] for candidate in result["candidates"]], ["ok"])

    def test_task_pattern_is_weak_prior_not_a_gate(self):
        graphs = [_match_graph("g1", patterns=("code_synthesis",))]
        result = match_scm_graphs(graphs, {"taskPatterns": ["gui_operation"]})
        candidate = result["candidates"][0]
        self.assertEqual(candidate["gate"], "pass")
        self.assertFalse(candidate["patternCompatible"])

    def test_mechanism_match_uses_lcs_on_kind_sequences(self):
        graphs = [_match_graph("g1", kinds=("action", "environment_state", "action"))]
        result = match_scm_graphs(graphs, {"kindSequence": ["action", "environment_state", "action"]})
        self.assertEqual(result["candidates"][0]["mechanismMatch"], 1.0)
        result_partial = match_scm_graphs(graphs, {"kindSequence": ["action", "validation"]})
        self.assertLess(result_partial["candidates"][0]["mechanismMatch"], 1.0)


def _intervention_edge(source_id, target_id, estimand="E[Y|do(A)]-E[Y|do(A')]"):
    return {
        **_edge(source_id, target_id, evidence="intervention_supported"),
        "estimand": estimand,
        "effectEstimate": 0.2,
        "sampleSize": 10,
        "evidenceIds": ["ev1"],
    }


class ScmMergeTests(unittest.TestCase):
    def _base_graph(self):
        return {
            "graphId": "generic",
            "rootGraphId": "generic",
            "specificity": "generic",
            "extendsGraphId": "",
            "nodes": [
                _node("a", kind="action", time_index=0),
                _node("s", kind="environment_state", time_index=1),
                _node("b", kind="action", time_index=2),
            ],
            "edges": [
                _intervention_edge("a", "s"),
                _edge("s", "b"),
            ],
            "scope": {"versions": ["tool@2"], "taskPatterns": [], "structuralAxes": {"stateRichness": 0, "planningComplexity": 0},
                      "sVariables": [], "invariance": [], "toolsRequired": [], "permissions": [],
                      "statePreconditions": [], "modelHosts": [], "versions_marker": []},
            "humanReview": "approved_hypothesis",
            "frozenAt": None,
            "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 1},
        }

    def test_merge_inherits_base_nodes_and_edges(self):
        base = self._base_graph()
        specific = {
            "graphId": "gui_specific", "rootGraphId": "generic", "specificity": "specific",
            "extendsGraphId": "generic",
            "nodes": [_node("c", kind="action", time_index=3)],
            "edges": [],
            "scope": None,
            "humanReview": "pending",
            "frozenAt": None,
            "provenance": None,
        }
        merged, audit = merge_scm_graphs(base, specific)
        self.assertEqual(merged["graphId"], "gui_specific")
        self.assertEqual(merged["specificity"], "specific")
        node_ids = {node["id"] for node in merged["nodes"]}
        self.assertIn("a", node_ids)
        self.assertIn("c", node_ids)
        self.assertEqual(len(merged["edges"]), 2)
        self.assertEqual(audit, [])

    def test_weaker_override_is_audited_and_keeps_its_own_level(self):
        base = self._base_graph()
        specific = {
            "graphId": "gui_specific", "rootGraphId": "generic", "specificity": "specific",
            "extendsGraphId": "generic",
            "nodes": [_node("a", kind="action", time_index=0)],
            "edges": [_edge("a", "s")],  # temporal_only overrides intervention_supported
            "scope": None, "humanReview": "pending", "frozenAt": None, "provenance": None,
        }
        merged, audit = merge_scm_graphs(base, specific)
        self.assertEqual(len(audit), 1)
        self.assertEqual(audit[0]["kind"], "evidence_weakened")
        merged_edge = next(edge for edge in merged["edges"] if edge["sourceId"] == "a")
        self.assertEqual(merged_edge["evidenceLevel"], "temporal_only")

    def test_merge_validates_and_keeps_strong_override(self):
        base = self._base_graph()
        specific = {
            "graphId": "gui_specific", "rootGraphId": "generic", "specificity": "specific",
            "extendsGraphId": "generic",
            "nodes": [_node("a", kind="action", time_index=0)],
            "edges": [_intervention_edge("a", "s", estimand="E[Y|do(click)]-E[Y|do(noop)]")],
            "scope": None, "humanReview": "pending", "frozenAt": None, "provenance": None,
        }
        merged, audit = merge_scm_graphs(base, specific)
        self.assertEqual(audit, [])
        merged_edge = next(edge for edge in merged["edges"] if edge["sourceId"] == "a")
        self.assertEqual(merged_edge["evidenceLevel"], "intervention_supported")
        self.assertEqual(merged_edge["estimand"], "E[Y|do(click)]-E[Y|do(noop)]")

    def test_specific_graph_requires_parent_in_validation(self):
        graph = self._base_graph()
        graph["specificity"] = "specific"
        graph["extendsGraphId"] = ""
        result = validate_scm_graph(graph)
        self.assertFalse(result["ok"])
        self.assertTrue(any("extendsGraphId" in error for error in result["errors"]))

    def test_selective_whitelist_carries_only_the_backbone(self):
        base = self._base_graph()
        backbone_edge = base["edges"][0]
        specific = {
            "graphId": "gui_specific", "rootGraphId": "generic", "specificity": "specific",
            "extendsGraphId": "generic",
            "inheritEdgeIds": [backbone_edge["edgeId"]],
            "nodes": [_node("c", kind="action", time_index=3)],
            "edges": [],
            "scope": None, "humanReview": "pending", "frozenAt": None, "provenance": None,
        }
        merged, audit = merge_scm_graphs(base, specific)
        self.assertEqual(len(merged["edges"]), 1)
        self.assertEqual(merged["edges"][0]["edgeId"], backbone_edge["edgeId"])
        node_ids = {node["id"] for node in merged["nodes"]}
        self.assertIn(backbone_edge["sourceId"], node_ids)
        self.assertIn(backbone_edge["targetId"], node_ids)
        self.assertIn("c", node_ids)
        self.assertNotIn("b", node_ids)  # the dropped edge's tail node is not carried
        self.assertTrue(any(entry["kind"] == "edges_not_inherited" for entry in audit))


class ScmDeriveTests(unittest.TestCase):
    def test_derive_compiles_action_steps_with_evidence_levels(self):
        base = {
            "graphId": "generic", "rootGraphId": "generic", "specificity": "generic", "extendsGraphId": "",
            "nodes": [
                _node("a", kind="action", time_index=0, text="修改配置文件"),
                _node("s", kind="environment_state", time_index=1, text="配置已更新"),
                _node("b", kind="action", time_index=2, text="运行测试"),
                _node("v", kind="validation", time_index=3, text="测试通过"),
            ],
            "edges": [
                _intervention_edge("a", "s"),
                _edge("b", "v", edge_type="measurement"),
            ],
            "scope": None, "humanReview": "pending", "frozenAt": None,
            "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 1},
        }
        plan = derive_behavior_plan(base)
        self.assertEqual(len(plan["steps"]), 3)  # 2 actions + 1 validation
        first = plan["steps"][0]
        self.assertEqual(first["kind"], "action")
        self.assertEqual(first["evidenceLevel"], "intervention_supported")
        self.assertTrue(first["verifications"])
        self.assertTrue(first["expectedChanges"])
        self.assertTrue(any(demand["kind"] == "verify" for demand in first["moduleDemands"]))
        second = plan["steps"][1]
        self.assertEqual(second["evidenceLevel"], "temporal_only")
        self.assertTrue(any(demand["kind"] == "rollback_check" for demand in second["moduleDemands"]))
        last = plan["steps"][2]
        self.assertEqual(last["kind"], "validation")

    def test_derive_with_specific_delta_merges_and_audits(self):
        base = {
            "graphId": "generic", "rootGraphId": "generic", "specificity": "generic", "extendsGraphId": "",
            "nodes": [
                _node("a", kind="action", time_index=0, text="通用步骤"),
                _node("s", kind="environment_state", time_index=1, text="状态"),
            ],
            "edges": [_intervention_edge("a", "s")],
            "scope": None, "humanReview": "pending", "frozenAt": None,
            "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 1},
        }
        specific = {
            "graphId": "gui", "rootGraphId": "generic", "specificity": "specific", "extendsGraphId": "generic",
            "nodes": [_node("a", kind="action", time_index=0, text="特定步骤")],
            "edges": [_edge("a", "s")],
            "scope": None, "humanReview": "pending", "frozenAt": None, "provenance": None,
        }
        plan = derive_behavior_plan(specific, base)
        self.assertEqual(plan["specificity"], "specific")
        self.assertEqual(len(plan["mergeAudit"]), 1)
        self.assertEqual(plan["steps"][0]["text"], "特定步骤")
        self.assertEqual(plan["steps"][0]["evidenceLevel"], "temporal_only")

    def test_derive_without_actions_returns_empty_steps(self):
        plan = derive_behavior_plan({
            "graphId": "g", "rootGraphId": "g", "specificity": "generic", "extendsGraphId": "",
            "nodes": [_node("s", kind="environment_state", time_index=0)],
            "edges": [],
            "scope": None, "humanReview": "pending", "frozenAt": None,
            "provenance": None,
        })
        self.assertEqual(plan["steps"], [])


class ScmAdherenceTests(unittest.TestCase):
    def test_identity_is_one(self):
        self.assertEqual(adherence_ratio(["action", "verify", "action"], ["action", "verify", "action"]), 1.0)

    def test_subsequence_ratio(self):
        self.assertEqual(adherence_ratio(["a", "b", "c"], ["a", "b", "c", "d"]), round(3 / 4, 4))
        self.assertEqual(adherence_ratio(["a", "b", "c"], ["a", "c"]), round(2 / 3, 4))

    def test_empty_plan_is_zero(self):
        self.assertEqual(adherence_ratio([], ["a"]), 0.0)
        self.assertEqual(adherence_ratio(["a"], []), 0.0)

    def test_service_dispatch_records_ratio(self):
        from reasoning_memory_core.service import handle_request
        result = handle_request({"operation": "scm_adherence", "plannedKinds": ["a", "b"], "actualKinds": ["a", "b"]})
        self.assertEqual(result["adherence"], 1.0)


class ScmDerangeTests(unittest.TestCase):
    def _graph(self):
        return {
            "graphId": "g", "rootGraphId": "g", "specificity": "generic", "extendsGraphId": "",
            "nodes": [
                _node("a", kind="action", time_index=0, text="步骤甲"),
                _node("s", kind="environment_state", time_index=1, text="状态甲"),
                _node("b", kind="action", time_index=2, text="步骤乙"),
            ],
            "edges": [_intervention_edge("a", "s"), _edge("s", "b", edge_type="measurement")],
            "scope": None, "humanReview": "pending", "frozenAt": None,
            "provenance": {"episodeIds": [], "schemaVersion": "causalModel-v1", "graphVersion": 1, "createdAt": 1},
        }

    def test_reverse_keeps_length_and_flips_expectations(self):
        plan = derive_behavior_plan(self._graph(), None, "reverse")
        normal = derive_behavior_plan(self._graph())
        self.assertEqual(len(plan["steps"]), len(normal["steps"]))
        first = plan["steps"][0]
        self.assertEqual(first["expectedChanges"], list(reversed(normal["steps"][0]["expectedChanges"])))
        self.assertEqual(first["verifications"], [])
        self.assertTrue(any("负控制" in prohibition for prohibition in first["prohibitions"]))
        self.assertIn("负控制", plan["note"])

    def test_scramble_is_deterministic_and_length_matching(self):
        first = derive_behavior_plan(self._graph(), None, "scramble")
        second = derive_behavior_plan(self._graph(), None, "scramble")
        self.assertEqual(first, second)
        normal = derive_behavior_plan(self._graph())
        self.assertEqual(len(first["steps"]), len(normal["steps"]))
        self.assertTrue(any("负控制" in step["prohibitions"][-1] for step in first["steps"]))

    def test_derange_requires_valid_value(self):
        from reasoning_memory_core.service import handle_request
        with self.assertRaises(ValueError):
            handle_request({"operation": "scm_derive_plan", "graph": self._graph(), "derange": "bogus"})


class ScmStatsTests(unittest.TestCase):
    def test_itt_not_identifiable_without_both_arms(self):
        from reasoning_memory_core.scm_reuse import scm_stats
        result = scm_stats([{"arm": "scm", "outcome": "success"}])
        self.assertIsNone(result["ard"])
        self.assertIn("not identifiable", result["note"])

    def test_itt_ard_and_ci(self):
        from reasoning_memory_core.scm_reuse import scm_stats
        events = (
            [{"arm": "scm", "outcome": "success"}] * 8
            + [{"arm": "scm", "outcome": "fail"}] * 2
            + [{"arm": "placebo", "outcome": "success"}] * 5
            + [{"arm": "placebo", "outcome": "fail"}] * 5
            + [{"arm": "no_memory", "outcome": "success"}] * 4
            + [{"arm": "no_memory", "outcome": "fail"}] * 6
        )
        result = scm_stats(events)
        self.assertEqual(result["arms"]["scm"]["n"], 10)
        self.assertEqual(result["arms"]["scm"]["rate"], 0.8)
        self.assertEqual(result["arms"]["placebo"]["rate"], 0.5)
        self.assertAlmostEqual(result["ard"], 0.3)
        self.assertIsNotNone(result["ciLow"])
        self.assertIsNotNone(result["ciHigh"])

    def test_bogus_events_are_ignored(self):
        from reasoning_memory_core.scm_reuse import scm_stats
        result = scm_stats([{"arm": "scm", "outcome": "success"}, "junk", 42, {"arm": "bogus", "outcome": "success"}])
        self.assertEqual(result["arms"]["scm"]["n"], 1)


if __name__ == "__main__":
    unittest.main()
