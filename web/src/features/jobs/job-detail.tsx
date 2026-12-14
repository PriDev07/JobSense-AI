"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink, FileQuestion } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { EmptyState } from "@/components/states/empty-state";
import { ErrorState } from "@/components/states/error-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getJob } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { JobDetail as Job } from "@/lib/api/schemas";
import { safeUrl } from "@/lib/format";
import { JobMeta } from "./job-meta";
import { SimilarJobs } from "./similar-jobs";

export function JobDetail({
  id,
  Heading = "h1",
  initialData,
}: {
  id: number;
  Heading?: React.ElementType;
  initialData?: Job;
}) {
  const job = useQuery({
    queryKey: ["job", id],
    queryFn: ({ signal }) => getJob(id, signal),
    enabled: Number.isSafeInteger(id),
    initialData,
  });
  const title = job.data?.title;

  useEffect(() => {
    if (title) document.title = `${title} · JobSense`;
  }, [title]);

  const missing =
    !Number.isSafeInteger(id) || (job.error instanceof ApiError && job.error.status === 404);
  if (missing) {
    return (
      <EmptyState icon={FileQuestion} title="Job not found">
        <Button asChild variant="outline" className="mt-2">
          <Link href="/">Back to search</Link>
        </Button>
      </EmptyState>
    );
  }
  if (job.isError) return <ErrorState error={job.error} onRetry={() => job.refetch()} />;
  if (!job.data) {
    return (
      <div role="status" aria-label="Loading job" className="space-y-3">
        <WakingUpNotice waiting={job.isFetching} />
        <Skeleton className="h-8 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const url = safeUrl(job.data.url);
  return (
    <article>
      <Heading className="text-2xl font-semibold tracking-tight break-words">
        {job.data.title}
      </Heading>
      <div className="mt-2">
        <JobMeta job={job.data} maxTags={8} />
      </div>
      {!job.data.is_active && (
        <p role="status" className="bg-muted mt-4 rounded-lg p-3 text-sm">
          This posting has left its feed and is probably closed.
        </p>
      )}
      {url && (
        <Button asChild className="mt-5">
          <a href={url} target="_blank" rel="noopener noreferrer">
            View original posting <ExternalLink aria-hidden />
            <span className="sr-only">(opens in a new tab)</span>
          </a>
        </Button>
      )}
      {/* Stored as plain text, so there is no HTML to sanitize. */}
      <p className="mt-6 text-[15px] leading-7 break-words whitespace-pre-line">
        {job.data.description}
      </p>
      <SimilarJobs id={id} />
    </article>
  );
}
