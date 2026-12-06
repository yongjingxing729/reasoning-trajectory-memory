# benchmark：因果推理轨迹复用

本目录定义并实现一个**能体现「因果推理轨迹复用」**的基准：不是只问"检索对没对上"，而是问三件可证伪的事——

1. **图恢复**：系统能否从轨迹恢复出已知的因果结构（真值线）；
2. **机制复用**：能否把机制搬到「表面不同但机制相同」的留出任务上；
3. **负控制**：能否拒绝「表面很像但机制错误」的任务（而非靠语义相似瞎匹配）。

外加两个行为/结局层证据：**adherence**（实际动作是否跟着派生计划走）与 **ITT**（注入 vs 安慰剂的结局风险差）。

v1 新增**三档迁移距离阶梯**（`docs/benchmark-transfer-ladder.md`）：`difficulty` 不再是 `1..3` 占位符，而是「复制 / 选子图 / 改步骤迁移」的复用操作阶梯，与 `role`、`abstraction`、`arm` 构成四条正交轴。

## 文件格式（schemaVersion 1）

- `data/*.jsonl`：每行一个 JSON 记录（见下）。
- `data/*.manifest.json`：切分/种子/各角色与各档计数/机制库真值摘要。
- 校验器 `validate_benchmark.py`：逐记录返回问题清单，空清单 = 合法。

### 一条记录的字段

```jsonc
{
  "schemaVersion": 1,
  "record": {
    "episodeId": "code_config_timeout-0-src",   // 全局唯一
    "split": "train",                            // train|dev|test（按 taskFamily 切分防泄漏）
    "taskFamily": "code_synthesis",              // 防泄漏切分键
    "taskPattern": "code_synthesis",             // 7 类任务模式
    "difficulty": 1,                             // 1=direct, 2=select, 3=adapt（语义由 transferSpec.level 接管）
    "abstraction": "concrete",                   // 第四条轴：concrete | partial | abstract
    "role": "source",                            // source | target_compatible | target_mismatch
    "arm": "scm",                                // scm | placebo | no_memory（ITT 曝光臂）
    "surfaceGroup": "code_config_timeout",
    "mechanismId": "code_config_timeout",        // 目标自身机制 ID（select/adapt 目标为 __select/__adapt 变体）
    "task": { "taskDesc": "...", "goal": "任务成功" },
    "variables": [                               // 外部可观察变量（= causalModel 节点）
      { "id": "a1", "kind": "action", "text": "调高超时参数", "timeIndex": 1, "source": "event_log" }
    ],
    "goldScm": {                                 // 真值（仅合成线存在）
      "mechanismId": "code_config_timeout",
      "edges": [
        { "edgeId": "a1_s1", "sourceId": "a1", "targetId": "s1", "type": "causal",
          "evidenceLevel": "intervention_supported", "estimand": "E[Y|do(a1)] - E[Y|do(a1')]" }
      ]
    },
    "transferSpec": {                            // v1 迁移阶梯金标准（source/mismatch 为平凡值）
      "level": "direct",                         // direct | select | adapt
      "sVariables": [],                          // Pearl&Bareinboim 差异边（adapt 档非空）
      "sharedBackbone": { "edgeIds": ["a1_s1"], "fraction": 1.0 },  // 可复用子图（L1=全部；L2=任意非前缀子集）
      "goldEditPlan": { "edges": [] },           // L3 边级 rewire 金标准
      "sourceRef": null                          // 复用来源（target_compatible 指向 source episode）
    },
    "causalFrame": {                             // 认识论标记：因果是观察者投射的因向量，不是客观真相
      "observer": "benchmark-author",            // 谁投射了这个因果
      "basis": "projection"                      // projection（投射/习惯）
    },
    "outcome": { "value": "success", "verifier": "合成验证器" }
  }
}
```

### 三档迁移距离（`transferSpec.level`）

| level | 复用操作 | 环境（S-变量） | 可复用部分 | 金标准打分依据 |
|---|---|---|---|---|
| `direct` | 整段**原样复制** | S=∅ | 全部因果边 `fraction=1` | 图恢复（recall/precision/SHD） |
| `select` | **挑出共同点**（任意非前缀子图） | S=∅ | 源因果边的任意子集 `0<fraction<1` | `sharedBackbone` 上的**子图 P/R + 过度迁移率** |
| `adapt` | **改步骤迁移** | S≠∅（环境节点被替换） | 非 S-邻接边 | `goldEditPlan` 上的**编辑 P/R + S-变量识别率** |

### 负控制（`role`）

| role | 机制 | 表面 | 测什么 |
|---|---|---|---|
| `source` | 正确 | 规范命名 | 机制演示（训练/记忆来源） |
| `target_compatible` | **正确**（direct 同、select 共享子图、adapt 已 rewire） | 按 `abstraction` 改名 | 机制复用：三档迁移都应成功 |
| `target_mismatch` | **错误**（`__decoy`：与源**边不相交**的伪装结构） | 与 source **同表面** | 负控制：表面像、机制错 → 应拒绝复用 |

`goldScm` 只有合成线有——它让图恢复/机制判别/子图复用/编辑迁移都有**可复现真值**，不会靠主观打分。`__decoy` 用与源因果边**不相交**的前向边集，确保负控制与 compatible 目标可判别（而不是 7 条机制互相相似导致的判别差过小）。

## 指标

- **图恢复**（合成线）：边级 recall / precision / **SHD**，对 `goldScm.edges`；按 `role` 与 `level` 分桶。
- **机制判别**：`target_compatible` 与 `target_mismatch` 的机制匹配分差异（须显著大于 0，才算"按机制而非按表面复用"）。
- **子图复用（L2）**：对 `sharedBackbone.edgeIds` 的复用 P/R + **过度迁移率**（复用了非 backbone 边占比）。
- **编辑迁移（L3）**：对 `goldEditPlan.edges` 的编辑 P/R（改对/漏改/错改）。
- **ITT**：`scm` vs `placebo` 臂结局风险差 + 95% CI（复用 `scm_stats`）；`placebo` 与 `no_memory` 在构造上同分布（若测出安慰剂有独立效应即生成器 bug）。
- **adherence**：实际动作序列 vs 派生计划的 LCS 对齐率（复用 `scm_reuse.adherence_ratio`）。

`evaluate.py` 目前接的是插件自身的**时序链提取器**（规则基），如实报告它在三档上的 recall/precision 缺口（这正是证据过滤/人类裁决层要补的）；并输出 `transferConsistency`（生成器真值自洽性，应 100% 一致）。

## 合成线 vs 真实线

- **合成线**（本目录已实现）：`synthetic_scm.py` 的 7 条机制库 + 三档迁移阶梯 + `generate_dataset.py` 种子化生成，带真值。用于估计量效度、图恢复、负控制、子图/编辑迁移的地基（实验设计 E1.3）。
- **真实线**：用真实环境数据集（ALFWorld / WebArena / τ-bench / LoCoMo / Causal-LoCoMo 等）经转换器映射到同一格式，**无真值**，只能靠设计诊断（前缀一致、臂序平衡、安慰剂、ICC）。可落地数据集、许可与获取方式见 `BENCHMARK_CATALOG.md`（由调研生成，逐条核实）。

## 诚实边界

- 合成线的 `p_correct/p_mismatch`、共享 backbone、编辑脚本是**预设真值**，不是经验结论；安慰剂无效应是**构造前提**，不是待检验结论（实验设计 E1.3）。
- **因果是投射，不是真相**（`causalFrame.basis="projection"`）：`goldScm` 是基准作者投射的因向量（观察习惯），本基准只测"系统是否采纳同一投射并迁移"，不声称发现了客观因果机制；`__decoy` 是**另一个观察者的不同投射**，而非"错误机制"。
- 三档难度是**迁移距离**的单轴近似，不等于"认知难度"；`abstraction` 是正交轴，需单独打标，否则会混入难度。
- 本基准只测「格式与真值线可复现」，不声称任何真实环境结果；真实数据须自行按许可获取并经转换器后进入评测。

## 生成与校验

```sh
python test/benchmark/generate_dataset.py --seed 2026 --episodes 3 --split train --out test/benchmark/data/synthetic-train.jsonl
python test/benchmark/evaluate.py test/benchmark/data/synthetic-train.jsonl --report test/benchmark/data/synthetic-train.report.md
```
