import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { ArchitectureDiagram } from "@/features/about/architecture-diagram";
import { safeUrl } from "@/lib/format";

export const metadata: Metadata = {
  title: "About",
  description: "How JobSense ingests, searches and matches job postings.",
};

const REPO_URL = "https://github.com/PriDev07/JobSense-AI";

export default function AboutPage() {
  // `||`, not `??`: the Docker build passes an empty string when unset.
  const repo = safeUrl(process.env.NEXT_PUBLIC_REPO_URL || REPO_URL);
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">How it works</h1>
      <p className="text-muted-foreground mt-2 mb-8">
        JobSense keeps a changing index of real postings and searches it by words, by meaning or
        both. It is a portfolio project, not a job board.
      </p>
      <ArchitectureDiagram />
      <h2 className="mt-10 mb-2 font-medium">Limits worth knowing</h2>
      <ul className="text-muted-foreground list-disc space-y-1 pl-5 text-sm">
        <li>Search is tuned for English; some postings are in German.</li>
        <li>Seniority words in a query have little effect on search.</li>
        <li>Profile ranking weights were chosen by hand and have not been evaluated.</li>
        <li>There is no login, so do not put personal details into chat.</li>
      </ul>
      {repo && (
        <Button asChild variant="outline" className="mt-8">
          <a href={repo} target="_blank" rel="noopener noreferrer">
            Source code on GitHub
          </a>
        </Button>
      )}
    </div>
  );
}
