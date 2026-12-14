import type { UseQueryResult } from "@tanstack/react-query";
import { cn } from "cn";
import Link from "next/link";
import { ErrorState } from "@/components/states/error-state";
import { MODE_INFO } from "@/features/search/mode-toggle";
import { ResultSkeletons } from "@/features/search/result-skeletons";
import type { Mode, SearchResponse } from "@/lib/api/schemas";

function presence(mode: Mode, modes: Mode[]): string {
  if (modes.length === 3) return "In all three";
  const others = modes.filter((m) => m !== mode).map((m) => MODE_INFO[m].label.toLowerCase());
  return others.length ? `Also in ${others.join(" and ")}` : "Only here";
}

export function ModeColumn({
  mode,
  query,
  found,
  waiting,
}: {
  mode: Mode;
  query: UseQueryResult<SearchResponse>;
  found: Map<number, Mode[]> | null;
  /** True until every column can be shown, so nothing shifts afterwards. */
  waiting: boolean;
}) {
  const { label, help } = MODE_INFO[mode];
  return (
    <section aria-labelledby={`column-${mode}`} className="min-w-0">
      <h2 id={`column-${mode}`} className="font-medium">
        {label}
      </h2>
      <p className="text-muted-foreground mb-3 text-sm lg:min-h-10">{help}</p>
      {query.isPending || (waiting && !query.isError) ? (
        <ResultSkeletons count={3} />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : query.data.results.length === 0 ? (
        <p className="text-muted-foreground rounded-xl border border-dashed p-4 text-sm">
          No matches in this mode.
        </p>
      ) : (
        <ol className="space-y-2">
          {query.data.results.map((job, index) => {
            const modes = found?.get(job.id);
            const unique = modes?.length === 1;
            return (
              <li key={job.id}>
                <Link
                  href={`/jobs/${job.id}`}
                  scroll={false}
                  className={cn(
                    "bg-card hover:border-input block min-h-11 rounded-lg border p-3 transition-colors",
                    unique && "border-primary/60 bg-primary/5",
                  )}
                >
                  <span className="text-muted-foreground text-xs tabular-nums">{index + 1}</span>
                  <span className="block text-sm font-medium break-words">{job.title}</span>
                  <span className="text-muted-foreground block text-xs break-words">
                    {job.company}
                    {job.location && ` · ${job.location}`}
                  </span>
                  {modes && (
                    <span
                      className={cn(
                        "mt-1 block text-xs",
                        unique ? "text-primary font-medium" : "text-muted-foreground",
                      )}
                    >
                      {presence(mode, modes)}
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
