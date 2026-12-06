# reasoning-memory：因果推理轨迹复用

本会话通过 reasoning-memory MCP server 获得 `memory_*` 工具。使用规则：

1. 任务开始时用 `memory_plan_task` 分类并取策略模板；若返回 `scmPlan`，它是因果图派生的行为计划，**优先级高于语义模板**，按其步骤执行并逐条核对 `verifications`。
2. 用 `memory_scm_propose` 从当前轨迹提候选因果图（默认 temporal_only，成功不当作因果证据）；有 `memory_scm_pending_questions` 时把问题转达给用户，用 `memory_scm_submit_answer` 回填。
3. 任务结束用 `memory_scm_record_outcome` 记录臂与结局、`memory_scm_record_adherence` 记录实际动作序列对齐率。
4. 每一步结论都以工具返回为准，不臆造因果边；证据等级只由干预证据升级。
