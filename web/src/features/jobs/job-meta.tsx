import { Badge } from "@/components/ui/badge";
import { postedAgo } from "@/lib/format";

type Meta = {
  company: string;
  location: string;
  remote: boolean;
  salary?: string | null;
  posted_at?: string | null;
  source: string;
  tags: string[];
};

export function JobMeta({ job, maxTags = 4 }: { job: Meta; maxTags?: number }) {
  const posted = postedAgo(job.posted_at ?? null);
  // Some feeds also tag "Remote", which the badge already says.
  const tags = job.tags.filter((tag) => !job.remote || tag.toLowerCase() !== "remote");
  const facts = [job.company, job.location, job.salary, posted, `via ${job.source}`];
  return (
    <>
      <p className="text-muted-foreground text-sm break-words">
        {facts.filter(Boolean).join(" · ")}
      </p>
      {(job.remote || tags.length > 0) && (
        <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Tags">
          {job.remote && (
            <li>
              <Badge>Remote</Badge>
            </li>
          )}
          {tags.slice(0, maxTags).map((tag) => (
            <li key={tag}>
              <Badge variant="secondary">{tag}</Badge>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
