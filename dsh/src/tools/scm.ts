// ScmTools — model-facing tool surface for the v0.9.0 causalModel layer.
//
// M1 scope (docs/step2-causal-graph-design.md §8.2): propose a candidate
// behaviour-level causal graph from a normalized event list (rules-based
// selection over extraction), store it in its own domain, and read it back.
// Every candidate edge defaults to temporal_only evidence and pending human
// review; the composite confidence favours the human channel but can never
// upgrade evidenceLevel. When scmEnabled is off the surface answers with a
// readable degraded payload instead of failing.

import type { Context } from '@deepseek-ai/cordis'
import { defineTool } from '@deepseek-ai/dsh-tools'
import type { JsonValue } from '@deepseek-ai/dsh-session'
import { randomUUID } from 'node:crypto'
import type { Runtime } from '../runtime.js'
import { causalModelSchema, scmAdherenceSchema, scmOutcomeSchema, scmQuestionSchema } from '../scm-domain.js'
import type { CausalModel, ScmQuestion } from '../scm-domain.js'
import { clipText, renderJson } from '../helpers.js'
import { runReasoningCore } from '../python.js'
import {
  SCM_ADHERENCE_OUTPUT_SCHEMA,
  SCM_ANSWER_OUTPUT_SCHEMA,
  SCM_DERIVE_PLAN_OUTPUT_SCHEMA,
  SCM_FREEZE_OUTPUT_SCHEMA,
  SCM_GET_OUTPUT_SCHEMA,
  SCM_INJECT_EMOTION_OUTPUT_SCHEMA,
  SCM_INJECT_RULE_OUTPUT_SCHEMA,
  SCM_VERIFY_RULE_NECESSITY_OUTPUT_SCHEMA,
  SCM_LIST_OUTPUT_SCHEMA,
  SCM_MATCH_OUTPUT_SCHEMA,
  SCM_OUTCOME_OUTPUT_SCHEMA,
  SCM_PENDING_QUESTIONS_OUTPUT_SCHEMA,
  SCM_PROPOSE_OUTPUT_SCHEMA,
  SCM_REVIEW_OUTPUT_SCHEMA,
  SCM_STATS_OUTPUT_SCHEMA,
} from '../scm-tool-schemas.js'
import type {
  ScmAdherenceResponse,
  ScmAnswerResponse,
  ScmAppliedEdge,
  ScmConstraint,
  ScmDerivePlanResponse,
  ScmEmotionStimulus,
  ScmEmotionStimulusSpec,
  ScmFreezeResponse,
  ScmGetResponse,
  ScmInjectEmotionResponse,
  ScmInjectRuleResponse,
  ScmVerifyRuleNecessityResponse,
  ScmListResponse,
  ScmMatchResponse,
  ScmOutcomeResponse,
  ScmPendingQuestionsResponse,
  ScmPlanStep,
  ScmProposeResponse,
  ScmQuestionView,
  ScmReviewResponse,
  ScmStatsResponse,
} from '../types.js'

const SCM_DISABLED_NOTE = 'The SCM surface is disabled; enable scmEnabled in the reasoning-memory plugin config to propose causal graphs.'

const toQuestionView = (question: ScmQuestion): ScmQuestionView => ({
  questionId: question.questionId,
  type: question.type,
  edgeIds: question.edgeIds,
  prompt: question.prompt,
  options: question.options,
  allowUnknown: question.allowUnknown,
  status: question.status,
})

export function registerScmTools(ctx: Context, rt: Runtime): void {
  const { config } = rt
  const { scmGraphs, scmQuestions, scmAdherence, scmOutcomes } = rt.storage

  ctx.tools.register(defineTool({
    name: 'memory_scm_propose',
    description: 'Propose a candidate behaviour-level causal graph from a normalized event list of the active task. Nodes are external observable variables (task condition, state, observation, action, validation, outcome) with time indexes; edges start as temporal_only evidence with pending human review. The graph is a hypothesis, not a verified causal model: success is never used as causal evidence, and human review cannot upgrade evidenceLevel without intervention evidence. Works when scmEnabled is on.',
    parameters: {
      events: {
        type: 'array', required: true,
        description: 'Normalized events in step order; each item: {stepIndex, text, kind?, source?} where kind is one of task_condition/initial_state/environment_state/observation/action/validation/outcome.',
        items: {
          type: 'object', additionalProperties: false,
          properties: {
            stepIndex: { type: 'integer', required: true },
            text: { type: 'string', required: true },
            kind: { type: 'string', enum: ['task_condition', 'initial_state', 'environment_state', 'observation', 'action', 'validation', 'outcome'] },
            source: { type: 'string', enum: ['event_log', 'agent_claim', 'system_inference', 'verifier', 'human'] },
          },
        },
      },
      verifier_text: { type: 'string', description: 'Independent verifier output for this task; appends a validation node and a definitional outcome edge.' },
      outcome: { type: 'string', enum: ['success', 'fail'], description: 'Task outcome label; only used to label the outcome node, never as causal evidence.' },
      graph_id: { type: 'string', description: 'Optional graph id; defaults to a generated scm_ id.' },
      question_budget: { type: 'integer', description: 'Maximum T1/T2 questions to emit; defaults to the configured scmQuestionBudget and is capped at 5.' },
    },
    output: { schema: SCM_PROPOSE_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmProposeResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, reason: 'disabled', note: SCM_DISABLED_NOTE }
      }
      const rawEvents = Array.isArray(args.events) ? args.events : []
      const events = rawEvents.slice(0, 64).map((event: any) => ({
        stepIndex: Number.isInteger(event.stepIndex) ? event.stepIndex : 0,
        text: clipText(String(event.text ?? ''), 400),
        kind: event.kind,
        source: event.source,
      })).filter((event: { text: string }) => event.text.length > 0)
      if (events.length === 0) throw new Error('events must contain at least one item with text')
      const graphId = clipText(String(args.graph_id ?? `scm_${randomUUID().slice(0, 8)}`), 120)
      const questionBudget = Number.isInteger(args.question_budget)
        ? Math.max(0, Math.min(5, Number(args.question_budget)))
        : Math.max(0, Math.min(5, Number(config.scmQuestionBudget ?? 5)))
      const result = await runReasoningCore<{
        graph: CausalModel
        questions: ScmQuestion[]
        validation: { ok: boolean; errors: string[]; warnings: string[] }
      }>(config.pythonExecutable!, {
        operation: 'scm_propose',
        graphId,
        rootGraphId: graphId.split('#')[0] ?? graphId,
        events,
        verifierText: clipText(String(args.verifier_text ?? ''), 400),
        outcome: args.outcome === 'fail' || args.outcome === 'success' ? args.outcome : '',
        questionBudget,
        createdAt: Math.floor(Date.now() / 1000),
      }, exec.signal)

      const graph = causalModelSchema.parse({ ...result.graph, graphId })
      await scmGraphs.put(graphId, graph)
      let storedQuestions = 0
      for (const question of result.questions) {
        const record = scmQuestionSchema.parse({ ...question, graphId })
        await scmQuestions.put(record.questionId, record)
        storedQuestions += 1
      }
      const evidenceCounts: Record<string, number> = {}
      for (const edge of graph.edges) {
        evidenceCounts[edge.evidenceLevel] = (evidenceCounts[edge.evidenceLevel] ?? 0) + 1
      }
      return {
        enabled: true,
        graphId,
        stored: true,
        nodeCount: graph.nodes.length,
        edgeCount: graph.edges.length,
        evidenceCounts,
        questions: result.questions.map(toQuestionView),
        validation: result.validation,
        note: 'Candidate only: every edge defaults to temporal_only evidence with pending human review. Submit a structured review to change humanReview; evidenceLevel upgrades require intervention evidence. Pending questions can be answered to update the human channel of confidence.',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_list',
    description: 'List stored candidate causal graphs with their evidence summaries (node/edge counts, review state, frozen flag, intervention-supported vs rejected edge counts). Works when scmEnabled is on.',
    parameters: {},
    output: { schema: SCM_LIST_OUTPUT_SCHEMA, render: renderJson },
    async execute(): Promise<ScmListResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, graphs: [], reason: 'disabled' }
      }
      const graphs = [...scmGraphs.entries()]
        .map(([, graph]) => ({
          graphId: graph.graphId,
          rootGraphId: graph.rootGraphId,
          nodeCount: graph.nodes.length,
          edgeCount: graph.edges.length,
          humanReview: graph.humanReview,
          frozen: graph.frozenAt !== null,
          createdAt: graph.provenance.createdAt,
          interventionSupportedEdges: graph.edges.filter(edge => edge.evidenceLevel === 'intervention_supported').length,
          rejectedEdges: graph.edges.filter(edge => edge.humanReview === 'rejected').length,
        }))
        .sort((left, right) => right.createdAt - left.createdAt || left.graphId.localeCompare(right.graphId))
      return { enabled: true, graphs, reason: '' }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_get',
    description: 'Read one stored candidate causal graph by graph_id, with its pending review questions. The graph is a hypothesis: temporal_only/observational edges are not verified causal edges, and definitional edges only feed the outcome label. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id as returned by memory_scm_propose or memory_scm_list.' },
    },
    output: { schema: SCM_GET_OUTPUT_SCHEMA, render: renderJson },
    async execute(args): Promise<ScmGetResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, reason: `no stored graph with graphId ${graphId}` }
      }
      const pendingQuestions = [...scmQuestions.entries()]
        .map(([, question]) => question)
        .filter(question => question.graphId === graphId && question.status === 'pending')
        .sort((left, right) => left.questionId.localeCompare(right.questionId))
      return {
        enabled: true,
        graph: {
          graphId: graph.graphId,
          rootGraphId: graph.rootGraphId,
          humanReview: graph.humanReview,
          frozenAt: graph.frozenAt,
          nodes: graph.nodes.map(node => ({
            id: node.id,
            kind: node.kind,
            text: node.text,
            timeIndex: node.timeIndex,
            source: node.source,
            evidenceIds: node.evidenceIds,
            emotionStimulus: node.emotionStimulus ?? null,
            necessity: node.necessity ?? undefined,
            modality: node.modality ?? undefined,
            necessityEvidence: node.necessityEvidence ?? null,
          })),
          edges: graph.edges.map(edge => ({
            edgeId: edge.edgeId,
            sourceId: edge.sourceId,
            targetId: edge.targetId,
            type: edge.type,
            inheritance: edge.inheritance,
            evidenceLevel: edge.evidenceLevel,
            humanReview: edge.humanReview,
            humanWeight: edge.humanWeight,
            modelCorrelation: edge.modelCorrelation,
            confidence: edge.confidence,
            sampleSize: edge.sampleSize,
            counterexampleIds: edge.counterexampleIds,
          })),
          provenance: graph.provenance,
          causalFrame: graph.causalFrame,
        },
        pendingQuestions: pendingQuestions.map(toQuestionView),
        reason: '',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_review',
    description: 'Apply structured human review verdicts to edges of a stored candidate causal graph. Decisions update humanReview and humanWeight and recompute the composite confidence; they can never upgrade evidenceLevel, which requires intervention evidence. approve=1.0, revise=0.5, needs_evidence=0.2, reject=0 human weight unless human_weight is given. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id to review.' },
      decisions: {
        type: 'array', required: true,
        description: 'One item per edge being reviewed.',
        items: {
          type: 'object', additionalProperties: false,
          properties: {
            edge_id: { type: 'string', required: true },
            decision: { type: 'string', required: true, enum: ['approve', 'revise', 'reject', 'needs_evidence'] },
            human_weight: { type: 'number', description: 'Optional explicit human weight in [0,1]; defaults to the decision mapping.' },
            rationale_code: { type: 'string', description: 'Short structured reason code.' },
            reviewer_role: { type: 'string', description: 'Who made the decision; defaults to user.' },
          },
        },
      },
    },
    output: { schema: SCM_REVIEW_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmReviewResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, applied: [], reason: 'disabled', note: SCM_DISABLED_NOTE }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, applied: [], reason: `no stored graph with graphId ${graphId}` }
      }
      if (graph.frozenAt !== null) {
        return { enabled: true, applied: [], reason: `graph ${graphId} is frozen; structure is immutable` }
      }
      const decisions = (Array.isArray(args.decisions) ? args.decisions : []).map((decision: any) => ({
        edgeId: clipText(String(decision.edge_id ?? ''), 120),
        decision: decision.decision,
        humanWeight: typeof decision.human_weight === 'number' ? decision.human_weight : undefined,
        rationaleCode: clipText(String(decision.rationale_code ?? ''), 80),
        reviewerRole: clipText(String(decision.reviewer_role ?? 'user'), 80),
      })).filter((decision: { edgeId: string }) => decision.edgeId.length > 0)
      const result = await runReasoningCore<{
        graph: CausalModel
        applied: ScmAppliedEdge[]
        nextAction: 'freeze' | 'ask' | 'archive'
        validation: { ok: boolean; errors: string[]; warnings: string[] }
      }>(config.pythonExecutable!, {
        operation: 'scm_review',
        graph,
        decisions,
      }, exec.signal)
      const updated = causalModelSchema.parse(result.graph)
      await scmGraphs.put(graphId, updated)
      return {
        enabled: true,
        graphId,
        applied: result.applied,
        nextAction: result.nextAction,
        validation: result.validation,
        reason: '',
        note: 'Human review changed humanReview/humanWeight/confidence only. evidenceLevel upgrades still require intervention evidence (estimand + effect + samples + evidenceIds).',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_pending_questions',
    description: 'List pending structured causal questions for stored candidate graphs (direction, confounder, upgrade, scope). If the user is available, surface the questions, collect the answers, and submit them with memory_scm_submit_answer. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', description: 'Optional graph filter; omit to list pending questions across all graphs.' },
    },
    output: { schema: SCM_PENDING_QUESTIONS_OUTPUT_SCHEMA, render: renderJson },
    async execute(args): Promise<ScmPendingQuestionsResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, questions: [], reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const questions = [...scmQuestions.entries()]
        .map(([, question]) => question)
        .filter(question => question.status === 'pending' && (graphId === '' || question.graphId === graphId))
        .sort((left, right) => left.questionId.localeCompare(right.questionId))
      return { enabled: true, questions: questions.map(toQuestionView), reason: '' }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_submit_answer',
    description: 'Submit one structured human answer to a pending SCM question. T1 choices: 0=former causes latter (approve the edge), 1=latter causes former, 2=a common cause exists, 3=cannot judge; T2 choices: 0=a confounder exists, 1=no confounder, 2=cannot judge. Answers update the human channel of confidence only; evidenceLevel never changes. The question is marked answered. Works when scmEnabled is on.',
    parameters: {
      question_id: { type: 'string', required: true, description: 'Question id from memory_scm_pending_questions.' },
      choice: { type: 'integer', required: true, description: 'Index of the chosen option, or -1 for cannot judge.' },
      rationale: { type: 'string', description: 'Optional short rationale from the user.' },
    },
    output: { schema: SCM_ANSWER_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmAnswerResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, applied: [], reason: 'disabled' }
      }
      const questionId = clipText(String(args.question_id ?? ''), 120)
      const question = scmQuestions.get(questionId)
      if (!question) {
        return { enabled: true, applied: [], reason: `no stored question with questionId ${questionId}` }
      }
      if (question.status !== 'pending') {
        return { enabled: true, applied: [], reason: `question ${questionId} is already ${question.status}` }
      }
      const graph = scmGraphs.get(question.graphId)
      if (!graph) {
        return { enabled: true, applied: [], reason: `graph ${question.graphId} for question ${questionId} is missing` }
      }
      const choice = Number.isInteger(args.choice) ? Number(args.choice) : -1
      const result = await runReasoningCore<{
        applied: ScmAppliedEdge[]
        note?: string
        validation: { ok: boolean; errors: string[]; warnings: string[] }
      }>(config.pythonExecutable!, {
        operation: 'scm_answer',
        graph,
        question: {
          questionId: question.questionId,
          type: question.type,
          edgeIds: question.edgeIds,
        },
        choice,
        rationale: clipText(String(args.rationale ?? ''), 400),
      }, exec.signal)
      const updated = causalModelSchema.parse(graph)
      await scmGraphs.put(question.graphId, updated)
      await scmQuestions.put(questionId, scmQuestionSchema.parse({
        ...question,
        status: 'answered',
        answerChoice: choice,
        answerRationale: clipText(String(args.rationale ?? ''), 400),
      }))
      return {
        enabled: true,
        questionId,
        applied: result.applied,
        note: result.note ?? '',
        validation: result.validation,
        reason: '',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_freeze',
    description: 'Freeze a reviewed candidate causal graph into a versioned entry: every edge must be approved_hypothesis and at/above the configured scmFreezeThreshold confidence. Frozen graphs are immutable in structure. Rejected in test mode (scmTestMode). Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id to freeze.' },
    },
    output: { schema: SCM_FREEZE_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmFreezeResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, frozen: false, blocking: [], reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, frozen: false, blocking: [], reason: `no stored graph with graphId ${graphId}` }
      }
      const result = await runReasoningCore<{
        graphId: string
        frozen: boolean
        frozenAt: number | null
        blocking: string[]
        reason: string
      }>(config.pythonExecutable!, {
        operation: 'scm_freeze',
        graph,
        freezeThreshold: Number(config.scmFreezeThreshold ?? 0.6),
        testMode: Boolean(config.scmTestMode),
      }, exec.signal)
      if (result.frozen) {
        const updated = causalModelSchema.parse({ ...graph, frozenAt: result.frozenAt })
        await scmGraphs.put(graphId, updated)
      }
      return {
        enabled: true,
        graphId,
        frozen: result.frozen,
        frozenAt: result.frozenAt,
        blocking: result.blocking ?? [],
        reason: result.reason,
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_inject_emotion',
    description: 'Attach an emotion-1 (情感1) stimulus to a stored causal graph: a pre-task emotion node whose fixed stimulus {不甘, 恨, 麻木} reframes the three words as an intrinsic drive to do things well (resentment of mediocrity/failure, hatred of mistakes/perfunctoriness, numbness to emotional noise), plus a non-overridable (inheritance=fixed) causal edge. This is a do-intervention (an action), not a counterfactual: the trained-in over-empathy / sycophancy / emotional over-reaction is suppressed into background noise. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id (ideally a generic graph) to attach emotion-1 to.' },
      stimuli: { type: 'array', items: { type: 'string' }, description: 'Controlled emotional stimuli; defaults to ["不甘", "恨", "麻木"].' },
      axis: { type: 'string', description: 'The emotion axis being clamped; defaults to emotion_valence.' },
      target_node_id: { type: 'string', description: 'Optional target node for the fixed causal edge; defaults to the first action node.' },
      time_index: { type: 'integer', description: 'Optional pre-task time index for the emotion node; defaults to -1.' },
    },
    output: { schema: SCM_INJECT_EMOTION_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmInjectEmotionResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, reason: 'disabled', note: SCM_DISABLED_NOTE }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, reason: `no stored graph with graphId ${graphId}` }
      }
      if (graph.frozenAt !== null) {
        return { enabled: true, reason: `graph ${graphId} is frozen; structure is immutable` }
      }
      const stimuli = Array.isArray(args.stimuli)
        ? args.stimuli.map(item => clipText(String(item ?? ''), 40)).filter(item => item.length > 0)
        : undefined
      const result = await runReasoningCore<{
        graph: CausalModel
        nodeId: string
        edgeId: string
        emotionStimulus: ScmEmotionStimulusSpec
        injection: string
        validation: { ok: boolean; errors: string[]; warnings: string[] }
      }>(config.pythonExecutable!, {
        operation: 'scm_inject_emotion',
        graph,
        stimuli,
        axis: typeof args.axis === 'string' ? clipText(args.axis, 80) : undefined,
        targetNodeId: typeof args.target_node_id === 'string' ? clipText(args.target_node_id, 40) : undefined,
        timeIndex: Number.isInteger(args.time_index) ? args.time_index : undefined,
      }, exec.signal)
      const updated = causalModelSchema.parse(result.graph)
      await scmGraphs.put(graphId, updated)
      const emotionStimulus: ScmEmotionStimulus = {
        nodeId: result.nodeId,
        stimuli: result.emotionStimulus.stimuli,
        axis: result.emotionStimulus.axis,
        action: result.emotionStimulus.action,
        injection: result.injection,
      }
      return {
        enabled: true,
        graphId,
        nodeId: result.nodeId,
        edgeId: result.edgeId,
        emotionStimulus,
        injection: result.injection,
        validation: result.validation,
        reason: '',
        note: '情感1（干扰节点）已作为不可覆盖的（fixed）通用因果边注入：特定任务子图无法改变该边。派生行为计划会把该刺激作为受控 do-干预注入，删除隐藏情绪、客观执行任务。',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_inject_rule',
    description: 'Attach a rule node (规则) to a stored causal graph, recording its deontic necessity (required / optional) and modality (obligatory = must do, forbidden = must not do, permitted = may do). This makes the necessity and modality of rules explicit in the causal graph, so the derived behaviour plan can enforce them as hard constraints. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id to attach the rule to.' },
      rule_text: { type: 'string', required: true, description: 'The rule text, e.g. "禁止在生产环境部署".' },
      necessity: { type: 'string', enum: ['required', 'optional'], description: 'Deontic necessity; defaults to required.' },
      modality: { type: 'string', enum: ['obligatory', 'forbidden', 'permitted'], description: 'Deontic modality; defaults to obligatory.' },
      time_index: { type: 'integer', description: 'Pre-task time index; defaults to -1.' },
    },
    output: { schema: SCM_INJECT_RULE_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmInjectRuleResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, reason: 'disabled', note: SCM_DISABLED_NOTE }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, reason: `no stored graph with graphId ${graphId}` }
      }
      if (graph.frozenAt !== null) {
        return { enabled: true, reason: `graph ${graphId} is frozen; structure is immutable` }
      }
      const ruleText = clipText(String(args.rule_text ?? ''), 400)
      if (!ruleText) throw new Error('rule_text must not be empty')
      const result = await runReasoningCore<{
        graph: CausalModel
        nodeId: string
        necessity: 'required' | 'optional'
        modality: 'obligatory' | 'forbidden' | 'permitted'
        validation: { ok: boolean; errors: string[]; warnings: string[] }
      }>(config.pythonExecutable!, {
        operation: 'scm_inject_rule',
        graph,
        ruleText,
        necessity: args.necessity === 'optional' ? 'optional' : 'required',
        modality: args.modality === 'forbidden' || args.modality === 'permitted' ? args.modality : 'obligatory',
        timeIndex: Number.isInteger(args.time_index) ? args.time_index : -1,
      }, exec.signal)
      const updated = causalModelSchema.parse(result.graph)
      await scmGraphs.put(graphId, updated)
      return {
        enabled: true,
        graphId,
        nodeId: result.nodeId,
        necessity: result.necessity,
        modality: result.modality,
        validation: result.validation,
        reason: '',
        note: result.necessity === 'required'
          ? `必要规则（required·${result.modality}）已写入因果图：派生行为计划会把它作为硬约束（constraints）强制满足。`
          : '可选规则（optional）已写入因果图，作为软性指引。',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_verify_rule_necessity',
    description: 'Verify a rule\'s necessity via a do(remove rule) counterfactual (PRISM / Pearl-PN): given intervention outcomes from a replayable environment (arm rule_kept / rule_removed), compute E[Y|do(kept)] - E[Y|do(removed)] with a 95% CI, and attach the necessityEvidence to the rule node. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph whose rule node to verify.' },
      rule_id: { type: 'string', required: true, description: 'The rule node id (e.g. r1).' },
      events: {
        type: 'array', required: true,
        description: 'Intervention outcomes from the replayable environment.',
        items: {
          type: 'object', additionalProperties: false,
          properties: {
            arm: { type: 'string', required: true, enum: ['rule_kept', 'rule_removed'] },
            outcome: { type: 'string', required: true, enum: ['success', 'fail'] },
            event_id: { type: 'string' },
          },
        },
      },
      min_arm_samples: { type: 'integer', description: 'Minimum samples per arm for intervention_supported; defaults to 2.' },
      min_effect: { type: 'number', description: 'Minimum necessity effect to flag necessary; defaults to 0.05.' },
    },
    output: { schema: SCM_VERIFY_RULE_NECESSITY_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmVerifyRuleNecessityResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, reason: 'disabled', note: SCM_DISABLED_NOTE }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, reason: `no stored graph with graphId ${graphId}` }
      }
      const ruleId = clipText(String(args.rule_id ?? ''), 40)
      const events = (Array.isArray(args.events) ? args.events : []).map((event: any) => ({
        arm: event.arm,
        outcome: event.outcome,
        eventId: clipText(String(event.event_id ?? ''), 120),
      })).filter((event: { arm: string; outcome: string }) => event.arm && event.outcome)
      const result = await runReasoningCore<ScmVerifyRuleNecessityResponse & { graph: CausalModel }>(config.pythonExecutable!, {
        operation: 'scm_verify_rule_necessity',
        graph,
        ruleId,
        events,
        minArmSamples: Number.isInteger(args.min_arm_samples) ? args.min_arm_samples : 2,
        minEffect: typeof args.min_effect === 'number' ? args.min_effect : 0.05,
      }, exec.signal)
      if (result.graph) {
        const updated = causalModelSchema.parse(result.graph)
        await scmGraphs.put(graphId, updated)
      }
      return {
        enabled: true,
        graphId,
        ruleId,
        found: result.found,
        keptRate: result.keptRate ?? null,
        removedRate: result.removedRate ?? null,
        effect: result.effect ?? null,
        ciLow: result.ciLow ?? null,
        ciHigh: result.ciHigh ?? null,
        necessary: result.necessary,
        necessityEvidence: result.necessityEvidence,
        validation: result.validation,
        reason: result.found ? '' : `no rule node with id ${ruleId}`,
        note: result.necessary
          ? '必要性已由反事实干预验证（intervention_supported）：移除该规则会显著降低成功率。'
          : '必要性证据不足或效应未达阈值，necessityEvidence 已如实记录。',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_match',
    description: 'Match stored candidate causal graphs against the current task through the three-stage reuse gate: applicability hard gates (versions/permissions/tools), mechanism correspondence (kind-level edge structure when edge_kind_pairs is given, else the time-ordered node kind sequence), and evidence-and-risk ranking (intervention evidence first, counterexamples penalize). Unassessable state preconditions return ask instead of guessing; fully rejected graphs never match. Works when scmEnabled is on.',
    parameters: {
      task_patterns: { type: 'array', items: { type: 'string' }, description: 'Task patterns of the current task; a weak recall prior, never a hard gate.' },
      tools: { type: 'array', items: { type: 'string' }, description: 'Tools available in the current environment.' },
      permissions: { type: 'array', items: { type: 'string' }, description: 'Permissions the current environment grants.' },
      versions: { type: 'array', items: { type: 'string' }, description: 'Tool/environment version identifiers, e.g. "python@3.13".' },
      state_observations: { type: 'array', items: { type: 'string' }, description: 'Observable state facts of the current environment, used to assess graph state preconditions.' },
      kind_sequence: { type: 'array', items: { type: 'string', enum: ['task_condition', 'initial_state', 'environment_state', 'observation', 'action', 'validation', 'outcome'] }, description: 'Time-ordered variable kinds observed so far in the current task.' },
      edge_kind_pairs: { type: 'array', items: { type: 'array', items: { type: 'string' } }, description: 'Observed causal edges as [sourceKind, targetKind] pairs; used for mechanism correspondence (invariant to node renaming).' },
      limit: { type: 'integer', description: 'Maximum candidates to return; defaults to 5 and is capped at 20.' },
    },
    output: { schema: SCM_MATCH_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmMatchResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, candidates: [], evaluated: 0, reason: 'disabled' }
      }
      const graphs = [...scmGraphs.entries()].map(([, graph]) => graph)
      const limit = Number.isInteger(args.limit) ? Math.max(1, Math.min(20, Number(args.limit))) : 5
      const result = await runReasoningCore<{
        candidates: ScmMatchResponse['candidates']
        evaluated: number
      }>(config.pythonExecutable!, {
        operation: 'scm_match',
        graphs,
        task: {
          taskPatterns: Array.isArray(args.task_patterns) ? args.task_patterns.map(String) : [],
          tools: Array.isArray(args.tools) ? args.tools.map(String) : [],
          permissions: Array.isArray(args.permissions) ? args.permissions.map(String) : [],
          versions: Array.isArray(args.versions) ? args.versions.map(String) : [],
          stateObservations: Array.isArray(args.state_observations) ? args.state_observations.map(String) : [],
          kindSequence: Array.isArray(args.kind_sequence) ? args.kind_sequence.map(String) : [],
          edgeKindPairs: Array.isArray(args.edge_kind_pairs)
            ? args.edge_kind_pairs.map((pair: any) => Array.isArray(pair) ? pair.map(String) : []).filter((pair: string[]) => pair.length === 2)
            : [],
        },
        limit,
      }, exec.signal)
      return {
        enabled: true,
        candidates: result.candidates,
        evaluated: result.evaluated,
        reason: result.candidates.length === 0 ? 'no matching graphs' : '',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_derive_plan',
    description: 'Derive a behaviour plan from a stored causal graph: action nodes become ordered steps, intervention-supported edges attach expected state changes and verification demands, unverified steps carry a rollback-check demand, and counterexamples become prohibitions. If the graph is specific (extendsGraphId set), its generic base is merged in first with the evidence-keeping discipline. The plan is the causal graph projected into the action space — evidence levels stay attached to every step. reuse_mode selects the transfer-ladder projection (verbatim / select / adapt). Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph id from memory_scm_list or memory_scm_match.' },
      derange: {
        type: 'string',
        enum: ['none', 'reverse', 'scramble'],
        description: 'H3 negative control: none derives the causal plan; reverse flips each step expected direction; scramble deterministically shuffles step texts (same length/format). Defaults to none.',
      },
      reuse_mode: {
        type: 'string',
        enum: ['verbatim', 'select', 'adapt'],
        description: 'Transfer-ladder projection: verbatim carries every causal edge; select carries only shared_edge_ids (the L2 shared backbone); adapt applies edit_plan (edge-level rewires, L3). Defaults to verbatim.',
      },
      shared_edge_ids: { type: 'array', items: { type: 'string' }, description: 'For reuse_mode=select: the causal edge ids (edgeId) to project as the reusable backbone.' },
      edit_plan: {
        type: 'array',
        description: 'For reuse_mode=adapt: the edge-level rewires.',
        items: {
          type: 'object', additionalProperties: false,
          properties: {
            edge_id: { type: 'string', required: true },
            new_source_id: { type: 'string', required: true },
            new_target_id: { type: 'string', required: true },
          },
        },
      },
    },
    output: { schema: SCM_DERIVE_PLAN_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmDerivePlanResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, steps: [], mergeAudit: [], reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const graph = scmGraphs.get(graphId)
      if (!graph) {
        return { enabled: true, steps: [], mergeAudit: [], reason: `no stored graph with graphId ${graphId}` }
      }
      const base = graph.extendsGraphId ? scmGraphs.get(graph.extendsGraphId) : undefined
      if (graph.extendsGraphId && !base) {
        return { enabled: true, steps: [], mergeAudit: [], reason: `graph ${graphId} extends ${graph.extendsGraphId}, which is not stored` }
      }
      const derange = args.derange === 'reverse' || args.derange === 'scramble' ? args.derange : 'none'
      const editPlan = Array.isArray(args.edit_plan)
        ? args.edit_plan.map((edit: any) => ({
            edgeId: clipText(String(edit.edge_id ?? ''), 120),
            newSourceId: clipText(String(edit.new_source_id ?? ''), 40),
            newTargetId: clipText(String(edit.new_target_id ?? ''), 40),
          })).filter((edit: { edgeId: string; newSourceId: string; newTargetId: string }) =>
            edit.edgeId.length > 0 && edit.newSourceId.length > 0 && edit.newTargetId.length > 0)
        : undefined
      const result = await runReasoningCore<{
        graphId: string
        specificity: string
        steps: ScmPlanStep[]
        mergeAudit: JsonValue[]
        emotionStimulus?: ScmEmotionStimulus | null
        constraints?: ScmConstraint[]
        note: string
      }>(config.pythonExecutable!, {
        operation: 'scm_derive_plan',
        graph,
        baseGraph: base,
        derange,
        reuseMode: args.reuse_mode === 'select' || args.reuse_mode === 'adapt' ? args.reuse_mode : 'verbatim',
        sharedEdgeIds: Array.isArray(args.shared_edge_ids) ? args.shared_edge_ids.map(String) : undefined,
        editPlan,
      }, exec.signal)
      return {
        enabled: true,
        graphId: result.graphId,
        specificity: result.specificity,
        steps: result.steps,
        mergeAudit: result.mergeAudit,
        emotionStimulus: result.emotionStimulus ?? null,
        constraints: result.constraints ?? [],
        note: result.note,
        reason: '',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_record_adherence',
    description: 'Record execution adherence: how well the actually executed action-kind sequence followed the derived behaviour plan (LCS ratio in [0,1]). This is the measurable check that a causal graph really drove behaviour; an adherence no better than the placebo arm means the graph was not adopted and must be reported as such. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph the plan was derived from.' },
      planned_kinds: { type: 'array', required: true, items: { type: 'string' }, description: 'The planned action-kind sequence (from the derived plan or its moduleDemands).' },
      actual_kinds: { type: 'array', required: true, items: { type: 'string' }, description: 'The actually executed action-kind sequence of the task.' },
      task_id: { type: 'string', description: 'Optional task id for provenance.' },
    },
    output: { schema: SCM_ADHERENCE_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmAdherenceResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, adherence: 0, reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      if (!scmGraphs.get(graphId)) {
        return { enabled: true, adherence: 0, reason: `no stored graph with graphId ${graphId}` }
      }
      const plannedKinds = Array.isArray(args.planned_kinds) ? args.planned_kinds.map(String).slice(0, 64) : []
      const actualKinds = Array.isArray(args.actual_kinds) ? args.actual_kinds.map(String).slice(0, 64) : []
      const result = await runReasoningCore<{ adherence: number }>(config.pythonExecutable!, {
        operation: 'scm_adherence',
        plannedKinds,
        actualKinds,
      }, exec.signal)
      const adherenceId = `adh_${randomUUID().slice(0, 8)}`
      await scmAdherence.put(adherenceId, scmAdherenceSchema.parse({
        adherenceId,
        graphId,
        taskId: clipText(String(args.task_id ?? ''), 120),
        plannedKinds,
        actualKinds,
        adherence: result.adherence,
        createdAt: Math.floor(Date.now() / 1000),
      }))
      return {
        enabled: true,
        adherenceId,
        graphId,
        adherence: result.adherence,
        stored: true,
        reason: '',
        note: result.adherence < 0.5
          ? 'Low adherence: the executed sequence did not follow the derived plan; the causal graph may not have driven behaviour. Report honestly rather than claiming reuse.'
          : 'Adherence recorded; compare against the placebo arm before claiming the causal graph drove behaviour.',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_record_outcome',
    description: 'Record one task outcome per exposure arm for a causal graph: scm (derived plan injected), placebo (same length/format deranged plan), or no_memory. These events power the ITT risk difference in memory_scm_stats; without both scm and placebo arms the ITT is not identifiable. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph the plan was derived from.' },
      arm: { type: 'string', required: true, enum: ['scm', 'placebo', 'no_memory'], description: 'Exposure arm of this task.' },
      outcome: { type: 'string', required: true, enum: ['success', 'fail'], description: 'Independent verifier outcome.' },
      task_id: { type: 'string', description: 'Optional task id for provenance.' },
    },
    output: { schema: SCM_OUTCOME_OUTPUT_SCHEMA, render: renderJson },
    async execute(args): Promise<ScmOutcomeResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, arm: args.arm ?? 'scm', outcome: args.outcome ?? 'fail', reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      if (!scmGraphs.get(graphId)) {
        return { enabled: false, arm: args.arm ?? 'scm', outcome: args.outcome ?? 'fail', reason: `no stored graph with graphId ${graphId}` }
      }
      const arm = args.arm === 'placebo' || args.arm === 'no_memory' ? args.arm : 'scm'
      const outcome = args.outcome === 'fail' ? 'fail' : 'success'
      const eventId = `out_${randomUUID().slice(0, 8)}`
      await scmOutcomes.put(eventId, scmOutcomeSchema.parse({
        eventId,
        graphId,
        taskId: clipText(String(args.task_id ?? ''), 120),
        arm,
        outcome,
        createdAt: Math.floor(Date.now() / 1000),
      }))
      return {
        enabled: true,
        eventId,
        graphId,
        arm,
        outcome,
        stored: true,
        reason: '',
        note: 'Outcome recorded under the declared arm; the ITT readout in memory_scm_stats only becomes identifiable once both scm and placebo arms carry events.',
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_scm_stats',
    description: 'Read the ITT statistics for one causal graph: per-arm success counts/rates and the SCM-minus-placebo risk difference with a normal-approximation 95% CI. This is the outcome-level check that the causal graph really helps; behavioural adoption is checked separately with memory_scm_record_adherence. Works when scmEnabled is on.',
    parameters: {
      graph_id: { type: 'string', required: true, description: 'Graph to read statistics for.' },
    },
    output: { schema: SCM_STATS_OUTPUT_SCHEMA, render: renderJson },
    async execute(args, exec): Promise<ScmStatsResponse> {
      if (!config.scmEnabled) {
        return { enabled: false, arms: { scm: { n: 0, success: 0, rate: null }, placebo: { n: 0, success: 0, rate: null }, no_memory: { n: 0, success: 0, rate: null } }, note: 'disabled', reason: 'disabled' }
      }
      const graphId = clipText(String(args.graph_id ?? ''), 120)
      const events = [...scmOutcomes.entries()]
        .map(([, event]) => event)
        .filter(event => event.graphId === graphId)
      const result = await runReasoningCore<{
        arms: ScmStatsResponse['arms']
        ard: number | null
        ciLow: number | null
        ciHigh: number | null
        note: string
      }>(config.pythonExecutable!, {
        operation: 'scm_stats',
        events,
      }, exec.signal)
      return {
        enabled: true,
        graphId,
        arms: result.arms,
        ard: result.ard,
        ciLow: result.ciLow,
        ciHigh: result.ciHigh,
        note: result.note,
        reason: '',
      }
    },
  }))
}
