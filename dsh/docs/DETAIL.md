# Reasoning trajectory memory

A DeepSeek Harness bundle that turns session tool-call trajectories into reusable strategy memories, a reasoning graph, and causal-utility-ranked retrieval — without a separate service, MCP server, or task database.

## What it does

1. **Capture** — listens to `session/event` of the active session and summarizes the trajectory (tool sequences, outcomes, verifier results).
2. **Distill** — at `memory_end_task`, distills lessons into strategy memories, each with a version-1 reasoning graph (`context / premise / inference / action / evidence / conclusion / failure` nodes and typed relations).
3. **Plan** — `memory_plan_task` classifies the current task into one of seven task patterns and returns matching strategy templates with step-level module demands.
4. **Retrieve** — fused ranking over semantic, lexical, graph, and (optional) vector indexes with positive/negative quotas.
5. **Causal utility** — a stratified counterfactual estimator (`do(retrieve)`, `do(distill)`) computes bounded utility multipliers with Simpson-flag audit; the multiplier is clamped to the same 0.8–1.2 band as the legacy Beta feedback.
6. **Documents** — import engineering standards as documents (`memory_import_document`) for reasoning-aware retrieval, with chunk links and multi-hop expansion.
7. **Feedback** — `memory_feedback` accepts helpful/harmful/neutral ratings for memories and templates actually used in the current task.

## Usage

1. Install the bundle into your DSH profile (`Plugins > Add plugin`, select this directory).
2. Configure `pythonExecutable` if Python 3.10+ is not on `PATH`.
3. During a task, the agent uses `memory_plan_task`, `memory_retrieve`, and at task end `memory_end_task`.
4. Rate what you actually used with `memory_feedback`.

## Causal boundary

The reasoning graph is a candidate dependency summary, **not a verified structural causal model**: `precedes`, `supports`, and `explains` edges carry no per-edge intervention evidence. The causal utility engine estimates the effect of retrieval/distillation actions on task outcome; it does not certify individual graph edges. Expert review and intervention evidence are required before any edge can be treated as causal (see `docs/research-report-causal-trajectory-reuse.md`).

## Requirements

- DeepSeek Harness profile with standard `storageDomain` capability.
- Python 3.10+ callable from the host (default command `python` on Windows, `python3` elsewhere).
- Optional: Qdrant + an embedding endpoint for the vector index.

## Limitations

- Memory is distilled from summarized trajectories; raw prompts, tool outputs, and CoT are not persisted.
- The plugin cannot independently prove that the agent actually used a retrieved memory; feedback is self-reported.
- Offline evaluation harness and local structure guards are not shipped with the bundle.
