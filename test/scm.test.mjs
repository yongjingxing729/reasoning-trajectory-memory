// v0.9.0 causalModel (SCM) surface: propose/list/get round-trip against the
// built bundle in a mock DSH host, plus the disabled-state degradation.
// Mirrors plugin-smoke.test.mjs: loads dist/index.js, drives real Python core
// operations through the tool layer, and checks the candidate-graph
// discipline (temporal_only defaults, pending review, bounded questions).
import assert from 'node:assert/strict'
import test from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const bundleEntry = process.env.PLUGIN_BUNDLE_ENTRY
  ? new URL(`file://${process.env.PLUGIN_BUNDLE_ENTRY}`).href
  : fileURLToPath(new URL('../dsh/dist/index.js', import.meta.url))
const { apply } = await import(pathToFileURL(bundleEntry).href)

function makeBaseConfig(scmEnabled) {
  return {
    pythonExecutable: process.platform === 'win32' ? 'python' : 'python3',
    maxMemories: 50,
    maxRetrievalRecords: 50,
    maxTrajectoryEvents: 1000,
    positiveNegativeRatio: 1,
    vectorIndexEnabled: false,
    qdrantUrl: 'http://127.0.0.1:6333',
    qdrantCollection: 'reasoning_memories',
    qdrantApiKeyEnv: 'QDRANT_API_KEY',
    embeddingUrl: '',
    embeddingModel: 'unused',
    embeddingDimension: 8,
    embeddingApiKeyEnv: 'OPENAI_API_KEY',
    retrievalCandidatePoolSize: 100,
    vectorCandidatePoolSize: 100,
    enterpriseRuleRagEnabled: false,
    enterpriseRuleRagRequired: false,
    enterpriseRuleCollection: 'enterprise_reasoning_rules',
    enterpriseRuleSetId: '',
    enterpriseRuleCandidatePoolSize: 20,
    enterpriseRuleResultLimit: 5,
    enterpriseRuleScoreThreshold: 0.3,
    enterpriseRuleEmbeddingUrl: '',
    enterpriseRuleEmbeddingModel: '',
    enterpriseRuleEmbeddingDimension: 0,
    enterpriseRuleQdrantApiKeyEnv: 'ENTERPRISE_RULES_QDRANT_API_KEY',
    enterpriseRuleEmbeddingApiKeyEnv: 'ENTERPRISE_RULES_EMBEDDING_API_KEY',
    captureReasoningEnabled: false,
    maxReasoningTextChars: 4000,
    llmDistillationEnabled: false,
    llmDistillationTemperature: 1,
    distillationProvider: '',
    distillationModel: '',
    maxMemoryItemsPerOutcome: 3,
    deSpecificationThreshold: 0.9,
    relevanceThreshold: 0,
    memoryConsolidationEnabled: false,
    builtinStoreEnabled: false,
    builtinStoreDataDir: '',
    apiConfigPath: '',
    skillsExportDir: '',
    scmEnabled,
    scmAlpha: 0.7,
    scmQuestionBudget: 5,
    scmFreezeThreshold: 0.6,
    scmProposeProvider: '',
    scmProposeModel: '',
    scmTestMode: false,
  }
}

function makeMockHost() {
  const tools = new Map()
  const listeners = new Map()
  const tables = new Map()
  const disposers = []
  const makeTable = () => {
    const rows = new Map()
    return {
      get: key => rows.get(key),
      has: key => rows.has(key),
      put: async (key, value) => { rows.set(key, value) },
      delete: async key => rows.delete(key),
      entries: () => rows.entries(),
      get size() { return rows.size },
    }
  }
  const ctx = {
    logger: { warn() {}, info() {}, error() {}, debug() {} },
    effect: fn => {
      const disposer = fn()
      if (typeof disposer === 'function') disposers.push(disposer)
      return () => {}
    },
    on: (event, listener) => {
      if (!listeners.has(event)) listeners.set(event, [])
      listeners.get(event).push(listener)
    },
    get: () => undefined,
    storageDomain: {
      open: async () => ({
        table: name => {
          if (!tables.has(name)) tables.set(name, makeTable())
          return tables.get(name)
        },
        close: () => {},
      }),
    },
    tools: { register: tool => { tools.set(tool.name, tool) } },
  }
  return { ctx, tools, listeners, disposers }
}

function execFor() {
  return { agent: { session: { header: { id: 'session-scm' } } }, signal: new AbortController().signal }
}

test('scm surface proposes, stores and reads back candidate graphs', { timeout: 60_000 }, async () => {
  const { ctx, tools, disposers } = makeMockHost()
  await apply(ctx, makeBaseConfig(true))
  try {
    assert.ok(tools.has('memory_scm_propose'), 'memory_scm_propose should be registered')
    assert.ok(tools.has('memory_scm_list'), 'memory_scm_list should be registered')
    assert.ok(tools.has('memory_scm_get'), 'memory_scm_get should be registered')

    const proposed = await tools.get('memory_scm_propose').execute({
      events: [
        { stepIndex: 0, text: 'zzz alpha beta' },
        { stepIndex: 1, text: 'yyy gamma delta' },
        { stepIndex: 2, text: 'xxx epsilon zeta' },
      ],
      verifier_text: 'release tests passed',
      outcome: 'success',
      question_budget: 2,
    }, execFor())
    assert.equal(proposed.enabled, true)
    assert.equal(proposed.stored, true)
    assert.ok(proposed.graphId.startsWith('scm_'))
    assert.equal(proposed.nodeCount, 5)
    assert.equal(proposed.edgeCount, 4)
    assert.equal(proposed.validation.ok, true)
    assert.equal(proposed.evidenceCounts.temporal_only, 3)
    assert.equal(proposed.evidenceCounts.domain_assumption, 1)
    assert.equal(proposed.questions.length, 2)
    for (const question of proposed.questions) {
      assert.equal(question.type, 'T1_direction')
      assert.equal(question.status, 'pending')
      assert.equal(question.allowUnknown, true)
    }
    const graphId = proposed.graphId

    const listed = await tools.get('memory_scm_list').execute({}, execFor())
    assert.equal(listed.enabled, true)
    assert.equal(listed.graphs.length, 1)
    assert.equal(listed.graphs[0].graphId, graphId)
    assert.equal(listed.graphs[0].frozen, false)
    assert.equal(listed.graphs[0].interventionSupportedEdges, 0)
    assert.equal(listed.graphs[0].rejectedEdges, 0)

    const loaded = await tools.get('memory_scm_get').execute({ graph_id: graphId }, execFor())
    assert.equal(loaded.enabled, true)
    assert.equal(loaded.graph.graphId, graphId)
    assert.equal(loaded.graph.causalFrame.basis, 'projection')
    assert.ok(loaded.graph.causalFrame.observer)
    assert.equal(loaded.graph.nodes.length, 5)
    assert.equal(loaded.graph.edges.length, 4)
    for (const edge of loaded.graph.edges) {
      assert.equal(edge.humanReview, 'pending')
      if (edge.type !== 'definitional') assert.equal(edge.evidenceLevel, 'temporal_only')
      assert.ok(edge.confidence >= 0 && edge.confidence <= 1)
    }
    assert.equal(loaded.pendingQuestions.length, 2)
    const outcomeEdge = loaded.graph.edges.find(edge => edge.type === 'definitional')
    assert.equal(outcomeEdge.targetId, 'y_final')

    const missing = await tools.get('memory_scm_get').execute({ graph_id: 'scm_nope' }, execFor())
    assert.equal(missing.enabled, true)
    assert.ok(missing.reason.includes('no stored graph'))

    // M2 round-trip: pending questions -> answer -> review -> freeze.
    const pending = await tools.get('memory_scm_pending_questions').execute({ graph_id: graphId }, execFor())
    assert.equal(pending.questions.length, 2)
    const firstQuestionId = proposed.questions[0].questionId

    const answer = await tools.get('memory_scm_submit_answer').execute({
      question_id: firstQuestionId,
      choice: 0,
      rationale: 'the user confirmed the direction',
    }, execFor())
    assert.equal(answer.applied.length, 1)
    assert.equal(answer.applied[0].humanReview, 'approved_hypothesis')
    assert.equal(answer.applied[0].humanWeight, 1)

    const pendingAfter = await tools.get('memory_scm_pending_questions').execute({ graph_id: graphId }, execFor())
    assert.equal(pendingAfter.questions.length, 1)

    const decisions = loaded.graph.edges.map(edge => ({ edge_id: edge.edgeId, decision: 'approve' }))
    const reviewed = await tools.get('memory_scm_review').execute({ graph_id: graphId, decisions }, execFor())
    assert.equal(reviewed.validation.ok, true)
    assert.equal(reviewed.nextAction, 'freeze')

    const frozen = await tools.get('memory_scm_freeze').execute({ graph_id: graphId }, execFor())
    assert.equal(frozen.frozen, true)
    assert.ok(frozen.frozenAt > 0)

    const listedAfter = await tools.get('memory_scm_list').execute({}, execFor())
    assert.equal(listedAfter.graphs[0].frozen, true)

    const afterFreeze = await tools.get('memory_scm_review').execute({ graph_id: graphId, decisions }, execFor())
    assert.ok(afterFreeze.reason.includes('frozen'))

    // M3 match: the frozen graph passes the gate and matches its own kind sequence.
    const matched = await tools.get('memory_scm_match').execute({
      kind_sequence: ['action', 'action', 'action', 'validation', 'outcome'],
      limit: 5,
    }, execFor())
    assert.equal(matched.enabled, true)
    assert.equal(matched.candidates.length, 1)
    assert.equal(matched.candidates[0].graphId, graphId)
    assert.equal(matched.candidates[0].gate, 'pass')
    assert.equal(matched.candidates[0].mechanismMatch, 1)
    assert.equal(matched.candidates[0].frozen, true)
    assert.equal(matched.candidates[0].interventionEdges, 0)

    // ITT roundtrip: record outcomes for both arms, then read the ARD + CI.
    for (let i = 0; i < 8; i++) await tools.get('memory_scm_record_outcome').execute({ graph_id: graphId, arm: 'scm', outcome: 'success' }, execFor())
    for (let i = 0; i < 2; i++) await tools.get('memory_scm_record_outcome').execute({ graph_id: graphId, arm: 'scm', outcome: 'fail' }, execFor())
    for (let i = 0; i < 5; i++) await tools.get('memory_scm_record_outcome').execute({ graph_id: graphId, arm: 'placebo', outcome: 'success' }, execFor())
    for (let i = 0; i < 5; i++) await tools.get('memory_scm_record_outcome').execute({ graph_id: graphId, arm: 'placebo', outcome: 'fail' }, execFor())
    const stats = await tools.get('memory_scm_stats').execute({ graph_id: graphId }, execFor())
    assert.equal(stats.arms.scm.n, 10)
    assert.equal(stats.arms.scm.rate, 0.8)
    assert.equal(stats.arms.placebo.n, 10)
    assert.equal(stats.arms.placebo.rate, 0.5)
    assert.ok(Math.abs(stats.ard - 0.3) < 1e-6)
    assert.ok(stats.ciLow < stats.ciHigh)

    // H3 negative controls keep the same length and mark themselves.
    const normalPlan = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId }, execFor())
    const reversedPlan = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId, derange: 'reverse' }, execFor())
    assert.equal(reversedPlan.steps.length, normalPlan.steps.length)
    assert.ok(reversedPlan.note.includes('负控制'))

    // M3 integration: memory_plan_task attaches the derived causal plan.
    const planned = await tools.get('memory_plan_task').execute({ task_desc: 'zzz alpha beta', max_templates: 1 }, execFor())
    assert.ok(Array.isArray(planned.scmCandidates))
    assert.ok(planned.scmCandidates.length >= 1)
    assert.equal(planned.scmCandidates[0].graphId, graphId)
    assert.equal(planned.scmCandidates[0].gate, 'pass')
    assert.equal(planned.scmCandidates[0].frozen, true)
    assert.ok(planned.scmNote.includes('派生'), planned.scmNote)
    assert.ok(Array.isArray(planned.scmPlan))
    assert.equal(planned.scmPlan.length, 4) // 3 action steps + 1 validation step
    assert.equal(planned.scmPlan[0].kind, 'action')
    assert.equal(planned.scmPlan[3].kind, 'validation')
  } finally {
    for (const disposer of disposers.splice(0)) await disposer()
  }
})

test('scm surface degrades readably when scmEnabled is off', { timeout: 60_000 }, async () => {
  const { ctx, tools, disposers } = makeMockHost()
  await apply(ctx, makeBaseConfig(false))
  try {
    const proposed = await tools.get('memory_scm_propose').execute({
      events: [{ stepIndex: 0, text: 'alpha beta' }],
    }, execFor())
    assert.equal(proposed.enabled, false)
    assert.ok(proposed.note.includes('scmEnabled'))
    const listed = await tools.get('memory_scm_list').execute({}, execFor())
    assert.equal(listed.enabled, false)
    assert.deepEqual(listed.graphs, [])
    // The plan surface stays byte-identical in shape when SCM is disabled.
    const planned = await tools.get('memory_plan_task').execute({ task_desc: 'alpha', max_templates: 1 }, execFor())
    assert.equal(planned.scmCandidates, undefined)
    assert.equal(planned.scmNote, undefined)
  } finally {
    for (const disposer of disposers.splice(0)) await disposer()
  }
})
