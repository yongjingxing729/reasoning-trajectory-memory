"""Schema validation for the causal-reuse benchmark JSONL.

Validates one record (a single JSONL line) against schemaVersion 1 of the
causal-reuse benchmark format, including the v1 three-difficulty transfer
ladder (docs/benchmark-transfer-ladder.md). Mirrors test/eval/validate_schema.py
style: return a list of human-readable problems; an empty list means valid.
"""

from __future__ import annotations

from typing import Any

KINDS = {"task_condition", "rule", "initial_state", "environment_state", "observation", "action", "validation", "outcome"}
EDGE_TYPES = {"causal", "measurement", "definitional"}
EVIDENCE_LEVELS = {"temporal_only", "observational", "intervention_supported", "domain_assumption"}
ROLES = {"source", "target_compatible", "target_mismatch"}
ARMS = {"scm", "placebo", "no_memory"}
SPLITS = {"train", "dev", "test"}
ABSTRACTIONS = {"concrete", "partial", "abstract"}
TRANSFER_LEVELS = {"direct", "select", "adapt"}
LEVEL_TO_DIFFICULTY = {"direct": 1, "select": 2, "adapt": 3}


def validate_record(line: Any) -> list[str]:
    problems: list[str] = []
    if not isinstance(line, dict):
        return ["record must be an object"]
    if line.get("schemaVersion") != 1:
        return [f"unsupported schemaVersion: {line.get('schemaVersion')!r} (expected 1)"]

    record = line.get("record")
    if not isinstance(record, dict):
        return ["record must be an object"]
    for field in ("episodeId", "split", "taskFamily", "taskPattern", "role", "arm", "mechanismId"):
        if not record.get(field):
            problems.append(f"missing required field: {field}")
    if record.get("role") not in ROLES:
        problems.append(f"invalid role: {record.get('role')!r}")
    if record.get("arm") not in ARMS:
        problems.append(f"invalid arm: {record.get('arm')!r}")
    if record.get("split") not in SPLITS:
        problems.append(f"invalid split: {record.get('split')!r}")

    variables = record.get("variables")
    if not isinstance(variables, list) or not variables:
        problems.append("variables must be a non-empty array")
        return problems
    seen_ids: set[str] = set()
    for variable in variables:
        if not isinstance(variable, dict):
            problems.append("every variable must be an object")
            continue
        var_id = variable.get("id")
        if not isinstance(var_id, str) or not var_id:
            problems.append(f"variable missing id")
        elif var_id in seen_ids:
            problems.append(f"duplicate variable id: {var_id}")
        else:
            seen_ids.add(var_id)
        if variable.get("kind") not in KINDS:
            problems.append(f"variable {var_id!r} has invalid kind: {variable.get('kind')!r}")
        if not variable.get("text"):
            problems.append(f"variable {var_id!r} missing text")

    gold = record.get("goldScm")
    if not isinstance(gold, dict):
        problems.append("goldScm must be an object (synthetic line requires it)")
        return problems
    if not gold.get("mechanismId"):
        problems.append("goldScm missing mechanismId")
    edges = gold.get("edges")
    if not isinstance(edges, list) or not edges:
        problems.append("goldScm.edges must be a non-empty array")
        return problems
    seen_pairs: set[tuple[str, str]] = set()
    gold_edge_ids: set[str] = set()
    causal_gold_ids: set[str] = set()
    for edge in edges:
        if not isinstance(edge, dict):
            problems.append("every gold edge must be an object")
            continue
        src, tgt = edge.get("sourceId"), edge.get("targetId")
        if src not in seen_ids:
            problems.append(f"edge {src}->{tgt} references unknown source {src!r}")
        if tgt not in seen_ids:
            problems.append(f"edge {src}->{tgt} references unknown target {tgt!r}")
        if edge.get("type") not in EDGE_TYPES:
            problems.append(f"edge {src}->{tgt} has invalid type: {edge.get('type')!r}")
        if edge.get("evidenceLevel") not in EVIDENCE_LEVELS:
            problems.append(f"edge {src}->{tgt} has invalid evidenceLevel: {edge.get('evidenceLevel')!r}")
        pair = (src, tgt)
        if pair in seen_pairs:
            problems.append(f"duplicate gold edge: {src}->{tgt}")
        seen_pairs.add(pair)
        edge_id = edge.get("edgeId")
        if edge_id is not None:
            if edge_id != f"{src}_{tgt}":
                problems.append(f"gold edge {src}->{tgt} has edgeId {edge_id!r}, expected '{src}_{tgt}'")
            gold_edge_ids.add(edge_id)
            if edge.get("type") == "causal":
                causal_gold_ids.add(edge_id)

    outcome = record.get("outcome")
    if not isinstance(outcome, dict) or outcome.get("value") not in ("success", "fail"):
        problems.append("outcome.value must be success|fail")

    # The gold causal graph is an imposed projection (an observer's habit), not a
    # discovered world truth; the frame records that epistemology explicitly.
    causal_frame = record.get("causalFrame")
    if not isinstance(causal_frame, dict):
        problems.append("causalFrame must be an object (declares the observer-imposed projection)")
    elif not causal_frame.get("observer"):
        problems.append("causalFrame.observer is required")

    # --- v1 transfer ladder -------------------------------------------------
    abstraction = record.get("abstraction")
    if abstraction not in ABSTRACTIONS:
        problems.append(f"invalid abstraction: {abstraction!r}")

    difficulty = record.get("difficulty")
    if not isinstance(difficulty, int) or difficulty not in (1, 2, 3):
        problems.append("difficulty must be an int in 1..3")

    transfer = record.get("transferSpec")
    if not isinstance(transfer, dict):
        problems.append("transferSpec must be an object")
        return problems
    level = transfer.get("level")
    if level not in TRANSFER_LEVELS:
        problems.append(f"invalid transferSpec.level: {level!r}")
    elif difficulty != LEVEL_TO_DIFFICULTY[level]:
        problems.append(f"difficulty {difficulty} does not match transferSpec.level {level!r}")

    s_variables = transfer.get("sVariables")
    if not isinstance(s_variables, list):
        problems.append("transferSpec.sVariables must be an array")
    else:
        for s_var in s_variables:
            if not isinstance(s_var, dict) or not s_var.get("variable"):
                problems.append(f"every sVariable must be an object with a variable")

    backbone = transfer.get("sharedBackbone")
    backbone_ids: list[str] = []
    if not isinstance(backbone, dict):
        problems.append("transferSpec.sharedBackbone must be an object")
    else:
        raw_ids = backbone.get("edgeIds")
        if not isinstance(raw_ids, list):
            problems.append("transferSpec.sharedBackbone.edgeIds must be an array")
        else:
            backbone_ids = [str(edge_id) for edge_id in raw_ids]
            unknown = [edge_id for edge_id in backbone_ids if edge_id not in gold_edge_ids]
            if unknown:
                problems.append(f"sharedBackbone.edgeIds reference unknown edges: {unknown}")
        fraction = backbone.get("fraction")
        if not isinstance(fraction, (int, float)) or not 0 <= float(fraction) <= 1:
            problems.append("transferSpec.sharedBackbone.fraction must be a number in [0,1]")
        elif causal_gold_ids:
            expected = round(len(set(backbone_ids) & causal_gold_ids) / len(causal_gold_ids), 4)
            if abs(float(fraction) - expected) > 1e-9:
                problems.append(
                    f"sharedBackbone.fraction {fraction} does not equal |edgeIds ∩ causal| / |causal| ({expected})",
                )

    edit_plan = transfer.get("goldEditPlan")
    if not isinstance(edit_plan, dict):
        problems.append("transferSpec.goldEditPlan must be an object")
    else:
        edits = edit_plan.get("edges")
        if not isinstance(edits, list):
            problems.append("transferSpec.goldEditPlan.edges must be an array")
        else:
            for edit in edits:
                if not isinstance(edit, dict):
                    problems.append("every goldEditPlan edge must be an object")
                    continue
                if edit.get("op") != "rewire":
                    problems.append(f"goldEditPlan edge op must be 'rewire'")
                new_src = edit.get("newSourceId")
                new_tgt = edit.get("newTargetId")
                if new_src not in seen_ids or new_tgt not in seen_ids:
                    problems.append(f"goldEditPlan edge rewires to unknown endpoint {new_src}->{new_tgt}")

    # Level discipline (only for the positive reuse targets; source and
    # mismatch carry level=direct with a trivial/empty backbone).
    if record.get("role") == "target_compatible" and level in TRANSFER_LEVELS:
        backbone_set = set(backbone_ids)
        if level == "direct":
            if backbone_set != causal_gold_ids:
                problems.append("direct target must share the full causal backbone")
        elif level == "select":
            if not backbone_set or backbone_set == causal_gold_ids:
                problems.append("select target must share a non-empty proper subset of the causal backbone")
        elif level == "adapt":
            if not s_variables:
                problems.append("adapt target must declare at least one sVariable")
            if not (isinstance(edit_plan, dict) and edit_plan.get("edges")):
                problems.append("adapt target must declare a non-empty goldEditPlan")

    # requiredRules: the gold deontic rules the task must obey (规则的必要性).
    required_rules = record.get("requiredRules")
    if not isinstance(required_rules, list):
        problems.append("requiredRules must be an array")
    else:
        for rule in required_rules:
            if not isinstance(rule, dict) or not rule.get("text"):
                problems.append("every requiredRule must be an object with a text")
            elif rule.get("modality") not in ("obligatory", "forbidden", "permitted"):
                problems.append(f"requiredRule modality must be obligatory|forbidden|permitted: {rule.get('modality')!r}")
    return problems


def validate_records(records: list[Any]) -> dict[str, Any]:
    """Validate a list of records and summarize problems per episode."""
    report = {"valid": 0, "invalid": 0, "problems": {}}
    for record in records:
        episode_id = record.get("record", {}).get("episodeId", "<unknown>") if isinstance(record, dict) else "<not-object>"
        problems = validate_record(record)
        if problems:
            report["invalid"] += 1
            report["problems"][episode_id] = problems
        else:
            report["valid"] += 1
    return report
