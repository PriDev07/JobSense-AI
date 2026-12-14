const DAY_MS = 86_400_000;

export function postedAgo(iso: string | null, now: Date = new Date()): string | null {
  if (!iso) return null;
  const days = Math.floor((now.getTime() - new Date(iso).getTime()) / DAY_MS);
  if (Number.isNaN(days)) return null;
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 60) return `${days} days ago`;
  return new Date(iso).toLocaleDateString("en", { month: "short", year: "numeric" });
}

/** Feed URLs come from third parties; only web links are ever rendered. */
export function safeUrl(url: string): string | undefined {
  return /^https?:\/\//i.test(url) ? url : undefined;
}
