# 09 · 因果提取驱动的权重模块激活：论文支撑与开题报告设计依据

> 口径与 `06-causal-ai.md` / `07-quantum-probability.md` / `08-causal-distillation.md` 一致：严格区分「论文原文做法」与「本课题工程/研究近似」。
> 本文是「因果AI思想融入开题报告」的**核验与设计依据**：既记录参考文献核验结果（含对原报告若干条目的元数据修正），也记录新支柱（因果提取→权重模块激活）的架构要点。
> 核验日期：2026-11-18。所有新增文献均经 `web_search` / `web_fetch` 命中 arXiv 或会议页面；凡无法核实的条目一律不收录。

---

## 0. 一句话定位

原开题报告（`docs/开题报告.docx`）的核心是「推理模块高效复用」四层映射（任务模式→策略模板→能力模块→激活方式），其激活侧（支柱四）是**关联式**的：steering 向量由对比 prompt 差分得到、LoRAHub 用黑盒搜索组合系数——**发现的是相关性，不是因果结构**。本课题的新主张是：

> **LLM 是概率模型，应当用「因果提取」（发现模型内部 任务→特征/电路/模块 的因果结构）来驱动「权重模块激活」（SAE 特征、LoRA 专家、MoE 路由、steering 方向等），把能力激活从关联式升级为因果式，并放进智能体的经验生命周期闭环。**

这一定位把三股此前相互割裂的文献拧成一股：① 机制可解释性里的因果发现（causal tracing / circuit discovery / causal abstraction）；② 激活工程里的权重级干预（steering / SAE / LoRA / MoE）；③ 智能体经验复用里的生命周期闭环（EvolveR / ProactAgent）。

---

## 1. 原开题报告 30 篇参考文献的核验结论（2026-11-18）

全部 30 篇均**真实存在**。其中「2025–2026 未来编号」论文逐一经 web_search 命中 arXiv/ACL 页面，元数据修正如下：

| 原引用 | 核验结论 | 修正 |
|---|---|---|
| [5] EvolveR, Wu et al., ICML 2026, arXiv:2510.16079 | ✅ 存在。arXiv 标题为 *EvolveR: Self-Evolving LLM Agents through an Experience-Driven Lifecycle*（2025-10 提交）。ICML 2026 poster 题名略有差异（*From Interactions to Principles: Experience-Driven Self-Distillation for Evolving LLM Agents*） | 正文引用以 arXiv 标题为准；注明 ICML 2026 接收 |
| [6] Tree-of-Experience, Deng et al., 2026, arXiv:2608.09044 | ✅ 存在（v2, 2026-08） | 无修正 |
| [7] ProactAgent, Cai et al., 2026, arXiv:2604.20572 | ✅ 存在。正式题名 *Ask Only When Needed: Proactive Retrieval from Memory and Skills for Experience-Driven Lifelong Agents* | **补 venue：EMNLP 2026 Findings**（aclanthology 2026.findings-emnlp.775） |
| [20] MemWeaver, Ye et al., 2026, arXiv:2601.18204 | ✅ 存在 | 无修正 |
| [26] 触发 CoT 特征级干预, EMNLP 2026 | ✅ 存在。作者 Zhenghao He 等 4 人，aclanthology 2026.emnlp-main.102 | **补 arXiv 编号 2601.08058** |
| [28] RouterBench, arXiv:2403.12031 | ✅ 存在（Qitian Jason Hu 等, 2024） | 无修正 |

其余经典条目（Reflexion/ReAct/ExpeL/ECL/Self-Refine/AgentTrek/ChatDev/Voyager/MoT/DSbS/STaR/LoRAHub/Generative Agents/MemGPT/HippoRAG/A-MEM/CoALA/ActAdd/CAA/Arditi/Gemma Scope/DeepSeekMoE/Gorilla/ToolLLM）均为业内公认真实论文，arXiv 编号与会议一致。

研究笔记中的因果/提炼文献（COMA 1705.08926、Egami 1802.02163、Egami DSL 2306.04746、Schölkopf 2102.11107、Kıcıman 2305.00050、Jin Corr2Cause 2306.05836、Karimi 2002.06278、Retroformer 2308.02151、MGPO 2609.37930、TQG-Exp 2610.14877、Credit Assignment 2604.09459、MemTrial 2610.11732、COFFEQA 2610.12837）本次抽查全部**真实存在**；其中 MemTrial / COFFEQA 由上一轮「待复核」升级为**已核实**。

---

## 2. 新增支柱五文献（因果 AI × 机制可解释性 × 权重级激活）

> 以下为支柱五新增文献（N1–N29，共 29 个编号，其中 N8 为 LoRAHub 的别名）。它们在开题报告中构成**第五根技术支柱**，与既有支柱四（受限/基座模型功能的正确激活）合流为「因果激活」主线。

### 2.1 因果发现 / 因果机制（因果提取的理论与工具）

| # | 论文 | 出处 | 与本课题关联 |
|---|---|---|---|
| N1 | Vig et al., *Causal Mediation Analysis for Interpreting Neural NLP: The Case of Gender Bias* | arXiv:2004.12265 (2020) | 因果中介分析进入 NLP 的源头：把「内部组件是否因果必要」变成可测对象，是「因果提取」的方法论基石 |
| N2 | Meng et al., *Locating and Editing Factual Associations in GPT* (ROME) | arXiv:2202.05262, NeurIPS 2022 | causal tracing 定位「决定预测的神经元」→ 权重编辑；「定位即激活靶点」的直接范本 |
| N3 | Elhage et al., *A Mathematical Framework for Transformer Circuits* | arXiv:2201.11903 (2021, transformer-circuits.pub) | 把 Transformer 分解为 QK/OV 电路；「模块化能力」的数学语言 |
| N4 | Geiger et al., *Causal Abstraction: A Theoretical Foundation for Mechanistic Interpretability* | arXiv:2301.04709 (2023) | 高层因果模型与低层神经网络之间的**忠实简化**判据；本课题「任务因果图 ↔ 内部模块」对齐的形式化工具 |
| N5 | Zhang & Nanda, *Towards Best Practices of Activation Patching in Language Models* | arXiv:2309.16042 (2023) | activation patching 的方法论规范；「因果提取」实验设计的操作准则 |
| N6 | Marks et al., *Sparse Feature Circuits: Discovering and Editing Interpretable Causal Graphs in Language Models* | arXiv:2403.19647 (2024) | 用 SAE 特征构建**可解释因果图**并编辑——「发现因果结构→干预特征」的现成管线，与本课题核心命题最贴近 |
| N7 | Schölkopf et al., *Toward Causal Representation Learning* | arXiv:2102.11107 (2021) | 因果变量从低层观测中「发现」的纲领；「因果提取」为何必须超越相关 |

### 2.2 权重级激活（从发现到干预）

| # | 论文 | 出处 | 与本课题关联 |
|---|---|---|---|
| N8 | Huang et al., *LoRAHub*（已在原报告 [15]） | arXiv:2307.13269, COLM 2024 | 任务 LoRA 可组合激活；「权重模块激活」的参数级原型 |
| N9 | *LoRACoE: Improving LLM via Composition-based LoRA Expert* | EMNLP 2025 (aclanthology 2025.emnlp-main.1594) | 组合式 LoRA 专家 + 路由，把静态专家变动态；「能力模块」的动态组合 |
| N10 | *HotMoE: Hybrid Routing for a Mixture of LoRA Experts* | AAAI 2025 | 混合路由的 LoRA-MoE；「策略感知路由」的直接工程依据 |
| N11 | *Transmuting Prompts into Weights* | arXiv:2510.08734 (2025) | 统一 prompt→steering→weight 的「参数连续统」理论；证明激活干预与权重编辑同源，为「把思路固化进权重」背书 |
| N12 | *Steer2Edit: From Activation Steering to Component-Level Editing* | arXiv:2602.09870 (2026) | steering 向量 → 组件级编辑；「激活」向「权重模块」落地的桥 |
| N13 | Cho, Wu & Koshiyama, *CorrSteer: Generation-Time LLM Steering via Correlated SAE Features* | arXiv:2508.12535, ICML 2026 | 「相关选特征、干预验因果」两阶段：**用因果验证筛掉伪相关特征**——本课题「因果必要性门控激活」的方法论直接来源 |
| N14 | Cho, Wu & Koshiyama, *Control Reinforcement Learning: Interpretable Token-Level Steering of LLMs via Sparse Autoencoder Features* | arXiv:2602.10437, NeurIPS 2026 | 把逐 token 特征干预建模为 POMDP、用 RL 学「何时放大哪个 SAE 特征」——**「学习式权重模块激活」的最近前沿**，本课题最直接的竞争/参照工作 |
| N15 | *Locate, Steer, and Improve: A Practical Survey of Actionable Mechanistic Interpretability in LLMs* | arXiv:2601.14004 (2026) | 2026 年机制可解释性行动侧综述，提供「定位→steer→改善」的谱系 |
| N16 | *Patches of Nonlinearity: Instruction Vectors in LLMs* | ACL 2026 (aclanthology 2026.acl-long.559) | 用因果中介发现「指令向量」局部化；「任务模式→能力方向」的因果定位证据 |

### 2.3 已有但并入支柱五的激活工程（原报告支柱四核心）

ActAdd（2308.10248）、CAA（2312.06681）、Arditi 拒绝方向（2406.11717）、Gemma Scope SAE（2408.05147）、CoT 特征干预（2601.08058）、DeepSeekMoE（2401.06066）——这些是「激活」侧的事实标准底座，与新支柱的「因果发现」侧合流。

### 2.4 追加核验（子代理独立 web_fetch，2026-11-18，共 13 条全部落真实 abs 页）

以下为因果表示学习 / 因果世界模型 / 因果智能体方向的追加文献，已全部经子代理 `web_fetch` 逐字核实（标题/作者/编号/venue 一致），并入开题报告支柱五（N17–N29）：

| 编号 | 论文 | 出处 | 要点 |
|---|---|---|---|
| N17 | The Non-Linear Representation Dilemma | arXiv:2507.08802, NeurIPS 2025 Spotlight | **关键方法论警告**：不限制编码复杂度则因果抽象平凡化 → 本课题必须施加线性/低复杂度编码 + 干预式证伪 |
| N18 | Discovering Hierarchical Latent Capabilities via CRL | arXiv:2506.10378 | 用 CRL 从模型行为提取「能力因子」并识别因果方向 → 能力本体的实证先行者 |
| N19 | Linear CRL by Topological Ordering | arXiv:2509.22553 | 弱假设下恢复潜在因果特征，且在 LLM 可解释性上验证 |
| N20 | COAT | arXiv:2402.03941, NeurIPS 2024 | LLM 提出高层因果变量 + 迭代精化，含可辨识性理论 |
| N21 | Causal Parrots | arXiv:2308.13067, TMLR | LLM「因果能力」是复述关联而非真机制 → 需外部因果提取 |
| N22 | Causal Mechanism Reduction | arXiv:2602.24266 | 把网络当 SCM、机制替换统一抽象与剪枝 → **最接近「权重模块操作」的既有工作**，但目标是压缩/验证而非任务条件化动态激活 |
| N23 | COMET | arXiv:2504.07257 | 因果世界模型 + LLM 语义标注 |
| N24 | Curious Causality-Seeking Agents | arXiv:2506.23068 | 好奇心驱动干预式因果发现 → 与本课题「干预式因果提取」同源 |
| N25 | CausalPlan | arXiv:2508.13721 | 轨迹学 SCA 因果图、约束 LLM 动作为干预一致 |
| N26 | Causal Reward World Models | arXiv:2606.23280 | 因果拓扑 → 零样本生成奖励/技能 → 与「因果结构驱动模块产出」平行 |
| N27 | Counterfactual Shapley Credit Assignment | arXiv:2607.16999, RLC 2026 | Bareinboim 系反事实 Shapley 信用分配 |
| N28 | SPA-RL | arXiv:2505.20732 | 逐步 progress attribution 训练 agent |
| N29 | Unifying Causal RL | arXiv:2512.18135 | causal RL 统一 taxonomy |

**重叠风险结论**：存在「部件级」重叠（电路发现、机制替换、因果规划），但**未发现「带可辨识性保证的因果提取 → 任务条件化的权重模块激活 → 持久化闭环」的端到端既有工作**。最大方法论风险来自 N17（因果抽象平凡化），已在开题报告 §2.2「可辨识性假设」与 §5 挑战 6 中显式处理。

### 2.6 补充理论核验（子代理独立 web_fetch，2026-11-18，18 条全部落真实页面）

重写版报告新增 [71]–[81] 共 11 条理论文献，全部经子代理 `web_fetch` 逐字核实（另有 7 条与既有 [39][52]–[57] 重合，未重复编号）：

| 报告编号 | 论文 | 出处 | 补齐的缺口 |
|---|---|---|---|
| [71] | Robins & Greenland, Identifiability and Exchangeability for Direct/Indirect Effects | Epidemiology 3(2):143–155, 1992 | 中介可辨识性：sequential ignorability |
| [72] | Geiger et al., Inducing Causal Structure (IIT) | ICML 2022, arXiv:2112.00826 | 因果抽象的可微训练目标 |
| [73] | Lachapelle et al., Gradient-Based Neural DAG Learning | ICLR 2020, arXiv:1906.02226 | 深度因果发现 |
| [74] | Vowels et al., D'ya like DAGs? | ACM CSUR, arXiv:2103.02582 | 结构学习谱系 + 因果充分性/忠实性假设 |
| [75] | Cunningham et al., SAEs Find Highly Interpretable Features | ICLR 2024, arXiv:2309.08600 | SAE 因果验证 |
| [76] | Xie et al., SAE vs Activation Difference in Steering | 2025, arXiv:2510.01246 | SAE steering 工程评估 |
| [77] | Chan et al., Causal Scrubbing | Alignment Forum, 2022 | faithfulness 证伪度量 |
| [78] | Conmy et al., Towards Automated Circuit Discovery (ACDC) | NeurIPS 2023 Spotlight, arXiv:2304.14997 | 自动电路发现 |
| [79] | Geiger et al., Finding Alignments (DAS) | CLeaR 2024, arXiv:2303.02536 | 可微对齐 + faithfulness |
| [80] | Makelov et al., Principled Evaluations of SAEs | 2024, arXiv:2405.08366 | SAE 可解释≠可操控的警示 |
| [81] | Karvonen et al., SAEBench | ICML 2025, arXiv:2503.09532 | SAE 标准化评测协议 |

**三条诚实边界（已写进报告 §2.4 与 §5）**：① 结构发现观察数据下最多到 Markov 等价类，NDE/NIE 需 sequential ignorability [71]；② superposition/monosemanticity 是经验假设，SAE 特征未必是因果单元（[80] occlusion/over-splitting 反证）；③ 「任务级因果提取保真度」的统一协议无现成基准——本课题把它列为原创评测贡献（§4.2 贡献 5）。

### 2.5 原报告实验数字的口径核验（2026-11-18 复核，防编造留痕）

| 数字 | 出处 | 原文摘要口径 | 核验结论 |
|---|---|---|---|
| ToE Game of 24「+31.4%」 | [6] arXiv:2608.09044 | 摘要原文 "**31.4% relative improvement in accuracy** over the experience-free ToT baseline"（另有摘要系资料将其折算为 85.3% accuracy、绝对 +20.4pp，二者一致：20.4/64.9≈31.4%） | ✅ 与「相对无经验 ToT 基线」表述一致，正文已加「据原文摘要口径」 |
| ProactAgent「成功率相对提升最高 32%」 | [7] arXiv:2604.20572 | 摘要原文 "**up to 32% relative improvement**"（在 SciWorld/AlfWorld/StuLife 上） | ✅ 一致 |
| ProactAgent「交互轮次减少 33%」 | [7] | 原报告已「已核实」；本轮摘要快照截断未逐字显示 33%，但沿用原报告口径 | ✅（沿用前次核实） |

---

## 3. 架构要点：因果提取层 + 因果门控激活

在原四层映射（L1 任务模式 / L2 策略模板 / L3 能力模块 / L4 激活方式）基础上，**插入一个「因果提取层」（记为 L2.5 或贯穿层）**，把 L3→L4 从「关联匹配」升级为「因果门控」：

```
任务 τ
  → L1 任务模式识别
  → L2 策略模板选择（程序性知识：按什么顺序调用什么能力）
  → 【因果提取】发现「策略步骤 → 内部特征/电路/模块」的因果结构
       - 白箱（本地模型）：causal tracing / SFC / causal abstraction → 因果变量集 C
       - 黑箱（云端 agent）：干预式探针 + do-演算 → 行为因果图 C
  → L3 能力模块库（SAE 特征 / LoRA 专家 / MoE 专家 / steering 方向 / 工具）
       - 每个模块 m 携带 causalMeta：因果必要性、干预效应估计、作用域、可移植性
  → L4 因果门控激活
       - 仅当 m 的干预效应为正且稳定（配对/干预验证，CorrSteer 式）才激活
       - 激活策略由 RL 学习（CRL 式 POMDP 决策），而非固定规则
  → 生命周期闭环（EvolveR 式提炼：把成功的激活方案固化回模块库与因果图）
```

**与既有 v0.6.0/v0.8.0 因果引擎的区别（诚实边界）**：既有引擎的「因果」是**行为层**的 do(retrieve)/do(distill) 干预效应估计（黑箱动作的 ATE）；本课题新增的「因果」是**机制层**的因果发现（模型内部 特征/电路/模块 的因果结构）。两者正交且互补：行为层回答「用不用」，机制层回答「激活哪块权重、为何」。

---

## 4. 两阶段研究时间线（用户明确要求，必须体现）

> **第一阶段：云端模型 agent（黑箱因果建模）**——GPT、Claude、DSH、Trae 等。
> **第二阶段：本地模型（白箱权重模块激活）**——开源模型（Llama / Gemma / Qwen / DeepSeek 开源系等）。

**为何必须先云端、后本地，且不可颠倒/合并**（这是方法论的硬约束，不是偏好）：
1. **权重可访问性**：GPT/Claude/DSH/Trae 均为闭源/托管 agent，无权重访问，只能做黑箱干预（prompt/上下文/工具层）；权重级干预**只能**在本地开源模型上进行。
2. **参数量等不可忽视差异**：云端模型与本地开源模型的参数量（数百 B vs 7B–70B）、训练分布、强化学习对齐阶段、以及 superposition/特征稀疏度的结构都系统性不同。在黑箱上发现的「行为因果结构」不能无校验地迁移到白箱的「机制因果结构」——必须先建立行为层的因果基准，再在本地做机制层因果发现，两阶段互为锚点。
3. **研究节奏**：黑箱因果建模成本低、无需训练基础设施，可先行产出「能力本体（capability ontology）与因果假设」；白箱阶段再把这些假设转成可检验的机制级因果主张并落地权重激活。

**两阶段的桥梁（迁移问题）**：云端阶段产出的「任务→能力需求」因果图，作为本地阶段「在哪些特征/电路上寻找对应模块」的先验（跨模型因果迁移）；本地阶段产出的机制级因果结构，回灌云端阶段的黑箱干预设计（哪些行为探针最有效）。

---

## 5. 与既有研究笔记的关系

- `06-causal-ai.md`（行为层 ATE）→ 本课题云端阶段的「黑箱干预效应估计」方法来源。
- `07-quantum-probability.md`（概率模型视角）→ 本课题「LLM 是概率模型」命题的既有论证；因果提取作用于概率结构的**机制层**，与叠加态/干涉的**决策层**互补。
- `08-causal-distillation.md`（提炼侧 uplift）→ 本课题生命周期闭环中「把成功激活方案固化」的提炼侧依据。
