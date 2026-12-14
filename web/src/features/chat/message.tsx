import { JobCard } from "@/features/jobs/job-card";
import type { ChatMessage } from "@/lib/api/schemas";
import { ToolTimeline, type Step } from "./tool-timeline";

export type Message = Omit<ChatMessage, "tool_calls"> & { tool_calls: Step[] };

export function MessageBubble({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <li className="flex justify-end">
        <p className="bg-primary text-primary-foreground max-w-[85%] rounded-2xl px-4 py-3 text-sm break-words whitespace-pre-wrap">
          <span className="sr-only">You: </span>
          {message.text}
        </p>
      </li>
    );
  }
  return (
    <li>
      <span className="sr-only">Assistant: </span>
      <ToolTimeline steps={message.tool_calls} />
      {message.text && (
        <p className="text-[15px] leading-7 break-words whitespace-pre-wrap">{message.text}</p>
      )}
      {message.jobs.length > 0 && (
        <ul aria-label="Jobs found" className="mt-3 space-y-2">
          {message.jobs.map((job) => (
            <li key={job.id}>
              <JobCard job={job} maxTags={2} />
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}
