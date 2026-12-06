# 论文第一步设计：BCP-DSH
## DSH 上的端到端行为因果探针（Behavioral Causal Probe）

> 文档性质：**设计文档，不是实验结果**。本文给出开题报告第一阶段 R1 的“第一个可执行单元”的完整设计：在 DSH 宿主上，把「任务模式 → 激活策略 → 结局」的行为层因果建模做成一个可携带、可审计、可复现的插件仪器，并给出它的实验协议、统计口径、产物规范与到 R2/R3/R4 的接口。
> 依据：开题报告 §2.2–§2.4、§6.1–§6.7（`docs/_proposal_extract.txt`）；仓库现状 `docs/ARCHITECTURE.md`、`docs/spec-0.6.0/0.7.0/0.8.0.md`；已核实文献 `docs/research-notes/09-causal-activation.md`；本机 DSH 契约（附录 A）。
> 版本：v1（2026-11-27）。口径与共享约定 `docs/CONVENTIONS.md` 一致；与《实验设计文档》`docs/experiment-design.md` 的 §3/E1.x 对应。
> 引用约定：写「开题§x.y」指开题报告条款，写「§x.y」指本文档小节。

---

## 0. 一页速览

**这一步要回答的**：在真实运行的 DSH 智能体上，把一段“能力激活内容”（策略模板 / 经验记忆 / 技能）注入到轨迹的某个步骤，**是否因果地**提高了任务成功率？这个效应是否随任务模式变化？能否据此写出一个**比“总是激活”更准**的行为因果图与能力本体？

**这一步不回答的**：模型内部哪个权重模块被激活了（无权重访问，R2 才做）；激活是否可迁移到本地模型（R4 才做）；反事实“如果当时不注入会怎样”的个体层面结论（只做群体平均与条件平均）。

**三个交付物**：
1. **仪器**：DSH 插件 `BCP-DSH`（Forker / Injector / Collector / Exporter 四件套 + 控制器 + 验证器），任何宿主只要实现 HostAdapter 就能复用同一协议；
2. **数据**：一份预注册、可重算的行为因果数据集（任务 × 臂 × 分支 × 结局 × 成本）；
3. **产物**：行为因果图 `G_v1` + 能力本体 `O_v1`（带证据等级与置信区间），作为第二阶段 R2 的搜索先验。

**五个关键设计决策**（编号沿用 §4.3 的 D2–D6；D1「运行器不可被模型调用」见 §4.3）：
- **D2 用真分支，不用重放**：`session.fork(boundary)` 保证各臂共享逐字节相同的前缀；重放只能近似（§11.2 给它留了降级位并量化偏差）。
- **D3 在步骤边界注入，不在 system prompt 前置**：处置必须发生在“承诺点”之后，才能把“计划已定”与“执行被帮到”分开（借用 Causal Agent Replay 的 point-of-commitment 教训）。
- **D4 结局由程序验证器判定，绝不用 LLM judge 当真值**。
- **D5 主分析用温度 0，随机性另开一层**：本机 LLM 配置没有 seed 字段，所以“≥3 随机种子”被重新定义为“≥3 个独立复本 + 臂序随机化”，并额外做**确定性审计**；不声称固定 seed 可复现。
- **D6 三件套对照**：`a4` 同格式随机、`a5` 错配模式、`a6` no-op 填充，用来把“多一段文本”“格式效应”“模式匹配的因果内容”逐层剥离。

**验收线（预注册，见 §1.5/§7.3）**：仪器层面 5 条硬指标全部通过；统计层面在留出任务上 `G` 对 `always-activate` 的 Brier 改进 ≥ 0.04（n_test=160、sd(d)=0.18 假设下 power≈0.8；0.02 需 640 test，列为扩展；95% CI 下界 > 0），且 `a1−a5`、`a1−a4` 的方向与预注册一致。

---

## 1. 这一步在论文中的位置

### 1.1 与开题报告四路线的映射

开题报告 §6.2 把研究拆成 R1–R4，并规定两阶段分离、云端先行（§6.1）。本步是 **R1 的第一个完整单元**，不是 R1 的全部：

```mermaid
flowchart LR
  subgraph P1[第一阶段·云端黑箱·行为层]
    R1a[R1-a BCP-DSH<br/>端到端插件·本步] --> R1b[R1-b 四宿主横向<br/>GPT/Claude/DSH/Trae]
    R1b --> R1c[R1-c 能力本体 v1<br/>+ 行为因果图]
  end
  subgraph P2[第二阶段·本地白箱·机制层]
    R2[R2 因果提取<br/>causal tracing/SFC/CA] --> R3[R3 因果门控激活]
    R3 --> R4[R4 生命周期与迁移]
  end
  R1c -- 能力本体=搜索先验 --> R2
  R4 -- 机制结构回灌黑箱探针设计 --> R1b
```

R1 的验收条款是“留出任务上行为因果图对激活策略结局的预测精度不低于‘总是激活’基线（≥3 随机种子，报告方差/CI）”（§6.2）。本步把它变成可执行的三件事：**可配对分支的仪器**、**可预注册的估计量**、**可重算的预测性检验**。

### 1.2 为什么第一步必须是“端到端插件”，而不是一次性脚本

三个理由，每个都对应论文的一条贡献线：

1. **仪器可携带性本身是贡献**。开题报告要求“横向比较四家 agent 的行为因果图，回答不同 agent 的能力激活结构是否共享、可迁移”（§6.1）。如果 R1 用一次性脚本，四家 agent 的干预面、事件面、判定面各不相同，跨宿主比较就退化为“四篇各自为政的实验”。插件 + HostAdapter 把“协议”与“宿主”解耦，跨宿主比较才有共同测量模型。
2. **R1 → R3 的仪器连续性**。R3 的“因果门控激活”需要一个执行器：在正确的步骤、以正确的强度、注入正确的模块。行为层的 Injector 与机制层的激活执行器在**时序语义**上是同一个东西（步骤边界 → 注入 → 续跑 → 判定）。先把 Injector 在行为层做对、做可审计，R3 才有可复用的骨架，而不是两套互不相干的代码。
3. **审稿人会问的三个问题，只有插件能答**：(a) 你的干预真的发生在同一条轨迹上吗？(b) 结局是谁判的、会不会被模型自评污染？(c) 成本-精度关系如何？这三个问题分别需要**分支等价性证明**、**独立验证器**、**逐分支成本计量**——它们都是插件层的职责，而不是分析脚本能补的。

### 1.3 为什么以 DSH 为参考宿主

| 宿主 | 权重访问 | 会话分支 | 步骤级注入 | 事件流 | 程序化驱动 | 结论 |
|---|---|---|---|---|---|---|
| **DSH** | 无 | **有**（`sessions.fork`） | **有**（`agent/pre-step`、`agent/request`、`inject`） | **有**（`session/event`） | **有**（`ctx.agents.create` + `followup`） | 参考实现 |
| GPT / Claude（API） | 无 | 无（需重放） | 仅消息级 | 仅响应 | 有（API） | 降级适配器 |
| Trae / Codex | 无 | 待核实 | 仅消息/文件级 | 待核实 | 待核实 | 降级适配器 |

DSH 是唯一同时具备“真分支 + 步骤级注入 + 事件流 + 程序化驱动”的宿主，因此它适合做**参考实现（reference implementation）**：协议在最强宿主上先定义清楚，再研究“能力缺失时如何降级、降级引入什么偏差”。这与开题报告“以模型可访问性差异作为因果方法论第一性约束”（§4.2 贡献 4）是同一件事，只是把“云端 vs 本地”的可访问性差异，先在“宿主 vs 宿主”上演练一遍。

### 1.4 本步不做什么（越界清单，逐条对应 §2.4）

| 不做 | 原因 | 谁来做 |
|---|---|---|
| 声称定位了模型内部权重模块 | DSH 无权重访问；行为层与机制层结论不互相冒名（§2.4 诚实边界） | R2 |
| 声称反事实个体效应（“这条轨迹若没有注入就会失败”） | 反事实需要个体层面因果模型；本步只做群体 ATE 与条件 CATE | R3 的信用分配（Shapley 式）可选 |
| 声称 NIE 是无假设的因果中介 | 中介可辨识需要 sequential ignorability；本步只有“处置随机化”，中介-结局间仍可能混杂 | 仅在 §7.2 的降级口径下报告“机制一致性证据” |
| 声称跨模型可迁移 | 跨模型需要 IIA/对齐证据 | R4 |
| 引入 RL 训练激活策略 | 本步是测量仪器，不是策略学习 | R3（先离线，后小规模在线） |
| 用 LLM judge 判成功 | LLM judge 有位置/冗长偏差与“暗电流”，不能当真值 | 一律程序验证器 |

### 1.5 验收线（预注册，先写死再跑）

**仪器层（缺一不可）**
1. 分支等价性：同一 unit 的所有分支，fork 点之前的 `session/event` 逐字节相同（哈希相等），且 `seedLength` 正确；
2. 事件完整性：每个分支的 turn/step/tool 调用/结局/成本字段 100% 落库，无静默丢弃；
3. 验证器独立：验证器不读取臂标签，且同一产物双跑判定一致率 100%；
4. 确定性审计：温度 0 下同分支重跑的动作序列一致率 ≥ 95%（不达标记为方差成分，见 §7.6）；
5. 可重算：从导出的 JSONL 用独立脚本重算 ATE，与插件内确定性估计器结果差 < 1e-9。

**统计层（主检验，预注册）**
6. 留出任务上 `G` 的 Brier 分数比 `always-activate` 低 ≥ 0.04，且配对 bootstrap 95% CI 下界 > 0；
7. `a1 − a5`（模式匹配 vs 错配）与 `a1 − a4`（匹配 vs 同格式随机）的 95% CI 均不含 0，方向与预注册一致；
8. rescue/harm 分解完整报告：harm 率 > 5% 时，结论自动降级为“净效应为正但存在不可忽略的伤害”，不得只报净增益；
9. 所有主指标按 §7.5 做 BH-FDR 校正后仍显著；否则按“探索性结果”报告。

**若 6/7 不成立**：不修改假设重跑，而是按预注册的降级路径报告“任务模式不足以预测激活收益”的负结果，并把该结论作为 R2 先验设计的输入（见 §12.2）。负结果本身是可发表的：它直接否定“按任务模式粗粒度路由即可”这一工程默认。

---

## 2. 研究问题与可证伪假设

### 2.1 研究问题

- **RQ1**：在固定任务分布与固定预算下，步骤级注入一段“能力激活内容”，对任务成功率的平均因果效应（ATE）是多少？方向是否稳定？
- **RQ2**：该效应是否随任务模式 `T` 与能力需求 `M` 变化（CATE）？变化是否可被一个显式的行为因果图 `G` 预测？
- **RQ3**：“模式匹配”本身是否携带因果内容——即匹配模板的效应是否大于同格式随机模板、错配模板与 no-op 填充？
- **RQ4**：把同一协议搬到能力更弱的宿主（仅消息级注入、无法真分支）时，ATE 的符号与量级还能保留多少？（为 Trae/Codex 适配器定标）

### 2.2 假设与证伪条件

| 编号 | 假设（可证伪表述） | 证伪条件（预注册） | 对应验收 |
|---|---|---|---|
| H1.1 | 在 `multi_hop_qa` 与 `code_synthesis` 上，`ATE(a1−a0) > 0` 且 95% CI 不含 0 | CI 含 0 或点估计 ≤ 0 | §1.5-6/7 |
| H1.2 | 模式匹配有独立贡献：`ATE(a1−a5) > 0` 且 `ATE(a1−a4) > 0` | 任一对比 CI 含 0 或方向相反 | §1.5-7 |
| H1.3 | 效应异质：含 `T×A` 交互的模型显著优于仅主效应模型（LR 检验，BH 校正后 p<0.01） | 交互不显著 | §7.3 M2 vs M1 |
| H1.4 | `G` 可预测：留出任务上 Brier(G) ≤ Brier(always-activate) − 0.04 | 未达阈值 | §1.5-6 |
| H1.5 | 伤害不可忽略：`harm` 率在至少一个模式上 > 5%，且与 `rescue` 率不同源 | harm 率全为 0 或与 rescue 完全同源 | §7.1 |
| H1.6 | 降级可控：仅消息级宿主上 `ATE` 与 DSH 的符号一致率 ≥ 75%（探索性，供 R4 定标） | 符号一致率 < 75% | E1.2 |

> H1.5 是“反向假设”：我们**预期**会看到伤害。开题报告 §6.5 明确要求“每项消融必须复现‘低于无经验基线’的风险检查”，近期工作也表明并非所有技能都有正增益（Wang et al., *Not All Skills Help*, [arXiv:2606.15390](https://arxiv.org/abs/2606.15390)）。把伤害写成主假设，是为了防止“只报净增益”的发表偏差。

### 2.3 与 2026 前沿的关系（诚实定位，避免不可辩护的新颖性声明）

开题报告 §3.6 的“无先例”判断写于其文献截止时点。到 2026 年 11 月，agent 轨迹上的**因果干预评估**已经出现方法论先行者，必须在设计里正面处理：

| 工作 | 做了什么 | 与本步的关系 |
|---|---|---|
| Sawarni, Xing, Zrnic, Johari, Syrgkanis, *Knowing When to Intervene: Causal Evaluation of AI Agents* (2026, [2611.09792](https://arxiv.org/abs/2611.09792)) | 把“轨迹内随机化干预（验证/筛查）的因果效应”形式化为动态因果估计，估计上下文相关干预策略的价值，并构造安全排行榜 | **方法捐赠者**：本步的“步骤级处置 + 上下文 CATE”沿用其识别框架；**差异**：处置是“能力激活内容”而非审计干预，产物是可迁移到机制层的能力本体 |
| Xiao et al., *When Harnesses Lose the Signal* (2026, [2610.00372](https://arxiv.org/abs/2610.00372)) | 从同一执行状态比较“有/无恢复”，把 rescue 与 harm 分开，学“何时恢复值得” | 直接支撑 D2（同状态分支）与 §7.1 的 rescue/harm 分解；其“正确轨迹不被触碰”的要求成为本步的伤害预算约束 |
| Shah, *Causal Agent Replay* (2026, [2606.08275](https://arxiv.org/abs/2606.08275)) | 把 agent run 当 SCM，对某步做 do() 后按同一随机策略向前重执行，定义干预代数、单步对比估计量与预算受限的 Monte-Carlo Shapley | **最近的邻居**：本步的配对 fork 是其“干预后向前执行”的更强版本（前缀由 fork 保证相等而非重放）；差异在**目的**：CAR 做事后失败归因，本步做**事前激活策略效应 + 能力本体** |
| Wang et al., *Not All Skills Help* (2026, [2606.15390](https://arxiv.org/abs/2606.15390)) | 用随机化试验度量 agent 技能知识的增益与伤害，并做修复 | 支撑 H1.5 与 §6.5 的风险检查；本步把“技能”扩展为三类激活内容（模板/记忆/技能）并加错配对照 |

因此，本步的新颖性**不在**“首次对 agent 做因果评估”，而在三点，且这三点必须写进论文的贡献句：
1. **处置对象**：能力模块的**激活策略**（模板/记忆/技能），而非审计/恢复干预；
2. **产物**：**可迁移到机制层**的能力本体与行为因果图（R2 的先验），而非仅一张排行榜；
3. **仪器**：跨宿主的 **HostAdapter + 一致性协议**，把“模型可访问性差异”变成可测量的偏差项。

---

## 3. 概念操作化：从开题概念到 DSH 可观测量

### 3.1 五元组

| 开题概念 | 符号 | DSH 实现（可观测） | 备注 |
|---|---|---|---|
| 任务模式 | `T` | 任务元数据里的 7 类枚举（仓库 `causal-domain.ts` 已有）；由控制器写入 unit 记录，不让模型自报 | 模式即分层主键（§2.3 L1） |
| 激活策略 | `A` | 注入内容 + 注入点 + 注入时机（步骤 k）+ 强度（内容长度/条数） | 行为层的“internal action” |
| 步骤级能力需求 | `M` | 计划工具输出的模块需求（kind/强度）、检索命中、步骤对齐标记 | 可干预（注入计划文本），故比一般中介更强 |
| 结局 | `Y` | 程序验证器的 0/1；子目标分；token/轮次/成本 | 主结局只看验证器 |
| 协变量 | `X` | 任务族、难度（由验证器/标注给出）、前缀长度、模型与版本、工具集、预算 | 分层与稳健性 |

### 3.2 任务模式 → 可观测签名 → 验证器（MVP 两族，后续扩展）

| `T` | 可观测签名（判定“这题属于该模式”） | MVP 验证器 | 污染控制 |
|---|---|---|---|
| `multi_hop_qa` | 答案需合并 ≥2 个证据片段；单跳基线（只给一段）应失败 | 精确匹配 + 别名表 + 证据片段引用检查 | 公开集（HotpotQA）只作扩展；MVP 用本地新编 2–4 跳题，避免记忆污染 |
| `code_synthesis` | 函数级规格 + 单测；无网络；确定性输出 | 单测全过（隐藏测试集） | 隐藏测试由控制器持有，模型不可见 |
| `tool_orchestration`（扩展） | 需要 ≥2 次工具调用且顺序敏感 | mock 工具 API + 终态断言 | 工具状态可回滚 |
| `numeric_search`（扩展） | 有确定性最优解 | 求解器比对 | — |
| `long_horizon_planning`（扩展） | ≥8 步且中间状态可检查 | 文件系统/状态机断言 | 沙箱目录 |
| `gui_operation` | 需要浏览器/GUI | 暂不在 DSH 上做（无 GUI 面） | 留给 Trae 适配器 |
| `general` | 兜底 | 人工标注子集 | — |

**为什么 MVP 只做两族**：`multi_hop_qa` 考验“跨证据整合”这类最像“能力模块”的东西；`code_synthesis` 提供最干净的程序验证器。两族都能在本地沙箱内确定性判定，避免把“验证器效度”与“因果效应”混在一起。四族/七族的扩展放在 E1.2/E1.4。

### 3.3 激活内容怎么构造（以及怎么防止泄漏）

三类内容全部来自插件自身的产物，保证“处置”就是产品里真实会发生的事，而不是为实验编造的特权文本：

1. `a1` 模板：`memory_plan_task` 对该 `T` 返回的策略模板（步骤级模块需求 + 主动检索点 + 推荐技能）；
2. `a2` 记忆：`memory_retrieve` 返回的 k 条经验记忆（含推理教训，排除当前任务自身）；
3. `a3` 技能：`memory_load_skill` 返回的技能正文；
4. `a4` 同格式随机：同 schema、同长度桶、但 `T` 不匹配的另一模板；
5. `a5` 错配模式：与 `T` 错配但质量高、格式一致的模板（从其他模式的高效用模板里抽）；
6. `a6` no-op：等长语义中性文本（如“以下是背景说明：……”）。

**泄漏审计（硬门）**：对每条注入内容与验证器真值做 n-gram 重叠检查（答案 span、隐藏测试用例名、期望输出字符串）；重叠 > 0 即标记 `leak=true` 并从主分析剔除，同时报告剔除率。模板来自同族任务是允许的（这正是“复用”），来自**同任务实例**是禁止的（仓库已排除活动任务，这里再加一道静态审计）。

---

## 4. 架构

### 4.1 三方分离：控制器 / 宿主插件 / 验证器

```mermaid
flowchart TB
  subgraph CTRL[控制器（外部进程，不可被模型调用）]
    U[Unit 生成器<br/>任务/模式/难度] --> R[随机化器<br/>臂序+平衡]
    R --> S[臂槽 spool 文件]
    E[估计器<br/>确定性 Python] --> REP[报告/图表]
    V[验证器<br/>隐藏测试/断言]
  end
  subgraph HOST[DSH 宿主进程]
    P[BCP-DSH 插件]
    F[Forker<br/>sessions.fork]
    I[Injector<br/>pre-step/request/inject]
    C[Collector<br/>session/event]
    X[Exporter<br/>JSONL + domain]
    F --> I --> C --> X
  end
  S -- 原子 rename --> P
  P -- 分支事件 JSONL --> E
  X -- 产物/终态 --> V
  V -- outcome JSONL --> E
  E --> REP
```

**三条不可越过的边界**：
1. **模型不能触发实验**。实验能力不是 `memory_*` 工具（工具是模型可调用的），而是 `experimentMode: 'controller'` 下的宿主侧运行器；模型既看不到也调不到它。这是内部效度的前提：如果模型能选择臂，处置就不再随机。
2. **插件不算结局**。插件只记录“发生了什么”（事件、产物、成本）；结局由控制器用隐藏验证器判定后写回。这样即使插件被模型诱导，也无法污染真值。
3. **估计器是确定性的**。所有估计在 `python/reasoning_memory_core/experiment_stats.py` 里用纯 stdlib 计数与四则完成；LLM 不参与任何因果量的计算（这是仓库 v0.6–v0.8 的既有纪律，也是开题§5 引 Corr2Cause 的教训）。

### 4.2 六个组件与职责

| 组件 | 职责 | 关键实现 | 失败时的行为 |
|---|---|---|---|
| **Unit 生成器**（控制器） | 生成任务实例、模式标签、难度、预算 | 读任务清单 + 隐藏测试 | 任务无效 → 丢弃并记 `invalid_unit` |
| **Forker**（插件） | 在预注册边界 k 处 `sessions.fork` | `boundary` = 含端 seq；校验 `seedLength` | fork 失败（OPEN_TURN/INVALID_BOUNDARY）→ 记 `fork_failed`，不静默重试 |
| **Injector**（插件） | 在分支的下一步注入处置内容 | `agent/pre-step` 替换消息；`agent/request` 设温度；`inject()` 兜底 | 注入失败 → 分支标记 `intervention_failed`，不进入主分析 |
| **Collector**（插件） | 订阅 `session/event`，投影为分支记录 | 只存抽象动作/序号/成败/token/哈希；**不存 CoT/工具参数** | 事件缺失 → 分支 `incomplete`，主分析剔除并报告 |
| **Exporter**（插件） | 写 experiment domain + JSONL | 固定 schema 版本 + 内容哈希 | 写失败 → 插件降级为只读，不阻塞宿主 |
| **Verifier**（控制器） | 独立判定结局 | 隐藏测试/断言；不读臂标签 | 判定异常 → `unknown`，不进正反池（沿用仓库语义） |

### 4.3 十二个设计决策（含被否方案与代价）

| # | 决策 | 被否的替代方案 | 为什么 | 代价 |
|---|---|---|---|---|
| D1 | 实验运行器是**宿主侧服务**，不是工具 | 注册 `memory_run_experiment` 工具 | 模型可选择臂 → 处置非随机，内部效度崩塌 | 需要外部控制器与 spool 协议 |
| D2 | **真分支**（fork） | 重放前缀 / 重新开 session | fork 保证前缀逐字节相等；重放会漂移（系统提示、工具 schema、缓存） | 依赖宿主 fork 能力；弱宿主需降级 |
| D3 | 在**步骤边界**注入（计划之后、首次工具调用之前） | system prompt 前置 / 首轮用户消息 | 前置注入改变的是“计划”，步骤注入改变的是“执行”，二者因果问题不同；前者已由 prompt 工程大量研究 | 需要定义分支点 k 的规则 |
| D4 | 结局=**程序验证器** | 模型自评 / LLM judge | 自评被处置内容污染；judge 有位置/冗长偏差 | 验证器开发成本；只能覆盖可程序化任务 |
| D5 | 主分析 **temp=0**，随机性另开一层 | 依赖 seed 可复现 | DSH 的 `LlmCallConfig` 无 seed；温度 0 也不保证确定性 | 需要确定性审计与复本层 |
| D6 | 三件套安慰剂（`a4/a5/a6`；MVP 用 a4/a5，a6 于确证期加入） | 只做“有/无”两臂 | “多一段文本”本身就可能改变行为；必须分离格式、长度、内容 | 臂数×3，成本上升 |
| D7 | **不估计**无假设的 NIE | 直接套中介公式 | 中介-结局混杂不可忽略；会得到漂亮但错误的数字 | 只能给“机制一致性证据”，说服力弱于真 NIE |
| D8 | 新 domain `reasoning_memory_experiment`（v1） | 复用 `reasoning_memory_causal` | 实验设计与“检索/提炼因果事件”语义不同；混表会破坏既有估计 | 多一套 schema 与测试 |
| D9 | **additive only**，事件 FIFO 上限 | 改 version / 删字段 | storage-domain v1 铁律；旧介质必须能开 | 字段只能加不能删 |
| D10 | 成本是**一等指标**（token/时延/工具调用逐分支计量） | 只报成功率 | agent 评测必须成本受控；否则“更强”可能只是“更贵” | 需要成本计量与 Pareto 分析 |
| D11 | 预注册 + **偏离日志**，固定 n | 边跑边改、optional stopping | 防止 p-hacking 与 winner's curse | 前期设计成本高 |
| D12 | 降级路径**显式建模为协变量** | 假装弱宿主与强宿主等价 | Trae/Codex 大概率不能 fork；偏差要测量而不是隐藏 | 跨宿主比较的解释更复杂 |

### 4.4 与既有插件的复用面

| 既有能力 | 位置 | 本步怎么用 | 不改什么 |
|---|---|---|---|
| 事件捕获 | `src/capture.ts`（`session/event` 订阅） | 扩一个 `experiment` 投影器，复用事件归一化 | 不改既有轨迹语义与 `memory_*` 过滤 |
| 因果事件表 | `src/causal-domain.ts` | **不改**；新 domain 与它并列，通过 `branchId` 外键关联 | 不动 `causalEventSchema` |
| 确定性因果估计 | `python/reasoning_memory_core/causal_utils.py` | 复用分层/收缩/辛普森检测；新增 `experiment_stats.py` 只做配对与预测指标 | 不改既有估计器语义 |
| Python 桥 | `src/python.ts`（JSON stdin/stdout，EPERM 降级 file-io） | 新增 operation `experiment_estimate` | 不改协议 |
| 离线评测 | `scripts/eval_*.py` | 新报告走同一报告风格；不复用其合成数据 | 不改既有指标 |
| 结构不变量 | `scripts/verify-structure.mjs` | 新文件遵守分层/行数/命名规则 | 不放宽规则 |

### 4.5 分支执行时序

```mermaid
sequenceDiagram
  participant Ctl as 控制器
  participant P as BCP-DSH
  participant S as SessionStore
  participant A as Agent(分支)
  participant V as 验证器
  Ctl->>P: 写 unit + 臂表（spool, 原子 rename）
  P->>S: 基线轨迹跑到边界 k（正常 turn）
  S-->>P: event seq 0..k（含端）
  P->>S: fork(source, k) → 子 session（seedLength=k+1）
  loop 每个臂（顺序随机）
    P->>A: agents.create({seed: forkEvents, meta:{parentSession, seedLength}, setup})
    A->>A: pre-step 注入臂内容；request 设温度
    A-->>P: 续跑到终态（或预算耗尽）
    P->>P: Collector 写分支记录（成本/动作/终态产物）
  end
  P-->>Ctl: 分支 JSONL（branchId, armId, eventsHash, artifacts）
  Ctl->>V: 用隐藏测试判定每个分支产物
  V-->>Ctl: outcome JSONL（branchId, y, subgoals, verifierVersion）
  Ctl->>P: 可选 ingest（审计用）
```

---

## 5. 数据模型

### 5.1 新 domain（v1，additive，独立生命周期）

```ts
// src/experiment-domain.ts（草案）
export const experimentSchema = z.object({
  experimentId: z.string(),
  protocolVersion: z.string().default('bcp-dsh/1'),
  title: z.string().default(''),
  taskPatterns: z.array(z.string()).default([]),
  arms: z.array(z.string()).default([]),
  preregHash: z.string().default(''),      // 预注册文件内容哈希
  configHash: z.string().default(''),      // 模型/温度/预算/分支点规则
  createdAt: z.number().int().nonnegative(),
})

export const unitSchema = z.object({
  unitId: z.string(),
  experimentId: z.string(),
  taskId: z.string(),
  taskPattern: z.string(),                 // 7 类枚举（与 causal-domain 对齐）
  difficulty: z.number().default(0),       // 0..1，标注或验证器给出
  family: z.string().default(''),
  budgetTokens: z.number().int().default(0),
  createdAt: z.number().int().nonnegative(),
})

export const branchSchema = z.object({
  branchId: z.string(),                    // unitId + armId + replicate
  unitId: z.string(),
  armId: z.string(),                       // a0..a6
  replicate: z.number().int().nonnegative(),
  forkSeq: z.number().int().nonnegative(), // 分支点
  seedLength: z.number().int().nonnegative(),
  eventsHash: z.string().default(''),      // 前缀事件哈希（等价性证据）
  injectedHash: z.string().default(''),    // 注入内容哈希（可复现，不存原文）
  injectedChars: z.number().int().default(0),
  leak: z.boolean().default(false),
  status: z.enum(['ok','fork_failed','intervention_failed','incomplete','budget_exhausted']).default('ok'),
  temperature: z.number().default(0),
  modelId: z.string().default(''),
  createdAt: z.number().int().nonnegative(),
})

export const outcomeSchema = z.object({
  branchId: z.string(),
  y: z.union([z.literal(0), z.literal(1)]).nullable().default(null),
  subgoals: z.number().default(0),
  verifierId: z.string().default(''),
  verifierVersion: z.string().default(''),
  judgedAt: z.number().int().nonnegative(),
  note: z.string().default(''),
})

export const costSchema = z.object({
  branchId: z.string(),
  promptTokens: z.number().int().default(0),
  completionTokens: z.number().int().default(0),
  wallMs: z.number().int().default(0),
  toolCalls: z.number().int().default(0),
  usdEstimate: z.number().default(0),
})

export const reasoningMemoryExperimentDomain = defineDomain({
  name: 'reasoning_memory_experiment',
  version: 1,
  layout: 'per-record',
  tables: {
    experiments: domainTable<string, Experiment>(experimentSchema),
    units: domainTable<string, Unit>(unitSchema),
    branches: domainTable<string, Branch>(branchSchema),
    outcomes: domainTable<string, Outcome>(outcomeSchema),
    costs: domainTable<string, Cost>(costSchema),
  },
})
```

FIFO 上限：`branches` 每 experiment 5000、`outcomes` 5000、`costs` 5000（实验数据要保留，上限只防无限增长；导出后可按需清理）。

### 5.2 连接键

```
experiment 1 ── n unit 1 ── n branch 1 ── 1 outcome
                                  └──── 1 cost
branch.unitId + branch.armId + branch.replicate  →  branchId
```

`eventsHash` 是**分支等价性的证据**：同一 unit 的所有分支必须相等；不等则说明 fork 边界或注入时机错了，该 unit 整组剔除并记入偏离日志。

### 5.3 导出与数据字典

导出三个 JSONL（UTF-8、行尾 `\n`、字段顺序固定）：
- `units.jsonl`：unitId, taskId, taskPattern, difficulty, family, budgetTokens；
- `branches.jsonl`：branchId, unitId, armId, replicate, forkSeq, seedLength, eventsHash, injectedHash, injectedChars, leak, status, temperature, modelId, createdAt；
- `outcomes.jsonl`：branchId, y, subgoals, verifierId, verifierVersion, judgedAt, note；
- `costs.jsonl`：branchId, promptTokens, completionTokens, wallMs, toolCalls, usdEstimate。

数据字典随文件发布（字段语义、取值域、缺失语义）。**不导出**：提示词全文、CoT、工具参数/输出、注入内容原文（只留哈希与长度）。若研究需要原文，另存于受控的 `artifacts/`（加密/访问审计），不进公开发布物。

### 5.4 additive 兼容与不变量

- 新 domain 独立，`version: 1`；后续只加字段（带默认）或加表；
- 不修改既有 6 个 domain 的任何 schema；
- 所有写入前 `schema.parse`；读取边界由 storage-domain 再校验；
- 事件表只增不删（除 FIFO 回收）；
- 与 `causal_events` 的关系：后者继续服务“检索/提炼”的线上因果信用分配；实验事件是**离线研究**，两者通过 `unitId`/`branchId` 弱关联，不共享写入路径。

---

## 6. 干预协议（do-演算落地）

### 6.1 处置的定义

对任务实例 `u`、分支点 `k`、臂 `a`：

```
Y_u(a) = 在 fork(u, k) 之后、仅改变“注入内容/注入时机/强度”所得到的结局
ATE(a) = E_u[ Y_u(a) − Y_u(a0) ]        （配对，同一 u 同一 k）
CATE(a|T=t) = E_u[ Y_u(a) − Y_u(a0) | T(u)=t ]
```

`do(A=a)` 的物理含义：在分支的下一步（`agent/pre-step`）把臂内容作为一个模型可见的上下文块注入；不改变工具集、不改变系统提示、不改变预算（除非该臂定义需要，且预注册）。

### 6.2 分支点 k 的选择与“承诺点”

- 默认规则：`k` = 计划工具（`memory_plan_task`）成功返回后的第一个 step 边界；若模型未调用计划工具，则 `k` = 首次工具调用之前的 step 边界。
- **承诺点（point of commitment）**：注入必须发生在“模型已经形成计划、但尚未执行第一步动作”之后。否则测到的是“计划被改变”，不是“执行被帮到”。这与 Causal Agent Replay 对“单步对比在随机向前执行下的混杂”的处理同源（[2606.08275](https://arxiv.org/abs/2606.08275)）。
- 敏感度：在 E1.3 里扫 `k ∈ {计划后, 首次工具前, 中点}`，报告 ATE 随 k 的变化；若 ATE 对 k 高度敏感，则“步骤级激活”的结论必须限定在 k 的语义上，不能泛化为“任何时机注入都有效”。

### 6.3 2×2 内容 × 格式（把“有内容”与“内容对”分开）

| | 格式匹配（同 schema/长度桶） | 格式不匹配（纯文本/不同结构） |
|---|---|---|
| **内容与 T 匹配** | `a1` 匹配模板 | `a3'` 匹配内容纯文本化（扩展） |
| **内容与 T 不匹配** | `a5` 错配模板 | `a4` 同格式随机 / `a6` no-op |

主对比 `a1 − a5` 回答“模式匹配是否重要”；`a1 − a4` 回答“是不是随便一段同格式文本就行”；`a1 − a6` 回答“是不是多一段文本就行”。三者一起，才能把“激活内容的因果贡献”从“上下文长度/格式效应”里剥出来。

### 6.4 随机化、平衡与顺序

- **每 unit 全臂**（within-unit 设计），臂内顺序用预注册的随机种子（Python `random.Random(seed)`）打乱；同一 unit 的臂顺序独立随机。
- **对称驱动**：`a0` 也必须是 fork 出来的子分支（不是“父会话自己跑完”），父会话在 `k` 之后不再产生被分析的续跑。理由：若 `a0` 由宿主 UI 驱动、其他臂由插件驱动，驱动路径本身可能成为混杂（工具作用域、提示装配、温度设置的细微差异）。代价是多一条分支。
- **驱动等价性检查**：额外记录一条 `a0-native`（父会话自然续跑，不被分析、只作对照），比较 `a0-fork` 与 `a0-native` 的结局与动作序列；若一致率 < 90%，说明驱动路径有影响，必须把“驱动方式”加入协变量，并在论文里报告。这条检查成本低、能挡住一类隐蔽混杂。
- **分层平衡**：按 `T × 难度桶` 分层，确保每层内臂数均衡（全臂设计天然均衡，但顺序与预算分配仍需平衡）。
- **顺序效应**：记录 `armOrder`；在分析中作为协变量；做“空臂 × 顺序”的交互检验（若显著，说明缓存/状态泄漏，需排查）。
- **重复**：`replicate ∈ {1..R}`，R：试点 ≥2，确证 ≥3；复本是**独立分支**（不是同一分支重跑），用于估计随机性；复本间方差单独报告。

### 6.5 预算与停止

- 每 unit 预算：`maxTokens`（如 30k）、`maxSteps`（如 12）、`maxWallMs`（如 180s）；超限记 `budget_exhausted`，结局按验证器判定（可能是失败），并在分析中作为协变量。
- 全局预算：控制器维护 token/美元上限，超限即停止并记录“未完成 unit 数”；**不允许**因为“快显著了”而延长。
- 固定 n，不做 optional stopping；若必须序贯，预注册 α 消耗函数（如 Pocock）。

### 6.6 安全

- 不干预拒绝方向、不注入越狱/有害内容（开题§5 挑战 9：拒绝方向擦除即越狱）。
- 工具在沙箱目录内运行；验证器不联网；隐藏测试不进模型上下文。
- API key 不落盘、不进事件；日志脱敏。
- 成本上限与 kill switch：控制器可随时停止所有分支。

---

## 7. 估计与检验

### 7.1 估计量层次

| 层级 | 估计量 | 公式/口径 | 用途 |
|---|---|---|---|
| L1 主效应 | 配对风险差 `ARD(a)` | `mean_u[Y_u(a) − Y_u(a0)]`，cluster bootstrap（cluster=unit） | H1.1 |
| L2 条件效应 | `CATE(a|T=t)` | 分层 ARD + 收缩（Laplace/层次贝叶斯）；小样本格用部分池化 | H1.3 |
| L3 机制一致性 | 中介对比 `Δ_M` | 比较“注入计划 `m`”与“注入计划 `m` + 内容对齐/不对齐”的 2×2；**不称 NIE** | §7.2 |
| L4 方向分解 | rescue / harm | `π_rescue = P(Y(a0)=0, Y(a)=1)`；`π_harm = P(Y(a0)=1, Y(a)=0)`；净效应 = rescue − harm | H1.5 |
| L5 可靠性 | `pass^k` | 同 unit 的 k 个复本全对的概率（按 `T` 分层） | 稳定性 |
| L6 成本 | `ΔY / 1k tokens`、Pareto 前沿 | 逐分支成本计量 | D10 / §2.3 Kapoor |

### 7.2 识别假设与降级口径

**成立（由设计保证）**：
- 处置随机化（每 unit 全臂、顺序随机）→ 无未观测的 A–Y 混杂；
- fork 前缀相等 → 无“前缀选择”混杂；
- `T` 是处置前变量，按 `T` 分层不引入 collider（除非 `T` 由结局决定，需检查任务生成流程）。

**不成立（必须写在论文里）**：
- **中介–结局无混杂**：`M`（计划/检索命中）是处置后变量，且与 `Y` 可能共享未观测原因（任务难度、模型状态）。因此 §7.1-L3 只报告“机制一致性证据”：若“内容对齐”相对“内容不对齐”的增益在控制 `M` 后消失，则**与**“经 M 生效”一致；但不能反推 NIE 的数值。
- **SUTVA**：同族模板可能被多个 unit 共享，存在“模板复用”的外部性；用 unit 级聚类与“模板留出”敏感性分析处理。
- **验证器效度**：验证器是代理真值；用双人标注子集估计验证器与人工判定的一致率（κ），κ<0.8 时结论降级。

**降级路径**：若上述任一假设被数据否定，主结论从“因果效应”降为“随机化对比下的效应估计（randomized contrast）”，并明确写出不可外推的范围。

### 7.3 R1 正式验收：预测性检验

在留出任务上比较四个模型（全部只用训练任务拟合）：

| 模型 | 特征 | 说明 |
|---|---|---|
| M0 `always-activate` | 无 | 对任意 `a≠a0` 预测 `Y=1`（开题指定的基线） |
| M1 全局臂均值 | `A` | 每个臂一个成功率 |
| M2 模式×臂均值 | `T×A` | 非参数 CATE；检验 H1.3 |
| M3 `G` 参数化 | `T×A + M 特征 + X` | 本步主张的行为因果图；检验 H1.4 |

指标：Brier（主）、LogLoss、AUC、校准（ECE，10 桶）。比较用配对 bootstrap（按 unit 重采样，10000 次），报告 Δ 与 95% CI。**预注册阈值**：`Brier(M3) ≤ Brier(M0) − 0.04` 且 CI 下界 > 0；`Brier(M3) ≤ Brier(M2) − 0.01` 作为“G 的中介特征有增量”的次要证据。

### 7.4 功效与样本量（公式 + 算例，假设值待试点校准）

配对小样本（McNemar）：
`n = ( z_{1-α/2}·√π_d + z_{1-β}·√(π_d − Δ²) )² / Δ²`，`π_d` = 不一致对比例，`Δ = p10 − p01`。

| 场景 | `π_d` | `Δ` | α | power | n（unit 对数） |
|---|---|---|---|---|---|
| 试点 P1 | 0.35 | 0.15 | 0.05 | 0.80 | 120 |
| 确证 C1 | 0.30 | 0.10 | 0.05 | 0.80 | 234 → 设计效应 1.1 → **360** |
| 确证 C2 | 0.30 | 0.08 | 0.05 | 0.80 | 364 → 设计效应 1.1 → **480** |

预测检验（Brier 差）：`n_test ≈ ( (z_{1-α/2}+z_{1-β})·σ_d / Δ_Brier )²`，`σ_d` = 每任务 Brier 差的 SD（保守取 0.15）。

| `Δ_Brier` | `σ_d` | n_test | 说明 |
|---|---|---|---|
| 0.04 | 0.18 | 159 → 160 | 主验收阈值（E1.4 采用） |
| 0.02 | 0.18 | 635 → 640 | 更严格阈值（预算 4 倍，列为扩展） |
| 0.06 | 0.18 | 71 → 72 | 试点可探测 |

**规模口径**：E1.1 的 MVP 用 80 unit 先跑通仪器（见实验设计文档 E1.1），P0 冒烟（20 unit）→ P1 试点的 120 unit 是 MVP 通过后的放大，两者不重复计样本。**总预算**：E1.3 确证集 360 unit × 4 臂 ≈ 1440 分支 + 360 基线 ≈ 1800 次续跑；E1.4 另需 640 unit（其中 320 复用）。每次 ~8 step × ~1 次调用 ≈ 14k 次 LLM 调用；按 3k prompt + 0.8k completion tokens/次估算，约 53M tokens；具体美元数由控制器预算表计算，写进 E1.1。

### 7.5 多重比较、聚类与稳健性

- 主分析：3 个主对比（`a1−a0`、`a1−a5`、`a1−a4`）× 2 个模式 = 6 个检验，BH-FDR q=0.05；同时报告未校正 CI（探索性）。
- 聚类：所有方差按 unit 聚类（bootstrap 重采样 unit，而非分支）。
- 稳健性：剔除 `leak=true`、剔除 `budget_exhausted`、剔除“首步即终止”的 unit；三者方向一致才进入结论。
- 模型版本：记录 `modelId` + provider 返回的版本指纹；若中途变更，按变更点分段分析。

### 7.6 确定性审计（D5 的执行细节）

温度 0 不等于确定。审计做法：随机抽 20 个分支，原样重跑 2 次，比较动作序列（工具名+参数哈希+顺序）：
- 一致率 ≥ 95%：把复本当“独立抽样”，主分析用配对 + 复本方差；
- 90%–95%：报告方差成分，主分析仍用配对，但把“复本”作为随机效应；
- < 90%：**停止主实验**，先修确定性（固定 provider 参数、禁用会引入随机性的工具、检查缓存），否则 ATE 的方差被低估。

---

## 8. 产物规范

### 8.1 行为因果图 `G`

```json
{
  "graphId": "G.dsh.v1",
  "protocolVersion": "bcp-dsh/1",
  "nodes": [
    {"id": "T:multi_hop_qa", "type": "stratifier"},
    {"id": "A:a1", "type": "treatment"},
    {"id": "M:cross_evidence_integration", "type": "mediator"},
    {"id": "Y:success", "type": "outcome"}
  ],
  "edges": [
    {"from": "A:a1", "to": "Y:success", "status": "identified", "estimate": 0.0, "ci": [0.0, 0.0], "n": 0, "replicates": 3},
    {"from": "T:multi_hop_qa", "to": "A:a1", "status": "assumed", "note": "策略选择，非随机"},
    {"from": "M:cross_evidence_integration", "to": "Y:success", "status": "unidentified", "note": "中介-结局混杂未排除"}
  ],
  "assumptions": ["A randomized within unit", "fork prefix equality", "no mediator-outcome confounding (NOT verified)"],
  "preregHash": "...",
  "createdAt": 0
}
```

边的 `status` 只有三种：`identified`（设计保证或干预定向）、`assumed`（外部先验/制度性假设）、`unidentified`（只能观察，不能声称）。**不允许**把 `unidentified` 的边画成实线后当结论用。

### 8.2 能力本体 `O`

```json
{
  "capabilityId": "cap.multi_hop.cross_evidence_integration",
  "label": "跨证据整合",
  "definition": "在多个文档/段落之间对齐实体并合成答案，单段不足以作答",
  "observableSignature": ["答案需合并≥2个证据片段", "单段基线失败"],
  "taskPatterns": ["multi_hop_qa"],
  "modules": [
    {"moduleType": "template", "ref": "tpl.multi_hop.v3", "role": "helpful",
     "evidence": [{"experimentId": "E1.1", "arm": "a1", "ard": 0.0, "ci": [0.0, 0.0], "n": 0, "level": "L2"}]}
  ],
  "falsification": "若 a1−a5 的 CI 含 0，则‘模式匹配’对该能力无因果贡献",
  "provenance": {"host": "dsh", "model": "", "version": "", "date": "", "protocol": "bcp-dsh/1"},
  "status": "hypothesis"
}
```

### 8.3 证据等级

| 等级 | 含义 | 进入本体的条件 |
|---|---|---|
| L0 | 仅先验/文献，无本项目数据 | 只作候选，不作结论 |
| L1 | 单宿主观察性关联（不成对） | 只作候选，不作结论 |
| L2 | 单宿主随机化对比 + ≥3 复本 + CI 不含 0 | 可写入 `status: supported`（单宿主） |
| L3 | L2 + 跨 ≥2 宿主复现（符号一致且 CI 不冲突） | 可写入 `status: supported`（跨宿主） |

### 8.4 报告卡

每个能力一页：定义、签名、适用模式、证据表（ATE/CATE/CI/n/复本/等级）、伤害率、成本、反例（哪些任务上失效）、版本与协议哈希。报告卡是论文附录的原材料，也是 R2 的输入。

---

## 9. 工程落地

### 9.1 文件级改动（预估）

| 文件 | 类型 | 内容 | 行数上限 |
|---|---|---|---|
| `src/experiment-domain.ts` | 新增 | 5 张表的 zod schema + `defineDomain` | <200 |
| `src/experiment-arms.ts` | 新增 | 臂定义、内容构造、安慰剂生成、泄漏审计 | <300 |
| `src/experiment-runner.ts` | 新增 | spool 监听、fork、create、注入、预算、停止 | <600 |
| `src/experiment-export.ts` | 新增 | JSONL 导出、哈希、数据字典 | <250 |
| `src/capture.ts` | 改 | 增加 experiment 投影器（不改既有语义） | 增量 <100 |
| `src/index.ts` | 改 | 注册 runner（`experimentMode` 开启时）+ 配置项 | 增量 <30 |
| `python/reasoning_memory_core/experiment_stats.py` | 新增 | 配对 ARD/CATE/预测指标/rescue-harm/双跑一致 | <400 |
| `python/reasoning_memory_core/service.py` | 改 | 新 operation `experiment_estimate` | 增量 <20 |
| `scripts/exp/controller.py` | 新增 | unit 生成、随机化、spool、验证器调用、报告 | <500 |
| `scripts/exp/verifiers/` | 新增 | multi_hop / code_synthesis 验证器 | 各 <150 |
| `test/test_experiment.py` | 新增 | 估计器/边界/确定性 | — |
| `test/experiment.test.mjs` | 新增 | domain additive、spool、fork 等价、预算 | — |

遵守 `docs/ARCHITECTURE.md`：组合根唯一、工具间不互相 import、层不 import tools、单文件 ≤900 行、Python 纯 stdlib、不持久化 CoT。

### 9.2 里程碑

| 里程碑 | 内容 | 验收 |
|---|---|---|
| M0（1 周） | B0 技术探针：确认 `agents.create` 工厂可用、`sessions.fork` 边界语义、`pre-step` 注入生效、温度可设 | 一份 `docs/exp/B0-probe.md`：每条结论 + 证据（代码位置/复现命令） |
| M1（2 周） | domain + 导出 + 双跑一致性 | `npm test` 全绿；导出→独立脚本重算差 <1e-9 |
| M2（2 周） | Forker/Injector + 臂 a0/a1/a4/a5/a6 | fork 等价性 100%；注入生效可观测；泄漏审计可运行 |
| M3（2 周） | 控制器 + 验证器 + 试点 P1（120 unit） | 试点报告：ATE 点估计 + CI + rescue/harm + 成本 |
| M4（2 周） | 确证 C1（360 unit）+ 预注册 + 偏离日志 + 报告卡 | 验收线 §1.5 逐条判定；`G_v1`/`O_v1` 导出 |

### 9.3 测试策略

1. **fork 等价性单测**：同一 unit 的 3 个分支，`eventsHash` 全等；
2. **注入生效测试**：mock 宿主里断言 `pre-step` 收到的 messages 含注入块，且不改变工具 schema；
3. **确定性**：同一输入双跑，`experiment_stats` 输出逐字节一致；
4. **预算**：`maxSteps`/`maxTokens` 触发时状态为 `budget_exhausted`，不抛异常；
5. **泄漏审计**：构造含答案的模板，必须被标记；
6. **不变量**：`verify:structure` 通过；旧介质（无 experiment domain）可正常打开；
7. **对抗**：模型尝试调用 `memory_*` 之外的工具名无效；实验服务不可被工具面板发现。

### 9.4 与仓库不变量的冲突排查

- storage v1 additive：新 domain 独立，不改旧 6 个；✅
- 不存 CoT/工具参数：分支记录只存哈希、长度、动作名、token；✅
- 工具面稳定：不加新工具；✅
- 结构校验：新文件分层正确、行数达标；✅
- 默认关闭零回归：`experimentMode='off'` 时与 v0.8.0 逐字节一致；✅（需测试锁定）

---

## 10. 风险与缓解

| 风险 | 概率 | 影响 | 早期信号 | 缓解 |
|---|---|---|---|---|
| `agents.create` 工厂不可用 / fork 边界不接受 | 中 | 高（M0 卡住） | B0 探针失败 | 降级为 `fork + resume` 或“前缀重放 + 等价性审计”（§11.2） |
| 温度 0 仍不确定 | 中 | 中（方差低估） | 确定性审计 <90% | 停主实验，固定 provider 参数/加复本/换模型 |
| 任务记忆污染（公开集） | 中 | 高（结论虚高） | 公开集与本地集效应差异大 | MVP 用本地新编任务；公开集只作扩展并分层报告 |
| 模板泄漏答案 | 低 | 高 | 泄漏审计命中 | 剔除 + 报告剔除率；改进模板构造 |
| 成本超预算 | 中 | 中 | 试点单位成本 > 预估 1.5× | 两级预算、按 unit 熔断、缩小臂数 |
| 伤害率被忽略 | 中 | 高（伦理/审稿） | harm > 5% | H1.5 预注册；报告卡必含伤害率 |
| 弱宿主无法 fork | 高（Trae/Codex） | 中（偏差） | 适配器能力探测 | 显式降级 + 等价性审计 + 偏差量化 |
| 模型版本漂移 | 高 | 中 | 版本指纹变化 | 分段分析；R4 的版本化机制 |
| 审稿人质疑“新瓶装旧酒” | 中 | 高 | — | §2.3 的差异化表述 + R2/R3 的机制层结果 |

---

## 11. 与 Trae / Codex 的适配器

### 11.1 HostAdapter 接口（草案）

```ts
interface HostAdapter {
  id: 'dsh' | 'trae' | 'codex' | 'gpt-api' | 'claude-api'
  capabilities: {
    fork: boolean
    stepInjection: boolean
    eventStream: boolean
    programmaticDrive: boolean
    temperatureControl: boolean
  }
  // 返回一个可执行的分支句柄；不具备的能力由降级实现补齐
  createBranch(seed: SeedRef, arm: Arm): Promise<BranchHandle>
  awaitBranch(handle: BranchHandle): Promise<BranchResult>
  probeEquivalence(sample: SeedRef[]): Promise<EquivalenceReport>  // fork vs replay 的偏差
}
```

### 11.2 能力矩阵与降级

| 能力 | DSH | Trae（待核实） | Codex（待核实） | 降级策略 |
|---|---|---|---|---|
| fork | ✅ | ❓ | ❓ | 前缀重放：用 seed 事件重建消息历史，温度 0；**必须**跑 `probeEquivalence`，报告首步动作一致率 |
| 步骤注入 | ✅ | 消息级 | 消息/文件级 | 在“下一个用户消息”里注入，语义从“步骤内”降为“轮次间”，结论限定 |
| 事件流 | ✅ | 日志导出 | 日志导出 | 解析日志为统一事件；缺失字段记 `unknown` |
| 程序化驱动 | ✅ | CLI/API | CLI | 外部进程 + 轮询终态 |
| 温度 | ✅ | ❓ | ❓ | 不可控则记 `temperature=unknown`，作为协变量 |

### 11.3 跨宿主一致性检验

- 同一任务集（≥60 unit）、同一臂集、同一预算，在 2 个宿主上跑；
- 主指标：ATE 符号一致率、CATE 秩相关（Spearman）、图结构相似度（Jaccard 边重叠）；
- 预注册阈值：符号一致率 ≥ 75%（H1.6）、CATE 秩相关 ≥ 0.5（探索性）；
- 若不一致：优先怀疑“降级”引入的偏差，用 `probeEquivalence` 定位，而不是直接宣布“跨模型不可迁移”。

---

## 12. 论文呈现与后续接口

### 12.1 图表规划（对应开题§8 预期成果）

> 图号为分册内临时编号；合稿后以《实验设计文档》§12.2 的全局编号为准（本分册架构图对应 Fig.1，配对示意对应 Fig.3，Pareto 对应 Fig.5，本体摘要对应 Tab.1；ATE 森林图与 rescue/harm 分解在 Results 新增 Fig.9/Fig.10）。

| 编号 | 内容 | 数据来源 | 放在 |
|---|---|---|---|
| Fig.1 | BCP-DSH 架构与三方分离 | 本文 §4 | Method |
| Fig.2 | 配对分支示意（同前缀、多臂） | §4.5 | Method |
| Fig.3 | 各模式 ATE 森林图（ARD + 95% CI） | E1.1/E1.4 | Results |
| Fig.4 | rescue/harm 分解 | E1.1 | Results |
| Fig.5 | 行为因果图 `G_v1`（实线=identified，虚线=assumed，点线=unidentified） | E1.4 | Results |
| Fig.6 | 成本–精度 Pareto（宿主 × 臂） | E1.2 | Results |
| Table 1 | 能力本体摘要（能力 × 模式 × 证据等级 × ATE） | E1.4 | Results |
| Table 2 | 预测性检验（M0–M3 × Brier/LogLoss/AUC/ECE） | E1.4 | Results |

### 12.2 交给 R2 的先验包

R2 需要的是“去哪找模块”的先验，而不是“模块一定在哪儿”的断言。先验包包含：
1. 能力本体 `O_v1` 的 `capabilityId → taskPatterns → 行为层模块类型` 映射（只给类型与方向，不给具体层/头）；
2. 每个能力的“可观测签名”（用于在本地模型上构造对应的探针任务）；
3. 每个能力的“失败模式”（用于构造反事实/擦除实验）；
4. **负面先验**：哪些模式上激活无效应或有害（R2 不必再花算力去找）。

先验包必须带 `evidenceLevel`；R2 只允许把 L2+ 的先验当“候选生成器”，不允许当“结论”。

### 12.3 交给 R3 的仪器复用

- Injector 的“步骤边界 + 内容块 + 预算”抽象直接复用为机制层激活执行器；
- 分支/结局/成本 schema 复用，只把 `armId` 从“内容策略”换成“模块+强度”；
- 预注册与偏离日志流程复用；
- `probeEquivalence` 复用为“激活执行器在新模型上的等价性检查”。

### 12.4 论文贡献句（本步支撑的部分）

> 我们提出并开源 BCP-DSH：一个把“步骤级能力激活”变成可随机化、可分支、可审计实验的宿主级仪器；据此在 DSH 上给出首个**可迁移到机制层**的行为因果图与能力本体，并用配对分支证明“模式匹配”相对同格式随机/错配对照具有独立因果贡献（或诚实地报告其不存在）。

---

## 附录 A：DSH 契约证据（本机核实）

| 断言 | 证据 |
|---|---|
| 会话可 fork 到指定边界 | `node_modules/@deepseek-ai/dsh-session/lib/types/index.d.ts:406-413`（`fork(source, boundary?, childSessionId?)`） |
| fork 记 lineage 与 seed 长度 | `.../dsh-session/lib/types/types.d.ts:53-59`（`parentSession`/`seedLength`） |
| 可按 seed 创建 agent 分支 | `.../dsh-agent/lib/types/index.d.ts:65-118`（`CreateAgentOptions.seed/meta/setup`）、`:288`（`create`） |
| 步骤级消息替换 | `.../dsh-agent/lib/types/runtime-types.d.ts:224-241`（`agent/pre-step` waterfall） |
| 请求配置替换 | `.../dsh-agent/lib/types/runtime-types.d.ts:242-259`（`agent/request`，可换 temperature） |
| 上下文注入 | `.../dsh-agent/lib/types/runtime-types.d.ts:124-132`（`agent.inject`） |
| 无 seed 字段 | `.../dsh-llm/lib/types/call-config.d.ts:16-23`；`.../dsh-llm/lib/types/types.d.ts:312-348` |
| 事件流 | `.../dsh-session/lib/types/index.d.ts:55-66`（`session/event`） |

> 以上是“契约层”证据；`agents.create` 需要部署侧注册 creation factory（`AgentRegistry` 注释提到 factory 槽位），因此 M0 必须先做 B0 探针。**未验证的 API 不得写进论文的“已实现”部分。**

## 附录 B：预注册模板（本步最小集）

```
1. 研究问题与假设（H1.1–H1.6，含证伪条件）
2. 主/次终点（Brier 为主；ARD 为主；rescue/harm 为必报次终点）
3. 处置与对照（a0–a6，内容构造规则，泄漏审计）
4. 随机化（每 unit 全臂；臂序种子；分层 T×难度）
5. 样本量（公式 + 假设值 + 试点校准规则）
6. 分析计划（估计器、聚类、BH-FDR、稳健性剔除）
7. 停止规则（固定 n；预算熔断）
8. 偏离日志（任何偏离必须记录时间、原因、影响）
9. 版本（模型、协议、验证器、代码 commit）
10. 数据与代码发布范围（不含 CoT/提示词原文）
```

## 附录 C：术语

| 术语 | 含义 |
|---|---|
| BCP-DSH | 本步的探针仪器（Behavioral Causal Probe on DSH） |
| 臂（arm） | 一种处置（a0–a6） |
| 分支（branch） | fork 后的一条续跑轨迹 |
| unit | 一个任务实例 × 一个分支点的实验单元 |
| 承诺点 | 计划已定、执行未开始的步骤边界 |
| 证据等级 | L0–L3（§8.3） |
| rescue / harm | 基线失败→激活成功 / 基线成功→激活失败 |
| 降级（degradation） | 弱宿主上用重放/轮次注入替代 fork/步骤注入 |
