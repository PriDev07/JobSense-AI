"use client";

import { RotateCw, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/errors";

export function describeError(error: unknown): { title: string; detail: string } {
  if (!(error instanceof ApiError)) {
    return { title: "Something went wrong", detail: "Please try again." };
  }
  switch (error.kind) {
    case "rate_limit":
      return {
        title: "Too many requests",
        detail: error.retryAfterSeconds
          ? `The server is rate limiting. Try again in ${error.retryAfterSeconds} seconds.`
          : "The server is rate limiting. Wait a minute, then try again.",
      };
    case "network":
      return { title: "Can't reach the server", detail: "Check your connection, then try again." };
    case "invalid_response":
      return {
        title: "Unexpected response",
        detail: "The server sent data this page does not understand.",
      };
    case "http":
      return { title: "Request failed", detail: error.message };
  }
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { title, detail } = describeError(error);
  return (
    <div role="alert" className="border-destructive/40 rounded-xl border px-6 py-10 text-center">
      <TriangleAlert aria-hidden className="text-destructive mx-auto mb-3 size-6" />
      <h2 className="font-medium">{title}</h2>
      <p className="text-muted-foreground mt-1 text-sm break-words">{detail}</p>
      {onRetry && (
        <Button variant="outline" className="mt-4" onClick={onRetry}>
          <RotateCw aria-hidden /> Try again
        </Button>
      )}
    </div>
  );
}
