# 因果推理轨迹复用评测基准目录（BENCHMARK_CATALOG）

> 服务对象：《因果提取驱动的智能体能力模块激活》——为「因果推理轨迹复用」评测选基准。本文只收录**可核实**的条目：每个数据集的论文/官方页/仓库链接均于 **2026-12-01** 经 `web_fetch` 打开核实标题一致；凡未核实到原文的数字、下载地址或许可，一律标「待核实」，不代编。
> 与既有 docs 的关系：只补**新增 / 更深 / 可落地**（获取 + 许可 + 字段映射）的部分；与 `experiment-design.md` §7.1、`10-blackbox-causal-lit.md`、`11-trajectory-reuse-lit.md`、`12-hitl-causal-lit.md` 的差异见 §6。

---

## 0. 调研日期与核实口径

- **调研日期**：2026-12-01（Asia/Shanghai）。
- **核实方式（逐条）**：
  - arXiv 论文：通过 `web_fetch` 打开 `arxiv.org/abs/…` 页面（Category 1 全部、CausalQA 的 ACL Anthology 页），或 `export.arxiv.org/api/query?id_list=…`（其余 arXiv 条目），核对 **标题 / 编号 / 作者 / 摘要** 一致。
  - 官方仓库：仓库 URL 来自论文摘要/评论中的官方链接（本身已核实）；**仓库 LICENSE 文件未逐个打开**，故代码/数据许可统一标「待核实（下载前自行确认仓库 LICENSE）」。
  - 已直接核实到许可出处的：gCastle（Apache-2.0，见其技术报告摘要）、bnlearn（GPL ≥2，CRAN 页）、CausalQA-22（CC BY 4.0，ACL Anthology 页）、LongMemEval-V2（CC BY 4.0，HuggingFace 论文页）、以及 arXiv 页显式标注 CC BY 4.0 的论文（WebShop / τ-bench / AppWorld / SWE-bench / AgentBench / OSWorld）。
- **重要勘误（本次调研中发现）**：`2408.03172` **不是** LoCoMo（实为 Marathi 低资源文本分类论文）。LoCoMo 正确编号为 **[2402.17753](https://arxiv.org/abs/2402.17753)**（已核实标题 "Evaluating Very Long-Term Conversational Memory of LLM Agents"）。
- **字段映射约定**（§1–§4 的「如何服务评测」栏统一用这套记法）：
  - `episode` = 能否导出 (state → action → outcome) 三元结构，供配对 continuation / 轨迹复用；
  - `SCM真值` = 是否有 ground-truth 因果图/结构方程/干预协议，供 E1.3 合成校验与 E2.1 恢复率验收；
  - `臂` = 能否映射到 a0(不注入)/a1(匹配模板)/a4(安慰剂)/a5(错配) 注入臂；
  - `证据等级` = 能否给每条记忆/边标注 L0(temporal)/L1(observational)/L2(intervention) 证据等级（见 `CONVENTIONS.md`）。

---

## 1. Agent 环境 / 工具任务（有 状态→动作→结局 三元，可做轨迹复用）

> 选择标准：有可重放的状态转换（同一状态可分叉续跑），结局可程序断言。这是配对 continuation（实验设计 §2.3 的 fork）能落地的前提。

| 数据集（链接已核实） | 出处 · 许可 | 任务与环境 | 状态-动作-结局 | GT 因果/干预 | 服务「轨迹复用」评测（字段映射） | 获取 |
|---|---|---|---|---|---|---|
| **[ALFWorld](https://arxiv.org/abs/2010.03768)** | ICLR 2021；仓库 [alfworld/alfworld](https://github.com/alfworld/alfworld)。论文页无 CC BY 标记 | TextWorld 文本策略 + ALFRED 视觉目标，6 类家庭任务 | **有**：文本状态可重放、动作→观察转移确定 | **无**因果真值；结局=目标状态断言 | `episode`✓（文本状态可序列化做 fork 分叉）；`臂`✓（注入点=首动作前）；`SCM真值`✗（需自建） | 仓库即得；`pip install alfworld`。许可需自行确认（仓库 LICENSE 待核实） |
| **[WebArena](https://arxiv.org/abs/2307.13854)** | 2023（v4 2024）；站点 [webarena.dev](https://webarena.dev/)，仓库 [web-arena](https://github.com/web-arena/web-arena) | 真实网站四域（电商/论坛/协作开发/CMS），GPT-4 最佳 **14.41%** vs 人 **78.24%** | **有**：Docker 镜像快照可回滚、URL/页面状态可重放 | **无**因果真值；结局=功能正确性断言 | `episode`✓（镜像快照版本化支持重放）；`臂`✓；`SCM真值`✗ | 需自建镜像（Docker）；成本高。许可待核实 |
| **[WebShop](https://arxiv.org/abs/2207.01206)** | 2022；**论文 CC BY 4.0**；仓库 [princeton-nlp/WebShop](https://github.com/princeton-nlp/WebShop) | 电商模拟：1.18M 商品、12,087 指令，搜索/定制/购买；最佳 **29%** vs 人 **59%** | **有**：回合制 web 状态可重放 | **无**因果真值；结局=购买正确商品 | `episode`✓；`臂`✓；`SCM真值`✗ | `git clone` 仓库；带 1.6k 人类演示。数据许可待核实 |
| **[τ-bench](https://arxiv.org/abs/2406.12045)** | 2024；**论文 CC BY 4.0**；仓库 [sierra-research/tau-bench](https://github.com/sierra-research/tau-bench) | 零售/航空两域，工具-智能体-用户对话；gpt-4o <50%，零售 pass⁸<25% | **有**：数据库终态 + 注释目标态可比对（最强终态断言） | **无**因果真值；结局=DB 终态断言 + passᵏ | `episode`✓（DB 状态可快照）；`臂`✓；**passᵏ 作稳定性次指标**（实验设计 §7.2 已用） | 仓库即得，需 OpenAI/兼容 API。许可待核实 |
| **[AppWorld](https://arxiv.org/abs/2407.18901)** | ACL 2024；**论文 CC BY 4.0**；仓库 [StonyBrookNLP/AppWorld](https://github.com/StonyBrookNLP/AppWorld) | 9 应用、457 API、750 任务，交互式代码生成；GPT-4o 约 **49%**（normal）/ **30%**（challenge） | **有**：AppWorld Engine 状态 + 状态单测断言 | **无**因果真值；结局=状态单测（含 collateral damage 检查） | `episode`✓；`臂`✓；`SCM真值`✗ | 仓库即得，需自建环境。许可待核实 |
| **[SWE-bench / SWE-bench Verified](https://arxiv.org/abs/2310.06770)** | ICLR 2024；**论文 CC BY 4.0**；仓库 [princeton-nlp/SWE-bench](https://github.com/princeton-nlp/SWE-bench) | 2,294 个真实 GitHub issue（12 仓库），改代码过隐藏单测；Claude 2 仅 **1.96%** | **有**：仓库基线快照 + 单测可重放 | **无**因果真值；结局=单测通过 | `episode`✓（代码 diff 轨迹）；`臂`✓；`SCM真值`✗；**CICL 已用其 50 实例做文件定位**（10 笔记） | 仓库即得；Verified 子集为 2024 官方人工验证集（精确实例数待核实） |
| **[ToolLLM / ToolEval（ToolBench）](https://arxiv.org/abs/2307.16789)** | 2023；仓库 [OpenBMB/ToolBench](https://github.com/OpenBMB/ToolBench) | 16,464 真实 API（49 类），单/多工具指令 + 求解路径标注；ToolEval 自动评估 | **部分**：API 调用链有求解路径标注，但真实 API 状态不可完全重放 | **无**因果真值；结局=ToolEval 通过/最终答案 | `episode`~（API 调用序列可作轨迹）；`臂`✓；`SCM真值`✗ | 仓库 + HF 数据；需自搭 API 服务。许可待核实 |
| **[GAIA](https://arxiv.org/abs/2311.12983)** | 2023；[HuggingFace gaia-benchmark](https://huggingface.co/datasets/gaia-benchmark/GAIA) | 466 题，需 web 浏览/多模态/工具；人 **92%** vs GPT-4+插件 **15%** | **部分**：问题答案式，过程开放、结局唯一 | **无**因果真值；结局=精确答案匹配 | `episode`~（工具调用轨迹可记）；`臂`~；`SCM真值`✗ | HF 数据集（test 答案经 leaderboard 保留）；需注册/同意条款 |
| **[AgentBench](https://arxiv.org/abs/2308.03688)** | ICLR 2024；**论文 CC BY 4.0**；仓库 [THUDM/AgentBench](https://github.com/THUDM/AgentBench) | 8 环境（OS/DB/KG/卡牌/迷宫/家居/web/购物） | **有**：各环境自带终态断言 | **无**因果真值 | `episode`✓；`臂`✓；`SCM真值`✗ | 仓库即得。许可待核实 |
| **[OSWorld](https://arxiv.org/abs/2404.07972)** | 2024；**论文 CC BY 4.0**；仓库 [xlang-ai/OSWorld](https://github.com/xlang-ai/OSWorld) | 369 个真实桌面任务（Ubuntu/Win/macOS），人 **72.36%** vs 最佳 **12.24%** | **有**：VM 快照 + 初始态配置 + 执行脚本 | **无**因果真值 | `episode`✓（VM 快照重放）；`臂`✓；`SCM真值`✗ | 仓库即得；需 VM，成本最高（实验设计表 7-2 已列） |
| **[Windows Agent Arena](https://arxiv.org/abs/2409.08264)** | 2024；仓库 [microsoft/WindowsAgentArena](https://github.com/microsoft/WindowsAgentArena) | 150+ Windows 任务（多模态 OS agent）；Navi **19.5%** vs 人 **74.5%** | **有**：真实 Windows OS + Azure 并行可重放 | **无**因果真值 | `episode`✓；`臂`✓；`SCM真值`✗ | 仓库即得，需 Azure 订阅。许可待核实 |

**本类小结**：均为「有状态转换、无因果真值」的行为层基准——正好是配对 continuation（fork 续跑）的舞台；因果真值必须由我们自建（合成 SCM 或自标干预协议），这是它与 §3/§4 的分工。

---

## 2. Agent 长期记忆评测（记忆复用/检索是否真正驱动行为）

> 选择标准：记忆来自历史会话/轨迹，结局依赖「检索到正确记忆」；可用来检验「检索命中 ≠ 被采用 ≠ 有效」（10 笔记 §4 的区分）。注意：除 Causal-LoCoMo（见 §3）外，本类**普遍无因果真值**，只能测相关性/有效性，不能直接验证据等级。

| 数据集（链接已核实） | 出处 · 许可 | 任务与环境 | 状态-动作-结局 | GT 因果/干预 | 服务「轨迹复用」评测（字段映射） | 获取 |
|---|---|---|---|---|---|---|
| **[LoCoMo](https://arxiv.org/abs/2402.17753)** | ACL 2024；仓库 [snap-research/locomo](https://github.com/snap-research/locomo) | 极长对话记忆：300 turns / 9K tokens 均、最长 35 会话；QA + 事件摘要 + 多模态生成 | **部分**：会话历史可重放，结局=QA 准确率（官方 F1） | **无**因果真值 | `episode`~（会话→提问→答案）；`臂`✓（注入检索记忆）；`SCM真值`✗；**CMP 在此测记忆效用不可识别率 67%**（10 笔记） | 仓库即得（数据集在 repo/HF）；下载简单。许可待核实 |
| **[LongMemEval](https://arxiv.org/abs/2410.10813)** | ICLR 2025；仓库 [xiaowu0162/LongMemEval](https://github.com/xiaowu0162/LongMemEval) | 500 题 × 5 记忆能力（抽取/多会话/时序/更新/弃答），可自由扩展历史 | **部分**：聊天历史可重放，结局=QA 准确率 | **无**因果真值 | `episode`~；`臂`✓；`SCM真值`✗；**CMP 在此测记忆效用不可识别率 54%**（10 笔记） | 仓库即得，下载简单。许可待核实 |
| **[LongMemEval-V2 (LME-V2)](https://arxiv.org/abs/2605.12493)** | 2026（Work in Progress）；**CC BY 4.0**（HF 页）；仓库 [xiaowu0162/LongMemEval-V2](https://github.com/xiaowu0162/LongMemEval-V2) | 451 题 × 5 能力（状态回忆/动态跟踪/工作流/环境陷阱/前提意识），500 轨迹、115M token；AgentRunbook-C **72.5%** vs 最强 RAG **48.5%** | **有**：web agent 轨迹历史可重放，结局=证据检索后 QA | **无**因果真值（但含「环境经验内化」语义，接近轨迹复用） | `episode`✓（轨迹历史→问题→答案）；`臂`✓；`SCM真值`✗；**最贴合「从轨迹提炼可复用经验」的非因果基准** | 仓库即得（含 LME-V2-Small 100 轨迹 / Medium 500 轨迹）。许可待核实 |
| **[MemoryBank](https://arxiv.org/abs/2305.10250)** | 2023；仓库 [zhongwanjun/MemoryBank-SiliconFriend](https://github.com/zhongwanjun/MemoryBank-SiliconFriend) | 长期陪伴对话（SiliconFriend），Ebbinghaus 遗忘曲线更新记忆 | **部分**：对话历史可重放，结局=定性+模拟对话量化 | **无**因果真值 | `episode`~；`臂`✓（记忆更新/召回策略作对照）；`SCM真值`✗ | 仓库即得。许可待核实 |
| **[Mem0](https://arxiv.org/abs/2504.19413)** | 2025；仓库 [mem0ai/mem0](https://github.com/mem0ai/mem0) | 生产级记忆框架；LoCoMo 上 LLM-judge 相对 OpenAI **+26%**、图变体 **+2%**、p95 延迟 **−91%**、token **−90%** | **部分**：对话记忆抽取/整合/检索，结局=LLM-judge QA | **无**因果真值（11 笔记已评：LLM-judge 主判据） | `episode`~；`臂`✓（作「图记忆/框架」基线）；`SCM真值`✗ | `pip install mem0ai`；仓库即得。许可待核实 |
| **[HippoRAG](https://arxiv.org/abs/2405.14831)** | NeurIPS 2024；仓库 [OSU-NLP-Group/HippoRAG](https://github.com/OSU-NLP-Group/HippoRAG) | 知识关联多跳 QA：KG + PageRank，较 SOTA RAG **+20%**、便宜 **10–30×** | **部分**：语料建 KG、查询检索，结局=QA | **无**因果真值（图增益限于知识关联，11 笔记已评） | `episode`~；`臂`✓（图检索基线）；`SCM真值`✗ | 仓库即得。许可待核实 |
| **[GraphRAG](https://arxiv.org/abs/2404.16130)** | 2024；仓库 [microsoft/graphrag](https://github.com/microsoft/graphrag) | 实体图 + 社区摘要的全局 sensemaking（1M token 级） | **部分**：文档→图→社区摘要，结局=问答质量 | **无**因果真值（LLM-judged 胜率，11 笔记已评） | `episode`~；`臂`✓（图/摘要基线）；`SCM真值`✗ | `pip install graphrag`；仓库即得。许可待核实 |
| **[AgentMemRec](https://arxiv.org/abs/2610.34673)** | 2026；仓库见论文页（待核实） | 把记忆形式化为预算化 slate 推荐；LongMemEval 超 A-Mem/HippoRAG2 等 **10–31 点**，服务成本 **3.2×** 更低 | **部分**：多会话 QA，结局=准确率 | **无**因果真值（但「完整性分解」把检索质量与内容质量分开） | `episode`~；`臂`✓（**非因果强基线**，SCM 臂必须打平它）；`SCM真值`✗ | 待核实（论文未给 repo 链接） |

**本类小结**：唯一有「因果效用标注」的是 Causal-LoCoMo（见 §3），本类其余是「记忆检索是否驱动行为」的**相关性**舞台。对我们最重要的用途：把 LoCoMo/LongMemEval(-V2) 作为 SCM 记忆臂的**非因果对照场地**，并检验「检索命中→被采用→有效」三层（10 笔记的 CMP/MemCredit/AgentMemRec 均已在此类基准上给出基线数字）。

---

## 3. 因果专用（有 ground-truth 因果结构或干预协议，可验证据等级）

> 选择标准：能提供 **SCM 真值 / 干预协议 / 因果效用标注**，用于给我们的「边证据等级（L0/L1/L2）」和「机制 vs 伪相关」提供金标准。

| 数据集（链接已核实） | 出处 · 许可 | 任务与环境 | 状态-动作-结局 | GT 因果/干预 | 服务「轨迹复用」评测（字段映射） | 获取 |
|---|---|---|---|---|---|---|
| **[Causal-LoCoMo（CMI 基准）](https://arxiv.org/abs/2605.17641)** | 2026；构造代码 [Saksham4796/causal-memory-intervention](https://github.com/Saksham4796/causal-memory-intervention) | 长会话派生：每例含用户请求 + 结构化记忆库 + **有用/无关/有害记忆** + 因果效用标注 | **有**：记忆库→注入→答案 | **有**：因果效用标注协议（controlled intervention 选记忆）；对 useful/irrelevant/harmful 有标注 | `episode`✓；`臂`✓（vector/graph/reflection/summary/full-history/no-memory 六基线已对齐）；`SCM真值`~（记忆级效用真值，非图真值）；`证据等级`✓（harmful/useful 标注即最低干预证据） | 构造代码开源（可复现标注协议）；基准数据释放状态待核实 |
| **[CausalBench-Seq（Trivium 基准）](https://arxiv.org/abs/2606.04421)** | 2026；代码释放**待核实** | 合成 episode 流（500 episodes × 20 seeds）读因果结构：误识别 episode 数 7.8±2.9/seed | **有**：episode 流有隐 SCM，结局可读出结构 | **有**：硬结构读出（含观察等价混杂 + 变更点），结局导向控制器全程误识别 | `episode`✓（正是「episode+SCM 真值」）；`SCM真值`✓；`臂`✓（探针预算 vs 结局导向）；`证据等级`✓（可测「结局归零≠模型正确」） | 生成器随 Trivium 发布？**待核实**（论文摘要未给 repo） |
| **[Corr2Cause](https://arxiv.org/abs/2306.05836)** | ICLR 2024；数据 [HF causalnlp/corr2cause](https://huggingface.co/datasets/causalnlp/corr2cause)；代码 [causalNLP/corr2cause](https://github.com/causalNLP/corr2cause) | 200K+ 样本：从相关陈述判因果方向；17 LLM 近随机；OOD（改名/改述）坍缩 | **部分**：文本输入→方向判定（无轨迹） | **有**：因果方向真值 + 生成协议（可复现 OOD 扰动） | `SCM真值`~（边方向真值）；`臂`✗（非轨迹）；**用途=验证「机制兼容但表面不同」的留出任务**（OOD 扰动） | HF 一键下载；仓库即得。许可待核实 |
| **[CLadder](https://arxiv.org/abs/2312.04350)** | NeurIPS 2023；数据 [HF causalNLP/cladder](https://huggingface.co/datasets/causalNLP/cladder)；代码 [causalNLP/cladder](https://github.com/causalNLP/cladder) | 10K 样本，由符号因果引擎生成真值：关联/干预/反事实三层 | **部分**：图+查询→自然语言问答 | **有**：因果图 + 查询真值（三层），oracle 因果引擎 | `SCM真值`✓（**可直接给「证据等级」提供三层 GT**）；`臂`✗（非轨迹）；`证据等级`✓（关联/干预/反事实天然分层） | HF 一键下载。许可待核实 |
| **[Webis-CausalQA-22](https://aclanthology.org/2022.coling-1.291/)** | COLING 2022；**CC BY 4.0**；数据 [Zenodo 7476615](https://zenodo.org/records/7476615) | 1.1M 因果问答对（10 个 QA 数据集抽取），含反事实/hypothetical 类 | **无**轨迹；结局=QA | **无**干预真值（因果问题类型学，非因果结构） | 用途=**向用户澄清提问的问题模板库**（12 笔记 D.4）；`SCM真值`✗ | Zenodo 下载；CC BY 4.0 |
| **[CausaLab](https://arxiv.org/abs/2605.26029)** | 2026；代码释放**待核实** | 合成实验室交互式因果发现：隐 SCM、干预「操纵晶体」、预测留出「反应器晶体」；6 节点纯观测 92% 精度 vs **0.471 全边 F1** | **有**：观测→干预→预测循环 | **有**：随机采样 SCM 真值（图 + 结构方程） | `episode`✓（观测/干预序列）；`SCM真值`✓；`证据等级`✓（**「任务成功≠机制恢复」金标准**）；可作抽图器外部评测台 | 环境发布状态待核实 |
| **[Causal Discovery Bench](https://arxiv.org/abs/2611.09934)** | 2026；代码 [mshen1019/causal-discovery-bench](https://github.com/mshen1019/causal-discovery-bench) | 可配置 SEM 沙箱：6,727 episodes（v2）、13 模型、40 指标 × 7 族；**94.4%** 误差归因实验设计 | **有**：序贯实验设计→干预→估计 | **有**：可配置线性/非线性因果结构 + 资源约束 + 真值 | `episode`✓；`SCM真值`✓；`臂`✓（探针/预算设计对照）；`证据等级`✓ | 仓库即得（合成沙箱，无语义线索）。许可待核实 |
| **[SFC（Sparse Feature Circuits）](https://arxiv.org/abs/2403.19647)** | ICLR 2025；代码 [saprmarks/feature-circuits](https://github.com/saprmarks/feature-circuits) | 模型内因果图发现/编辑（SHIFT）；机制层真值 | **部分**：特征→电路→行为 | **有**：feature-level 因果图（interchange/干预验证） | `SCM真值`✓（**R2 机制层合成真值**，实验设计 E2.1 已用）；`臂`✓（擦除/放缩） | 仓库即得。许可待核实 |
| **[Who&When](https://arxiv.org/abs/2505.00212)** | 2025；代码 [mingyin1/Agents_Failure_Attribution](https://github.com/mingyin1/Agents_Failure_Attribution) | 失败归因：127 个多智能体系统、标注责任 agent + 决定性错误步；最佳 **53.5%**（agent）/ **14.2%**（step） | **有**：失败轨迹→归因标签 | **有**：注入点构造的真值（责任 agent/步由注入而非人判） | `episode`✓（失败轨迹）；`SCM真值`~（**归因金标准**，非图真值）；**CAR 在此测 judge 归因 ~14%**（10 笔记 §5.1） | 仓库即得。许可待核实 |
| **[JointCoreBench](https://arxiv.org/abs/2610.23266)** | 2026；代码释放**待核实** | 9 交互族 × 6 工作流域、6,912 精确条件、充分集 oracle；100.0% 恢复最小代价充分集 | **有**：记忆集→决策→结局 | **有**：**精确充分集 oracle**（联合必要/冗余证据真值） | `SCM真值`~（充分集真值）；`臂`✓；`证据等级`~（测联合必要证据，逐条排序漏掉的部分） | 待核实（论文摘要未给 repo） |

**本类小结**：只有本类能提供 `SCM真值`/`干预协议`/`充分集 oracle`。CLadder/Corr2Cause 适合**边证据等级校验**（无轨迹）；Causal-LoCoMo/CausalBench-Seq/CausaLab/Causal-Discovery-Bench 适合**轨迹级 SCM 真值**；SFC 是机制层（R2）真值；Who&When/JointCoreBench 是**归因/充分集**金标准。

---

## 4. 合成 SCM / 因果发现真值（供 seed 生成器对标）

> 本文重点标注：哪些公开了**可复现的合成 SCM 生成协议**（变量数、入度、样本量、噪声），供 `test/benchmark` 的种子化生成器对齐（实验设计 E2.1 自造 SCM：n∈{8,16,32}、平均入度 2、变量离散化、按拓扑序采样）。

| 来源（链接已核实） | 出处 · 许可 | 生成协议（变量/入度/噪声/样本） | GT 类型 | 对我们的用途 | 获取 |
|---|---|---|---|---|---|
| **[NOTEARS](https://arxiv.org/abs/1803.01422)** | NIPS 2018；代码 [xunzheng/notears](https://github.com/xunzheng/notears) | **Erdős–Rényi (ER1/ER2/ER4，期望边 1/2/4×p) 与 scale-free (SF) 随机 DAG** + 线性 SEM（等方差高斯/指数/Gumbel 噪声）；这是因果发现领域**最标准的合成协议** | 已知 DAG + 结构方程 | 我们生成器的**基准协议**：ER/SF 图族 + 线性/非线性 SEM + 噪声族，直接对齐 E2.1 | 仓库即得（含 `utils` 生成器）。许可待核实 |
| **[causal-learn](https://arxiv.org/abs/2307.16405)** | JMLR 2024；仓库 [py-why/causal-learn](https://github.com/py-why/causal-learn) | 提供图生成 + 数据模拟 API（PC/FCI/GES 等全套因果发现方法） | 已知图 | 用其 `generate_linear_data` / 图生成器快速产 seed 数据 | `pip install causal-learn`。许可待核实 |
| **[gCastle](https://arxiv.org/abs/2111.15155)** | 技术报告；**Apache-2.0**（摘要明示）；仓库 [huawei-noah/trustworthyAI/tree/main/gCastle](https://github.com/huawei-noah/trustworthyAI/tree/main/gCastle) | 内置合成数据集生成 + 结构学习 + 图评估 | 已知图 | 「生成数据→学结构→评估图」完整工具链，可作生成器对标与恢复率评估 | 仓库即得（Apache-2.0，无许可障碍） |
| **[bnlearn / BNRepository](https://www.bnlearn.com/bnrepository/)** | CRAN 包 bnlearn（**GPL ≥2**）；仓库 [www.bnlearn.com/bnrepository](https://www.bnlearn.com/bnrepository/) | 黄金标准真实贝叶斯网络（离散 DAG）+ `random.graph` 随机图生成 | 已知真实 DAG | 用其**真实网络**作非合成对照，检验恢复率在真实结构上是否成立 | bnlearn.com 下载（GPL ≥2） |
| **CMI / Causal-LoCoMo 构造代码** | 见 §3 | 从长会话派生「有用/无关/有害」记忆 + 因果效用标注协议 | 记忆级效用真值 | 我们「episode + SCM 真值 + 臂分配」的**最近可复现模板** | [Saksham4796/causal-memory-intervention](https://github.com/Saksham4796/causal-memory-intervention) |
| **CausaLab / Causal-Discovery-Bench 生成器** | 见 §3 | 随机采样 SCM（CausaLab）/ 可配置线性·非线性 SEM + 资源约束（CDB） | 图 + 结构方程真值 | 作为「交互式因果发现」评测台，反哺我们 do() 探针设计 | 见 §3（CDB 仓库已开源；CausaLab 待核实） |

**本类小结**：生成协议可复现且无许可障碍的首选是 **gCastle（Apache-2.0）** 与 **NOTEARS 的 ER/SF 协议**（领域标准）；causal-learn 提供现成生成器 API；bnlearn/BNRepository 提供真实 DAG 作非合成对照。我们 `test/benchmark` 的种子化生成器应显式声明采用 ER/SF 图族 + 线性/非线性 SEM + 等方差/异方差噪声，并对齐 NOTEARS 的 `ER1/ER2/ER4/SF` 命名，便于与文献恢复率直接可比。

---

## 5. 可落地优先级清单（无许可障碍、能直接下采样做 pilot 的排前）

1. **ALFWorld** — 文本化、状态可重放、有 unseen 留出 split、单机可跑；是配对 continuation + 轨迹复用 pilot 的最低成本首选。
2. **τ-bench** — 数据库终态程序断言（V1 验证器）+ passᵏ，最贴合「结局可程序判定」的复用评测；零售域可先下采样。
3. **CLadder** — 关联/干预/反事实三层符号真值，直接给 SCM 边提供证据等级 GT，HF 一键、零环境成本。
4. **Corr2Cause** — 200K+ 纯因果推断样本 + 官方 OOD（改名/改述）扰动，可做「机制兼容但表面不同」的留出任务，HF 一键。
5. **Causal-LoCoMo（CMI 基准）** — 有用/无关/有害记忆 + 因果效用标注协议，与本项目「episode+SCM 真值+臂分配」同构度最高，构造代码已开源。
6. （并列）**LoCoMo / LongMemEval** — 下载简单、官方 F1 验证器、300 turns 会话可下采样；作为 SCM 记忆臂的**非因果对照场地**（且 CMP/AgentMemRec 已在此给出可直比的基线数字）。

> 说明：以上「无许可障碍」仅指**获取成本低 / 论文或数据标注了宽松许可**；每个仓库的 LICENSE 仍须**下载前自行确认**（见 §0）。

---

## 6. 与既有 docs 的差异说明（本文件新增了什么）

1. **新增条目（既有 docs 未覆盖）**：ToolEval/ToolBench、GAIA、Windows Agent Arena、MemoryBank、LongMemEval-V2、Who&When（含独立出处 [2505.00212](https://arxiv.org/abs/2505.00212)）、以及**整节 §4 合成 SCM 真值（NOTEARS / causal-learn / gCastle / bnlearn·BNRepository）**——§4 是全新一类，直接服务实验设计 E2.1 的「种子化生成器对齐」。
2. **为所有已引用项补「获取 + 许可 + 字段映射」**：`experiment-design.md` §7.1 只给了「基准 + 验证器 + 规模」三列；本文件为 ALFWorld/WebArena/WebShop/τ-bench/AppWorld/SWE-bench/AgentBench/OSWorld/LoCoMo/Causal-LoCoMo/CausalBench-Seq/Corr2Cause/CLadder/CausalQA-22/CausaLab/Causal-Discovery-Bench/SFC/JointCoreBench 逐项补了**状态-动作-结局 / GT 因果 / 臂映射 / 证据等级 / 获取命令**五列。
3. **编号勘误**：LoCoMo 正确 arXiv 编号为 [2402.17753](https://arxiv.org/abs/2402.17753)（既有 docs 未给出编号；本次曾误试 2408.03172，已排除）。
4. **许可口径收紧**：既有 docs 大多未区分「论文许可」与「代码/数据许可」。本文件明确：论文许可以 arXiv/ACL Anthology 页面标记为准；**仓库 LICENSE 一律待核实**（除 gCastle Apache-2.0、bnlearn GPL≥2 等已核实项）。
5. **新增「证据等级」映射列**：把 CLadder 的三层、Who&When 的注入真值、Causal-LoCoMo 的有害记忆标注，显式映射到 `CONVENTIONS.md` 的 L0/L1/L2 证据等级，这是既有 docs 未做、但对我们「边证据分级」纪律最有用的一步。

---

## 7. 待核实清单（未核实到原文的数字 / 链接 / 许可）

1. **各仓库 LICENSE**（alfworld/web-arena/WebShop/tau-bench/AppWorld/SWE-bench/ToolBench/AgentBench/OSWorld/WindowsAgentArena/locomo/LongMemEval(-V2)/MemoryBank/mem0/HippoRAG/graphrag/causalnlp/feature-circuits/Agents_Failure_Attribution/causal-learn/notears 等）——本次未逐个打开 GitHub LICENSE 文件，下载前须自行确认。
2. **SWE-bench Verified 的精确实例数**（常被引为 500，但未在本文核实到官方原文）。
3. **Causal-LoCoMo 基准数据是否单独发布**——CMI 论文摘要只承诺「构造代码 + 实验管线」开源，基准数据释放状态待核实。
4. **Trivium（CausalBench-Seq）与 CausaLab、JointCoreBench 的代码/数据是否公开**——三篇摘要均未给 repo 链接，待核实。
5. **AgentMemRec 的官方仓库**——摘要未给 repo 链接，待核实。
6. **LongMemEval-V2 的 CC BY 4.0**——来自 HuggingFace 论文页标注（二手），未直接打开其仓库 LICENSE 确认。
7. **NOTEARS 生成协议的具体超参**（等方差/异方差、样本量 n、非线性函数族）——本文件只给「ER/SF 图族 + 线性 SEM」的定性描述，精确数值需读 NOTEARS 论文正文/代码，本文未逐字核对。
8. **GAIA 的 test 集获取方式**——需 HuggingFace 注册/同意条款，具体门槛（gated 与否）未在本文核实。
9. **Mem0/HippoRAG/GraphRAG 等「生产级框架」的评测数字**——引自既有 docs（11 笔记）的摘要口径，本文未重新逐字核对其原始表格。

---

### 附：本文核实方法备注

- **Category 1 全部 arXiv 标题**：`web_fetch` 打开 `arxiv.org/abs/…` 页面，HTTP 200，标题/作者/摘要一致。
- **其余 arXiv 标题**：`web_fetch` 打开 `export.arxiv.org/api/query?id_list=…`（Atom 结果含 title/summary/authors），HTTP 200，标题一致。
- **CausalQA-22**：`web_fetch` 打开 ACL Anthology 页，标题一致，CC BY 4.0。
- **gCastle Apache-2.0、bnlearn GPL≥2、LoCoMo/LongMemEval-V2/Who&When 编号**：经 `web_search` + 上述 API 交叉核实。
