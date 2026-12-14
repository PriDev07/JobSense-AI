"use client";

import { useQuery } from "@tanstack/react-query";
import { MessageSquare, SendHorizontal, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { EmptyState } from "@/components/states/empty-state";
import { ErrorState } from "@/components/states/error-state";
import { WakingUpNotice } from "@/components/states/waking-up";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { deletePreference, getChatHistory } from "@/lib/api/client";
import type { Preferences } from "@/lib/api/schemas";
import { MessageBubble, type Message } from "./message";
import { runTurn } from "./stream-turn";

const EXAMPLES = ["I only want remote jobs", "Find backend roles that use Python"];

export function Conversation({ sessionId }: { sessionId: string }) {
  const history = useQuery({
    queryKey: ["chat", sessionId],
    queryFn: ({ signal }) => getChatHistory(sessionId, signal),
    staleTime: Infinity,
    gcTime: 0,
  });
  const [added, setAdded] = useState<Message[]>([]);
  const [live, setLive] = useState<Message | null>(null);
  const [savedPreferences, setPreferences] = useState<Preferences | null>(null);
  const [failure, setFailure] = useState<{ error: unknown; text: string } | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [draft, setDraft] = useState("");
  const controller = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => () => controller.current?.abort(), []);

  const messages: Message[] = [...(history.data?.messages ?? []), ...added];
  const preferences = savedPreferences ?? history.data?.preferences ?? {};
  const busy = live !== null;

  async function send(text: string) {
    if (!text || busy) return;
    const abort = new AbortController();
    controller.current = abort;
    setFailure(null);
    setDraft("");
    setAdded((all) => [...all, { role: "user", text, tool_calls: [], jobs: [] }]);
    setLive({ role: "assistant", text: "", tool_calls: [], jobs: [] });
    const follow = () => end.current?.scrollIntoView?.({ block: "nearest" });
    requestAnimationFrame(follow);
    try {
      const reply = await runTurn(
        sessionId,
        text,
        abort.signal,
        (message) => {
          setLive(message);
          follow();
        },
        setPreferences,
      );
      setAdded((all) => [...all, reply]);
      setAnnouncement(`Assistant replied: ${reply.text}`);
    } catch (error) {
      if (abort.signal.aborted) return;
      // Nothing was stored for a failed turn, so take the message back out.
      setAdded((all) => all.slice(0, -1));
      setFailure({ error, text });
    } finally {
      if (!abort.signal.aborted) setLive(null);
    }
  }

  async function forget(key: string) {
    try {
      setPreferences((await deletePreference(sessionId, key)).preferences);
    } catch (error) {
      setFailure({ error, text: "" });
    }
  }

  return (
    <>
      {Object.keys(preferences).length > 0 && (
        <ul aria-label="Saved preferences" className="mb-4 flex flex-wrap gap-2">
          {Object.entries(preferences).map(([key, value]) => (
            <li key={key} className="bg-secondary flex items-center rounded-full pl-4 text-sm">
              <span className="break-all">
                {key.replace("_", " ")}: {value}
              </span>
              <button
                type="button"
                aria-label={`Forget ${key.replace("_", " ")}`}
                onClick={() => forget(key)}
                disabled={busy}
                className="text-muted-foreground hover:text-foreground flex size-11 items-center justify-center rounded-full disabled:opacity-50"
              >
                <X aria-hidden className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <div role="log" aria-live="off" aria-label="Conversation">
        {history.isPending ? (
          <div role="status" aria-label="Loading conversation" className="space-y-3">
            <WakingUpNotice waiting={history.isFetching} />
            <Skeleton className="ml-auto h-12 w-2/3" />
            <Skeleton className="h-24 w-full" />
          </div>
        ) : history.isError ? (
          <ErrorState error={history.error} onRetry={() => history.refetch()} />
        ) : messages.length === 0 && !live ? (
          <EmptyState icon={MessageSquare} title="Ask about jobs">
            <p>I can search, read a posting and remember what you want.</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {EXAMPLES.map((example) => (
                <Button key={example} variant="outline" onClick={() => send(example)}>
                  {example}
                </Button>
              ))}
            </div>
          </EmptyState>
        ) : (
          <ol className="space-y-6">
            {messages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}
            {live && <MessageBubble message={live} />}
          </ol>
        )}
      </div>

      <p role="status" className="sr-only">
        {busy ? "Assistant is working" : announcement}
      </p>
      <div className="mt-4">
        <WakingUpNotice waiting={busy && !live.text && live.tool_calls.length === 0} probe />
        {busy && !live.text && (
          <Skeleton aria-hidden className="h-4 w-40 motion-reduce:animate-none" />
        )}
        {failure && (
          <ErrorState
            error={failure.error}
            onRetry={failure.text ? () => send(failure.text) : undefined}
          />
        )}
      </div>
      <div ref={end} />

      <form
        className="bg-background sticky bottom-0 mt-4 flex items-end gap-2 border-t py-3"
        onSubmit={(event) => {
          event.preventDefault();
          void send(draft.trim());
        }}
      >
        <Textarea
          aria-label="Message"
          placeholder="Ask about jobs"
          rows={1}
          maxLength={4000}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            event.preventDefault();
            void send(draft.trim());
          }}
          className="max-h-40 min-h-11 text-base"
        />
        <Button
          type="submit"
          size="icon"
          aria-label="Send"
          disabled={busy || history.isPending || !draft.trim()}
        >
          <SendHorizontal aria-hidden />
        </Button>
      </form>
    </>
  );
}
