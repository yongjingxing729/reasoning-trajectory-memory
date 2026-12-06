/** SCM tool output schemas: the model-facing JSON shape of every memory_scm_* result.
 *  Split from tool-schemas.ts to respect the structure guard. Pure constants.
 *  A candidate causal graph is a behaviour-level hypothesis: edges default to
 *  temporal_only evidence and pending human review; confidence is the
 *  human-primary composite and never upgrades evidenceLevel on its own. */

// v0.9.0 causalModel (SCM) surface output shapes. The candidate graph is a
// behaviour-level hypothesis: edges default to temporal_only evidence and
// pending human review; confidence is the human-primary composite and never
// upgrades evidenceLevel on its own.

export const SCM_QUESTION_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    questionId: { type: 'string', required: true },
    type: { type: 'string', required: true, enum: ['T1_direction', 'T2_confounder', 'T3_upgrade', 'T4_scope'] },
    edgeIds: { type: 'array', required: true, items: { type: 'string' } },
    prompt: { type: 'string', required: true },
    options: { type: 'array', required: true, items: { type: 'string' } },
    allowUnknown: { type: 'boolean', required: true },
    status: { type: 'string', required: true, enum: ['pending', 'answered', 'expired'] },
  },
} as const

export const SCM_EDGE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    edgeId: { type: 'string', required: true },
    sourceId: { type: 'string', required: true },
    targetId: { type: 'string', required: true },
    type: { type: 'string', required: true, enum: ['causal', 'measurement', 'definitional'] },
    inheritance: { type: 'string', enum: ['overridable', 'fixed'] },
    evidenceLevel: { type: 'string', required: true, enum: ['temporal_only', 'observational', 'intervention_supported', 'domain_assumption'] },
    humanReview: { type: 'string', required: true, enum: ['pending', 'approved_hypothesis', 'rejected', 'needs_more_evidence'] },
    humanWeight: { type: 'number', required: true },
    modelCorrelation: { type: 'number', required: true },
    confidence: { type: 'number', required: true },
    sampleSize: { type: 'integer', required: true },
    counterexampleIds: { type: 'array', required: true, items: { type: 'string' } },
  },
} as const

export const SCM_NODE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    id: { type: 'string', required: true },
    kind: { type: 'string', required: true, enum: ['task_condition', 'rule', 'initial_state', 'environment_state', 'observation', 'action', 'emotion', 'validation', 'outcome'] },
    text: { type: 'string', required: true },
    timeIndex: { type: 'integer', required: true },
    source: { type: 'string', required: true, enum: ['event_log', 'agent_claim', 'system_inference', 'verifier', 'human'] },
    evidenceIds: { type: 'array', required: true, items: { type: 'string' } },
    emotionStimulus: { type: 'json' },
    necessity: { type: 'string', enum: ['required', 'optional'] },
    modality: { type: 'string', enum: ['obligatory', 'forbidden', 'permitted'] },
    necessityEvidence: { type: 'json' },
  },
} as const

export const SCM_PROPOSE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    stored: { type: 'boolean' },
    nodeCount: { type: 'integer' },
    edgeCount: { type: 'integer' },
    evidenceCounts: { type: 'json' },
    questions: { type: 'array', items: SCM_QUESTION_OUTPUT_SCHEMA },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_LIST_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphs: {
      type: 'array', required: true,
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          graphId: { type: 'string', required: true },
          rootGraphId: { type: 'string', required: true },
          nodeCount: { type: 'integer', required: true },
          edgeCount: { type: 'integer', required: true },
          humanReview: { type: 'string', required: true },
          frozen: { type: 'boolean', required: true },
          createdAt: { type: 'integer', required: true },
          interventionSupportedEdges: { type: 'integer', required: true },
          rejectedEdges: { type: 'integer', required: true },
        },
      },
    },
    reason: { type: 'string' },
  },
} as const

export const SCM_GET_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graph: {
      type: 'object', additionalProperties: false,
      properties: {
        graphId: { type: 'string', required: true },
        rootGraphId: { type: 'string', required: true },
        humanReview: { type: 'string', required: true },
        frozenAt: { type: 'json', required: true },
        nodes: { type: 'array', required: true, items: SCM_NODE_OUTPUT_SCHEMA },
        edges: { type: 'array', required: true, items: SCM_EDGE_OUTPUT_SCHEMA },
        provenance: {
          type: 'object', additionalProperties: false,
          properties: {
            episodeIds: { type: 'array', required: true, items: { type: 'string' } },
            schemaVersion: { type: 'string', required: true },
            graphVersion: { type: 'integer', required: true },
            createdAt: { type: 'integer', required: true },
          },
        },
        causalFrame: {
          type: 'object', additionalProperties: false,
          properties: {
            observer: { type: 'string', required: true },
            basis: { type: 'string', required: true, enum: ['projection'] },
            note: { type: 'string', required: true },
          },
        },
      },
    },
    pendingQuestions: { type: 'array', items: SCM_QUESTION_OUTPUT_SCHEMA },
    reason: { type: 'string' },
  },
} as const

export const SCM_REVIEW_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    applied: {
      type: 'array', required: true,
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          edgeId: { type: 'string', required: true },
          humanReview: { type: 'string', required: true, enum: ['pending', 'approved_hypothesis', 'rejected', 'needs_more_evidence'] },
          humanWeight: { type: 'number', required: true },
          confidence: { type: 'number', required: true },
        },
      },
    },
    nextAction: { type: 'string', enum: ['freeze', 'ask', 'archive'] },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_PENDING_QUESTIONS_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    questions: { type: 'array', required: true, items: SCM_QUESTION_OUTPUT_SCHEMA },
    reason: { type: 'string' },
  },
} as const

export const SCM_ANSWER_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    questionId: { type: 'string' },
    applied: {
      type: 'array', required: true,
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          edgeId: { type: 'string', required: true },
          humanReview: { type: 'string', required: true, enum: ['pending', 'approved_hypothesis', 'rejected', 'needs_more_evidence'] },
          humanWeight: { type: 'number', required: true },
          confidence: { type: 'number', required: true },
        },
      },
    },
    note: { type: 'string' },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
  },
} as const

export const SCM_FREEZE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    frozen: { type: 'boolean', required: true },
    frozenAt: { type: 'json' },
    blocking: { type: 'array', required: true, items: { type: 'string' } },
    reason: { type: 'string' },
  },
} as const

export const SCM_MATCH_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    candidates: {
      type: 'array', required: true,
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          graphId: { type: 'string', required: true },
          rootGraphId: { type: 'string', required: true },
          gate: { type: 'string', required: true, enum: ['pass', 'ask', 'reject'] },
          gateReason: { type: 'string', required: true },
          mechanismMatch: { type: 'number', required: true },
          structureMatch: { type: 'json' },
          evidenceScore: { type: 'number', required: true },
          confidenceMean: { type: 'number', required: true },
          interventionEdges: { type: 'integer', required: true },
          counterexamples: { type: 'integer', required: true },
          patternCompatible: { type: 'boolean', required: true },
          frozen: { type: 'boolean', required: true },
        },
      },
    },
    evaluated: { type: 'integer', required: true },
    reason: { type: 'string' },
  },
} as const

export const SCM_PLAN_STEP_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    index: { type: 'integer', required: true },
    nodeId: { type: 'string', required: true },
    kind: { type: 'string', required: true, enum: ['action', 'validation'] },
    text: { type: 'string', required: true },
    evidenceLevel: { type: 'string', required: true, enum: ['temporal_only', 'observational', 'intervention_supported', 'domain_assumption'] },
    expectedChanges: { type: 'array', required: true, items: { type: 'string' } },
    verifications: { type: 'array', required: true, items: { type: 'string' } },
    prohibitions: { type: 'array', required: true, items: { type: 'string' } },
    moduleDemands: {
      type: 'array', required: true,
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          kind: { type: 'string', required: true, enum: ['retrieve_memory', 'retrieve_template', 'use_skill', 'invoke_tool', 'verify', 'rollback_check', 'retrieve_document'] },
          intent: { type: 'string', required: true },
        },
      },
    },
  },
} as const

export const SCM_DERIVE_PLAN_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    specificity: { type: 'string' },
    steps: { type: 'array', required: true, items: SCM_PLAN_STEP_OUTPUT_SCHEMA },
    mergeAudit: { type: 'array', required: true, items: { type: 'json' } },
    emotionStimulus: { type: 'json' },
    constraints: {
      type: 'array',
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          nodeId: { type: 'string', required: true },
          text: { type: 'string', required: true },
          necessity: { type: 'string', required: true, enum: ['required', 'optional'] },
          modality: { type: 'string', required: true, enum: ['obligatory', 'forbidden', 'permitted'] },
        },
      },
    },
    note: { type: 'string' },
    reason: { type: 'string' },
  },
} as const

export const SCM_INJECT_RULE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    nodeId: { type: 'string' },
    necessity: { type: 'string', enum: ['required', 'optional'] },
    modality: { type: 'string', enum: ['obligatory', 'forbidden', 'permitted'] },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_VERIFY_RULE_NECESSITY_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    ruleId: { type: 'string' },
    found: { type: 'boolean' },
    keptRate: { type: 'json' },
    removedRate: { type: 'json' },
    effect: { type: 'json' },
    ciLow: { type: 'json' },
    ciHigh: { type: 'json' },
    necessary: { type: 'boolean' },
    necessityEvidence: { type: 'json' },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_INJECT_EMOTION_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    nodeId: { type: 'string' },
    edgeId: { type: 'string' },
    emotionStimulus: { type: 'json' },
    injection: { type: 'string' },
    validation: {
      type: 'object', additionalProperties: false,
      properties: {
        ok: { type: 'boolean', required: true },
        errors: { type: 'array', required: true, items: { type: 'string' } },
        warnings: { type: 'array', required: true, items: { type: 'string' } },
      },
    },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_ADHERENCE_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    adherenceId: { type: 'string' },
    graphId: { type: 'string' },
    adherence: { type: 'number', required: true },
    stored: { type: 'boolean' },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_OUTCOME_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    eventId: { type: 'string' },
    graphId: { type: 'string' },
    arm: { type: 'string', required: true, enum: ['scm', 'placebo', 'no_memory'] },
    outcome: { type: 'string', required: true, enum: ['success', 'fail'] },
    stored: { type: 'boolean' },
    reason: { type: 'string' },
    note: { type: 'string' },
  },
} as const

export const SCM_STATS_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    enabled: { type: 'boolean', required: true },
    graphId: { type: 'string' },
    arms: { type: 'json', required: true },
    ard: { type: 'json' },
    ciLow: { type: 'json' },
    ciHigh: { type: 'json' },
    note: { type: 'string', required: true },
    reason: { type: 'string' },
  },
} as const
