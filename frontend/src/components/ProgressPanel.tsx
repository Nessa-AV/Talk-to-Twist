"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { errorMessage, getProgress, isAbortError } from "@/lib/api";
import type { ProgressSummary } from "@/lib/types";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "./StatusBlocks";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: ProgressSummary };

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function ProgressPanel() {
  const { loading, user } = useAuth();

  if (loading) return <LoadingBlock label="Loading…" />;

  if (!user) {
    return (
      <div className="space-y-4 rounded-xl border border-line bg-surface p-6">
        <p>Sign in to save your attempts and see your progress.</p>
        <Link href="/signin?next=/progress" className="btn btn-primary">
          Sign in
        </Link>
      </div>
    );
  }

  return <ProgressData key={user.id} userId={user.id} />;
}

function ProgressData({ userId }: { userId: number }) {
  const [state, setState] = useState<State>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getProgress(controller.signal)
      .then((data) => setState({ status: "ready", data }))
      .catch((err) => {
        if (isAbortError(err)) return;
        setState({ status: "error", message: errorMessage(err) });
      });
    return () => controller.abort();
  }, [userId, attempt]);

  if (state.status === "loading") return <LoadingBlock label="Loading your progress…" />;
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

  const { totals, exercises, problem_words, phonemes, recent } = state.data;

  if (totals.attempts === 0) {
    return (
      <EmptyBlock title="No saved attempts yet">
        Record a tongue twister and submit it. Attempts the recognizer could read are saved here.
        <div className="mt-3">
          <Link href="/" className="btn btn-primary">
            Start practicing
          </Link>
        </div>
      </EmptyBlock>
    );
  }

  return (
    <div className="space-y-8">
      <dl className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-line bg-surface p-4">
          <dt className="text-sm text-ink-soft">Saved attempts</dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">{totals.attempts}</dd>
        </div>
        <div className="rounded-lg border border-line bg-surface p-4">
          <dt className="text-sm text-ink-soft">Average text match</dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">
            {totals.average_similarity !== null ? `${Math.round(totals.average_similarity)}%` : "–"}
          </dd>
        </div>
        <div className="rounded-lg border border-line bg-surface p-4">
          <dt className="text-sm text-ink-soft">Last practice</dt>
          <dd className="mt-1 text-2xl font-semibold">
            {totals.last_attempt_at ? formatDate(totals.last_attempt_at) : "–"}
          </dd>
        </div>
      </dl>

      <p className="text-sm text-ink-soft">
        “Text match” compares what the speech recognizer heard with the tongue twister. It is not a
        pronunciation score, and fast speech can be misheard even when you said it correctly.
      </p>

      <section aria-labelledby="words-heading" className="space-y-3">
        <h2 id="words-heading" className="text-lg font-semibold">
          Words the recognizer missed most
        </h2>
        {problem_words.length === 0 ? (
          <p className="text-sm text-ink-soft">Nothing yet. Every word was heard.</p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {problem_words.map((w) => (
              <li key={w.word} className="flex items-baseline justify-between rounded-lg border border-line bg-surface px-4 py-2">
                <span className="font-medium">{w.word}</span>
                <span className="text-sm text-ink-soft">
                  {w.times}× ({w.missing} not heard, {w.substituted} heard differently)
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {phonemes.length > 0 && (
        <section aria-labelledby="sounds-heading" className="space-y-3">
          <h2 id="sounds-heading" className="text-lg font-semibold">
            By target sound (lowest match first)
          </h2>
          <ul className="flex flex-wrap gap-2">
            {phonemes.map((p) => (
              <li key={p.symbol} className="rounded-lg border border-line bg-surface px-3 py-2 text-sm">
                <span className="font-medium">/{p.symbol}/</span>{" "}
                <span className="text-ink-soft">
                  {Math.round(p.average_similarity)}% over {p.attempts} attempts
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="exercises-heading" className="space-y-3">
        <h2 id="exercises-heading" className="text-lg font-semibold">
          By exercise
        </h2>
        <ul className="space-y-2">
          {exercises.map((e) => (
            <li key={e.exercise_id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3">
              <div>
                <p className="font-medium">{e.text}</p>
                <p className="text-sm text-ink-soft">
                  {e.attempts} attempts · average {Math.round(e.average_similarity)}% · best{" "}
                  {Math.round(e.best_similarity)}%
                </p>
              </div>
              <Link href={`/exercises/${e.exercise_id}`} className="btn btn-secondary py-1.5! text-sm!">
                Practice again
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="recent-heading" className="space-y-3">
        <h2 id="recent-heading" className="text-lg font-semibold">
          Recent attempts
        </h2>
        <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
          {recent.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-sm">
              <span className="min-w-0 flex-1 truncate">{r.text}</span>
              <span className="text-ink-soft">
                {formatDate(r.created_at)} · {Math.round(r.similarity)}% · {r.words_per_second} words/s
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}