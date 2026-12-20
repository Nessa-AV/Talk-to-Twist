"use client";

import { useState } from "react";
import { getReferenceAudioUrl } from "@/lib/api";
import type { Exercise } from "@/lib/types";
import { AudioPlayer } from "./AudioPlayer";

export function ReferencePlayer({ exercise }: { exercise: Exercise }) {
  const [failed, setFailed] = useState(false);
  const src = getReferenceAudioUrl(exercise);

  if (!src) {
    return (
      <p className="max-w-md rounded-lg border border-dashed border-line p-4 text-sm text-ink-soft">
        No reference recording has been uploaded for this exercise yet.
      </p>
    );
  }
  if (failed) {
    return (
      <p role="alert" className="max-w-md rounded-lg bg-danger-soft p-4 text-sm text-danger-ink">
        The reference recording couldn’t be loaded. Try reloading the page.
      </p>
    );
  }
  return (
    <AudioPlayer
      key={src}
      src={src}
      label="Reference pronunciation"
      allowSpeed
      onError={() => setFailed(true)}
    />
  );
}