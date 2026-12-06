# 10 · 因果记忆/因果轨迹复用文献（黑箱阶段调研）

> 定位：为《因果提取驱动的智能体能力模块激活》**黑箱阶段（云端 agent、行为层因果建模）**补齐 2025–2026 前沿文献，只收录**新增/更深/更新**于既有 docs 的条目。
> 口径：与 `02-template-algorithms.md` / `06-causal-ai.md` / `08-causal-distillation.md` 一致——严格区分 **「论文原文做法/客观实验结论」** 与 **「对我们设计的含义（本项目解读）」**；本项目解读不冒充论文结论。
> 核实：本文收录论文均于 2026-11-29 经 `web_fetch` 打开 arXiv abs 页逐字核实（标题/编号/日期/venue）；个别条目例外已在行内标注「待核实」。凡摘要未报告数值的，一律标注「论文摘要未报告具体数值」，不代编数字。
> 与既有文档的关系：`research-report-causal-trajectory-reuse.md` 已覆盖 ReasoningBank/CausalPlan/ActMem/CMI/ICML2026 忠实度/Beyond Retrieval/Continual-Learning-Memory 7 篇；`experiment-design.md` 附录已覆盖 Causal Agent Replay/CorrSteer/Sutter/causal abstraction/Sawarni/Xiao 等锚点；`06/08/09` 已覆盖 COMA/ProactAgent/Egami DSL/Kıcıman/Corr2Cause/MGPO/TQG-Exp/Credit-Assignment 综述等。本文**不重复**，只补新增与深化。

---

## 0. 调研结论速览

**最重要的 5 个实验数字（本批新文献）**：

| # | 数字 | 出处 | 对我们的含义 |
|---|---|---|---|
| 1 | GPT-5.2-high 在 6 节点纯观察设置下**任务精度 92% 但全边 F1 仅 0.471** | [CausaLab 2605.26029](https://arxiv.org/abs/2605.26029) | 任务成功 ≠ 因果机制恢复：SCM 图必须单独评测图保真度，不能只报成功率 |
| 2 | 依赖"只对已检索记忆做干预"的效用估计，在 LongMemEval/LoCoMo 上分别有 **54% / 67% 的必需记忆效用不可识别**；干预检索后区分度 AUC 0.54→0.66 | [Causal Memory Policy 2610.02070](https://arxiv.org/abs/2610.02070) | 效用识别需要**检索级干预臂**（随机注入位置/propensity），且"单查询效用"无法外推到未见查询——直接冲击我们的跨任务迁移主张 |
| 3 | 30 个 LLM agent 中最好者仅 **68.0% survival**（解析最优 78–85%），且仅 **5–7% 会话**获得因果推理 rubric 学分 | [CausalGame 2607.04293](https://arxiv.org/abs/2607.04293)（ICML 2026 Oral） | 在混杂/选择偏差/测量误差场景，纯 LLM 因果思维不可靠——因果边判定必须有统计/干预证据支撑 |
| 4 | MemCredit 在 ALFWorld 上 **86.57 SR@50**（500-token 历史预算）vs BM25 检索 **65.67%**；且反事实分析显示记忆效用稀疏、强状态依赖、与语义相关性弱相关 | [MemCredit 2611.15600](https://arxiv.org/abs/2611.15600) | "检索命中≠被采用≠有效"的直接证据；语义相关只用于召回，决策效用仲裁保留 |
| 5 | JointCore 在 6,912 个精确条件上 **100.0%** 恢复最小代价充分集，子集评估次数降 **62.9%**（30.00→11.13），活跃记忆节省 **87.8%** | [Beyond Marginal Influence 2610.23266](https://arxiv.org/abs/2610.23266) | 边际效用排序漏掉"冗余/联合必要"证据——需要交互项（Shapley 类）选择，与 Causal Agent Replay 的 Shapley 一致 |

其余关键数字：Causal Agent Replay 的 MC-Shapley 在合成 SCM 上恢复两步交互 (0.44, 0.45, ~0)、efficiency sum 0.909 vs 解析 0.91，LLM-judge 步级归因仅 ~14%（Who&When）；Trivium 在 CausalBench-Seq 上每 seed 误识别 7.8±2.9 个 episode（500 episodes × 20 seeds）而结局导向控制器全程误识别；CICL 删除最高效用单元使 F1 从 0.245 跌至 0.000；Causal Discovery Bench 把 **94.5%** 的失败归因于实验设计而非推断；CoReMem 27B actor 解决率 21.0%→25.7%、步数 −17%、token −11%。

---

## 1. 因果记忆选择 / 检索的因果效应（2026 新集群，与 CMI 直接同族）

> 背景：CMI（[2605.17641](https://arxiv.org/abs/2605.17641)）已是基线文档覆盖的直接竞争工作。其摘要核实的对比基线为：**vector、graph、reflection、summary、full-history、no-memory**，基准为 Causal-LoCoMo（含 useful/irrelevant/harmful 记忆）；摘要未报告具体数值（需看全文表格）。本节 7 篇均为引用 CMI 的 2026 后续工作（Semantic Scholar 引用记录核实）。

### 1.1 Causal Memory Policy（CMP）

- **标题/状态**：[Causal Memory Policy: Making Memory Utility Identifiable by Intervening on Retrieval](https://arxiv.org/abs/2610.02070)，arXiv 2610.02070，提交 2026-10-01（v3 2026-10-08），**预印本，未见接收信息**。Behnam & Wang。
- **一句话方法**：指出 store-level 干预（写/删记忆）对从未被检索的记忆产生相同结局，效用不可识别——即**检索级 positivity 违反**；CMP 保留固定数量上下文槽位、按已知 propensity 采样记忆注入，用自归一化逆倾向加权（SNIPW，平衡分配设计）在**检索层**做干预估计。
- **客观实验结论**：
  - 仅靠 store-level 干预：LongMemEval 上 **54%**、LoCoMo 上 **67%** 的必需记忆效用不可识别，且该失败在部署中的记忆系统里复现；
  - CMP 把必需/非必需记忆的区分度从 **AUC 0.54 提到 0.66**；
  - **关键反发现**：单查询效用在其被估计的查询上达 0.78 AUC，但**没有任何可供保留策略使用的聚合能预测该记忆在未见查询上的价值**——已识别效用不足以支撑保留决策。
  - 理论：证明记忆效用经检索的因果分解、估计量无偏性与精确方差、不可逆操作下的最优决策规则（摘要口径）。
- **改变了我们哪个决定**：① 我们的 `Z=随机注入记忆` 已是检索级干预，但 CMP 说明**仅注入"已检索候选"的臂不足**——必须保留按固定 propensity 采样的槽位，否则大量记忆效用不可识别（54–67%）；② "单查询效用不可外推"直接威胁我们"跨任务可迁移"主张——需要把**跨查询泛化**做成被检验的假设，而不是默认成立；③ 保守收缩（06 笔记 §1.5）与 CMP 的"识别失败→不可用"同方向。
- **局限**：AUC 0.66 仍不高；保留决策（retention）未被解决（论文自述）；平衡分配的槽位占用成本；未报告真实任务成功率提升。

### 1.2 MemCredit

- **标题/状态**：[MemCredit: From Relevance to Utility for Decision-Time Memory in Long-Horizon Web Agents](https://arxiv.org/abs/2611.15600)，arXiv 2611.15600，提交 2026-11-11，**预印本**。Guo et al.
- **一句话方法**：用**受控反事实干预**估计每条记忆"状态-参考上下文-策略条件"下的边际贡献（credit），再蒸馏成轻量效用估计器；推理时语义相关只做高召回候选生成，效用仲裁 token 预算内的保留，不改 agent 策略。
- **客观实验结论**：
  - ALFWorld：**86.57 SR@50**（500-token 历史记忆预算）vs BM25 检索 **65.67%**；
  - WebShop 同样评测（摘要未给具体数）；
  - 反事实分析：**记忆效用稀疏、强状态依赖、与语义相关性弱相关**。
- **改变了我们哪个决定**：这是我们研究报告中"检索命中≠被采用≠有效"和"相关性≠因果效用"区分（§2）的直接实证背书；语义检索（BM25 类）从主选择器降级为候选召回器——对应我们 B/D 臂（语义/轨迹基线）应作为对照而非主机制。也支持 08 笔记的"增量贡献"（apparent − inherited）口径。
- **局限**：credit 蒸馏的泛化（credit 估计器在未见状态上的准确率）未在摘要给出；只在两个模拟环境；反事实干预成本未量化。

### 1.3 Beyond Marginal Influence（JointCore）

- **标题/状态**：[Beyond Marginal Influence: Interaction-Aware Memory Selection for LLM Agents](https://arxiv.org/abs/2610.23266)，arXiv 2610.23266，提交 2026-10-16，**预印本**。Subrahmanyam & Choudhary。
- **一句话方法**：边际影响排序无法识别**冗余或联合必要**的证据；提出 JointCoreBench（9 交互族 × 6 工作流域、精确充分集 oracle）与 JointCore（成本序的组删除基线，先测块再测单条）。
- **客观实验结论**：
  - 6,912 个精确条件：成本序 JointCore **100.0%** 恢复最小代价充分集；子集评估 30.00→11.13（**−62.9%**）；**87.8%** 活跃记忆节省；
  - 4 个模型家族（12B–70B，每模型 432 任务）：平均 **10.28 vs 16.00** 次模型查询；最小代价恢复 **50.6% vs 43.1%**（vs 成本感知单条删除）；
  - 物理删除/UNKNOWN 掩码/PENDING 哨兵/反事实值等接口变化暴露接口依赖行为；作者声明"**未建立可部署的记忆压缩**"。
- **改变了我们哪个决定**：我们的记忆选择是逐条排序（相关度+效用乘数），JointCore 证明**联合必要证据会被逐条排序漏掉**——最小复用单元是"局部机制子图"（research-report §4.4）恰好对应充分集语义，但我们缺一个交互项估计（Shapley/组删除）。与 Causal Agent Replay 的 Shapley（见 §5.1）合流。
- **局限**：确定性主接口下的结论；成本序贪心非最优性未证；对自然任务（无 oracle）的推广未知；作者明确不声称可部署。

### 1.4 Decision-Aware Memory Cards（CICL）

- **标题/状态**：[Decision-Aware Memory Cards: Counterfactual-Inspired Context Selection and Compression for Tool-Using LLM Agents](https://arxiv.org/abs/2606.08151)，arXiv 2606.08151，提交 2026-06-06（v4 2026-09-21），**ICONIP 2026（Springer CCIS）接收**。Guan et al.
- **一句话方法**：按"对 agent 下一动作的预期影响"而非语义相似度对文件/测试/轨迹/规则/记忆排序（decision-aware），压缩为类型化 memory cards；同一 schema 可用托管 LLM judge、本地代理或轻量 ranker 实例化。
- **客观实验结论**：
  - 50 个 SWE-bench Verified 文件定位实例：Qwen3.6-Plus 重排 BM25 top-50 使 **hit@1 0.58→0.78、MRR@10 0.634→0.790**，2,500 次判断全部可解析；
  - 受控诊断：**删除最高效用语义单元使 F1 从 0.245 跌至 0.000**（内容忠实度消融的直接证据：内容驱动行为）；
  - selected-then-compressed 模式每查询省 **44.93 token** 且保留所选证据。
- **改变了我们哪个决定**：① "删除最高效用单元→行为骤变"正是我们 H3（内容忠实度）的最小操作范式，可纳入 E1.3/E4.1 协议；② 支持"决策效用"作为记忆排序主信号；③ 其可审计 schema 与我们的 provenance 记录思路一致。
- **局限**：只有 50 实例的小样本文件定位；retrieval 指标与任务成功率间的关系未在摘要给全；记忆卡压缩对下游动作质量的影响需全文。

### 1.5 CoReMem

- **标题/状态**：[CoReMem: Cost-Internalizing Memory for Successive Coding Tasks with Prospective Valuation](https://arxiv.org/abs/2611.17316)，arXiv 2611.17316，提交 2026-11-12，**预印本**（Yale/Rex Ying 组）。
- **一句话方法**：成本内化记忆——写/读记忆的代价纳入决策；**前瞻分段估值**比较"同一继承仓库状态下、有无某轨迹段"的下一任务结局；actor 适应用 rollout 组内有无记忆估计 on-policy 记忆价值；provenance 门控价值信用只把附加值赋给用到记忆锚点的步。
- **客观实验结论**：ChainSWE 上 27B actor **解决率 21.0%→25.7%**，**步数 −17%**、**缓存感知 token −11%**（含记忆模块调用），相对无记忆的未训练 actor。
- **改变了我们哪个决定**：① "前瞻配对估值（同状态有/无段）"是我们 E4.1 沉淀价值的 gold 证据格式；② 成本内化（步数/token 作为结局分量）对应我们主指标里的成本次指标；③ provenance 门控信用 = "只把贡献记给真正用到记忆的步"，是 08 笔记"继承效用"口径的步级版本。
- **局限**：单环境 ChainSWE、单模型家族 27B；+4.7pp 的置信区间未在摘要给出；"成本内化"与质量的权衡只报了点估计。

### 1.6 What to Admit and How to Present

- **标题/状态**：[What to Admit and How to Present: Governing Persistent Memory in LLM Agents](https://arxiv.org/abs/2610.11188)，arXiv 2610.11188，提交 2026-10-08，**AAMAS 2027 在审**。Liu & Ding。
- **一句话方法**：把记忆治理拆成**准入（admission，什么进上下文）**与**呈现（presentation，怎么表达）**两个决策；FC 整条因子编译准入、PS 按类型单元分解准入，裁定属性经确定性策略转成准入判定，全程无训练。
- **客观实验结论**：
  - 相对逐字注入，FC/PS 使外部基准合并 judge 评估失败率降 **6.7 / 8.8 pp**（p=2.7e-7 / 4.1e-12；4 骨干开发套件 + 外部基准 4 任务 × 300 样本）；开发集跨域泄漏最高降 **29.5 pp**；
  - 固定呈现、收紧准入再降跨域失败 **17.5 pp**（p=1.6e-4）；**呈现方式的任何两两比较都不经多重比较校正**；
  - 匹配预算下 PS 优于随机与相关性选择（Holm 校正后）；query 条件门控基线无显著变化；
  - **两项设计都增加个性化失败；PS 未达预注册的改进与个性化保持指标**——"保留有益记忆使用"仍未解决。
- **改变了我们哪个决定**：① 我们的 J0（SCM 假设准入）/J1（适用性准入）与 J2（反馈）可映射为"准入 vs 呈现"两阶段，且**呈现环节收益为零的负证据**说明要押注准入质量而非注入措辞；② "收紧准入进一步降泄漏但增加个性化失败"是我们风险登记册里"适用性门控过严→负迁移/拒绝服务"的先例数字；③ 预注册 + 未达标如实报告，是我们 H1/H2 口径的示范。
- **局限**：judge 评估失败率是代理指标；个性化失败上升；PS 预注册目标未达成（作者如实报告）。

### 1.7 Jacobian-Causal Memory Control（JCMC）

- **标题/状态**：[Jacobian-Causal Memory Control for Persistent Memory in Language Model Systems](https://arxiv.org/abs/2611.08779)，arXiv 2611.08779，提交 2026-11-05，**预印本（理论）**。Danig。
- **一句话方法**：每个获准的记忆干预用共享行为测量空间里的"预测影响签名"表示，按目标效应与副作用预算选择干预，预测-观测比对后保留或回滚；给出局部二次逼近界、可达效应刻画、签名误差下的选择遗憾界、同时记忆的非加性交互界。
- **客观实验结论**：**论文自述"没有报告任何基准测量"**——4 条条件定理 + 配对反事实估计量与评测协议（对照 relevance/graph/policy-filtered 检索基线）；中心主张在简单基线于等预算下追平效应定向、副作用控制与回滚效用时即被窄化/证伪。
- **改变了我们哪个决定**：作为**"有理论无实验"的反面教材**纳入引用纪律：我们的记忆注入必须报告实测效应与 CI，纯理论（含定理）不构成"有效"证据；其"预测-观测比对后回滚"与我们的因果日志/回滚审计一致。
- **局限**：无实验数字；单作者预印本；假设（平滑性、有界估计误差）未经验证。

---

## 2. 因果图/SCM 从轨迹学习与因果世界模型

### 2.1 Trivium

- **标题/状态**：[Trivium: Temporal Regret as a First-Class Objective for Causal-Memory Controllers](https://arxiv.org/abs/2606.04421)，arXiv 2606.04421，提交 2026-06-03（v3 2026-08-04），**预印本**（单作者，Edward Y. Chang）。
- **一句话方法**：把"错误的因果模型被容忍多久"（temporal regret）与"模型后验误差"（epistemic regret）作为**诊断量**与结局 regret 并列；显式探针、持久因果日志、可探测性假设下证明：结局导向学习无法区分因果与伪相关结构，而预算化探针可在 O(log E)（变更点场景 O(K log E)）内延迟识别。
- **客观实验结论**：
  - CausalBench-Seq 硬结构读出：每 seed **7.8±2.9 个误识别 episode**（500 episodes × 20 seeds），稳态误差为 0；**结局导向控制器全程误识别**；
  - 审计消融：恢复来自**持续后验更新**，而非探测器重开或局部修复；局部修复反而降低已提交图的派发暴露；
  - v2/v3 自纠：**撤回**了基于截断软分数的 O(log E) 对数包络结论（保留识别延迟的对数结论），并把 "regret" 术语澄清为诊断量而非在线学习 regret。
- **改变了我们哪个决定**：① 直接支持我们"结局反馈不能替代干预证据"的核心纪律——**结局 regret 归零后因果模型仍可能错**（观察等价混杂）；② 我们的"因果日志 + 预算化 do() 探针"与 Trivium 的探针预算设计同构；③ 变更点检测 → 我们的"因果结构版本化与失效检测"（E4.4）需要显式的变更点机制，且报告误识别 episode 数而非只报成功率；④ v2 撤回结论是"版本化证据"纪律的案例。
- **局限**：单作者预印本；合成基准；对数结论在 v3 被撤回/窄化；真实 LLM 流只提供 pilot 外部证据。

### 2.2 CauProphet

- **标题/状态**：[CauProphet: Teaching Agents to Develop Causal Cognition like Humans](https://arxiv.org/abs/2610.32477)，arXiv 2610.32477，提交 2026-10-23（v3 2026-11-12），**预印本**。Wu & Lu（OpenCausaLab）。引用 CausalPlan（Semantic Scholar 记录）。
- **一句话方法**：agent 把因果知识持久化进 Causal Cognition，每任务结合当前证据构造 **Causal Belief**（因果因子 + 可能行动效应）用于决策，新观测持续更新信念与认知——因果知识跨任务持久、不依赖回忆具体事件。
- **客观实验结论**：
  - 金融研究：相对基线 agent **平均 rank correlation 提升 25.4%**（用先前发现改进下游分析，且优于所有基线）；
  - 动态真实环境：预测准确率 **21.3%→28.6%**；
  - 科学/日常任务上验证了可靠因果分析与行动选择（摘要未给该部分具体数）。
- **改变了我们哪个决定**：这是"从轨迹提炼因果知识→新任务决策复用"与我们 SCM 记忆库**同构度最高**的新工作（2026-10），必须加入重叠声明：其 Causal Belief 是行动效应信念，我们仍需用"边级干预证据分级 + 人类审核 + 随机注入效应"与之区分；其 25.4%/21.3→28.6 是可引用的"因果认知迁移"正例。
- **局限**：金融领域的 rank correlation 提升不代表任务成功率；Causal Cognition 更新机制与干预证据的关系需全文核对（摘要未说明边证据分级）；无接收信息。

### 2.3 When Do Causal World Models Help Modular LLM Agents（CausalCompose）

- **标题/状态**：[When Do Causal World Models Help Modular LLM Agents](https://arxiv.org/abs/2610.00012)，arXiv 2610.00012，提交 2026-07-12（v2 2026-10-29），**在审（Under Review）**。Song & Cai。引用 CausalPlan。
- **一句话方法**：发现纯观察世界模型在模块化 agent 系统里有**不可约的干预时刻误差**（即使能精确建模观察轨迹）；提出 CausalCompose，给模块化 LLM agent 装因果结构做干预感知预测与规划；理论证明因果组合在证据充足、局部误差受控时能克服该干预缺口。
- **客观实验结论**：多个模块化 agent 环境验证"引入因果结构一致提升干预敏感推理与规划，结构化工具系统增益最明显"；**论文摘要未报告具体数值**。
- **改变了我们哪个决定**：标题即结论——**因果图只在"依赖可识别且对规划可行动"时才有帮助**。我们必须在报告增益的同时报告"识别失败/不可行动"的比例（对应 CMP 的 54–67% 识别失败），否则无法定位因果图起效的条件。
- **局限**：摘要无数值；"在审"未接收；环境为模块化合成系统，未覆盖真实工具任务。

### 2.4 SOM（Structured Opponent Modeling）

- **标题/状态**：[SOM: Structured Opponent Modeling for LLM-based Agents via Structural Causal Model](https://arxiv.org/abs/2605.07301)，arXiv 2605.07301，提交 2026-05-08，**AAMAS 2026 接收（pp. 202–210）**。Cao et al.
- **一句话方法**：两阶段对手建模——SCM 显式表示"对手观察→动作"的有向依赖（构造阶段），LLM 沿 SCM 路径结构化推理（预测阶段），把对手建模与预测解耦。
- **客观实验结论**：多智能体基准上一致优于 SOTA LLM 推理基线；**论文摘要未报告具体数值**。
- **改变了我们哪个决定**：支持"图结构显式化优于隐式上下文推理"的设计取向；但**其 SCM 的边证据与可辨识性在摘要中未声明**——恰是我们研究报告中"不同论文对 causal graph 的使用不必然意味着识别了 SCM"（§2.1 末段）的又一实例：引用它时不能宣称其边已被干预验证。
- **局限**：摘要无数值、无边证据等级说明；对手建模场景与工具任务记忆复用不同域。

### 2.5 When History Fails to Become Experience

- **标题/状态**：[When History Fails to Become Experience: Action Calibration in Language Agents](https://arxiv.org/abs/2610.02769)，arXiv 2610.02769，提交 2026-10-02，**预印本**。Liu et al.
- **一句话方法**：检验 agent 是否真正把"行动—结果"联系起来：打乱历史中的动作序列、破坏动作-观察对应，看成功率变化；随后显式把每次观察标注为前一动作的结果（Causal/Reference 标注），并训练校准器选择性记录经验。
- **客观实验结论**：
  - 历史整体提升任务完成率，但**打乱过去动作后收益大多保留**；破坏动作-观察对应只造成**温和**的成功率下降（具体数值需全文，摘要未给）；
  - 假设成立：agent 决策时**并不可靠地把过去行动与其结果连接**；
  - 显式因果标注提升成功率、减少下一步动作重复（无新环境信息）；学习校准器在此基础上再提升（摘要未给具体数）。
- **改变了我们哪个决定**：这是"轨迹历史≠经验"的干预级证据——**顺序与关联都不自动构成行动-结果因果**。直接支持我们 Episode schema 中"动作→状态转移"字段的显式化，以及 research-report §4.1"仅日志可得的关系只能标 temporal/observational"的纪律；也提示 C/D 臂（原始轨迹/序列记忆）可能因 agent 无法自连因果而高估。
- **局限**：摘要无具体数值（需全文）；5 actor × 4 环境的规模；标注方式（Causal+Reference）的具体语义需全文核对。

### 2.6 CausalPlan 的后续引用（快照）

- [CausalPlan 2508.13721](https://arxiv.org/abs/2508.13721)（2025-08-19，预印本）已由研究报告覆盖；本文补细节：SCA 图从轨迹学"前序动作+当前环境状态→未来决策"；对 LLM 提议打因果分并重加权/回退；Overcooked-AI 5 个多智能体任务 × 4 模型（Gemma-7B / Llama-8B / Qwen-14B / Llama-70B），含 RL 基线；摘要未给具体成功率数字。
- Semantic Scholar 引用记录（2026-11-29 快照）中与因果记忆/世界模型相关的后续：CauProphet（§2.2）、CausalCompose（§2.3）、[VagueBench 2611.03765](https://arxiv.org/abs/2611.03765)（§4.8）、NestRL 2602.17737、LLMs for Human Mobility 2603.12420、Unlocking the Power of Multi-Agent LLM（ICLR，2511.02303）。**除 CauProphet/CausalCompose/VagueBench 外未逐篇打开 abs 页，编号以 Semantic Scholar 为准，标注待核实。**

---

## 3. LLM 因果发现评测与因果图抽取（只取与"自动抽因果图"相关的部分）

### 3.1 CausaLab

- **标题/状态**：[CausaLab: A Scalable Environment for Interactive Causal Discovery Toward AI Scientists](https://arxiv.org/abs/2605.26029)，arXiv 2605.26029，提交 2026-05-25（v2 2026-05-28），**预印本**。Yang et al.（含 Chenhao Tan、Hao Peng）。
- **一句话方法**：合成实验室环境评估 LLM agent 的**交互式因果发现**：隐数据生成过程是随机采样的 SCM，agent 获得先验测量记录、可干预"操纵晶体"、预测同机制留出"反应器晶体"的频率；要求恢复图与结构方程。
- **客观实验结论**：
  - **预测与机制恢复之间存在持久缺口**：纯观察 6 节点设置，GPT-5.2-high **任务精度 92%，全边 F1 仅 0.471**；
  - 混合观察-干预策略提升结构保真度；**纯干预即使对强模型也很难**；
  - 过早停止是主要弱点；**一致性核验可缓解**。
- **改变了我们哪个决定**：① "任务成功 ≠ 因果机制恢复"是本批文献中对我们最硬的设计约束——候选 SCM 必须用**图指标（F1/SHD）+ 结构方程**独立验收（对应 E2.1 合成真值核验），成功轨迹不能给边升级；② "纯干预也难"→我们的 do() 探针必须配**混合观察-干预**与一致性核验；③ 该环境可作为我们黑箱阶段"抽图器"的外部评测台。
- **局限**：合成实验室、低变量数（6 节点）；单模型家族的强模型代表；与真实工具任务 SCM 的差距未量化。

### 3.2 CausalGame

- **标题/状态**：[CausalGame: Benchmarking Causal Thinking of LLM Agents in Games](https://arxiv.org/abs/2607.04293)，arXiv 2607.04293，提交 2026-07-05，**ICML 2026 Oral（短版）**。Chen, Chen, Liu, … Torr, Han, Kun Zhang。
- **一句话方法**：交互游戏评测 LLM agent 的因果思维——agent 自主设计实验协议、收集观测、给出结论与解释报告；14 个场景注入选择偏差、测量误差与隐藏混杂。
- **客观实验结论**：
  - 30 个 LLM agent 中**无一可靠**：最好者仅 **68.0% survival**，解析最优为 78–85%；仅 **5–7% 会话**在因果推理 rubric 上获得学分。
- **改变了我们哪个决定**：与 Kıcıman（2305.00050，"LLMs ignore the actual data"）互补的 2026 版证据：**在有混杂的交互式科学发现场景，LLM 因果思维不可靠**。我们的抽图管道中 LLM 只能是候选提出者，因果边判定与效应估计必须交给干预证据与统计（06 笔记 §2.6/2.7 的纪律在此被 2026 数据再次确认）。
- **局限**：游戏环境与工具任务的生态效度；rubric 学分制的主观成分；"68.0% survival"与任务成功率的关系需全文。

### 3.3 Causal Discovery Bench

- **标题/状态**：[Causal Discovery Bench: Can LLMs Autonomously Conduct Effective Experiments?](https://arxiv.org/abs/2611.09934)，arXiv 2611.09934，提交 2026-10-13，**预印本**。Liu et al.
- **一句话方法**：可验证沙箱（可配置 SEM + 资源约束、无领域语义线索）评测 LLM agent 的**序贯实验设计与因果发现**：3,802 episodes、13 模型、5 厂商、40 指标 × 7 族。
- **客观实验结论**：
  - 四层难度层级（单实验设计 / 序贯探索 / 资源感知 / 自主解决冲突证据）；
  - **94.5% 的失败归因于实验设计而非推断**（轨迹分析 + 消融巩固）；
  - 放松资源约束不能可靠修复序贯发现失败；**基础统计工具显著提升性能，高级工具在缺底层能力时增益有限**。
- **改变了我们哪个决定**：把"实验设计是瓶颈"量化了——我们的干预探针设计（哪些 do() 臂、样本量、何时停）才是黑箱因果提取的主战场，而不是让 LLM 判断因果。对应 research-report §4.3 的 do(action)/do(injection) 设计规范：干预协议本身必须预注册、可审计。
- **局限**：合成 A/B 沙箱；"40 指标 7 族"的聚合数字只报了一个；与真实 agent 日志的分布差距。

### 3.4 CauTion

- **标题/状态**：[CauTion: Knowing When to Trust LLMs for Ensemble Causal Discovery](https://arxiv.org/abs/2606.03602)，arXiv 2606.03602，提交 2026-06-02（v2 2026-10-16），**预印本**。Peng, Wu, Chen, … Qiao, Lu（OpenCausaLab）。
- **一句话方法**：把 LLM 领域知识经**共识过滤 + 无标注信任校准**集成进统计因果发现算法集成：算法共识投票解决一致边、信任校准仲裁只在算法证据不可靠的边上启用 LLM、环修复保证 DAG。
- **客观实验结论**：
  - 共识投票解决算法一致边中 **96%** 的边，过滤后共识边**近完美准确**；
  - 6 个数据集上一致优于纯数据与 LLM 增强基线，**图越大增益越大**，对 LLM 错误鲁棒。
- **改变了我们哪个决定**：这是我们"LLM 提边 + 人类审核 + 干预证据"三层的**自动化版本参考**：LLM 仲裁只应作用于"统计/干预证据不可靠的边"，且需要无标注的信任校准而非盲信。也支持"专家认可不能替代干预证据"——LLM/专家知识是共识补位，不是证据升级。
- **局限**：观测数据因果发现（等效类内不可区分问题仍在）；6 数据集规模；与 agent 轨迹（带干预机会）的差别未展开。

### 3.5 MAC / ADAM（快速条目）

| 论文 | 状态 | 客观结论（摘要口径） | 对我们的含义 |
|---|---|---|---|
| [MAC: Multi-Agent Causal Discovery Using Large Language Models](https://arxiv.org/abs/2407.15073)（2407.15073，v4 2026-05-26） | 预印本（未标接收） | 多智能体 Affirmative-Negative-Judge 辩论 + 自主选择 SCD 算法；5 数据集、F1/SHD/NHD 三指标，在 5 统计 + 4 LLM 基线中综合最优，Gemini-2.0-Flash 下 15 个评测点中 10 个第一、Earthquake 图完美重建；跨 3 个骨干 LLM 鲁棒 | 多智能体辩论+统计算法兜底是 LLM 抽图的可选架构；但"完美重建"限于经典小图，不能外推到 agent 日志 |
| [ADAM: An Embodied Causal Agent in Open-World Environments](https://arxiv.org/abs/2410.22194)（2410.22194，2024） | 预印本（未标接收） | Minecraft 中把学到的知识组织进因果图；**具身 agent 驱动的干预提升因果发现的精度与效率**，优于无干预方法（摘要未给具体数） | 干预式因果发现在开放世界的先例；"用干预换图精度"与我们的 do() 探针同源 |

### 3.6 三篇综述（定位用，不落地）

| 综述 | 状态 | 与本课题相关的核心内容 |
|---|---|---|
| [Large Language Models for Causal Discovery: Current Landscape and Future Directions](https://arxiv.org/abs/2402.11068)（2402.11068，v2 2025-02-15） | 预印本 | 三维分类：从文本直接抽因果、LLM 知识融入统计方法、结构精化；明确指出 LLM 是"不完美的专家系统"；整理了 LLM 因果发现的评测框架与基准 |
| [Causal MAS: A Survey of Large Language Model Architectures for Discovery and Effect Estimation](https://arxiv.org/abs/2509.00987)（2509.00987，2025-08-31） | 预印本 | 因果多智能体 LLM 架构谱系：流水线、辩论、仿真环境、迭代精化；覆盖因果推理/发现/效应估计的评测与基准；点名幻觉与伪相关问题 |
| [Contextual Causality with Large Language Models: A Survey](https://arxiv.org/abs/2609.22409)（2609.22409，2026-09-18） | **EMNLP 2026 接收** | 上下文因果的三分类（语义/干预/反事实因果）及其所需模型能力与任务；指出基准与真实需求之间的差距 |

---

## 4. 相关但非因果的对照与经验回放（强基线来源）

### 4.1 Agent Memory as Recommendation（AgentMemRec）

- **标题/状态**：[Agent Memory as Recommendation: Recommender-System Design for Long-Term Memory of LLM Agents](https://arxiv.org/abs/2610.34673)，arXiv 2610.34673，提交 2026-10-26，**预印本**。Zhang & Sun。
- **一句话方法**：把 agent 记忆形式化为**预算化 slate 推荐**（请求=用户、记忆=物品、上下文窗=slate），候选生成/排序学习/slate 构造全无 LLM 调用；把准确率分解为各阶段"完整性"。
- **客观实验结论**：
  - LongMemEval 多会话问题：超 A-Mem、HippoRAG 2、DynamicRAG、T-Mem 等记忆/上下文选择方法 **10–31 个百分点**；
  - 与每查询 64 次调用的 LLM reranker 打平，**服务成本低 3.2 倍**；LoCoMo 上写时零 LLM 调用超 Mem0 与 Zep；
  - 增益归因：slate 更常包含全部证据（完整性）。
- **改变了我们哪个决定**：① 我们的语义/图基线（B/C/D 臂）应当把"推荐级联 + 完整性"作为**非因果强基线**之一——如果 SCM 臂打不过一个零 LLM 调用的 slate 推荐器，因果复杂度就不值；② 其"完整性分解"是把检索器质量与记忆内容质量分开的证据，与我们的"检索命中≠被采用"三区分同构。
- **局限**：准确率非任务成功率；无因果效应估计；多会话 QA 场景与工具任务不同。

### 4.2 When Does Selection Replace Extraction?

- **标题/状态**：[When Does Selection Replace Extraction? A Pre-Registered Test of Agent Memory with a Typed Decision Model](https://arxiv.org/abs/2609.34227)，arXiv 2609.34227，提交 2026-09-28，**预印本（预注册，Zenodo 计划 DOI）**。Sharma & Lall。
- **一句话方法**：预注册检验"对话记忆需要 LLM 抽取的事实，还是选对原始轮次就够"；Jev（类型化决策模型）单次调用选原始轮次，对比 LLM 抽取记忆，在 LoCoMo/LongMemEval 留出集上做非劣检验。
- **客观实验结论**：
  - 紧预算下 LoCoMo：原始轮次选择**非劣于** LLM 抽取记忆（单侧 95% 界 **−3.0 点**，对 −5 点边际）；盲评人工评分收窄边际但不改结论；
  - 原始轮次**写入成本低 3,061 倍**；换第二个答案模型结论保持；
  - **rerank 增益随预算增大而衰减**：3/30 保留时 LoCoMo +17.4、LongMemEval +9.1；宽预算下只剩 +1.5 / +1.1，且抽取系统更准——解释了既有文献结论为何互相矛盾；
  - 匹配上下文下 Jev 与 LLM reranker 选择准确率非劣（界 −2.0）、延迟 1/3，且优于多次调用的图遍历；rerank 降低正确弃答率。
- **改变了我们哪个决定**：**最强的"抽取未必优于选择"证据，且是预注册的**。我们的 SCM 抽取必须相对"原始片段选择 + 预算匹配"证明增量，并把**预算×增益异质性**（17.4→1.5）作为必报维度——直接修正我们 E1.4/E4.1 的对照设计（增加"轻量选择器"臂）；其非劣检验 + 预注册也是我们 H1 的统计范式示范。
- **局限**：对话记忆（LoCoMo/LongMemEval），非工具任务；非劣边际 −5 点是否对应我们的效应阈值需换算；单查询场景为主。

### 4.3 Contextual Experience Replay（CER）

- **标题/状态**：[Contextual Experience Replay for Self-Improvement of Language Agents](https://arxiv.org/abs/2506.06698)，arXiv 2506.06698，提交 2025-06-07，**ACL 2025 接收**。Liu, Si, Narasimhan, Yao。
- **一句话方法**：免训练地把过去经验累积/合成为动态记忆缓冲（环境动力学 + 常见决策模式），新任务时检索注入上下文窗口实现自改进。
- **客观实验结论**：VisualWebArena **31.9%**；WebArena 平均成功率 **36.7%**，相对 GPT-4o agent 基线**相对提升 51.0%**。
- **改变了我们哪个决定**：环境动力学 + 决策模式的分离存储与我们的"机制 vs 策略"区分一致；其 +51% 相对提升是**关联式经验回放**的效应量基准——我们的因果机制记忆必须相对 CER 类回放（C 臂的加强版）证明增量。
- **局限**：无因果识别；增益可能是上下文惯性；两环境规模有限。

### 4.4–4.8 快速条目（对照与经验回放 / 抽图相关）

| 论文 | 状态 | 客观结论（摘要口径） | 对我们的含义 |
|---|---|---|---|
| [Route to Remember: Adaptive Memory Selection for LLM Agents](https://arxiv.org/abs/2611.05636)（2611.05636，2026-11-03） | NeurIPS 2026 Workshop PALM | 权重记忆（OPSD 自蒸馏 + verify-then-regenerate 路由）在 HaluMem 上追平或超过文本记忆基线（含全上下文提示与检索），每查询 token 更少；**摘要未给具体数值** | 权重记忆是"文本记忆 vs 参数内化"的对照；我们黑箱阶段不训练，仅作成本对照引用 |
| [CIER: A Novel Experience Replay Approach with Causal Inference in DRL](https://arxiv.org/abs/2405.08380)（2405.08380，2024-05-14） | 预印本 | 多元时间序列切子序列 + 因果发现找影响训练结局的因果因子，增强（优先）经验回放；**摘要未给具体数值** | **A-Learn 线索的最近邻之一**（见 §8）："因果经验回放"在 DRL 中的原版做法 |
| ERCI（AAAI 2025，proc. 39(26):27671–27679，[AAAI 页面](https://ojs.aaai.org/index.php/AAAI/article/view/34981)） | AAAI 2025 接收 | 时间序列表示 + 因果推断的可解释经验回放（因果回放权重树）；网传"平均性能提升 15%"来自 Semantic Scholar AI 摘要，**非原文摘要，待核实** | 与 CIER 同系；因果发现定位"影响结局的子序列"可借鉴到轨迹段级信用 |
| [EESD: How Much Evidence Should a Coding Agent's Self-Correction Carry?](https://arxiv.org/abs/2610.08514)（2610.08514，2026-10-06） | 预印本 | 证据支持与证据量分离（Dirichlet 后验 + 不确定性惩罚）；1→8 次观察使未来结局 NLL 降 55.0–59.3%；DeepSeek/CodeARC Pass@1 **15.0%→20.4%**（配对 95% 源自举区间 [+2.8, +8.0] pp） | 蒸馏侧"证据量≠证据支持"的量化先例，与我们边证据等级（temporal/observational/intervention）的纪律同构 |
| [CausalRAG: Integrating Causal Graphs into Retrieval-Augmented Generation](https://arxiv.org/abs/2503.19878)（2503.19878，v3 2025-10-21） | **Findings of ACL 2025 接收** | 因果图入检索，保上下文连续性、提检索精度；**摘要未给具体数值** | "因果图入检索"在知识问答的先例；其"因果图"是文本抽取的因果知识图，无干预证据——是我们要区分的对象 |
| [VagueBench: Benchmarking the Robustness of Embodied Agents on Ambient Context Illusions](https://arxiv.org/abs/2611.03765)（2611.03765，2026-11-02） | 预印本 | 语义不变但去除非必要上下文细节（1,303 指令对，AI2-THOR）使 6 个 SOTA 具身 agent 任务成功率**相对 −19.65%**、空计划率**相对 +54.10%** | 与"记忆省略/精简导致行为劣化"同族的风险证据：我们的记忆压缩（SCM 子图 vs 原文）必须测"上下文最小化伤害" |

---

## 5. 对既有基线文档的细节补充（只补此前未写进 docs 的部分）

### 5.1 Causal Agent Replay（2606.08275）——估计量细节（实验设计文档 A9 已有定性描述，此处补数字与机制）

- 状态：2026-06-06 提交，**预印本，未见接收信息**；开源。
- 估计量细节（摘要原文口径）：把 agent run 建模为 SCM，对某步施加 do 操作后在**同一随机策略下向前重执行**，测结局分布移动；① 定义 agent 步上的**干预代数**；② **单步对比估计量**，其 **point-of-commitment 规则**解决随机前向重执行特有的混杂；③ **预算有界 MC-Shapley** 分割交互步的信用；每个效应都带置信区间。
- 数字：LLM-judge 归因是相关性的且不可靠——**Who&When 基准上 SOTA 步级准确率约 14%**；合成 SCM 真值验证：对比估计量恢复关键步，Shapley 恢复两步交互 **(0.44, 0.45, ~0)**，efficiency sum **0.909 vs 解析 0.91**。
- 对我们含义的增量：judge 归因 14% 佐证 Zheng LLM-as-judge 偏差（实验设计 A15）在步级归因上的严重性；其 point-of-commitment 规则与我们的"承诺点"（实验设计 D3）同源，可作为 E1.3 合成 SCM 校验的具体参照实现。

### 5.2 ICML 2026 忠实度研究（2601.22436）——实验规模细节

- 状态：ICML 2026 接收（abs 页 Comments 确认），v3 2026-06-12。
- 细节：对原始与压缩两种经验形式做受控因果干预；**4 个代表性框架 × 13 个 LLM 骨干 × 9 个环境**；不对称性——始终依赖原始经验，却经常无视或曲解压缩经验（即使只给压缩经验）；单/多智能体配置与骨干规模下均成立；三个成因：压缩内容语义局限、内部处理偏差压制经验、预训练先验已够用的任务区间。**摘要未报告具体数值**。
- 对我们含义的增量：我们的 SCM 记忆属于"压缩经验"——该文预言其被无视/曲解的风险；H3（内容忠实度）因此不是附属指标而是主效度检验；"预训练先验已够用"的任务区间是效应异质性维度。

### 5.3 CMI（2605.17641）对比方法（研究报告已覆盖方法本身，此处补基线清单）

- 状态：2026-05-17 提交，预印本。**对比基线（摘要原文）：vector、graph、reflection、summary、full-history、no-memory**；基准 Causal-LoCoMo 每例含用户请求、结构化记忆库、有用记忆、无关干扰、合成有害记忆；摘要结论是"质量与抗误导记忆鲁棒性的更强平衡"，**摘要未报告具体数值**。
- 对我们含义的增量：其 6 个基线就是我们的最小比较组（A–D 臂 + 无记忆 + 全历史）的直接参照；我们额外需的是**干预证据分级**（其合成 harmful 记忆的"因果有用性"标注协议需全文核对）。

---

## 6. 与已有 docs 的差异说明（哪些是新发现）

1. **2026 年秋出现了一个"因果记忆选择"直接竞争集群**（引用 CMI 的 10 篇后续：CMP / MemCredit / JointCore / CoReMem / JCMC / What-to-Admit / CausalCache / Calibrating-Criterion-Revision / From-Test-Time-Scaling / Decision-Aware-Memory-Cards）。既有研究报告只覆盖了 CMI 本身；本批把"随机注入臂的检索级识别（CMP）""效用 vs 相关（MemCredit）""联合必要证据（JointCore）""成本内化（CoReMem）"纳入比较。
2. **"任务成功 ≠ 因果机制恢复"有了直接数字**（CausaLab 92% vs 0.471 F1；CausalGame 5–7% rubric 学分）——此前 docs 只有 Kıcıman/Corr2Cause 的定性证据。
3. **"结局反馈/相关性不足以替代干预证据"得到 2026 版量化**（Trivium 7.8±2.9 vs 结局控制器全程误识别；CMP 54–67% 不可识别）。此前 docs 该纪律主要靠 Egami DSL 与 Pearl 层级。
4. **"抽取未必优于选择"成为预注册事实**（Selection-vs-Extraction 非劣 −3.0 vs −5 界、3,061× 成本、rerank 增益 17.4→1.5 随预算衰减）——我们 E 臂必须相对"轻量选择器"臂证明增量，此对照此前未列入最小比较组。
5. **交互项/充分集问题此前未覆盖**（JointCore 100%/62.9%/87.8%；CAR Shapley 0.909 vs 0.91）——我们的逐条效用排序设计需要补联合必要性检验。
6. **"何时因果图有帮助"的条件化结论**（CausalCompose：仅当依赖可识别且可行动）与**跨查询效用外推失败**（CMP：单查询 0.78 AUC 无外推聚合）共同约束我们的跨任务迁移主张。
7. **因果知识跨任务持久化的最新正例**（CauProphet +25.4% / 21.3→28.6）——与我们的 SCM 记忆库同构度最高，必须加入重叠声明。
8. **轨迹→经验缺口的干预级证据**（When-History-Fails 的打乱/对应破坏实验）——支持 Episode schema 的显式动作-结果标注。
9. A-Learn 线索证伪（§8.1），CIER/ERCI/CER 作为"因果经验回放"线的真实替代条目。

## 7. 我们项目尚未覆盖但竞争的风险点清单

| # | 风险点 | 来源 | 若不处理的后果 |
|---|---|---|---|
| R1 | **检索级 positivity 违反**：只对"已检索候选"做注入干预，54–67% 记忆效用不可识别 | CMP 2610.02070 | 我们的 ATE 估计在大比例记忆上不可识别，效应被系统性低估/高估 |
| R2 | **跨查询效用外推失败**：单查询上估计的效用无法预测未见查询的价值 | CMP 2610.02070 | 我们的"跨任务可迁移"主主张可能在其正被估计的任务外不成立 |
| R3 | **联合必要/冗余证据**：逐条边际排序漏掉充分集结构 | JointCore 2610.23266；CAR 2606.08275 | SCM 子图匹配选不出"联合才有效"的记忆组合 |
| R4 | **压缩经验被无视/曲解**：agent 依赖原始经验却无视压缩经验 | ICML2026 2601.22436 | 我们的 SCM 记忆（压缩形式）可能根本不驱动行为，H3 必须当主效度检验做 |
| R5 | **任务成功不保证机制恢复**：92% 精度 vs 0.471 边 F1 | CausaLab 2605.26029 | 用成功率验收 SCM 抽取→图全错但任务照过 |
| R6 | **结局归零 ≠ 因果模型正确**：观察等价混杂下结局导向学习无法分离因果/伪相关 | Trivium 2606.04421 | 用"最终成功"校准因果边→伪相关边被长期误信 |
| R7 | **抽取相对轻量选择的增量被预算吞噬**：rerank 增益 17.4→1.5；选择器 3,061× 便宜 | Selection-vs-Extraction 2609.34227 | SCM 臂在宽预算下无增量，被"零 LLM 调用选择器"碾压 |
| R8 | **准入过严伤害个性化/有用复用**：两项治理都增加个性化失败、PS 未达预注册 | What-to-Admit 2610.11188 | 我们的 J0/J1 审核过严→拒绝服务与负迁移，需预注册该指标 |
| R9 | **上下文最小化伤害**：去除非必要细节使成功率相对 −19.65% | VagueBench 2611.03765 | 记忆压缩（子图 vs 原文）本身可能劣化行为，需对照臂 |
| R10 | **LLM 抽图在混杂场景不可靠**：68.0% vs 78–85%、5–7% rubric 学分、94.5% 实验设计错误 | CausalGame 2607.04293；Causal-Discovery-Bench 2611.09934 | 让 LLM 提边若不配统计/干预验证，图质量无保证 |
| R11 | **因果图只在可识别且可行动时有用**：否则观察世界模型已够 | CausalCompose 2610.00012 | 在不可识别任务族上宣称因果增益会翻车 |
| R12 | **2026 竞争集群的快速演进**：CMI 引用网每月新增（11 月已有 CoReMem/MemCredit/JointCore/JCMC 等） | Semantic Scholar 快照 2026-11-29 | 投稿前必须重跑检索与差异表（研究报告 §2.1 已预告此风险） |

## 8. 核实失败 / 待核实清单

1. **A-Learn（因果经验回放，线索编号 2504.21563）——编号错误，未找到该论文**。[2504.21563](https://arxiv.org/abs/2504.21563) 实为《A User-Centered Teleoperation GUI for Automated Vehicles》（HCI，2025-04-30）。arXiv 标题检索（`ti:"A-Learn"`）无任何匹配的因果/agent 论文；"A-learner"在因果文献中指 treatment-assignment metalearner（[2004.11532](https://arxiv.org/abs/2004.11532)，与"因果经验回放"无关）。**最接近的可核实替代**：CIER（[2405.08380](https://arxiv.org/abs/2405.08380)）、ERCI（AAAI 2025）、CER（[2506.06698](https://arxiv.org/abs/2506.06698)）。若用户确有 A-Learn 出处，请提供正确链接再补核。
2. **EED/ACDL 在 Agent 记忆中的应用——未找到可核实的同名论文**。"ACDL" 检索命中为会议缩写（Advanced Course on Data Science & ML）与 Self-Debug 引用编号，非因果蒸馏论文；"EED"（Entropy-Weighted Ensemble Distillation）是 FL 服务器蒸馏，与 agent 记忆无关。已核实的蒸馏侧最近邻：EESD（[2610.08514](https://arxiv.org/abs/2610.08514)）+ 既有 docs 的 MGPO/TQG-Exp。**待核实**：是否有 2026 年以"causal distillation + agent memory"命名的论文漏检。
3. **PIVOT: Prospective Causal Attribution for AI Agents**——仅见 [Zenodo 报告](https://zenodo.org/records/22978298)（非 arXiv），引用了 CAR（2606.08275）；同行评审状态待核实，暂不入正文、仅记录。
4. **ERCI "平均提升 15%"**——来自 Semantic Scholar AI 摘要，非 AAAI 原文摘要；原文摘要未给数值。**待核实**（需读全文）。
5. **CMI 的具体数值**（成功率/鲁棒性表）——abs 页摘要未报告；需打开 [HTML 全文](https://arxiv.org/html/2605.17641v1) 核对，本次未逐字核对全文表格。
6. **Semantic Scholar 引用快照中的条目**（NestRL 2602.17737、CausalCache 2608.22577、Calibrating Criterion Revision 2608.20729、From Test-Time Scaling to Reusable Memory 2608.07213、LLMs for Human Mobility 2603.12420）——编号以 Semantic Scholar API 为准，**未逐篇打开 abs 页**，标注待核实。
7. **PACKaGE（EMNLP 2026 main）**——[aclanthology 2026.emnlp-main.27](https://aclanthology.org/2026.emnlp-main.27/) 页面存在；arXiv 编号未核实。
8. **CER 的 dblp 记录**显示 eprint 2506.00794 与 ar5iv 链接 2506.06698 不一致——已核实 2506.06698 为 CER（ACL 2025）正确编号；2506.00794 疑为 dblp 聚合别记录，未进一步核实。
9. **"Exact Counterfactual Attribution for Multi-Agent LLM Runs via Deterministic Replay"**（Zenodo，非 arXiv）——与 CAR 直接相关的确定性重放变体，未核实、未入正文。

## 9. 引用与复核记录

| 论文 | arXiv | 提交/状态 | 复核 |
|---|---|---|---|
| Causal Memory Policy (CMP) | 2610.02070 | 2026-10，预印本 | ✅ abs 页（2026-11-29） |
| MemCredit | 2611.15600 | 2026-11，预印本 | ✅ abs 页 |
| Beyond Marginal Influence (JointCore) | 2610.23266 | 2026-10，预印本 | ✅ abs 页 |
| Decision-Aware Memory Cards (CICL) | 2606.08151 | ICONIP 2026（Springer CCIS） | ✅ abs 页 |
| CoReMem | 2611.17316 | 2026-11，预印本 | ✅ abs 页 |
| What to Admit and How to Present | 2610.11188 | AAMAS 2027 在审 | ✅ abs 页 |
| Jacobian-Causal Memory Control (JCMC) | 2611.08779 | 2026-11，预印本（理论） | ✅ abs 页 |
| Trivium | 2606.04421 | 2026-06（v3 08），预印本 | ✅ abs 页 |
| CauProphet | 2610.32477 | 2026-10（v3 11），预印本 | ✅ abs 页 |
| CausalCompose | 2610.00012 | 2026-07（v2 10），在审 | ✅ abs 页 |
| SOM | 2605.07301 | AAMAS 2026, pp.202–210 | ✅ abs 页 |
| When History Fails to Become Experience | 2610.02769 | 2026-10，预印本 | ✅ abs 页 |
| CausaLab | 2605.26029 | 2026-05，预印本 | ✅ abs 页 |
| CausalGame | 2607.04293 | ICML 2026 Oral（短版） | ✅ abs 页 |
| Causal Discovery Bench | 2611.09934 | 2026-10，预印本 | ✅ abs 页 |
| CauTion | 2606.03602 | 2026-06（v2 10），预印本 | ✅ abs 页 |
| MAC | 2407.15073 | 2024-07（v4 2026-05），预印本 | ✅ abs 页 |
| ADAM | 2410.22194 | 2024-10，预印本 | ✅ abs 页（ID 经 HF/ar5iv 交叉确认） |
| LLM Causal Discovery 综述 | 2402.11068 | v2 2025-02，预印本 | ✅ abs 页 |
| Causal MAS 综述 | 2509.00987 | 2025-08，预印本 | ✅ abs 页 |
| Contextual Causality 综述 | 2609.22409 | EMNLP 2026 | ✅ abs 页 |
| AgentMemRec | 2610.34673 | 2026-10，预印本 | ✅ abs 页 |
| Selection vs Extraction | 2609.34227 | 2026-09，预印本（预注册） | ✅ abs 页 |
| CER | 2506.06698 | ACL 2025 | ✅ abs 页 |
| Route to Remember | 2611.05636 | NeurIPS 2026 WS PALM | ✅ abs 页 |
| CIER | 2405.08380 | 2024-05，预印本 | ✅ abs 页 |
| EESD | 2610.08514 | 2026-10，预印本 | ✅ abs 页 |
| CausalRAG | 2503.19878 | Findings of ACL 2025 | ✅ abs 页 |
| VagueBench | 2611.03765 | 2026-11，预印本 | ✅ abs 页 |
| Causal Agent Replay（补充细节） | 2606.08275 | 2026-06，预印本 | ✅ abs 页 |
| ICML2026 忠实度（补充细节） | 2601.22436 | ICML 2026 | ✅ abs 页 |
| CMI（基线清单补充） | 2605.17641 | 2026-05，预印本 | ✅ abs 页 |
| CausalPlan（细节补充） | 2508.13721 | 2025-08，预印本 | ✅ abs 页 |
| ERCI | AAAI 2025 39(26):27671–27679 | AAAI 2025 | ⚠️ AAAI 页面核实，arXiv 编号未定位 |
| PIVOT / Deterministic Replay / PACKaGE | Zenodo / aclanthology | 非 arXiv | ⚠️ 待核实（见 §8） |
| A-Learn（线索 2504.21563） | 编号错误 | — | ❌ 未找到（见 §8 第 1 条） |
