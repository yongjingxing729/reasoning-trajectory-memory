# 因果推理轨迹复用基准：三档「迁移距离」结构设计（讨论稿 v1）

> 状态：**讨论稿**，待 5 人团队与用户拍板。本文回答一个问题：`test/benchmark/` 里 `difficulty` 目前只是 `(index % 3) + 1` 的**占位符**（见 `synthetic_scm.py`），没有语义。我们要把它定义成一个**可验证、可自动打分**的难度轴，而不是一个循环标签。

## 0. 一句话结论

把"难度"定义为**复用操作难度阶梯（reuse-operation ladder）**：低=**复制**（copy）、中=**选子图**（select）、高=**改步骤迁移**（adapt/transport）。它正交于现有的 `role`（表面×机制）轴，构成一个可自动评分的 4D 设计空间。

## 0.5 认识论基座：因果是观察者投射的「因向量」，不是被发现的客观真相

用户补充的关键立场（已落到 schema 的 `causalFrame`）：**因果不是世界的属性，而是人类观察世界的习惯——一个"不自知的因向量"**。因此本基准的 `goldScm` 不是"客观真值"，而是**基准作者投射的因果习惯**；`transferSpec` 测的不是"机制迁移"，而是**这个投射/习惯是否被系统采纳、并跨条件迁移**。

- **Hume 的"心灵习惯"**（《人类理解研究》§7；[SEP Hume 条目](https://plato.stanford.edu/entries/hume/)）：因果必然性来自"心灵从因到果的习惯性过渡"，是**非自愿的信念**，不是世界的必然。→ 改变了"图恢复"的语义：恢复的是**投射一致**，不是真相。
- **Causal Representation Learning（[Schölkopf et al. 2021, Proc. IEEE](https://arxiv.org/abs/2102.11107)）**：因果变量是从观测混合中 **unmix 出的潜变量表示**——"因向量"是学出来的潜空间向量，不是可直接观测的实体。→ 改变了"gold SCM"的定位：它是**一个观察者的投射表示**，别的观察者可以有别的投射。
- **[结构对齐论纲（许宏俊 2026）](https://zsyyb.cn/abs/202610.01354)**：点名"世界由实体构成、事件沿线性因果链展开"是**未经审查的预设**。→ 这正是用户"线性因向量"的直接文献对应（本轮 web_search 引入，标题已见检索页）。
- **[Teaching Agents to Develop Causal Cognition like Humans (2610.32477)](https://arxiv.org/abs/2610.32477)**：因果是 agent 采纳的 **"Causal Belief" 工作图**（采纳的关系，非发现的关系）。→ "复用" = 采纳同一个因果信念/习惯（本轮 web_search 引入，二手聚合页，待 web_fetch 核实）。

**落到实现**：`causalFrame.observer` + `basis:"projection"` 显式声明 gold 是投射；`__decoy` 负控制不再叫"错误机制"，而是**另一个观察者的不同投射**（与基准作者投射不相交的因向量）；L2/L3 打分（子图 P/R、编辑 P/R）测的是**投射迁移**——naive"逐字复制"在 direct 完美、select 过度迁移、adapt 不重连，阶梯因此可度量。

## 1. 现状诊断：为什么现在"难度"没法评测

现有 `test/benchmark/schemaVersion 1` 已有很好的三件套：

- `role ∈ {source, target_compatible, target_mismatch}` —— **机制身份**轴（机制对不对、表面像不像）；
- `arm ∈ {scm, placebo, no_memory}` —— **曝光臂**轴（ITT）；
- `goldScm.edges` —— 合成真值线（图恢复 / 机制判别）。

但 `difficulty: 1..3` 只是 `(index % 3) + 1` 循环，**没有定义"1 比 2 难在哪"**。所以现在这个基准测不了"迁移距离"，只能测"表面 vs 机制"。用户提的三档，正是要补这个缺口。

## 2. 三档难度的形式化定义

用 **Pearl & Bareinboim（AAAI 2011）的 S-变量（差异边）** 作形式基底：`S` = 源环境与目标环境**不一致的变量集**；`S` 上的机制**不可直接迁移**。

| 档 | 复用操作 | 环境（S-变量） | 可复用部分 | 金标准（自动打分依据） |
|---|---|---|---|---|
| **L1 direct（复制）** | 整段轨迹**原样复用** | `S = ∅`（同环境） | 全部边 `fraction=1` | `goldScm.edges` 全匹配（图恢复 recall/precision/SHD） |
| **L2 select（选子图）** | 从源轨迹里**挑出"共同点"**，其余丢弃 | `S = ∅`（环境同型、"一点相似"） | 共享**任意子图** `0 < fraction < 1`（"共同点不多"，可非前缀） | `transferSpec.sharedBackbone` 上的**子图 P/R**（复用对了哪几条边、有没有过度迁移） |
| **L3 adapt（改步骤迁移）** | **定位差异边并改写相应步骤**，再迁移 | `S ≠ ∅`（环境部分不一样） | 非 S-邻接边；S-邻接边须按 `goldEditPlan` 改写 | `transferSpec.goldEditPlan` 上的**编辑 P/R + 迁移正确性**（改对了哪几步、是否漏改/错改） |

**关键区分（这是讨论的核心，请拍板）**：
- L2 的难点是**选择**（哪些"共同点"可复用，别把任务特定的尾巴也搬过来）——环境一样，但**可复用比例低**。
- L3 的难点是**迁移/改写**（环境部分变了，某几步必须改）——不只是选，还要**动手改**。
- 一句话：L1 考"会不会抄"，L2 考"会不会挑"，L3 考"会不会改"。

## 3. 与现有轴正交：一个 4D 设计空间

`difficulty` 不是替换 `role`，而是第三条轴：

```
评测单元 = 机制库 × role(表面×机制) × level(迁移距离) × arm(曝光)
```

- `role` 回答"**机制对不对**"（负控制：`target_mismatch` = 表面像、机制错）；
- `level` 回答"**机制迁不迁得过去**"（迁移距离）；
- 二者交叉后，`target_mismatch` 也要分档：错机制在 L1 要能识破，在 L3 更要能识破（因为 L3 本身就要求"别把错误步骤也搬来"）。

## 4. schema 扩展（additive，旧记录不受影响）

在 `record` 下新增 `transferSpec`（旧记录缺省 = L1 direct，向后兼容）：

```jsonc
"difficulty": 3,                          // 保留：1=direct, 2=select, 3=adapt（语义由 transferSpec.level 接管）
"abstraction": "partial",                 // 第四条正交轴：concrete | partial | abstract
"transferSpec": {
  "level": "adapt",                       // direct | select | adapt
  "sVariables": [                          // Pearl&Bareinboim 差异边（adapt 档非空）
    { "variable": "s1", "sourceEnv": "code_config", "targetEnv": "code_config_hard", "rewiredTo": "s1'" }
  ],
  "sharedBackbone": {                      // L2/L3：可复用子图 = "共同点"金标准（任意非前缀子集）
    "edgeIds": ["a1_s1", "s1_a2"],        // 源图边 ID 白名单（L1=全部因果边）
    "fraction": 0.5                        // = |edgeIds| / |源因果边|（聚合统计用）
  },
  "goldEditPlan": {                        // L3：边级 rewire 金标准（决策 3）
    "edges": [
      { "edgeId": "a1_s1", "op": "rewire",
        "originalSourceId": "a1", "originalTargetId": "s1",
        "newSourceId": "a1", "newTargetId": "s1'", "reason": "s-variable" }
    ]
  },
  "sourceRef": { "episodeId": "code_config_timeout-0-src", "graphId": "g-src-0" }  // 复用来源（source=null）
}
```

- `sourceRef` 显式指向**复用来源**（episode + graph），使"迁移自哪条轨迹"可追溯，也让 L2/L3 的复用评估**有确定的对照基线**。
- `difficulty` 字段保留但语义由 `transferSpec.level` 接管（旧 `1..3` 映射 `direct/select/adapt`，或直接废弃、由校验器强制 `level` 存在）。

## 5. 每档指标（便于评测 = 全部可自动算）

| 档 | 主指标 | 公式/依据 | 次指标 |
|---|---|---|---|
| L1 | 图恢复 | 对 `goldScm.edges` 的 recall / precision / **SHD** | adherence（LCS 对齐率） |
| L2 | 子图复用 P/R | 对 `sharedBackbone.edgeIds`：复用命中 / 复用总量 / 该复用的总量 | **过度迁移率**（复用了非 backbone 的边占比，越低越好） |
| L3 | 编辑 P/R + 迁移正确性 | 对 `goldEditPlan.edges`：改对步数 / 漏改 / 错改 | S-变量识别率（是否定位到差异边） |
| 全档 | **ITT 风险差 + 95% CI** | `scm − placebo`（复用 `scm_stats`） | 可识别比例（CMP 纪律）、可行动比例（CausalCompose 纪律） |

**为什么这样"便于评测"**：L1 用现成的图恢复；L2/L3 的 P/R 是对**白名单边/编辑脚本**的集合运算，无主观打分，真值由生成器预设，可种子复现。

## 6. 前沿论文 → 设计决策映射（每个都说"它改了什么决定"）

| 论文（链接） | 它改了什么决定 |
|---|---|
| [Pearl & Bareinboim, AAAI 2011, Transportability](https://doi.org/10.1609/aaai.v25i1.7861) | 难度必须由 **S-变量集 / 机制编辑距离**定义，而不是表面相似度；L3 的"改步骤"就是 transport（只迁 `S` 不相交的部分） |
| [When Does Memory Help Multi-Trajectory Inference for Tool-Use LLM Agents?](https://arxiv.org/abs/2605.28224) | 迁移应拆成**两条轴**（迁移范围 × 内容抽象度）；我们把 `level` 做成单轴、但加一个正交的 `abstraction` 标签，避免把"抽象难"和"迁移难"混为一谈 |
| [Beyond Retrieval: Query-Conditioned Reuse of Long-Horizon Agent Trajectories](https://arxiv.org/abs/2608.12847)（CC BY 4.0，已核实） | 复用必须**以适用前提为条件**；L2/L3 的 target 要带显式 applicability 条件，否则"挑子图"退化成语义检索 |
| [Causal Memory Policy (CMP)](https://arxiv.org/abs/2610.02070) | 检索级干预会让记忆效用**不可识别**（LoCoMo 67% / LongMemEval 54%）；臂必须固定 propensity 注入，并报告**可识别/不可识别比例** |
| [CoReMem](https://arxiv.org/abs/2611.17316) | L3 的复用效果要**前瞻配对**（同一继承状态下有无该轨迹段的下一任务结局），而不是回顾式 |
| [CausalCompose](https://arxiv.org/abs/2610.00012) | 因果图只在**可识别且可行动**时有用；每档要报告**不可识别 / 不可行动比例**，不能只报增益 |
| [AgentMemRec](https://arxiv.org/abs/2610.34673) | 把**检索质量**与**内容质量**分开（completeness 分解）；L2 的"共同点少"必须分开测"检索到没"与"内容真能用吗" |
| [Causal-LoCoMo / CMI](https://arxiv.org/abs/2605.17641) | 负控制要含**有用/无关/有害**三级记忆，不止机制错配；注入协议可复现 |
| [LongMemEval-V2](https://arxiv.org/abs/2605.12493) | 复用任务按**能力**打标（workflow↔L2、premise-awareness↔L3 的"哪个前提变了"） |
| [Transport-公式迁移（CUCB/CTS）](https://arxiv.org/abs/2502.20153) | L3 应能评**是否用了正确的迁移公式**（S-变量调整 + transport bounds），而非只看结局 |

> 标注：`2608.12847` 已于 2026-12-02 经 `web_fetch` 打开 arxiv.org/abs 页核实（标题/作者/摘要/CC BY 4.0 一致）。`2605.28224`、`2502.20153` 两篇是本轮 `web_search` 新引入的"迁移/轨迹复用"邻居，**尚未逐条 `web_fetch` 核实标题**（其余条目见 `BENCHMARK_CATALOG.md`，已核实）。下一轮可补齐核实。

## 7. 5 人研究生团队分工

| 角色 | 负责 | 交付物 |
|---|---|---|
| **① 负责人 / schema 主** | 拍板三档语义、`transferSpec` schema、防泄漏规则、校验器 | `validate_benchmark.py` + schema 文档 |
| **② 合成生成器** | 扩展 `synthetic_scm.py`：三档迁移阶梯（direct/select/adapt）+ S-变量 + 边级 goldEditPlan + 抽象度轴 + `__decoy` 负控制，种子化 | 生成器 + `data/*.jsonl` |
| **③ 真实数据适配** | ALFWorld / τ-bench / LongMemEval-V2 / Causal-LoCoMo → 本 schema 转换器（无真值，走设计诊断） | 转换器 + 字段映射表 |
| **④ 指标 / 统计** | SHD、子图/编辑 P/R、ITT 风险差 + CI、功效分析（样本量）、预注册 | 评测 harness + 预注册文档 |
| **⑤ 负控制 / 文献** | surface-mismatch / mechanism-mismatch / harmful 记忆负控制 + 消融矩阵，维护论文→决策映射 | 消融矩阵 + 文献对照表 |

**两周里程碑**：W1 ①②把 schema + 生成器定稿并用合成线跑通三档 P/R；W2 ③④接真实数据 + ⑤消融，产出预注册 + pilot 报告。

## 8. 预注册要点 + 诚实边界

- **预注册**：三档的判定阈值（L2 `fraction` 界、L3 编辑 P/R 主次指标）、`p_correct/p_mismatch` 预设、最小效应量（ARD 下限）、α、功效、臂序/种子/模型/工具集全部固定。
- **诚实边界**：
  - 合成线的"共享 backbone / 编辑脚本"是**预设真值**，不是经验结论；
  - 真实数据线（§7③）**无因果真值**，只能靠设计诊断（前缀一致、臂序平衡、安慰剂、ICC），不能报"迁移正确性"；
  - 三档难度是**迁移距离**的单轴近似，不等于"认知难度"；抽象度是正交轴，需单独打标，否则会混入难度。

## 9. 已拍板（2026-12-02）

1. **L2 的"共同点"**：采用**任意（非前缀）子图**——`sharedBackbone.edgeIds` 是源因果边的任意子集，不要求沿路径连续。生成器用"边替换"构造目标机制：保留共享边、把非共享边换成新边。
2. **抽象度轴**：**纳入 v1**。`record.abstraction ∈ {concrete, partial, abstract}` 作为与 `role`/`level`/`arm` 平行的第四条正交轴。
3. **L3 编辑金标准粒度**：**边级 rewire**。`goldEditPlan.edges[]` 记 `{edgeId, op:"rewire", originalSourceId, originalTargetId, newSourceId, newTargetId, reason:"s-variable"}`。
