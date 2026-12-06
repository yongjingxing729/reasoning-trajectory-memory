# 推理轨迹记忆

一个 DeepSeek Harness bundle：把会话中的工具调用轨迹变成可复用的策略记忆、推理图，并用因果效用估计参与检索排序。无独立服务、无 MCP server、无任务数据库。

## 功能

1. **捕获** — 监听当前会话 `session/event`，归纳轨迹（工具序列、结果、验证器输出）。
2. **蒸馏** — `memory_end_task` 时蒸馏教训为策略记忆，每条带版本 1 推理图（`context / premise / inference / action / evidence / conclusion / failure` 节点与类型化关系）。
3. **规划** — `memory_plan_task` 把当前任务分入七类任务模式之一，返回带步骤级模块需求的匹配策略模板。
4. **检索** — 语义、词法、图与（可选）向量多路融合排序，带正反配额。
5. **因果效用** — 分层反事实估计器（`do(retrieve)`、`do(distill)`）计算带 Simpson 旗标审计的有界效用倍率（限幅 0.8–1.2，与 Beta 反馈同带宽）。
6. **文档** — 用 `memory_import_document` 导入开发规范，做推理感知检索（分块链接、多跳展开）。
7. **反馈** — `memory_feedback` 对当前任务实际用过的记忆/模板给 helpful/harmful/neutral 评分。

## 使用

1. 在 DSH 插件页「添加插件」选择本目录安装。
2. 若本机 PATH 无 Python 3.10+，配置 `pythonExecutable`。
3. 任务中由 Agent 调 `memory_plan_task`、`memory_retrieve`，任务结束调 `memory_end_task`。
4. 用 `memory_feedback` 评价实际用到的记忆。

## 因果边界

推理图是候选依赖摘要，**不是已验证的结构因果模型**：`precedes`、`supports`、`explains` 等边没有逐边干预证据。因果效用引擎估计的是“检索/蒸馏动作对任务结局”的效应，不认证图内单条边。任何边要被当作因果边，都需要专家审核与干预证据（见 `docs/research-report-causal-trajectory-reuse.md`）。

## 环境要求

- 提供标准 `storageDomain` 能力的 DSH profile。
- 本机可调用 Python 3.10+（Windows 默认命令 `python`，其他平台 `python3`）。
- 可选：Qdrant + embedding 端点以启用向量索引。

## 局限

- 记忆由轨迹摘要蒸馏而来；原始提示、工具输出与 CoT 不持久化。
- 插件无法独立证明 Agent 真的使用了检索到的记忆；反馈是自报数据。
- 离线评估脚本与本地结构守卫不随 bundle 发布。
