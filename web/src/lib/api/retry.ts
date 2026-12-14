import { ApiError } from "./errors";

// With the delays below this keeps trying for about a minute, long enough for a
// sleeping free-tier server to wake.
const MAX_RETRIES = 8;
// A sleeping or restarting server shows up as a failed connection or a gateway error.
const COLD_START_STATUSES = [502, 503, 504];

export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (failureCount >= MAX_RETRIES || !(error instanceof ApiError)) return false;
  if (error.kind === "network") return true;
  return error.kind === "http" && COLD_START_STATUSES.includes(error.status ?? 0);
}

export function retryDelay(attempt: number): number {
  return Math.min(1000 * 2 ** attempt, 10_000);
}
