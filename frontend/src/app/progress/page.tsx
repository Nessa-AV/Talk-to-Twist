import type { Metadata } from "next";
import { ProgressPanel } from "@/components/ProgressPanel";

export const metadata: Metadata = { title: "Progress" };

export default function ProgressPage() {
  return (
    <div className="space-y-6">
      <h1 className="font-display text-3xl">Your progress</h1>
      <ProgressPanel />
    </div>
  );
}