# 合成因果复用基准 · 评测报告

- 记录数：210

## 图恢复（我们自己的规则提取器 vs 合成真值）

| role | recall | precision | F1 | SHD |
|---|---|---|---|---|
| source | 0.7167 | 0.3878 | 0.5 | 5.4286 |
| target_compatible | 0.6188 | 0.3353 | 0.4322 | 6.1633 |
| target_mismatch | 0.1182 | 0.0714 | 0.0882 | 9.0 |

## 机制复用判别（gold 边集 Jaccard：source vs 目标）

- compatible 均值：0.5949
- mismatch 均值：0.0
- 判别差（compatible − mismatch）：0.5949

## 真实复用系统（memory_scm_match → derive）

- 选择准确率：0.8231
- select（给定正确选择）：{"precision": 1.0, "recall": 1.0, "overTransfer": 0.0}
- adapt（给定正确选择）：{"precision": 1.0, "recall": 1.0}
- 说明：real reuse = match (kind-level edge-structure stage-2) -> derive (reuse_mode select/adapt); the remaining gap is identifying the backbone (L2) / S-variables (L3) from the target — graph recovery

## ITT（scm vs placebo 风险差 + 95% CI）

- ARD：0.3286，CI：[0.1774, 0.4798]
- 各臂：{"scm": {"n": 70, "success": 55, "rate": 0.7857}, "placebo": {"n": 70, "success": 32, "rate": 0.4571}, "no_memory": {"n": 70, "success": 29, "rate": 0.4143}}
- 说明：ITT risk difference (SCM arm minus placebo arm) with a normal-approximation 95% CI; report n per arm.
