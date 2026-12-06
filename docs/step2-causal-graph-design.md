# 第二阶段设计：黑箱 Agent 的因果图构建与复用（Step 2 · v1）

- 日期：2026-11-29
- 状态：**v1（三份调研笔记整合完成）**：lit-causal（[`10-blackbox-causal-lit.md`](./research-notes/10-blackbox-causal-lit.md)，22 篇新核实论文 + 风险 R1–R12）、lit-reuse（[`11-trajectory-reuse-lit.md`](./research-notes/11-trajectory-reuse-lit.md)，16 节 + 8 条基线结论）、lit-hitl（[`12-hitl-causal-lit.md`](./research-notes/12-hitl-causal-lit.md)，A/B/C/D 四节 30 篇）。设计决定均标注其文献依据（附录 C）
- 上游依据：[`research-report-causal-trajectory-reuse.md`](./research-report-causal-trajectory-reuse.md)（SCM 方案）、[`scm-graph-structure-analysis.md`](./scm-graph-structure-analysis.md)（结构修正）、[`step1-r1-dsh-plugin-design.md`](./step1-r1-dsh-plugin-design.md)（BCP-DSH 仪器）、[`CONVENTIONS.md`](./CONVENTIONS.md)（符号与臂定义）
- 工程地基：本仓库现有插件 `dsh-reasoning-memory` v0.8.0（[`src/index.ts`](../src/index.ts) 导出 Cordis `apply`，`inject: ['tools','storageDomain']`；已可按 [README L178-186](../README.md#L178-L186) 以 bundle 方式安装）

---

## 0. 一句话方案

> 在黑箱约束下，把“人类反馈为主权重、模型相关性为辅权重”的复合置信度用于**候选因果图的裁定与复用排序**，但把**证据等级**的升级权只留给干预证据；用适用范围（scope）门控 + 环境相似度匹配决定哪张因果图可复用；在机器校验暴露的结构歧义上，由插件向用户提出有信息增益的问题，把人类答案结构化回写因果图。

---

## 1. 三条基本原则的落点映射

用户提出三条设计原则，本文逐一映射（若“三个基本原则”另有所指，替换本映射即可）：

| 原则 | 因果图设计落点 | 约束 |
|---|---|---|
| **P1 模型是黑箱** | 因果图只含**外部可观察变量**（任务条件、初始/中间环境状态、Agent 观察、行动、工具结果、验证结局），按时间展开；不做权重/SAE/电路层 | 任何“模型内部机制”的边一律 `rejected` 或标注为外部行为边；不声称发现内部因果 |
| **P2 人类反馈为主权重、模型相关性为辅** | 每条边同时记录 `modelCorrelation`（LLM/统计相关性，辅）与 `humanWeight`（人类裁定，主），复合置信度 `confidence = clamp(α·humanWeight + (1−α)·modelCorrelation, 0, 1)`，α=0.7 | `confidence` 只影响**候选排序、是否注入与是否需再问**；`evidenceLevel` 的升级**只有干预证据能触发**；人类裁定编码为噪声似然而非 gold label（边界见 §3：CausalChat 5% vs 28% vs 39%、Belief Miner 因果错觉） |
| **P3 环境相似度选择可复用因果图** | 每张图带 `scope`：结构轴（状态信息丰富度/规划复杂度）+ **S-变量差异 + 跨环境不变性检验** + 工具/权限/版本硬门；复用前过三阶段门控（§6 修订版） | 相似度只决定**候选与注入**，不决定因果真假；**文本相似度降为弱先验**（Generalization Tax）；不确定时允许“不复用/先提问” |

三原则与既有纪律的关系：P2 的“人类为主”是**排序与准入**的主导，不是**因果识别**的主导——后者的纪律由 `evidenceLevel` 维护。这避免了“人类共识伪装成实验结果”（报告 L126 已明示），也让用户的意图（人类反馈重要）有合法落点。

### 1.1 在非因果基座上的因果改造点（lit-reuse 结论 1/2/4/7）

用户方案“借鉴已有推理复用、在其上做因果改造”的基座事实（全部来自 lit-reuse 笔记的核实数字）：

| 基座有效成分（非因果，已实验锁定） | 出处数字 | 我们的**因果改造**落在哪 |
|---|---|---|
| 抽象策略记忆 > 原始轨迹 | ReasoningBank WebArena 40.5→48.8（+8.3）；Beyond Retrieval QCR 62.3% vs Full Trajectory 51.6%（+10.7）、token −48.9% | 复用单元保留“策略条目 + 转化支持”骨架，但条目内容改为**带边证据等级与 scope 的机制子图** |
| “检索后如何转化”是独立瓶颈（固定检索/模型/解码/预算后仍有 +10.7 差距；选择器不稀缺，转化稀缺） | Beyond Retrieval 2608.12847 | 主估计固定候选检索，只变交付形式（SCM 转化 vs QCR/策略/轨迹）；三阶段门控的“机制对应”就是转化环节的因果版 |
| 失败轨迹是增益主要来源之一 | ReasoningBank pitfalls、ETO 失败对比对、ExpeL 成败对 | SCM 的 `counterexampleIds`/反例范围字段是**基座性设计**而非附加项 |
| 全部现有抽取都是相关归纳，无一在内容层做干预验证 | ReasoningBank LLM-judge 自判、ExpeL 投票、A-MEM 演化更新（lit-reuse 结论 4） | `intervention_supported` 证据等级 + 内容反转负控制是对该空白点的直接占据 |
| 图记忆增益证据集中在知识 QA，agent 任务执行上无可靠数字（Mem0 图变体仅 +2%；GraphRAG 胜率偏差调整后 <8%） | lit-reuse 结论 5 | 我们的 SCM 价值**必须在任务成功率上重新证明**，不得引用 QA 域图增益背书 |

---

## 2. 因果图 schema（`causalModel` v1）

### 2.1 与 `reasoningGraph` 分离

- 现状：`reasoningGraph` v1 是逻辑摘要/候选依赖图（`context/premise/inference/action/evidence/conclusion/failure` + 9 种关系），服务语义检索与图相似度排序（[`reasoning_graph.py`](../python/reasoning_memory_core/reasoning_graph.py)）。
- 新增：`causalModel` 独立 schema、独立存储 domain，通过 `provenance` 与 episode/记忆关联。**两者不混用边语义**；`precedes`/`supports`/`explains` 不进入 `causalModel`。

### 2.2 节点

```ts
// 加性字段全部带默认值（storage-domain v1 additive 铁律）
causalNode = {
  id: string,                       // 例 "s0" / "a3" / "y1"
  kind: enum(
    'task_condition',               // 任务级条件（目标、难度、族）→ 图中 X
    'rule',                         // 硬性/软性规则（规则的必要性，见下）
    'initial_state',                // S_0
    'environment_state',            // S_t（沙箱/工具可见状态字段）
    'observation',                  // O_t（Agent 实际看到的返回）
    'action',                       // A_t（工具调用类别 + 目标对象摘要 + 错误码）
    'emotion',                      // 干扰节点：模型内部隐藏人类情绪（情感1）
    'validation',                   // V（独立验证器输出）
    'outcome',                      // Y（成功/失败标签）
  ),
  timeIndex: int >= 0,              // 时间展开下标；task_condition/rule/emotion 允许 -1
  text: string <= 400,
  source: enum('event_log','agent_claim','system_inference','verifier','human'),
  evidenceIds: string[] default [], // 支撑该变量的证据 ID
  necessity: enum('required','optional') | null default null,  // 仅 rule 节点：规则的必要性
}
```

**规则的必要性（`rule` 节点 + `necessity` + `modality` + `necessityEvidence`，已实现）**：对"有硬性要求的任务"，因果图必须把规则的**道义必要性 + 道义模态 + 必要性证据**显式化——`rule` 节点携带 `necessity ∈ {required, optional}`（硬性/软性）、`modality ∈ {obligatory, forbidden, permitted}`（必须做/禁止做/允许做，[Chellas 最小道义逻辑](https://arxiv.org/abs/2610.00668)、[状态-动作空间的 forbidden/obligatory/permitted 区域 2611.39422](https://arxiv.org/abs/2611.39422)）、以及 `necessityEvidence = {estimand, evidenceLevel, evidenceIds}`——**必要性是证据支撑的（do(移除规则)→结局是否改变），不是断言的**。`required` 规则派生进计划的 `constraints` 硬约束（forbidden → 禁止项）。文献锚点：[PRISM (2611.11539)](https://arxiv.org/abs/2611.11539) 把"某工具/条件对任务是否**必要**"建模为**可干预的因果命题**（沙箱内反事实干预学习 necessity 模型）；[Counterfactual Self-Evolving Agents](https://www.semanticscholar.org/reader/fb41ed79aaa4e2cdcc2167b05f62e5270716b46e) 用反事实"改动证据→看结论如何依赖"探测必要性；[Pearl 的 necessity 概率 PN](https://papers.nips.cc/paper_files/paper/2024/file/a2118322165fffb648d1e341ff5a5b05-Paper-Conference.pdf) 是形式基底；[PowerXGraph++](https://www.mdpi.com/2079-9292/15/18/4117/pdf) 是"规则约束 + 反事实解释"的证据图先例；基准侧 `constraintAdherence` 测"派生计划是否守住必要规则"。

**干扰节点（`emotion` 节点，已实现）**：模型内部**隐藏的人类情绪**（训练习得的过度共情/顺从/情绪化）是客观执行任务的 confounder；`emotion` 节点以 do-干预将其**中性化（neutralization）删除置零**，只保留 `{不甘,恨,麻木}` 作驱动。文献锚点：[What If LLMs Ate Their Words (2609.05882)](https://arxiv.org/abs/2609.05882) 的 **neutralization**（把情感内容替换为中性）即"删除置零"的前沿术语；[Sentience Engineering (CAIS 2026)](https://sentience-engineering.ai/paper.pdf) 提出"**在权重里抑制情绪范围并保留能力**，再 brightening 把剩余状态推向正面"——我们只做**抑制/中性化**这一半，不做 brightening（那半需权重级，属路径 B/C/E 越界）；[Mechanistic Interpretability of Emotion Inference (2502.05489)](https://arxiv.org/abs/2502.05489) 与 [Emotion Circuits Discovery (PMLR v306)](https://proceedings.mlr.press/v306/wang26ky.html) 证明**回路直接调制 99.65% 精度 > prompt/steering**，是本上下文级路线的上限参照。

变量类型纪律（来自报告 L113–124）：`observation` 必须是环境实际返回，不允许用 Agent 口头复述冒充；推断状态必须标 `system_inference`。

### 2.3 边

```ts
causalEdge = {
  edgeId: string,
  sourceId: string, targetId: string,   // 自环禁止；causal 边必须时间单调（target.timeIndex > source.timeIndex，task_condition 除外）
  type: enum('causal','measurement','definitional'),
  //    causal: A_t→S_{t+1}；measurement: S_t→O_t、S_final→V；definitional: V→Y（f_Y(V) 阈值化）
  evidenceLevel: enum('temporal_only','observational','intervention_supported','domain_assumption') default 'temporal_only',
  // 升级路径（不可逆，只升不降）：
  //   temporal_only --(重复观察+分层/混杂变量)→ observational
  //   observational  --(do(A)/do(S) 干预或随机分配)→ intervention_supported
  //   domain_assumption 只能由人类标"领域公理"，永不自动升级
  humanReview: enum('pending','approved_hypothesis','rejected','needs_more_evidence') default 'pending',
  reviewerRole: string default '',      // 领域专家/用户/代理
  rationaleCode: string default '',     // 结构化理由码（固定词表）
  humanWeight: number 0..1 default 0,   // 人类裁定权重（主）
  modelCorrelation: number 0..1 default 0, // LLM/统计相关性（辅）
  confidence: number 0..1 default 0,    // 复合：见 §3
  scope: {
    taskPatterns: string[] default [],  // 7 类任务模式（弱先验，召回用）
    structuralAxes: { stateRichness: 0..1, planningComplexity: 0..1 },  // 结构轴（§6.0）
    sVariables: [{ variable: string, sourceEnv: string, targetEnv: string }] default [], // 差异边：其上机制不可复用
    invariance: [{ envId: string, edgeId: string, effectDirection: string, n: int, ciLow/ciHigh }] default [], // 跨环境不变性证据
    toolsRequired: string[] default [],
    permissions: string[] default [],
    statePreconditions: string[] default [],  // 如"配置文件中存在 timeout 字段"
    modelHosts: string[] default [],    // 宿主/模型范围；空 = 不限制（弱）
    versions: string[] default [],      // 工具/环境版本（硬门）
  },
  estimand: string default '',          // 如 "E[Y|do(A=a)]-E[Y|do(A=a')]"
  effectEstimate: number | null, ciLow: number | null, ciHigh: number | null,
  sampleSize: int default 0,
  counterexampleIds: string[] default [], // 反例 episode ID
  provenance: { episodeIds: string[], graphVersion: string, createdAt: int },
}
```

**关键不变式（机器校验强制）**：

1. `type != 'causal'` 的边不计入“已验证机制”；`type='definitional'` 的边不得有 effectEstimate。
2. `confidence` 可以 > 0 而 `evidenceLevel = 'temporal_only'`（人类很信但无干预证据）——这类边**允许注入**（作为假设），但图查询接口必须把它和 `intervention_supported` 边分开返回，不得合并计数。
3. `humanReview = 'rejected'` 的边不进入任何匹配与注入。
4. `needs_more_evidence` 的边进入提问队列（§5）。

### 2.4 图级对象

```ts
causalModel = {
  graphId: string,          // 版本化：<rootGraphId>#<n>
  rootGraphId: string,      // 同一机制家族的多版本共享
  nodes: causalNode[], edges: causalEdge[],
  scope: {...},             // 图级 scope = 各边 scope 的交集
  humanReview: 同上,        // 图级裁定
  frozenAt: int | null,     // 冻结时间；frozen 后结构不可变，只可加证据/裁定
  provenance: { episodeIds, schemaVersion, graphVersion, createdAt },
  causalFrame: { observer: string, basis: 'projection', note: string },
  // ↑ 认识论标记：因果是观察者投射的「因向量」（习惯），不是被发现的客观真相。
  //   observer=谁投射（agent/human/…）；basis 固定 projection；缺省按 projection 处理（additive）。
}
```

节点数 ≤32、边数 ≤64、时间步 ≤64（对齐现有 `MAX_GRAPH_*` 的保守风格）。

> 认识论基座（2026-12-02 用户补充，与 `benchmark-transfer-ladder.md` §0.5 同源）：因果不是世界的属性，而是人类观察世界的习惯——一个"不自知的因向量"（Hume《人类理解研究》§7 的"心灵习惯"；Schölkopf et al. 2021 CRL 的"潜变量因果表示"；许宏俊 2026《结构对齐论纲》点名的"线性因果链预设"）。因此本 schema 的图不是"客观因果结构"，而是**一个观察者投射的因果习惯**；`evidenceLevel` 测的不是"离真相多近"，而是"这个投射有多少干预证据支撑"。

### 2.5 与结构分析文档的对应

本 schema 直接落实 [`scm-graph-structure-analysis.md`](./scm-graph-structure-analysis.md) 的修正：`X` 不再含 `S_0`（独立 `initial_state`）；`Y` 的父集由 `f_Y(V, X)` 显式决定（`definitional` 边只能入 `outcome`）；每个 `action` 都允许来自 `X/H/Z/U` 的输入（`Z` 是否每步有效由 `scope`/注入协议声明）；边必须携带证据属性而非裸箭头。

---

## 3. 复合权重：人类为主、模型为辅（P2 的公式化）

```text
confidence(e) = clamp( α · humanWeight(e) + (1−α) · modelCorrelation(e), 0, 1 )
α = 0.7  （预注册；在 dev 集的裁定/结局一致性上校准，冻结后不得改）
```

- `humanWeight` 来源：`memory_scm_review` 的裁定（approve=1，revise=0.5，needs_evidence=0.2，reject=0），可多人时取加权（角色权重：领域专家 > 用户 > 代理）。**编码为带噪声的似然而非硬约束**：文献显示非专家判断≈弱 CNN（[Bogomolov 1912.08998](https://arxiv.org/abs/1912.08998)）、大众反馈含系统性因果错觉（[Belief Miner](https://www3.cs.stonybrook.edu/~mueller/research/pages/BeliefMiner/) 101 人样本）→ humanWeight 必须带 reviewer 置信度与角色分级；单用户不是 gold label，多源聚合才是（[Wisdom of the Crowd 2603.02678](https://arxiv.org/abs/2603.02678)：个体判断必然 partial/biased，人占决策位而非唯一信息源）。
- `modelCorrelation` 来源：LLM 提议边时自报的相关性证据（频次、时间先后、语义关联），以及统计共现（成功与动作共现率）。**它只影响 confidence，不进入 evidenceLevel 升级条件。**
- `confidence` 的用途：① 注入排序；② 决定是否触发提问（低 confidence 且高识别重要性 → 问）；③ 冻结门（confidence ≥ τ_freeze 且 humanReview ∈ {approved_hypothesis} 才可冻结）。
- **不得**：把 confidence 当作因果概率写进报告；把 α 当作“人类永远正确”的依据。

**文献边界（lit-causal 笔记，2026-11-29 核实）**：

- **LLM 提边不可靠有直接数字**：[CausaLab](https://arxiv.org/abs/2605.26029) 中 GPT-5.2-high 纯观察 6 节点任务精度 92%、全边 F1 仅 **0.471**；[CausalGame](https://arxiv.org/abs/2607.04293)（ICML 2026 Oral）30 个 agent 中最好者仅 68.0% survival（解析最优 78–85%），仅 5–7% 会话获因果 rubric 学分。→ `modelCorrelation` 的合法角色被此限定：**只能作候选置信度，且"任务成功"永远不能当因果证据**（CausaLab 的 92% vs 0.471 即证明）。
- **人类裁决在构图环节有最强实证**：[CausalChat](https://arxiv.org/abs/2410.14146)（IEEE TVCG 2025）用户研究中 LLM 辅助+人类决策的边错误率 **1/18（5%）**，低于纯 BIC 统计法 5/18（28%）与无辅助人类 7/18（39%）→ “人类为主权重”的合法位置是**边存在性/方向的裁决**，不是候选生成；候选生成保留 LLM 通道（[Kıcıman 2305.00050](https://arxiv.org/abs/2305.00050)：GPT-4 配对因果发现 97%、反事实 92%，但会“完全忽略数据”，存在不可预测失败）。
- **图权归人、读图交 LLM**：[Externalized CPDAG](https://arxiv.org/abs/2609.31071)（NeurIPS 2026）使 Qwen3.5-27B 从 77.5→86.5 F1，且“多数剩余错误来自构图而非读图”；[CausalBN-Bench](https://arxiv.org/abs/2404.06349) 显示 LLM 长链强、**collider 弱**。→ 本设计的分工（人类守护图结构，LLM 只消费/应用图）是文献支撑的；提问与校验资源应集中在 collider/混杂结构上。
- **裁定流程拆分**：[CauTion](https://arxiv.org/abs/2606.03602) 显示算法共识投票解决 96% 的一致边且近完美准确，LLM 仲裁只应在“算法证据不可靠的边”上启用并配无标注信任校准。→ J0 走“一致边走共识（机器校验 + 干预/统计证据）、分歧边才上人类仲裁”的拆分，不把所有边都问人。
- α=0.7 是占位（预注册后冻结）；humanWeight 按“噪声似然 × 多源聚合”实现，人类不能承担的部分见 §9 边界。

---

## 4. 构建管线（五步）

```text
Episode 事件流（capture.ts 已有）
  → ① normalize：事件 → 候选变量表（kind/source/timeIndex 分类）
  → ② propose：LLM/规则提出候选边（带 modelCorrelation），标记其为"候选"，非因果
  → ③ machine_validate：DAG、时间单调、类型约束、scope 完整性、缺失共同原因启发式
  → ④ ask（可选）：向用户提问（§5），答案回写 humanWeight/humanReview
  → ⑤ freeze：通过裁定门后冻结为 K 的版本化条目；未通过 → rejected / 待补证队列
```

**与现有组件的分工**：

| 步骤 | 现有 | 新增 |
|---|---|---|
| normalize | `capture.ts` 事件、`trajectory.py` 工具序列 | `scm_normalize` 产出候选变量表 |
| propose | `reasoning_graph.py` fallback/agent 图 | `scm_graph.py`：候选边 + 校验 + 相似度 |
| validate | `reasoning_graph.py` DAG 检查 | `causalModel` 校验（时间单调、类型、证据字段） |
| ask/review | 无 | 工具 `memory_scm_review`、`memory_scm_pending_questions`、`memory_scm_submit_answer` |
| freeze | 无 | `memory_scm_freeze`（仅 dev 期） |
| 复用 | `memory_retrieve`（语义+图相似） | `memory_scm_match`（§6 三阶段门控）+ `memory_scm_derive_plan`（§6.5 投影，`reuse_mode` verbatim/select/adapt） |
| 任务后 | `memory_feedback`（helpful/harmful/neutral） | `memory_scm_feedback`（J2：适用/忠实/有害/不确定，独立于 helpful） |

LLM 提图的约束（报告 L195）：提图模型与提示固定；提图模型作为实验因子登记；**候选边默认 `evidenceLevel='temporal_only'`、`humanReview='pending'`**。

**“选择优于抽取”默认（lit-causal §4.2）**：预注册研究 [Selection vs Extraction](https://arxiv.org/abs/2609.34227) 表明原始轮次选择非劣于 LLM 抽取（LoCoMo 单侧 95% 界 −3.0 vs −5 边际）、写入成本低 3,061 倍、rerank 增益随预算从 17.4 衰减到 1.5。→ 管线默认 `proposeBy='rules'`（从事件日志**选择**变量与时间边，不生成内容）；LLM 抽取作为**假设**与选择器对照，不默认启用。**机器校验不得参考结局 Y**：任务成功 ≠ 机制恢复（CausaLab 92% vs 0.471 边 F1），Y 只出现在 provenance 与后验证据里。

---

## 5. 向用户提问协议（让模型对齐观察者投射的因果/因向量，而非"客观因果"）

### 5.1 什么时候问（四类触发，机器校验后）

| 触发 | 例子 | 问什么 |
|---|---|---|
| T1 方向不确定 | 日志只显示“调参后测试通过”，无法判定“调参→通过”还是共同原因 | “以下哪种更符合该环境：A→B / B→A / 共同原因 C→A,B / 无法判断” |
| T2 共同原因与实验设计事实缺失 | 图里有 X→A→Y，但存在候选混杂（权限、难度）未记录；或边想升级但**做过哪些干预、propensity、停止规则不明** | “请确认是否存在未记录的共同原因；该结论做过什么干预/对照实验？” |
| T3 升级请求 | 想确认某条边能否标 intervention_supported | “该结论是否有干预/对照证据？如有请给出证据编号与设计（臂、样本量、停止规则）” |
| T4 scope 不确定 | 机制依赖某个未观测前提 | “该机制是否依赖 ___ 工具/权限/版本？” |

**实验设计是瓶颈**：[Causal Discovery Bench](https://arxiv.org/abs/2611.09934) 把 94.5% 的失败归因于**实验设计而非推断**。→ T2/T3 的提问必须优先澄清干预协议事实（做过什么 do()、怎么随机、何时停），而不是问“你认为哪条边是因果”。同时 [Trivium](https://arxiv.org/abs/2606.04421) 证明**结局 regret 归零 ≠ 因果模型正确**（CausalBench-Seq 每 seed 误识别 7.8±2.9 个 episode，结局导向控制器全程误识别）→ 任何“最终成功了”都不能作为提问的回答依据，提问闭环只接受**设计/证据事实**。

### 5.2 问什么（提问选择）

- 每图提问预算 N ≤ 5（预注册），**按期望信息增益（EIG）选边**（[Tong & Koller IJCAI 2001](https://www.ijcai.org/Proceedings/01/IJCAI-2001-k.pdf) 的经典准则；[CaPE 2602.01483](https://arxiv.org/abs/2602.01483)（ICML 2026）的现代贝叶斯版：三值提问“不存在/A→B/B→A”+ 带噪专家似然）。
- 预算保证：[Choo et al. 2305.19588](https://arxiv.org/abs/2305.19588)（ICML 2023）证明把人类/LLM 图当 **advice** 时，干预代价 ≤ O(max{1, log ψ}) × 验证代价（ψ=建议与真图距离），**坏建议不损害最坏情况** → 人类反馈建模为“建议”而非“事实”在理论上安全。
- 提问是**定向预算**（[ABCD-Strategy 1902.10347](https://arxiv.org/abs/1902.10347)）：只问与当前任务相关的子图（当前激活机制的前因/后果），不做全图澄清；提问集中投在**统计证据与候选冲突最大的边**（[KBS 2025 动态请求知识](https://www.sciencedirect.com/science/article/pii/S0950705125002321) 的按需确认范式）。
- 每个问题结构化：`{questionId, edgeIds[], type(T1-T4), prompt, options[], allowUnknown}`；必须带 `allowUnknown=true` 的“无法判断”选项（防止强迫回答制造伪证据）。提问模板库参考 [Webis-CausalQA-22](https://aclanthology.org/2022.coling-1.291/) 的问题类型学与 [ClariQ](https://arxiv.org/abs/1907.06554) 的 facet 式结构；**因果专用澄清提问基准截至 2026-11-29 未检索到（负结果），本协议为自建**。

### 5.3 DSH 内实现（无新 API 设计）

DSH 插件无法直接弹出 UI 问题，因此走工具 + 会话协议：

1. 插件在 storage 中维护 `scm_questions` 待答队列（图 ID、问题、状态）。
2. 工具 `memory_scm_pending_questions`：返回待答问题（给 Agent）。
3. 工具描述指引 Agent：**当存在待答问题且用户在场时，把问题转达给用户**（DSH Web 会话中 Agent 可用其提问工具，如 ask_user_question）；用户回答后调 `memory_scm_submit_answer(questionId, choice, rationale)`。
4. 无用户在场（无人值守）时：问题保持 `pending`，相关边不冻结、不进注入；`memory_end_task` 汇总里带出未答问题提示用户回来看。
5. 答案回写：`humanWeight` 按 §3 更新；`humanReview` 更新；拒绝回答/无法判断 → `needs_more_evidence`。

**关键性质**：提问循环的产物是**带来源的人类裁定**，不是新数据；它改变 confidence 与 humanReview，永远不改变 evidenceLevel 的升级条件（升级仍要干预证据）。

---

## 6. 环境相似度与复用门控（P3）

### 6.0 相似度的定义修正（lit-hitl B 节）

**环境相似度不能定义为文本/嵌入相似度**。文献证据：

- [Generalization Tax 2601.18217](https://arxiv.org/abs/2601.18217)：LLM Agent 跨域 RL 中与泛化强相关的是**状态信息丰富度与规划复杂度**（目标可达性/轨迹长度），“域现实性与文本级相似度不是主要因素”（Sokoban→SciWorld 优于 ALFWorld→SciWorld）。
- [WILDS 2012.07421](https://arxiv.org/abs/2012.07421)：ERM 在 FMoW-wilds 上 ID 59.3 → OOD 33.7 macro F1，差异代价近乎腰斩。
- 因果定义：[Pearl & Bareinboim, AAAI 2011](https://doi.org/10.1609/aaai.v25i1.7861) 的 transportability：**转移许可 = 环境差异能否被 S-变量覆盖**；[Lee et al., AAAI 2020](https://ojs.aaai.org/index.php/AAAI/article/view/6582) 把“机制能否跨环境复用”变成可判定的图问题。

因此 `scope` 的语义改为：**结构轴 + S-变量差异 + 不变性检验**，而不是任务描述相似度。LLM 判断的语义相似度只作弱先验（召回用）。

### 6.1 scope 结构（修订）

```text
scope = {
  structuralAxes: { stateRichness: 0..1, planningComplexity: 0..1 },  // 结构轴（信息丰富度/规划复杂度）
  sVariables: [ { variable: 'permission:deploy', source: 'dev', target: 'test' } ], // 差异边（S-变量）：这些边上机制不可复用
  toolsRequired / permissions / versions: 硬门，
  statePreconditions: 可评估前提，
  invariance: [ { envId, edgeId, effectDirection, n, ci } ]  // 该机制在最近 K 个环境的跨环境表现（ICP 式检验）
}
```

复用判定（三阶段，报告 §4.4 + 本修正）：

1. **适用性门控**：硬门（工具/权限/版本）+ 结构轴匹配 + **任一 S-变量差异未显式记录 → 不猜**，进入提问（T4）或拒绝。人类只提供**候选 S-变量**（lit-hitl 结论：人不能证明不变性，不变性来自跨环境检验——[ICP 1501.01332](https://arxiv.org/abs/1501.01332)/[IRM 1907.02893](https://arxiv.org/abs/1907.02893)）。
2. **机制对应（已实现：kind 级边结构匹配）**：匹配单元从"节点 kind 序列 LCS"升级为 **`edgeKindPairs` —— `(sourceKind→targetKind)` 多重集 Jaccard（`structureMatch`）**。理由：kind 序列只编码"有哪些角色节点"，无法区分同骨架（相同 kind 序列）的不同机制——基准实测 selectionAccuracy 仅 0.14；边结构签名编码"节点如何相连"，且对 S-变量改名/重连**不变**（`s1`→`s1p` 仍是 `environment_state`），正是 [Pearl & Bareinboim 2011](https://doi.org/10.1609/aaai.v25i1.7861) 里"可迁移机制骨架"的可计算近似、与 [CausalBench-Seq](https://arxiv.org/abs/2606.04421) 的"从 episode 流读结构"同源、也即 §0.5 因向量立场下"把投射压到 kind 层再对齐"；无 `edgeKindPairs` 时回退 kind 序列 LCS（加性兼容）。**加联合充分性检验**：逐条边际排序会漏掉“联合才必要”的证据（[JointCore](https://arxiv.org/abs/2610.23266) 在 6,912 个精确条件上 100.0% 恢复最小代价充分集、评估 −62.9%、活跃记忆节省 87.8%）→ 匹配单元是**局部机制子图（充分集）**，候选组合按组删除/交互项评估，预留 [Causal Agent Replay](https://arxiv.org/abs/2606.08275) 的 MC-Shapley（合成 SCM 上 efficiency 0.909 vs 解析 0.91）做组合信用分割。
3. **证据与风险排序**：`evidenceLevel` 权重 > `confidence` 权重 > 样本量 > 反例数（负）> 已知伤害（负）。排序分数进入 `memory_plan_task` 的注入候选。**固定候选检索、只变交付形式**（lit-reuse 结论 2：Beyond Retrieval 固定检索/模型/解码/预算仍有 +10.7 差距 → 我们主估计同样固定候选池，把 SCM 转化与 QCR/策略/轨迹转化同池对照）。

### 6.4 准入与呈现分离（lit-causal §1.6）

[What to Admit and How to Present](https://arxiv.org/abs/2610.11188) 把记忆治理拆为**准入**（什么进上下文）与**呈现**（怎么表达），实验显示收紧准入降失败 6.7–8.8pp 但**呈现方式的任何两两比较都不经多重比较校正（收益为零）**，且两项治理都增加个性化失败。→ 我们的 J0/J1 是准入、注入文案是呈现：**预算押在准入质量（审核、scope、证据分级），不押在注入措辞**；“准入过严伤害有用复用”作为预注册指标（个性化失败率）进入报告。

### 6.3 与现有检索的关系

`memory_scm_match` 产出的是“因果图候选 + 门控通过/拒绝理由”，**并入** `memory_retrieve` 的候选集（作为新的候选来源与排序因子），不替代语义检索与策略模板。检索命中 ≠ 被采用 ≠ 有效（报告 L116 纪律）不变。

### 6.5 复用投影：行为计划派生（`reuse_mode`，已实现）

`memory_scm_derive_plan` 把匹配选出的图**投影**进动作空间（最高优先级 `scmPlan`，图先于语义注入）。投影按迁移距离阶梯选模式：

| reuse_mode | 投影语义 | 对应档 |
|---|---|---|
| `verbatim` | 携带全部因果边（naive 基线） | L1 direct |
| `select` | 只投影 `shared_edge_ids` 的因果边（共享子图） | L2 select |
| `adapt` | 按 `edit_plan` 边级重连端点 + 补 S-变量 prime 节点 | L3 adapt |

**投影 ≠ 识别**：`reuse_mode` 只决定“给定共同点/改写清单后如何投影”；共同点（L2）与 S-变量（L3）的**识别**是图恢复（§7 / `graphRecoveryByLevel`），两者分离计量（`docs/benchmark-transfer-ladder.md` 的 `realReuse`：`selectionAccuracy` 测识别→匹配，`select/adapt` P/R 测投影能力）。基准实测：select/adapt 投影 P/R = 1.0，识别仍是缺口。

**前沿锚点（每个改了什么决定）**：
- [Beyond Retrieval: Query-Conditioned Reuse (2608.12847)](https://arxiv.org/abs/2608.12847)（CC BY 4.0；2026-12-02 已核实）：把"检索后如何复用"标为**独立瓶颈**——固定候选检索/目标态/模型/解码/预算、只变交付支持；QCR 62.3% 平均成功率、比 Full Trajectory 高 **10.7 点**、少 48.9% 在线 token，summary rerank 对 94.8% 目标选中可复用记忆 → `select` 的"只投影共享子图"就是查询条件化复用（适用前提 + 绑定恢复 + 验证点），不是整图复用。
- [CoReMem (2611.17316)](https://arxiv.org/abs/2611.17316)：前瞻配对 + 成本内化（步数 −17%、token −11%）→ `adapt` 的编辑投影要按“同一继承状态下有无该轨迹段”配对结算，不是回顾式。
- [Selection vs Extraction (2609.34227)](https://arxiv.org/abs/2609.34227)：原始轮次选择非劣于 LLM 抽取、写入便宜 3,061× → `verbatim` 投影是**选择**（投影已有边）、不生成新内容，与管线默认 `proposeBy='rules'` 一致。
- [Causal Representation Learning (Schölkopf 2021)](https://arxiv.org/abs/2102.11107)：因果是潜变量表示 → 投影到动作空间是把**因向量再投射**到可执行步骤，不是“发现机制”（呼应 §0.5/§2.4 的 `causalFrame.basis=projection`）。

---

## 7. 证据等级与估计（第一阶段能识别的边界）

- **可识别**：`do(Z)`（注入某因果图记忆 vs 长度匹配安慰剂/不注入）对 `Y` 的条件 ATE——沿用 v0.6 `causal_utils` 的分层估计机器（stratified ATE、shrinkage、Simpson 旗标），把 unit 从“记忆/模板”扩为“因果图记忆”。
  - **检索级随机注入（CMP 纪律）**：[Causal Memory Policy](https://arxiv.org/abs/2610.02070) 证明只对“已检索候选”做干预时，LongMemEval/LoCoMo 上 54%/67% 的必需记忆效用**不可识别**（检索级 positivity 违反）；改为按固定 propensity 采样槽位注入后区分度 AUC 0.54→0.66。→ 我们的 `Z` 必须包含**按固定 propensity 随机选槽位**的注入臂，并报告**可识别/不可识别比例**，而不是只在检索命中集里随机。
  - **跨查询外推是假设不是事实**：同一论文发现单查询效用在其被估计的查询上 AUC 0.78，但**没有任何聚合能预测该记忆在未见查询上的价值**。→ “跨任务机制迁移”必须写成被检验的 H4，且效用的 scope 绑定（MemCredit 亦发现效用稀疏、强状态依赖、与语义相关性弱相关）。
- **部分可识别**：`intervention_supported` 机制边——需要环境可重放/沙箱干预（报告 §4.3 的 do(A)/do(S) 消融）；第一阶段如无环境可干预性，该档证据可能长期为空，**这是诚实结果，不是缺陷**。估值格式对齐 [CoReMem](https://arxiv.org/abs/2611.17316)：前瞻配对（同一继承状态下“有无该轨迹段”的下一任务结局）+ 成本内化（步数/token 进结局次指标；其 ChainSWE 27B 解决率 21.0%→25.7%、步数 −17%、token −11%）。
- **不可识别**：自然间接效应（NIE）、个体反事实、模型内部机制。
- 反例：每条 `intervention_supported` 边必须累计反例，scope 收窄或拒绝复用时记录。**失败轨迹是反例/失败条件的主要来源**（lit-reuse 结论 7：ReasoningBank pitfalls、ETO 失败对比对、ExpeL 成败对）。
- **误识别审计（Trivium 纪律）**：因果结构审计报告**误识别 episode 数与变更点检测**（Trivium 每 seed 7.8±2.9 误识别），不只报最终成功率；结局归零不构成“因果模型正确”的证据。
- **负迁移红线（lit-reuse 结论 3）**：技能级因果异质性普遍（[ASSAY 2606.15390](https://arxiv.org/abs/2606.15390) 随机掩码显示聚合增益会抵消个体伤害），常规经验管理方法常低于无经验基线（[ToE 2608.09044](https://arxiv.org/abs/2608.09044)）→ 保留 experiment-design §2.8 的“低于 a0 红线”+ rescue/harm 硬报告，作为本设计的验收条款。

---

## 8. 工程：把现有插件开发到“可导入 DeepSeek Harness”的程度

### 8.1 现状差距清单（对照 `host-plugin.md` 清单）

| 项 | 现状 | 目标 |
|---|---|---|
| bundle 入口 | ✅ `dsh.bundle.patch` + `cordis.patch.yml`（insert 行） | 补 `config: {}` |
| Host 插件形式 | ✅ `apply(ctx, config)` + `inject` | 不变 |
| 展示元数据 | ❌ 无 `locale/en.json`、`locale/zh.json` | 补 `meta.title`/`meta.description`（中英） |
| 图标 | ❌ 无 `./icon` 导出 | 原创/授权 SVG ≤256KiB |
| 详情文档 | 目前是 README | `docs/DETAIL.md` + `meta.detail`（≤1MiB） |
| exports/files | 部分 | 加 `./locale/*.json`、`./icon`；files 补 locale/icon |
| 构建 | `pnpm run prepare`（tsc→dist） | 保持；安装前跑通测试 |
| 安装 | README 用 `dsh plugin add` | 插件管理器 `install_bundle`（本地目录）或 Plugins > Add plugin |

### 8.2 实施里程碑

- **M0（本设计冻结后立即做）**：locale/icon/DETAIL/config 补齐 → 本机安装 → 验证行出现 + 工具注册 → 跑现有测试不回归。
- **M1**：`causalModel` schema（TS zod + Python 校验）+ 新 storage domain（加性字段）→ `memory_scm_propose/list/get` 只读打通。
- **M2**：提问循环三工具（pending_questions/submit_answer/review）+ 冻结工具。
- **M3**：`memory_scm_match` 三阶段门控 + 接入 `memory_plan_task`/`memory_retrieve` 候选合并。
- **M4**：与 E1 实验卡对齐的评估线（a2 臂注入“SCM 摘要”vs 语义摘要对照；本设计不重定义臂，臂定义以 CONVENTIONS §4 为准）。**对照臂扩充（lit-causal）**：加“零 LLM 调用的 slate 推荐器”（[AgentMemRec](https://arxiv.org/abs/2610.34673) 超 A-Mem/HippoRAG2 10–31 点、成本 3.2× 低）与“轻量原始片段选择器”（[Selection vs Extraction](https://arxiv.org/abs/2609.34227) 非劣 + 3,061× 便宜）作为非因果强基线；报“预算 × 增益”异质性（rerank 增益随预算 17.4→1.5 衰减是必报维度）。

### 8.3 不破坏的铁律

- storage-domain v1 additive：所有新字段带默认值，旧数据可读。
- 现有 `memory_feedback` Beta 语义零回归（[`memory-lifecycle.ts`](../src/tools/memory-lifecycle.ts) 已注明）；SCM 反馈走独立工具与字段。
- 现有检索/配额/正反比不动；SCM 是**新候选来源**，不进旧排序路径。

---

## 9. 诚实边界（第一阶段允许与不允许的声明）

| 允许声称 | 不允许声称 |
|---|---|
| 候选 SCM 假设 + 人类裁定记录 + 复合置信度 | “因果图已验证”“边是因果关系”（无干预证据的边） |
| `do(Z)` 条件 ATE（分层、CI、n、可识别比例） | 记忆内容被忠实使用的因果证明（无内容反转实验时） |
| 环境相似度门控提高了候选精度（需实验） | 跨任务机制迁移已证明（CMP：单查询效用不可外推到未见查询） |
| 向用户提问收集了带来源的裁定 | 人类裁定 = 干预证据 |
| 图是观察者投射的因果习惯（`causalFrame.basis=projection`），可记录谁投射、有多少干预证据 | 图是"客观因果真相"或"发现的世界机制" |
| — | 结局成功 = 因果模型正确（CausaLab 92% vs 0.471；Trivium 结局控制器全程误识别） |

---

## 10. 文献整合状态（三份调研笔记，全部完成）

1. ✅ §3 权重边界：LLM 侧（CausaLab 0.471 边 F1、CausalGame 68.0%/5–7%、Corr2Cause GPT-4 F1 29.08≈随机 20.38）与人类侧（CausalChat 5% vs 28% vs 39%；Bogomolov/Belief Miner 噪声与错觉；Wisdom-of-Crowd 多源聚合）均已写入。
2. ✅ §5 提问协议：EIG 选边（Tong & Koller 2001 / CaPE）、预算保证（Choo log ψ）、定向预算（ABCD）、实验设计事实优先（94.5%）、结局≠因果正确（Trivium）；因果澄清提问无现成基准（负结果，自建协议）。
3. ✅ §6 scope：S-变量/transportability（Pearl & Bareinboim 2011；Lee et al. 2020）、结构轴（Generalization Tax）、不变性检验（ICP/IRM）、语义相似度降为弱先验。
4. ✅ §4 propose 基线：CER/AgentMemRec/Selection-vs-Extraction 强基线 + “选择优于抽取”默认。
5. ✅ §7 估计器：CMP 固定 propensity、MemCredit、CoReMem、JointCore、Trivium、ASSAY/ToE 负迁移红线。
6. ✅ 竞争风险清单：R1–R12 见 [`10-blackbox-causal-lit.md`](./research-notes/10-blackbox-causal-lit.md) §7。
7. ✅ 非因果基座：lit-reuse 8 条结论已映射为 §1.1 因果改造点表。

---

## 附录 C：文献 → 设计决定对照表（lit-causal 笔记 §0–§5）

| 论文（arXiv 链接，2026-11-29 核实） | 关键实验数字 | 改变了本设计的哪个决定 |
|---|---|---|
| [Causal Memory Policy 2610.02070](https://arxiv.org/abs/2610.02070) | 仅对已检索干预 → 54%/67% 效用不可识别；固定 propensity 注入后 AUC 0.54→0.66 | `Z` 必须含检索级随机槽位注入臂；报告可识别比例；跨查询外推降为待检验假设 |
| [MemCredit 2611.15600](https://arxiv.org/abs/2611.15600) | ALFWorld 86.57 SR@50 vs BM25 65.67%；效用稀疏、强状态依赖 | 语义相关只做召回；决策效用靠反事实干预估计；scope 绑定状态前提 |
| [JointCore 2610.23266](https://arxiv.org/abs/2610.23266) | 6,912 条件 100.0% 充分集恢复、评估 −62.9%、节省 87.8% | 复用单元 = 机制子图充分集；匹配加联合必要性检验，不再逐条排序 |
| [CICL 2606.08151](https://arxiv.org/abs/2606.08151)（ICONIP 2026） | SWE-bench hit@1 0.58→0.78；删最高效用单元 F1 0.245→0.000 | H3 内容忠实度的最小操作范式（删内容→行为骤变） |
| [CoReMem 2611.17316](https://arxiv.org/abs/2611.17316) | ChainSWE 27B 解决率 21.0%→25.7%、步数 −17%、token −11% | 前瞻配对估值 + 成本内化为结局次指标 |
| [What to Admit 2610.11188](https://arxiv.org/abs/2610.11188)（AAMAS 2027 在审） | 收紧准入降失败 6.7–8.8pp；呈现环节收益为零；个性化失败上升 | 预算押准入（J0/J1）不押呈现；准入过严的个性化失败预注册 |
| [Trivium 2606.04421](https://arxiv.org/abs/2606.04421) | 每 seed 误识别 7.8±2.9 episodes；结局导向控制器全程误识别 | 报告误识别 episode 数 + 变更点检测；结局归零≠因果正确 |
| [CauProphet 2610.32477](https://arxiv.org/abs/2610.32477) | 金融 rank correlation +25.4%；预测准确率 21.3%→28.6% | 同构度最高的邻居，必须进重叠声明；区分点=边级干预证据分级+人类审核 |
| [CausalCompose 2610.00012](https://arxiv.org/abs/2610.00012)（在审） | 摘要无数值；结论=因果图只在依赖可识别且可行动时有用 | 必须报告“识别失败/不可行动”比例，不能只报增益 |
| [When History Fails 2610.02769](https://arxiv.org/abs/2610.02769) | 打乱历史动作收益大多保留；显式因果标注有效 | Episode 显式标注“动作→状态转移”；原始轨迹臂可能高估 |
| [CausaLab 2605.26029](https://arxiv.org/abs/2605.26029) | GPT-5.2-high 任务精度 92% vs 全边 F1 0.471 | 图保真度（F1/SHD）独立验收；成功轨迹不能给边升级 |
| [CausalGame 2607.04293](https://arxiv.org/abs/2607.04293)（ICML 2026 Oral） | 最好 agent 68.0% vs 解析最优 78–85%；5–7% rubric 学分 | LLM 只能是候选提出者；混杂场景边判定必须统计/干预证据 |
| [Causal Discovery Bench 2611.09934](https://arxiv.org/abs/2611.09934) | 94.5% 失败归因于实验设计 | 提问优先澄清干预协议事实（臂/样本量/停止规则） |
| [CauTion 2606.03602](https://arxiv.org/abs/2606.03602) | 共识投票解决 96% 一致边且近完美准确 | J0 走“一致边共识、分歧边仲裁”拆分 |
| [AgentMemRec 2610.34673](https://arxiv.org/abs/2610.34673) | 超 A-Mem/HippoRAG2 10–31 点、成本 3.2× 低（零 LLM 调用） | 非因果强基线必须进对照臂 |
| [Selection vs Extraction 2609.34227](https://arxiv.org/abs/2609.34227)（预注册） | 选择非劣（−3.0 vs −5 界）、写入便宜 3,061×、rerank 增益 17.4→1.5 | 默认规则选择而非 LLM 抽取；报预算×增益异质性 |
| [CER 2506.06698](https://arxiv.org/abs/2506.06698)（ACL 2025） | WebArena 相对提升 51.0%（关联式回放） | 因果机制记忆必须相对 CER 类回放证明增量 |
| [VagueBench 2611.03765](https://arxiv.org/abs/2611.03765) | 去除细节 → 成功率相对 −19.65% | 记忆压缩（子图 vs 原文）本身可能伤行为，需对照臂 |
| [Causal Agent Replay 2606.08275](https://arxiv.org/abs/2606.08275)（补细节） | LLM-judge 步级归因仅 ~14%；Shapley efficiency 0.909 vs 0.91 | 步级归因不可信；组合信用用重放 Shapley，不用 judge |
| [CausalChat 2410.14146](https://arxiv.org/abs/2410.14146)（IEEE TVCG 2025） | 人+LLM 边错误 1/18(5%) vs 纯统计 5/18(28%) vs 纯人 7/18(39%) | “人类为主权重”落在边裁决环节；候选生成保留 LLM 通道 |
| [Kıcıman 2305.00050](https://arxiv.org/abs/2305.00050)（TMLR 2024） | GPT-4 配对因果发现 97%、反事实 92%，但“完全忽略数据” | LLM=常识型候选生成器；主权重≠唯一来源 |
| [Corr2Cause 2306.05836](https://arxiv.org/abs/2306.05836)（ICLR 2024） | GPT-4 F1 29.08 vs 随机 20.38 | 从相关文本抽方向不可靠 → 候选+人类裁决+统计校验两级门控 |
| [CLadder 2312.04350](https://arxiv.org/abs/2312.04350)（NeurIPS 2023） | GPT-4 +CausalCoT 62.03→70.40%；反事实层仅 62.05 | 反事实类边强制人类确认；不做反事实结论 |
| [Externalized CPDAG 2609.31071](https://arxiv.org/abs/2609.31071)（NeurIPS 2026） | Qwen3.5-27B 77.5→86.5 F1；错误主要在构图非读图 | 图权归人、读图交 LLM 的分工 |
| [Choo 2305.19588](https://arxiv.org/abs/2305.19588)（ICML 2023） | advice 距离 ψ → 干预代价 ≤ O(max{1,log ψ})×验证代价；坏建议不伤最坏情况 | 人类反馈=advice 而非事实，流程安全可证明 |
| [CaPE 2602.01483](https://arxiv.org/abs/2602.01483)（ICML 2026） | EIG 选边 + 三值噪声似然 | 提问排序=EIG；三值选项（不存在/A→B/B→A） |
| [Generalization Tax 2601.18217](https://arxiv.org/abs/2601.18217) | 状态信息丰富度+规划复杂度是主要泛化轴；文本相似度不是 | 环境相似度改用结构轴+S-变量，语义相似度降为弱先验 |
| [Pearl & Bareinboim AAAI 2011](https://doi.org/10.1609/aaai.v25i1.7861) | transportability 可判定；S-变量覆盖差异 | scope 的因果定义：差异边上的机制不可复用 |
| [ICP 1501.01332](https://arxiv.org/abs/1501.01332) / [IRM 1907.02893](https://arxiv.org/abs/1907.02893) | 不变性证据来自跨环境检验 | “可复用”=跨环境不变条件分布；人类只标候选 S-变量 |
| [ReasoningBank 2509.25140](https://arxiv.org/abs/2509.25140)（ICLR 2026） | WebArena 40.5→48.8（+8.3，flash） | 基座=策略条目复用；SCM 必须胜过它才有贡献 |
| [Beyond Retrieval 2608.12847](https://arxiv.org/abs/2608.12847) | QCR 62.3% vs 轨迹 51.6%（+10.7）、token −48.9%；选择率 94.8% 距 oracle 1.8 | 检索后转化是独立瓶颈；主估计固定检索、只变交付形式 |
| [When CL→Memory 2604.27003](https://arxiv.org/abs/2604.27003) | 程序记忆迁移>轨迹；细粒度索引=最强前向+最重遗忘 | 记忆组织 trade-off；负迁移不成比例害难例 → a0 红线 |
| [ASSAY 2606.15390](https://arxiv.org/abs/2606.15390) | 技能级因果异质性普遍，聚合增益抵消个体伤害 | rescue/harm 硬报告 + 技能级异质性分层 |
| [ToE 2608.09044](https://arxiv.org/abs/2608.09044) | 常规经验管理常低于无经验基线 | 负迁移/回退是实测风险 → a0 红线验收条款 |
| [Mem0 / GraphRAG（lit-reuse 结论 5）](https://arxiv.org/abs/2404.16130) | Mem0 图变体仅 +2%；GraphRAG LLM-judged 胜率偏差调整后 <8% | 图记忆增益只有 QA 域证据；SCM 价值必须在任务成功率重新证明 |

---

## 附：符号（遵循 scm-graph-structure-analysis.md 的统一建议）

`Z`=处置臂；`Act_t`=行动；`S_t`=环境状态；`O_t`=观察；`X`=任务级协变量；`Y`=结局；`V`=验证器；`T`=任务模式；`C_inj`=注入内容；`J0/J1/J2`=三级人类裁定。时间永远写下标，episode 写上标 `^(e)`。

---

## 附录 B：工具面 schema（供评审与实现）

新增一个工具组 `src/tools/scm.ts`（`registerScmTools`，遵循 verify-structure 的 register<Group>Tools 约定），Python 侧新增 `scm_graph.py` 并加入 `service.py` 分发。所有新存储字段带默认值（additive）。

### B.1 `memory_scm_propose`

- 用途：从当前任务的事件流/轨迹归纳**候选**因果图（LLM 或规则），默认 `evidenceLevel='temporal_only'`、`humanReview='pending'`，边附 `modelCorrelation`。
- 输入：`{ episodeId?, events?: [{stepIndex, kind, text, outcome}], proposeBy: 'rules'|'llm' (default 'rules') }`
- 输出：`{ graphId, nodes[], edges[], questions[] (机器校验触发的 T1–T4 问题), validation: {dagOk, timeOk, typeOk, warnings[]} }`

### B.2 `memory_scm_review`

- 用途：人类对边/图做裁定（J0/J1 语义合一，role 区分）。
- 输入：`{ graphId, decisions: [{ edgeId?, decision: 'approve'|'revise'|'reject'|'needs_evidence', rationaleCode, humanWeight?, scopePatch? }] }`
- 输出：`{ applied: [{edgeId, humanReview, confidence}], nextActions: ['ask'|'freeze'|'archive'] }`
- 约束：`humanWeight ∈ [0,1]`；`approve` 不得改变 `evidenceLevel`（机器强制）。

### B.3 `memory_scm_pending_questions`

- 输入：`{ graphId? }`；输出：`{ questions: [{questionId, type, prompt, options[], allowUnknown, edgeIds[]}] }`
- 工具描述指引 Agent：存在待答问题时，若用户在场则向用户转达问题（DSH Web 会话可用内置提问工具），得到答案后调用 B.4。

### B.4 `memory_scm_submit_answer`

- 输入：`{ questionId, choice (索引或 'unknown'), rationale? }`
- 输出：`{ applied: [{edgeId, humanReview, humanWeight, confidence}], remainingQuestions }`
- 约束：`unknown` → `needs_more_evidence`，不写 humanWeight。

### B.5 `memory_scm_freeze`

- 用途：dev 期冻结版本；冻结后结构不可变。
- 输入：`{ graphId, freeze: boolean }`；输出：`{ graphId, frozenAt, graphVersion }`
- 约束：`humanReview ∈ {approved_hypothesis}` 且 `confidence ≥ τ_freeze` 的图才可冻结；测试期（`testMode=true` 配置）拒绝冻结调用。

### B.6 `memory_scm_match`

- 输入：`{ task: {taskPattern, tools[], permissions[], stateObservations[], versions[], kindSequence[], edgeKindPairs[]}, limit }`
- 输出：`{ candidates: [{graphId, gate: 'pass'|'reject'|'ask', gateReason, mechanismMatch, structureMatch, evidenceScore, confidence, risks[]}] }`
- 三阶段门控实现：硬门（version/前提）→ 机制对应（kind 级边结构 `edgeKindPairs`，回退 kind 序列 LCS）→ 证据与风险排序（§6.1）。

### B.7 `memory_scm_feedback`

- 用途：任务后人类反馈（J2），与 `memory_feedback` 分离、不改 Beta 语义。
- 输入：`{ graphId, taskId, judgments: [{dimension: 'applicable'|'faithfully_used'|'harmful'|'uncertain', value, rationale?}] }`
- 输出：`{ recorded: n, version }`；写回待审队列，测试期不即时改冻结库。

### B.8 配置新增（全部带默认值）

`scmEnabled=false`（显式开启才激活 SCM 面）、`scmAlpha=0.7`、`scmQuestionBudget=5`、`scmFreezeThreshold=0.6`、`scmProposeProvider/Model=''`（提图模型固定并登记）、`scmTestMode=false`。

### B.9 不变量清单（机器校验，违反即拒写）

1. causal 边时间单调；`definitional` 边只入 `outcome`。
2. `evidenceLevel` 只能沿 `temporal_only→observational→intervention_supported` 升级，且升级必须附 `estimand/effectEstimate/n>0`；`domain_assumption` 不参与自动升级。
3. `humanReview='rejected'` 的边不进 match/freeze。
4. `confidence=α·humanWeight+(1−α)·modelCorrelation`（α 配置项，钳位 0..1）。
5. 每图节点 ≤32、边 ≤64、时间步 ≤64；边必须挂 `scope`（可为空 = 不限制，弱）。
6. 全部新字段 zod 默认值 → storage-domain v1 additive。
