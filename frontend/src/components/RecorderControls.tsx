import type { RecorderError, RecorderStatus } from "@/hooks/useAudioRecorder";
import { AudioPlayer } from "./AudioPlayer";
import { LiveWaveform } from "./LiveWaveform";

interface RecorderControlsProps {
  supported: boolean | null;
  status: RecorderStatus;
  error: RecorderError | null;
  elapsedSeconds: number;
  maxSeconds: number;
  audioUrl: string | null;
  stream: MediaStream | null;
  submitting: boolean;
  onStart: () => void;
  onStop: () => void;
  onReset: () => void;
  onSubmit: () => void;
}

const STATUS_TEXT: Record<RecorderStatus, string> = {
  idle: "Ready to record.",
  requesting: "Waiting for microphone permission…",
  recording: "Recording. Press Stop when you finish.",
  recorded: "Recording finished. Listen back, then submit it.",
  error: "Couldn’t record.",
};

function formatClock(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function MicIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  );
}

export function RecorderControls({
  supported,
  status,
  error,
  elapsedSeconds,
  maxSeconds,
  audioUrl,
  stream,
  submitting,
  onStart,
  onStop,
  onReset,
  onSubmit,
}: RecorderControlsProps) {
  if (supported === false) {
    return (
      <div role="alert" className="space-y-2 rounded-xl bg-danger-soft p-6 text-danger-ink">
        <p className="font-medium">This browser can’t record audio.</p>
        <p className="text-sm">
          Use a current version of Chrome, Edge, Firefox or Safari, and open this app at
          http://localhost or over https://. Browsers block the microphone on plain http:// addresses.
        </p>
      </div>
    );
  }

  const isRecording = status === "recording";
  const showTimer = isRecording || status === "recorded";

  // One button keeps keyboard focus while its role changes (start -> stop -> submit).
  let label = status === "error" ? "Try again" : "Start recording";
  let onClick = onStart;
  let variant = "btn-primary";
  let disabled = supported !== true;
  let showMic = true;

  if (status === "requesting") {
    label = "Waiting for microphone…";
    disabled = true;
  } else if (status === "recording") {
    label = "Stop recording";
    onClick = onStop;
    variant = "btn-dark";
    disabled = false;
    showMic = false;
  } else if (status === "recorded") {
    label = submitting ? "Analyzing…" : "Submit for analysis";
    onClick = onSubmit;
    disabled = submitting;
    showMic = false;
  }

  return (
    <div className="space-y-5 rounded-xl border border-line bg-surface p-6 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p aria-live="polite" className="flex items-center gap-2 text-ink-soft">
          {isRecording && (
            <span
              aria-hidden="true"
              className="h-2.5 w-2.5 rounded-full bg-danger-ink motion-safe:animate-pulse"
            />
          )}
          {STATUS_TEXT[status]}
        </p>
        {showTimer && (
          <p role="timer" className="text-2xl font-semibold tabular-nums">
            {formatClock(elapsedSeconds)}{" "}
            <span className="text-base font-normal text-ink-soft">/ {formatClock(maxSeconds)}</span>
          </p>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-lg bg-danger-soft p-4 text-danger-ink">
          {error.message}
        </div>
      )}

      {isRecording && (
        <div className="max-w-md rounded-xl border border-line bg-paper px-3 py-1">
          <LiveWaveform stream={stream} />
        </div>
      )}

      {audioUrl && status === "recorded" && (
        <AudioPlayer
          key={audioUrl}
          src={audioUrl}
          label="Your recording"
          durationHint={elapsedSeconds}
        />
      )}

      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={onClick} disabled={disabled} className={`btn ${variant}`}>
          {showMic && <MicIcon />}
          {label}
        </button>
        {status === "recorded" && (
          <button type="button" onClick={onReset} disabled={submitting} className="btn btn-secondary">
            Record again
          </button>
        )}
      </div>

      <p className="text-sm text-ink-soft">
        Your browser asks for microphone access only when you press Start. Recordings are analyzed and
        then discarded by the server.
      </p>
    </div>
  );
}