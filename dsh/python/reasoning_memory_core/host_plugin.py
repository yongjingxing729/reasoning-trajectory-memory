"""Full-surface host binding: the host-neutral mirror of the DSH tool surface.

The DSH plugin's ``memory_*`` tool surface splits into two parts:

  * host-neutral operations  — implemented once in the shared core and exposed
    here through :meth:`HostPlugin.call` (memory lifecycle, retrieval, planning,
    templates, documents, causal estimation, and the SCM surface);
  * host-specific glue        — session capture (begin/end), context injection,
    tool registration, skill export, storage; these live in each host's
    adapter because they depend on the host's own SDK.

:class:`HostPlugin` therefore gives every host the SAME complete operation
surface over the SAME core, so Trae / Codex / Hermes only need to supply the
thin host-specific glue — exactly the DSH architecture, minus DSH's private
Cordis manifest (which no other host shares).
"""

from __future__ import annotations

from typing import Any

from . import service
from .host_adapter import CausalReuseEngine, HostAdapter

# Host-neutral operation surface: name -> (operation, summary). These map one
# to one onto the DSH plugin's core-backed memory_* tools.
CORE_OPERATIONS: tuple[tuple[str, str, str], ...] = (
    ("memory_distill", "distill", "Distill outcomes into reusable memories."),
    ("memory_retrieve", "retrieve", "Rank-fused retrieval over memories/templates."),
    ("memory_feedback", "feedback", "Record helpful/harmful/neutral feedback."),
    ("memory_causal_estimate", "causal_estimate", "Stratified causal utility estimate."),
    ("memory_classify_task", "classify_task_pattern", "Classify a task into a pattern."),
    ("memory_plan_task", "plan_task", "Plan via matched strategy templates."),
    ("memory_mine_templates", "mine_templates", "Mine templates from memories."),
    ("memory_template_feedback", "template_feedback", "Rate a template's utility."),
    ("memory_publish_template_validate", "publish_template_validate", "Validate a template draft."),
    ("memory_builtin_templates", "builtin_templates", "Read the builtin template seeds."),
    ("memory_import_document", "import_document", "Chunk and import a document."),
    ("memory_retrieve_document", "retrieve_document", "Reasoning-aware document retrieval."),
    ("memory_delete_document_plan", "delete_document_plan", "Plan deletion of a document."),
)

# SCM surface backed by the stateful causal engine.
SCM_OPERATIONS: tuple[tuple[str, str, str], ...] = (
    ("memory_scm_propose", "propose", "Propose a candidate causal graph."),
    ("memory_scm_validate", "validate", "Validate a causal graph."),
    ("memory_scm_review", "review", "Apply human review verdicts to edges."),
    ("memory_scm_answer", "answer", "Fold one structured answer into a graph."),
    ("memory_scm_freeze", "freeze", "Freeze a reviewed graph into a version."),
    ("memory_scm_match", "match", "Three-stage reuse gate over graphs."),
    ("memory_scm_derive_plan", "derive", "Derive a behaviour plan from a graph."),
    ("memory_scm_record_adherence", "adherence", "Record execution adherence."),
    ("memory_scm_record_outcome", "record_outcome", "Record an exposure-arm outcome."),
    ("memory_scm_stats", "stats", "Read per-arm ITT statistics."),
)


class HostPlugin:
    """The complete host-neutral surface over the shared core."""

    def __init__(self, adapter: HostAdapter):
        self.adapter = adapter
        self.engine = CausalReuseEngine(adapter)

    def call(self, operation: str, **params: Any) -> dict[str, Any]:
        """Run one stateless core operation (see CORE_OPERATIONS)."""
        return service.handle_request({"operation": operation, **params})

    # --- SCM surface delegates to the stateful engine ---------------------
    def memory_scm_propose(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        return self.engine.propose(*args, **kwargs)

    def memory_scm_validate(self, graph: dict[str, Any]) -> dict[str, Any]:
        return self.engine.validate(graph)

    def memory_scm_review(self, graph_id: str, decisions: list[Any]) -> dict[str, Any]:
        return self.engine.review(graph_id, decisions)

    def memory_scm_answer(self, question_id: str, choice: int, rationale: str = "") -> dict[str, Any]:
        return self.engine.answer(question_id, choice, rationale)

    def memory_scm_freeze(self, graph_id: str, threshold: float, test_mode: bool = False) -> dict[str, Any]:
        return self.engine.freeze(graph_id, threshold, test_mode)

    def memory_scm_match(self, task: dict[str, Any], limit: int = 5) -> dict[str, Any]:
        return self.engine.match(task, limit=limit)

    def memory_scm_derive_plan(self, graph_id: str, derange: str = "none") -> dict[str, Any]:
        return self.engine.derive(graph_id, derange)

    def memory_scm_record_adherence(self, planned: list[Any], actual: list[Any]) -> dict[str, Any]:
        return self.engine.adherence(planned, actual)

    def memory_scm_record_outcome(self, graph_id: str, arm: str, outcome: str, task_id: str = "") -> dict[str, Any]:
        return self.engine.record_outcome(graph_id, arm, outcome, task_id)

    def memory_scm_stats(self, graph_id: str) -> dict[str, Any]:
        return self.engine.stats(graph_id)

    def list_graphs(self) -> list[str]:
        return sorted(self.engine._graphs.keys())

    def get_graph(self, graph_id: str) -> dict[str, Any] | None:
        return self.engine._graphs.get(graph_id)

    # --- tool manifest -----------------------------------------------------
    def tool_manifest(self) -> list[dict[str, str]]:
        """The host-neutral subset of the DSH tool surface."""
        manifest = [
            {"name": name, "kind": "core", "operation": operation, "summary": summary}
            for name, operation, summary in CORE_OPERATIONS
        ]
        manifest += [
            {"name": name, "kind": "scm", "operation": operation, "summary": summary}
            for name, operation, summary in SCM_OPERATIONS
        ]
        return manifest

    # Host-specific glue that DSH also has, but which must be supplied per host
    # (their SDKs differ): memory_begin_task / memory_end_task / memory_query /
    # memory_consolidate / memory_api_status / memory_publish_skill /
    # memory_list_skills / memory_load_skill / memory_load_skill_resource /
    # memory_list_templates / memory_load_template / memory_list_documents /
    # memory_load_document / memory_record_counterfactual.
    HOST_GLUE_TOOLS = (
        "memory_begin_task", "memory_end_task", "memory_query", "memory_consolidate",
        "memory_api_status", "memory_publish_skill", "memory_list_skills",
        "memory_load_skill", "memory_load_skill_resource", "memory_list_templates",
        "memory_load_template", "memory_list_documents", "memory_load_document",
        "memory_record_counterfactual",
    )
