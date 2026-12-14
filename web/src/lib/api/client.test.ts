import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, searchResponse } from "@/test/fixtures";
import { searchJobs, streamChat } from "./client";
import { ApiError } from "./errors";
import { shouldRetry } from "./retry";

afterEach(() => vi.unstubAllGlobals());

const stub = (response: () => Promise<Response>) => vi.stubGlobal("fetch", vi.fn(response));
const search = () => searchJobs(new URLSearchParams({ q: "python" }));

describe("api client", () => {
  it("returns a validated response", async () => {
    stub(async () => jsonResponse(searchResponse));
    await expect(search()).resolves.toMatchObject({ count: 1 });
  });

  it("rejects a response that does not match the schema", async () => {
    stub(async () => jsonResponse({ ...searchResponse, results: [{ id: "1" }] }));
    await expect(search()).rejects.toMatchObject({ kind: "invalid_response" });
  });

  it("reports rate limits with the wait time", async () => {
    stub(async () =>
      jsonResponse({ detail: "slow down" }, { status: 429, headers: { "Retry-After": "30" } }),
    );
    await expect(search()).rejects.toMatchObject({ kind: "rate_limit", retryAfterSeconds: 30 });
  });

  it("turns a failed connection into a network error", async () => {
    stub(async () => Promise.reject(new TypeError("failed")));
    await expect(search()).rejects.toMatchObject({ kind: "network" });
  });

  it("reads stream events split across chunks", async () => {
    const chunks = ['data: {"type":"te', 'xt","delta":"Hi"}\n\ndata: {"type":"done"}\n\n'];
    stub(async () => {
      const body = new ReadableStream({
        start(controller) {
          for (const chunk of chunks) controller.enqueue(new TextEncoder().encode(chunk));
          controller.close();
        },
      });
      return new Response(body);
    });
    const events = [];
    for await (const event of streamChat("s", "hi")) events.push(event);
    expect(events).toEqual([{ type: "text", delta: "Hi" }, { type: "done" }]);
  });
});

describe("retry policy", () => {
  it("retries what a waking server produces and nothing else", () => {
    expect(shouldRetry(0, new ApiError("network", "x"))).toBe(true);
    expect(shouldRetry(0, new ApiError("http", "x", 503))).toBe(true);
    expect(shouldRetry(0, new ApiError("http", "x", 404))).toBe(false);
    expect(shouldRetry(0, new ApiError("rate_limit", "x", 429))).toBe(false);
    expect(shouldRetry(8, new ApiError("network", "x"))).toBe(false);
  });
});
