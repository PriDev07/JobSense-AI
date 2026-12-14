import { describe, expect, it } from "vitest";
import { result } from "@/test/fixtures";
import { summarize } from "./overlap";

const jobs = (...ids: number[]) => ids.map((id) => ({ ...result, id }));

describe("summarize", () => {
  it("counts overlap and what hybrid took from each side", () => {
    const summary = summarize({
      keyword: jobs(1, 2, 3),
      semantic: jobs(1, 4, 5),
      hybrid: jobs(1, 2, 4),
    });

    expect(summary).toEqual({
      distinct: 5,
      allThree: 1,
      two: 2,
      one: 2,
      hybridFromKeywordOnly: 1,
      hybridFromSemanticOnly: 1,
    });
  });
});
