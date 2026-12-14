/** The only module that talks to the backend. */
import type { z } from "zod";
import { ApiError } from "./errors";
import {
  chatEventSchema,
  chatHistorySchema,
  evalResultsSchema,
  jobDetailSchema,
  matchResponseSchema,
  preferencesResponseSchema,
  searchResponseSchema,
  similarResponseSchema,
  type ChatEvent,
  type Profile,
} from "./schemas";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  "",
);

async function send(path: string, init?: RequestInit, base = API_URL): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, init);
  } catch (error) {
    // Aborted requests must stay recognisable so they are not shown as failures.
    if (error instanceof Error && error.name === "AbortError") throw error;
    throw new ApiError("network", "The server could not be reached.");
  }
  if (response.ok) return response;
  const body: unknown = await response.json().catch(() => null);
  const detail = (body as { detail?: unknown } | null)?.detail;
  const message =
    typeof detail === "string" ? detail : `The server answered with status ${response.status}.`;
  if (response.status === 429) {
    const retryAfter = Number(response.headers.get("Retry-After"));
    throw new ApiError("rate_limit", message, 429, retryAfter || undefined);
  }
  throw new ApiError("http", message, response.status);
}

function parse<T>(schema: z.ZodType<T>, body: unknown): T {
  const parsed = schema.safeParse(body);
  if (parsed.success) return parsed.data;
  throw new ApiError("invalid_response", "The server sent an unexpected response.");
}

async function request<T>(schema: z.ZodType<T>, path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);
  return parse(schema, await response.json().catch(() => null));
}

const json = (body: unknown, signal?: AbortSignal): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
  signal,
});

/** True if the server answers quickly, i.e. it is awake and merely busy. */
export async function isServerAwake(): Promise<boolean> {
  try {
    await send("/health", { signal: AbortSignal.timeout(2500) });
    return true;
  } catch {
    return false;
  }
}

export function searchJobs(params: URLSearchParams, signal?: AbortSignal) {
  return request(searchResponseSchema, `/search?${params}`, { signal });
}

export function getEvalResults(signal?: AbortSignal) {
  return request(evalResultsSchema, "/eval/results", { signal });
}

export function getJob(id: number, signal?: AbortSignal) {
  return request(jobDetailSchema, `/jobs/${id}`, { signal });
}

/**
 * For server rendering. Gives up quickly and returns undefined, so that a sleeping
 * API never holds up the page: the browser then fetches and explains the wait.
 */
async function requestOnServer<T>(schema: z.ZodType<T>, path: string): Promise<T | undefined> {
  // Inside Docker the server reaches the API by service name, not by the public URL.
  const base = process.env.API_INTERNAL_URL ?? API_URL;
  try {
    const init = { signal: AbortSignal.timeout(1500), cache: "no-store" as const };
    const response = await send(path, init, base);
    return parse(schema, await response.json());
  } catch {
    return undefined;
  }
}

export function getJobOnServer(id: number) {
  return requestOnServer(jobDetailSchema, `/jobs/${id}`);
}

/** A search and how long it took, or undefined if the API was not quick enough. */
export async function searchOnServer(params: URLSearchParams) {
  const started = performance.now();
  const data = await requestOnServer(searchResponseSchema, `/search?${params}`);
  return data && { ...data, latencyMs: Math.round(performance.now() - started) };
}

export type TimedSearch = NonNullable<Awaited<ReturnType<typeof searchOnServer>>>;

export function getSimilarJobs(id: number, signal?: AbortSignal) {
  return request(similarResponseSchema, `/jobs/${id}/similar`, { signal });
}

export type MatchInput = { rerank: boolean; limit: number } & (
  { text: string } | { profile: Profile }
);

export function matchProfile(input: MatchInput, signal?: AbortSignal) {
  return request(matchResponseSchema, "/match", json(input, signal));
}

export function getChatHistory(sessionId: string, signal?: AbortSignal) {
  return request(chatHistorySchema, `/chat/${sessionId}`, { signal });
}

export function deletePreference(sessionId: string, key: string) {
  return request(preferencesResponseSchema, `/chat/${sessionId}/preferences/${key}`, {
    method: "DELETE",
  });
}

/** Server-sent events from POST /chat/stream (EventSource cannot POST). */
export async function* streamChat(
  sessionId: string,
  message: string,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await send("/chat/stream", json({ session_id: sessionId, message }, signal));
  if (!response.body) throw new ApiError("invalid_response", "The server sent an empty reply.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      buffer += value;
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        if (!frame.startsWith("data: ")) continue;
        yield parse(chatEventSchema, JSON.parse(frame.slice("data: ".length)));
      }
    }
  } finally {
    reader.releaseLock();
  }
}
