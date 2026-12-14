import { JobSheet } from "@/features/jobs/job-sheet";

export default async function InterceptedJob({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <JobSheet id={Number(id)} />;
}
