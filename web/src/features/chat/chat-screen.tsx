"use client";

import { SquarePen } from "lucide-react";
import { useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import { Conversation } from "./conversation";
import { getSessionId, startNewSession, subscribe } from "./session";

export function ChatScreen() {
  // The server has no localStorage, so it renders without a session.
  const sessionId = useSyncExternalStore(subscribe, getSessionId, () => null);
  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Chat</h1>
          <p className="text-muted-foreground mt-2 text-sm">
            Messages go to Google&apos;s Gemini. There is no login: this browser holds the key to
            your conversation.
          </p>
        </div>
        <Button variant="outline" onClick={startNewSession}>
          <SquarePen aria-hidden /> New conversation
        </Button>
      </div>
      {sessionId && <Conversation key={sessionId} sessionId={sessionId} />}
    </div>
  );
}
