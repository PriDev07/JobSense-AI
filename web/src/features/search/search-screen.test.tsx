import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { SearchResponse } from "@/lib/api/schemas";
import { searchResponse } from "@/test/fixtures";
import { SearchScreen } from "./search-screen";
import { DEFAULT_STATE } from "./url-state";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams("q=python"),
}));

afterEach(() => vi.unstubAllGlobals());

describe("SearchScreen", () => {
  it("shows server-rendered results without fetching them again", () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
    const page = { ...(searchResponse as SearchResponse), latencyMs: 12 };

    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { staleTime: 60_000 } } })}
      >
        <TooltipProvider>
          <SearchScreen initial={{ state: { ...DEFAULT_STATE, q: "python" }, page }} />
        </TooltipProvider>
      </QueryClientProvider>,
    );

    expect(screen.getByRole("link", { name: "Backend Engineer" })).toBeInTheDocument();
    expect(screen.getByText(/12 ms/)).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });
});
