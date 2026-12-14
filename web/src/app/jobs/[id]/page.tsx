import type { Metadata } from "next";
import { cache } from "react";
import { JobDetail } from "@/features/jobs/job-detail";
import { getJobOnServer } from "@/lib/api/client";

type Props = { params: Promise<{ id: string }> };

const load = cache(getJobOnServer);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const job = await load(Number((await params).id));
  if (!job) return { title: "Job", description: "A job posting on JobSense." };
  return {
    title: job.title,
    description: `${job.title} at ${job.company}${job.location ? `, ${job.location}` : ""}.`,
  };
}

export default async function JobPage({ params }: Props) {
  const id = Number((await params).id);
  return (
    <div className="mx-auto max-w-3xl">
      <JobDetail id={id} initialData={await load(id)} />
    </div>
  );
}
