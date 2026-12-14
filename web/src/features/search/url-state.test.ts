import { describe, expect, it } from "vitest";
import { DEFAULT_STATE, parseSearchState, toApiParams, toPageQuery } from "./url-state";

describe("search URL state", () => {
  it("round-trips through the page URL", () => {
    const state = {
      ...DEFAULT_STATE,
      q: "c++ dev",
      mode: "keyword" as const,
      remote: "true" as const,
    };
    const query = toPageQuery(state);
    expect(parseSearchState(new URLSearchParams(query))).toEqual(state);
  });

  it("leaves defaults out of shared links", () => {
    expect(toPageQuery({ ...DEFAULT_STATE, q: "go" })).toBe("?q=go");
  });

  it("ignores values it does not know", () => {
    const state = parseSearchState(new URLSearchParams("mode=magic&remote=yes&days=2"));
    expect(state).toEqual(DEFAULT_STATE);
  });

  it("maps to the API's parameter names", () => {
    const params = toApiParams({ ...DEFAULT_STATE, q: " go ", days: "7" }, 20);
    expect(params.get("q")).toBe("go");
    expect(params.get("posted_within_days")).toBe("7");
    expect(params.get("offset")).toBe("20");
    expect(params.has("remote")).toBe(false);
  });
});
