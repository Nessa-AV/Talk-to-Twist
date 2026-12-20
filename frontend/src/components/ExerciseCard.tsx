import Link from "next/link";
import type { Exercise } from "@/lib/types";
import { DifficultyBadge } from "./DifficultyBadge";
import { PhonemeTags } from "./PhonemeTags";

export function ExerciseCard({ exercise }: { exercise: Exercise }) {
  return (
    <li className="flex flex-col justify-between gap-6 rounded-xl border border-line bg-surface p-5 sm:p-6">
      <div className="space-y-3">
        {/* The API has no separate title field, so the twister itself is the title. */}
        <h3 className="font-display text-xl leading-snug">{exercise.text}</h3>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <DifficultyBadge level={exercise.difficulty} />
          <PhonemeTags phonemes={exercise.target_phonemes} />
        </div>
        {exercise.description && <p className="text-sm text-ink-soft">{exercise.description}</p>}
      </div>
      <Link
        href={`/exercises/${exercise.id}`}
        className="btn btn-primary self-start"
        aria-label={`Start practicing: ${exercise.text}`}
      >
        Start practicing
      </Link>
    </li>
  );
}