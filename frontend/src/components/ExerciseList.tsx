"use client";

import { useEffect, useMemo, useState } from "react";
import { errorMessage, getExercises, isAbortError } from "@/lib/api";
import type { Exercise } from "@/lib/types";
import { ExerciseCard } from "./ExerciseCard";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "./StatusBlocks";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; exercises: Exercise[] };

export function ExerciseList() {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [phoneme, setPhoneme] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getExercises(undefined, controller.signal)
      .then((response) => setState({ status: "ready", exercises: response.exercises }))
      .catch((err) => {
        if (isAbortError(err)) return;
        setState({ status: "error", message: errorMessage(err) });
      });
    return () => controller.abort();
  }, [attempt]);

  const phonemes = useMemo(() => {
    if (state.status !== "ready") return [];
    return Array.from(new Set(state.exercises.flatMap((e) => e.target_phonemes))).sort();
  }, [state]);

  if (state.status === "loading") return <LoadingBlock label="Loading exercises…" />;

  if (state.status === "error") {
    return (
      <ErrorBlock
        message={state.message}
        onRetry={() => {
          setState({ status: "loading" });
          setAttempt((n) => n + 1);
        }}
      />
    );
  }

  if (state.exercises.length === 0) {
    return (
      <EmptyBlock title="No exercises yet">
        Add tongue twisters with the backend seed script or the admin API (see the backend README).
      </EmptyBlock>
    );
  }

  const visible = phoneme
    ? state.exercises.filter((e) => e.target_phonemes.includes(phoneme))
    : state.exercises;

  return (
    <div className="space-y-5">
      {phonemes.length > 0 && (
        <div role="group" aria-label="Filter by target sound" className="flex flex-wrap gap-2">
          <button
            type="button"
            className="chip"
            aria-pressed={phoneme === null}
            onClick={() => setPhoneme(null)}
          >
            All sounds
          </button>
          {phonemes.map((p) => (
            <button
              key={p}
              type="button"
              className="chip"
              aria-pressed={phoneme === p}
              onClick={() => setPhoneme(p)}
            >
              /{p}/
            </button>
          ))}
        </div>
      )}
      <ul className="grid gap-4 sm:grid-cols-2">
        {visible.map((exercise) => (
          <ExerciseCard key={exercise.id} exercise={exercise} />
        ))}
      </ul>
    </div>
  );
}