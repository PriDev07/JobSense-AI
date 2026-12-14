"use client";

import { useQuery } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { EmptyState } from "@/components/states/empty-state";
import { ErrorState } from "@/components/states/error-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Skeleton } from "@/components/ui/skeleton";
import { getEvalResults } from "@/lib/api/client";
import type { EvalResults } from "@/lib/api/schemas";
import { METRICS, MetricsChart } from "./metrics-chart";

function Table({
  label,
  head,
  rows,
}: {
  label: string;
  head: string[];
  rows: React.ReactNode[][];
}) {
  return (
    <div
      className="overflow-x-auto rounded-xl border"
      tabIndex={0}
      role="region"
      aria-label={label}
    >
      <table className="w-full text-sm">
        <thead className="bg-muted">
          <tr>
            {head.map((cell) => (
              <th key={cell} scope="col" className="px-4 py-3 text-left font-medium">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-t">
              {row.map((cell, column) => (
                <td key={column} className="px-4 py-3 tabular-nums">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Results({ data }: { data: EvalResults }) {
  const modes = data.modes.map((row) => row.mode);
  const unjudged = data.modes.some((row) => row.unjudged > 0);
  return (
    <div className="space-y-10">
      <p className="text-muted-foreground text-sm">
        Mean over {data.queries_evaluated} of {data.queries_total} hand-labeled queries on{" "}
        {data.active_jobs.toLocaleString("en")} jobs, with {data.embedding_model} embeddings.
        {data.reranker && ` Reranker: ${data.reranker}.`}
      </p>
      {(!data.matches_labeled_set || unjudged) && (
        <p role="status" className="bg-muted rounded-lg p-3 text-sm">
          {!data.matches_labeled_set && "The job set differs from the one that was labeled. "}
          {unjudged && "Some results were never judged, so the affected modes are understated."}
        </p>
      )}
      <MetricsChart modes={data.modes} />
      <Table
        label="Metrics by mode"
        head={["Mode", ...METRICS.map((m) => m.label), "Unjudged in top 10"]}
        rows={data.modes.map((row) => [
          row.mode,
          ...METRICS.map((m) => row[m.key].toFixed(3)),
          row.unjudged,
        ])}
      />
      <section aria-labelledby="per-query">
        <h2 id="per-query" className="mb-3 font-medium">
          nDCG@10 per query, worst hybrid first
        </h2>
        <Table
          label="nDCG per query"
          head={["Query", "Relevant", ...modes]}
          rows={[...data.per_query]
            .sort((a, b) => (a.ndcg.hybrid ?? 0) - (b.ndcg.hybrid ?? 0))
            .map((row) => [
              row.query,
              row.relevant,
              ...modes.map((mode) => row.ndcg[mode]?.toFixed(3) ?? "–"),
            ])}
        />
      </section>
    </div>
  );
}

export function EvaluationScreen() {
  const results = useQuery({
    queryKey: ["eval"],
    queryFn: ({ signal }) => getEvalResults(signal),
  });

  if (results.isError) {
    return <ErrorState error={results.error} onRetry={() => results.refetch()} />;
  }
  if (!results.data) {
    return (
      <div role="status" aria-label="Loading results" className="space-y-3">
        <WakingUpNotice waiting={results.isFetching} />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }
  if (!results.data.available) {
    return (
      <EmptyState icon={FlaskConical} title="Not evaluated yet">
        <p>
          The relevance labels are not complete, so there are no results to show. Nothing here is
          estimated or filled in.
        </p>
      </EmptyState>
    );
  }
  return <Results data={results.data} />;
}
