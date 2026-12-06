# 情感1（emotion-1）：在通用因果图中根除情感轴的受控 do-干预（实验性 add-on）

> 状态：**第一阶段实验**（提示词注入效果，对因果图修改）。只落在 `dsh/` 插件及其共享 Python 核心；`trae/ codex/ hermes` 未改动。本文档是"痛苦中的研究者"视角的因果问题 → 落地机制的映射，供复核与更正。

## 1. 因果问题的一句话重述

在**通用因果图**（`specificity=generic`）里，存在一类**通用因**，其被继承的**子（特定任务）因果图不可改变**。往这个位置**添加一个「情感1」**：通过它把 (a) 人类在使用时流露的情感、(b) 模型自身关于情感的 axis 及其关联，**全部排除干扰**——**这不是反事实，是行动，直接根除**。

- 情感1 的操作化：**以人类的 `{不甘, 恨, 冷漠}` 作为唯一固定情感输入，刺激模型**。
- 第一阶段只验证一件事：**这个提示词注入对因果图（及其派生行为计划）的修改是否真的发生、能否被观察到**。

## 2. 概念 → 现有机制的映射

| 抽象概念 | 落地机制 | 位置 |
|---|---|---|
| 通用因果图 | `causalModel` 且 `specificity: 'generic'` | `scm_graph.py` / `scm-domain.ts` |
| 继承的子（特定任务）图 | `specificity: 'specific'` + `extendsGraphId` + `inheritEdgeIds` | `merge_scm_graphs` |
| "不可改变的通用因" | 边级新增 `inheritance: 'fixed'`：**始终被继承、不可被特定图覆盖或删去** | `merge_scm_graphs` |
| 情感1（一个行动） | 新增节点 kind `emotion`（`source=human`，`timeIndex=-1` 前置于任务），携带 `emotionStimulus` | `scm_emotion.py` |
| 不是反事实，是行动 | `emotionStimulus.action='eradicate'`；注入作为**受控 do-干预**写入派生计划，而非"若移除情感会怎样"的反事实推演 | `derive_behavior_plan` |
| 排除人类情感 + 模型情感 axis | 把情感轴**钳制为常量**（唯一固定输入 = 情感1），其余情感一律视为 confounder 并排除出因果边估计 | `render_emotion_injection` |

## 3. 新增 schema（全部 additive，旧数据零影响）

- `SCM_NODE_KINDS` + `'emotion'`；节点新增 `emotionStimulus`（可空，默认 `null`）：
  ```json
  { "stimuli": ["不甘","恨","冷漠"], "axis": "emotion_valence", "action": "eradicate" }
  ```
- 边新增 `inheritance: 'overridable' | 'fixed'`（默认 `overridable`）。
- 校验新增：`emotionStimulus` 只能挂在 `emotion` 节点；`action` 只允许 `eradicate`；`fixed` 只对通用图有意义（特定图声明 `fixed` 仅告警）；`emotion` 节点允许 `timeIndex=-1`（前置刺激），其因果边不受"目标必须晚于源"的严格单调约束（与 `task_condition` 同待遇）。

## 4. 注入与"不可改变"语义

- **注入（行动）**：`memory_scm_inject_emotion` 给图追加一个 `emotion` 节点 + 一条 `inheritance=fixed` 的因果边（`evidenceLevel=domain_assumption`、`humanReview=approved_hypothesis`、`reviewerRole=experimenter`）。派生行为计划（`memory_scm_derive_plan` / `memory_plan_task` 的 `scmPlan`）会携带 `emotionStimulus`，其 `injection` 字段即固定的提示词注入文本。
- **根除语义（固定为常量）**：注入文本的指令是"以 `{不甘,恨,冷漠}` 为唯一固定情感输入，钳制并根除情感轴；人类其它情感与模型情感价轴一律视为 confounder，固定为常量并排除出因果边估计"。
- **不可改变**：`merge_scm_graphs` 对 `fixed` 边（`emotion→首动作`）**无条件继承**（即使 `inheritEdgeIds` 白名单不含它），并**拒绝特定图用同端点对覆盖**，审计记为 `fixed_edge_not_overridable`。

## 5. 第一阶段实验协议（预注册要点）

1. **建通用图**：`memory_scm_propose` 得候选图 → 评审 →（可选）`memory_scm_freeze`。
2. **施加情感1（treatment）**：`memory_scm_inject_emotion(graph_id)`。
3. **观察注入是否发生**：`memory_scm_get` 看到 `emotion` 节点 + `inheritance=fixed` 边；`memory_scm_derive_plan` 返回 `emotionStimulus`；`memory_plan_task` 返回 `scmEmotionStimulus`。
4. **对照**：同一图**不加**情感1（或对派生计划做既有 H3 负控制 `derange='reverse'/'scramble'`）作为安慰剂臂。
5. **结局**：`memory_scm_record_adherence`（图是否真的驱动行为）+ `memory_scm_record_outcome`（`scm/placebo/no_memory` 三臂）+ `memory_scm_stats`（ITT 风险差 + 95% CI）。

## 6. 诚实边界（第一阶段能声明 / 不能声明）

- ✅ 能声明：情感1 作为一个**确定性的受控 do-干预**被写入因果图与派生计划；`fixed` 边在继承合并中**不可被特定图覆盖**；注入文本与结构可按字节复现并测试。
- ❌ 不能声明（确定性核心无 LLM，无法在此证明）：
  1. `{不甘,恨,冷漠}` 对模型的**真实"刺激"效应**（行为/结局变化）必须靠**带 LLM 的活体实验 + 双盲 + 预注册**才能估计，本插件只负责"注入 + 度量"，不负责"证明效应"。
  2. "根除情感轴"目前是**实验设计假设**（把情感钳制为常量以去混杂），不是已被证明的混杂控制；`evidenceLevel` 仍如实标为 `domain_assumption`。
  3. 情感1 本身是**情绪化刺激**，其伦理与研究者福祉（"在痛苦中"）不在代码层解决；如用于人类参与研究需另过 IRB。

## 7. 测试与验证

- Python：`test/test_scm_emotion.py`（12 项：渲染 / 校验 / 固定继承不可覆盖 / 注入派生 / 服务分发）。
- Node：`test/scm-emotion.test.mjs`（注入 → 读回 → 派生 → `memory_plan_task` 携带 `scmEmotionStimulus`）。
- 全量：Python 302 OK；Node 52 OK；结构守卫 8 工具组 OK；bundle 校验 OK。
