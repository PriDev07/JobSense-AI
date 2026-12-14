"use client";

import { useMutation } from "@tanstack/react-query";
import { FileText, SearchX } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/states/empty-state";
import { ErrorState } from "@/components/states/error-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { ResultSkeletons } from "@/features/search/result-skeletons";
import { matchProfile, type MatchInput } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { retryDelay } from "@/lib/api/retry";
import type { Profile } from "@/lib/api/schemas";
import { MatchCard } from "./match-card";
import { ProfileEditor } from "./profile-editor";

const MIN_CHARS = 20;
const LIMIT = 10;

export function MatchScreen() {
  const [text, setText] = useState("");
  const [rerank, setRerank] = useState(true);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [changed, setChanged] = useState(false);

  const match = useMutation({
    mutationFn: (input: MatchInput) => matchProfile(input),
    // Only connection failures: retrying anything else would spend model quota again.
    retry: (count, error) => count < 8 && error instanceof ApiError && error.kind === "network",
    retryDelay,
    onSuccess: (data) => {
      setProfile(data.profile);
      setChanged(false);
    },
  });
  const data = match.data;
  const tooShort = text.trim().length < MIN_CHARS;

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Match my profile</h1>
      <p className="text-muted-foreground mt-2 max-w-2xl">
        Paste a resume or describe what you want. The text is sent to Google&apos;s Gemini, whose
        free tier may use it to improve its products, so leave out contact details.
      </p>

      <form
        className="mt-6 max-w-3xl"
        onSubmit={(event) => {
          event.preventDefault();
          if (!tooShort) match.mutate({ text: text.trim(), rerank, limit: LIMIT });
        }}
      >
        <Textarea
          aria-label="Resume or profile text"
          aria-describedby="match-hint"
          rows={7}
          maxLength={20000}
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Your skills, experience, the roles you want, where you want to work"
          className="text-base"
        />
        <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2">
          <Button type="submit" disabled={tooShort || match.isPending}>
            {match.isPending ? "Matching…" : "Find matches"}
          </Button>
          <div className="flex min-h-11 items-center gap-2">
            <Switch id="rerank" checked={rerank} onCheckedChange={setRerank} />
            <Label htmlFor="rerank" className="min-h-11">
              Rerank with the model and explain
            </Label>
          </div>
          <p id="match-hint" className="text-muted-foreground text-sm">
            At least {MIN_CHARS} characters.
          </p>
        </div>
      </form>

      <div className="mt-8">
        <WakingUpNotice waiting={match.isPending} probe />
        {match.isError && (
          <div className="mb-6">
            <ErrorState
              error={match.error}
              onRetry={() => match.variables && match.mutate(match.variables)}
            />
          </div>
        )}
        {!data && match.isPending && <ResultSkeletons />}
        {!data && match.isIdle && (
          <EmptyState icon={FileText} title="Your matches will appear here">
            <p>You can correct the extracted profile and rank again.</p>
          </EmptyState>
        )}
        {data && profile && (
          <div className="grid items-start gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
            <ProfileEditor
              profile={profile}
              changed={changed}
              busy={match.isPending}
              onChange={(next) => {
                setProfile(next);
                setChanged(true);
              }}
              onApply={() => match.mutate({ profile, rerank, limit: LIMIT })}
            />
            <section aria-label="Matching jobs" aria-busy={match.isPending}>
              <h2 className="sr-only">Matching jobs</h2>
              <p aria-live="polite" className="text-muted-foreground mb-3 text-sm">
                {match.isPending
                  ? "Ranking again…"
                  : `${data.results.length} matches${data.reranked ? ", reranked by the model" : ""}`}
              </p>
              {data.rerank_error && (
                <p role="status" className="bg-muted mb-3 rounded-lg p-3 text-sm">
                  The rerank failed, so this is the unreranked order.
                </p>
              )}
              {data.results.length === 0 ? (
                <EmptyState icon={SearchX} title="No matching jobs">
                  <p>Loosen the remote preference or add more skills, then update.</p>
                </EmptyState>
              ) : (
                <ul className="space-y-3">
                  {data.results.map((job) => (
                    <li key={job.id}>
                      <MatchCard match={job} />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
