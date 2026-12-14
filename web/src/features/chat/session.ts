/** The chat session id, kept in localStorage so a reload resumes the conversation. */
const KEY = "jobsense-session";
const listeners = new Set<() => void>();
// Used when storage is unavailable (some private modes).
let fallback: string | null = null;

function read(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return fallback;
  }
}

function write(id: string) {
  fallback = id;
  try {
    localStorage.setItem(KEY, id);
  } catch {
    // The session then lasts until the tab closes.
  }
}

export function startNewSession() {
  write(crypto.randomUUID());
  listeners.forEach((listener) => listener());
}

export function getSessionId(): string {
  const existing = read();
  if (existing) return existing;
  write(crypto.randomUUID());
  return fallback as string;
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
