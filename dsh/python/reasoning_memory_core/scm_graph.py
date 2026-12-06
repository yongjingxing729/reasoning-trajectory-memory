"""causalModel (SCM) validation and rules-based proposal for the reasoning-memory core.

Black-box phase discipline (docs/step2-causal-graph-design.md §2): variables
are external, time-indexed behaviour-level objects only; every edge carries an
evidenceLevel and a humanReview that stay orthogonal; the composite confidence
favours the human channel but can never upgrade evidenceLevel on its own.
Deterministic and stdlib-only, like the rest of the core.
"""

from __future__ import annotations

import re
import time
from typing import Any

from .constants import (
    MAX_SCM_EDGES,
    MAX_SCM_NODES,
    MAX_SCM_NODE_TEXT,
    MAX_SCM_QUESTIONS,
    MAX_SCM_TIMESTEPS,
    SCM_ALPHA,
    SCM_CAUSAL_FRAME_BASIS,
    SCM_EDGE_TYPES,
    SCM_EVIDENCE_LEVELS,
    SCM_INHERITANCE,
    SCM_MODALITY,
    SCM_NECESSITY,
    SCM_NODE_KINDS,
    SCM_NODE_SOURCES,
    SCM_QUESTION_TYPES,
    SCM_REVIEW_STATES,
)

_NODE_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")

SCM_SPECIFICITIES = ("generic", "specific")

_WORD_RE = re.compile(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]")


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def _round(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def composite_confidence(human_weight: float, model_correlation: float, alpha: float = SCM_ALPHA) -> float:
    """Human-primary composite confidence: alpha*human + (1-alpha)*model."""
    return _round(_clamp(alpha * float(human_weight) + (1.0 - alpha) * float(model_correlation), 0.0, 1.0))


def _text_tokens(text: str) -> set[str]:
    return {token.lower() for token in _WORD_RE.findall(str(text))}


def jaccard(left: str, right: str) -> float:
    left_tokens = _text_tokens(left)
    right_tokens = _text_tokens(right)
    union = left_tokens | right_tokens
    if not union:
        return 0.0
    return _round(len(left_tokens & right_tokens) / len(union), 4)


def validate_scm_graph(graph: Any, alpha: float = SCM_ALPHA) -> dict[str, Any]:
    """Structural invariants for a candidate causalModel.

    Enforces the docs/step2 §2.3 + appendix B.9 invariants: DAG over all
    edges, time-monotone causal edges, definitional edges only into outcome,
    evidence-level upgrade prerequisites, composite-confidence consistency,
    and the caps. Returns {ok, errors, warnings}; never mutates the input.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(graph, dict):
        return {"ok": False, "errors": ["graph must be an object"], "warnings": []}
    specificity = graph.get("specificity", "generic")
    extends_graph_id = str(graph.get("extendsGraphId", ""))
    if specificity not in SCM_SPECIFICITIES:
        errors.append(f"unsupported specificity: {specificity!r}")
    if specificity == "specific" and not extends_graph_id:
        errors.append("a specific graph must declare a non-empty extendsGraphId (it is a delta over a generic base)")
    if specificity == "generic" and extends_graph_id:
        warnings.append("a generic graph should leave extendsGraphId empty")
    causal_frame = graph.get("causalFrame")
    if causal_frame is not None:
        if not isinstance(causal_frame, dict):
            errors.append("causalFrame must be an object")
        else:
            if causal_frame.get("basis") not in SCM_CAUSAL_FRAME_BASIS:
                errors.append(f"unsupported causalFrame.basis: {causal_frame.get('basis')!r} (expected 'projection')")
            if not str(causal_frame.get("observer", "")).strip():
                errors.append("causalFrame.observer must be a non-empty string")
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return {"ok": False, "errors": ["nodes and edges must be arrays"], "warnings": []}
    if not 1 <= len(nodes) <= MAX_SCM_NODES:
        errors.append(f"graph must have 1-{MAX_SCM_NODES} nodes")
    if not 0 <= len(edges) <= MAX_SCM_EDGES:
        errors.append(f"graph must have 0-{MAX_SCM_EDGES} edges")

    node_ids: set[str] = set()
    node_time: dict[str, int] = {}
    node_kind: dict[str, str] = {}
    for node in nodes:
        if not isinstance(node, dict):
            errors.append("every node must be an object")
            continue
        node_id = node.get("id")
        kind = node.get("kind")
        text = node.get("text")
        source = node.get("source")
        time_index = node.get("timeIndex")
        if not isinstance(node_id, str) or not _NODE_ID_RE.fullmatch(node_id):
            errors.append(f"invalid node id: {node_id!r}")
            continue
        if node_id in node_ids:
            errors.append(f"duplicate node id: {node_id}")
            continue
        node_ids.add(node_id)
        if kind not in SCM_NODE_KINDS:
            errors.append(f"unsupported node kind on {node_id}: {kind!r}")
        node_kind[node_id] = str(kind)
        if not isinstance(time_index, int) or not (
            (-1 <= time_index <= MAX_SCM_TIMESTEPS) if kind in ("task_condition", "emotion", "rule") else (0 <= time_index <= MAX_SCM_TIMESTEPS)
        ):
            errors.append(f"node {node_id} timeIndex must be 0-{MAX_SCM_TIMESTEPS} (task_condition/emotion/rule may use -1)")
        node_time[node_id] = int(time_index)
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_SCM_NODE_TEXT:
            errors.append(f"node {node_id} text must contain 1-{MAX_SCM_NODE_TEXT} characters")
        if source not in SCM_NODE_SOURCES:
            errors.append(f"unsupported node source on {node_id}: {source!r}")

        emotion_stimulus = node.get("emotionStimulus")
        if emotion_stimulus is not None:
            if kind != "emotion":
                errors.append(f"node {node_id} carries emotionStimulus but is not an emotion node")
            elif not isinstance(emotion_stimulus, dict):
                errors.append(f"node {node_id} emotionStimulus must be an object")
            else:
                stimuli = emotion_stimulus.get("stimuli")
                if not isinstance(stimuli, list) or not stimuli or not all(
                    isinstance(item, str) and item.strip() for item in stimuli
                ):
                    errors.append(f"node {node_id} emotionStimulus.stimuli must be a non-empty list of strings")
                axis = emotion_stimulus.get("axis")
                if not isinstance(axis, str) or not axis.strip():
                    errors.append(f"node {node_id} emotionStimulus.axis must be a non-empty string")
                if emotion_stimulus.get("action") not in ("eradicate",):
                    errors.append(f"node {node_id} emotionStimulus.action must be 'eradicate' (do-intervention, not counterfactual)")
        elif kind == "emotion":
            warnings.append(f"emotion node {node_id} has no emotionStimulus; it will not inject anything")

        necessity = node.get("necessity")
        if necessity is not None:
            if necessity not in SCM_NECESSITY:
                errors.append(f"node {node_id} necessity must be 'required'|'optional': {necessity!r}")
            elif kind != "rule":
                warnings.append(f"node {node_id} carries necessity but is not a rule node")
        elif kind == "rule":
            warnings.append(f"rule node {node_id} has no necessity; defaults to 'required'")

        modality = node.get("modality")
        if modality is not None:
            if modality not in SCM_MODALITY:
                errors.append(f"node {node_id} modality must be 'obligatory'|'forbidden'|'permitted': {modality!r}")
            elif kind != "rule":
                warnings.append(f"node {node_id} carries modality but is not a rule node")
        elif kind == "rule":
            warnings.append(f"rule node {node_id} has no modality; defaults to 'obligatory'")

        necessity_evidence = node.get("necessityEvidence")
        if necessity_evidence is not None:
            if not isinstance(necessity_evidence, dict):
                errors.append(f"node {node_id} necessityEvidence must be an object")
            else:
                if not str(necessity_evidence.get("estimand", "")).strip():
                    errors.append(f"node {node_id} necessityEvidence.estimand must be a non-empty string")
                if necessity_evidence.get("evidenceLevel") not in SCM_EVIDENCE_LEVELS:
                    errors.append(f"node {node_id} necessityEvidence.evidenceLevel must be a valid SCM evidence level")
                if not isinstance(necessity_evidence.get("evidenceIds"), list):
                    errors.append(f"node {node_id} necessityEvidence.evidenceIds must be an array")
        elif kind == "rule" and necessity == "required":
            warnings.append(
                f"required rule {node_id} has no necessityEvidence; its necessity is asserted "
                "(domain_assumption), not intervention-verified (PRISM/Pearl-PN route)",
            )

    adjacency: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    indegree = {node_id: 0 for node_id in node_ids}
    seen_edges: set[tuple[str, str]] = set()
    for edge in edges:
        if not isinstance(edge, dict):
            errors.append("every edge must be an object")
            continue
        source_id = edge.get("sourceId")
        target_id = edge.get("targetId")
        edge_type = edge.get("type")
        evidence = edge.get("evidenceLevel", "temporal_only")
        review = edge.get("humanReview", "pending")
        if source_id not in node_ids or target_id not in node_ids:
            errors.append(f"edge endpoint does not refer to a graph node: {source_id}->{target_id}")
            continue
        if source_id == target_id:
            errors.append(f"self-edge is not allowed: {source_id}")
            continue
        if (source_id, target_id) in seen_edges:
            errors.append(f"duplicate edge: {source_id}->{target_id}")
            continue
        seen_edges.add((source_id, target_id))
        if edge_type not in SCM_EDGE_TYPES:
            errors.append(f"unsupported edge type on {source_id}->{target_id}: {edge_type!r}")
        if evidence not in SCM_EVIDENCE_LEVELS:
            errors.append(f"unsupported evidenceLevel on {source_id}->{target_id}: {evidence!r}")
        if review not in SCM_REVIEW_STATES:
            errors.append(f"unsupported humanReview on {source_id}->{target_id}: {review!r}")

        inheritance = edge.get("inheritance", "overridable")
        if inheritance not in SCM_INHERITANCE:
            errors.append(f"unsupported inheritance on {source_id}->{target_id}: {inheritance!r}")
        if inheritance == "fixed" and specificity == "specific":
            warnings.append(
                f"edge {source_id}->{target_id} declares inheritance=fixed on a specific graph; "
                "fixed is inherited from the generic base and has no effect here",
            )

        human_weight = edge.get("humanWeight", 0)
        model_correlation = edge.get("modelCorrelation", 0)
        if not isinstance(human_weight, (int, float)) or not 0 <= float(human_weight) <= 1:
            errors.append(f"humanWeight must be in [0,1] on {source_id}->{target_id}")
        if not isinstance(model_correlation, (int, float)) or not 0 <= float(model_correlation) <= 1:
            errors.append(f"modelCorrelation must be in [0,1] on {source_id}->{target_id}")
        raw_confidence = edge.get("confidence")
        expected = composite_confidence(human_weight, model_correlation, alpha)
        if raw_confidence is not None and (not isinstance(raw_confidence, (int, float)) or abs(float(raw_confidence) - expected) > 1e-6):
            errors.append(
                f"confidence on {source_id}->{target_id} must equal the composite "
                f"{alpha}*humanWeight + {1 - alpha}*modelCorrelation (expected {expected})",
            )

        if edge_type == "causal":
            source_time = node_time.get(source_id)
            target_time = node_time.get(target_id)
            if source_time is None or target_time is None:
                continue
            if node_kind.get(source_id) not in ("task_condition", "emotion") and target_time <= source_time:
                errors.append(
                    f"causal edge {source_id}->{target_id} is not time-monotone "
                    f"(target {target_time} must exceed source {source_time})",
                )
        if edge_type == "definitional":
            if node_kind.get(target_id) != "outcome":
                errors.append(f"definitional edge {source_id}->{target_id} must target an outcome node")
            if edge.get("effectEstimate") is not None:
                errors.append(f"definitional edge {source_id}->{target_id} must not carry an effectEstimate")
        if edge_type == "measurement":
            if node_kind.get(source_id) not in ("initial_state", "environment_state"):
                warnings.append(f"measurement edge {source_id}->{target_id} should start from a state node")
            if node_kind.get(target_id) not in ("observation", "validation"):
                warnings.append(f"measurement edge {source_id}->{target_id} should end at observation/validation")

        if evidence in ("observational", "intervention_supported"):
            estimand = str(edge.get("estimand", ""))
            sample_size = edge.get("sampleSize", 0)
            effect = edge.get("effectEstimate")
            if not estimand or not isinstance(sample_size, int) or sample_size <= 0 or effect is None:
                errors.append(
                    f"edge {source_id}->{target_id} with evidenceLevel {evidence!r} requires "
                    f"estimand, sampleSize > 0 and effectEstimate",
                )
        if evidence == "intervention_supported":
            evidence_ids = edge.get("evidenceIds")
            if not isinstance(evidence_ids, list) or not evidence_ids:
                errors.append(f"intervention_supported edge {source_id}->{target_id} requires evidenceIds")
        if evidence == "domain_assumption":
            if review == "rejected":
                errors.append(f"domain_assumption edge {source_id}->{target_id} cannot carry a rejected human review")
            elif review == "pending":
                warnings.append(f"domain_assumption edge {source_id}->{target_id} awaits a human review before freeze")
            elif not str(edge.get("reviewerRole", "")).strip():
                errors.append(f"domain_assumption edge {source_id}->{target_id} requires a reviewerRole once reviewed")

        adjacency.setdefault(source_id, []).append(target_id)
        indegree[target_id] = indegree.get(target_id, 0) + 1

    queue = [node_id for node_id in node_ids if indegree.get(node_id, 0) == 0]
    visited = 0
    while queue:
        node_id = queue.pop()
        visited += 1
        for target_id in adjacency.get(node_id, []):
            indegree[target_id] -= 1
            if indegree[target_id] == 0:
                queue.append(target_id)
    if visited != len(node_ids):
        errors.append("causalModel edges contain a cycle")

    return {"ok": not errors, "errors": errors, "warnings": warnings}


def _normalize_event(event: Any, fallback_step: int) -> tuple[dict[str, Any], list[str]] | None:
    if not isinstance(event, dict):
        return None
    step = event.get("stepIndex")
    if not isinstance(step, int):
        step = fallback_step
    text = str(event.get("text", "")).strip()
    if not text:
        return None
    kind = event.get("kind")
    if kind not in SCM_NODE_KINDS:
        kind = "action"
    source = event.get("source")
    if source not in SCM_NODE_SOURCES:
        source = "event_log"
    return {
        "id": event.get("id") if isinstance(event.get("id"), str) and _NODE_ID_RE.fullmatch(str(event.get("id"))) else f"n{step}",
        "kind": kind,
        "text": text[:MAX_SCM_NODE_TEXT],
        "timeIndex": int(step),
        "source": source,
        "evidenceIds": [],
    }, []


def propose_scm_graph(request: dict[str, Any]) -> dict[str, Any]:
    """Rules-based candidate proposal from a normalized event list.

    Selection over extraction (docs/step2 §4, Selection-vs-Extraction
    2609.34227): nodes come from event facts, edges are consecutive temporal
    links with Jaccard modelCorrelation, an optional verifier+outcome pair is
    appended when supplied, and T1/T2 questions are emitted for token-disjoint
    consecutive pairs within the budget. The result is validated before it is
    returned; nothing here uses task success as causal evidence.
    """
    raw_events = request.get("events")
    events = raw_events if isinstance(raw_events, list) else []
    budget = request.get("questionBudget", MAX_SCM_QUESTIONS)
    try:
        question_budget = max(0, min(MAX_SCM_QUESTIONS, int(budget)))
    except (TypeError, ValueError):
        question_budget = MAX_SCM_QUESTIONS

    nodes: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for index, event in enumerate(events):
        normalized, _ = _normalize_event(event, index)
        if normalized is None:
            continue
        node_id = normalized["id"]
        if node_id in used_ids:
            node_id = f"n{index}"
        used_ids.add(node_id)
        normalized["id"] = node_id
        nodes.append(normalized)

    nodes.sort(key=lambda node: (node["timeIndex"], node["id"]))
    nodes = nodes[:MAX_SCM_NODES]

    edges: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    for left, right in zip(nodes, nodes[1:]):
        correlation = jaccard(left["text"], right["text"])
        edges.append({
            "edgeId": f"{left['id']}_{right['id']}",
            "sourceId": left["id"],
            "targetId": right["id"],
            "type": "causal",
            "evidenceLevel": "temporal_only",
            "humanReview": "pending",
            "reviewerRole": "",
            "rationaleCode": "",
            "humanWeight": 0,
            "modelCorrelation": correlation,
            "confidence": composite_confidence(0, correlation),
            "estimand": "",
            "effectEstimate": None,
            "ciLow": None,
            "ciHigh": None,
            "sampleSize": 0,
            "counterexampleIds": [],
            "evidenceIds": [],
        })
        if correlation == 0.0 and len(questions) < question_budget:
            questions.append({
                "questionId": f"q_{left['id']}_{right['id']}",
                "type": "T1_direction",
                "edgeIds": [f"{left['id']}_{right['id']}"],
                "prompt": (
                    f"日志只显示「{left['text'][:60]}」之后出现「{right['text'][:60]}」，"
                    "无法判断先后是否有因果联系。"
                ),
                "options": ["前者导致后者", "后者导致前者", "存在共同原因", "无法判断"],
                "allowUnknown": True,
                "status": "pending",
            })

    verifier_text = str(request.get("verifierText", "")).strip()
    outcome = request.get("outcome")
    if verifier_text and outcome in ("success", "fail"):
        validation_node = {
            "id": "v_final",
            "kind": "validation",
            "text": verifier_text[:MAX_SCM_NODE_TEXT],
            "timeIndex": max((node["timeIndex"] for node in nodes), default=0) + 1,
            "source": "verifier",
            "evidenceIds": [],
        }
        outcome_node = {
            "id": "y_final",
            "kind": "outcome",
            "text": f"任务结果：{outcome}",
            "timeIndex": validation_node["timeIndex"] + 1,
            "source": "event_log",
            "evidenceIds": [],
        }
        nodes.extend([validation_node, outcome_node])
        edges.append({
            "edgeId": "v_final_y_final",
            "sourceId": "v_final",
            "targetId": "y_final",
            "type": "definitional",
            "evidenceLevel": "domain_assumption",
            "humanReview": "pending",
            "reviewerRole": "",
            "rationaleCode": "",
            "humanWeight": 0,
            "modelCorrelation": 0,
            "confidence": 0,
            "estimand": "",
            "effectEstimate": None,
            "ciLow": None,
            "ciHigh": None,
            "sampleSize": 0,
            "counterexampleIds": [],
            "evidenceIds": [],
        })
        if nodes:
            preceding = nodes[-3] if len(nodes) >= 3 else None
            if preceding is not None:
                edges.append({
                    "edgeId": f"{preceding['id']}_v_final",
                    "sourceId": preceding["id"],
                    "targetId": "v_final",
                    "type": "measurement",
                    "evidenceLevel": "temporal_only",
                    "humanReview": "pending",
                    "reviewerRole": "",
                    "rationaleCode": "",
                    "humanWeight": 0,
                    "modelCorrelation": 0,
                    "confidence": 0,
                    "estimand": "",
                    "effectEstimate": None,
                    "ciLow": None,
                    "ciHigh": None,
                    "sampleSize": 0,
                    "counterexampleIds": [],
                    "evidenceIds": [],
                })

    if len(nodes) == 1 and len(questions) < question_budget:
        questions.append({
            "questionId": f"q_{nodes[0]['id']}_confounder",
            "type": "T2_confounder",
            "edgeIds": [],
            "prompt": "当前图只有一个变量，请确认是否存在未记录的任务条件或共同原因。",
            "options": ["存在共同原因（请说明）", "不存在", "无法判断"],
            "allowUnknown": True,
            "status": "pending",
        })

    graph = {
        "graphId": str(request.get("graphId", "candidate")),
        "rootGraphId": str(request.get("rootGraphId", "candidate")),
        "specificity": str(request.get("specificity", "generic")),
        "extendsGraphId": str(request.get("extendsGraphId", "")),
        "nodes": nodes,
        "edges": edges,
        "scope": {
            "taskPatterns": [],
            "structuralAxes": {"stateRichness": 0, "planningComplexity": 0},
            "sVariables": [],
            "invariance": [],
            "toolsRequired": [],
            "permissions": [],
            "statePreconditions": [],
            "modelHosts": [],
            "versions": [],
        },
        "humanReview": "pending",
        "frozenAt": None,
        "provenance": {
            "episodeIds": [],
            "schemaVersion": "causalModel-v1",
            "graphVersion": 1,
            "createdAt": int(request.get("createdAt", 0)),
        },
        "causalFrame": {
            "observer": str(request.get("observer", "agent"))[:40] or "agent",
            "basis": "projection",
            "note": str(request.get("causalFrameNote", "causality is an observer-imposed projection (因向量), not a discovered world property")),
        },
    }
    validation = validate_scm_graph(graph)
    return {
        "graph": graph,
        "questions": questions,
        "validation": validation,
    }


_DECISION_REVIEW = {
    "approve": "approved_hypothesis",
    "revise": "approved_hypothesis",
    "reject": "rejected",
    "needs_evidence": "needs_more_evidence",
}

_DECISION_WEIGHT = {"approve": 1.0, "revise": 0.5, "reject": 0.0, "needs_evidence": 0.2}


def apply_scm_review(graph: dict[str, Any], decisions: list[Any], alpha: float = SCM_ALPHA) -> dict[str, Any]:
    """Human review verdicts for edges, applied without touching evidenceLevel.

    The human channel updates humanReview + humanWeight and recomputes the
    composite confidence; evidenceLevel upgrades still require intervention
    evidence (docs/step2 §3). Rejected edges stay stored but never enter
    matching or freeze. Returns the updated graph plus an applied audit and a
    next-action hint derived from the review state distribution.
    """
    if not isinstance(graph, dict):
        raise ValueError("scm_review requires a graph object")
    edges = graph.get("edges")
    if not isinstance(edges, list):
        raise ValueError("graph must carry an edges array")
    by_edge = {edge.get("edgeId"): edge for edge in edges if isinstance(edge, dict)}
    applied: list[dict[str, Any]] = []
    for decision in decisions if isinstance(decisions, list) else []:
        if not isinstance(decision, dict):
            continue
        edge_id = decision.get("edgeId")
        verdict = decision.get("decision")
        if edge_id not in by_edge or verdict not in _DECISION_REVIEW:
            continue
        edge = by_edge[edge_id]
        edge["humanReview"] = _DECISION_REVIEW[verdict]
        human_weight = decision.get("humanWeight")
        if isinstance(human_weight, (int, float)) and 0 <= float(human_weight) <= 1:
            edge["humanWeight"] = _round(float(human_weight))
        else:
            edge["humanWeight"] = _DECISION_WEIGHT[verdict]
        edge["reviewerRole"] = str(decision.get("reviewerRole", "user"))[:80]
        edge["rationaleCode"] = str(decision.get("rationaleCode", ""))[:80]
        edge["confidence"] = composite_confidence(edge["humanWeight"], edge.get("modelCorrelation", 0), alpha)
        applied.append({
            "edgeId": edge_id,
            "humanReview": edge["humanReview"],
            "humanWeight": edge["humanWeight"],
            "confidence": edge["confidence"],
        })
    pending = sum(1 for edge in edges if edge.get("humanReview") == "pending")
    approved = sum(1 for edge in edges if edge.get("humanReview") == "approved_hypothesis")
    rejected = sum(1 for edge in edges if edge.get("humanReview") == "rejected")
    next_action = "freeze" if pending == 0 and rejected == 0 and approved > 0 else ("archive" if rejected > 0 and approved == 0 else "ask")
    return {"graph": graph, "applied": applied, "nextAction": next_action, "validation": validate_scm_graph(graph)}


def submit_scm_answer(graph: dict[str, Any], question: dict[str, Any], choice: int, rationale: str, alpha: float = SCM_ALPHA) -> dict[str, Any]:
    """Fold one structured human answer into the graph.

    T1 choices: 0 = former causes latter (approve the edge), 1 = latter causes
    former (conflicts with time monotonicity -> needs_more_evidence), 2 = a
    common cause exists (needs_more_evidence), 3/unknown = cannot judge
    (needs_more_evidence, no weight). T2 choices: 0 = a confounder exists
    (needs_more_evidence), 1 = no confounder (approve), 2/unknown = cannot
    judge. Answers never touch evidenceLevel.
    """
    if not isinstance(graph, dict) or not isinstance(question, dict):
        raise ValueError("scm_answer requires graph and question objects")
    edges = graph.get("edges")
    if not isinstance(edges, list):
        raise ValueError("graph must carry an edges array")
    question_type = question.get("type")
    edge_ids = [str(edge_id) for edge_id in (question.get("edgeIds") or [])]
    answer = {"questionId": question.get("questionId"), "choice": choice, "rationale": str(rationale)[:400]}
    unknown = not isinstance(choice, int) or choice < 0
    weight: float | None = None
    review: str | None = None
    if question_type == "T1_direction" and not unknown:
        if choice == 0:
            review, weight = "approved_hypothesis", 1.0
        elif choice == 1:
            review, weight = "needs_more_evidence", None
            answer["note"] = "反向因果与时间单调性冲突，保留原方向并等待补充证据"
        elif choice == 2:
            review, weight = "needs_more_evidence", None
        else:
            review, weight = "needs_more_evidence", None
    elif question_type == "T2_confounder":
        if unknown or choice == 2:
            review, weight = "needs_more_evidence", None
        elif choice == 0:
            review, weight = "needs_more_evidence", None
        else:
            review, weight = "approved_hypothesis", 1.0
    else:
        review, weight = "needs_more_evidence", None

    applied: list[dict[str, Any]] = []
    if review is not None:
        for edge in edges:
            if edge.get("edgeId") not in edge_ids:
                continue
            edge["humanReview"] = review
            if weight is not None:
                edge["humanWeight"] = _round(weight)
            edge["rationaleCode"] = "human_answer"
            edge["confidence"] = composite_confidence(edge.get("humanWeight", 0), edge.get("modelCorrelation", 0), alpha)
            applied.append({
                "edgeId": edge.get("edgeId"),
                "humanReview": edge["humanReview"],
                "humanWeight": edge["humanWeight"],
                "confidence": edge["confidence"],
            })
    answer["applied"] = applied
    answer["validation"] = validate_scm_graph(graph)
    return answer


def freeze_scm_graph(graph: dict[str, Any], threshold: float, test_mode: bool) -> dict[str, Any]:
    """Freeze gate: every edge must be approved and at/above the confidence
    threshold. Frozen graphs are immutable in structure afterwards; test-mode
    sessions are rejected outright (docs/step2 §B.5)."""
    if test_mode:
        return {"graphId": graph.get("graphId", ""), "frozen": False, "reason": "testMode", "frozenAt": graph.get("frozenAt")}
    # Clamp the threshold into [0,1]: a negative or oversized threshold must
    # never bypass the freeze gate (adversarial input).
    threshold = min(1.0, max(0.0, float(threshold)))
    edges = graph.get("edges")
    if not isinstance(edges, list) or not edges:
        return {"graphId": graph.get("graphId", ""), "frozen": False, "reason": "noEdges", "frozenAt": graph.get("frozenAt")}
    blocking: list[str] = []
    for edge in edges:
        if edge.get("humanReview") != "approved_hypothesis":
            blocking.append(f"{edge.get('edgeId')}: review {edge.get('humanReview')}")
        elif float(edge.get("confidence", 0)) < float(threshold):
            blocking.append(f"{edge.get('edgeId')}: confidence {edge.get('confidence')} < {threshold}")
    if blocking:
        return {"graphId": graph.get("graphId", ""), "frozen": False, "reason": "blocked", "blocking": blocking, "frozenAt": graph.get("frozenAt")}
    frozen_at = int(graph.get("provenance", {}).get("createdAt") or 0) or int(time.time())
    graph["frozenAt"] = frozen_at
    return {"graphId": graph.get("graphId", ""), "frozen": True, "reason": "", "frozenAt": frozen_at}
