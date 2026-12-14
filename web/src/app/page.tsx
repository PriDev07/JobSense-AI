import { SearchScreen } from "@/features/search/search-screen";
import { parseSearchState, toApiParams } from "@/features/search/url-state";
import { searchOnServer } from "@/lib/api/client";

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function SearchPage({ searchParams }: Props) {
  const entries = Object.entries(await searchParams).filter(
    (entry): entry is [string, string] => typeof entry[1] === "string",
  );
  const state = parseSearchState(new URLSearchParams(entries));
  const page = state.q.trim() ? await searchOnServer(toApiParams(state, 0)) : undefined;
  return <SearchScreen initial={page && { state, page }} />;
}
