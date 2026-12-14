import type { Metadata } from "next";
import { JobDetail } from "@/features/jobs/job-detail";

export const metadata: Metadata = { title: "Job", description: "A job posting on JobSense." };

export default async function JobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="mx-auto max-w-3xl">
      <JobDetail id={Number(id)} />
    </div>
  );
}
