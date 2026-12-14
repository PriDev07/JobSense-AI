import { streamChat } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { retryDelay, shouldRetry } from "@/lib/api/retry";
import type { ChatEvent, Preferences } from "@/lib/api/schemas";
import type { Message } from "./message";

/** Fold one stream event into the assistant message being built. */
export function applyEvent(message: Message, event: ChatEvent): Message {
  switch (event.type) {
    case "text":
      return { ...message, text: message.text + event.delta };
    case "tool_start": {
      const step = { name: event.name, args: event.args, error: null, running: true };
      return { ...message, tool_calls: [...message.tool_calls, step] };
    }
    case "tool_end":
      return {
        ...message,
        tool_calls: [...message.tool_calls.slice(0, -1), event.call],
        jobs: event.jobs.length ? event.jobs : message.jobs,
      };
    default:
      return message;
  }
}

/**
 * Send a message and report progress. A connection that fails before anything arrives
 * is retried (a sleeping server); once events flow, nothing is retried.
 */
export async function runTurn(
  sessionId: string,
  text: string,
  signal: AbortSignal,
  onMessage: (message: Message) => void,
  onPreferences: (preferences: Preferences) => void,
): Promise<Message> {
  let message: Message = { role: "assistant", text: "", tool_calls: [], jobs: [] };
  for (let attempt = 0; ; attempt++) {
    let received = false;
    try {
      for await (const event of streamChat(sessionId, text, signal)) {
        received = true;
        if (event.type === "error") {
          throw new ApiError(
            event.status === 429 ? "rate_limit" : "http",
            event.message,
            event.status,
          );
        }
        if (event.type === "done") return message;
        if (event.type === "tool_end") onPreferences(event.preferences);
        message = applyEvent(message, event);
        onMessage(message);
      }
      throw new ApiError("network", "The connection closed before the reply finished.");
    } catch (error) {
      if (received || signal.aborted || !shouldRetry(attempt, error)) throw error;
      await new Promise((resolve) => setTimeout(resolve, retryDelay(attempt)));
    }
  }
}
