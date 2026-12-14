"use client";

import { ChevronDown } from "lucide-react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type { Mode, Scores } from "@/lib/api/schemas";

/** The three modes score on different scales, so no percentages: rank and raw score. */
export function headlineScore(mode: Mode, scores: Scores): string | null {
  if (mode === "hybrid" && scores.rrf !== null) return `RRF ${scores.rrf.toFixed(4)}`;
  if (mode === "semantic" && scores.semantic)
    return `Similarity ${scores.semantic.cosine_similarity.toFixed(3)}`;
  if (mode === "keyword" && scores.keyword)
    return `Text rank ${scores.keyword.ts_rank_cd.toFixed(3)}`;
  return null;
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
      <dt className="text-muted-foreground sm:w-24 sm:shrink-0">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export function ScoreBreakdown({ mode, scores }: { mode: Mode; scores: Scores }) {
  const { keyword, semantic, rrf } = scores;
  return (
    <Collapsible className="mt-2">
      <CollapsibleTrigger className="text-muted-foreground hover:text-foreground group -mb-2 flex min-h-11 items-center gap-1 text-sm transition-colors">
        Why this matched
        <ChevronDown
          aria-hidden
          className="size-4 transition-transform group-data-[state=open]:rotate-180"
        />
      </CollapsibleTrigger>
      <CollapsibleContent>
        <dl className="bg-muted mt-2 space-y-2 rounded-lg p-3 text-sm">
          {mode !== "semantic" && (
            <Row label="Keyword">
              {keyword
                ? `Rank ${keyword.rank}, ts_rank_cd ${keyword.ts_rank_cd.toFixed(3)}, ${
                    keyword.matched_all_terms
                      ? "contains every query word"
                      : "contains some query words"
                  }`
                : "Not in the keyword results"}
            </Row>
          )}
          {mode !== "keyword" && (
            <Row label="Semantic">
              {semantic
                ? `Rank ${semantic.rank}, cosine similarity ${semantic.cosine_similarity.toFixed(3)}`
                : "Not in the semantic results"}
            </Row>
          )}
          {rrf !== null && (
            <Row label="Combined">
              {`${rrf.toFixed(4)}, the sum of 1 / (60 + rank) over the lists above`}
            </Row>
          )}
        </dl>
      </CollapsibleContent>
    </Collapsible>
  );
}
