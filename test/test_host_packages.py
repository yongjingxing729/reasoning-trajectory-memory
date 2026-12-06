"""Host-package import tests: trae/codex/hermes are real, importable packages
that reuse the SAME shared core.

Each host folder is a Python package (pyproject.toml + src/<host>_reasoning_memory/)
whose ``build_engine()`` returns the shared :class:`CausalReuseEngine`. These
tests import the three packages and drive the full causal pipeline through
each, asserting identical, valid results — the Python-level mirror of the DSH
plugin's thin-glue-over-shared-core architecture.

The packages are ``pip install -e``-able in a normal environment; this sandbox
cannot run pip's build backend (build-tracker lock is denied), so the tests
import from the packages' real src/ layout instead. This still exercises the
exact modules an installed package would import.
"""

from __future__ import annotations

import sys
import os
import tempfile
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
ROOT = TEST_DIR.parents[0]
sys.path.insert(0, str(TEST_DIR))
sys.path.insert(0, str(ROOT / "dsh" / "python"))
sys.path.insert(0, str(ROOT / "trae" / "src"))
sys.path.insert(0, str(ROOT / "codex" / "src"))
sys.path.insert(0, str(ROOT / "hermes" / "src"))

# Persistence goes to a workspace dir (platform temp and home are not writable
# in this sandbox).
os.environ["REASONING_MEMORY_DATA_DIR"] = str(ROOT / ".tmp-host-test-data")

from _support import *  # noqa: F401,F403

import trae_reasoning_memory  # noqa: E402
import codex_reasoning_memory  # noqa: E402
import hermes_reasoning_memory  # noqa: E402

from reasoning_memory_core.host_adapter import CausalReuseEngine  # noqa: E402

HOST_PACKAGES = (trae_reasoning_memory, codex_reasoning_memory, hermes_reasoning_memory)

_TIMESTAMP_KEYS = ("createdAt", "updatedAt", "created_at", "updated_at", "timestamp")


def _strip_timestamps(value):
    """Remove wall-clock fields so deterministic content can be compared."""
    if isinstance(value, dict):
        return {key: _strip_timestamps(item) for key, item in value.items() if key not in _TIMESTAMP_KEYS}
    if isinstance(value, list):
        return [_strip_timestamps(item) for item in value]
    return value


def _run_pipeline(module):
    engine = module.build_engine()
    events = [
        {"stepIndex": 0, "text": "read config file", "kind": "action"},
        {"stepIndex": 1, "text": "raise the timeout value", "kind": "action"},
        {"stepIndex": 2, "text": "re-run the release tests", "kind": "action"},
    ]
    proposed = engine.propose(events, graph_id=f"g-{module.__name__.split('_')[0]}",
                              verifierText="tests passed", outcome="success", questionBudget=2)
    graph_id = proposed["graph"]["graphId"]
    decisions = [{"edgeId": edge["edgeId"], "decision": "approve"} for edge in proposed["graph"]["edges"]]
    reviewed = engine.review(graph_id, decisions)
    frozen = engine.freeze(graph_id, 0.6, False)
    derived = engine.derive(graph_id)
    return proposed, reviewed, frozen, derived


class HostPackageTests(unittest.TestCase):
    def test_three_host_packages_import_with_versions(self):
        for module in HOST_PACKAGES:
            self.assertEqual(module.__version__, "0.9.0", module.__name__)
            self.assertTrue(hasattr(module, "build_engine"), module.__name__)

    def test_each_host_reuses_the_same_engine_class(self):
        for module in HOST_PACKAGES:
            engine = module.build_engine()
            self.assertIsInstance(engine, CausalReuseEngine)

    def test_each_host_runs_the_same_valid_pipeline(self):
        for module in HOST_PACKAGES:
            proposed, reviewed, frozen, derived = _run_pipeline(module)
            self.assertTrue(proposed["validation"]["ok"], module.__name__)
            self.assertEqual(reviewed["nextAction"], "freeze", module.__name__)
            self.assertTrue(frozen["frozen"], module.__name__)
            self.assertEqual([step["kind"] for step in derived["steps"]],
                             ["action", "action", "action", "validation"], module.__name__)

    def test_cross_host_outputs_are_identical(self):
        results = [_run_pipeline(module)[3]["steps"] for module in HOST_PACKAGES]
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[1], results[2])

    def test_host_adapters_expose_host_names(self):
        self.assertEqual(trae_reasoning_memory.TraeHostAdapter().HOST, "trae")
        self.assertEqual(codex_reasoning_memory.CodexHostAdapter().HOST, "codex")
        self.assertEqual(hermes_reasoning_memory.HermesHostAdapter().HOST, "hermes")


class HostPluginSurfaceTests(unittest.TestCase):
    """The three hosts expose the SAME complete host-neutral tool surface
    (the core-backed memory_* operations + the SCM surface), mirroring the DSH
    plugin minus DSH's private Cordis manifest and host-specific glue."""

    def _plugins(self):
        return (trae_reasoning_memory.build_plugin(),
                codex_reasoning_memory.build_plugin(),
                hermes_reasoning_memory.build_plugin())

    def test_tool_manifest_matches_dsh_memory_names(self):
        for plugin in self._plugins():
            manifest = plugin.tool_manifest()
            names = {tool["name"] for tool in manifest}
            self.assertEqual(len(manifest), 23)
            self.assertTrue(all(name.startswith("memory_") for name in names))
            # SCM surface is complete.
            for scm in ("memory_scm_propose", "memory_scm_review", "memory_scm_freeze",
                        "memory_scm_match", "memory_scm_derive_plan", "memory_scm_stats",
                        "memory_scm_record_outcome", "memory_scm_record_adherence",
                        "memory_scm_answer", "memory_scm_validate"):
                self.assertIn(scm, names)
            # Core lifecycle surface is complete.
            for core_op in ("memory_distill", "memory_retrieve", "memory_feedback",
                            "memory_plan_task", "memory_classify_task", "memory_import_document"):
                self.assertIn(core_op, names)

    def test_core_operations_are_identical_across_hosts(self):
        results = []
        for plugin in self._plugins():
            templates = plugin.call("builtin_templates")
            classification = plugin.call(
                "classify_task_pattern",
                taskDesc="重构 utils.py 的解析函数并跑单测",
                goal="让全部单测通过",
                taskFamily="",
                structureSignature=["execute", "verify"],
            )
            feedback = plugin.call(
                "feedback",
                memories=[{"memoryId": "m1", "feedback": {"helpful": 0, "harmful": 0, "neutral": 0}}],
                rating="helpful",
            )
            results.append(_strip_timestamps([templates, classification, feedback]))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[1], results[2])
        self.assertEqual(len(results[0][0]["templates"]), 5)
        self.assertIn("pattern", results[0][1])
        self.assertEqual(results[0][2]["updates"][0]["feedback"]["helpful"], 1)

    def test_scm_surface_identical_across_hosts(self):
        outputs = []
        for plugin in self._plugins():
            proposed = plugin.memory_scm_propose(
                [{"stepIndex": 0, "text": "read config", "kind": "action"},
                 {"stepIndex": 1, "text": "raise timeout", "kind": "action"},
                 {"stepIndex": 2, "text": "run tests", "kind": "action"}],
                graph_id="g-surface",
                verifierText="tests passed",
                outcome="success",
                questionBudget=2,
            )
            graph_id = proposed["graph"]["graphId"]
            decisions = [{"edgeId": edge["edgeId"], "decision": "approve"} for edge in proposed["graph"]["edges"]]
            plugin.memory_scm_review(graph_id, decisions)
            frozen = plugin.memory_scm_freeze(graph_id, 0.6, False)
            derived = plugin.memory_scm_derive_plan(graph_id)
            matched = plugin.memory_scm_match({"taskPatterns": [], "kindSequence": ["action", "action", "action", "validation", "outcome"]}, limit=3)
            outputs.append((frozen["frozen"], [step["text"] for step in derived["steps"]],
                            matched["candidates"][0]["gate"], plugin.list_graphs()))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])
        self.assertTrue(outputs[0][0])

    def test_real_persistence_survives_restart_per_host(self):
        import tempfile
        from reasoning_memory_core.host_adapter import CausalReuseEngine
        adapters = {
            "trae": trae_reasoning_memory.TraeHostAdapter,
            "codex": codex_reasoning_memory.CodexHostAdapter,
            "hermes": hermes_reasoning_memory.HermesHostAdapter,
        }
        for name, adapter_cls in adapters.items():
            tmp = ROOT / ".tmp-host-persist" / name
            tmp.mkdir(parents=True, exist_ok=True)
            engine = CausalReuseEngine(adapter_cls(tmp))
            engine.propose(
                [{"stepIndex": 0, "text": "alpha beta", "kind": "action"}],
                graph_id=f"g-{name}",
            )
            # Re-open the same directory: the versioned graph library persists.
            reopened = CausalReuseEngine(adapter_cls(tmp))
            self.assertIn(f"g-{name}", reopened._graphs, name)
            self.assertIsNotNone(reopened._graphs[f"g-{name}"]["graphId"], name)


if __name__ == "__main__":
    unittest.main()
