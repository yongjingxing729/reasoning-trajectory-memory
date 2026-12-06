# 推理轨迹复用与 Agent 记忆文献（非因果基座调研）

- 日期：2026-11-29
- 范围：**非因果**的推理轨迹/经验复用与 Agent 记忆工作，作为"在其上做因果改造"的基座。因果相关工作（CausalPlan 2508.13721、ActMem 2603.00026、CMI 2605.17641、Faithful Self-Evolvers 2601.22436）已在 `docs/research-report-causal-trajectory-reuse.md` §2.1 覆盖，本文件不重复。
- 核实口径：所有 arXiv 编号均经 `arxiv.org/abs` 页面或 `export.arxiv.org/api` 于 2026-11-29 核实；数字来自论文摘要或正文并标注来源章节；未直接核实的标 **【待核实】**。
- 二手来源：journal-club 笔记（fundamental-research-labs）、AIWG 参考文档、srb-data 数据集笔记等只用于补全被截断的正文数字，并在文中注明转述。

---

## 1. ReasoningBank（ICLR 2026）— 成败策略记忆 + 记忆感知测试时扩展

[arXiv:2509.25140](https://arxiv.org/abs/2509.25140)，Ouyang et al.（Google Cloud AI Research）。已核实（v2，2026-03-16，ICLR 2026，代码开源）。

- **一句话方法**：把 agent 自判（LLM-as-a-judge）的成功与失败轨迹蒸馏为"标题 + 一句话描述 + 内容"的策略记忆条目，新任务时按嵌入相似度检索 top-k 注入系统指令，任务后再抽取新条目简单追加回库，形成闭环；MaTTS 用并行 k 条轨迹的自对比或串行自我精炼，把额外测试时算力转化为更高质量记忆。
- **记忆结构**（§3.2）：条目 = `title`（策略/推理模式标识）+ `description`（一句话摘要）+ `content`（蒸馏出的推理步骤、决策理由、操作洞察）。三环节：**检索**（当前查询上下文 → 嵌入相似度 top-k → 注入 system instruction）→ **抽取**（LLM-as-a-judge 无真值标注成败；成功轨迹抽"验证过的策略"，失败轨迹抽"反事实信号与 pitfalls/guardrails"）→ **整合**（简单追加；作者明确保持检索/整合简单以突出记忆本身）。
- **客观实验结论**：
  - WebArena（684 任务，剔除 Map；§4.1 Table 1）：成功率为 No Memory 40.5 → Synapse（轨迹记忆）42.1 → AWM（workflow 记忆）44.1 → **ReasoningBank 48.8**（Gemini-2.5-flash）；三底座为 +8.3 / +7.2 / +4.6 个百分点（flash 40.5→48.8、pro 46.7→53.9、Claude-3.7 41.7→46.3）；步数同步下降（9.7→8.3、8.8→7.4、8.0→7.3）。引言声称"最高 20% 相对提升、最高 16% 交互步数减少"。
  - MaTTS（§4.3，WebArena-Shopping 子集，k=5 并行）：带记忆 49.7→**55.1**，无记忆的纯扩展 39.0→42.2——记忆与算力是乘法而非加法关系（数字经 srb-data 论文笔记转述，原文表已核对出处为 §4.3）。
  - Mind2Web 与 SWE-Bench-Verified 上"一致增益"（§4.2 文字）；第三方 MemGuard（[arXiv:2608.21867](https://arxiv.org/abs/2608.21867)）复现 ReasoningBank 在 SWE-bench-Verdict 上 resolve rate 49.22±1.17——**原文 SWE-Bench 主表数字【待核实】**。
- **失败模式/局限**：① 成败标签完全依赖 LLM-as-a-judge（无真值），判定污染会直接进入记忆（Appendix E 自述依赖；第三方工程审查 [ADR-347](https://github.com/ruvnet/ruflo/blob/644ccc5f33ded905a069c658aab119eabc341584/v3/docs/adr/ADR-347-trajectory-quality-judge-scoring.md) 指出二值 judge 会把污染基准的虚假置信传播进库）；② 主表无重复运行方差/置信区间（独立评审指出，[journal-club 笔记](https://raw.githubusercontent.com/fundamental-research-labs/journal-club/e9359fc863b25d9f3abcd11bdca18264e8fe2cdf/journal-clubs/2026-09-18-self-evolving-agents/research/notes/2025-reasoningbank.md)）；③ MaTTS 的额外算力与记忆增益未做等预算分离；④ 未广泛比较 episodic/层级记忆架构（Appendix E）。
- **对我们的启示**：这是与我们"策略记忆基线"（实验设计 C 组）最接近的 SOTA，必须直接对照。其成败判定是**相关信号**（自判相似度），从未干预验证"这条策略是否引起成功"；检索→注入→成功只是共现。我们的改造点：把 `title/description/content` 升级为带证据等级（temporal_only/observational/intervention_supported）的 SCM 条目，把 LLM-judge 换成独立程序验证器，把 MaTTS 的算力混淆换成等 token 预算对照。

## 2. Reflexion（NeurIPS 2023）— 口头强化学习与单任务反思

[arXiv:2303.11366](https://arxiv.org/abs/2303.11366)，Shinn et al.。已核实（v4，2023-10-10）。

- **一句话方法**：不更新权重，而是让 agent 把任务失败后的自我反思文本存进 episodic memory buffer，下轮尝试时注入，实现"口头强化学习"。
- **客观实验结论**（摘要）：HumanEval pass@1 **91%**，超过此前 SOTA GPT-4 的 **80%**；ALFWorld 134 任务成功率 **97%**（130/134），ReAct 基线在 trial 12 收敛到约 75% 后停滞（97% 数字见论文 Table，ReAct 基线数字经 [AIWG REF-021](https://cdn.jsdelivr.net/npm/aiwg@2026.10.3/docs/references/REF-021-reflexion-verbal-reinforcement.md) 转述核对）。消融覆盖不同反馈信号（标量/自由文本、外部/内部模拟）与不同 agent 类型。
- **对我们的启示**：反思是**事后叙事**而非机制证据——"失败后写下教训并重试成功"只说明共现。ICML 2026 的 Faithful Self-Evolvers（2601.22436，已在研究报告 §2.1）正是针对"反思文本是否真的驱动行为"的批评。反射文本可作为我们 SCM 的候选解释材料，但不能升级为因果边。

## 3. ExpeL（AAAI 2024）— 跨任务洞察 + 成功轨迹检索

[arXiv:2308.10144](https://arxiv.org/abs/2308.10144)，Zhao et al.。已核实（v3，AAAI-24）。

- **一句话方法**：训练期用 Reflexion 式重试（至多 Z 次）收集成败轨迹入经验池；用 LLM 对（同任务）成败对和（跨任务）成功组执行 ADD/EDIT/UPVOTE/DOWNVOTE 操作维护洞察集（带重要性计数，计数归零删除）；评测时把全部洞察拼接进任务描述，并按任务相似度（Faiss + all-mpnet-base-v2）检索 top-k 成功轨迹作 few-shot 示例，单次尝试。
- **客观实验结论**（Table 3）：合并方法 HotpotQA **39.0±1.7%**、ALFWorld **59.0±0.3%**；retrieve-only 与 insights-only 消融均更低（两组件协同）；对比 Reflexion R3：HotpotQA 40% vs ExpeL 39%（单次评测不重试）、ALFWorld 54% vs 59%（论文 HTML 中该句的顺序表述有笔误，数值以表为准，见 [journal-club 笔记](https://raw.githubusercontent.com/fundamental-research-labs/journal-club/787a2350b10551a5683f8cbf68c4f5735fc62bfa/journal-clubs/2026-09-18-self-evolving-agents/research/notes/2023-expel.md) 的核对说明）；FEVER 上源任务洞察 + 少量目标任务示例表现出正向迁移（§4.4）。
- **对我们的启示**：洞察的 ADD/UPVOTE/DOWNVOTE 是**投票共识**，不是因果验证——作者自己承认"成功轨迹也可能次优并误导洞察"。这直接支持我们给每条记忆保留反例与证据等级的设计。缺等预算对照（训练期花掉了重试预算）与陈旧/错误洞察测试。

## 4. Trial-and-Error / ETO（ACL 2024）— 失败轨迹对比对 + DPO

[arXiv:2403.02502](https://arxiv.org/abs/2403.02502)，Song et al.。已核实（v2，ACL 2024）。

- **一句话方法**：探索期让 agent 与三任务环境（WebShop/ALFWorld/ScienceWorld）交互并收集失败轨迹，构造（成功,失败）轨迹偏好对；训练期用 DPO 等对比学习更新策略，迭代循环。
- **客观实验结论**：比只训成功专家轨迹的 SFT 模仿学习**平均奖励提升 8%（WebShop）与 9.5%（ScienceWorld）**（论文正文文字）；ALFWorld 未见场景上"表现出强有效性，且优于出现性能退化的 RFT 与 PPO 基线"（正文定性句）——**ALFWorld 主表具体数值【待核实】**。
- **对我们的启示**：失败轨迹的价值是被实验证明的（与 ReasoningBank 的失败记忆一致）。DPO 偏好对是"结局相关"的轨迹级信号，不识别哪一步/哪条机制导致差异——这是我们的因果改造要补的一环。也是"过程奖励/轨迹偏好作复用信号"在 agent 上的最早参数化实例之一。

## 5. Voyager（TMLR，2023）— 可执行技能库

[arXiv:2305.16291](https://arxiv.org/abs/2305.16291)，Wang et al.。已核实（v2，2023-10-19）。

- **一句话方法**：Minecraft 终身学习 agent：自动课程 + 持续增长的**可执行代码技能库**（按嵌入相似度检索复用、组合）+ 环境反馈/执行错误/自验证驱动的迭代提示改进，全程黑盒调用 GPT-4。
- **客观实验结论**（摘要）：比此前 SOTA 多 **3.3×** 独特物品、移动距离 **2.3×**、解锁科技树里程碑快至 **15.3×**；技能库可在新世界中从零解决新任务，其他方法难以泛化。
- **对我们的启示**：程序化技能（procedural memory）是"抽象 > 原始轨迹"的最早强证据，也是 target-bound procedure（见 §12）的先声。技能检索=嵌入相似度（相关），技能验证=执行成败（一次环境反馈，非对照），无负迁移测量。

## 6. Generative Agents（UIST 2023）— 记忆流 + 反思树

[arXiv:2304.03442](https://arxiv.org/abs/2304.03442)，Park et al.。已核实（v2，2023-08-06）。

- **一句话方法**：观察→记忆流（每个记忆带 recency/importance/relevance 加权打分检索）→ 定期把记忆合成为高层反思（反思树）→ 反思参与规划；25 个 agent 的 Smallville 沙盒。
- **客观实验结论**：人类访谈（TrueSkill 评分）的受控消融表明 observation、planning、reflection 三个组件**各自对可信度（believability）都有关键贡献**（摘要）；涌现行为（情人节派对传播等）为定性展示。**消融 TrueSkill 具体分值【待核实】**。
- **对我们的启示**：记忆检索权重（recency/importance/relevance）是纯启发式相关打分，结局指标是"可信度"而非任务成功。它奠定了记忆架构词汇，但没有我们需要的任务结局因果证据。

## 7. MemGPT（2023）— 操作系统式分层上下文

[arXiv:2310.08560](https://arxiv.org/abs/2310.08560)，Packer et al.。已核实（v2，2024-02-12）。

- **一句话方法**：把 LLM 当 OS：主上下文 + 外部存储分页、中断驱动控制流，LLM 自主决定何时读写/归档记忆。
- **客观实验结论**：文档分析（超出底层模型上下文窗口的长文档 QA，深度记忆检索）与多会话对话（Deep Memory Retrieval DMR 基准、CSIM 开场白一致性）两个领域均报告显著优于固定上下文基线；"性能不随上下文长度增加而下降"（[EECS 技术报告](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2024/EECS-2024-223.pdf) 转述）。**文档 QA 具体检索准确率数值【待核实】**；DMR 93.4%（引自 Zep 论文的对比，见 §9）。
- **对我们的启示**：架构事实（虚拟上下文/分层记忆），复用机制是规则+LLM 触发，无跨任务机制复用，无干预对照。它是 Zep/A-MEM/Mem0 的比较对象。

## 8. A-MEM（NeurIPS 2025）— Zettelkasten 式自演化笔记网络

[arXiv:2502.12110](https://arxiv.org/abs/2502.12110)，Xu et al.。已核实（v11，2025-10-08，NeurIPS 2025）。

- **一句话方法**：每条新记忆生成含上下文描述/关键词/标签的结构化笔记，动态索引与链接历史记忆形成网络；新记忆入库会**触发旧记忆属性与表示的演化更新**。
- **客观实验结论**：六个底座模型上"相比现有 SOTA 基线取得优越提升"（v11 摘要，无数字）；LoCoMo 长对话 QA 上显著超 MemGPT 等基线（[中文论文笔记](https://raw.githubusercontent.com/zhaoyang97/Paper-Notes/refs/heads/main/docs/NeurIPS2025/llm_agent/a-mem_agentic_memory_for_llm_agents.md) 转述）；效率侧：每次操作 1,200–2,500 tokens vs LoCoMo/MemGPT 约 16,900（85–93% token 削减，[srb-data 笔记](https://huggingface.co/datasets/quantellence/srb-data/blob/main/datasets/public_ai_memory/papers/10_amem.md?code=true) 转述）。**准确率提升的具体数值【待核实】**（早期版本摘要曾有"最高 22.2%"，v11 已删除该表述）。
- **对我们的启示**：记忆**演化更新**没有版本化证据审计——哪次更新源于哪条证据、更新是否改善了结局，均无测量。这是我们的版本化 SCM + 证据等级的直接空白点。

## 9. Mem0 与 Zep（2025）— 生产级记忆框架

[Mem0：arXiv:2504.19413](https://arxiv.org/abs/2504.19413)（已核实，2025-04-28）；[Zep：arXiv:2501.13956](https://arxiv.org/abs/2501.13956)（已核实，2025-01-20）。

- **一句话方法**：Mem0 = 对话中动态抽取/整合/检索要点，另有图记忆变体；Zep = Graphiti 时序知识图谱引擎，融合非结构化对话与结构化业务数据。
- **客观实验结论**（摘要）：
  - Mem0（LoCoMo，对比 6 类基线）：LLM-as-a-Judge 指标比 OpenAI 系统**相对 +26%**；图记忆变体比基础版**总得分 +约 2%**；比 full-context **p95 延迟低 91%、token 成本省 90%+**。
  - Zep：DMR **94.8% vs MemGPT 93.4%**；LongMemEval 上准确率最高 **+18.5%**、响应延迟降 90%（vs 基线）。
- **证据强弱评估**：两类结论都是**对话 QA 的 LLM-judge 指标**，不是任务执行结局；图记忆增益仅 +2%（Mem0），说明结构在该基准上边际价值有限；无任何对照干预。"生产级框架"的实验证据弱于其工程影响力。
- **对我们的启示**：作为图记忆/框架基线的代表；其评测方式（LLM-judge 主判据）正是我们实验设计 D4 明确禁止的做法。

## 10. HippoRAG / HippoRAG 2 — 知识图谱 + PageRank 关联检索

[HippoRAG：arXiv:2405.14831](https://arxiv.org/abs/2405.14831)（NeurIPS 2024，已核实）；[HippoRAG 2：arXiv:2502.14802](https://arxiv.org/abs/2502.14802)（ICML 2025，已核实）。

- **一句话方法**：海马索引理论启发：LLM 离线建 KG，在线用 Personalized PageRank 在图上做单步检索（模拟海马的模式补全），HippoRAG 2 加深 passage 整合与 LLM 在线使用。
- **客观实验结论**（摘要）：HippoRAG 在多跳 QA 上比 SOTA RAG **最高 +20%**；单步检索与迭代检索 IRCoT 相当或更好，同时**便宜 10–30 倍、快 6–13 倍**。HippoRAG 2 在关联记忆任务上比 SOTA 嵌入模型 **+7%**，事实与 sense-making 记忆也占优；并指出早期图增强 RAG 在基础事实任务上**低于**标准向量 RAG（其动机）。
- **对我们的启示**：结构化图记忆的增益边界明确是**知识关联/多跳 QA**，不是 agent 任务执行——把"图 > 向量"外推到行为机制复用没有证据。对我们的图检索排序有参考价值（PPR 关联性），但因果兼容匹配必须另建。

## 11. GraphRAG（2024）— 实体图 + 社区摘要

[arXiv:2404.16130](https://arxiv.org/abs/2404.16130)，Edge et al.。已核实（v2，2025-02-19）。

- **一句话方法**：两阶段图索引：LLM 从文档抽实体知识图 → 对密切相关实体社区预生成社区摘要；查询时各社区摘要生成部分回答再汇总（map-reduce）。
- **客观实验结论**：在约 100 万 token 级语料上的全局 sensemaking 问题，comprehensiveness 与 diversity 相对向量 RAG"大幅提升"（摘要）；comprehensiveness 两两胜负率 **72–83%**（LLM-judged，多方转述一致；diversity 精确区间**【待核实】**）。注意：第三方独立审查（[metaharness ADR-201](https://github.com/ruvnet/metaharness/commit/cd4fe216f00bc8b393fdb9e725743daf5ae460e0)）做判据偏差调整后，无偏增益 **<8%**。
- **对我们的启示**：社区级摘要的有效性证据依赖 LLM-judged 胜率而非任务结局，偏差调整后增益大幅缩水——支持我们"主判据必须程序化验证器"的决策（实验设计 D4）。entity/relation/community 结构对**全局问答**有效，但"在 Agent 任务上的增益"目前没有可靠数字。

## 12. Beyond Retrieval: Query-Conditioned Reuse of Long-Horizon Agent Trajectories（2026-08）

[arXiv:2608.12847](https://arxiv.org/abs/2608.12847)，Li et al.。已核实（v1，2026-08-13）。与研究报告 §2.1 表同一条目，此处补细节。

- **一句话方法**：把"检索后如何把轨迹转化为新任务可用支持"识别为独立瓶颈；固定候选检索、目标状态、模型、解码与工具预算，只变化交付给 agent 的支持形式。提出 **QCR（query-conditioned reuse）**：一条刻意简单的 target-bound 笔记，含四字段——**可复用 procedure、需恢复的绑定（bindings）、适用条件（applicability conditions）、验证要求（verification requirements）**。
- **客观实验结论**（摘要）：WebArena/WorkArena/AppWorld 共 **2,391** 个目标实例：QCR 平均 Success **62.3%**，比 Full Trajectory 注入 **+10.7 点**，同时**在线 token 少 48.9%**；Summary reranking 为 94.8% 的目标选出可复用记忆，端任务 Success 与 oracle 选择器差距在 **1.8 点内**；按轨迹长度与源→目标绑定漂移分层：轨迹变长或源特定值改变时，直接注入损失大部分效用，target-bound 支持保留更大份额的测得增益。
- **对我们的启示**：这是"检索是相关、复用转化才是瓶颈"的最直接证据。QCR 的四个字段几乎就是我们 SCM 记忆的**非因果最小版**（procedure≈动作序列、bindings≈变量绑定、applicability conditions≈适用前提、verification requirements≈验证器）——我们的因果改造就是给这四字段加干预证据等级与反例，并证明 SCM 相对 QCR 的**增量**（研究报告 §2.1 已列为必须对照的基线）。它缺失的：procedure 内容由 LLM 归纳、无干预验证，适用条件无证据分级。

## 13. When Continual Learning Moves to Memory（2026-04）— 记忆层面的稳定性-可塑性困境

[arXiv:2604.27003](https://arxiv.org/abs/2604.27003)，Hu et al.。已核实（v1，2026-04-29，working in progress）。与研究报告 §2.1 表同一条目，此处补细节。

- **一句话方法**：论证参数化的持续学习瓶颈没有消失，而是迁移到记忆访问：上下文窗口有限时新旧经验在检索中竞争。提出 **(k,v) 框架**解耦记忆的两个设计轴：k=经验如何**表示**（原始轨迹 vs 抽象程序），v=如何**组织检索**（索引粒度）。ALFWorld 与 BabyAI 序列任务实验。
- **客观实验结论**：① 抽象程序记忆比详细轨迹**迁移更可靠**；② **负迁移不成比例地伤害困难实例**；③ 更细粒度的记忆组织**并非普遍有益**：§3.4 "Backward Transfer: Abstraction Reduces Forgetting"——BabyAI AB 序列中条件式索引（Cond-Ind）取得最强前向迁移**同时**造成最严重遗忘；ALFWorld 对比更温和但模式一致。**具体前向/后向迁移数值【待核实】**。
- **对我们的启示**：为我们的实验设计提供直接先例：程序/策略记忆是必须的强基线（研究报告 §2.1 已写入），且"表示粒度 × 检索组织"两个轴正是我们 SCM（抽象机制）+ 因果兼容匹配（按机制匹配而非表面相似）要占据的格子。其负迁移证据说明我们必须报 harm 与"低于 a0 基线"红线（实验设计 §2.8）。

## 14. 2025–2026 Agent 记忆综述 — "什么记忆形式有效"的汇总结论

- [A Survey on the Memory Mechanism of Large Language Model based Agents](https://arxiv.org/abs/2404.13501)（Zhang et al.，2024，39 页）：已核实。系统梳理记忆设计空间与评测；核心主张：记忆是 agent 自进化能力的关键组件，现有评测缺乏统一标准。**2024 年的局限恰是我们做对照实验的动机。**
- [From Storage to Experience: A Survey on the Evolution of LLM Agent Memory Mechanisms](https://arxiv.org/abs/2605.06716)（Luo et al.，ACL 2026 Findings）：已核实。提出三阶段演化框架：**Storage（轨迹保存）→ Reflection（轨迹精炼）→ Experience（轨迹抽象）**；三个驱动：长程一致性需求、动态环境挑战、持续学习目标；前沿机制 = proactive exploration（主动探索）与 cross-trajectory abstraction（跨轨迹抽象）。关键汇总结论：**经验（抽象）阶段作为独立研究方向 2025 下半年才成形**——即"抽象经验记忆"是新近且有竞争的方向，我们的时间窗口有效。
- [Memory in the LLM Era: Modular Architectures and Strategies in a Unified Framework](https://arxiv.org/abs/2604.01707)（Wu et al.，2026，v3）：已核实。统一框架（信息抽取/记忆管理/记忆存储），并在 **LoCoMo、LongMemEval（对话）与 MemoryArena（agentic memory）** 上统一对比代表性记忆方法，报告"模块组合的新方法超过 SOTA"。**具体排名结论数字【待核实】**。
- **汇总结论**（跨综述一致的部分）：抽象策略/程序记忆优于原始轨迹存续是 2025–2026 最一致的实验共识；结构（图）记忆的增益证据集中在知识关联任务而非 agent 任务执行；评测的统一控制（预算、方差、判据）是公认缺口。各综述的"什么有效"结论均基于**各论文自报数字**，没有综述做过内容层干预或因果识别。

## 15. 过程奖励 / 轨迹重排序（process reward、trajectory reranking）作为复用信号

- [Let's Verify Step by Step](https://arxiv.org/abs/2305.20050)（Lightman et al.，2023）：已核实。过程监督显著优于结果监督；过程监督模型在 MATH 代表子集解出 **78%**；发布 PRM800K（80 万步骤级人工标签）。→ 步骤级人工信号成本极高。
- [Math-Shepherd](https://arxiv.org/abs/2312.08935)（2023）：已核实。自动构造过程监督，打破人工标注瓶颈；Mistral-7B 步级 PPO：GSM8K **77.9→84.1**、MATH **28.6→33.0**；用其做输出重排序进一步到 **89.1 / 43.5**。→ 重排序（reranking）是"过程奖励做复用信号"的可操作形式。
- [ProcessBench](https://arxiv.org/abs/2412.06559)（ACL 2025）：已核实。3,400 个竞赛级测试例：现有 PRM **在 GSM8K/MATH 之外普遍不能泛化**，不如普通 critic 提示与 PRM800K 微调模型；最佳开源 QwQ-32B-Preview ≈ GPT-4o，仍逊于 o1-mini。→ 步骤判据的分布外可靠性是硬约束。
- [The Lessons of Developing Process Reward Models](https://arxiv.org/abs/2501.07301)（2025）：已核实。MC 估计合成数据劣于 LLM-judge/人工标注；BoN 评估三个偏差：不可靠策略生成的"答案对但过程错"样本被 PRM 容忍 → BoN 分数膨胀、分数向末步集中。→ **用 BoN 报 PRM 增益必须防"结果伪装过程"。**
- [PRIME（Process Reinforcement through Implicit Rewards）](https://arxiv.org/abs/2502.01456)（2025，已核实 ID）：隐式过程奖励免去显式步骤标签；Qwen-2.5-Math-7B-Instruct 上 AIME 2024 **26.7%**（vs 最高 SFT 基线 16.7%，基模 3.3%）（数字经官方 [PRIME-RL README](https://huggingface.co/spaces/PRIME-RL/README/blob/24f21dfb85222cc376526b191c938a19cf157bb7/README.md) 结果表转述）。
- [AgentPRM](https://arxiv.org/abs/2511.08325)（WebConf 2026，已核实 ID）：step-wise promise & progress 的 agent 过程奖励；比基线**计算效率 >8×**，测试时算力扩展稳健（ACM 摘要）。具体任务数字【待核实】。
- [Web-Shepherd](https://arxiv.org/abs/2505.15277)（2025）：Web agent 的 PRM；PRM 引导轨迹搜索使 WorkArena Total 分 **9.39→12.42**（转述自 arXiv HTML 表格）。→ PRM 引导轨迹搜索是"过程奖励做复用信号"在 agent 任务上的直接先例。
- 参数化侧同源证据：ETO（§4，DPO 于失败轨迹对比对，WebShop/ScienceWorld +8%/+9.5%）；AFlow（下节，MCTS 于代码化 workflow + 执行反馈）。

## 16. 补充：2024–2026 经验复用工作（作基线池；部分已被 experiment-design.md 引用为锚点）

| 工作 | ID（已核实） | 记忆形式 | 关键数字（来源：摘要，除注明外） |
|---|---|---|---|
| Agent Workflow Memory (AWM) | [2409.07429](https://arxiv.org/abs/2409.07429) | 归纳的常用 workflow 例程 | Mind2Web 相对成功率 **+24.6%**、WebArena **+51.1%**；跨任务/站点/域泛化超基线 **8.9–14.0 绝对点** |
| AutoManual | [2405.16247](https://arxiv.org/abs/2405.16247)（NeurIPS 2024） | Planner/Builder/Formulator 在线维护的规则手册 | 仅 1 条演示：ALFWorld GPT-4-turbo **97.4%**、GPT-3.5-turbo **86.2%** |
| AFlow | [2410.10762](https://arxiv.org/abs/2410.10762) | MCTS 搜索代码化 workflow + 执行反馈 | 六基准平均 **+5.7%**（vs SOTA）；小模型以 GPT-4o **4.55% 成本**反超 |
| ASSAY（Not All Skills Help） | [2606.15390](https://arxiv.org/abs/2606.15390)（experiment-design 锚点 10） | 技能库 + **随机掩码**估计逐技能因果贡献 | 技能级因果异质性普遍（同技能在部分任务有帮助、部分任务有害，聚合抵消）；AppWorld 最难切分 DeepSeek-V3 **69.3% 任务目标完成率（相对 +47.4%）**；τ-bench retail GPT-4.1 相对 **+8.7%**；消融把主增益归于逐任务掩码 |
| Tree-of-Experience (ToE) | [2608.09044](https://arxiv.org/abs/2608.09044)（experiment-design E4.1 已引用） | 与分析视角/推理路径对齐的共享经验树 | Game of 24 较无经验 ToT 相对 **+31.4%**；FinEvolveBench 12 设置平均 tsIC **+41.24%**；**常规经验管理方法常低于无经验基线** |
| Agentic Memory (AgeMem) | [2601.01885](https://arxiv.org/abs/2601.01885)（ACL'26 SAC Highlight） | 记忆操作作为工具动作，三阶段 RL + 步级 GRPO 训练 | 五个长程基准一致优于记忆增强基线（摘要，定性）；具体数字【待核实】 |

---

## 汇总表

| 工作 | 记忆形式 | 检索/复用机制 | 关键数字（来源章节） | 局限 |
|---|---|---|---|---|
| ReasoningBank (ICLR'26) | 策略条目 title/description/content（成败双向） | 嵌入相似度 top-k 注入 + 自判成败 + 简单追加回写；MaTTS 并行/串行扩展 | WebArena SR 40.5→48.8（flash，Table 1），三底座 +8.3/+7.2/+4.6；Shopping k=5 带记忆 49.7→55.1 vs 无记忆 39.0→42.2（§4.3） | LLM-judge 自判无真值；主表无方差；MaTTS 算力混淆；无 episodic/层级对比 |
| Reflexion (NeurIPS'23) | 反思文本 episodic buffer | 单任务内重试注入 | HumanEval 91% vs GPT-4 80%（摘要）；ALFWorld 97%（130/134） | 反思是叙事非机制；无跨任务复用 |
| ExpeL (AAAI'24) | 洞察集（ADD/EDIT/UP/DOWNVOTE）+ 成功轨迹 | 全部洞察拼接 + top-k 相似成功轨迹 few-shot | HotpotQA 39.0±1.7%、ALFWorld 59.0±0.3%（Table 3）；双组件消融均更低 | 投票共识≠因果；无等预算对照；成功轨迹可误导 |
| ETO (ACL'24) | 失败轨迹对比对 → DPO 策略更新 | 探索-训练迭代 | WebShop +8%、ScienceWorld +9.5% 平均奖励（正文） | ALFWorld 数值未核实；偏好≠机制归因 |
| Voyager (TMLR'23) | 可执行代码技能库 | 嵌入检索 + 组合 + 执行自验证 | 3.3×物品、2.3×距离、15.3×快里程碑（摘要） | 无负迁移测量；技能检索纯相关 |
| Generative Agents (UIST'23) | 记忆流（recency/importance/relevance）+ 反思树 | 加权检索 + 反思参与规划 | 三组件消融各自对可信度关键（人评 TrueSkill，摘要） | 结局=可信度非任务成功；评分值待核实 |
| MemGPT | 分层虚拟上下文（主/外部存储） | 分页 + LLM 触发读写归档 | DMR 93.4%（引 Zep 对比）；文档 QA 数值待核实 | 架构层，无跨任务机制复用 |
| A-MEM (NeurIPS'25) | Zettelkasten 笔记 + 动态链接 + 演化更新 | 属性/链接驱动的自适应检索 | 6 底座"优于 SOTA"（v11 摘要无数字）；token 1.2–2.5k/操作 vs ~16.9k（转述） | 演化更新无证据审计；准确率数值待核实 |
| Mem0 | 抽取要点 + 图记忆变体 | 动态抽取/整合/检索 | LoCoMo LLM-judge 相对 +26%；图变体 +2%；延迟 −91%、token −90%（摘要） | LLM-judge 主判据；图增益边际 |
| Zep | 时序知识图谱 Graphiti | 时序 KG 检索 | DMR 94.8% vs MemGPT 93.4%；LongMemEval 最高 +18.5%、延迟 −90%（摘要） | 对话 QA 指标，非任务执行 |
| HippoRAG / HippoRAG 2 | 知识图谱 + PPR 单步检索 | 图关联检索 | 多跳 QA 最高 +20%；比 IRCoT 便宜 10–30×、快 6–13×；HippoRAG 2 关联记忆 +7%（摘要） | 知识 QA 域；无 agent 任务执行证据 |
| GraphRAG | 实体图 + 社区摘要 | map-reduce 社区回答 | comprehensiveness 胜率 72–83%（LLM-judged）；偏差调整后 <8%（第三方） | 判据有偏；diversity 区间待核实 |
| Beyond Retrieval (2026) | QCR target-bound 笔记（procedure/bindings/适用条件/验证要求） | 固定检索，只变支持转化 | 2,391 实例：62.3% Success，+10.7 vs Full Trajectory，token −48.9%；重排序选择率 94.8%，距 oracle 1.8 点（摘要） | procedure 无干预验证；适用条件无证据分级 |
| When CL Moves to Memory (2026) | (k,v) 表示×组织两轴 | 上下文内新旧记忆竞争 | 程序记忆迁移>轨迹；负迁移害难例；Cond-Ind 前向迁移最强且遗忘最重（§3.4，BabyAI AB） | 定量数值待核实；working in progress |
| Lightman (2023) | 步骤级人工标签 PRM | 过程监督训练/BoN | MATH 子集 78%（摘要） | 人工成本；PRM800K 泛化有限（ProcessBench） |
| Math-Shepherd | 自动过程监督 PRM | PPO + 重排序 | Mistral-7B GSM8K 77.9→84.1、MATH 28.6→33.0；重排后 89.1/43.5（摘要） | 步骤判据分布外不可靠 |
| PRIME | 隐式过程奖励 | 强化学习 | AIME 2024 26.7% vs 16.7% 基线（7B，官方 README） | 数学域 |
| AgentPRM (WebConf'26) | agent 步级 promise/progress PRM | 轨迹搜索 + RL | 计算效率 >8×（ACM 摘要）；任务数字待核实 | 数字待核实 |
| AWM / AutoManual / AFlow / ASSAY / ToE / AgeMem | workflow、规则手册、代码 workflow、技能库、经验树、RL 记忆操作 | 归纳/检索/MCTS/随机掩码/树对齐/工具化 | 见 §16 表 | 见 §16 表 |

## 8 条可复用结论（用于我们基线设计）

1. **抽象程序/策略记忆 > 原始轨迹是最一致、最多源验证的结论**（ReasoningBank 胜 Synapse/AWM +8.3/+4.7 点；Beyond Retrieval 62.3% vs Full Trajectory 51.6% 且省 48.9% token；2604.27003；Voyager/AWM/AutoManual 同向）。→ 我们实验设计 C（策略摘要）/D（轨迹签名）作为对照、E（SCM）作为处置的层次是文献共识的镜像；SCM 必须同时胜过 C 和 D 才有贡献。
2. **"检索后如何把经验转化为新任务支持"是独立瓶颈，值得单独对照**（Beyond Retrieval 固定检索/模型/解码/预算后仍有 +10.7 点差距；94.8% 的 summary 重排序选择率说明选择器本身不稀缺，稀缺的是转化）。→ 我们的主估计应当像它一样固定候选检索，只变化交付形式（SCM vs QCR/策略/轨迹）。
3. **负迁移与技能级异质性被系统性低估**：ASSAY 用随机掩码证明"库里有该技能"与"该技能在此任务有效"是两回事，聚合增益会抵消掉个体伤害；ToE 报告常规经验管理方法常低于无经验基线；2604.27003 发现负迁移不成比例伤害难例。→ 实验设计 §2.8 的"低于 a0 基线"红线 + rescue/harm 分解不是保守主义，是文献实测的需求。
4. **现有全部策略/洞察/技能抽取都是相关归纳，无一在内容层做干预验证**：ReasoningBank 的 LLM-judge 自判、ExpeL 的投票计数、A-MEM 的演化更新、各框架的嵌入检索，都只保证"记忆在上下文里"，不保证"内容驱动行为、机制引起成功"（Faithful Self-Evolvers 已把此批评正式化）。→ 我们的 intervention_supported 证据等级 + 负控制（错误机制、同构异表述）是对空白点的直接占据。
5. **图记忆的增益证据集中在知识 QA/关联检索，agent 任务执行上没有可靠数字**：HippoRAG 最高 +20%、GraphRAG 72–83% LLM-judged 胜率（偏差调整后 <8%）、Mem0 图变体仅 +2%。→ 我们不得引用这些数字支持"行为因果图优于其他记忆形式"；SCM 图的价值必须在任务成功率上重新证明。
6. **过程奖励/轨迹偏好是经过验证的轨迹级复用信号**：Lightman 78%（MATH）、Math-Shepherd +6.2/+4.4（PPO）与重排序 89.1/43.5、PRIME 26.7%（AIME）、ETO +8%/+9.5%、Web-Shepherd WorkArena 9.39→12.42——但步骤级判据分布外不可靠（ProcessBench）且 BoN 评估会膨胀（2501.07301）。→ 我们的复用排序信号可以借鉴"结局 + 过程一致性"双通道，但验证器必须独立、困难匹配、程序化。
7. **失败轨迹是增益的主要来源之一**（ReasoningBank 从失败抽 pitfalls、ETO 用失败构造对比对、ExpeL 用成败对提炼洞察）。→ SCM 的"反例范围/失败条件"字段是基座性设计而非附加项。
8. **评测纪律是普遍缺口**：ReasoningBank 主表无重复运行方差、MaTTS 混淆记忆与算力、Mem0/GraphRAG 以 LLM-judge 为主判据、ExpeL 无等预算对照。→ 我们实验设计的 ≥3 复本 + 等 token 预算 + 程序验证器 + 配对 continuation（ProactAgent）+ 臂序随机化恰好填补这一空白，也是相对基座文献的可发表差异点。

---

## 核实说明

- **已核实（arXiv 主站/官方 API，2026-11-29）**：本文件全部 30 余个编号中，通过 `arxiv.org/abs` 页面核实的：2509.25140、2608.12847、2604.27003、2502.12110；通过 `export.arxiv.org/api` 核实的：2303.11366、2308.10144、2305.16291、2403.02502、2304.03442、2310.08560、2405.14831、2404.16130、2606.15390、2608.09044、2409.07429、2405.16247、2502.14802、2410.10762、2305.20050、2312.08935、2412.06559、2501.07301、2504.19413、2501.13956、2404.13501、2604.01707、2605.06716、2601.01885、2502.01456、2511.08325。
- **ID 勘误记录**：① 用户线索中的 A-MEM 编号 2502.12110 核实正确；② 我最初假设的 AutoManual 编号 2405.21047 实为 Grammar-Aligned Decoding，AutoManual 正确编号为 2405.16247；③ "Agentic Memory for LLM Agents: A Survey" 的猜测编号 2507.22690 实为凝聚态物理论文，该综述未采用，改采已核实的 2604.01707 与 2605.06716。
- **标"待核实"清单**：ETO 的 ALFWorld 主表数值；MemGPT 文档 QA 具体准确率；A-MEM 的准确率提升数值（token 效率为二手转述）；GraphRAG diversity 精确胜率区间；Generative Agents 消融 TrueSkill 分值；ReasoningBank 的 SWE-Bench 主表数字（第三方复现 49.22±1.17）；2604.27003 的定量前向/后向迁移数值；2604.01707 的实验排名细节；AgeMem 与 AgentPRM 的具体任务数字。
- **基础设施限制**：本会话沙箱禁止 pwsh/curl 出网（下载全文失败），HuggingFace raw 文件 fetch 报 TypeError；arxiv HTML 全文页在 web_fetch 中被截断（ReasoningBank 断于 Table 1、ExpeL 断于 §5.1），缺失数字改用检索片段 + 二手笔记转述并已在文中注明。
