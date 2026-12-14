import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse } from "@/test/fixtures";
import { Conversation } from "./conversation";
import { describeStep } from "./tool-timeline";

afterEach(() => vi.unstubAllGlobals());

const events = [
  { type: "tool_start", name: "save_preference", args: { key: "remote_only", value: "true" } },
  {
    type: "tool_end",
    call: { name: "save_preference", args: { key: "remote_only", value: "true" }, error: null },
    jobs: [],
    preferences: { remote_only: "true" },
  },
  { type: "text", delta: "Noted. " },
  { type: "text", delta: "Remote only from now on." },
  { type: "done" },
];

function renderConversation(stream: () => Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/chat/stream")) return stream();
      if (init?.method === "DELETE") return jsonResponse({ preferences: {} });
      return jsonResponse({ messages: [], preferences: {} });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Conversation sessionId="s1" />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

const sse = (list: object[]) =>
  new Response(list.map((event) => `data: ${JSON.stringify(event)}\n\n`).join(""));

describe("Conversation", () => {
  it("shows tool calls, the reply and removable preferences", async () => {
    const user = renderConversation(() => sse(events));

    await user.type(await screen.findByLabelText("Message"), "remote only{Enter}");

    expect(await screen.findByText("Noted. Remote only from now on.")).toBeInTheDocument();
    expect(screen.getByText("Remembering remote_only: true")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Forget remote only" }));
    expect(screen.queryByRole("list", { name: "Saved preferences" })).not.toBeInTheDocument();
  });

  it("explains a rate limit reported mid-stream", async () => {
    const user = renderConversation(() => sse([{ type: "error", status: 429, message: "slow" }]));

    await user.type(await screen.findByLabelText("Message"), "hello{Enter}");

    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests");
  });
});

describe("describeStep", () => {
  it("puts the search arguments in words", () => {
    const args = { query: "python", filters: { remote: true, location: "Berlin" } };
    expect(describeStep({ name: "search_jobs", args, error: null })).toBe(
      "Searching jobs for “python”, remote, Berlin",
    );
  });
});
