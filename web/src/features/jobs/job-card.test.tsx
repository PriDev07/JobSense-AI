import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ScoreBreakdown } from "@/features/search/score-breakdown";
import { postedAgo, safeUrl } from "@/lib/format";
import { result } from "@/test/fixtures";
import { JobCard } from "./job-card";

describe("JobCard", () => {
  it("links to the job and shows its facts", () => {
    render(<JobCard job={result} />);
    expect(screen.getByRole("link", { name: result.title })).toHaveAttribute("href", "/jobs/1");
    expect(screen.getByText(/Acme · Berlin/)).toBeInTheDocument();
    expect(screen.getByText("Remote")).toBeInTheDocument();
  });

  it("explains the score only when asked", async () => {
    render(<ScoreBreakdown mode="hybrid" scores={result.scores} />);
    expect(screen.queryByText(/contains some query words/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /why this matched/i }));
    expect(screen.getByText(/contains some query words/)).toBeInTheDocument();
    expect(screen.getByText(/cosine similarity 0\.710/)).toBeInTheDocument();
  });
});

describe("format", () => {
  it("describes posting age", () => {
    const now = new Date("2026-12-12T00:00:00Z");
    expect(postedAgo("2026-12-10T00:00:00Z", now)).toBe("2 days ago");
    expect(postedAgo(null, now)).toBeNull();
  });

  it("only lets web links through", () => {
    expect(safeUrl("javascript:alert(1)")).toBeUndefined();
    expect(safeUrl("https://example.com")).toBe("https://example.com");
  });
});
