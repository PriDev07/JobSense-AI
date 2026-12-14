import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, result } from "@/test/fixtures";
import { MatchScreen } from "./match-screen";

afterEach(() => vi.unstubAllGlobals());

const profile = {
  skills: ["Python"],
  seniority: "intern",
  roles_wanted: [],
  locations: [],
  remote_preference: "no_preference",
};
const breakdown = {
  cosine_similarity: 0.7,
  skill_overlap: 1,
  matched_skills: ["Python"],
  location_match: false,
  seniority_mismatch: false,
};

describe("MatchScreen", () => {
  it("shows the profile and sends edits back as a profile", async () => {
    const bodies: Record<string, unknown>[] = [];
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_url: string, init: RequestInit) => {
        const body = JSON.parse(init.body as string);
        bodies.push(body);
        return jsonResponse({
          profile: body.profile ?? profile,
          reranked: false,
          rerank_error: null,
          results: [{ ...result, breakdown, why: null, fit: null }],
        });
      }),
    );
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MatchScreen />
      </QueryClientProvider>,
    );
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Resume or profile text"), "Python student, internship");
    await user.click(screen.getByRole("button", { name: "Find matches" }));
    await user.click(await screen.findByRole("button", { name: "Remove Python" }));
    await user.click(screen.getByRole("button", { name: "Update matches" }));

    expect(bodies).toHaveLength(2);
    expect(bodies[1]).toMatchObject({ profile: { skills: [] } });
    expect(bodies[1]).not.toHaveProperty("text");
  });
});
