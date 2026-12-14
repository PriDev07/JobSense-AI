// Shapes copied from the API's Pydantic models. Used by tests only.
export const result = {
  id: 1,
  title: "Backend Engineer",
  company: "Acme",
  location: "Berlin",
  remote: true,
  salary: null,
  posted_at: "2026-12-10T00:00:00Z",
  source: "greenhouse",
  url: "https://example.com/1",
  tags: ["Engineering"],
  score: 0.0325,
  scores: {
    keyword: { rank: 2, ts_rank_cd: 0.4, matched_all_terms: false },
    semantic: { rank: 1, cosine_similarity: 0.71 },
    rrf: 0.0325,
  },
};

export const searchResponse = {
  query: "python",
  mode: "hybrid",
  count: 1,
  offset: 0,
  has_more: false,
  results: [result],
};

export function jsonResponse(body: unknown, init?: ResponseInit): Response {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}
