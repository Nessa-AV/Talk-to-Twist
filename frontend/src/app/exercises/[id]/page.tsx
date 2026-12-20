import Link from "next/link";
import { notFound } from "next/navigation";
import { ExercisePractice } from "@/components/ExercisePractice";

export default async function ExercisePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const exerciseId = Number(id);
  if (!Number.isInteger(exerciseId) || exerciseId < 1) notFound();

  return (
    <div className="space-y-8">
      <Link href="/" className="inline-block text-sm text-ink-soft hover:text-ink">
        ← All exercises
      </Link>
      <ExercisePractice exerciseId={exerciseId} />
    </div>
  );
}