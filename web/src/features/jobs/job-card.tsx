import Link from "next/link";
import { JobMeta } from "./job-meta";

type CardJob = React.ComponentProps<typeof JobMeta>["job"] & { id: number; title: string };

export function JobCard({
  job,
  aside,
  children,
  maxTags,
}: {
  job: CardJob;
  aside?: React.ReactNode;
  children?: React.ReactNode;
  maxTags?: number;
}) {
  return (
    <article className="bg-card hover:border-input rounded-xl border px-4 pt-2 pb-4 shadow-xs transition-colors sm:px-5 sm:pt-3 sm:pb-5">
      <div className="flex items-start justify-between gap-3">
        <h3 className="min-w-0 font-medium">
          <Link
            href={`/jobs/${job.id}`}
            scroll={false}
            className="hover:text-primary inline-flex min-h-11 items-center break-words transition-colors"
          >
            {job.title}
          </Link>
        </h3>
        {aside && <div className="shrink-0 pt-3">{aside}</div>}
      </div>
      <div>
        <JobMeta job={job} maxTags={maxTags} />
      </div>
      {children}
    </article>
  );
}
