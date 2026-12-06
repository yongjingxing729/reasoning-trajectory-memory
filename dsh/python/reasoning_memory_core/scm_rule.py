"""Rule nodes (规则) in the causal graph: hard/soft constraints whose necessity
(required vs optional) the graph records, so the derived plan can enforce them.

Frontier: PRISM (arXiv:2611.11539) learns whether a tool/condition is NECESSARY
as an intervenable causal proposition (a counterfactual necessity model); Pearl's
probability of necessity (PN) is the formal basis; deontic logic (obligatory /
forbidden / permitted) supplies the modality. A `rule` node is a deontic
necessity: a required rule must hold, or the task fails.

Deterministic and stdlib-only, like the rest of the core.
"""

from __future__ import annotations

import math
from typing import Any

from .constants import MAX_SCM_NODE_TEXT
from .scm_graph import validate_scm_graph

_SCM_NODE_SOURCES = ("event_log", "agent_claim", "system_inference", "verifier", "human")


def inject_rule(
    graph: dict[str, Any],
    rule_text: str,
    necessity: str = "required",
    modality: str = "obligatory",
    source: str = "human",
    time_index: int = -1,
    necessity_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Attach a rule node (硬性规则) to a graph, with its deontic necessity,
    modality, and (optionally) the evidence that the rule is actually necessary.

    `necessity='required'` marks a rule that must hold (violating it fails the
    task); 'optional' marks a soft guideline. `modality` is the deontic type:
    obligatory (must do), forbidden (must not do), permitted (may do).
    `necessity_evidence` records HOW the necessity was established (PRISM route:
    necessity as an intervenable causal proposition) — ``{estimand, evidenceLevel,
    evidenceIds}``; absent means the necessity is asserted (domain_assumption).
    Returns the updated graph plus the node id; the result is validated before
    return.
    """
    if not isinstance(graph, dict):
        raise ValueError("inject_rule requires a graph object")
    nodes = graph.get("nodes") if isinstance(graph.get("nodes"), list) else []
    if not nodes:
        raise ValueError("inject_rule requires a graph with at least one node")
    if necessity not in ("required", "optional"):
        necessity = "required"
    if modality not in ("obligatory", "forbidden", "permitted"):
        modality = "obligatory"
    if not isinstance(necessity_evidence, dict):
        necessity_evidence = None

    existing_ids = {str(node.get("id", "")) for node in nodes if isinstance(node, dict)}
    node_id = "r1"
    counter = 2
    while node_id in existing_ids:
        node_id = f"r{counter}"
        counter += 1

    rule_node = {
        "id": node_id,
        "kind": "rule",
        "text": str(rule_text)[:MAX_SCM_NODE_TEXT],
        "timeIndex": int(time_index),
        "source": source if source in _SCM_NODE_SOURCES else "human",
        "evidenceIds": [],
        "necessity": necessity,
        "modality": modality,
        "necessityEvidence": necessity_evidence,
    }

    updated = dict(graph)
    updated["nodes"] = [*nodes, rule_node]
    return {
        "graph": updated,
        "nodeId": node_id,
        "necessity": necessity,
        "modality": modality,
        "validation": validate_scm_graph(updated),
    }


def collect_rules(graph: dict[str, Any]) -> list[dict[str, Any]]:
    """Return every rule node as {nodeId, text, necessity, modality, necessityEvidence}."""
    nodes = graph.get("nodes") if isinstance(graph, dict) else None
    if not isinstance(nodes, list):
        return []
    return [
        {
            "nodeId": str(node.get("id", "")),
            "text": str(node.get("text", ""))[:MAX_SCM_NODE_TEXT],
            "necessity": node.get("necessity", "required"),
            "modality": node.get("modality", "obligatory"),
            "necessityEvidence": node.get("necessityEvidence"),
        }
        for node in nodes
        if isinstance(node, dict) and node.get("kind") == "rule"
    ]


def verify_rule_necessity(
    graph: dict[str, Any],
    rule_id: str,
    events: list[dict[str, Any]],
    min_arm_samples: int = 2,
    min_effect: float = 0.05,
) -> dict[str, Any]:
    """PRISM / Pearl-PN: verify a rule's necessity via a do(remove rule) counterfactual.

    `events` are intervention outcomes ``{arm: 'rule_kept'|'rule_removed',
    outcome: 'success'|'fail', eventId?}`` from a replayable sandbox. The necessity
    effect is E[Y|do(kept)] - E[Y|do(removed)]; when both arms are sampled the
    evidence is intervention-supported, otherwise observational. Attaches
    `necessityEvidence` to the rule node and returns the updated graph plus the
    estimate (with a normal-approximation 95% CI). Deterministic and stdlib-only.
    """
    if not isinstance(graph, dict):
        raise ValueError("verify_rule_necessity requires a graph object")
    kept = [e for e in events if isinstance(e, dict) and e.get("arm") == "rule_kept"]
    removed = [e for e in events if isinstance(e, dict) and e.get("arm") == "rule_removed"]
    n_kept, n_removed = len(kept), len(removed)
    kept_success = sum(1 for e in kept if e.get("outcome") == "success")
    removed_success = sum(1 for e in removed if e.get("outcome") == "success")
    kept_raw = kept_success / n_kept if n_kept else None
    removed_raw = removed_success / n_removed if n_removed else None
    kept_rate = round(kept_raw, 4) if kept_raw is not None else None
    removed_rate = round(removed_raw, 4) if removed_raw is not None else None
    effect = round(kept_raw - removed_raw, 4) if (kept_raw is not None and removed_raw is not None) else None

    ci_low = ci_high = None
    if kept_raw is not None and removed_raw is not None and n_kept and n_removed:
        variance = kept_raw * (1 - kept_raw) / n_kept + removed_raw * (1 - removed_raw) / n_removed
        margin = 1.96 * math.sqrt(variance)
        ci_low = round(max(-1.0, effect - margin), 4)
        ci_high = round(min(1.0, effect + margin), 4)

    identifiable = n_kept >= max(1, min_arm_samples) and n_removed >= max(1, min_arm_samples)
    evidence = {
        "estimand": "E[Y|do(rule kept)] - E[Y|do(rule removed)]",
        "evidenceLevel": "intervention_supported" if identifiable else "observational",
        "evidenceIds": [str(e.get("eventId")) for e in events if isinstance(e, dict) and e.get("eventId")],
    }

    found = False
    updated = dict(graph)
    updated["nodes"] = []
    for node in (graph.get("nodes") or []):
        if isinstance(node, dict) and node.get("id") == rule_id and node.get("kind") == "rule":
            node = dict(node)
            node["necessityEvidence"] = evidence
            found = True
        updated["nodes"].append(node)

    return {
        "graph": updated,
        "ruleId": rule_id,
        "found": found,
        "keptRate": kept_rate,
        "removedRate": removed_rate,
        "effect": effect,
        "ciLow": ci_low,
        "ciHigh": ci_high,
        "necessary": bool(effect is not None and identifiable and effect >= min_effect),
        "necessityEvidence": evidence,
        "validation": validate_scm_graph(updated),
    }
