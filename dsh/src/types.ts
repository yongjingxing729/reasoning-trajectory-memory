/** Shared response and transport types exchanged between the plugin layers. */
import type { JsonValue } from '@deepseek-ai/dsh-session'
import type { DocumentChunk } from './document-domain.js'
import type { MemoryItem, StrategyTemplate } from './domain.js'

export type Route = 'auto' | 'semantic' | 'structure' | 'graph' | 'hybrid'
export type EnterpriseRuleRagStatus = 'disabled' | 'ready' | 'no_matches' | 'unavailable' | 'invalid_configuration'

export type DistillResponse = {
  stored: boolean
  reason: string
  memories?: MemoryItem[]
  gateRejectedCount?: number
}
export type RetrievalRow = {
  item: { reasoning?: string; reasoningGraph?: MemoryItem['reasoningGraph'] }
  memoryId: string
  outcome: 'success' | 'fail'
  contextScore: number
  reasoningScore: number
  semanticScore: number
  structureScore: number
  graphScore: number
  lexicalScore: number
  vectorScore: number
  templateScore: number
  deprecated: boolean
  combinedScore: number
  utilityMultiplier: number
}
export type RetrievalResponse = {
  results: RetrievalRow[]
  candidateScores: Array<{
    memoryId: string
    outcome: 'success' | 'fail'
    contextScore: number
    reasoningScore: number
    semanticScore: number
    structureScore: number
    graphScore: number
    lexicalScore: number
    vectorScore: number
    templateScore: number
    combinedScore: number
    utilityMultiplier: number
    contextRank: number | null
    reasoningRank: number | null
    structureRank: number | null
    graphRank: number | null
    lexicalRank: number | null
    vectorRank: number | null
    combinedRank: number
    selectedRank: number | null
    causalApplied: boolean
    causalUplift: number
    causalSamples: number
    simpsonParadox: boolean
    causalStrata: string
    estimatorVersion: string
  }>
  queryHash: string
  balance: {
    positiveCount: number
    negativeCount: number
    ratio: number
    fallbackUsed: boolean
    thresholdFilteredCount: number
  }
  fusionWeights: { context: number; reasoning: number; structure: number; graph: number; vector: number; lexical: number; template?: number }
  fusionMode: 'weighted' | 'rrf'
  templateChannelWeight?: number
  deprecatedFilteredCount?: number
  simpsonNote?: string
  superposition?: Array<{
    id: string
    amplitude: number
    phase: number
    p: number
    interferenceDeltaRaw: number
    interferenceDelta: number
    coherence: number
    collapseReason: string
  }>
  quantum?: {
    coherence: number
    coherenceBefore: number
    coherenceAfter: number
    collapseReason: string
    estimatorVersion: string
  }
  reason: string
}

export type TaskPattern = 'multi_hop_qa' | 'code_synthesis' | 'tool_orchestration' | 'gui_operation' | 'long_horizon_planning' | 'numeric_search' | 'general'

export type PlanResponse = {
  pattern: TaskPattern
  confidence: number
  evidence: Array<{ signal: string; hit: JsonValue; weight: number }>
  scores: Record<string, number>
  fallback: boolean
  matchedTemplates: Array<{
    templateId: string
    name: string
    description: string
    taskPatterns: string[]
    steps: StrategyTemplate['steps']
    structureSignature: string[]
    preconditions: string[]
    activeRetrievalPoints: number[]
    score: number
    breakdown: { struct: number; lexical: number; pattern: number; quality: number }
    strongMatch: boolean
    injectable: boolean
    deprecated: boolean
    utility: StrategyTemplate['utility']
  }>
  plan: string
  audit: {
    matchThreshold: number
    evaluatedTemplates: number
    querySignature: string[]
  }
  superposition?: Array<{
    id: string
    amplitude: number
    phase: number
    p: number
    interferenceDeltaRaw: number
    interferenceDelta: number
    coherence: number
    collapseReason: string
  }>
  quantum?: {
    coherence: number
    coherenceBefore: number
    coherenceAfter: number
    collapseReason: string
    estimatorVersion: string
  }
  scmCandidates?: Array<{
    graphId: string
    gate: 'pass' | 'ask' | 'reject'
    gateReason: string
    evidenceScore: number
    confidenceMean: number
    interventionEdges: number
    frozen: boolean
  }>
  scmNote?: string
  scmPlan?: ScmPlanStep[]
  scmEmotionStimulus?: ScmEmotionStimulus | null
}

export type PublishValidateResponse = {
  valid: boolean
  issues: string[]
  normalized: {
    name: string
    description: string
    taskPatterns: string[]
    steps: Array<{ index: number; title: string; moduleDemands: Array<{ kind: string; intent: string }> }>
    preconditions: string[]
    structureSignature: string[]
  }
}

export type DocumentRetrieveResponse = {
  results: Array<{
    chunkId: string
    docId: string
    seq: number
    headingPath: string[]
    text: string
    hop: number
    viaChunkId: string
    docName: string
    source: string
    version: string
    links: { prevChunkId: string; nextChunkId: string; parentChunkId: string }
    score: number
    breakdown: { lexical: number; vector: number; pattern: number; link: number }
  }>
  pattern: string
  patternFallback: boolean
  expansion: {
    graphNodeCount: number
    stepBackTerms: string[]
    intentTexts: string[]
    pseudoFeedbackUsed: boolean
  }
  fusionMode: 'rrf' | 'weighted'
  audit: { eligibleChunks: number; visitedChunks: number; seeds: number; maxHops: number; expandCap: number }
  reason: string
}

export type DocumentImportResponse = {
  docId: string
  name: string
  charCount: number
  chunkCount: number
  chunks: DocumentChunk[]
  audit: {
    truncated: boolean
    headingsDetected: boolean
    unresolvedRefs: number
    oversizedParagraphs: number
    contentTruncated: boolean
  }
}

export type DocumentDeletePlanResponse = {
  docId: string
  chunkIds: string[]
}

export type CausalEstimateResponse = {
  causalApplied: boolean
  causalMultiplier: number
  ate: number
  ateVariance: number
  se: number
  ciLower: number
  ciUpper: number
  ateShrunk: number
  crude: number
  crudeSe: number
  simpsonFlip: boolean
  iptwAte: number
  iptwDisagreement: boolean
  pairedAte: number
  pairedPairs: number
  nEff: number
  nTreated: number
  nControl: number
  cate: Array<{ stratum: string; n1: number; n0: number; y1: number; y0: number; cate: number }>
  droppedStrata: string[]
  estimatorVersion: string
  reason: string
}

export type ClassifyResponse = {
  pattern: TaskPattern
  confidence: number
  evidence: Array<{ signal: string; hit: JsonValue; weight: number }>
  scores: Record<string, number>
  fallback: boolean
}

// v0.9.0 causalModel (SCM) surface response types. The Python core owns the
// structure validation; these types describe what the tool layer parses.
export type ScmValidation = { ok: boolean; errors: string[]; warnings: string[] }

export type ScmQuestionView = {
  questionId: string
  type: 'T1_direction' | 'T2_confounder' | 'T3_upgrade' | 'T4_scope'
  edgeIds: string[]
  prompt: string
  options: string[]
  allowUnknown: boolean
  status: 'pending' | 'answered' | 'expired'
}

export type ScmProposeResponse = {
  enabled: boolean
  graphId?: string
  stored?: boolean
  nodeCount?: number
  edgeCount?: number
  evidenceCounts?: Record<string, number>
  questions?: ScmQuestionView[]
  validation?: ScmValidation
  reason?: string
  note?: string
}

export type ScmListResponse = {
  enabled: boolean
  graphs: Array<{
    graphId: string
    rootGraphId: string
    nodeCount: number
    edgeCount: number
    humanReview: ScmReviewState
    frozen: boolean
    createdAt: number
    interventionSupportedEdges: number
    rejectedEdges: number
  }>
  reason?: string
}

export type ScmNodeKind = 'task_condition' | 'rule' | 'initial_state' | 'environment_state' | 'observation' | 'action' | 'emotion' | 'validation' | 'outcome'
export type ScmNodeSource = 'event_log' | 'agent_claim' | 'system_inference' | 'verifier' | 'human'
export type ScmEdgeType = 'causal' | 'measurement' | 'definitional'
export type ScmEvidenceLevel = 'temporal_only' | 'observational' | 'intervention_supported' | 'domain_assumption'
export type ScmReviewState = 'pending' | 'approved_hypothesis' | 'rejected' | 'needs_more_evidence'

export type ScmCausalFrame = {
  observer: string
  basis: 'projection'
  note: string
}

export type ScmAppliedEdge = {
  edgeId: string
  humanReview: ScmReviewState
  humanWeight: number
  confidence: number
}

export type ScmReviewResponse = {
  enabled: boolean
  graphId?: string
  applied: ScmAppliedEdge[]
  nextAction?: 'freeze' | 'ask' | 'archive'
  validation?: ScmValidation
  reason?: string
  note?: string
}

export type ScmPendingQuestionsResponse = {
  enabled: boolean
  questions: ScmQuestionView[]
  reason?: string
}

export type ScmAnswerResponse = {
  enabled: boolean
  questionId?: string
  applied: ScmAppliedEdge[]
  note?: string
  validation?: ScmValidation
  reason?: string
}

export type ScmFreezeResponse = {
  enabled: boolean
  graphId?: string
  frozen: boolean
  frozenAt?: number | null
  blocking: string[]
  reason?: string
}

export type ScmMatchResponse = {
  enabled: boolean
  candidates: Array<{
    graphId: string
    rootGraphId: string
    gate: 'pass' | 'ask' | 'reject'
    gateReason: string
    mechanismMatch: number
    structureMatch?: number | null
    evidenceScore: number
    confidenceMean: number
    interventionEdges: number
    counterexamples: number
    patternCompatible: boolean
    frozen: boolean
  }>
  evaluated: number
  reason?: string
}

export type ScmModuleDemand = {
  kind: 'retrieve_memory' | 'retrieve_template' | 'use_skill' | 'invoke_tool' | 'verify' | 'rollback_check' | 'retrieve_document'
  intent: string
}

export type ScmEmotionStimulusSpec = {
  stimuli: string[]
  axis: string
  action: 'eradicate'
}

export type ScmEmotionStimulus = ScmEmotionStimulusSpec & {
  nodeId: string
  injection: string
}

export type ScmConstraint = {
  nodeId: string
  text: string
  necessity: 'required' | 'optional'
  modality: 'obligatory' | 'forbidden' | 'permitted'
}

export type ScmNecessityEvidence = {
  estimand: string
  evidenceLevel: ScmEvidenceLevel
  evidenceIds: string[]
}

export type ScmPlanStep = {
  index: number
  nodeId: string
  kind: 'action' | 'validation'
  text: string
  evidenceLevel: ScmEvidenceLevel
  expectedChanges: string[]
  verifications: string[]
  prohibitions: string[]
  moduleDemands: ScmModuleDemand[]
}

export type ScmDerivePlanResponse = {
  enabled: boolean
  graphId?: string
  specificity?: string
  steps: ScmPlanStep[]
  mergeAudit: JsonValue[]
  emotionStimulus?: ScmEmotionStimulus | null
  constraints?: ScmConstraint[]
  note?: string
  reason?: string
}

export type ScmInjectRuleResponse = {
  enabled: boolean
  graphId?: string
  nodeId?: string
  necessity?: 'required' | 'optional'
  modality?: 'obligatory' | 'forbidden' | 'permitted'
  validation?: ScmValidation
  reason?: string
  note?: string
}

export type ScmVerifyRuleNecessityResponse = {
  enabled: boolean
  graphId?: string
  ruleId?: string
  found?: boolean
  keptRate?: number | null
  removedRate?: number | null
  effect?: number | null
  ciLow?: number | null
  ciHigh?: number | null
  necessary?: boolean
  necessityEvidence?: ScmNecessityEvidence
  validation?: ScmValidation
  reason?: string
  note?: string
}

export type ScmInjectEmotionResponse = {
  enabled: boolean
  graphId?: string
  nodeId?: string
  edgeId?: string
  emotionStimulus?: ScmEmotionStimulus
  injection?: string
  validation?: ScmValidation
  reason?: string
  note?: string
}

export type ScmAdherenceResponse = {
  enabled: boolean
  adherenceId?: string
  graphId?: string
  adherence: number
  stored?: boolean
  reason?: string
  note?: string
}

export type ScmOutcomeResponse = {
  enabled: boolean
  eventId?: string
  graphId?: string
  arm: 'scm' | 'placebo' | 'no_memory'
  outcome: 'success' | 'fail'
  stored?: boolean
  reason?: string
  note?: string
}

export type ScmStatsResponse = {
  enabled: boolean
  graphId?: string
  arms: {
    scm: { n: number; success: number; rate: number | null }
    placebo: { n: number; success: number; rate: number | null }
    no_memory: { n: number; success: number; rate: number | null }
  }
  ard?: number | null
  ciLow?: number | null
  ciHigh?: number | null
  note: string
  reason?: string
}

export type ScmGetResponse = {
  enabled: boolean
  graph?: {
    graphId: string
    rootGraphId: string
    humanReview: ScmReviewState
    frozenAt: number | null
    nodes: Array<{
      id: string
      kind: ScmNodeKind
      text: string
      timeIndex: number
      source: ScmNodeSource
      evidenceIds: string[]
      emotionStimulus?: ScmEmotionStimulusSpec | null
      necessity?: 'required' | 'optional'
      modality?: 'obligatory' | 'forbidden' | 'permitted'
      necessityEvidence?: ScmNecessityEvidence | null
    }>
    edges: Array<{
      edgeId: string
      sourceId: string
      targetId: string
      type: ScmEdgeType
      inheritance?: 'overridable' | 'fixed'
      evidenceLevel: ScmEvidenceLevel
      humanReview: ScmReviewState
      humanWeight: number
      modelCorrelation: number
      confidence: number
      sampleSize: number
      counterexampleIds: string[]
    }>
    provenance: {
      episodeIds: string[]
      schemaVersion: string
      graphVersion: number
      createdAt: number
    }
    causalFrame?: ScmCausalFrame
  }
  pendingQuestions?: ScmQuestionView[]
  reason?: string
}
