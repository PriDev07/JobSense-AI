import type { Mode } from "@/lib/api/schemas";

export const TOP = 10;

export function compareParams(q: string, mode: Mode): URLSearchParams {
  return new URLSearchParams({ q, mode, limit: String(TOP) });
}
