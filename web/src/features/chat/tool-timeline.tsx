import { Check, Loader, X } from "lucide-react";
import type { ToolCall } from "@/lib/api/schemas";

export type Step = ToolCall & { running?: boolean };

export function describeStep({ name, args }: Step): string {
  if (name === "search_jobs") {
    const filters = (args.filters ?? {}) as { remote?: boolean; location?: string };
    const where = [
      filters.remote === true && "remote",
      filters.remote === false && "on-site",
      filters.location,
    ].filter(Boolean);
    return `Searching jobs for “${String(args.query ?? "")}”${where.length ? `, ${where.join(", ")}` : ""}`;
  }
  if (name === "get_job") return `Reading job ${String(args.id)}`;
  if (name === "save_preference") {
    return args.value
      ? `Remembering ${String(args.key)}: ${String(args.value)}`
      : `Forgetting ${String(args.key)}`;
  }
  return name;
}

export function ToolTimeline({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return null;
  return (
    <ol aria-label="Tool calls" className="border-border mb-3 space-y-2 border-l pl-4">
      {steps.map((step, index) => {
        const Icon = step.running ? Loader : step.error ? X : Check;
        return (
          <li key={index} className="text-sm">
            <span className="text-muted-foreground flex items-start gap-2">
              <Icon
                aria-hidden
                className={`mt-0.5 size-4 shrink-0 ${step.running ? "animate-spin" : ""}`}
              />
              <span className="break-words">
                {describeStep(step)}
                {step.error && <span className="text-destructive"> (failed)</span>}
              </span>
            </span>
            <details className="ml-6">
              <summary className="text-muted-foreground flex min-h-11 cursor-pointer items-center text-xs">
                Arguments
              </summary>
              <code className="bg-muted block rounded-md p-2 text-xs break-all">
                {step.name}({JSON.stringify(step.args)})
              </code>
            </details>
          </li>
        );
      })}
    </ol>
  );
}
