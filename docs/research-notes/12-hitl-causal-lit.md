# 人类在环因果发现与机制迁移文献

> 口径与 `06-causal-ai.md` / `09-causal-activation.md` 一致：严格区分「论文原文做法/结论」与「对本设计的推断」，推断不声称复刻论文。
> 核验日期：2026-11-29。所有 arXiv 链接均经 `web_fetch` 逐条核实（HTTP 200 且标题/作者一致）；非 arXiv 条目（AAAI/PNAS/UAI/KBS/COLING/IJCAI/TVCG/Zenodo）均经出版社页面或 dblp/ACL Anthology 核实。凡数字未能回到论文原文的，一律标「待核实」。
> 服务对象：本课题「因果提取驱动的智能体能力模块激活」中的人机接口设计——**人类反馈为主权重构建/修改因果图、环境相似度选择可复用因果机制、支持向用户提问以澄清客观因果**。

---

## 0. 三条设计问题与文献结论速览

1. **人类反馈能不能当因果图的主权重？** 能，但只限于「边存在性/方向」的**裁决**环节：统计法无 LLM 辅助时边错误 5/18（≈28%），人类+LLM 辅助决策降到 1/18（≈5%）（CausalChat）；而 LLM 自己构图的全边 F1 只有 0.471（CausaLab）、Corr2Cause 上 GPT-4 F1 29.08 接近随机（20.38）。**构图/裁决可以以人为主，但候选生成不该以人为主。**
2. **环境相似度能否支持复用因果机制？** 能，但相似度必须定义在**因果结构差异**（S-变量）上，而非文本/嵌入相似度：transportability 理论（Pearl & Bareinboim 2011 等）给出正式条件；LLM Agent 的跨域 RL 实验直接显示「文本级相似度不是主要因素」（Sokoban→SciWorld 优于 ALFWorld→SciWorld，2601.18217）；WILDS 显示 ERM 在 FMoW-wilds 上从 ID 59.3 掉到 OOD 33.7（macro F1）。
3. **向用户提问澄清客观因果有没有先例？** 有成熟机制但无现成「因果澄清问答」基准：主动选边提问有信息增益准则与紧预算保证（CaPE、Choo et al. 2023、Tong & Koller 2001、ABCD-Strategy）；机器提问的交互先例是 CausalChat 的递归探测对话；通用澄清提问（ClariQ）存在但非因果专用——**本课题需自行定义提问协议**。

---

## A. 人类在环的因果发现 / 因果结构学习

### A1 交互式因果发现与专家查询（active learning / query-by-expert）

**A1.1** [Active causal structure learning with advice](https://arxiv.org/abs/2305.19588)（Choo, Gouleakis, Bhattacharyya, ICML 2023，arXiv:2305.19588，已核实）
- 方法：把「一张疑似真实图的 advice DAG」交给主动结构学习算法，在最小化干预次数的同时利用建议；属 algorithms-with-predictions 范式。
- 客观结论：当 advice 与真图 G\* 的距离为 ψ 时，干预代价 ≤ O(max{1, log ψ}) × 验证 G\* 的代价；ψ=0（建议完全正确）时退化为纯验证，且坏建议下仍保持与无建议最优相同的近似比（理论结果，无数据集实验数字）。
- 设计决定：**直接支撑「用户/LLM 提出的图先当建议、不当事实」**。我们的因果图修改流程可按「建议→最小代价验证」组织：反馈越接近现状（ψ 小），采纳成本越低；把人类反馈建模为 advice 而非 ground truth 是安全且可证明的。

**A1.2** [Causal Preference Elicitation](https://arxiv.org/abs/2602.01483)（Bonilla, Zhao, Steinberg, ICML 2026，arXiv:2602.01483，已核实）
- 方法：专家在环因果发现的贝叶斯框架：对任意识别后验做粒子近似，把带噪专家判断建模为「边不存在/存在方向 A/存在方向 B」三值似然，用**期望信息增益（EIG）**主动选边提问。
- 客观结论：合成图、蛋白信号（Sachs）与人类基因扰动基准上，紧查询预算下后验集中更快、有向效应恢复更好（具体查询数/精度数字待核实）。
- 设计决定：**「问哪条边」= 期望信息增益最大的边**，直接可作本课题提问策略；三值提问（不存在/A→B/B→A）比开放式提问更适合对话；「专家回答有噪声」是默认建模，不是例外。

**A1.3** [Expert-in-the-loop causal discovery: iterative model refinement using expert knowledge](https://dl.acm.org/doi/10.5555/3762387.3762396)（Ankan & Textor, UAI 2025，pp.172–183，dblp 已核实）
- 方法：混合迭代结构学习——数据驱动算法给出初始模型，专家逐轮精化；实现含 GUI，并用 LLM 充当领域专家做 proof-of-concept。
- 客观结论：证明交互式模型精化管线可行（proof-of-concept 性质；量化对比数字待核实）。
- 设计决定：**「算法提议→人修改→再学习」的迭代闭环是被正式发表的交互范式**，本课题的「人类反馈为主权重修改因果图」与其同构；其把 LLM 当"模拟专家"亦验证了「LLM 建议只能走专家通道、不能直接进图」的分权设计。

**A1.4** [Causal discovery using dynamically requested knowledge](https://www.sciencedirect.com/science/article/pii/S0950705125002321)（Knowledge-Based Systems, 2025，DOI 10.1016/j.knosys.2025.113185，页面已核实）
- 方法：以 Tabu 结构学习为基础，当最高分边改动触发 `IsKnowledgeRequired` 时**动态向人类请求确认**（`HumanSaysChangeIsCorrect`），实现按需主动学习。
- 客观结论：交互式请求知识嵌入现有打分搜索框架（对比数字待核实）。
- 设计决定：**「只在最不确定的改动上问人」是成本可控的关键**——本课题应把提问预算集中在 LLM 与统计证据冲突最大的边上，而非逐边确认。

**A1.5** [Active Structure Learning of Causal DAGs via Directed Clique Trees](https://arxiv.org/abs/2011.00641)（Squires et al., NeurIPS 2020，arXiv:2011.00641，已核实）
- 方法：单节点干预下定向 DAG 的两阶段策略（Central Node + directed clique tree 分解）；给出通用下界。
- 客观结论：完全定向任意 DAG 所需干预数 ≥ Σ 各链成分最大团的一半（通用下界）；策略在弦骨架上可达「最优干预数的对数因子」近似（理论结果）。
- 设计决定：**提问（干预）预算的下界由图的团结构决定**——若把「向用户提问」类比为干预，则提问预算应按图结构热点分配，而非平均分配。

**A1.6** [ABCD-Strategy: Budgeted Experimental Design for Targeted Causal Structure Discovery](https://arxiv.org/abs/1902.10347)（Agrawal et al., AISTATS 2019，arXiv:1902.10347，已核实）
- 方法：贝叶斯最优实验设计 + 次模优化，在样本/轮次预算约束下定向发现目标节点相关结构（如全部后代）。
- 客观结论：合成与真实数据上显著优于随机采样基线（具体增益数字待核实）。
- 设计决定：**预算提问应是「定向」的**——只问与当前任务相关的子图（如当前激活模块的前因/后果），不做全图澄清。

### A2 人类因果判断的可靠性（"人类反馈"自身的错误模式）

**A2.1** [Understanding Human Judgments of Causality](https://arxiv.org/abs/1912.08998)（Kazama, Suhara, Bogomolov, Pentland, 2019，arXiv:1912.08998，已核实）
- 方法：MTurk 收集人类因果归属判断，分专家/非专家两组，与不同数据量训练的 CNN 对比。
- 客观结论：人类专家的判断与「在大域内数据上训练的专家 CNN」相似；非专家与「仅用少量指导示例训练的弱 CNN」相似（相似度为定性与表示分析结论，逐项数字待核实）。
- 设计决定：**人类反馈的质量是分级且可校准的**——本课题必须对用户加置信度/专家权重，把"用户说 A→B"编码为带噪声的证据，而非硬约束。

**A2.2** [Belief Miner: A Methodology for Discovering Causal Beliefs and Causal Illusions from General Populations](https://www3.cs.stonybrook.edu/~mueller/research/pages/BeliefMiner/)（Salim, Hoque, Mueller, VAI Lab，页面已核实）
- 方法：众包界面收集大众对气候变暖的因果网络，与基于气候科学的专家参考网络对比。
- 客观结论：101 名 MTurk/Prolific 工人构建了各自因果网络，对比发现系统性「因果错觉」（与专家网络的一致率具体数字待核实）。
- 设计决定：**「人类反馈」不等于「专家反馈」**——大众反馈含可预测的幻觉模式，必须靠与专家参考/统计证据的对冲来检测（本课题的"澄清提问"即是检测手段）。

**A2.3** [Causal Discovery Should Embrace the Wisdom of the Crowd](https://arxiv.org/abs/2603.02678)（Lin, Wei, Liao, Qian, Huang, 2026，arXiv:2603.02678，已核实）
- 方法：立场/框架论文：把人群因果学习定义为分布式决策问题，给出「引出（elicitation）→建模→聚合→优化」框架，并综述 LLM 增强的知识获取。
- 客观结论：指出单个专家判断「不可避免地partial、biased」，主张从 expert-in-the-loop 转向 crowd-in-the-loop + 聚合（立场性结论；其综述引用的个体实验数字未逐一复核）。
- 设计决定：**单用户反馈要可聚合、可冲突检测**；本课题的"人类反馈为主权重"应实现为「带噪声似然 × 多源聚合」而非单点覆盖。

### A3 LLM 提议 + 人工审核（2024–2026）

**A3.1** [CausalChat: Interactive Causal Model Development and Refinement Using Large Language Models](https://arxiv.org/abs/2410.14146)（Zhang, Kota, Papenhausen, Mueller, IEEE TVCG 2025，arXiv:2410.14146，已核实）
- 方法：可视化分析界面，用户递归探测单变量/变量对，每次探测转成定制 GPT-4 提示，以对话方式构建含潜变量/混杂/中介的因果网。
- 客观结论（用户研究，TVCG 定稿 PDF 核实）：无 LLM 辅助阶段参与者边解析错误率最高（某阶段 7/18≈39% 错误）；基于 BIC 打分的统计法 5/18≈28% 错误；**LLM 辅助的 CausalChat Lite 仅 1/18≈5% 错误**，并成功识别 7 个有效混杂因子与 5 个有效中介、零误报。
- 设计决定：**「LLM 提议+人类决策」组合的错误率（5%）显著低于「纯统计」（28%）与「纯人类」（39%）**——这是"人类为主权重、LLM 为辅助"能拿出的最强实证；且确认了混杂/中介识别恰是人类+LLM 对话式交互的强项。

**A3.2** [No Black Boxes: II-KEA, Knowledge-Enhanced Agentic Causal Discovery](https://aclanthology.org/2025.findings-emnlp.1271/)（Han et al., Findings of EMNLP 2025，pp.23415–23427，已核实）
- 方法：知识增强的 agentic 因果发现框架：个性化知识库 + agentic LLM 做显式因果推理，临床医生通过知识库与提示注入自身知识。
- 客观结论：MIMIC-III/IV 上性能优于基线并具备可交互性（逐项数字待核实；以案例研究为主）。
- 设计决定：**「人类知识走可审计的知识库/提示通道，而非改模型」**——本课题的用户反馈也应走显式图编辑通道，保证可审计（与 06 笔记的可审计原则一致）。

**A3.3** [IRIS: An Iterative and Integrated Framework for Verifiable Causal Discovery in the Absence of Tabular Data](https://aclanthology.org/2025.acl-long.463/)（ACL 2025 Long，已核实）
- 方法：统计算法 + LLM 混合因果发现：统计方法发现新关系、LLM 验证已知关系，支持变量集动态扩张。
- 客观结论：6 个数据集上混合管线取得较好 Precision/Recall/F1（具体数值待核实）。
- 设计决定：**「统计发现、LLM 验证」与我们的「LLM 提议、人类裁决」是同一分权模式的两种实例**；可考虑在本课题中把统计证据作为第三个投票者。

---

## B. 因果机制的跨环境迁移 / 适用性（环境相似度 → 复用机制）

**B.1** [Transportability of Causal and Statistical Relations: A Formal Approach](https://doi.org/10.1609/aaai.v25i1.7861)（Pearl & Bareinboim, AAAI 2011，dblp/ACM 已核实；无可靠 arXiv 条目）
- 方法：正式化「把源环境实验结论搬到目标环境」：引入 S-变量标记源/目标差异，用 do-calculus 给出可搬运（transportable）条件。
- 客观结论：转移许可与否可由图条件判定；P(y|do(x)) 的可搬运性是**可判定**的（形式结论）。
- 设计决定：**「环境相似度」的因果定义 = 环境间差异能否被 S-变量覆盖**。本课题的"环境相似度选择可复用机制"应实现为：图结构相同的子机制 + 显式标记的差异边（S-变量），差异边上的机制不可复用。

**B.2** [External Validity: From Do-Calculus to Transportability Across Populations](https://arxiv.org/abs/1503.01603)（Bareinboim & Pearl, Statistical Science 2014，arXiv:1503.01603 经 archive.org 记录核实；DOI 10.1214/14-STS486）
- 方法：transportability 的综述/体系化：把外部效度问题化为 do-calculus 符号推导；selection diagram 作为人口差异的统一表示。
- 客观结论：跨人群因果效应的外推条件与算法得到系统刻画（形式结论）。
- 设计决定：**selection diagram 是「环境差异」的标准建模语言**——本课题的环境指纹（environment fingerprint）应记录 S-变量分布差异，而非任务描述的文本相似度。

**B.3** [Causal inference and the data-fusion problem](https://www.pnas.org/doi/10.1073/pnas.1510507113)（Bareinboim & Pearl, PNAS 113(27):7345–7352, 2016，页面已核实）
- 方法：数据融合问题（多源观测+实验）的统一图准则；selection diagram 的正式引入者之一。
- 客观结论：给出多源数据下因果效应可辨识的图准则（形式结论）。
- 设计决定：**多个"环境"的观测可以融合，但融合规则由选择图决定**——本课题的多环境记忆（轨迹）融合应显式携带每环境的 S-差异。

**B.4** [General Transportability – Synthesizing Observations and Experiments from Heterogeneous Domains](https://ojs.aaai.org/index.php/AAAI/article/view/6582)（Lee, Correa, Bareinboim, AAAI 2020, pp.10210–10217，已核实；无可靠 arXiv 条目）
- 方法：任意组合观测/实验、跨异质总体的条件效应可辨识性：统一图准则 + 高效 sound-and-complete 算法。
- 客观结论：条件效应何时能从异构数据集合成可唯一判定；不可判定时给出「无 do-calculus 推导 ⇒ 不可能」的完备性证明（形式结论）。
- 设计决定：**「机制能否跨环境复用」是一个可判定的图问题**；本课题的环境相似度评分可以退化为「两个环境选择图之间的差异度量」，比嵌入相似度更有理论据。

**B.5** [Invariant Risk Minimization](https://arxiv.org/abs/1907.02893)（Arjovsky, Bottou, Gulrajani, Lopez-Paz, 2019，arXiv:1907.02893，已核实）
- 方法：学习使「各环境最优分类器一致」的表示，估计不变相关，实现 OOD 泛化。
- 客观结论：理论+实验表明所学不变性与数据的因果结构相关并带来 OOD 泛化（其 ColoredMNIST 具体数值在原文与第三方引用间不一致——ICCV 2023 MAP 表记 IRM OOD 60.3±2.8——**标待核实**）。
- 设计决定：**「可复用」的候选定义 = 跨环境不变的条件分布**；本课题把"机制可复用"操作化为"该边/子图在已知环境中表现不变"（需多环境验证数据，单环境主观判断不构成不变性证据）。

**B.6** [Causal inference using invariant prediction: identification and confidence intervals](https://arxiv.org/abs/1501.01332)（Peters, Bühlmann, Meinshausen, JRSS-B 78(5):947–1012, 2016，arXiv:1501.01332，已核实）
- 方法：ICP——在不同环境（干预设置）下收集预测不变性的模型集合，因果模型以高概率在其中；给出有效置信区间。
- 客观结论：因果预测器集合可辨识（SEM 假设下）；在基因扰动等数据上验证（具体覆盖率/检出率数字待核实）。
- 设计决定：**「不变预测」是可检验的复用判据**——本课题应把「此机制在新环境可复用」建成可证伪假设：复用前检查该机制在最近 K 个环境中的表现是否不变（ICP 式检验），人类反馈只提供候选 S-变量。

**B.7** [Domain adaptation by using causal inference to predict invariant conditional distributions](https://arxiv.org/abs/1707.06422)（Magliacane et al., NeurIPS 2018，arXiv:1707.06422 经引文核实）
- 方法：用因果推断找跨域不变的「因变量的直接原因」子集（ICP 式特征选择），再适配迁移。
- 客观结论：跨域迁移中只用不变条件分布的特征选择优于用全部特征（提升幅度数字待核实）。
- 设计决定：**「环境相似度→特征/机制筛选」有实证先例**；本课题的复用选择器可以只启用"与目标环境共享不变机制"的模块。

**B.8** [Causal Transportability for Visual Recognition](https://arxiv.org/abs/2204.12363)（Mao, Xia, Wang, Wang, Yang, Bareinboim, Vondrick, CVPR 2022，arXiv:2204.12363，已核实）
- 方法：图像分类的 OOD 失败源于「图像↔标签」关联不可搬运；估计切断混杂后的因果效应（以深度表示作代理变量）作为可搬运分类器。
- 客观结论：因果效应跨域不变、关联不不变；方法在域偏移分类上改进泛化（提升幅度数字待核实）。
- 设计决定：**「关联不可复用、因果可复用」的 CV 实证**——本课题的模块激活若建立在相关统计上，换环境即失效；因果图正是「可搬运部分」的显式容器。

**B.9** [WILDS: A Benchmark of in-the-Wild Distribution Shifts](https://arxiv.org/abs/2012.07421)（Koh et al., ICML 2021，arXiv:2012.07421，已核实）
- 方法：10 个真实分布偏移数据集的标准训练 vs OOD 评估。
- 客观结论：标准训练 OOD 显著低于 ID（FMoW-wilds：ERM ID 59.3 vs OOD 33.7 macro F1；iWildCam：ID 46.7 vs OOD 30.6——数字取自 WILDS 2.0 NeurIPS 2023 附录，[链接](https://proceedings.neurips.cc/paper_files/paper/2023/file/5555cc3fb226ed067fa946e35355f938-Supplemental-Conference.pdf)已核实）；现有偏移处理方法仍留大缺口。
- 设计决定：**环境差异真实存在且代价大（宏观 F1 近乎腰斩）**——"环境相似度门控复用"不是锦上添花，而是防灾难性退化；相似度度量的选择直接影响损失上限。

**B.10** [Paying Less Generalization Tax: A Cross-Domain Generalization Study of RL Training for LLM Agents](https://arxiv.org/abs/2601.18217)（Liu et al., 2026，arXiv:2601.18217，已核实）
- 方法：研究 LLM Agent 的 RL 后训练在未知测试域上的泛化；分析环境属性与建模选择的影响。
- 客观结论：与跨域泛化强相关的两个环境轴是**状态信息丰富度**与**规划复杂度**（目标可达性/轨迹长度）；**域现实性与文本级相似度不是主要因素**（简单网格域 Sokoban 迁移到 SciWorld 的泛化强于更"现实"的 ALFWorld）；SFT 预热会损害未见域泛化，RL 期开启逐步思考保持泛化（具体增益数字待核实）。
- 设计决定（重要修正）：**环境相似度不该用文本/外观相似度**，而要用结构化轴（信息丰富度、规划复杂度）+ 因果差异（S-变量）。本课题的"环境相似度选择可复用机制"应以**机制不变性检验 + 结构轴**为主信号，LLM 判断的语义相似度只作弱先验。

---

## C. LLM 的因果推理与因果图抽取能力（"模型相关性为辅"的实证依据）

**C.1** [Causal Reasoning and Large Language Models: Opening a New Frontier for Causality](https://arxiv.org/abs/2305.00050)（Kıcıman, Ness, Sharma, Tan, TMLR 2024，arXiv:2305.00050，已核实）
- 方法：对 LLM 生成因果论证做行为学基准：配对因果发现、反事实推理、事件因果（必要/充分原因）等任务。
- 客观结论：GPT-3.5/4 系算法在配对因果发现 97%（较此前最优 +13 点）、反事实推理 92%（+20 点）、事件因果 86%；但存在**不可预测的失败模式**，且「LLM 完全忽略数据本身」。
- 设计决定：**LLM 擅长"常识型因果候选"，但不可预测地失败**——正好定位为"候选生成器"（辅助权重）；其对数据盲视意味着纯 LLM 提议无法替代来自轨迹/统计的因果证据。

**C.2** [Can Large Language Models Infer Causation from Correlation? (Corr2Cause)](https://arxiv.org/abs/2306.05836)（Jin et al., ICLR 2024，arXiv:2306.05836，已核实）
- 方法：200K+ 样本、17 个 LLM，从相关陈述判定因果方向的纯因果推断基准；另做微调与 OOD（改名/改述）扰动。
- 客观结论：17 个 LLM 表现接近随机；微调后在分布内可达高 F1 但 OOD 坍缩（GPT-4 在 Corr2Cause 的 F1=29.08 vs Random Uniform=20.38——数字取自其后续工作 [2505.18034](https://arxiv.org/abs/2505.18034) 的原文引述）。
- 设计决定：**LLM 的因果推断是脆弱的**——从文本抽取出的边只能当候选，必须有"人类裁决 + 统计校验"两级门控。

**C.3** [CLadder: Assessing Causal Reasoning in Language Models](https://arxiv.org/abs/2312.04350)（Jin et al., NeurIPS 2023，arXiv:2312.04350，已核实）
- 方法：10K 样本，由符号因果推断引擎生成真值（关联/干预/反事实三层），评估 LLM + 专门设计的 CausalCoT。
- 客观结论：GPT-4 无 CausalCoT 62.03% → CausalCoT 70.40%（+8.37 点），随机基线 50%；按梯阶单调下降 83.35 / 67.47 / 62.05（v1.5 主表口径，经两份二手来源 [NLP4DH 2025](https://aclanthology.org/2025.nlp4dh-1.29.pdf) 与[笔记](https://sunfang3.github.io/schoelkopf-causality-notes/notes/2312.04350.html) 交叉确认；原始 PDF 主表未逐字复核）。
- 设计决定：**即便给足 CoT，反事实层也只有 62%**——LLM 建议的边（尤其反事实/干预型）最多只能当候选；反事实相关边应强制走人类确认。

**C.4** [CausalBN-Bench: A Comprehensive Benchmark for Causal Learning Capability of LLMs](https://arxiv.org/abs/2404.06349)（Zhou, Wu, Wu, Feng, Tan, IEEE TAI，arXiv:2404.06349，已核实；v1 题名为 *CausalBench: A Comprehensive Benchmark for Causal Learning Capability of LLMs*，即用户所指 CausalBench）
- 方法：19 个主流 LLM 与经典因果学习算法的对比基准：相关/因果骨架/因果方向三任务，含背景知识与训练数据注入提示。
- 客观结论：闭源 LLM 在简单因果关系上有潜力，但在 **>50 节点网络上显著落后于经典算法**；**v-结构（collider）是 LLM 的软肋，链式结构（尤其长链）是强项**；LLM 通过实体语义关联而非数值分布理解因果（具体 F1 数值待核实）。
- 设计决定：**「模型相关性为辅」的边界清晰化**——LLM 候选只在大图局部（链式、常识）可信；collider 判断和规模性构图必须交给统计方法+人类。

**C.5** [Structured Thinking Matters: Improving LLMs Generalization in Causal Inference Tasks](https://arxiv.org/abs/2505.18034)（Sun, Nogueira, Silva, 2025，arXiv:2505.18034，已核实）
- 方法：让 LLM 先把相关前提编码成结构化知识图再回答因果查询。
- 客观结论：Qwen3-32B 在 Corr2Cause 测试子集上 F1 从 32.71 → 48.26（相对 +47.5%）；并引述 RoBERTa-Large 微调可达 95% 但仅限分布内。
- 设计决定：**中间图表示显著提升 LLM 因果推理**——本课题应把"当前任务因果图"显式注入 LLM 推理上下文；同时说明：LLM 内部不显式构图时其因果能力被系统性浪费。

**C.6** [Externalized CPDAG Summaries Improve LLM Causal Deduction](https://arxiv.org/abs/2609.31071)（Sun et al., NeurIPS 2026，arXiv:2609.31071，已核实）
- 方法：两轮 Structured Thinking：LLM 先按受约束 schema 总结 CPDAG（观测数据的等价类摘要），再对照该摘要判定因果主张。
- 客观结论：Qwen3.5-27B 从 77.5 → 86.5 F1（三种子均值，相对显式 PC 指令基线）；**替换为参考 CPDAG 后显示：多数剩余错误来自"构图"而非"读图"**；"中间表示本身必须可信"。
- 设计决定（本课题最强支撑之一）：**LLM 读图远强于构图**——图权归人类/统计，图上推理可交给 LLM；本课题的"因果提取→图→激活"管线中，图是最稀缺、最该由人类反馈守护的资产。

**C.7** [CausaLab: A Scalable Environment for Interactive Causal Discovery Toward AI Scientists](https://arxiv.org/abs/2605.26029)（Yang et al., 2026，arXiv:2605.26029，已核实）
- 方法：LLM Agent 在合成实验室里做干预式因果发现（隐 SCM），同时评估预测准确率与机制恢复保真度。
- 客观结论：纯观测 6 节点设定下 **GPT-5.2-high 任务准确率 92% 但全边 F1 仅 0.471**；观测+干预混合提升结构保真；纯干预仍难；过早停止是主要弱点，一致性验证可缓解。
- 设计决定：**"会预测 ≠ 会构图"的最直接数字**——即便最前沿模型，自己抽出的图近半错误。黑箱阶段的"模型相关性"只能做弱先验，人类反馈为主权重的图编辑是必要结构。

**C.8** [The 14-Step FOSS Gate: Deterministic Validation for Reliable LLM-Based Causal Knowledge Extraction](https://zenodo.org/records/18385710)（NeurIPS 2026，Zenodo 页面已核实）
- 方法：14 步确定性校验门，在 LLM 因果三元组抽取后做无模型的逐条验证。
- 客观结论：随机 50 三元组人工标注样本上达到 **88% 精确率**（同时保留文档级抽取规模）。
- 设计决定：**"抽取后校验"可把 LLM 构图精确率提到 88% 量级，但仍非 100%**——校验门是"候选→图"的必要闸门，且剩余 12% 错误只能靠人类裁决兜底。

---

## D. 交互式因果问答 / 向用户提问的设计先例

**D.1** [Active learning for structure in Bayesian networks](https://www.ijcai.org/Proceedings/01/IJCAI-2001-k.pdf)（Tong & Koller, IJCAI 2001，会议 PDF 已核实）
- 方法：贝叶斯网络结构主动学习：按**期望后验信息增益**选择干预查询；给出查询后可解析更新的变量集合（updateable variables）。
- 客观结论：理论刻画了哪些查询有信息量、如何高效更新后验（经典形式结论）。
- 设计决定：**「问什么」的经典答案是期望信息增益**——本课题的提问器应维护图后验，选增益最大的边（CaPE A1.2 是其现代贝叶斯版）。

**D.2** [A1.2 CaPE / A1.1 Choo et al. / A1.6 ABCD]（见 A 节）
- 设计决定：三者共同给出**预算内提问协议**：EIG 选边（CaPE）+ advice-验证代价分离（Choo）+ 定向预算（ABCD）。

**D.3** [CausalChat 的递归探测对话](https://arxiv.org/abs/2410.14146)（同 A3.1）
- 客观结论：用户通过"探测单变量/变量对→GPT-4 回应→可视化解释"的对话循环构图；其用户研究证明该模式下的边错误率 1/18≈5%。
- 设计决定：**「机器生成候选问题→人答→图更新」的多轮对话已有产品级先例**；本课题的"向用户提问澄清客观因果"可复用其探测粒度（单边/边对）与"答案即图编辑"的交互语法。

**D.4** [Webis-CausalQA-22: A Benchmark for Causal Question Answering](https://aclanthology.org/2022.coling-1.291/)（Bondarenko et al., COLING 2022，页面已核实；数据见 [Zenodo](https://zenodo.org/records/7476615)）
- 方法：从 10 个 QA 数据集抽取 **1.1M 因果问答对**，建立数据驱动的因果问题类型学（含 hypothetical/反事实类）。
- 客观结论：1.1M 规模下因果问题类型可归纳（问题类型分布数字待核实）。
- 设计决定：**用户会问的因果问题类型学可直接用作提问模板库**——本课题向用户澄清时应优先使用其归纳的问题形态（机制类/反事实类/混杂类）。

**D.5** [Asking Clarifying Questions in Open-Domain Information-Seeking Conversations](https://arxiv.org/abs/1907.06554)（Aliannejadi, Zamani, Crestani, Croft, SIGIR 2019，arXiv:1907.06554 经 dblp 核实）
- 方法：开放域信息检索的澄清提问：从查询面（facets）生成澄清问题 + 用户回答建模。
- 客观结论：提供澄清问答的数据集与评测（ClariQ）；证明"机器提问→用户答"的检索改进有效（具体数字待核实；非因果专用）。
- 设计决定（含负结果声明）：**因果领域的专门澄清提问基准未检索到（截至 2026-11-29，待核实）**——本课题需自行定义因果澄清协议，ClariQ 的 facet 式提问结构是最近的可迁移先例。

**D.6** [KBS 动态请求知识（A1.4）/ II-KEA（A3.2）/ CausaLab（C.7）]
- 设计决定：三个系统分别验证了「按需问人」「人知识走显式通道」「交互证据收集」三种提问形态——本课题可将三者合一：按 EIG 排序的边候选 → 显式图编辑通道 → 以干预/复现检验收尾。

---

## 对人类反馈为主权重的设计含义

### 支持点（全部引自上文已核实论文）

1. **人类裁决在构图环节显著优于纯统计与纯 LLM**：CausalChat 用户研究中，LLM 辅助+人类决策的边错误率 1/18（≈5%），低于纯 BIC 统计法 5/18（≈28%）与无辅助人类阶段 7/18（≈39%）（A3.1）。→ 支持"人类反馈为主权重"落在**边裁决**环节。
2. **LLM 自己构图不可靠，无法替代人类裁决**：CausaLab 中 GPT-5.2-high 任务准确率 92% 但全边 F1 仅 0.471（C.7）；Corr2Cause 中 GPT-4 F1 29.08 ≈ 随机 20.38（C.2）。→ 支持"模型相关性为辅"的权重分配。
3. **主动提问有可证明的预算效率与安全性**：Choo et al. 证明 advice 距离 ψ 时干预代价 ≤ O(max{1,log ψ})×验证代价，坏建议不损害最坏情况（A1.1）；CaPE 用 EIG 选边在紧预算下更快集中后验（A1.2）。→ 支持"人类为主权重 + 最小验证代价"的流程结构。
4. **可复用性必须由因果差异定义，人类可提供差异先验**：Pearl & Bareinboim 2011 的 S-变量框架使"哪些机制可搬运"成为可判定问题（B.1）；LLM Agent 跨域 RL 显示文本级相似度不是主要泛化因素（B.10）；WILDS FMoW ID 59.3→OOD 33.7 显示差异代价（B.9）。→ 支持"环境相似度=机制不变性+结构轴，人类标定 S-变量"。
5. **图是 LLM 推理的倍增器，但图必须可信**：Externalized CPDAG 使 Qwen3.5-27B 从 77.5→86.5 F1，且"错误主要在构图而非读图"（C.6）；Structured Thinking Qwen3-32B 32.71→48.26（C.5）。→ 支持"人类守护图，LLM 消费图"的分工。

### 反驳点 / 修正点（同样引自论文，警示"主权重"的边界）

1. **LLM 在常识型因果候选上已超算法最优，全盘依赖人类会浪费**：Kıcıman 2305.00050 中 GPT-4 配对因果发现 97%（+13 点）、反事实 92%（+20 点）（C.1）。→ 主权重≠唯一来源；候选生成应保留 LLM 通道，人类只裁决。
2. **人类判断本身有噪声与系统性幻觉，不能当 ground truth**：Belief Miner 在 101 名大众样本中发现系统性因果错觉（A2.2）；Bogomolov 显示非专家判断≈弱 CNN（A2.1）；CaPE 因此必须把专家回答建模为噪声似然（A1.2）。→ 主权重必须实现为"噪声似然+置信度"，而非硬约束。
3. **单环境内的人类断言不构成"机制可复用"的证据**：ICP/IRM 的不变性证据来自**跨环境预测一致性**（B.5/B.6）；Pearl-Bareinboim 明确转移许可取决于差异的因果刻画（B.1）。→ 环境相似度选择必须以跨环境检验为硬门槛，人类反馈只提供候选 S-变量。
4. **LLM 对链式结构与长程图推理已相当强，且人群聚合优于单专家**：CausalBN-Bench 显示 LLM 长链表现好（C.4）；CLadder 有 CoT 后达 70.40%（C.3）；Wisdom-of-the-Crowd 指出个体判断必然 partial/biased（A2.3）。→ 主权重不应是"单用户说了算"，而应是"多源（人+LLM+统计）聚合、人占决策位"。
5. **提问本身消耗预算且用户回答带噪，必须按信息增益严格选边**：Tong & Koller（D.1）、CaPE（A1.2）、ABCD（A1.6）都证明随机/贪心提问显著劣于信息增益最优。→ "向用户提问"的次数应视为稀缺预算；主权重适用于**被问到的问题**，而不是被模型猜出的边。

### 人类反馈在因果图里最高能承担什么、不能承担什么（文献依据清单）

**能承担（且应当承担）：**
- **边存在性/方向的最终裁决**——CausalChat：人+LLM 边错误 5% vs 统计法 28%（A3.1）；CausaLab：LLM 构图 F1 0.471（C.7）。
- **跨环境机制差异（S-变量）的先验标注**——Pearl & Bareinboim 2011（B.1）、Lee et al. 2020（B.4）。
- **数据不可得/不可辨识处的领域知识边**（尤其 collider 与混杂结构）——CausalBN-Bench：LLM 在 collider 上弱、>50 节点落后（C.4）；II-KEA：临床知识显式注入（A3.2）。
- **对候选边的定向确认（三值问答）**——CaPE 三值似然（A1.2）、KBS 按需请求（A1.4）。

**不能承担（文献依据）：**
- **大规模候选生成/枚举**——LLM 配对发现 97%（C.1），人类枚举 O(n²) 边违反预算最优（A1.6）。
- **无条件正确性（gold label）**——Bogomolov 1912.08998（A2.1）、Belief Miner 因果错觉（A2.2）；必须配噪声模型（A1.2）。
- **跨环境不变性的证明**——不变性需多环境检验（ICP B.6 / IRM B.5）；人只能标 S-变量候选（B.1）。
- **多用户冲突的仲裁**——单专家判断 partial/biased，需聚合机制（A2.3）。
- **机制参数/数值的标定**——ICP/IRM 的估计是数据驱动的（B.5/B.6），人类反馈是结构级信息。
- **LLM 抽取结果的替代校验器**——FOSS Gate 14 步校验后仍有 12% 错误（C.8），说明校验链条末端仍要人，但人不能承受逐条全量校验。

---

## 附录：核实失败与待核实清单

**编号核实失败（错误 ID 已排除，正确出处见正文）：**
1. `2504.08887` 不是 LLM-CausalBench（实为量子 LDPC 码论文）。正确 ID：`2404.06349`（v1 题名 *CausalBench: A Comprehensive Benchmark for Causal Learning Capability of LLMs*，现题名 CausalBN-Bench）。
2. `1101.3495` 不是 Pearl & Bareinboim 2011（实为天文学论文）。该文未找到可靠 arXiv 条目，正文改引 AAAI DOI 10.1609/aaai.v25i1.7861。
3. `1904.00287` 不是 Lee-Correa-Bareinboim General Transportability（实为 POMDP 论文）。正文改引 AAAI OJS 页面。
4. `1103.1423` 不是 Hauser & Bühlmann 2012（实为量子图论文）。该文 arXiv 编号弃用，正文以 Tong & Koller + Squires + ABCD + CaPE 覆盖主动查询线。
5. `2110.07424` 不是 CausalQA（实为 CMake 工作流）。正文改引 aclanthology 2022.coling-1.291 + Zenodo。

**数字/细节待核实：**
- IRM 的 ColoredMNIST 原文数字（第三方引用不一：ICCV23 MAP 表记 IRM OOD 60.3±2.8）。
- CLadder 的 62.03/70.40/83.35/67.47/62.05：v1.5 口径经两份二手来源一致确认，但原始 PDF 主表未逐字复核；另有 v1.0 口径引述（66.64%），两版并存。
- CaPE 具体查询数/精度、CausalBN-Bench 具体 F1、CT4Recognition 提升幅度、Magliacane 2018 提升幅度、ABCD 相对随机增益、ICP 覆盖率数字、Belief Miner 与专家网络一致率、II-KEA/IRIS 量化指标、Generalization Tax 具体增益、ClariQ 检索改进数字、CausalQA 问题类型分布。
- 因果专用澄清提问基准：截至 2026-11-29 未检索到（负结果，待后续复核）。
