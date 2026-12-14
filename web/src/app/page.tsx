import { Suspense } from "react";
import { ResultSkeletons } from "@/features/search/result-skeletons";
import { SearchScreen } from "@/features/search/search-screen";

export default function SearchPage() {
  return (
    <Suspense fallback={<ResultSkeletons />}>
      <SearchScreen />
    </Suspense>
  );
}
