import type { Metadata } from "next";
import { Suspense } from "react";
import { CompareScreen } from "@/features/compare/compare-screen";
import { ResultSkeletons } from "@/features/search/result-skeletons";

export const metadata: Metadata = {
  title: "Compare modes",
  description: "See how keyword, semantic and hybrid search differ on the same query.",
};

export default function ComparePage() {
  return (
    <Suspense fallback={<ResultSkeletons />}>
      <CompareScreen />
    </Suspense>
  );
}
