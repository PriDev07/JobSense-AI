"use client";

import { useQuery } from "@tanstack/react-query";
import { Columns3 } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/states/empty-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { searchJobs } from "@/lib/api/client";
import { MODES, type Mode, type SearchResponse } from "@/lib/api/schemas";
import { usePageParams } from "@/lib/hooks/use-page-params";
import { ModeColumn } from "./mode-column";
import { membership, summarize } from "./overlap";
import { compareParams, TOP } from "./params";

const EXAMPLES = ["backend internship python remote", "database internals postgres engineer"];

/** All three rankings as rendered on the server, and the query they answer. */
export type InitialCompare = { q: string; results: Record<Mode, SearchResponse> };

function useModeSearch(q: string, mode: Mode, initial?: InitialCompare) {
  return useQuery({
    queryKey: ["compare", q, mode],
    enabled: q.length > 0,
    initialData: initial?.q === q ? initial.results[mode] : undefined,
    queryFn: ({ signal }) => searchJobs(compareParams(q, mode), signal),
  });
}

export function CompareScreen({ initial }: { initial?: InitialCompare }) {
  const q = (usePageParams("/compare").get("q") ?? "").trim().slice(0, 300);
  const [draft, setDraft] = useState(q);
  const [seen, setSeen] = useState(q);
  if (seen !== q) {
    setSeen(q);
    setDraft(q);
  }

  const queries = {
    keyword: useModeSearch(q, "keyword", initial),
    semantic: useModeSearch(q, "semantic", initial),
    hybrid: useModeSearch(q, "hybrid", initial),
  };
  const { keyword, semantic, hybrid } = queries;
  const results =
    keyword.data && semantic.data && hybrid.data
      ? {
          keyword: keyword.data.results,
          semantic: semantic.data.results,
          hybrid: hybrid.data.results,
        }
      : null;
  const failed = Object.values(queries).some((query) => query.isError);
  const summary = results && summarize(results);
  const found = results && membership(results);

  // See SearchScreen: the History API avoids a second render on the server.
  const run = (value: string) =>
    window.history.replaceState(
      null,
      "",
      value ? `/compare?q=${encodeURIComponent(value)}` : "/compare",
    );

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Compare search modes</h1>
      <p className="text-muted-foreground mt-2 max-w-2xl">
        One query, three rankings, top {TOP} of each. Highlighted jobs appear in only one list.
      </p>
      <form
        role="search"
        className="mt-6 flex max-w-2xl gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          run(draft.trim());
        }}
      >
        <Input
          type="search"
          aria-label="Query to compare"
          placeholder="Role, skills, anything…"
          maxLength={300}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
        />
        <Button type="submit">Compare</Button>
      </form>

      <div className="mt-8">
        <WakingUpNotice
          waiting={q.length > 0 && !results && Object.values(queries).some((r) => r.isFetching)}
        />
        {!q ? (
          <EmptyState icon={Columns3} title="Enter a query to compare">
            <div className="mt-2 flex flex-wrap justify-center gap-2">
              {EXAMPLES.map((example) => (
                <Button key={example} variant="outline" onClick={() => run(example)}>
                  {example}
                </Button>
              ))}
            </div>
          </EmptyState>
        ) : (
          <>
            <div aria-live="polite" className="mb-6 min-h-44 sm:min-h-24">
              {!summary && !failed && <Skeleton className="h-44 w-full sm:h-24" />}
              {summary && (
                <div className="bg-muted rounded-xl p-4 text-sm">
                  <p className="font-medium">
                    {summary.distinct} different jobs across the three lists: {summary.allThree} in
                    all three, {summary.two} in two, {summary.one} in only one.
                  </p>
                  <p className="text-muted-foreground mt-1">
                    Hybrid picked up {summary.hybridFromKeywordOnly} that semantic search missed and{" "}
                    {summary.hybridFromSemanticOnly} that keyword search missed. Overlap shows how
                    the modes differ, not which one is better.
                  </p>
                </div>
              )}
            </div>
            <div className="grid gap-8 lg:grid-cols-3 lg:gap-4">
              {MODES.map((mode) => (
                <ModeColumn
                  key={mode}
                  mode={mode}
                  query={queries[mode]}
                  found={found}
                  waiting={!results && !failed}
                />
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
