import { usePathname, useSearchParams } from "next/navigation";
import { useState } from "react";

/**
 * The query string of `page`. While a job sheet is open over it the address bar shows
 * /jobs/…, so the last value is kept instead of reading an empty one.
 */
export function usePageParams(page: string): URLSearchParams {
  const current = useSearchParams().toString();
  const onPage = usePathname() === page;
  const [kept, setKept] = useState(current);
  if (onPage && current !== kept) setKept(current);
  return new URLSearchParams(onPage ? current : kept);
}
