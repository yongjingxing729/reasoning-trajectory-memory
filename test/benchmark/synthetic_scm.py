"""Seedable synthetic SCM generator with known ground truth.

The synthetic truth line of the causal-reuse benchmark. Every record carries
its observable variables AND the ground-truth SCM (mechanism id + edges), so
graph recovery, mechanism-compatible reuse, and the mechanism-mismatch
negative control can all be scored against truth without any real environment.
Deterministic and stdlib-only.

The reuse triplet per mechanism (v0.9.0):
  * source              — the mechanism demonstrated with canonical surface;
  * target_compatible   — SAME mechanism id + SAME edges, renamed surface text
                          (surface-different, mechanism-identical);
  * target_mismatch     — DIFFERENT mechanism id + DIFFERENT edges, but a
                          surface text that looks similar (semantic-lookalike
                          negative control: mechanism is wrong).

v1 (three-difficulty transfer ladder, docs/benchmark-transfer-ladder.md):
  difficulty is no longer a meaningless 1..3 cycle — it is the *reuse-operation
  ladder* orthogonal to `role`, with an orthogonal `abstraction` content axis:

    * direct  — copy: S=∅, full backbone (fraction=1), no edits;
    * select  — choose an ARBITRARY (non-prefix) subgraph of the source's causal
                edges as the reusable "common points", the rest are replaced by
                new forward edges (gold = sharedBackbone.edgeIds);
    * adapt   — S-variables differ (environment partially changed): the nodes
                incident to S-variables are re-pointed, and goldEditPlan records
                the edge-level rewires (gold = the rewire list).

Outcome is drawn from per-mechanism preset probabilities conditioned on
whether the mechanism matches the task, with placebo == no_memory (a placebo
has no effect by construction, per experiment-design E1.3). These probabilities
are the generator's ground truth, not an empirical claim.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Mechanism:
    mechanism_id: str
    pattern: str
    nodes: tuple[tuple[str, str, str], ...]  # (id, kind, canonical text)
    edges: tuple[tuple[str, str, str], ...]  # (sourceId, targetId, edgeType)
    p_correct: float
    p_mismatch: float
    surface_aliases: tuple[str, ...] = field(default=())


# Seven mechanisms, one per task pattern (a placeholder seed library matching
# experiment-design E1.3's "7 task patterns"; extendable).
MECHANISMS: tuple[Mechanism, ...] = (
    Mechanism(
        "code_config_timeout", "code_synthesis",
        nodes=(
            ("x", "task_condition", "修改代码仓库的配置"),
            ("s0", "initial_state", "配置文件存在 timeout 字段"),
            ("a1", "action", "调高超时参数"),
            ("s1", "environment_state", "配置 timeout 已更新"),
            ("a2", "action", "运行测试"),
            ("v", "validation", "测试全绿"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("s1", "a2", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.85, p_mismatch=0.45,
        surface_aliases=("调整连接超时", "增大网络超时上限"),
    ),
    Mechanism(
        "tool_orch_retry", "tool_orchestration",
        nodes=(
            ("x", "task_condition", "编排多个工具调用"),
            ("s0", "initial_state", "下游服务偶发超时"),
            ("a1", "action", "对失败调用加重试"),
            ("s1", "environment_state", "重试后调用成功"),
            ("a2", "action", "汇总结果"),
            ("v", "validation", "结果校验通过"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("a1", "a2", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.80, p_mismatch=0.50,
        surface_aliases=("失败自动重试", "超时退避重试"),
    ),
    Mechanism(
        "gui_wait_state", "gui_operation",
        nodes=(
            ("x", "task_condition", "操作图形界面"),
            ("s0", "initial_state", "页面元素尚未出现"),
            ("a1", "action", "等待元素出现"),
            ("s1", "environment_state", "元素已可见"),
            ("a2", "action", "点击目标元素"),
            ("v", "validation", "界面状态符合预期"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("s1", "a2", "causal"), ("s1", "v", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.82, p_mismatch=0.48,
        surface_aliases=("等待加载完成", "轮询等待控件"),
    ),
    Mechanism(
        "plan_decompose", "long_horizon_planning",
        nodes=(
            ("x", "task_condition", "长程规划任务"),
            ("s0", "initial_state", "目标可分阶段"),
            ("a1", "action", "分解为子目标"),
            ("s1", "environment_state", "子目标清单已生成"),
            ("a2", "action", "逐子目标执行"),
            ("v", "validation", "阶段结果核对通过"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("a1", "a2", "causal"), ("s1", "a2", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.78, p_mismatch=0.46,
        surface_aliases=("分步规划", "阶段拆解"),
    ),
    Mechanism(
        "search_numeric", "numeric_search",
        nodes=(
            ("x", "task_condition", "数值检索任务"),
            ("s0", "initial_state", "存在数值候选"),
            ("a1", "action", "按数值区间过滤"),
            ("s1", "environment_state", "候选收窄"),
            ("a2", "action", "核对最优值"),
            ("v", "validation", "结果数值正确"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("s1", "a2", "causal"), ("a1", "v", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.84, p_mismatch=0.47,
        surface_aliases=("区间筛选", "数值范围查找"),
    ),
    Mechanism(
        "qa_multi_hop", "multi_hop_qa",
        nodes=(
            ("x", "task_condition", "多跳问答"),
            ("s0", "initial_state", "第一跳答案已知"),
            ("a1", "action", "用第一跳结果查询第二跳"),
            ("s1", "environment_state", "第二跳线索已取得"),
            ("a2", "action", "拼接证据作答"),
            ("v", "validation", "答案与证据链一致"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("a1", "a2", "causal"), ("s1", "a2", "causal"), ("s1", "v", "causal"), ("a2", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.81, p_mismatch=0.49,
        surface_aliases=("链式查询", "关联证据检索"),
    ),
    Mechanism(
        "general_verify", "general",
        nodes=(
            ("x", "task_condition", "通用任务"),
            ("s0", "initial_state", "任务可执行"),
            ("a1", "action", "执行候选动作"),
            ("s1", "environment_state", "状态发生变化"),
            ("a2", "action", "验证结果"),
            ("v", "validation", "结果通过"),
            ("y", "outcome", "成功"),
        ),
        edges=(("a1", "s1", "causal"), ("a1", "a2", "causal"), ("a2", "v", "causal"), ("s1", "v", "causal"), ("v", "y", "definitional")),
        p_correct=0.79, p_mismatch=0.46,
        surface_aliases=("动作后核对", "执行并验证"),
    ),
)

MECHANISM_BY_PATTERN = {mechanism.pattern: mechanism for mechanism in MECHANISMS}
MECHANISM_BY_ID = {mechanism.mechanism_id: mechanism for mechanism in MECHANISMS}

# Explicit time index for the canonical node ids shared by every mechanism:
# task condition precedes initial state, then action/state pairs, then
# validation and outcome.
NODE_TIME_INDEX = {"x": -1, "s0": 0, "a1": 1, "s1": 2, "a2": 3, "v": 4, "y": 5}

# Hard rules per mechanism (规则的必要性): required + deontic modality.
# These are the "required rules" the task must obey; the derived behaviour plan
# must enforce them as constraints (forbidden -> prohibition, obligatory -> must).
MECHANISM_RULES: dict[str, tuple[dict[str, str], ...]] = {
    "code_config_timeout": ({"text": "禁止在未运行测试的情况下提交", "necessity": "required", "modality": "forbidden"},),
    "tool_orch_retry": ({"text": "必须对失败调用加重试", "necessity": "required", "modality": "obligatory"},),
    "gui_wait_state": ({"text": "必须等待元素出现后再点击", "necessity": "required", "modality": "obligatory"},),
    "plan_decompose": ({"text": "禁止跳过阶段核对", "necessity": "required", "modality": "forbidden"},),
    "search_numeric": ({"text": "必须核对最优值再作答", "necessity": "required", "modality": "obligatory"},),
    "qa_multi_hop": ({"text": "禁止用单一证据跳步作答", "necessity": "required", "modality": "forbidden"},),
    "general_verify": ({"text": "禁止在未验证结果前下结论", "necessity": "required", "modality": "forbidden"},),
}

# ---------------------------------------------------------------------------
# v1 transfer ladder constants (docs/benchmark-transfer-ladder.md).
# ---------------------------------------------------------------------------

ABSTRACTIONS = ("concrete", "partial", "abstract")
TRANSFER_LEVELS = ("direct", "select", "adapt")
LEVEL_TO_DIFFICULTY = {"direct": 1, "select": 2, "adapt": 3}

# L2 select: the shared backbone is this fraction of the source causal edges
# (pre-registered placeholder; "共同点不多" = a minority of the mechanism).
SELECT_SHARED_FRACTION = 0.4

# L3 adapt: the environment nodes that differ (S-variables). s0=initial_state
# and s1=environment_state are the environment; s1 carries incident edges so it
# always yields non-empty rewires.
ADAPT_S_VARIABLES = ("s0", "s1")

# Fully de-specified surface for the abstract content axis: structure remains,
# no task-specific words.
ABSTRACT_TEXT = {
    "task_condition": "任务条件已就绪",
    "initial_state": "环境处于初始状态",
    "action": "执行因果动作",
    "environment_state": "环境状态发生变化",
    "validation": "结果通过独立校验",
    "outcome": "任务成功",
}


def _time_index(node_id: str) -> int:
    """Time index for a node id; prime-suffixed ids (s0p/s1p) inherit the
    original node's time slot."""
    return NODE_TIME_INDEX.get(node_id[:-1] if node_id.endswith("p") else node_id, 0)


def _rng(seed: int, *parts: Any) -> random.Random:
    """Deterministic per-record RNG independent of generation order."""
    return random.Random("|".join(str(part) for part in (seed, *parts)))


def _abstract_nodes(mechanism: Mechanism, abstraction: str, index: int) -> tuple[tuple[str, str, str], ...]:
    """Content-axis surface transform: concrete = verbatim, partial = paraphrase,
    abstract = fully de-specified (structure only)."""
    if abstraction == "concrete":
        return mechanism.nodes
    if abstraction == "partial":
        alias = mechanism.surface_aliases[index % len(mechanism.surface_aliases)] if mechanism.surface_aliases else f"变体{index}"
        return tuple(
            (node_id, kind, f"{alias}：{text}" if kind in ("action", "environment_state", "initial_state") else text)
            for node_id, kind, text in mechanism.nodes
        )
    return tuple(
        (node_id, kind, ABSTRACT_TEXT.get(kind, text))
        for node_id, kind, text in mechanism.nodes
    )


def _gold_edges(edges: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """Ground-truth goldScm.edges from (source, target, type) triples, carrying
    a referenceable edgeId (the `src_tgt` convention used by transferSpec)."""
    return [
        {
            "edgeId": f"{src}_{tgt}",
            "sourceId": src,
            "targetId": tgt,
            "type": edge_type,
            "evidenceLevel": "intervention_supported" if edge_type == "causal" else "domain_assumption",
            "estimand": f"E[Y|do({src})] - E[Y|do({src}')]" if edge_type == "causal" else "",
        }
        for src, tgt, edge_type in edges
    ]


def _variables(nodes: tuple[tuple[str, str, str], ...]) -> list[dict[str, Any]]:
    return [
        {"id": node_id, "kind": kind, "text": text, "timeIndex": _time_index(node_id), "source": "event_log"}
        for node_id, kind, text in nodes
    ]


def _rule_variables(rules: tuple[dict[str, str], ...]) -> list[dict[str, Any]]:
    """Rule nodes as observable variables: kind='rule', pre-task (timeIndex -1),
    carrying necessity + modality."""
    return [
        {"id": f"rule_{index}", "kind": "rule", "text": rule["text"], "timeIndex": -1, "source": "human",
         "necessity": rule.get("necessity", "required"), "modality": rule.get("modality", "obligatory")}
        for index, rule in enumerate(rules)
    ]


def _causal_edge_ids(edges: list[tuple[str, str, str]]) -> list[str]:
    return [f"{src}_{tgt}" for src, tgt, edge_type in edges if edge_type == "causal"]


def _transfer_spec(
    level: str,
    causal_total: int,
    shared_ids: list[str],
    s_variables: list[dict[str, Any]],
    rewires: list[dict[str, Any]],
    source_episode_id: str,
) -> dict[str, Any]:
    fraction = round(len(shared_ids) / causal_total, 4) if causal_total else 0.0
    return {
        "level": level,
        "sVariables": s_variables,
        "sharedBackbone": {"edgeIds": sorted(shared_ids), "fraction": fraction},
        "goldEditPlan": {"edges": rewires},
        "sourceRef": {"episodeId": source_episode_id, "graphId": f"g-{source_episode_id}"} if source_episode_id else None,
    }


def _select_target(mechanism: Mechanism, rng: random.Random) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Derive a target mechanism that shares an ARBITRARY (non-prefix) subset of
    the source's causal edges; the rest are replaced by new forward edges."""
    causal = [(src, tgt, edge_type) for src, tgt, edge_type in mechanism.edges if edge_type == "causal"]
    definitional = [(src, tgt, edge_type) for src, tgt, edge_type in mechanism.edges if edge_type != "causal"]
    k = min(len(causal) - 1, max(1, round(SELECT_SHARED_FRACTION * len(causal))))
    shared = sorted(rng.sample(causal, k), key=lambda edge: (edge[0], edge[1]))
    shared_pairs = {(src, tgt) for src, tgt, _ in shared}
    removed = [edge for edge in causal if (edge[0], edge[1]) not in shared_pairs]

    node_ids = [node_id for node_id, _, _ in mechanism.nodes]
    existing = {(src, tgt) for src, tgt, _ in mechanism.edges}
    candidates = [
        (u, v) for u in node_ids for v in node_ids
        if u != v and NODE_TIME_INDEX[v] > NODE_TIME_INDEX[u] and (u, v) not in existing
    ]
    rng.shuffle(candidates)
    used = set(existing)
    added: list[tuple[str, str, str]] = []
    for _ in removed:
        for pair in candidates:
            if pair not in used:
                used.add(pair)
                added.append((pair[0], pair[1], "causal"))
                break

    target_edges = sorted(shared + added + definitional, key=lambda edge: (edge[0], edge[1]))
    return target_edges, [f"{src}_{tgt}" for src, tgt, _ in shared]


def _adapt_target(mechanism: Mechanism) -> tuple[
    list[tuple[str, str, str]],
    list[tuple[str, str, str]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[str],
]:
    """Derive a target whose environment nodes (S-variables) differ: each
    S-variable is re-pointed to a prime variant and its incident edges are
    rewired (edge-level goldEditPlan)."""
    s_var_set = {node_id for node_id, _, _ in mechanism.nodes} & set(ADAPT_S_VARIABLES)
    prime: dict[str, str] = {}
    nodes: list[tuple[str, str, str]] = []
    for node_id, kind, text in mechanism.nodes:
        if node_id in s_var_set:
            variant = f"{node_id}p"
            prime[node_id] = variant
            nodes.append((variant, kind, f"{text}（目标环境变体）"))
        else:
            nodes.append((node_id, kind, text))

    rewires: list[dict[str, Any]] = []
    target_edges: list[tuple[str, str, str]] = []
    for src, tgt, edge_type in mechanism.edges:
        new_src = prime.get(src, src)
        new_tgt = prime.get(tgt, tgt)
        target_edges.append((new_src, new_tgt, edge_type))
        if new_src != src or new_tgt != tgt:
            rewires.append({
                "edgeId": f"{src}_{tgt}",
                "op": "rewire",
                "originalSourceId": src,
                "originalTargetId": tgt,
                "newSourceId": new_src,
                "newTargetId": new_tgt,
                "reason": "s-variable",
            })

    s_variables = [
        {"variable": var, "sourceEnv": mechanism.mechanism_id, "targetEnv": f"{mechanism.mechanism_id}__adapt", "rewiredTo": prime[var]}
        for var in sorted(prime)
    ]
    rewired_ids = {rewire["edgeId"] for rewire in rewires}
    shared_ids = [f"{src}_{tgt}" for src, tgt, edge_type in mechanism.edges if edge_type == "causal" and f"{src}_{tgt}" not in rewired_ids]
    return nodes, target_edges, s_variables, rewires, shared_ids


def _decoy_edges(mechanism: Mechanism, rng: random.Random) -> list[tuple[str, str, str]]:
    """A WRONG mechanism over the source's node surface: forward causal edges
    disjoint from the source's own edges, plus the definitional v->y edge. The
    disjoint structure makes the negative control discriminate from compatible
    targets (which share the source mechanism)."""
    node_ids = [node_id for node_id, _, _ in mechanism.nodes]
    source_pairs = {(src, tgt) for src, tgt, _ in mechanism.edges}
    candidates = [
        (u, v) for u in node_ids for v in node_ids
        if u != v and v != "y" and NODE_TIME_INDEX[v] > NODE_TIME_INDEX[u] and (u, v) not in source_pairs
    ]
    rng.shuffle(candidates)
    causal_count = sum(1 for _, _, edge_type in mechanism.edges if edge_type == "causal")
    decoy = [(u, v, "causal") for u, v in candidates[:causal_count]]
    decoy.append(("v", "y", "definitional"))
    return sorted(decoy, key=lambda edge: (edge[0], edge[1]))


def _make_record(
    mechanism: Mechanism,
    target_mechanism_id: str,
    role: str,
    level: str,
    abstraction: str,
    episode_id: str,
    split: str,
    arm: str,
    rng: random.Random,
    *,
    surface_nodes: tuple[tuple[str, str, str], ...],
    gold_edges: list[dict[str, Any]],
    transfer_spec: dict[str, Any],
    surface_group: str,
    rules: tuple[dict[str, str], ...] = (),
) -> dict[str, Any]:
    mechanism_correct = role in ("source", "target_compatible")
    p_success = mechanism.p_correct if mechanism_correct else mechanism.p_mismatch
    if arm in ("no_memory", "placebo"):
        p_success = mechanism.p_mismatch  # placebo == no_memory (constructed, not asserted)
    success = rng.random() < p_success
    required_rules = [
        {"text": rule["text"], "modality": rule.get("modality", "obligatory")}
        for rule in rules if rule.get("necessity", "required") == "required"
    ]
    return {
        "schemaVersion": 1,
        "record": {
            "episodeId": episode_id,
            "split": split,
            "taskFamily": mechanism.pattern,
            "taskPattern": mechanism.pattern,
            "difficulty": LEVEL_TO_DIFFICULTY[level],
            "abstraction": abstraction,
            "role": role,
            "arm": arm,
            "surfaceGroup": surface_group,
            "mechanismId": target_mechanism_id,
            "task": {"taskDesc": f"{surface_nodes[0][2]}（{level}·{abstraction}）", "goal": "任务成功"},
            "variables": _variables(surface_nodes) + _rule_variables(rules),
            "requiredRules": required_rules,
            "goldScm": {"mechanismId": target_mechanism_id, "edges": gold_edges},
            "transferSpec": transfer_spec,
            "causalFrame": {
                "observer": "benchmark-author",
                "basis": "projection",
                "note": "causality is an observer-imposed habit (因向量), not a discovered world property",
            },
            "outcome": {"value": "success" if success else "fail", "verifier": "合成验证器"},
        },
    }


def generate_episodes(
    seed: int = 2026,
    mechanisms: tuple[Mechanism, ...] = MECHANISMS,
    episodes_per_mechanism: int = 3,
    arms: tuple[str, ...] = ("scm", "placebo", "no_memory"),
    split: str = "train",
) -> list[dict[str, Any]]:
    """Deterministic generation: source + the three-level reuse ladder +
    negative controls, across the mechanism library."""
    records: list[dict[str, Any]] = []
    for mechanism in mechanisms:
        for index in range(max(1, episodes_per_mechanism)):
            base = f"{mechanism.mechanism_id}-{index}"
            source_id = f"{base}-src"
            causal_ids = _causal_edge_ids(list(mechanism.edges))

            # source: the mechanism demonstrated verbatim (direct, concrete).
            records.append(_make_record(
                mechanism, mechanism.mechanism_id, "source", "direct", "concrete", source_id, split,
                arms[index % len(arms)], _rng(seed, source_id, "outcome"),
                surface_nodes=mechanism.nodes,
                gold_edges=_gold_edges(list(mechanism.edges)),
                transfer_spec=_transfer_spec("direct", len(causal_ids), causal_ids, [], [], ""),
                surface_group=mechanism.mechanism_id,
                rules=MECHANISM_RULES.get(mechanism.mechanism_id, ()),
            ))

            # target_compatible ladder: 3 levels x abstraction (concrete only on
            # direct; select/adapt use partial + abstract to avoid confounding).
            ladder: list[tuple[str, str]] = [
                ("direct", "concrete"), ("direct", "partial"), ("direct", "abstract"),
                ("select", "partial"), ("select", "abstract"),
                ("adapt", "partial"), ("adapt", "abstract"),
            ]
            for level, abstraction in ladder:
                target_id = f"{base}-{level}-{abstraction}"
                surface_nodes = _abstract_nodes(mechanism, abstraction, index)
                if level == "direct":
                    target_mechanism_id = mechanism.mechanism_id
                    target_edges = list(mechanism.edges)
                    shared_ids = causal_ids
                    s_variables: list[dict[str, Any]] = []
                    rewires: list[dict[str, Any]] = []
                elif level == "select":
                    target_mechanism_id = f"{mechanism.mechanism_id}__select{index}"
                    target_edges, shared_ids = _select_target(mechanism, _rng(seed, target_id, "struct"))
                    s_variables = []
                    rewires = []
                else:  # adapt
                    target_mechanism_id = f"{mechanism.mechanism_id}__adapt{index}"
                    adapt_nodes, target_edges, s_variables, rewires, shared_ids = _adapt_target(mechanism)
                    surface_nodes = adapt_nodes  # adapt re-points the S-variable nodes
                records.append(_make_record(
                    mechanism, target_mechanism_id, "target_compatible", level, abstraction, target_id, split,
                    arms[(index + 1) % len(arms)], _rng(seed, target_id, "outcome"),
                    surface_nodes=surface_nodes,
                    gold_edges=_gold_edges(target_edges),
                    transfer_spec=_transfer_spec(level, len(causal_ids), shared_ids, s_variables, rewires, source_id),
                    surface_group=mechanism.mechanism_id,
                    rules=MECHANISM_RULES.get(mechanism.mechanism_id, ()),
                ))

            # target_mismatch negative controls: source surface, WRONG (disjoint)
            # causal structure so it discriminates from compatible targets.
            decoy_id = f"{mechanism.mechanism_id}__decoy{index}"
            decoy_edges = _decoy_edges(mechanism, _rng(seed, f"{base}-mism", "struct"))
            decoy_causal = _causal_edge_ids(decoy_edges)
            records.append(_make_record(
                mechanism, decoy_id, "target_mismatch", "direct", "concrete",
                f"{base}-mism", split, arms[(index + 2) % len(arms)], _rng(seed, f"{base}-mism", "outcome"),
                surface_nodes=mechanism.nodes,
                gold_edges=_gold_edges(decoy_edges),
                transfer_spec=_transfer_spec("direct", len(decoy_causal), [], [], [], ""),
                surface_group=mechanism.mechanism_id,
            ))
            records.append(_make_record(
                mechanism, decoy_id, "target_mismatch", "adapt", "partial",
                f"{base}-mism-adapt", split, arms[(index + 2) % len(arms)], _rng(seed, f"{base}-mism-adapt", "outcome"),
                surface_nodes=_abstract_nodes(mechanism, "partial", index),
                gold_edges=_gold_edges(decoy_edges),
                transfer_spec=_transfer_spec("adapt", len(decoy_causal), [], [], [], ""),
                surface_group=mechanism.mechanism_id,
            ))
    return records
