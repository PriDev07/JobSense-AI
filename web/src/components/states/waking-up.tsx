"use client";

import { useEffect, useState } from "react";
import { isServerAwake } from "@/lib/api/client";
import { useDelayedFlag } from "@/lib/hooks/use-delayed-flag";

export const WAKING_AFTER_MS = 3000;

/**
 * Explains a long wait. The request itself is retried by the query client.
 *
 * Set `probe` where the work is slow by nature (LLM calls): the notice then only
 * shows if the server also fails to answer a health check.
 */
export function WakingUpNotice({ waiting, probe = false }: { waiting: boolean; probe?: boolean }) {
  const slow = useDelayedFlag(waiting, WAKING_AFTER_MS);
  const [awake, setAwake] = useState(false);

  useEffect(() => {
    if (!slow || !probe) return;
    let current = true;
    void isServerAwake().then((result) => current && setAwake(result));
    return () => {
      current = false;
      setAwake(false);
    };
  }, [slow, probe]);

  return (
    <div aria-live="polite">
      {slow && !awake && (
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
