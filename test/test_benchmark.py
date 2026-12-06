"""Benchmark tests: synthetic SCM generator, validator, and the v1 three-level
transfer ladder (direct/select/adapt) plus the orthogonal abstraction axis.
These prove the synthetic truth line is well-formed and honest — deterministic,
validated, with an arbitrary non-prefix shared subgraph for `select`, edge-level
rewires for `adapt`, and a distinct structure for the mechanism-mismatch
negative control."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "benchmark"))

from _support import *  # noqa: F401,F403

from benchmark.synthetic_scm import MECHANISMS, generate_episodes
from benchmark.validate_benchmark import validate_record, validate_records


def _by_role(records):
    return {role: [r["record"] for r in records if r["record"]["role"] == role]
            for role in ("source", "target_compatible", "target_mismatch")}


def _sources(records):
    return {r["record"]["episodeId"]: r["record"] for r in records if r["record"]["role"] == "source"}


class SyntheticScmGeneratorTests(unittest.TestCase):
    def test_library_has_seven_patterns(self):
        self.assertEqual(len(MECHANISMS), 7)
        patterns = {mechanism.pattern for mechanism in MECHANISMS}
        self.assertEqual(patterns, {
            "code_synthesis", "tool_orchestration", "gui_operation",
            "long_horizon_planning", "numeric_search", "multi_hop_qa", "general",
        })

    def test_generation_is_deterministic(self):
        first = generate_episodes(seed=42, episodes_per_mechanism=2)
        second = generate_episodes(seed=42, episodes_per_mechanism=2)
        self.assertEqual(first, second)

    def test_all_records_validate(self):
        records = generate_episodes(seed=1, episodes_per_mechanism=2)
        report = validate_records(records)
        self.assertEqual(report["invalid"], 0, report["problems"])
        self.assertEqual(report["valid"], len(records))

    def test_gold_edges_reference_variables(self):
        for record in generate_episodes(seed=3, episodes_per_mechanism=1):
            problems = validate_record(record)
            self.assertEqual(problems, [], record["record"]["episodeId"])

    def test_ladder_counts(self):
        records = generate_episodes(seed=7, episodes_per_mechanism=1)
        by_role = _by_role(records)
        self.assertEqual(len(by_role["source"]), 7)
        # 7 target_compatible (3 direct + 2 select + 2 adapt) + 2 mismatch per mechanism.
        self.assertEqual(len(by_role["target_compatible"]), 7 * 7)
        self.assertEqual(len(by_role["target_mismatch"]), 7 * 2)

    def test_placebo_and_no_memory_arms_present(self):
        records = generate_episodes(seed=11, episodes_per_mechanism=20)
        arms = {r["record"]["arm"] for r in records}
        self.assertIn("placebo", arms)
        self.assertIn("no_memory", arms)
        self.assertIn("scm", arms)


class TransferLadderTests(unittest.TestCase):
    def test_direct_targets_share_the_full_backbone(self):
        records = generate_episodes(seed=2, episodes_per_mechanism=1)
        sources = _sources(records)
        direct = [r for r in _by_role(records)["target_compatible"]
                  if r["transferSpec"]["level"] == "direct"]
        self.assertEqual(len(direct), 7 * 3)
        for rec in direct:
            src = sources[rec["transferSpec"]["sourceRef"]["episodeId"]]
            src_causal = {e["edgeId"] for e in src["goldScm"]["edges"] if e["type"] == "causal"}
            backbone = set(rec["transferSpec"]["sharedBackbone"]["edgeIds"])
            self.assertEqual(backbone, src_causal)
            self.assertEqual(rec["transferSpec"]["sharedBackbone"]["fraction"], 1.0)
            self.assertEqual(rec["transferSpec"]["goldEditPlan"]["edges"], [])

    def test_select_targets_share_an_arbitrary_proper_subgraph(self):
        records = generate_episodes(seed=2, episodes_per_mechanism=2)
        sources = _sources(records)
        select = [r for r in _by_role(records)["target_compatible"]
                  if r["transferSpec"]["level"] == "select"]
        self.assertGreaterEqual(len(select), 7)
        for rec in select:
            src = sources[rec["transferSpec"]["sourceRef"]["episodeId"]]
            src_causal = {e["edgeId"] for e in src["goldScm"]["edges"] if e["type"] == "causal"}
            tgt_causal = {e["edgeId"] for e in rec["goldScm"]["edges"] if e["type"] == "causal"}
            backbone = set(rec["transferSpec"]["sharedBackbone"]["edgeIds"])
            self.assertTrue(backbone, "backbone must be non-empty")
            self.assertTrue(backbone < src_causal, "backbone must be a proper subset")
            self.assertEqual(backbone, src_causal & tgt_causal)
            fraction = rec["transferSpec"]["sharedBackbone"]["fraction"]
            self.assertGreater(fraction, 0.0)
            self.assertLess(fraction, 1.0)
            self.assertEqual(rec["transferSpec"]["goldEditPlan"]["edges"], [])

    def test_adapt_targets_rewire_s_variables(self):
        records = generate_episodes(seed=3, episodes_per_mechanism=1)
        sources = _sources(records)
        adapt = [r for r in _by_role(records)["target_compatible"]
                 if r["transferSpec"]["level"] == "adapt"]
        self.assertEqual(len(adapt), 7 * 2)
        for rec in adapt:
            spec = rec["transferSpec"]
            self.assertTrue(spec["sVariables"], "adapt must declare sVariables")
            self.assertTrue(spec["goldEditPlan"]["edges"], "adapt must declare rewires")
            src = sources[spec["sourceRef"]["episodeId"]]
            src_pairs = {(e["sourceId"], e["targetId"]) for e in src["goldScm"]["edges"]}
            for edit in spec["goldEditPlan"]["edges"]:
                self.assertEqual(edit["op"], "rewire")
                self.assertIn((edit["originalSourceId"], edit["originalTargetId"]), src_pairs)
                self.assertTrue(
                    edit["newTargetId"].endswith("p") or edit["newSourceId"].endswith("p"),
                    f"rewire must re-point an S-variable: {edit}",
                )

    def test_abstraction_axis_preserves_structure(self):
        records = generate_episodes(seed=4, episodes_per_mechanism=1)
        direct = [r for r in _by_role(records)["target_compatible"]
                  if r["transferSpec"]["level"] == "direct"]
        by_abstraction = {r["abstraction"]: r for r in direct}
        concrete, abstract = by_abstraction["concrete"], by_abstraction["abstract"]
        self.assertEqual(concrete["mechanismId"], abstract["mechanismId"])
        self.assertEqual(concrete["goldScm"]["edges"], abstract["goldScm"]["edges"])
        concrete_texts = {v["id"]: v["text"] for v in concrete["variables"]}
        abstract_texts = {v["id"]: v["text"] for v in abstract["variables"]}
        self.assertNotEqual(concrete_texts, abstract_texts)

    def test_mismatch_negative_control_rejects_reuse(self):
        records = generate_episodes(seed=5, episodes_per_mechanism=1)
        sources = {r["mechanismId"]: r for r in _by_role(records)["source"]}
        for rec in _by_role(records)["target_mismatch"]:
            # looks like the source (surfaceGroup) but is a different mechanism
            self.assertEqual(sources[rec["surfaceGroup"]]["mechanismId"], rec["surfaceGroup"])
            self.assertNotEqual(rec["mechanismId"], rec["surfaceGroup"])
            # nothing valid to reuse: empty backbone, no sourceRef
            self.assertEqual(rec["transferSpec"]["sharedBackbone"]["edgeIds"], [])
            self.assertIsNone(rec["transferSpec"]["sourceRef"])


class BenchmarkSchemaTests(unittest.TestCase):
    def test_evaluate_discriminates_mechanism_from_surface_and_levels(self):
        from benchmark.evaluate import evaluate
        records = generate_episodes(seed=5, episodes_per_mechanism=3)
        result = evaluate(records)
        self.assertGreater(result["mechanismReuse"]["compatibleJaccardMean"], 0.0)
        self.assertGreater(result["mechanismReuse"]["discriminationGap"], 0.0)
        self.assertEqual(set(result["graphRecoveryByLevel"].keys()), {"direct", "select", "adapt"})
        for metrics in result["graphRecoveryByLevel"].values():
            self.assertGreaterEqual(metrics["recall"], 0.0)
            self.assertLessEqual(metrics["recall"], 1.0)

    def test_transfer_consistency_is_total(self):
        from benchmark.evaluate import evaluate
        records = generate_episodes(seed=6, episodes_per_mechanism=2)
        consistency = evaluate(records)["transferConsistency"]
        self.assertEqual(consistency["consistent"], consistency["checked"])
        self.assertEqual(consistency["mismatches"], [])

    def test_constraint_adherence_enforces_required_rules(self):
        from benchmark.evaluate import evaluate
        records = generate_episodes(seed=8, episodes_per_mechanism=2)
        adherence = evaluate(records)["constraintAdherence"]
        self.assertGreater(adherence["requiredRules"], 0)
        self.assertEqual(adherence["adherence"], 1.0)  # the derived plan enforces every required rule

    def test_bad_schema_version_rejected(self):
        problems = validate_record({"schemaVersion": 2, "record": {}})
        self.assertTrue(any("schemaVersion" in problem for problem in problems))

    def test_unknown_edge_endpoint_rejected(self):
        record = generate_episodes(seed=1, episodes_per_mechanism=1)[0]
        record["record"]["goldScm"]["edges"][0]["sourceId"] = "ghost"
        problems = validate_record(record)
        self.assertTrue(any("unknown source" in problem for problem in problems))

    def test_duplicate_variable_rejected(self):
        record = generate_episodes(seed=1, episodes_per_mechanism=1)[0]
        record["record"]["variables"].append(record["record"]["variables"][0])
        problems = validate_record(record)
        self.assertTrue(any("duplicate variable id" in problem for problem in problems))

    def test_select_with_full_backbone_rejected(self):
        record = generate_episodes(seed=1, episodes_per_mechanism=1)[0]
        rec = record["record"]
        rec["role"] = "target_compatible"
        rec["transferSpec"]["level"] = "select"
        rec["transferSpec"]["sharedBackbone"]["fraction"] = 1.0
        problems = validate_record(record)
        self.assertTrue(any("proper subset" in problem for problem in problems))


class ProjectionTransferTests(unittest.TestCase):
    def test_causal_frame_declares_projection(self):
        records = generate_episodes(seed=1, episodes_per_mechanism=1)
        for r in records:
            frame = r["record"]["causalFrame"]
            self.assertEqual(frame["observer"], "benchmark-author")
            self.assertEqual(frame["basis"], "projection")

    def test_subgraph_verbatim_over_transfers(self):
        from benchmark.evaluate import subgraph_reuse_metrics
        source_causal = ["a1_s1", "s1_a2", "a2_v"]
        shared = ["a1_s1"]  # only one common point
        metrics = subgraph_reuse_metrics(source_causal, shared, source_causal)
        self.assertEqual(metrics["recall"], 1.0)          # reused all shared
        self.assertLess(metrics["precision"], 1.0)        # but carried non-shared too
        self.assertEqual(metrics["overTransfer"], 2)

    def test_subgraph_oracle_perfect(self):
        from benchmark.evaluate import subgraph_reuse_metrics
        shared = ["a1_s1", "s1_a2"]
        metrics = subgraph_reuse_metrics(shared, shared, ["a1_s1", "s1_a2", "a2_v"])
        self.assertEqual(metrics["precision"], 1.0)
        self.assertEqual(metrics["recall"], 1.0)
        self.assertEqual(metrics["overTransfer"], 0)

    def test_edit_verbatim_fails_rewire(self):
        from benchmark.evaluate import edit_metrics
        gold = {"a1_s1": ("a1", "s1p")}
        metrics = edit_metrics({}, gold)
        self.assertEqual(metrics["recall"], 0.0)

    def test_edit_oracle_perfect(self):
        from benchmark.evaluate import edit_metrics
        gold = {"a1_s1": ("a1", "s1p"), "s1_a2": ("s1p", "a2")}
        metrics = edit_metrics(gold, gold)
        self.assertEqual(metrics["precision"], 1.0)
        self.assertEqual(metrics["recall"], 1.0)

    def test_projection_transfer_ladder(self):
        from benchmark.evaluate import evaluate
        result = evaluate(generate_episodes(seed=8, episodes_per_mechanism=2))
        transfer = result["projectionTransfer"]
        # L2: verbatim over-transfers (precision < 1) while oracle is perfect.
        self.assertLess(transfer["select"]["verbatim"]["precision"], 1.0)
        self.assertEqual(transfer["select"]["verbatim"]["recall"], 1.0)
        self.assertEqual(transfer["select"]["oracle"]["precision"], 1.0)
        self.assertGreater(transfer["select"]["verbatim"]["overTransfer"], 0)
        self.assertEqual(transfer["select"]["oracle"]["overTransfer"], 0)
        # L3: verbatim rewires nothing (recall 0); oracle rewires perfectly.
        self.assertEqual(transfer["adapt"]["verbatim"]["recall"], 0.0)
        self.assertEqual(transfer["adapt"]["oracle"]["recall"], 1.0)
        self.assertEqual(transfer["adapt"]["oracle"]["precision"], 1.0)

    def test_real_reuse_improved_selection_and_projection(self):
        from benchmark.evaluate import evaluate
        result = evaluate(generate_episodes(seed=8, episodes_per_mechanism=2))
        real = result["realReuse"]
        # Selection is fixed by the kind-level edge-structure stage-2 (was 0.14
        # with the kind-LCS); the residual < 1 comes from select targets whose
        # added (task-specific) edges resemble another source's structure.
        self.assertGreater(real["selectionAccuracy"], 0.5)
        self.assertLessEqual(real["selectionAccuracy"], 1.0)
        # Derive capability given the correct backbone / edit plan: perfect.
        self.assertEqual(real["select"]["precision"], 1.0)
        self.assertEqual(real["select"]["recall"], 1.0)
        self.assertEqual(real["select"]["overTransfer"], 0)
        self.assertEqual(real["adapt"]["precision"], 1.0)
        self.assertEqual(real["adapt"]["recall"], 1.0)


if __name__ == "__main__":
    unittest.main()
