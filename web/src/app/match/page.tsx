import type { Metadata } from "next";
import { MatchScreen } from "@/features/match/match-screen";

export const metadata: Metadata = {
  title: "Match my profile",
  description: "Paste your resume and see ranked jobs with a short reason for each.",
};

export default function MatchPage() {
  return <MatchScreen />;
}
