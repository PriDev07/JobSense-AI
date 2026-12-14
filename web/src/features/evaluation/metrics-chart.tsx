import type { EvalResults } from "@/lib/api/schemas";

export const METRICS = [
  { key: "recall", label: "Recall@10", help: "Share of the relevant jobs found in the top 10." },
  { key: "ndcg", label: "nDCG@10", help: "Rewards putting highly relevant jobs near the top." },
  { key: "mrr", label: "MRR@10", help: "How early the first relevant job appears." },
] as const;

/** One panel per metric, all on the same 0 to 1 scale. Each bar is labeled, so no legend. */
export function MetricsChart({ modes }: { modes: EvalResults["modes"] }) {
  return (
    <div className="grid gap-6 md:grid-cols-3">
      {METRICS.map(({ key, label, help }) => (
        <figure key={key}>
          <figcaption>
            <span className="font-medium">{label}</span>
            <span className="text-muted-foreground block text-sm md:min-h-10">{help}</span>
          </figcaption>
          <ul className="mt-3 space-y-3">
            {modes.map((row) => (
              <li key={row.mode} title={`${row.mode}: ${label} ${row[key].toFixed(3)}`}>
                <div className="flex justify-between text-sm">
                  <span>{row.mode}</span>
                  <span className="tabular-nums">{row[key].toFixed(3)}</span>
                </div>
                <div aria-hidden className="bg-muted mt-1 h-2 rounded-r">
                  <div
                    className="bg-primary h-full rounded-r"
                    style={{ width: `${row[key] * 100}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </figure>
      ))}
    </div>
  );
}
