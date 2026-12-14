import { z } from "zod";

// Mirrors the Pydantic models in jobsense/. Every response is parsed with these.

// Zod otherwise probes `new Function`, which the Content Security Policy blocks and logs.
z.config({ jitless: true });

export const modeSchema = z.enum(["keyword", "semantic", "hybrid"]);
export type Mode = z.infer<typeof modeSchema>;
export const MODES = modeSchema.options;

const jobSummaryShape = {
  id: z.number(),
  title: z.string(),
  company: z.string(),
  location: z.string(),
  remote: z.boolean(),
  salary: z.string().nullable(),
  posted_at: z.string().nullable(),
  source: z.string(),
  url: z.string(),
  tags: z.array(z.string()),
};

const jobSummarySchema = z.object(jobSummaryShape);

export const scoresSchema = z.object({
  keyword: z
    .object({ rank: z.number(), ts_rank_cd: z.number(), matched_all_terms: z.boolean() })
    .nullable(),
  semantic: z.object({ rank: z.number(), cosine_similarity: z.number() }).nullable(),
  rrf: z.number().nullable(),
});
export type Scores = z.infer<typeof scoresSchema>;

export const resultSchema = z.object({
  ...jobSummaryShape,
  score: z.number(),
  scores: scoresSchema,
});
export type Result = z.infer<typeof resultSchema>;

export const searchResponseSchema = z.object({
  query: z.string(),
  mode: modeSchema,
  count: z.number(),
  offset: z.number(),
  has_more: z.boolean(),
  results: z.array(resultSchema),
});
export type SearchResponse = z.infer<typeof searchResponseSchema>;

export const jobDetailSchema = z.object({
  ...jobSummaryShape,
  description: z.string(),
  is_active: z.boolean(),
});
export type JobDetail = z.infer<typeof jobDetailSchema>;

export const similarResponseSchema = z.object({
  results: z.array(z.object({ ...jobSummaryShape, cosine_similarity: z.number() })),
});

export const profileSchema = z.object({
  skills: z.array(z.string()),
  seniority: z.enum(["intern", "junior", "mid", "senior", "lead", "unknown"]),
  roles_wanted: z.array(z.string()),
  locations: z.array(z.string()),
  remote_preference: z.enum(["remote_only", "remote_preferred", "onsite", "no_preference"]),
});
export type Profile = z.infer<typeof profileSchema>;

export const matchSchema = z.object({
  ...jobSummaryShape,
  score: z.number(),
  breakdown: z.object({
    cosine_similarity: z.number(),
    skill_overlap: z.number(),
    matched_skills: z.array(z.string()),
    location_match: z.boolean(),
    seniority_mismatch: z.boolean(),
  }),
  why: z.string().nullable(),
  fit: z.number().nullable(),
});
export type Match = z.infer<typeof matchSchema>;

export const matchResponseSchema = z.object({
  profile: profileSchema,
  reranked: z.boolean(),
  rerank_error: z.string().nullable(),
  results: z.array(matchSchema),
});
export type MatchResponse = z.infer<typeof matchResponseSchema>;

export const toolCallSchema = z.object({
  name: z.string(),
  args: z.record(z.string(), z.unknown()),
  error: z.record(z.string(), z.unknown()).nullable(),
});
export type ToolCall = z.infer<typeof toolCallSchema>;

const preferencesSchema = z.record(z.string(), z.string());
export type Preferences = z.infer<typeof preferencesSchema>;

export const chatHistorySchema = z.object({
  messages: z.array(
    z.object({
      role: z.enum(["user", "assistant"]),
      text: z.string(),
      tool_calls: z.array(toolCallSchema),
      jobs: z.array(jobSummarySchema),
    }),
  ),
  preferences: preferencesSchema,
});
export type ChatMessage = z.infer<typeof chatHistorySchema>["messages"][number];

export const preferencesResponseSchema = z.object({ preferences: preferencesSchema });

export const chatEventSchema = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("tool_start"),
    name: z.string(),
    args: z.record(z.string(), z.unknown()),
  }),
  z.object({
    type: z.literal("tool_end"),
    call: toolCallSchema,
    jobs: z.array(jobSummarySchema),
    preferences: preferencesSchema,
  }),
  z.object({ type: z.literal("text"), delta: z.string() }),
  z.object({ type: z.literal("done") }),
  z.object({ type: z.literal("error"), status: z.number(), message: z.string() }),
]);
export type ChatEvent = z.infer<typeof chatEventSchema>;

const metricRowSchema = z.object({
  mode: z.string(),
  recall: z.number(),
  ndcg: z.number(),
  mrr: z.number(),
  unjudged: z.number(),
});

export const evalResultsSchema = z.discriminatedUnion("available", [
  z.object({ available: z.literal(false) }),
  z.object({
    available: z.literal(true),
    active_jobs: z.number(),
    embedding_model: z.string(),
    reranker: z.string().nullable(),
    matches_labeled_set: z.boolean(),
    queries_total: z.number(),
    queries_evaluated: z.number(),
    modes: z.array(metricRowSchema),
    per_query: z.array(
      z.object({
        id: z.string(),
        query: z.string(),
        relevant: z.number(),
        ndcg: z.record(z.string(), z.number()),
      }),
    ),
    no_relevant: z.array(z.string()),
    unlabeled: z.array(z.string()),
  }),
]);
export type EvalResults = Extract<z.infer<typeof evalResultsSchema>, { available: true }>;
