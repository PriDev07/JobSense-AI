"use client";

import { useQuery } from "@tanstack/react-query";
import { ErrorState } from "@/components/states/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { getSimilarJobs } from "@/lib/api/client";
import { JobCard } from "./job-card";

export function SimilarJobs({ id }: { id: number }) {
  const similar = useQuery({
    queryKey: ["similar", id],
    queryFn: ({ signal }) => getSimilarJobs(id, signal),
  });

  return (
    <section aria-labelledby="similar-title" className="mt-10 border-t pt-6">
      <h2 id="similar-title" className="mb-3 font-medium">
        Similar jobs
      </h2>
      {similar.isPending ? (
        <Skeleton className="h-24 w-full" />
      ) : similar.isError ? (
        <ErrorState error={similar.error} onRetry={() => similar.refetch()} />
      ) : similar.data.results.length === 0 ? (
        <p className="text-muted-foreground text-sm">No similar open jobs.</p>
      ) : (
        <ul className="space-y-3">
          {similar.data.results.map((job) => (
            <li key={job.id}>
              <JobCard job={job} maxTags={2} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
