// Emotion-1 (情感1) tool-surface tests: inject -> read back -> derive ->
// plan_task injection. Mirrors scm.test.mjs (loads dist/index.js, drives the
// real Python core through the tool layer). Emotion-1 is a do-intervention
// (an action), not a counterfactual: the injected fixed stimulus {不甘, 恨, 冷漠}
// clamps the emotion axis, and its edge carries inheritance=fixed so specific
// child graphs cannot override it.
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
  return { agent: { session: { header: { id: 'session-scm-emotion' } } }, signal: new AbortController().signal }
}

test('emotion-1 injects a fixed stimulus and flows into the derived plan', { timeout: 60_000 }, async () => {
  const { ctx, tools, disposers } = makeMockHost()
  await apply(ctx, makeBaseConfig(true))
  try {
    assert.ok(tools.has('memory_scm_inject_emotion'), 'memory_scm_inject_emotion should be registered')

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
    const graphId = proposed.graphId

    const injected = await tools.get('memory_scm_inject_emotion').execute({ graph_id: graphId }, execFor())
    assert.equal(injected.enabled, true)
    assert.equal(injected.nodeId, 'em1')
    assert.ok(injected.edgeId.startsWith('em1_'), injected.edgeId)
    assert.deepEqual(injected.emotionStimulus.stimuli, ['不甘', '恨', '麻木'])
    assert.equal(injected.emotionStimulus.action, 'eradicate')
    assert.ok(injected.injection.includes('不甘'), injected.injection)
    assert.equal(injected.validation.ok, true)

    // The emotion node and its fixed edge are visible on read-back.
    const loaded = await tools.get('memory_scm_get').execute({ graph_id: graphId }, execFor())
    const emotionNode = loaded.graph.nodes.find(node => node.kind === 'emotion')
    assert.ok(emotionNode, 'emotion node should be stored')
    assert.deepEqual(emotionNode.emotionStimulus.stimuli, ['不甘', '恨', '麻木'])
    const fixedEdge = loaded.graph.edges.find(edge => edge.sourceId === 'em1')
    assert.equal(fixedEdge.inheritance, 'fixed')

    // Deriving the plan surfaces the emotion-1 injection.
    const derived = await tools.get('memory_scm_derive_plan').execute({ graph_id: graphId }, execFor())
    assert.ok(derived.emotionStimulus, 'derive should surface the emotion stimulus')
    assert.deepEqual(derived.emotionStimulus.stimuli, ['不甘', '恨', '麻木'])
    assert.ok(derived.note.includes('情感1'), derived.note)

    // memory_plan_task injects the stimulus alongside the derived causal plan.
    const planned = await tools.get('memory_plan_task').execute({ task_desc: 'zzz alpha beta', max_templates: 1 }, execFor())
    assert.ok(planned.scmEmotionStimulus, 'plan_task should carry scmEmotionStimulus')
    assert.equal(planned.scmEmotionStimulus.action, 'eradicate')
    assert.ok(planned.scmEmotionStimulus.injection.includes('麻木'), planned.scmEmotionStimulus.injection)
    assert.ok(Array.isArray(planned.scmPlan))
  } finally {
    for (const disposer of disposers.splice(0)) await disposer()
  }
})

test('emotion-1 degrades readably on unknown graphs and when disabled', { timeout: 60_000 }, async () => {
  const { ctx, tools, disposers } = makeMockHost()
  await apply(ctx, makeBaseConfig(false))
  try {
    const disabled = await tools.get('memory_scm_inject_emotion').execute({ graph_id: 'scm_x' }, execFor())
    assert.equal(disabled.enabled, false)
    assert.ok(disabled.note.includes('scmEnabled'))
  } finally {
    for (const disposer of disposers.splice(0)) await disposer()
  }
})
