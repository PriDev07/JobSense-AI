import { modeSchema, type Mode } from "@/lib/api/schemas";

export type SearchState = {
  q: string;
  mode: Mode;
  remote: "any" | "true" | "false";
  location: string;
  days: "any" | "7" | "30" | "90";
  sort: "relevance" | "newest";
};

export const DEFAULT_STATE: SearchState = {
  q: "",
  mode: "hybrid",
  remote: "any",
  location: "",
  days: "any",
  sort: "relevance",
};

export const PAGE_SIZE = 20;

function oneOf<T extends string>(value: string | null, allowed: readonly T[], fallback: T): T {
  return allowed.includes(value as T) ? (value as T) : fallback;
}

/** Anything odd in a shared URL falls back to the default instead of erroring. */
export function parseSearchState(params: URLSearchParams): SearchState {
  return {
    q: (params.get("q") ?? "").slice(0, 300),
    mode: oneOf(params.get("mode"), modeSchema.options, "hybrid"),
    remote: oneOf(params.get("remote"), ["any", "true", "false"], "any"),
    location: (params.get("location") ?? "").slice(0, 100),
    days: oneOf(params.get("days"), ["any", "7", "30", "90"], "any"),
    sort: oneOf(params.get("sort"), ["relevance", "newest"], "relevance"),
  };
}

/** Page URL: defaults are left out so shared links stay short. */
export function toPageQuery(state: SearchState): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(state)) {
    if (value !== DEFAULT_STATE[key as keyof SearchState]) params.set(key, value);
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function toApiParams(state: SearchState, offset: number): URLSearchParams {
  const params = new URLSearchParams({
    q: state.q.trim(),
    mode: state.mode,
    sort: state.sort,
    limit: String(PAGE_SIZE),
    offset: String(offset),
  });
  if (state.remote !== "any") params.set("remote", state.remote);
  if (state.location.trim()) params.set("location", state.location.trim());
  if (state.days !== "any") params.set("posted_within_days", state.days);
  return params;
}
