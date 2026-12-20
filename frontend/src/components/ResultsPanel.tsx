    "use client";

import { useEffect, useMemo, useRef } from "react";
import { alignWords } from "@/lib/alignWords";
import type { AnalysisResult, RetryReason } from "@/lib/types";
import { WordComparison } from "./WordComparison";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";


const REASON_TEXT: Record<RetryReason, string> = {
  no_speech_recognized: "No speech was recognized in the recording.",
  low_recognition_confidence: "The recognizer wasn’t confident about what it heard.",
  low_text_similarity: "What was recognized was very different from the reference text.",
};

function Stat({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="rounded-lg border border-line p-4">
      <dt className="text-sm text-ink-soft">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tabular-nums">
        {value}
        <span className="mt-1 block text-xs font-normal text-ink-soft">{hint}</span>
      </dd>
    </div>
  );
}

interface ResultsPanelProps {
  result: AnalysisResult;
  referenceText: string;
  onRetry: () => void;
}

export function ResultsPanel({ result, referenceText, onRetry }: ResultsPanelProps) {
  const { user } = useAuth();
  const headingRef = useRef<HTMLHeadingElement>(null);

  // Move focus to the results so keyboard and screen-reader users land on them.
  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  const isRetry = result.status === "retry_required";
  const transcript = result.recognition.transcript;
  const textMatch = result.text_match;
  const metrics = result.speech_metrics;
  const assessment = result.pronunciation_assessment;

  const aligned = useMemo(
    () => (textMatch ? alignWords(textMatch.expected_words, textMatch.recognized_words) : []),
    [textMatch],
  );
  const matchedCount = aligned.filter((w) => w.status === "match").length;
  const expectedCount = aligned.filter((w) => w.status !== "extra").length;

  return (
    <section
      aria-labelledby="results-heading"
      className="space-y-8 rounded-xl border border-line bg-surface p-6 sm:p-8"
    >
      <h2
        id="results-heading"
        ref={headingRef}
        tabIndex={-1}
        className="font-display text-2xl outline-none"
      >
        {isRetry ? "Let’s try that again" : "Here’s what we heard"}
      </h2>

      {isRetry && (
        <div role="status" className="space-y-2 rounded-lg bg-warn-soft p-4 text-warn-ink">
          <p className="font-medium">{result.message}</p>
          <ul className="list-inside list-disc text-sm">
            {result.retry_reasons.map((reason) => (
              <li key={reason}>{REASON_TEXT[reason] ?? reason}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="grid gap-6 sm:grid-cols-2">
        <div>
          <dt className="text-sm text-ink-soft">Reference text</dt>
          <dd className="mt-1 font-display text-lg">{referenceText}</dd>
        </div>
        <div>
          <dt className="text-sm text-ink-soft">Recognized speech</dt>
          <dd className="mt-1 font-display text-lg">
            {transcript || <span className="text-ink-soft">Nothing was recognized.</span>}
          </dd>
        </div>
      </dl>

      {textMatch && (
        <div className="space-y-3">
          <h3 className="text-sm font-medium text-ink-soft">Word by word</h3>
          <WordComparison aligned={aligned} />
        </div>
      )}

      {textMatch && metrics && (
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat
            label="Text match"
            value={`${Math.round(textMatch.similarity)}%`}
            hint="Heard text vs. reference"
          />
          <Stat
            label="Words matched"
            value={`${matchedCount} of ${expectedCount}`}
            hint="In the right order"
          />
          <Stat
            label="Speech rate"
            value={`${metrics.words_per_second}`}
            hint="Words per second"
          />
          <Stat
            label="Pauses"
            value={`${metrics.pauses.length}`}
            hint={
              metrics.pauses.length > 0
                ? `Longest ${metrics.longest_pause_seconds} s`
                : `None over ${metrics.pause_threshold_seconds} s`
            }
          />
          {assessment.available && assessment.overall_score !== null && (
            <Stat
              label="Pronunciation score"
              value={`${Math.round(assessment.overall_score)}`}
              hint={assessment.provider ?? "Provider score"}
            />
          )}
        </dl>
      )}

      {!isRetry && (
        <p className="text-sm text-ink-soft">
          {result.message} Recognizer confidence was{" "}
          {Math.round(result.recognition.average_confidence * 100)}%, which says how sure the
          recognizer was, not how well you spoke.
        </p>
      )}

            {result.attempt_saved ? (
        <p className="text-sm text-ink-soft">
          Saved to{" "}
          <Link href="/progress" className="underline hover:text-ink">
            your progress
          </Link>
          .
        </p>
      ) : !user ? (
        <p className="text-sm text-ink-soft">
          <Link href="/signin" className="underline hover:text-ink">
            Sign in
          </Link>{" "}
          to save your attempts and track your progress.
        </p>
      ) : null}

      <button type="button" onClick={onRetry} className="btn btn-primary">
        Try again
      </button>
    </section>
  );
}