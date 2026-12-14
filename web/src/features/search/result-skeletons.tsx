import { Skeleton } from "@/components/ui/skeleton";

export function ResultSkeletons({ count = 4 }: { count?: number }) {
  return (
    <div role="status" aria-label="Loading results" className="space-y-3">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="bg-card space-y-3 rounded-xl border p-5">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-4 w-24" />
        </div>
      ))}
    </div>
  );
}
