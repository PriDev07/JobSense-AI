"use client";

import { useDelayedFlag } from "@/lib/hooks/use-delayed-flag";

export const WAKING_AFTER_MS = 3000;

/** Explains a long wait. The request itself is retried by the query client. */
export function WakingUpNotice({ waiting }: { waiting: boolean }) {
  const slow = useDelayedFlag(waiting, WAKING_AFTER_MS);
  return (
    <div aria-live="polite">
      {slow && (
        <div className="bg-muted mb-4 rounded-lg p-4 text-sm">
          <p>The server is waking up, this can take up to a minute.</p>
          <div
            role="progressbar"
            aria-label="Waiting for the server"
            className="bg-border mt-3 h-1 overflow-hidden rounded-full"
          >
            <div className="bg-primary h-full animate-[fill_60s_linear_forwards]" />
          </div>
        </div>
      )}
    </div>
  );
}
