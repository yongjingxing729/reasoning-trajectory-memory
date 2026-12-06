"""Host-adapter SPI and the shared causal-reuse engine.

The causal core (``scm_graph`` + ``scm_reuse``) is host-agnostic and pure. A
host binds that core through a thin contract — event capture, context
injection, tool registration, persistence, and an optional LLM — described by
:class:`HostAdapter`. :class:`CausalReuseEngine` drives the full causal
pipeline (propose -> validate -> review -> answer -> freeze -> match ->
derive -> adherence -> outcome/stats) through exactly that contract.

DSH binds the same core through its TypeScript/Cordis layer; Trae / Codex /
Hermes bind it through this engine. The engine is deterministic and
stdlib-only, like the core, and adds no new causal claims — every method
delegates to ``scm_graph`` / ``scm_reuse`` and only persists the results.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from . import scm_graph, scm_reuse


@runtime_checkable
class HostAdapter(Protocol):
    """The thin contract a host must satisfy to reuse the causal core.

    Each method is host-specific glue; the causal logic lives entirely in the
    core. Implementations must not change graph/edge semantics.
    """

    def normalize_events(self, raw_events: list[Any]) -> list[dict[str, Any]]:
        """Map the host's raw agent/tool events to the core's normalized
        ``{stepIndex, text, kind?, source?}`` shape (see
        ``docs/step2-causal-graph-design.md`` §4)."""

    def inject_context(self, text: str) -> None:
        """Append ``text`` to the host agent's context window."""

    def register_tool(self, name: str, schema: dict[str, Any], handler: Any) -> None:
        """Register a model-facing tool on the host."""

    def persist(self, collection: str, key: str, value: dict[str, Any]) -> None:
        """Durably store one record under ``collection/key``."""

    def load(self, collection: str, key: str) -> dict[str, Any] | None:
        """Read one record back, or ``None``."""

    def list_keys(self, collection: str) -> list[str]:
        """Enumerate the keys of a collection."""

    def call_llm(self, prompt: str) -> str | None:
        """Optional host LLM call. Returning ``None`` means 'unavailable',
        and the engine must fall back to the deterministic rules path."""


class CausalReuseEngine:
    """Reference binding of the causal core to any :class:`HostAdapter`.

    Persistence is synchronised back through the adapter on every mutation so
    a restarting host can resume from storage. The in-memory index mirrors the
    adapter's collections; graphs, questions, and outcomes are the only
    collections.
    """

    GRAPHS = "graphs"
    QUESTIONS = "questions"

    def __init__(self, adapter: HostAdapter):
        self.adapter = adapter
        self._graphs: dict[str, dict[str, Any]] = {}
        self._questions: dict[str, dict[str, Any]] = {}
        self._outcomes: list[dict[str, Any]] = []
        for key in adapter.list_keys(self.GRAPHS):
            value = adapter.load(self.GRAPHS, key)
            if value:
                self._graphs[key] = value
        for key in adapter.list_keys(self.QUESTIONS):
            value = adapter.load(self.QUESTIONS, key)
            if value:
                self._questions[key] = value

    def _put_graph(self, graph: dict[str, Any]) -> None:
        graph_id = str(graph.get("graphId", ""))
        if graph_id:
            self._graphs[graph_id] = graph
            self.adapter.persist(self.GRAPHS, graph_id, graph)

    def propose(self, raw_events: list[Any], graph_id: str, **kwargs: Any) -> dict[str, Any]:
        events = self.adapter.normalize_events(raw_events)
        result = scm_graph.propose_scm_graph({
            **kwargs,
            "events": events,
            "graphId": graph_id,
        })
        self._put_graph(result["graph"])
        for question in result["questions"]:
            question_id = str(question.get("questionId", ""))
            record = {**question, "graphId": graph_id}
            self._questions[question_id] = record
            self.adapter.persist(self.QUESTIONS, question_id, record)
        return result

    def validate(self, graph: dict[str, Any]) -> dict[str, Any]:
        return scm_graph.validate_scm_graph(graph)

    def review(self, graph_id: str, decisions: list[Any]) -> dict[str, Any]:
        graph = self._graphs.get(graph_id)
        if graph is None:
            raise KeyError(f"no graph {graph_id}")
        result = scm_graph.apply_scm_review(graph, decisions)
        self._put_graph(result["graph"])
        return result

    def answer(self, question_id: str, choice: int, rationale: str = "") -> dict[str, Any]:
        question = self._questions.get(question_id)
        if question is None:
            raise KeyError(f"no question {question_id}")
        graph_id = str(question.get("graphId", ""))
        graph = self._graphs.get(graph_id)
        if graph is None:
            raise KeyError(f"question {question_id} points at missing graph {graph_id}")
        answer = scm_graph.submit_scm_answer(graph, question, choice, rationale)
        self._put_graph(graph)
        question["status"] = "answered"
        self.adapter.persist(self.QUESTIONS, question_id, question)
        return answer

    def freeze(self, graph_id: str, threshold: float, test_mode: bool) -> dict[str, Any]:
        graph = self._graphs.get(graph_id)
        if graph is None:
            raise KeyError(f"no graph {graph_id}")
        result = scm_graph.freeze_scm_graph(graph, threshold, test_mode)
        if result["frozen"]:
            self._put_graph(graph)
        return result

    def match(self, task: dict[str, Any], limit: int = 5) -> dict[str, Any]:
        graphs = list(self._graphs.values())
        return scm_reuse.match_scm_graphs(graphs, task, limit=limit)

    def derive(self, graph_id: str, derange: str = "none") -> dict[str, Any]:
        graph = self._graphs.get(graph_id)
        if graph is None:
            raise KeyError(f"no graph {graph_id}")
        base = None
        extends = graph.get("extendsGraphId")
        if extends:
            base = self._graphs.get(str(extends))
        return scm_reuse.derive_behavior_plan(graph, base, derange)

    def record_outcome(self, graph_id: str, arm: str, outcome: str, task_id: str = "") -> dict[str, Any]:
        event = {"eventId": f"{graph_id}:{len(self._outcomes)}", "graphId": graph_id, "arm": arm,
                 "outcome": outcome, "taskId": task_id}
        self._outcomes.append(event)
        return event

    def stats(self, graph_id: str) -> dict[str, Any]:
        events = [event for event in self._outcomes if event.get("graphId") == graph_id]
        return scm_reuse.scm_stats(events)

    def adherence(self, planned: list[Any], actual: list[Any]) -> dict[str, Any]:
        return {"adherence": scm_reuse.adherence_ratio(planned, actual)}
