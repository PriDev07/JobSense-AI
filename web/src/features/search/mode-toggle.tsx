"use client";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Mode } from "@/lib/api/schemas";

export const MODE_INFO: Record<Mode, { label: string; help: string }> = {
  keyword: {
    label: "Keyword",
    help: "Matches the words you type, using Postgres full-text search.",
  },
  semantic: { label: "Semantic", help: "Matches meaning, by comparing text embeddings." },
  hybrid: { label: "Hybrid", help: "Merges both rankings with reciprocal rank fusion." },
};

export function ModeToggle({ value, onChange }: { value: Mode; onChange: (mode: Mode) => void }) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      value={value}
      // Clicking the active item would otherwise clear the selection.
      onValueChange={(next) => next && onChange(next as Mode)}
      aria-label="Search mode"
      className="w-full sm:w-fit"
    >
      {(Object.keys(MODE_INFO) as Mode[]).map((mode) => (
        <Tooltip key={mode}>
          <TooltipTrigger asChild>
            <span className="flex flex-1">
              <ToggleGroupItem
                value={mode}
                className="data-[state=on]:bg-primary/10 data-[state=on]:text-primary flex-1"
              >
                {MODE_INFO[mode].label}
              </ToggleGroupItem>
            </span>
          </TooltipTrigger>
          <TooltipContent>{MODE_INFO[mode].help}</TooltipContent>
        </Tooltip>
      ))}
    </ToggleGroup>
  );
}
