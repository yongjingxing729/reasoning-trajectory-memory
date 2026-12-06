"""Cross-host identity test for the causal-reuse core.

The causal core is host-agnostic; a host binds it through the HostAdapter SPI.
This test drives the full pipeline (propose -> review -> freeze -> derive)
through :class:`CausalReuseEngine` with an in-memory host and asserts the
results are deterministic and self-consistent. It proves the core is reusable
across hosts — it does NOT claim any real Trae/Codex/Hermes SDK is integrated
(those stay scaffolds; see each host folder's HOST_NOTES.md).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import *  # noqa: F401,F403

from reasoning_memory_core.host_adapter import CausalReuseEngine, HostAdapter
from reasoning_memory_core.mock_host import MockHostAdapter


def _pipeline(adapter):
    engine = CausalReuseEngine(adapter)
    events = [
        {"stepIndex": 0, "text": "read config file", "kind": "action"},
        {"stepIndex": 1, "text": "raise the timeout value", "kind": "action"},
        {"stepIndex": 2, "text": "re-run the release tests", "kind": "action"},
    ]
    proposed = engine.propose(
        events,
        graph_id="g-host",
        verifierText="release tests passed",
        outcome="success",
        questionBudget=2,
    )
    graph_id = proposed["graph"]["graphId"]
    decisions = [{"edgeId": edge["edgeId"], "decision": "approve"} for edge in proposed["graph"]["edges"]]
    reviewed = engine.review(graph_id, decisions)
    frozen = engine.freeze(graph_id, 0.6, False)
    derived = engine.derive(graph_id)
    return {
        "nodeCount": len(proposed["graph"]["nodes"]),
        "edgeCount": len(proposed["graph"]["edges"]),
        "reviewNextAction": reviewed["nextAction"],
        "frozen": frozen["frozen"],
        "steps": [step["text"] for step in derived["steps"]],
        "stepKinds": [step["kind"] for step in derived["steps"]],
    }


class HostIdentityTests(unittest.TestCase):
    def test_mock_host_is_a_valid_adapter(self):
        adapter = MockHostAdapter()
        self.assertIsInstance(adapter, HostAdapter)

    def test_pipeline_is_deterministic_and_freezeable(self):
        first = _pipeline(MockHostAdapter())
        second = _pipeline(MockHostAdapter())
        self.assertEqual(first, second)
        self.assertEqual(first["nodeCount"], 5)  # 3 actions + validation + outcome
        self.assertEqual(first["reviewNextAction"], "freeze")
        self.assertTrue(first["frozen"])
        self.assertEqual(first["stepKinds"], ["action", "action", "action", "validation"])

    def test_engine_resumes_from_persisted_state(self):
        adapter = MockHostAdapter()
        engine = CausalReuseEngine(adapter)
        events = [{"stepIndex": 0, "text": "alpha beta", "kind": "action"}]
        engine.propose(events, graph_id="g-persist")
        # A second engine over the same adapter resumes the graph from storage.
        resumed = CausalReuseEngine(adapter)
        self.assertIn("g-persist", resumed._graphs)

    def test_derange_controls_stay_deterministic(self):
        adapter = MockHostAdapter()
        engine = CausalReuseEngine(adapter)
        events = [{"stepIndex": 0, "text": "zzz alpha", "kind": "action"}, {"stepIndex": 1, "text": "yyy beta", "kind": "action"}]
        engine.propose(events, graph_id="g-neg")
        normal = engine.derive("g-neg")
        reversed_plan = engine.derive("g-neg", derange="reverse")
        self.assertEqual(len(normal["steps"]), len(reversed_plan["steps"]))
        self.assertIn("负控制", reversed_plan["note"])

    def test_itt_stats_via_engine(self):
        adapter = MockHostAdapter()
        engine = CausalReuseEngine(adapter)
        events = [{"stepIndex": 0, "text": "alpha beta", "kind": "action"}]
        engine.propose(events, graph_id="g-itt")
        for _ in range(8):
            engine.record_outcome("g-itt", "scm", "success")
        for _ in range(2):
            engine.record_outcome("g-itt", "scm", "fail")
        for _ in range(5):
            engine.record_outcome("g-itt", "placebo", "success")
        for _ in range(5):
            engine.record_outcome("g-itt", "placebo", "fail")
        stats = engine.stats("g-itt")
        self.assertEqual(stats["arms"]["scm"]["rate"], 0.8)
        self.assertAlmostEqual(stats["ard"], 0.3)
        self.assertIsNotNone(stats["ciLow"])


if __name__ == "__main__":
    unittest.main()
