"""Operation dispatch for the Python reasoning-memory core."""

from __future__ import annotations

from typing import Any

from .causal_utils import batch_causal_estimates, causal_estimate
from .constants import MAX_SUPERPOSITION_SIZE, TEMPLATE_MATCH_MIN
from .distillation import _make_memory
from .doc_chunking import chunk_document
from .doc_rag import delete_document_plan, retrieve_document
from .feedback import _record_feedback
from .retrieval import _retrieve
from .scm_graph import (
    apply_scm_review,
    freeze_scm_graph,
    propose_scm_graph,
    submit_scm_answer,
    validate_scm_graph,
)
from .scm_reuse import (
    adherence_ratio,
    derive_behavior_plan,
    match_scm_graphs,
    scm_stats,
)
from .scm_emotion import inject_emotion
from .scm_rule import inject_rule, verify_rule_necessity
from .templates import (
    apply_template_feedback,
    builtin_template_records,
    classify_task_pattern,
    mine_templates,
    plan_task,
    publish_template_validate,
)
from .trajectory import structure_signature


def _as_list(request: dict[str, Any], key: str) -> list[Any]:
    value = request.get(key)
    return value if isinstance(value, list) else []


def handle_request(request: dict[str, Any]) -> dict[str, Any]:
    operation = request.get("operation")
    if operation == "distill":
        return _make_memory(request)
    if operation == "retrieve":
        return _retrieve(request)
    if operation == "feedback":
        return _record_feedback(request)
    if operation == "causal_estimate":
        raw_events = request.get("events")
        if isinstance(raw_events, list):
            return causal_estimate(events=raw_events)
        raw_by_unit = request.get("eventsByMemory")
        if isinstance(raw_by_unit, dict):
            return batch_causal_estimates(events_by_unit={
                str(unit): events if isinstance(events, list) else []
                for unit, events in raw_by_unit.items()
            })
        raise ValueError("causal_estimate requires an events list or an eventsByMemory object")
    if operation == "classify_task_pattern":
        raw_signature = _as_list(request, "structureSignature")
        signature = raw_signature or structure_signature(_as_list(request, "events"))
        return classify_task_pattern(
            task_desc=str(request.get("taskDesc", "")),
            goal=str(request.get("goal", "")),
            task_family=str(request.get("taskFamily", "")),
            structure_signature=signature or None,
            has_graph=bool(request.get("hasGraph")),
            graph_node_kinds=_as_list(request, "graphNodeKinds") or None,
        )
    if operation == "plan_task":
        return plan_task(
            task_desc=str(request.get("taskDesc", "")),
            goal=str(request.get("goal", "")),
            task_family=str(request.get("taskFamily", "")),
            events=_as_list(request, "events"),
            has_graph=bool(request.get("hasGraph")),
            graph_node_kinds=_as_list(request, "graphNodeKinds") or None,
            templates=_as_list(request, "templates"),
            max_templates=request.get("maxTemplates", 2),
            template_match_min=request.get("templateMatchMin", TEMPLATE_MATCH_MIN),
            quantum_decision_enabled=bool(request.get("quantumDecisionEnabled", False)),
            max_superposition_size=request.get("maxSuperpositionSize", MAX_SUPERPOSITION_SIZE),
            phase_from_causal=bool(request.get("phaseFromCausal", True)),
            decoherence_rate=request.get("decoherenceRate", 0.0),
        )
    if operation == "mine_templates":
        return mine_templates(
            memories=_as_list(request, "memories"),
            min_support=request.get("minSupport", 3),
            max_templates=request.get("maxTemplates", 20),
            existing_templates=_as_list(request, "existingTemplates") or None,
        )
    if operation == "template_feedback":
        template = request.get("template")
        if not isinstance(template, dict):
            raise ValueError("template_feedback requires a template record")
        return apply_template_feedback(template, str(request.get("verdict", "")))
    if operation == "publish_template_validate":
        draft = request.get("draft")
        if not isinstance(draft, dict):
            raise ValueError("publish_template_validate requires a template draft object")
        return publish_template_validate(draft)
    if operation == "builtin_templates":
        return {"templates": builtin_template_records()}
    if operation == "import_document":
        result = chunk_document(
            doc_id=str(request.get("docId", "")),
            content=str(request.get("content", "")),
            chunk_target=request.get("chunkTargetChars", 1200),
            chunk_min=request.get("chunkMinChars", 300),
        )
        return {
            "docId": request.get("docId", ""),
            "name": str(request.get("name", "")),
            "charCount": result["charCount"],
            "chunkCount": result["chunkCount"],
            "chunks": result["chunks"],
            "audit": result["audit"],
        }
    if operation == "retrieve_document":
        return retrieve_document(
            query=str(request.get("query", "")),
            reasoning_graph_json=str(request.get("reasoningGraphJson", "")),
            chunks=_as_list(request, "chunks"),
            documents=_as_list(request, "documents"),
            task_pattern=str(request.get("taskPattern", "")),
            task_family=str(request.get("taskFamily", "")),
            active_template_id=str(request.get("activeTemplateId", "")),
            active_template=request.get("activeTemplate") if isinstance(request.get("activeTemplate"), dict) else None,
            step_index=request.get("stepIndex", 0),
            retrieval_intent=str(request.get("retrievalIntent", "")),
            max_hops=request.get("maxHops", 2),
            k=request.get("k", 4),
            pseudo_feedback=bool(request.get("pseudoFeedback", False)),
            lexical_scores=request.get("lexicalScores") if isinstance(request.get("lexicalScores"), dict) else None,
            vector_scores=request.get("vectorScores") if isinstance(request.get("vectorScores"), dict) else None,
        )
    if operation == "delete_document_plan":
        return delete_document_plan(
            doc_id=str(request.get("docId", "")),
            chunks=_as_list(request, "chunks"),
        )
    if operation == "scm_propose":
        return propose_scm_graph(request)
    if operation == "scm_validate":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_validate requires a graph object")
        return validate_scm_graph(graph)
    if operation == "scm_review":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_review requires a graph object")
        return apply_scm_review(graph, _as_list(request, "decisions"))
    if operation == "scm_answer":
        graph = request.get("graph")
        question = request.get("question")
        if not isinstance(graph, dict) or not isinstance(question, dict):
            raise ValueError("scm_answer requires graph and question objects")
        return submit_scm_answer(
            graph,
            question,
            int(request.get("choice", -1)),
            str(request.get("rationale", "")),
        )
    if operation == "scm_freeze":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_freeze requires a graph object")
        return freeze_scm_graph(
            graph,
            float(request.get("freezeThreshold", 0.6)),
            bool(request.get("testMode", False)),
        )
    if operation == "scm_match":
        task = request.get("task")
        if not isinstance(task, dict):
            raise ValueError("scm_match requires a task object")
        return match_scm_graphs(
            _as_list(request, "graphs"),
            task,
            limit=request.get("limit", 5),
        )
    if operation == "scm_derive_plan":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_derive_plan requires a graph object")
        base = request.get("baseGraph")
        if not isinstance(base, dict):
            base = None
        derange = str(request.get("derange", "none"))
        if derange not in ("none", "reverse", "scramble"):
            raise ValueError("scm_derive_plan derange must be none/reverse/scramble")
        reuse_mode = str(request.get("reuseMode", "verbatim"))
        if reuse_mode not in ("verbatim", "select", "adapt"):
            raise ValueError("scm_derive_plan reuseMode must be verbatim/select/adapt")
        shared_edge_ids = request.get("sharedEdgeIds")
        if not isinstance(shared_edge_ids, list):
            shared_edge_ids = None
        edit_plan = request.get("editPlan")
        if not isinstance(edit_plan, list):
            edit_plan = None
        return derive_behavior_plan(graph, base, derange, reuse_mode, shared_edge_ids, edit_plan)
    if operation == "scm_inject_emotion":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_inject_emotion requires a graph object")
        return inject_emotion(
            graph,
            stimuli=request.get("stimuli"),
            axis=request.get("axis"),
            target_node_id=request.get("targetNodeId"),
            source=request.get("source", "human"),
            time_index=request.get("timeIndex"),
        )
    if operation == "scm_inject_rule":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_inject_rule requires a graph object")
        return inject_rule(
            graph,
            str(request.get("ruleText", "")),
            str(request.get("necessity", "required")),
            str(request.get("modality", "obligatory")),
            str(request.get("source", "human")),
            int(request.get("timeIndex", -1)),
        )
    if operation == "scm_verify_rule_necessity":
        graph = request.get("graph")
        if not isinstance(graph, dict):
            raise ValueError("scm_verify_rule_necessity requires a graph object")
        events = request.get("events")
        if not isinstance(events, list):
            events = []
        return verify_rule_necessity(
            graph,
            str(request.get("ruleId", "")),
            events,
            int(request.get("minArmSamples", 2)),
            float(request.get("minEffect", 0.05)),
        )
    if operation == "scm_adherence":
        return {"adherence": adherence_ratio(
            _as_list(request, "plannedKinds"),
            _as_list(request, "actualKinds"),
        )}
    if operation == "scm_stats":
        return scm_stats(_as_list(request, "events"))
    raise ValueError(f"unsupported operation: {operation}")
