"use client";

import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { SearchState } from "./url-state";

function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (value: T) => void;
}) {
  return (
    <Select value={value} onValueChange={(next) => onChange(next as T)}>
      <SelectTrigger aria-label={label} className="w-full sm:w-40">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {options.map(([option, text]) => (
          <SelectItem key={option} value={option}>
            {text}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function FilterBar({
  state,
  location,
  onLocationChange,
  onChange,
}: {
  state: SearchState;
  location: string;
  onLocationChange: (value: string) => void;
  onChange: (patch: Partial<SearchState>) => void;
}) {
  return (
    <div role="group" aria-label="Filters" className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
      <Choice
        label="Remote"
        value={state.remote}
        onChange={(remote) => onChange({ remote })}
        options={[
          ["any", "Remote or not"],
          ["true", "Remote only"],
          ["false", "On-site only"],
        ]}
      />
      <Input
        aria-label="Location"
        placeholder="Location"
        maxLength={100}
        value={location}
        onChange={(event) => onLocationChange(event.target.value)}
        className="sm:w-44"
      />
      <Choice
        label="Posted"
        value={state.days}
        onChange={(days) => onChange({ days })}
        options={[
          ["any", "Any date"],
          ["7", "Last 7 days"],
          ["30", "Last 30 days"],
          ["90", "Last 90 days"],
        ]}
      />
      <Choice
        label="Sort"
        value={state.sort}
        onChange={(sort) => onChange({ sort })}
        options={[
          ["relevance", "Most relevant"],
          ["newest", "Newest first"],
        ]}
      />
    </div>
  );
}
