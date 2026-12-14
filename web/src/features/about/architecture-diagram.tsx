import { ArrowDown } from "lucide-react";

const STAGES = [
  {
    title: "Ingestion",
    nodes: ["Remotive, Arbeitnow, Greenhouse", "Upsert by source id, detect changes, deactivate"],
  },
  {
    title: "Embeddings",
    nodes: ["bge-small, run locally", "Only new or changed jobs are embedded"],
  },
  { title: "Storage", nodes: ["Postgres 16", "Full-text index (GIN) and vector index (HNSW)"] },
  {
    title: "Hybrid retrieval",
    nodes: ["Keyword ranking and semantic ranking", "Merged by reciprocal rank fusion (k = 60)"],
  },
  {
    title: "Agent and matching",
    nodes: ["Gemini with three tools and saved preferences", "Profile extraction and reranking"],
  },
];

export function ArchitectureDiagram() {
  return (
    <ol aria-label="Architecture, from data to answers">
      {STAGES.map((stage, index) => (
        <li key={stage.title}>
          {index > 0 && <ArrowDown aria-hidden className="text-muted-foreground mx-auto my-2" />}
          <div className="bg-card rounded-xl border p-4">
            <h3 className="mb-2 text-sm font-medium">{stage.title}</h3>
            <ul className="grid gap-2 sm:grid-cols-2">
              {stage.nodes.map((node) => (
                <li key={node} className="bg-muted rounded-lg px-3 py-2 text-sm">
                  {node}
                </li>
              ))}
            </ul>
          </div>
        </li>
      ))}
    </ol>
  );
}
