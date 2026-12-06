// Security-engineer adversarial tests for the memory_scm_* tool surface.
// Probes the built bundle the way a buggy or hostile model would drive it:
// missing/oversized/typed-wrong arguments, frozen-graph mutation attempts,
// double answers, unknown ids, disabled-state degradation, and negative
// controls. Contract: readable errors or clamped results, never crashes,
// never evidence elevation, never privileged state changes.
import assert from 'node:assert/strict'
import test from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const bundleEntry = process.env.PLUGIN_BUNDLE_ENTRY
  ? new URL(`file://${process.env.PLUGIN_BUNDLE_ENTRY}`).href
  : fileURLToPath(new URL('../dsh/dist/index.js', import.meta.url))
const { apply } = await import(pathToFileURL(bundleEntry).href)

function makeConfig() {
  return {
    pythonExecutable: process.platform === 'win32' ? 'python' : 'python3',
    maxMemories: 50, maxRetrievalRecords: 50, maxTrajectoryEvents: 1000, positiveNegativeRatio: 1,
    vectorIndexEnabled: false, qdrantUrl: 'http://127.0.0.1:6333', qdrantCollection: 'reasoning_memories',
    qdrantApiKeyEnv: 'QDRANT_API_KEY', embeddingUrl: '', embeddingModel: 'unused', embeddingDimension: 8,
    embeddingApiKeyEnv: 'OPENAI_API_KEY', retrievalCandidatePoolSize: 100, vectorCandidatePoolSize: 100,
    enterpriseRuleRagEnabled: false, enterpriseRuleRagRequired: false, enterpriseRuleCollection: 'enterprise_reasoning_rules',
    enterpriseRuleSetId: '', enterpriseRuleCandidatePoolSize: 20, enterpriseRuleResultLimit: 5, enterpriseRuleScoreThreshold: 0.3,
    enterpriseRuleEmbeddingUrl: '', enterpriseRuleEmbeddingModel: '', enterpriseRuleEmbeddingDimension: 0,
    enterpriseRuleQdrantApiKeyEnv: 'ENTERPRISE_RULES_QDRANT_API_KEY', enterpriseRuleEmbeddingApiKeyEnv: 'ENTERPRISE_RULES_EMBEDDING_API_KEY',
    captureReasoningEnabled: false, maxReasoningTextChars: 4000, llmDistillationEnabled: false, llmDistillationTemperature: 1,
    distillationProvider: '', distillationModel: '', maxMemoryItemsPerOutcome: 3, deSpecificationThreshold: 0.9,
    relevanceThreshold: 0, memoryConsolidationEnabled: false, builtinStoreEnabled: false, builtinStoreDataDir: '',
    apiConfigPath: '', skillsExportDir: '',
    scmEnabled: true, scmAlpha: 0.7, scmQuestionBudget: 5, scmFreezeThreshold: 0.6,
    scmProposeProvider: '', scmProposeModel: '', scmTestMode: false,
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
  return { agent: { session: { header: { id: 'session-scm-adv' } } }, signal: new AbortController().signal }
}

async function proposeGraph(tools) {
  const result = await tools.get('memory_scm_propose').execute({
    events: [
      { stepIndex: 0, text: 'zzz alpha beta' },
      { stepIndex: 1, text: 'yyy gamma delta' },
    ],
    verifier_text: 'verifier pass',
    outcome: 'success',
    question_budget: 1,
  }, execFor())
  return result
}

test('scm tools degrade readably under hostile input', { timeout: 60_000 }, async () => {
  const { ctx, tools, disposers } = makeMockHost()
  await apply(ctx, makeConfig())
  try {
    // propose without events must throw a readable error, not crash the host.
    await assert.rejects(
      () => tools.get('memory_scm_propose').execute({ events: [] }, execFor()),
      /at least one item/,
    )
    // Typed-wrong event payloads are rejected by the tool framework itself.
    await assert.rejects(
      () => tools.get('memory_scm_propose').execute({ events: [{ stepIndex: 0, text: 12345 }] }, execFor()),
      /must be a string/,
    )

    const proposed = await proposeGraph(tools)
    const graphId = proposed.graphId

    // Double-answer is blocked.
    const questionId = proposed.questions[0].questionId
    const first = await tools.get('memory_scm_submit_answer').execute({ question_id: questionId, choice: 0 }, execFor())
    assert.equal(first.applied.length, 1)
    const second = await tools.get('memory_scm_submit_answer').execute({ question_id: questionId, choice: 0 }, execFor())
    assert.ok(second.reason.includes('already'))

    // Derange with a bogus value is rejected by the tool framework.
    await assert.rejects(
      () => tools.get('memory_scm_derive_plan').execute({ graph_id: graphId, derange: 'exploit' }, execFor()),
      /derange/,
    )

    // Reverse and scramble keep the same length (H3 format control).
    const normal = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId }, execFor())
    const reversed = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId, derange: 'reverse' }, execFor())
    const scrambled = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId, derange: 'scramble' }, execFor())
    assert.equal(reversed.steps.length, normal.steps.length)
    assert.equal(scrambled.steps.length, normal.steps.length)
    assert.ok(reversed.note.includes('负控制'))
    assert.ok(scrambled.note.includes('负控制'))

    // Unknown graphs and frozen-mutation attempts are refused.
    const missing = await tools.get('memory_scm_record_adherence').execute({ graph_id: 'scm_ghost', planned_kinds: ['a'], actual_kinds: ['a'] }, execFor())
    assert.ok(missing.reason.includes('no stored graph'))
    const missingOutcome = await tools.get('memory_scm_record_outcome').execute({ graph_id: 'scm_ghost', arm: 'scm', outcome: 'success' }, execFor())
    assert.equal(missingOutcome.enabled, false)
    assert.ok(missingOutcome.reason.includes('no stored graph'))

    // Frozen graphs refuse further reviews (approve all edges first so the
    // freeze gate can actually pass).
    const loaded = await tools.get('memory_scm_get').execute({ graph_id: graphId }, execFor())
    const approveAll = loaded.graph.edges.map(edge => ({ edge_id: edge.edgeId, decision: 'approve' }))
    const reviewed = await tools.get('memory_scm_review').execute({ graph_id: graphId, decisions: approveAll }, execFor())
    assert.equal(reviewed.validation.ok, true)
    const frozen = await tools.get('memory_scm_freeze').execute({ graph_id: graphId }, execFor())
    assert.equal(frozen.frozen, true)
    const frozenReview = await tools.get('memory_scm_review').execute({ graph_id: graphId, decisions: approveAll }, execFor())
    assert.ok(frozenReview.reason.includes('frozen'))

    // Outcome records with invalid enums are rejected by the tool framework.
    await assert.rejects(
      () => tools.get('memory_scm_record_outcome').execute({ graph_id: graphId, arm: 'evil_arm', outcome: 'maybe' }, execFor()),
      /arm/,
    )

    // Stats on a graph with no events reports unidentifiable, never invented numbers.
    const stats = await tools.get('memory_scm_stats').execute({ graph_id: graphId }, execFor())
    assert.equal(stats.enabled, true)
    assert.equal(stats.arms.scm.n, 0)
    assert.equal(stats.ard, null)
    assert.ok(stats.note.includes('not identifiable'))

    // Adherence bounds stay inside [0,1] for arbitrary sequences.
    const adherence = await tools.get('memory_scm_record_adherence').execute({
      graph_id: graphId, planned_kinds: ['a', 'b', 'c'], actual_kinds: ['x', 'y'],
    }, execFor())
    assert.ok(adherence.adherence >= 0 && adherence.adherence <= 1)

    // Match with hostile limit values stays capped.
    const matched = await tools.get('memory_scm_match').execute({ limit: -3 }, execFor())
    assert.ok(matched.evaluated >= 0)
  } finally {
    for (const disposer of disposers.splice(0)) await disposer()
  }
})
