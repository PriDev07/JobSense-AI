"use client";

import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { Profile } from "@/lib/api/schemas";
import { ChipEditor } from "./chip-editor";

const SENIORITY: Record<Profile["seniority"], string> = {
  unknown: "Not stated",
  intern: "Intern",
  junior: "Junior",
  mid: "Mid-level",
  senior: "Senior",
  lead: "Lead",
};

const REMOTE: Record<Profile["remote_preference"], string> = {
  no_preference: "No preference",
  remote_only: "Remote only",
  remote_preferred: "Remote preferred",
  onsite: "On-site",
};

function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: Record<T, string>;
  onChange: (value: T) => void;
}) {
  return (
    <div>
      <p aria-hidden className="mb-2 text-sm font-medium">
        {label}
      </p>
      <Select value={value} onValueChange={(next) => onChange(next as T)}>
        <SelectTrigger aria-label={label} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {(Object.entries(options) as [T, string][]).map(([option, text]) => (
            <SelectItem key={option} value={option}>
              {text}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export function ProfileEditor({
  profile,
  changed,
  busy,
  onChange,
  onApply,
}: {
  profile: Profile;
  changed: boolean;
  busy: boolean;
  onChange: (profile: Profile) => void;
  onApply: () => void;
}) {
  const set = (patch: Partial<Profile>) => onChange({ ...profile, ...patch });
  return (
    <section aria-labelledby="profile-title" className="bg-card rounded-xl border p-4 sm:p-5">
      <h2 id="profile-title" className="font-medium">
        What we understood
      </h2>
      <p className="text-muted-foreground mb-4 text-sm">Fix anything wrong, then update.</p>
      <div className="space-y-5">
        <ChipEditor
          label="Skills"
          values={profile.skills}
          max={40}
          onChange={(skills) => set({ skills })}
        />
        <ChipEditor
          label="Roles wanted"
          values={profile.roles_wanted}
          max={10}
          onChange={(roles_wanted) => set({ roles_wanted })}
        />
        <ChipEditor
          label="Locations"
          values={profile.locations}
          max={10}
          onChange={(locations) => set({ locations })}
        />
        <div className="grid grid-cols-2 gap-3">
          <Choice
            label="Seniority"
            value={profile.seniority}
            options={SENIORITY}
            onChange={(seniority) => set({ seniority })}
          />
          <Choice
            label="Remote"
            value={profile.remote_preference}
            options={REMOTE}
            onChange={(remote_preference) => set({ remote_preference })}
          />
        </div>
        <Button className="w-full" disabled={!changed || busy} onClick={onApply}>
          Update matches
        </Button>
      </div>
    </section>
  );
}
