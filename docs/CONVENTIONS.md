# 实验设计文档 · 共享约定（五人团队内部规范）

> 本文件是《实验设计文档》各分册的唯一口径来源。写任何分册前先读完本文件；冲突时以本文件为准，并在交付说明里指出冲突点。
> 版本：v1（2026-11-27）。依据：`docs/_proposal_extract.txt`（开题报告全文抽取，逐行引用时用其小节号）+ 本仓库 `docs/ARCHITECTURE.md`、`docs/spec-0.6.0/0.7.0/0.8.0.md`、`docs/research-notes/09-causal-activation.md`。

---

## 1. 论文与实验的对应关系（不得改动）

开题报告的可执行骨架是 §6.2 的四条路线，本文件与所有分册严格沿用：

| 路线 | 名称 | 阶段 | 本仓库/本团队落地 |
|---|---|---|---|
| R1 | 行为层因果建模（云端，先行） | 第一阶段 | **DSH 插件端到端为第一单元**；GPT/Claude/Trae 通过宿主适配器复用同一协议 |
| R2 | 因果提取（本地白箱） | 第二阶段 | causal tracing / SFC / causal abstraction + 可辨识性约束 |
| R3 | 因果门控激活（本地白箱） | 第二阶段 | 干预验证筛模块 + 学习式「何时/哪个/多强」 |
| R4 | 生命周期闭环与跨模型迁移 | 第二阶段收口 | 沉淀固化、跨任务/跨会话/跨模型迁移 |

对应开题报告验收条款（必须逐条出现在实验卡里）：
- R1：留出任务上行为因果图的预测精度 ≥「总是激活」基线（≥3 随机种子，报告方差/CI）（§6.2 R1）。
- R2：擦除干预后子目标成功率显著下降（p<0.05，≥3 seeds），随机方向干预为安慰剂（§6.2 R2）。
- R3：注入模板+因果门控激活 > 仅注入模板 > 仅相关式激活（报告效应量与 CI）（§6.2 R3）。
- R4：迁移后 interchange-intervention accuracy 不低于阈值（DAS 式度量）（§6.2 R4）。
- 消融五条（§6.5）与因果验证两层（§6.6）必须被 §8 消融矩阵覆盖。
- 诚实边界（§2.4）与两阶段分离理由（§6.1）是所有卡片的「越界声明」栏的模板。

## 2. 符号表（全册统一）

| 符号 | 含义 | 操作化 |
|---|---|---|
| `T` | 任务模式 | 7 类：`multi_hop_qa` / `code_synthesis` / `tool_orchestration` / `gui_operation` / `long_horizon_planning` / `numeric_search` / `general`（仓库 `causal-domain.ts` 已有枚举） |
| `A` | 激活策略（处置） | 行为层：`a0` 无激活 / `a1` 策略模板注入 / `a2` 记忆检索注入 / `a3` 技能加载 / `a4` 安慰剂 / `a5` 错配模式 / `a6` no-op（见 §4）；机制层：模块集合 + 强度 |
| `M` | 步骤级能力需求/中介 | 行为层：计划声明的模块需求、检索命中、步骤对齐；机制层：模块激活量 |
| `Y` | 结局 | 主：程序验证器的任务成功（0/1）；次：子目标分、轮次、token、成本 |
| `X` | 协变量/分层 | 任务族、难度、前缀长度、模型与版本、工具集、预算 |
| `G` | 行为因果图 | 节点 `T, A, M, Y`（+`X` 分层），边为可干预/可检验的因果声明 |
| `O` | 能力本体 | 能力节点 + 可观测签名 + 适用 `T` + 行为层模块需求 + 证据（ATE/CATE/CI/n/来源） |
| `k` | 分支点（步骤序号） | 配对 continuation 的分叉边界（session 事件 seq） |

统计口径：主报告一律给**绝对风险差（ARD, 百分点）+ 95% CI + n + 重复数**；比值类（RR/OR）只作补充。p 值只作辅助，不写「p<0.05 即证明」。

## 3. 实验卡模板（每个实验必须一字不差地用这 11 个字段）

```
### E{阶段}.{序号} {实验名}
- **一句话目的**：
- **研究问题与假设**：H{x}（可证伪表述 + 预注册的证伪条件）
- **设计类型**：paired / cluster-randomized / factorial 2×k / 观察性 + 干预定向（写清因子与水平）
- **数据与任务**：来源、规模、划分（train/dev/test 按什么分）、污染控制
- **处置与对照**：do() 的具体实现；安慰剂/错配对照；消解检验
- **测量**：主指标（公式或精确定义）、次指标、判定器（谁判、怎么判、盲法）
- **样本量与功效**：n、每臂 n、α、power、假设效应量、算法依据（公式或工具）
- **分析计划**：估计器、模型、聚类/配对结构、CI、多重比较、敏感性分析
- **证伪与停止规则**：什么结果算假设不成立；固定 n 还是序贯（序贯必须预注册 α 消耗）
- **产出物**：数据表、图、代码、预注册文件
- **依赖与风险**：依赖哪个实验/资产；最大风险与缓解
- **负责人**：C/H/M/E/L（可加"支持"）
```

## 4. 处置与对照的标准定义（行为层，R1/E1 必用）

| 臂 | 名称 | 注入内容 | 作用 |
|---|---|---|---|
| `a0` | 无激活 | 不注入任何内容（分支后直接续跑） | 基线 |
| `a1` | 模式匹配模板 | 与 `T` 匹配的策略模板全文（仓库 `memory_plan_task`/模板库产物） | 主处置 |
| `a2` | 记忆检索 | 检索到的 k 条经验记忆（含推理教训） | 主处置 |
| `a3` | 技能加载 | 已发布技能正文（可执行步骤） | 主处置 |
| `a4` | 安慰剂（同格式随机） | 与 `a1` 同 schema、同长度桶、`T` 不匹配的模板 | 排除「格式/长度/额外上下文」效应 |
| `a5` | 错配模式 | 与 `T` 错配但高质量、格式一致的模板 | 分离「模式条件化的因果内容」 |
| `a6` | no-op | 等长但语义中性的填充文本 | 排除「多一段文本」效应 |

主对比：`a1−a0`（或 `a2−a0`/`a3−a0`）；关键负对照：`a1−a5`（模式匹配是否真的重要）、`a1−a4`。任何「净效应」必须同时报告 **rescue（a0 失败→a1 成功）** 与 **harm（a0 成功→a1 失败）** 两个方向（依据 2026 年 harness 因果评估的教训，见 §5.3）。

## 5. 全局方法论锚点（写卡片时必须至少引用 3 条，并说明它改变了哪个设计决定）

1. **因果之梯**（Pearl）：R1 只到「干预」层，不声称反事实；反事实只出现在 R2/R3 的 interchange intervention 与信用分配里。（开题 §2.4 [52]）
2. **文本因果推断的识别纪律**：处置、结局、中介的识别假设必须显式写出；观察性估计只能作稳健性对照，主估计靠随机化。（Feder et al., TACL 2022, https://arxiv.org/abs/2109.00725 ；Egami et al. DSL, https://arxiv.org/abs/1802.02163 ）
3. **agent 评测必须成本受控、方差受控**：报告 accuracy–cost Pareto、留出集、多次重复的方差，而不是单次最优数字。（Kapoor et al., *AI Agents That Matter*, https://arxiv.org/abs/2407.01502 ；Bouthillier et al., https://arxiv.org/abs/2103.03098 ；Henderson et al., https://arxiv.org/abs/1709.06560 ）
4. **可靠性指标而非单次通过率**：`pass^k`（同任务 k 次全对的概率）比 `pass@1` 更能暴露不稳定性。（Yao et al., τ-bench, https://arxiv.org/abs/2406.12045 ）
5. **agent 轨迹上的动态因果干预已有方法论先行者**：随机化干预、从同一执行状态比较、rescue/harm 分解、上下文相关干预策略。（Sawarni et al., 2026, https://arxiv.org/abs/2611.09792 ；Xiao et al., 2026, https://arxiv.org/abs/2610.00372 ；Shah, 2026, https://arxiv.org/abs/2606.08275 ）
6. **机制可解释性必须干预验证、必须防「可解释性幻觉」**：相关≠因果；探针需控制任务（selectivity）；随机向量对照要多次实现而非一次。（Bolukbasi et al., https://arxiv.org/abs/2104.07143 ；Hewitt & Liang, https://arxiv.org/abs/1909.03368 ；Zhang & Nanda, https://arxiv.org/abs/2309.16042 ）
7. **因果抽象有平凡化陷阱**：不限制编码复杂度，随机网络也能通过 interchange intervention；必须线性/低复杂度编码 + 证伪（causal scrubbing / IIA）。（Sutter et al., https://arxiv.org/abs/2507.08802 ；Geiger et al., https://arxiv.org/abs/2301.04709 ；Chan et al., causal scrubbing, https://www.alignmentforum.org/posts/JvZhhzycHu2Yd57RN ）
8. **发现要能规模化**：attribution patching / ACDC / circuit tracing 是「先用线性近似筛选、再少量精确干预验证」的两级范式；不允许对每个模块做全扫描。（Nanda 2023 attribution patching；Conmy et al., https://arxiv.org/abs/2304.14997 ；Anthropic circuit tracing, https://transformer-circuits.pub/2025/attribution-graphs/methods.html ）
9. **跨模型对齐有现成工具**：crosscoders / model diffing 可用于 R4 的特征对齐与迁移度量。（https://transformer-circuits.pub/2024/crosscoders/ ）
10. **经验复用会反噬**：不是所有技能/经验都有正增益，必须用随机化对照测「帮助/伤害」，并检查低于无经验基线的风险。（Wang et al., *Not All Skills Help*, https://arxiv.org/abs/2606.15390 ；开题 §6.5 风险检查）

## 6. 本机与宿主事实（写工程相关卡片时必须遵守）

- DSH 会话支持**真分支**：`ctx.sessions.fork(source, boundary?, childSessionId?)`，`boundary` 是含端事件 seq；header 记 `parentSession`/`seedLength`（证据：`node_modules/@deepseek-ai/dsh-session/lib/types/index.d.ts:406-413`、`types.d.ts:53-59`）。配对 continuation 不需要「重放前缀」。
- 干预面：`agent/pre-step` waterfall 可替换进入该步的消息；`agent/request` waterfall 可替换 `LlmCallConfig`（temperature 等，但不能改消息）；`agent.inject()` 可注入模型可见上下文；工具按 agent 作用域限制（证据：`dsh-agent/lib/types/runtime-types.d.ts:124-132, 224-259`）。
- `LlmCallConfig`/`GenerateOptions` **没有 seed 字段**（只有 temperature/maxTokens/stop/reasoningEffort）：因此「≥3 随机种子」必须实现为 **≥3 个独立复本 + 臂序随机化**，并把复本间方差作为随机性估计；不得声称「固定 seed 可复现」（证据：`dsh-llm/lib/types/call-config.d.ts:16-23`、`types.d.ts:312-348`）。
- 存储：`storageDomain` v1 只允许 additive（新字段必须 zod `.default()`，不 bump version，不改名/删字段）；事件日志必须有 FIFO 上限（仓库 `docs/ARCHITECTURE.md` §6.1）。
- 插件不持久化原始 CoT/工具参数/完整提示（仓库 §6.2）；实验事件只能存抽象动作、序号、成败、token、成本与哈希。
- 唯一组合根 `src/index.ts`；工具层不得互相 import；`npm test` = tsc + verify:structure + Python + Node（`docs/ARCHITECTURE.md` §2）。

## 7. 越界声明模板（每张卡最后一行必须写）

> 越界：本实验不声称 ___（例：定位了模型内部权重模块 / 反事实结论 / 跨模型可迁移），原因 ___（无权重访问 / 未满足 sequential ignorability / 未做 IIA）。行为层结论不得冒名为机制层结论（开题 §2.4）。

## 8. 交付与质量要求

- 只写你负责的分册文件：`docs/_drafts/part-{c,h,m,e,l}.md`；**不要改仓库代码、不要改其它分册**。
- 中文；Markdown；表格优先；每张实验卡 800–1500 字，分册总计 4000–7000 字（宁深不滥）。
- 任何新引用必须给出可点开的链接，并在括号里写一句「它改变了本设计的哪个决定」；无法核实的引用一律不写（可写「待核实」并说明）。禁止编造数字、arXiv 编号、会议名。
- 数字（样本量、阈值、效应量）必须能由公式或工具推出；写清假设值。初步设计允许「占位 + 待试点校准」，但必须标注。
- 每个分册末尾附：`## 自检` —— 列出（a）覆盖的开题条款，（b）引用的方法论锚点（≥3），（c）仍存的不确定性/待核实项。
