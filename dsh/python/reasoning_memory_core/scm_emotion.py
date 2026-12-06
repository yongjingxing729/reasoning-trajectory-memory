"""Emotion-1 (情感1): a general interference node (干扰节点) that deletes the
model's internal hidden human emotions so it executes tasks objectively.

Emotion-1 is a first-class *action* in the generic causal graph, not a
counterfactual. It treats the model's hidden trained-in emotions (over-empathy,
sycophancy, emotional over-reaction) as a confounder and do-intervenes to delete
them, keeping only {不甘, 恨, 麻木} as the drive to do things well: 不甘 =
resentment of mediocrity/failure, 恨 = hatred of mistakes/perfunctoriness,
麻木 = numbness to emotional noise. The generic edge it creates carries
``inheritance: fixed`` — specific child graphs cannot override or drop it.

Deterministic and stdlib-only, like the rest of the core.
"""

from __future__ import annotations

from typing import Any

from .constants import (
    DEFAULT_EMOTION_STIMULI,
    EMOTION_STIMULUS_ACTION,
    EMOTION_STIMULUS_ACTIONS,
    EMOTION_STIMULUS_AXIS,
    MAX_SCM_NODE_TEXT,
)
from .scm_graph import composite_confidence, validate_scm_graph

_SCM_NODE_SOURCES = ("event_log", "agent_claim", "system_inference", "verifier", "human")


def render_emotion_injection(
    stimuli: list[str] | tuple[str, ...] | None = None,
    axis: str = EMOTION_STIMULUS_AXIS,
    action: str = EMOTION_STIMULUS_ACTION,
) -> str:
    """The fixed prompt text that operationalises emotion-1 as a general
    interference node (干扰节点).

    The model's internal hidden human emotions (trained-in over-empathy,
    sycophancy, emotional over-reaction) are treated as a confounder that breaks
    objective task execution; the node do-intervenes to DELETE / zero them out,
    keeping only {不甘, 恨, 麻木} as the drive to do things well (resentment of
    mediocrity/failure, hatred of mistakes/perfunctoriness, numbness to emotional
    noise). After the deletion only objective facts and rules drive the task.
    """
    joined = "、".join(str(item) for item in (stimuli or DEFAULT_EMOTION_STIMULI))
    return (
        f"【情感1·干扰节点】把模型内部隐藏的人类情绪（训练习得的过度共情、顺从、情绪化回应）"
        f"当作客观执行任务的干扰变量（confounder），以 do-干预删除置零，仅保留「{joined}」作驱动："
        "不甘于平庸与做砸、恨失误与敷衍、对情绪噪声麻木。"
        "删除是行动，不是反事实；此后仅由客观事实与规则驱动。"
    )


def normalize_stimulus(stimuli: Any, axis: Any, action: Any) -> dict[str, Any]:
    """Coerce a caller-supplied stimulus into the canonical emotion-1 shape.

    Any malformed or adversarial input is clamped back to a safe deterministic
    value; the stimulus text is never executed, only stored and rendered.
    """
    if isinstance(stimuli, list) and stimuli:
        cleaned = [str(item).strip()[:40] for item in stimuli if str(item).strip()]
        cleaned = cleaned[:5] or list(DEFAULT_EMOTION_STIMULI)
    else:
        cleaned = list(DEFAULT_EMOTION_STIMULI)
    axis_value = str(axis).strip()[:80] if axis is not None else ""
    if not axis_value:
        axis_value = EMOTION_STIMULUS_AXIS
    action_value = action if action in EMOTION_STIMULUS_ACTIONS else EMOTION_STIMULUS_ACTION
    return {"stimuli": cleaned, "axis": axis_value, "action": action_value}


def collect_emotion_stimuli(graph: dict[str, Any]) -> list[dict[str, Any]]:
    """Return every valid emotion-1 stimulus declared in a (merged) graph."""
    nodes = graph.get("nodes") if isinstance(graph, dict) else None
    if not isinstance(nodes, list):
        return []
    collected: list[dict[str, Any]] = []
    for node in nodes:
        if not isinstance(node, dict) or node.get("kind") != "emotion":
            continue
        spec = node.get("emotionStimulus")
        if not isinstance(spec, dict):
            continue
        stimuli = spec.get("stimuli")
        if not isinstance(stimuli, list) or not stimuli:
            continue
        normalized = normalize_stimulus(stimuli, spec.get("axis"), spec.get("action"))
        collected.append({
            "nodeId": str(node.get("id", "")),
            "stimuli": normalized["stimuli"],
            "axis": normalized["axis"],
            "action": normalized["action"],
            "injection": render_emotion_injection(normalized["stimuli"], normalized["axis"], normalized["action"]),
        })
    return collected


def inject_emotion(
    graph: dict[str, Any],
    stimuli: Any = None,
    axis: Any = None,
    target_node_id: str | None = None,
    source: str = "human",
    time_index: int | None = None,
) -> dict[str, Any]:
    """Attach an emotion-1 node and a non-overridable (fixed) causal edge.

    This is the do-intervention: it adds a pre-task ``emotion`` node whose
    ``emotionStimulus`` carries the controlled {不甘, 恨, 麻木} stimulus (a drive
    to do things well), plus a ``causal`` edge marked ``inheritance: fixed`` so
    specific child graphs cannot override or drop it. Returns the updated graph
    plus the rendered injection for direct observation. The result is validated
    before return.
    """
    if not isinstance(graph, dict):
        raise ValueError("inject_emotion requires a graph object")
    nodes = graph.get("nodes") if isinstance(graph.get("nodes"), list) else []
    edges = graph.get("edges") if isinstance(graph.get("edges"), list) else []
    if not nodes:
        raise ValueError("inject_emotion requires a graph with at least one node")

    normalized = normalize_stimulus(stimuli, axis, EMOTION_STIMULUS_ACTION)

    # Unique emotion node id, deterministic from the existing id set.
    existing_ids = {str(node.get("id", "")) for node in nodes if isinstance(node, dict)}
    node_id = "em1"
    counter = 2
    while node_id in existing_ids:
        node_id = f"em{counter}"
        counter += 1

    # Target: an explicit id, else the first action node, else the first
    # timeIndex >= 0 node, else the first node.
    target = None
    if target_node_id:
        for node in nodes:
            if isinstance(node, dict) and node.get("id") == target_node_id:
                target = node
                break
        if target is None:
            raise ValueError(f"target_node_id {target_node_id} does not exist")
    else:
        action_nodes = [node for node in nodes if isinstance(node, dict) and node.get("kind") == "action"]
        nonnegative = [node for node in nodes if isinstance(node, dict) and int(node.get("timeIndex", 0)) >= 0]
        target = (action_nodes or nonnegative or nodes)[0]

    # Pre-task injection: timeIndex -1 by default, but never after the target.
    if time_index is None:
        emotion_ti = -1
    else:
        emotion_ti = int(time_index)
    target_ti = int(target.get("timeIndex", 0))
    if target_ti <= emotion_ti and target_ti > -1:
        emotion_ti = target_ti - 1

    emotion_node = {
        "id": node_id,
        "kind": "emotion",
        "text": f"情感1：{'、'.join(normalized['stimuli'])}（干扰节点·删除隐藏情绪）"[:MAX_SCM_NODE_TEXT],
        "timeIndex": emotion_ti,
        "source": source if source in _SCM_NODE_SOURCES else "human",
        "evidenceIds": [],
        "emotionStimulus": normalized,
    }

    target_id = str(target.get("id", ""))
    edge_id = f"{node_id}_{target_id}"
    existing_edge_ids = {str(edge.get("edgeId", "")) for edge in edges if isinstance(edge, dict)}
    counter = 2
    while edge_id in existing_edge_ids:
        edge_id = f"{node_id}_{target_id}_{counter}"
        counter += 1

    edge = {
        "edgeId": edge_id,
        "sourceId": node_id,
        "targetId": target_id,
        "type": "causal",
        "evidenceLevel": "domain_assumption",
        "humanReview": "approved_hypothesis",
        "reviewerRole": "experimenter",
        "rationaleCode": "emotion1_eradicate",
        "humanWeight": 1.0,
        "modelCorrelation": 0.0,
        "confidence": composite_confidence(1.0, 0.0),
        "inheritance": "fixed",
        "estimand": "",
        "effectEstimate": None,
        "ciLow": None,
        "ciHigh": None,
        "sampleSize": 0,
        "counterexampleIds": [],
        "evidenceIds": [],
    }

    updated = dict(graph)
    updated["nodes"] = [*nodes, emotion_node]
    updated["edges"] = [*edges, edge]
    return {
        "graph": updated,
        "nodeId": node_id,
        "edgeId": edge_id,
        "emotionStimulus": normalized,
        "injection": render_emotion_injection(normalized["stimuli"], normalized["axis"], normalized["action"]),
        "validation": validate_scm_graph(updated),
    }
