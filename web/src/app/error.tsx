"use client";

import { ErrorState } from "@/components/states/error-state";

export default function RouteError({ error, reset }: { error: Error; reset: () => void }) {
  return <ErrorState error={error} onRetry={reset} />;
}
