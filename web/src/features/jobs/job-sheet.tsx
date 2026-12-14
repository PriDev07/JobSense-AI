"use client";

import { usePathname, useRouter } from "next/navigation";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { JobDetail } from "./job-detail";

/** A side panel on wide screens; it fills the screen on phones. */
export function JobSheet({ id }: { id: number }) {
  const router = useRouter();
  const open = usePathname().startsWith("/jobs/");
  return (
    <Sheet open={open} onOpenChange={(next) => !next && router.back()}>
      <SheetContent
        aria-describedby={undefined}
        className="w-full overflow-y-auto p-5 pt-14 sm:max-w-xl sm:p-8 sm:pt-14"
      >
        <JobDetail id={id} Heading={SheetTitle} />
      </SheetContent>
    </Sheet>
  );
}
