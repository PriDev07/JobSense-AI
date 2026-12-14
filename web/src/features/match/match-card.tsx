import { Badge } from "@/components/ui/badge";
import { JobCard } from "@/features/jobs/job-card";
import type { Match } from "@/lib/api/schemas";

export function MatchCard({ match }: { match: Match }) {
  const { breakdown } = match;
  return (
    <JobCard
      job={match}
      aside={
        match.fit !== null ? (
          <span className="text-muted-foreground text-xs" title="The language model's own rating">
            Model fit {match.fit}/10
          </span>
        ) : (
          <span className="text-muted-foreground text-xs tabular-nums">
            Score {match.score.toFixed(2)}
          </span>
        )
      }
    >
      {match.why && <p className="mt-3 text-sm">{match.why}</p>}
      {breakdown.matched_skills.length > 0 && (
        <ul aria-label="Matched skills" className="mt-3 flex flex-wrap gap-1.5">
          {breakdown.matched_skills.map((skill) => (
            <li key={skill}>
              <Badge variant="outline">✓ {skill}</Badge>
            </li>
          ))}
        </ul>
      )}
      <p className="text-muted-foreground mt-3 text-xs">
        {[
          `Similarity ${breakdown.cosine_similarity.toFixed(3)}`,
          `${Math.round(breakdown.skill_overlap * 100)}% of your skills named`,
          breakdown.location_match && "in a wanted location",
          breakdown.seniority_mismatch && "seniority looks wrong for you",
        ]
          .filter(Boolean)
          .join(" · ")}
      </p>
    </JobCard>
  );
}
