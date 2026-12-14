"use client";

import { Plus, X } from "lucide-react";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function ChipEditor({
  label,
  values,
  max,
  onChange,
}: {
  label: string;
  values: string[];
  max: number;
  onChange: (values: string[]) => void;
}) {
  const [draft, setDraft] = useState("");
  const id = useId();

  function add() {
    const value = draft.trim();
    if (value && !values.includes(value) && values.length < max) onChange([...values, value]);
    setDraft("");
  }

  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <ul className="mt-2 flex flex-wrap gap-2 empty:hidden">
        {values.map((value) => (
          <li
            key={value}
            className="bg-secondary flex min-h-11 items-center rounded-full pl-4 text-sm"
          >
            <span className="break-all">{value}</span>
            <button
              type="button"
              aria-label={`Remove ${value}`}
              onClick={() => onChange(values.filter((other) => other !== value))}
              className="text-muted-foreground hover:text-foreground flex size-11 items-center justify-center rounded-full"
            >
              <X aria-hidden className="size-4" />
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex gap-2">
        <Input
          id={id}
          value={draft}
          maxLength={100}
          placeholder={`Add to ${label.toLowerCase()}`}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter") return;
            event.preventDefault();
            add();
          }}
        />
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label={`Add ${label}`}
          onClick={add}
        >
          <Plus aria-hidden />
        </Button>
      </div>
    </div>
  );
}
