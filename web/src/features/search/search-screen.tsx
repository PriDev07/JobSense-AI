"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { Search, SearchX } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { EmptyState } from "@/components/states/empty-state";
import { ErrorState } from "@/components/states/error-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { JobCard } from "@/features/jobs/job-card";
import { searchJobs, type TimedSearch } from "@/lib/api/client";
import { usePageParams } from "@/lib/hooks/use-page-params";
import { FilterBar } from "./filter-bar";
import { MODE_INFO, ModeToggle } from "./mode-toggle";
import { ResultSkeletons } from "./result-skeletons";
import { headlineScore, ScoreBreakdown } from "./score-breakdown";
import { parseSearchState, toApiParams, toPageQuery, type SearchState } from "./url-state";

const DEBOUNCE_MS = 400;
// The API accepts offsets up to 200.
const MAX_OFFSET = 200;
const EXAMPLES = [
  "backend internship python remote",
  "ml engineer llm startup",
  "react frontend junior",
];

/** The first page as rendered on the server, and the search it answers. */
export type InitialSearch = { state: SearchState; page: TimedSearch };

export function SearchScreen({ initial }: { initial?: InitialSearch }) {
  const state = parseSearchState(usePageParams("/"));
  const inputRef = useRef<HTMLInputElement>(null);

  // Text fields are local while typing; the URL follows after a pause.
  const [query, setQuery] = useState(state.q);
  const [location, setLocation] = useState(state.location);
  const [seen, setSeen] = useState({ q: state.q, location: state.location });
  if (seen.q !== state.q || seen.location !== state.location) {
    // Back/forward or an example changed the URL: follow it.
    setSeen({ q: state.q, location: state.location });
    if (state.q !== query.trim()) setQuery(state.q);
    if (state.location !== location.trim()) setLocation(state.location);
  }

  // The History API, not the router: a router navigation would render this page on the
  // server again for every change, while the results are fetched here anyway.
  const update = useCallback((patch: Partial<SearchState>) => {
    const current = parseSearchState(new URLSearchParams(window.location.search));
    window.history.replaceState(null, "", `/${toPageQuery({ ...current, ...patch })}`);
  }, []);

  useEffect(() => {
    if (query.trim() === state.q && location.trim() === state.location) return;
    const timer = setTimeout(
      () => update({ q: query.trim(), location: location.trim() }),
      DEBOUNCE_MS,
    );
    return () => clearTimeout(timer);
  }, [query, location, state.q, state.location, update]);

  useEffect(() => {
    const focusOnSlash = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (event.key !== "/" || target.closest("input, textarea, [contenteditable=true]")) return;
      event.preventDefault();
      inputRef.current?.focus();
    };
    window.addEventListener("keydown", focusOnSlash);
    return () => window.removeEventListener("keydown", focusOnSlash);
  }, []);

  const results = useInfiniteQuery({
    queryKey: ["search", state],
    enabled: state.q.length > 0,
    initialPageParam: 0,
    initialData:
      initial && toPageQuery(initial.state) === toPageQuery(state)
        ? { pages: [initial.page], pageParams: [0] }
        : undefined,
    queryFn: async ({ pageParam, signal }) => {
      const started = performance.now();
      const data = await searchJobs(toApiParams(state, pageParam), signal);
      return { ...data, latencyMs: Math.round(performance.now() - started) };
    },
    getNextPageParam: (last) => {
      const next = last.offset + last.count;
      return last.has_more && next <= MAX_OFFSET ? next : undefined;
    },
  });

  const jobs = results.data?.pages.flatMap((page) => page.results) ?? [];
  const latency = results.data?.pages.at(-1)?.latencyMs;

  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Find your next role</h1>
      <p className="text-muted-foreground mt-2">
        Real postings, searched by keyword, by meaning, or both.
      </p>

      <form
        role="search"
        className="mt-6 space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          update({ q: query.trim(), location: location.trim() });
        }}
      >
        <div className="relative">
          <Search
            aria-hidden
            className="text-muted-foreground absolute top-1/2 left-4 size-5 -translate-y-1/2"
          />
          <Input
            ref={inputRef}
            type="search"
            aria-label="Search jobs"
            aria-keyshortcuts="/"
            placeholder="Role, skills, anything…"
            maxLength={300}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="h-14 rounded-xl pr-12 pl-12 text-base md:text-base"
          />
          <kbd
            aria-hidden
            className="text-muted-foreground absolute top-1/2 right-4 hidden -translate-y-1/2 rounded border px-1.5 text-xs sm:block"
          >
            /
          </kbd>
        </div>
        <ModeToggle value={state.mode} onChange={(mode) => update({ mode })} />
        <FilterBar
          state={state}
          location={location}
          onLocationChange={setLocation}
          onChange={update}
        />
      </form>

      <div className="mt-8">
        <p aria-live="polite" className="text-muted-foreground mb-3 text-sm empty:hidden">
          {results.data &&
            jobs.length > 0 &&
            `Showing top ${jobs.length} by ${MODE_INFO[state.mode].label.toLowerCase()} search${
              state.sort === "newest" ? ", newest of the best matches first" : ""
            } · ${latency} ms`}
        </p>
        <WakingUpNotice waiting={results.isFetching && !results.data} />

        {!state.q ? (
          <EmptyState icon={Search} title="Search the index">
            <p>Try one of these:</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {EXAMPLES.map((example) => (
                <Button key={example} variant="outline" onClick={() => update({ q: example })}>
                  {example}
                </Button>
              ))}
            </div>
          </EmptyState>
        ) : results.isPending ? (
          <ResultSkeletons />
        ) : results.isError && jobs.length === 0 ? (
          <ErrorState error={results.error} onRetry={() => results.refetch()} />
        ) : jobs.length === 0 ? (
          <EmptyState icon={SearchX} title="No jobs match">
            <p>Remove a filter, shorten the query, or try semantic search.</p>
          </EmptyState>
        ) : (
          <>
            <h2 className="sr-only">Results</h2>
            <ul className="space-y-3">
              {jobs.map((job) => (
                <li key={job.id}>
                  <JobCard
                    job={job}
                    aside={
                      <span className="text-muted-foreground shrink-0 text-xs tabular-nums">
                        {headlineScore(state.mode, job.scores)}
                      </span>
                    }
                  >
                    <ScoreBreakdown mode={state.mode} scores={job.scores} />
                  </JobCard>
                </li>
              ))}
            </ul>
            {results.isFetchNextPageError && (
              <div className="mt-4">
                <ErrorState error={results.error} onRetry={() => results.fetchNextPage()} />
              </div>
            )}
            {results.hasNextPage && (
              <Button
                variant="outline"
                className="mt-4 w-full"
                disabled={results.isFetchingNextPage}
                onClick={() => results.fetchNextPage()}
              >
                {results.isFetchingNextPage ? "Loading…" : "Load more"}
              </Button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
