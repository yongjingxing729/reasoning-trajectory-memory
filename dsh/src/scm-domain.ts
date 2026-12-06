import { defineDomain, domainTable } from '@deepseek-ai/dsh-storage-domain'
import { z } from 'zod'

// v0.9.0 causalModel (SCM) layer — docs/step2-causal-graph-design.md §2.
// Behaviour-level black-box causal graphs kept strictly separate from the
// reasoningGraph: time-indexed external variables, per-edge evidenceLevel
// orthogonal to humanReview, and a human-primary composite confidence that
// can never upgrade evidenceLevel on its own. Additive law: every field
// carries a zod default so existing storage keeps reading unchanged.
export const scmNodeKindSchema = z.enum([
  'task_condition',
  'rule',
  'initial_state',
  'environment_state',
  'observation',
  'action',
  'emotion',
  'validation',
  'outcome',
])

export const scmNodeSourceSchema = z.enum([
  'event_log',
  'agent_claim',
  'system_inference',
  'verifier',
  'human',
])

export const scmEdgeTypeSchema = z.enum(['causal', 'measurement', 'definitional'])

export const scmEvidenceLevelSchema = z.enum([
  'temporal_only',
  'observational',
  'intervention_supported',
  'domain_assumption',
])

export const scmReviewStateSchema = z.enum([
  'pending',
  'approved_hypothesis',
  'rejected',
  'needs_more_evidence',
])

export const scmQuestionTypeSchema = z.enum([
  'T1_direction',
  'T2_confounder',
  'T3_upgrade',
  'T4_scope',
])

export const scmScopeSchema = z.object({
  taskPatterns: z.array(z.string()).default([]),
  structuralAxes: z.object({
    stateRichness: z.number().min(0).max(1).default(0),
    planningComplexity: z.number().min(0).max(1).default(0),
  }).default({ stateRichness: 0, planningComplexity: 0 }),
  sVariables: z.array(z.object({
    variable: z.string(),
    sourceEnv: z.string(),
    targetEnv: z.string(),
  })).default([]),
  invariance: z.array(z.object({
    envId: z.string(),
    edgeId: z.string(),
    effectDirection: z.string(),
    n: z.number().int().nonnegative(),
    ciLow: z.number().nullable(),
    ciHigh: z.number().nullable(),
  })).default([]),
  toolsRequired: z.array(z.string()).default([]),
  permissions: z.array(z.string()).default([]),
  statePreconditions: z.array(z.string()).default([]),
  modelHosts: z.array(z.string()).default([]),
  versions: z.array(z.string()).default([]),
}).default({
  taskPatterns: [],
  structuralAxes: { stateRichness: 0, planningComplexity: 0 },
  sVariables: [],
  invariance: [],
  toolsRequired: [],
  permissions: [],
  statePreconditions: [],
  modelHosts: [],
  versions: [],
})

export const scmEmotionStimulusSchema = z.object({
  stimuli: z.array(z.string().min(1).max(40)).default(['不甘', '恨', '麻木']),
  axis: z.string().min(1).max(80).default('emotion_valence'),
  action: z.enum(['eradicate']).default('eradicate'),
})

export const scmNecessityEvidenceSchema = z.object({
  estimand: z.string().default(''),
  evidenceLevel: scmEvidenceLevelSchema.default('domain_assumption'),
  evidenceIds: z.array(z.string()).default([]),
})

export const scmNodeSchema = z.object({
  id: z.string().min(1).max(40),
  kind: scmNodeKindSchema,
  text: z.string().min(1).max(400),
  timeIndex: z.number().int().min(-1).max(64),
  source: scmNodeSourceSchema,
  evidenceIds: z.array(z.string()).default([]),
  emotionStimulus: scmEmotionStimulusSchema.nullable().default(null),
  necessity: z.enum(['required', 'optional']).nullable().default(null),
  modality: z.enum(['obligatory', 'forbidden', 'permitted']).nullable().default(null),
  necessityEvidence: scmNecessityEvidenceSchema.nullable().default(null),
})

export const scmEdgeSchema = z.object({
  edgeId: z.string().min(1).max(120),
  sourceId: z.string().min(1).max(40),
  targetId: z.string().min(1).max(40),
  type: scmEdgeTypeSchema,
  inheritance: z.enum(['overridable', 'fixed']).default('overridable'),
  evidenceLevel: scmEvidenceLevelSchema.default('temporal_only'),
  humanReview: scmReviewStateSchema.default('pending'),
  reviewerRole: z.string().default(''),
  rationaleCode: z.string().default(''),
  humanWeight: z.number().min(0).max(1).default(0),
  modelCorrelation: z.number().min(0).max(1).default(0),
  confidence: z.number().min(0).max(1).default(0),
  scope: scmScopeSchema.default({
    taskPatterns: [],
    structuralAxes: { stateRichness: 0, planningComplexity: 0 },
    sVariables: [],
    invariance: [],
    toolsRequired: [],
    permissions: [],
    statePreconditions: [],
    modelHosts: [],
    versions: [],
  }),
  estimand: z.string().default(''),
  effectEstimate: z.number().nullable().default(null),
  ciLow: z.number().nullable().default(null),
  ciHigh: z.number().nullable().default(null),
  sampleSize: z.number().int().nonnegative().default(0),
  counterexampleIds: z.array(z.string()).default([]),
  evidenceIds: z.array(z.string()).default([]),
})

export const scmCausalFrameSchema = z.object({
  observer: z.string().min(1).max(40).default('agent'),
  basis: z.enum(['projection']).default('projection'),
  note: z.string().default(''),
})

export const causalModelSchema = z.object({
  graphId: z.string().min(1).max(120),
  rootGraphId: z.string().min(1).max(120),
  // Layered graphs: a specific graph is a delta over a generic base; the
  // merge keeps evidence honest (weakened overrides are audited, never
  // silently inflated). inheritEdgeIds selects the reusable backbone the
  // specific task extracts from the generic graph (empty = inherit all).
  // Additive defaults keep legacy records readable.
  specificity: z.enum(['generic', 'specific']).default('generic'),
  extendsGraphId: z.string().default(''),
  inheritEdgeIds: z.array(z.string()).default([]),
  nodes: z.array(scmNodeSchema).max(32),
  edges: z.array(scmEdgeSchema).max(64),
  scope: scmScopeSchema.default({
    taskPatterns: [],
    structuralAxes: { stateRichness: 0, planningComplexity: 0 },
    sVariables: [],
    invariance: [],
    toolsRequired: [],
    permissions: [],
    statePreconditions: [],
    modelHosts: [],
    versions: [],
  }),
  humanReview: scmReviewStateSchema.default('pending'),
  frozenAt: z.number().int().nonnegative().nullable().default(null),
  provenance: z.object({
    episodeIds: z.array(z.string()).default([]),
    schemaVersion: z.string().default('causalModel-v1'),
    graphVersion: z.number().int().positive().default(1),
    createdAt: z.number().int().nonnegative().default(0),
  }).default({ episodeIds: [], schemaVersion: 'causalModel-v1', graphVersion: 1, createdAt: 0 }),
  // Epistemological frame: the graph is an observer-imposed projection (因向量,
  // a habit), not a discovered objective truth. Additive default keeps legacy
  // records readable.
  causalFrame: scmCausalFrameSchema.default({ observer: 'agent', basis: 'projection', note: '' }),
})

export type CausalModel = z.infer<typeof causalModelSchema>

export const scmQuestionSchema = z.object({
  questionId: z.string().min(1).max(120),
  graphId: z.string().min(1).max(120),
  type: scmQuestionTypeSchema,
  edgeIds: z.array(z.string()).default([]),
  prompt: z.string().min(1).max(1000),
  options: z.array(z.string()).max(8).default([]),
  allowUnknown: z.boolean().default(true),
  status: z.enum(['pending', 'answered', 'expired']).default('pending'),
  answerChoice: z.number().int().min(-1).default(-1),
  answerRationale: z.string().default(''),
  createdAt: z.number().int().nonnegative().default(0),
})

export type ScmQuestion = z.infer<typeof scmQuestionSchema>

export const scmAdherenceSchema = z.object({
  adherenceId: z.string().min(1).max(120),
  graphId: z.string().min(1).max(120),
  taskId: z.string().default(''),
  plannedKinds: z.array(z.string()).default([]),
  actualKinds: z.array(z.string()).default([]),
  adherence: z.number().min(0).max(1).default(0),
  createdAt: z.number().int().nonnegative().default(0),
})

export type ScmAdherence = z.infer<typeof scmAdherenceSchema>

export const scmOutcomeSchema = z.object({
  eventId: z.string().min(1).max(120),
  graphId: z.string().min(1).max(120),
  taskId: z.string().default(''),
  arm: z.enum(['scm', 'placebo', 'no_memory']),
  outcome: z.enum(['success', 'fail']),
  createdAt: z.number().int().nonnegative().default(0),
})

export type ScmOutcome = z.infer<typeof scmOutcomeSchema>

export const reasoningMemoryScmDomain = defineDomain({
  name: 'reasoning_memory_scm',
  version: 1,
  layout: 'per-record',
  tables: {
    scm_graphs: domainTable<string, CausalModel>(causalModelSchema),
    scm_questions: domainTable<string, ScmQuestion>(scmQuestionSchema),
    scm_adherence: domainTable<string, ScmAdherence>(scmAdherenceSchema),
    scm_outcomes: domainTable<string, ScmOutcome>(scmOutcomeSchema),
  },
})
