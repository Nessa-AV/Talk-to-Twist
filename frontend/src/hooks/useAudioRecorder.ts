import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

export type RecorderStatus = "idle" | "requesting" | "recording" | "recorded" | "error";

export interface RecorderError {
  kind: "unsupported" | "denied" | "no-device" | "busy" | "unknown";
  message: string;
}

export interface FinishedRecording {
  blob: Blob;
  url: string; // object URL for playback
}

const MIME_CANDIDATES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4", // Safari
];

function browserSupportsRecording(): boolean {
  return (
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof MediaRecorder !== "undefined"
  );
}

const subscribeNothing = () => () => {};

function pickMimeType(): string | undefined {
  return MIME_CANDIDATES.find((type) => MediaRecorder.isTypeSupported(type));
}

function toRecorderError(err: unknown): RecorderError {
  const name = err instanceof DOMException || err instanceof Error ? err.name : "";
  switch (name) {
    case "NotAllowedError":
    case "SecurityError":
      return {
        kind: "denied",
        message:
          "Microphone access was blocked. Allow the microphone for this site in your browser settings, then try again.",
      };
    case "NotFoundError":
    case "OverconstrainedError":
      return { kind: "no-device", message: "No microphone was found. Connect one and try again." };
    case "NotReadableError":
    case "AbortError":
      return {
        kind: "busy",
        message: "The microphone is being used by another app or tab. Close it and try again.",
      };
    case "NotSupportedError":
      return {
        kind: "unsupported",
        message: "This browser can’t record audio in a supported format.",
      };
    default:
      return {
        kind: "unknown",
        message: "Something went wrong while starting the recording. Please try again.",
      };
  }
}

/**
 * Browser microphone recording with MediaRecorder.
 * Microphone permission is requested only when start() is called.
 */
export function useAudioRecorder(maxSeconds = 25) {
  // null on the server / during hydration, then true or false in the browser.
  const supported = useSyncExternalStore<boolean | null>(
    subscribeNothing,
    browserSupportsRecording,
    () => null,
  );

  const [status, setStatus] = useState<RecorderStatus>("idle");
  const [error, setError] = useState<RecorderError | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [recording, setRecording] = useState<FinishedRecording | null>(null);
  const [activeStream, setActiveStream] = useState<MediaStream | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const startedAtRef = useRef(0);
  const urlRef = useRef<string | null>(null);
  const requestIdRef = useRef(0);
  const mountedRef = useRef(false);
  const recorderFailedRef = useRef(false);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const releaseStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null; // turns the browser's "mic in use" indicator off
    if (mountedRef.current) setActiveStream(null);
  }, []);

  const discardRecording = useCallback(() => {
    if (urlRef.current) {
      URL.revokeObjectURL(urlRef.current);
      urlRef.current = null;
    }
    setRecording(null);
  }, []);

  const stop = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === "inactive") return;
    try {
      recorder.stop();
    } catch (err) {
      recorderFailedRef.current = true;
      clearTimer();
      releaseStream();
      setError(toRecorderError(err));
      setStatus("error");
    }
  }, [clearTimer, releaseStream]);

  const start = useCallback(async () => {
    if (!browserSupportsRecording()) {
      setError({
        kind: "unsupported",
        message: "This browser can’t record audio.",
      });
      setStatus("error");
      return;
    }

    const requestId = ++requestIdRef.current;
    discardRecording();
    setError(null);
    setElapsedSeconds(0);
    setStatus("requesting");

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      if (requestId !== requestIdRef.current || !mountedRef.current) return;
      setError(toRecorderError(err));
      setStatus("error");
      return;
    }

    if (requestId !== requestIdRef.current || !mountedRef.current) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }

    streamRef.current = stream;
    chunksRef.current = [];

    let recorder: MediaRecorder;
    try {
      const mimeType = pickMimeType();
      recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
    } catch (err) {
      releaseStream();
      setError(toRecorderError(err));
      setStatus("error");
      return;
    }

    recorderFailedRef.current = false;
    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunksRef.current.push(event.data);
    };
    recorder.onerror = () => {
      recorderFailedRef.current = true;
      clearTimer();
      releaseStream();
      if (!mountedRef.current) return;
      setError({ kind: "unknown", message: "The recording was interrupted. Please try again." });
      setStatus("error");
    };
    recorder.onstop = () => {
      clearTimer();
      releaseStream();
      if (!mountedRef.current || recorderFailedRef.current) {
        chunksRef.current = [];
        return;
      }
      setElapsedSeconds(Math.min(maxSeconds, (Date.now() - startedAtRef.current) / 1000));

      const type = recorder.mimeType || chunksRef.current[0]?.type || "audio/webm";
      const blob = new Blob(chunksRef.current, { type });
      chunksRef.current = [];

      if (blob.size === 0) {
        setError({ kind: "unknown", message: "Nothing was recorded. Please try again." });
        setStatus("error");
        return;
      }
      const url = URL.createObjectURL(blob);
      urlRef.current = url;
      setRecording({ blob, url });
      setStatus("recorded");
    };

    recorderRef.current = recorder;
    try {
      recorder.start();
    } catch (err) {
      recorderRef.current = null;
      recorder.ondataavailable = null;
      recorder.onerror = null;
      recorder.onstop = null;
      releaseStream();
      setError(toRecorderError(err));
      setStatus("error");
      return;
    }
    startedAtRef.current = Date.now();
    setActiveStream(stream);
    setStatus("recording");

    timerRef.current = window.setInterval(() => {
      const seconds = (Date.now() - startedAtRef.current) / 1000;
      if (seconds >= maxSeconds) {
        setElapsedSeconds(maxSeconds);
        stop(); // auto-stop at the limit
        return;
      }
      setElapsedSeconds(seconds);
    }, 200);
  }, [clearTimer, discardRecording, maxSeconds, releaseStream, stop]);

  const reset = useCallback(() => {
    requestIdRef.current += 1;
    clearTimer();
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.ondataavailable = null;
      recorder.onerror = null;
      recorder.onstop = null;
      recorder.stop();
    }
    releaseStream();
    discardRecording();
    setError(null);
    setElapsedSeconds(0);
    setStatus("idle");
  }, [clearTimer, discardRecording, releaseStream]);

  // Release the microphone and the object URL if the component unmounts.
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      requestIdRef.current += 1;
      clearTimer();
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") {
        recorder.ondataavailable = null;
        recorder.onerror = null;
        recorder.onstop = null;
        recorder.stop();
      }
      releaseStream();
      if (urlRef.current) URL.revokeObjectURL(urlRef.current);
    };
  }, [clearTimer, releaseStream]);

  return {
    supported,
    status,
    error,
    elapsedSeconds,
    maxSeconds,
    recording,
    stream: activeStream,
    start,
    stop,
    reset,
  };
}