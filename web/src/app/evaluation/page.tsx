import type { Metadata } from "next";
import { EvaluationScreen } from "@/features/evaluation/evaluation-screen";

export const metadata: Metadata = {
  title: "Evaluation",
  description: "How keyword, semantic and hybrid search score against relevance labels.",
};

export default function EvaluationPage() {
  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Evaluation</h1>
      <p className="text-muted-foreground mt-2 mb-8">
        For each query, the top 10 of every mode are pooled, shuffled and judged by a person as 0
        (irrelevant), 1 (partly) or 2 (highly relevant), without seeing which mode found them. No
        model assigns labels. Recall is measured against that pool, not the whole index.
      </p>
      <EvaluationScreen />
    </div>
  );
}
