"use client";

import { useEffect, useRef, useState, type ChangeEvent, type CSSProperties } from "react";

// Only one player should sound at a time.
let activeAudio: HTMLAudioElement | null = null;

interface AudioPlayerProps {
  src: string;
  /** Accessible name, e.g. "Reference pronunciation". */
  label: string;
  /** Show the 1× / 0.75× / 0.5× speed button (useful for the reference recording). */
  allowSpeed?: boolean;
  /** Seconds. Used when the browser can't read the duration (MediaRecorder files). */
  durationHint?: number;
  onError?: () => void;
}

const SPEEDS = [1, 0.75, 0.5];

function formatTime(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function PlayIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z" />
    </svg>
  );
}

function PauseIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <rect x="6" y="5" width="4" height="14" rx="1" />
      <rect x="14" y="5" width="4" height="14" rx="1" />
    </svg>
  );
}

export function AudioPlayer({ src, label, allowSpeed = false, durationHint, onError }: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [mediaDuration, setMediaDuration] = useState(0);
  const [speedIndex, setSpeedIndex] = useState(0);

  const hasMediaDuration = Number.isFinite(mediaDuration) && mediaDuration > 0;
  const duration = hasMediaDuration ? mediaDuration : (durationHint ?? 0);
  const progress = duration > 0 ? Math.min(100, (currentTime / duration) * 100) : 0;
  const speed = SPEEDS[speedIndex];

  // Smooth progress while playing.
  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    const tick = () => {
      const audio = audioRef.current;
      if (audio) setCurrentTime(audio.currentTime);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  useEffect(() => {
    const audio = audioRef.current;
    return () => {
      if (audio && activeAudio === audio) activeAudio = null;
    };
  }, []);

  async function togglePlay() {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) {
      if (activeAudio && activeAudio !== audio) activeAudio.pause();
      activeAudio = audio;
      try {
        await audio.play();
      } catch {
        onError?.();
      }
    } else {
      audio.pause();
    }
  }

  function seek(event: ChangeEvent<HTMLInputElement>) {
    const audio = audioRef.current;
    if (!audio) return;
    const time = Number(event.target.value);
    audio.currentTime = time;
    setCurrentTime(time);
  }

  function cycleSpeed() {
    const audio = audioRef.current;
    const next = (speedIndex + 1) % SPEEDS.length;
    setSpeedIndex(next);
    if (audio) audio.playbackRate = SPEEDS[next];
  }

  function handleLoadedMetadata() {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.duration === Infinity) {
      // Files made by MediaRecorder often report an infinite duration in Chrome.
      // Seeking to the far end makes the browser compute the real one.
      audio.currentTime = 1e101;
      const fix = () => {
        audio.removeEventListener("timeupdate", fix);
        audio.currentTime = 0;
        setMediaDuration(audio.duration);
      };
      audio.addEventListener("timeupdate", fix);
    } else {
      setMediaDuration(audio.duration);
    }
  }

  return (
    <div className="flex w-full max-w-md items-center gap-3 rounded-xl border border-line bg-surface px-3 py-2.5">
      <audio
        ref={audioRef}
        src={src}
        preload="metadata"
        onLoadedMetadata={handleLoadedMetadata}
        onDurationChange={(e) => setMediaDuration(e.currentTarget.duration)}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={(e) => {
          setPlaying(false);
          setCurrentTime(0);
          e.currentTarget.currentTime = 0;
        }}
        onError={() => onError?.()}
      />

      <button
        type="button"
        onClick={() => void togglePlay()}
        aria-label={playing ? `Pause: ${label}` : `Play: ${label}`}
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent text-ink transition-colors hover:bg-[#2fae1e]"
      >
        {playing ? <PauseIcon /> : <PlayIcon />}
      </button>

      <div className="min-w-0 flex-1 space-y-1.5">
        <input
          type="range"
          className="player-range"
          min={0}
          max={duration || 1}
          step={0.01}
          value={Math.min(currentTime, duration || 1)}
          disabled={duration === 0}
          onChange={seek}
          aria-label={`${label}: position`}
          aria-valuetext={`${formatTime(currentTime)} of ${duration > 0 ? formatTime(duration) : "unknown"}`}
          style={{ "--progress": `${progress}%` } as CSSProperties}
        />
        <div className="flex justify-between text-xs tabular-nums text-ink-soft">
          <span>{formatTime(currentTime)}</span>
          <span>{duration > 0 ? formatTime(duration) : "–:––"}</span>
        </div>
      </div>

      {allowSpeed && (
        <button
          type="button"
          onClick={cycleSpeed}
          aria-label={`Playback speed ${speed}×. Press to change`}
          className="chip shrink-0 px-2! py-1! text-xs tabular-nums"
        >
          {speed}×
        </button>
      )}
    </div>
  );
}