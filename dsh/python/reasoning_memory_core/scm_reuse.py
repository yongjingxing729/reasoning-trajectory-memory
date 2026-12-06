"""causalModel reuse layer: layered-graph merge, gated matching, behaviour-plan
derivation, adherence measurement, and ITT statistics.

Split from scm_graph.py to respect the structure guard. Deterministic and
stdlib-only: the merge keeps inherited evidence honest (weakened overrides are
audited, never silently inflated), matching runs the three-stage reuse gate,
derivation projects the causal graph into an executable behaviour plan with
evidence levels attached (plus deterministic H3 negative controls), and
adherence/ITT provide the measurable checks that the graph really drove
behaviour (docs/step2-causal-graph-design.md §6-§7).
"""

from __future__ import annotations

import math
import random
from typing import Any

from .scm_emotion import collect_emotion_stimuli
from .scm_graph import _round
from .scm_rule import collect_rules

# Evidence weights for the reuse ranking (docs/step2 §6): intervention
# evidence dominates, then observational, then axioms and bare temporal edges.
EVIDENCE_WEIGHT = {
    "temporal_only": 0.5,
    "observational": 2.0,
    "intervention_supported": 3.0,
    "domain_assumption": 1.0,
}

# Ordered weakest -> strongest; used by the merge discipline so a specific
# override can never claim evidence strength it does not carry itself.
EVIDENCE_RANK = {
    "temporal_only": 0,
    "domain_assumption": 1,
    "observational": 2,
    "intervention_supported": 3,
}


def merge_scm_graphs(base: dict[str, Any], specific: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Deterministic inheritance merge: the specific graph is a delta over the
    generic base. By default the specific graph inherits every base edge and
    overrides by endpoint pair; when it declares `inheritEdgeIds`, only that
    whitelist — the reusable backbone the specific task extracts from the
    generic graph — is carried over, together with its endpoint nodes. An
    overriding edge that weakens inherited evidence is kept at its own level
    and audited with a warning — evidence strength is never borrowed and never
    silently inflated (docs/step2 layered-graph discipline).
    """
    if not isinstance(base, dict) or not isinstance(specific, dict):
        raise ValueError("merge_scm_graphs requires two graph objects")
    base_nodes = base.get("nodes") if isinstance(base.get("nodes"), list) else []
    base_edges = base.get("edges") if isinstance(base.get("edges"), list) else []
    specific_nodes = specific.get("nodes") if isinstance(specific.get("nodes"), list) else []
    specific_edges = specific.get("edges") if isinstance(specific.get("edges"), list) else []

    audit: list[dict[str, Any]] = []
    inherit_ids = specific.get("inheritEdgeIds") if isinstance(specific.get("inheritEdgeIds"), list) else []
    selective = bool(inherit_ids)
    fixed_ids = {str(edge.get("edgeId")) for edge in base_edges if isinstance(edge, dict) and edge.get("inheritance") == "fixed"}
    if selective:
        inherit_set = {str(edge_id) for edge_id in inherit_ids} | fixed_ids
        kept_base_edges = [edge for edge in base_edges if isinstance(edge, dict) and str(edge.get("edgeId")) in inherit_set]
        dropped = len([edge for edge in base_edges if isinstance(edge, dict)]) - len(kept_base_edges)
        kept_node_ids: set[str] = set()
        for edge in kept_base_edges:
            kept_node_ids.add(str(edge.get("sourceId", "")))
            kept_node_ids.add(str(edge.get("targetId", "")))
        base_nodes_kept = [node for node in base_nodes if isinstance(node, dict) and node.get("id") in kept_node_ids]
        if dropped:
            audit.append({
                "edgeId": "",
                "kind": "edges_not_inherited",
                "message": f"{dropped} base edge(s) were not inherited by the selective whitelist",
            })
        if fixed_ids:
            audit.append({
                "edgeId": "",
                "kind": "fixed_edges_inherited",
                "message": f"{len(fixed_ids)} non-overridable base edge(s) were always inherited regardless of the whitelist",
            })
    else:
        kept_base_edges = [edge for edge in base_edges if isinstance(edge, dict)]
        base_nodes_kept = [node for node in base_nodes if isinstance(node, dict)]

    nodes_by_id: dict[str, dict[str, Any]] = {node["id"]: node for node in base_nodes_kept}
    for node in specific_nodes:
        if isinstance(node, dict):
            nodes_by_id[node["id"]] = node

    fixed_pairs = {(edge["sourceId"], edge["targetId"]) for edge in kept_base_edges if edge.get("inheritance") == "fixed"}
    edges_by_pair: dict[tuple[str, str], dict[str, Any]] = {
        (edge["sourceId"], edge["targetId"]): edge for edge in kept_base_edges
    }
    for edge in specific_edges:
        if not isinstance(edge, dict):
            continue
        pair = (edge["sourceId"], edge["targetId"])
        if pair in fixed_pairs:
            audit.append({
                "edgeId": edge.get("edgeId"),
                "kind": "fixed_edge_not_overridable",
                "message": (
                    f"specific edge {pair[0]}->{pair[1]} cannot override the non-overridable "
                    "(fixed) generic edge; the base edge is kept unchanged"
                ),
            })
            continue
        inherited = edges_by_pair.get(pair)
        if inherited is not None:
            inherited_level = inherited.get("evidenceLevel", "temporal_only")
            override_level = edge.get("evidenceLevel", "temporal_only")
            if EVIDENCE_RANK.get(override_level, 0) < EVIDENCE_RANK.get(inherited_level, 0):
                audit.append({
                    "edgeId": edge.get("edgeId"),
                    "kind": "evidence_weakened",
                    "message": (
                        f"specific override {pair[0]}->{pair[1]} carries {override_level} and "
                        f"weakens inherited {inherited_level}; merged edge keeps {override_level}"
                    ),
                })
        edges_by_pair[pair] = edge

    merged = {
        "graphId": specific.get("graphId", base.get("graphId", "")),
        "rootGraphId": base.get("rootGraphId", specific.get("rootGraphId", "")),
        "nodes": list(nodes_by_id.values()),
        "edges": list(edges_by_pair.values()),
        "scope": specific.get("scope") or base.get("scope") or {},
        "humanReview": specific.get("humanReview", "pending"),
        "frozenAt": specific.get("frozenAt"),
        "specificity": "specific",
        "extendsGraphId": str(base.get("graphId", "")),
        "provenance": specific.get("provenance") or base.get("provenance") or {},
        "causalFrame": specific.get("causalFrame") or base.get("causalFrame") or {
            "observer": "agent",
            "basis": "projection",
            "note": "causality is an observer-imposed projection (因向量), not a discovered world property",
        },
    }
    return merged, audit


def _lcs_ratio(left: list[str], right: list[str]) -> float:
    """Longest common subsequence ratio in [0,1]; empty inputs are neutral (1)."""
    if not left or not right:
        return 1.0
    previous = [0] * (len(right) + 1)
    for left_kind in left:
        current = [0] * (len(right) + 1)
        for index, right_kind in enumerate(right, start=1):
            current[index] = previous[index - 1] + 1 if left_kind == right_kind else max(previous[index], current[index - 1])
        previous = current
    return previous[-1] / max(len(left), len(right))


def _edge_kind_pairs(graph: dict[str, Any]) -> list[tuple[str, str]]:
    """Kind-level causal edge signature: (sourceKind, targetKind) pairs. This is
    invariant to node identity/renaming (an S-variable swap keeps its kind), so
    it discriminates mechanisms that share the same node-kind skeleton."""
    kind_by_id = {node.get("id"): node.get("kind") for node in (graph.get("nodes") or []) if isinstance(node, dict)}
    return [
        (kind_by_id.get(edge.get("sourceId")), kind_by_id.get(edge.get("targetId")))
        for edge in (graph.get("edges") or [])
        if isinstance(edge, dict) and edge.get("type") == "causal"
    ]


def _multiset_jaccard(left: list[Any], right: list[Any]) -> float:
    """Multiset Jaccard: sum(min counts) / sum(max counts) over unique items."""
    left_counter: dict[Any, int] = {}
    right_counter: dict[Any, int] = {}
    for item in left:
        left_counter[item] = left_counter.get(item, 0) + 1
    for item in right:
        right_counter[item] = right_counter.get(item, 0) + 1
    keys = set(left_counter) | set(right_counter)
    inter = sum(min(left_counter.get(key, 0), right_counter.get(key, 0)) for key in keys)
    union = sum(max(left_counter.get(key, 0), right_counter.get(key, 0)) for key in keys)
    return _round(inter / union, 4) if union else 0.0


def match_scm_graphs(graphs: list[Any], task: dict[str, Any], limit: int = 5) -> dict[str, Any]:
    """Three-stage reuse gate over stored candidate graphs.

    Stage 1 applicability: hard gates on versions/permissions/tools;
    unassessable state preconditions ask instead of guessing; task patterns
    are a weak prior only (recall), never a hard gate. Stage 2 mechanism
    correspondence: when the task carries `edgeKindPairs`, the graph's
    kind-level causal edge signature ((sourceKind, targetKind) multiset) is
    matched against it — invariant to node renaming, so same-skeleton
    mechanisms become distinguishable; otherwise it falls back to the LCS over
    the time-ordered node-kind sequence. Stage 3 evidence & risk ranking:
    evidence-level-weighted confidence minus counterexample load. Fully
    rejected graphs never match; rejected edges are excluded from scoring.
    Deterministic ordering: gate rank, then structure/mechanism, then evidence,
    then pattern compatibility, then id.
    """
    if not isinstance(graphs, list):
        raise ValueError("scm_match requires a graphs list")
    task_versions = set(str(value) for value in (task.get("versions") or []))
    task_permissions = set(str(value) for value in (task.get("permissions") or []))
    task_tools = set(str(value) for value in (task.get("tools") or []))
    task_patterns = set(str(value) for value in (task.get("taskPatterns") or []))
    observations = " ".join(str(value) for value in (task.get("stateObservations") or []))
    task_kinds = [str(kind) for kind in (task.get("kindSequence") or [])]
    observed_edge_kinds = task.get("edgeKindPairs")
    if not isinstance(observed_edge_kinds, list):
        observed_edge_kinds = None
    else:
        observed_edge_kinds = [tuple(pair) for pair in observed_edge_kinds if isinstance(pair, (list, tuple)) and len(pair) == 2]
    gate_order = {"pass": 0, "ask": 1, "reject": 2}

    candidates: list[dict[str, Any]] = []
    for graph in graphs:
        if not isinstance(graph, dict):
            continue
        edges = graph.get("edges")
        if not isinstance(edges, list):
            edges = []
        active_edges = [edge for edge in edges if isinstance(edge, dict) and edge.get("humanReview") != "rejected"]
        if edges and not active_edges:
            continue  # fully rejected graphs never enter matching

        scope = graph.get("scope") if isinstance(graph.get("scope"), dict) else {}
        reject_reasons: list[str] = []
        graph_versions = [str(value) for value in (scope.get("versions") or [])]
        if graph_versions and not any(value in task_versions for value in graph_versions):
            reject_reasons.append("version")
        graph_permissions = [str(value) for value in (scope.get("permissions") or [])]
        if graph_permissions and not any(value in task_permissions for value in graph_permissions):
            reject_reasons.append("permissions")
        graph_tools = [str(value) for value in (scope.get("toolsRequired") or [])]
        if graph_tools and not any(value in task_tools for value in graph_tools):
            reject_reasons.append("tools")

        preconditions = [str(value) for value in (scope.get("statePreconditions") or [])]
        unassessed = [precondition for precondition in preconditions if precondition not in observations]
        gate = "pass"
        gate_reason = ""
        if reject_reasons:
            gate, gate_reason = "reject", ",".join(reject_reasons)
        elif unassessed:
            gate, gate_reason = "ask", "preconditions_unassessed"

        node_kinds: list[str] = []
        for node in graph.get("nodes") or []:
            if isinstance(node, dict) and isinstance(node.get("kind"), str):
                node_kinds.append((int(node.get("timeIndex", 0)), node["kind"]))
        node_kinds.sort(key=lambda pair: pair[0])
        mechanism = _round(_lcs_ratio([kind for _, kind in node_kinds], task_kinds), 4)
        structure_match = _multiset_jaccard(_edge_kind_pairs(graph), observed_edge_kinds) if observed_edge_kinds is not None else None

        evidence = 0.0
        intervention_edges = 0
        counterexamples = 0
        confidence_sum = 0.0
        for edge in active_edges:
            level = edge.get("evidenceLevel", "temporal_only")
            evidence += EVIDENCE_WEIGHT.get(level, 0.5) * (1.0 + float(edge.get("confidence", 0)))
            if level == "intervention_supported":
                intervention_edges += 1
            counterexamples += len(edge.get("counterexampleIds") or [])
            confidence_sum += float(edge.get("confidence", 0))
        confidence_mean = _round(confidence_sum / len(active_edges), 4) if active_edges else 0.0

        graph_patterns = set(str(value) for value in (scope.get("taskPatterns") or []))
        candidates.append({
            "graphId": str(graph.get("graphId", "")),
            "rootGraphId": str(graph.get("rootGraphId", "")),
            "gate": gate,
            "gateReason": gate_reason,
            "mechanismMatch": mechanism,
            "structureMatch": structure_match,
            "evidenceScore": _round(evidence, 4),
            "confidenceMean": confidence_mean,
            "interventionEdges": intervention_edges,
            "counterexamples": counterexamples,
            "patternCompatible": not graph_patterns or bool(graph_patterns & task_patterns),
            "frozen": graph.get("frozenAt") is not None,
        })

    candidates.sort(key=lambda candidate: (
        gate_order.get(candidate["gate"], 2),
        -(candidate["structureMatch"] if candidate["structureMatch"] is not None else 0.0),
        -candidate["evidenceScore"],
        -candidate["mechanismMatch"],
        not candidate["patternCompatible"],
        candidate["graphId"],
    ))
    try:
        cap = max(1, min(20, int(limit)))
    except (TypeError, ValueError):
        cap = 5
    return {"candidates": candidates[:cap], "evaluated": len(candidates)}


def _apply_edit_plan(graph: dict[str, Any], edit_plan: list[dict[str, Any]]) -> dict[str, Any]:
    """Rewire the graph's edges per an edge-level edit plan (L3 adapt), adding
    prime nodes for any new endpoints. Deterministic and non-mutating."""
    nodes_by_id = {node["id"]: node for node in (graph.get("nodes") or []) if isinstance(node, dict)}
    nodes = list(nodes_by_id.values())
    rewire_map = {edit["edgeId"]: (edit["newSourceId"], edit["newTargetId"]) for edit in edit_plan if isinstance(edit, dict)}
    edges: list[dict[str, Any]] = []
    for edge in (graph.get("edges") or []):
        if not isinstance(edge, dict):
            continue
        pair = rewire_map.get(edge.get("edgeId"))
        if pair is None:
            edges.append(edge)
            continue
        new_src, new_tgt = pair
        for new_id, old_id in ((new_src, edge.get("sourceId")), (new_tgt, edge.get("targetId"))):
            if new_id != old_id and new_id not in nodes_by_id and old_id in nodes_by_id:
                new_node = dict(nodes_by_id[old_id])
                new_node["id"] = new_id
                new_node["text"] = f"{new_node.get('text', '')}（目标环境变体）"
                nodes_by_id[new_id] = new_node
                nodes.append(new_node)
        edge = dict(edge)
        edge["sourceId"] = new_src
        edge["targetId"] = new_tgt
        edges.append(edge)
    adapted = dict(graph)
    adapted["nodes"] = nodes
    adapted["edges"] = edges
    return adapted


def derive_behavior_plan(
    graph: dict[str, Any],
    base: dict[str, Any] | None = None,
    derange: str = "none",
    reuse_mode: str = "verbatim",
    shared_edge_ids: list[str] | None = None,
    edit_plan: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compile a causalModel into a behaviour plan the model executes.

    The plan is the causal graph's projection into the action space: every
    action node becomes a step, intervention-supported outgoing edges attach
    expected state changes and verification demands, temporal/axiom steps get
    an explicit rollback-check demand, and counterexamples become
    prohibitions. With a base graph the specific delta is merged first
    (inheritance semantics); the merge audit is returned verbatim. Nothing
    here creates new causal claims — it only re-renders stored edges with
    their evidence levels attached (docs/step2 derivation layer).

    `derange` builds the H3 negative controls with identical length/format:
    'reverse' flips each step's expected changes (and clears verifications),
    'scramble' deterministically shuffles step texts (seed 20261129). Both
    keep the causal content corrupted while everything else is unchanged.

    `reuse_mode` projects the graph through the transfer ladder: 'verbatim'
    carries every causal edge (the naive baseline); 'select' carries only the
    `shared_edge_ids` (the L2 shared backbone); 'adapt' applies `edit_plan`
    (edge-level rewires, L3) before compiling.
    """
    merged = graph
    merge_audit: list[dict[str, Any]] = []
    if base is not None:
        merged, merge_audit = merge_scm_graphs(base, graph)
    if reuse_mode == "adapt" and edit_plan is not None:
        merged = _apply_edit_plan(merged, edit_plan)
    nodes_by_id = {node["id"]: node for node in merged.get("nodes") or [] if isinstance(node, dict)}
    edges = [edge for edge in (merged.get("edges") or []) if isinstance(edge, dict)]
    if reuse_mode == "select" and shared_edge_ids is not None:
        keep = set(shared_edge_ids)
        edges = [edge for edge in edges if edge.get("type") != "causal" or edge.get("edgeId") in keep]

    steps: list[dict[str, Any]] = []
    action_nodes = sorted(
        [node for node in (merged.get("nodes") or []) if isinstance(node, dict) and node.get("kind") == "action"],
        key=lambda node: (int(node.get("timeIndex", 0)), str(node.get("id", ""))),
    )
    for node in action_nodes:
        outgoing = [edge for edge in edges if edge.get("sourceId") == node["id"] and edge.get("type") == "causal"]
        levels = [edge.get("evidenceLevel", "temporal_only") for edge in outgoing] or ["temporal_only"]
        max_level = max(levels, key=lambda level: EVIDENCE_RANK.get(level, 0))
        expected_changes: list[str] = []
        verifications: list[str] = []
        prohibitions: list[str] = []
        demands: list[dict[str, str]] = [{"kind": "invoke_tool", "intent": str(node.get("text", ""))[:200]}]
        for edge in outgoing:
            target_text = str(nodes_by_id.get(edge.get("targetId", ""), {}).get("text", ""))[:120]
            if target_text:
                expected_changes.append(target_text)
            if edge.get("evidenceLevel") == "intervention_supported":
                verifications.append(f"验证「{str(edge.get('estimand', ''))[:120]}」：该预期状态变化应成立")
                demands.append({"kind": "verify", "intent": f"核对 {target_text}"})
            counterexamples = edge.get("counterexampleIds") or []
            if counterexamples:
                prohibitions.append(f"{len(counterexamples)} 个反例表明此步骤可能失效，先核对适用前提")
        if max_level in ("temporal_only", "domain_assumption"):
            demands.append({"kind": "rollback_check", "intent": "该步骤仅为时间顺序候选（未验证），执行前重新核实当前环境状态"})
        steps.append({
            "index": len(steps),
            "nodeId": str(node.get("id", "")),
            "kind": "action",
            "text": str(node.get("text", ""))[:400],
            "evidenceLevel": max_level,
            "expectedChanges": expected_changes,
            "verifications": verifications,
            "prohibitions": prohibitions,
            "moduleDemands": demands,
        })

    for node in sorted(
        [node for node in (merged.get("nodes") or []) if isinstance(node, dict) and node.get("kind") == "validation"],
        key=lambda node: (int(node.get("timeIndex", 0)), str(node.get("id", ""))),
    ):
        steps.append({
            "index": len(steps),
            "nodeId": str(node.get("id", "")),
            "kind": "validation",
            "text": str(node.get("text", ""))[:400],
            "evidenceLevel": "domain_assumption",
            "expectedChanges": [],
            "verifications": [],
            "prohibitions": [],
            "moduleDemands": [{"kind": "verify", "intent": "独立验证器核对最终状态"}],
        })

    if derange == "reverse":
        for step in steps:
            step["expectedChanges"] = list(reversed(step["expectedChanges"]))
            step["verifications"] = []
            step["prohibitions"].append("【负控制】预期方向已按因果图反向注入，用于内容忠实度检验")
    elif derange == "scramble":
        shuffled = [step["text"] for step in steps]
        generator = random.Random(20261129)
        generator.shuffle(shuffled)
        for step, text in zip(steps, shuffled):
            step["text"] = text
            step["prohibitions"].append("【负控制】步骤内容已确定性打乱，用于内容忠实度检验")

    intervention_steps = sum(1 for step in steps if step["evidenceLevel"] == "intervention_supported")
    emotion_stimuli = collect_emotion_stimuli(merged)
    emotion_stimulus = emotion_stimuli[0] if emotion_stimuli else None
    constraints = [
        {"nodeId": rule["nodeId"], "text": rule["text"], "necessity": rule["necessity"], "modality": rule["modality"]}
        for rule in collect_rules(merged) if rule["necessity"] == "required"
    ]
    note = (
        f"行为计划由因果图 {merged.get('graphId', '')} 派生（{'特定图，已与通用图合并' if base is not None else '图'}）："
        f"步骤按因果路径拓扑序排列，每条步骤标注其边的证据等级；{intervention_steps} 个步骤带干预证据，"
        "其余为候选步骤，执行前需按验证点核对。"
    )
    if emotion_stimulus is not None:
        note += f"；已注入情感1（{emotion_stimulus['injection']}）"
    if constraints:
        note += f"；{len(constraints)} 条必要规则（required）作为硬约束必须满足"
    if derange != "none":
        note = f"【{derange} 负控制】{note}"
    return {
        "graphId": str(merged.get("graphId", "")),
        "specificity": merged.get("specificity", "generic"),
        "steps": steps,
        "mergeAudit": merge_audit,
        "emotionStimulus": emotion_stimulus,
        "constraints": constraints,
        "note": note,
    }


def scm_stats(events: list[Any]) -> dict[str, Any]:
    """Per-arm success statistics and the SCM-vs-placebo risk difference with
    a normal-approximation 95% CI. Pure deterministic arithmetic (stdlib
    math only): the ITT readout for the causal graph's real effect. Returns
    per-arm {n, success, rate} plus {ard, ciLow, ciHigh, note}; empty cells
    yield nulls, never invented numbers.
    """
    counts: dict[str, dict[str, int]] = {}
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        arm = str(event.get("arm", ""))
        outcome = event.get("outcome")
        if arm not in ("scm", "placebo", "no_memory") or outcome not in ("success", "fail"):
            continue
        cell = counts.setdefault(arm, {"n": 0, "success": 0})
        cell["n"] += 1
        if outcome == "success":
            cell["success"] += 1

    arms: dict[str, dict[str, Any]] = {}
    for arm in ("scm", "placebo", "no_memory"):
        cell = counts.get(arm)
        if cell and cell["n"] > 0:
            arms[arm] = {
                "n": cell["n"],
                "success": cell["success"],
                "rate": round(cell["success"] / cell["n"], 4),
            }
        else:
            arms[arm] = {"n": 0, "success": 0, "rate": None}

    def _rate(arm: str) -> float | None:
        return arms[arm]["rate"] if arms[arm]["n"] > 0 else None

    scm_rate = _rate("scm")
    placebo_rate = _rate("placebo")
    ard: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    note = ""
    if scm_rate is None or placebo_rate is None:
        note = "ITT not identifiable: both the scm and placebo arms need at least one recorded outcome."
    else:
        ard = round(scm_rate - placebo_rate, 4)
        n1 = arms["scm"]["n"]
        n0 = arms["placebo"]["n"]
        variance = (scm_rate * (1 - scm_rate) / n1) + (placebo_rate * (1 - placebo_rate) / n0)
        margin = 1.96 * math.sqrt(variance)
        ci_low = round(max(-1.0, ard - margin), 4)
        ci_high = round(min(1.0, ard + margin), 4)
        note = "ITT risk difference (SCM arm minus placebo arm) with a normal-approximation 95% CI; report n per arm."
    return {"arms": arms, "ard": ard, "ciLow": ci_low, "ciHigh": ci_high, "note": note}


def adherence_ratio(planned: list[Any], actual: list[Any]) -> float:
    """Execution adherence: LCS ratio between the planned and the actual
    action-kind sequence. Empty plans match nothing; identity is 1.0."""
    planned_kinds = [str(value) for value in (planned if isinstance(planned, list) else [])]
    actual_kinds = [str(value) for value in (actual if isinstance(actual, list) else [])]
    if not planned_kinds:
        return 0.0
    if not actual_kinds:
        return 0.0
    return _round(_lcs_ratio(planned_kinds, actual_kinds), 4)
