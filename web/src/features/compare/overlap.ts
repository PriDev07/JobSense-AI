import { MODES, type Mode, type Result } from "@/lib/api/schemas";

export type ResultsByMode = Record<Mode, Result[]>;

/** Which modes returned each job. */
export function membership(results: ResultsByMode): Map<number, Mode[]> {
  const found = new Map<number, Mode[]>();
  for (const mode of MODES) {
    for (const job of results[mode]) found.set(job.id, [...(found.get(job.id) ?? []), mode]);
  }
  return found;
}

export function summarize(results: ResultsByMode) {
  const found = membership(results);
  const inModes = (count: number) => [...found.values()].filter((m) => m.length === count).length;
  const hybrid = new Set(results.hybrid.map((job) => job.id));
  return {
    distinct: found.size,
    allThree: inModes(3),
    two: inModes(2),
    one: inModes(1),
    hybridFromKeywordOnly: results.keyword.filter(
      (job) => hybrid.has(job.id) && !found.get(job.id)?.includes("semantic"),
    ).length,
    hybridFromSemanticOnly: results.semantic.filter(
      (job) => hybrid.has(job.id) && !found.get(job.id)?.includes("keyword"),
    ).length,
  };
}
