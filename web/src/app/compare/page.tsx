import type { Metadata } from "next";
import { CompareScreen, type InitialCompare } from "@/features/compare/compare-screen";
import { compareParams } from "@/features/compare/params";
import { searchOnServer } from "@/lib/api/client";
import { MODES } from "@/lib/api/schemas";

export const metadata: Metadata = {
  title: "Compare modes",
  description: "See how keyword, semantic and hybrid search differ on the same query.",
};

async function load(q: string): Promise<InitialCompare | undefined> {
  const [keyword, semantic, hybrid] = await Promise.all(
    MODES.map((mode) => searchOnServer(compareParams(q, mode))),
  );
  // All or nothing: the columns are shown together.
  return keyword && semantic && hybrid ? { q, results: { keyword, semantic, hybrid } } : undefined;
}

type Props = { searchParams: Promise<{ q?: string | string[] }> };

export default async function ComparePage({ searchParams }: Props) {
  const { q: raw } = await searchParams;
  const q = typeof raw === "string" ? raw.trim().slice(0, 300) : "";
  return <CompareScreen initial={q ? await load(q) : undefined} />;
}
