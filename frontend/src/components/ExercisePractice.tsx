"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAudioRecorder } from "@/hooks/useAudioRecorder";
import {
  analyzeRecording,
  ApiRequestError,
  errorMessage,
  getExercise,
  isAbortError,
} from "@/lib/api";
import type { AnalysisResult, Exercise } from "@/lib/types";
import { DifficultyBadge } from "./DifficultyBadge";
import { PhonemeTags } from "./PhonemeTags";
import { RecorderControls } from "./RecorderControls";
import { ReferencePlayer } from "./ReferencePlayer";
import { ResultsPanel } from "./ResultsPanel";
import { ErrorBlock, LoadingBlock } from "./StatusBlocks";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string; notFound: boolean }
  | { status: "ready"; exercise: Exercise };

type AnalysisState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; result: AnalysisResult };

export function ExercisePractice({ exerciseId }: { exerciseId: number }) {
  const [load, setLoad] = useState<LoadState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [analysis, setAnalysis] = useState<AnalysisState>({ status: "idle" });
  const recorder = useAudioRecorder();
  const analysisAbort = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getExercise(exerciseId, controller.signal)
      .then((exercise) => setLoad({ status: "ready", exercise }))
      .catch((err) => {
        if (isAbortError(err)) return;
        setLoad({
          status: "error",
          message: errorMessage(err),
          notFound: err instanceof ApiRequestError && err.status === 404,
        });
      });
    return () => controller.abort();
  }, [exerciseId, attempt]);

  // Cancel an in-flight analysis if the page is left.
  useEffect(() => () => analysisAbort.current?.abort(), []);

  const { recording, reset } = recorder;

  const handleSubmit = useCallback(async () => {
    if (!recording) return;
    analysisAbort.current?.abort();
    const controller = new AbortController();
    analysisAbort.current = controller;

    setAnalysis({ status: "loading" });
    try {
      const result = await analyzeRecording(exerciseId, recording.blob, controller.signal);
      setAnalysis({ status: "success", result });
    } catch (err) {
      if (isAbortError(err)) return;
      setAnalysis({ status: "error", message: errorMessage(err) });
    }
  }, [exerciseId, recording]);

  const handleRetry = useCallback(() => {
    analysisAbort.current?.abort();
    setAnalysis({ status: "idle" });
    reset();
  }, [reset]);

  if (load.status === "loading") return <LoadingBlock label="Loading exercise…" />;

  if (load.status === "error") {
    return (
      <ErrorBlock
        message={load.notFound ? "That exercise doesn’t exist." : load.message}
        onRetry={
          load.notFound
            ? undefined
            : () => {
                setLoad({ status: "loading" });
                setAttempt((n) => n + 1);
              }
        }
      >
        <Link href="/" className="btn btn-secondary">
          Back to exercises
        </Link>
      </ErrorBlock>
    );
  }

  const { exercise } = load;

  return (
    <article className="space-y-10">
      <header className="space-y-4">
        <h1 className="font-display text-3xl leading-snug sm:text-4xl">{exercise.text}</h1>
        {exercise.ipa && (
          <p className="text-lg text-ink-soft">
            <span className="mr-2 text-xs font-medium uppercase tracking-wide">IPA</span>
            {exercise.ipa}
          </p>
        )}
        {exercise.description && <p className="max-w-2xl text-ink-soft">{exercise.description}</p>}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <DifficultyBadge level={exercise.difficulty} />
          <PhonemeTags phonemes={exercise.target_phonemes} />
        </div>
      </header>

      <section aria-labelledby="listen-heading" className="space-y-3">
        <h2 id="listen-heading" className="text-lg font-semibold">
          1. Listen
        </h2>
        <ReferencePlayer exercise={exercise} />
      </section>

      <section aria-labelledby="record-heading" className="space-y-3">
        <h2 id="record-heading" className="text-lg font-semibold">
          2. Record yourself
        </h2>
        <RecorderControls
          supported={recorder.supported}
          status={recorder.status}
          error={recorder.error}
          elapsedSeconds={recorder.elapsedSeconds}
          maxSeconds={recorder.maxSeconds}
          audioUrl={recorder.recording?.url ?? null}
          stream={recorder.stream}
          submitting={analysis.status === "loading"}
          onStart={() => {
            setAnalysis({ status: "idle" });
            void recorder.start();
          }}
          onStop={recorder.stop}
          onReset={handleRetry}
          onSubmit={() => void handleSubmit()}
        />
        {analysis.status === "error" && (
          <ErrorBlock message={analysis.message} onRetry={() => void handleSubmit()} />
        )}
      </section>

      {analysis.status === "success" && (
        <ResultsPanel result={analysis.result} referenceText={exercise.text} onRetry={handleRetry} />
      )}
    </article>
  );
}