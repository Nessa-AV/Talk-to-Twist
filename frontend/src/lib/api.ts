// All HTTP communication with the Flask backend lives here.
// UI components never call fetch() directly.
import type {
  AnalysisResult,
  AuthProviders,
  AuthUser,
  Exercise,
  ExerciseListResponse,
  ProgressSummary,
} from "./types";

// Empty (default) = same origin; Next.js forwards /api/* to the backend.
const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/$/, "");

export class ApiRequestError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
  }
}

export function isAbortError(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

export function errorMessage(err: unknown): string {
  return err instanceof ApiRequestError
    ? err.message
    : "Something went wrong. Please try again.";
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function isExercise(value: unknown): value is Exercise {
  return (
    isRecord(value) &&
    Number.isInteger(value.id) &&
    typeof value.text === "string" &&
    typeof value.ipa === "string" &&
    Number.isInteger(value.difficulty) &&
    (typeof value.description === "string" || value.description === null) &&
    isStringArray(value.target_phonemes) &&
    typeof value.has_audio === "boolean" &&
    (typeof value.audio_url === "string" || value.audio_url === null) &&
    typeof value.created_at === "string" &&
    typeof value.updated_at === "string"
  );
}

function isExerciseListResponse(value: unknown): value is ExerciseListResponse {
  return (
    isRecord(value) &&
    Array.isArray(value.exercises) &&
    value.exercises.every(isExercise)
  );
}

function isAnalysisResult(value: unknown): value is AnalysisResult {
  if (!isRecord(value) || !isRecord(value.recognition)) return false;
  const recognition = value.recognition;
  const retryReasons = [
    "no_speech_recognized",
    "low_recognition_confidence",
    "low_text_similarity",
  ];
  const isTextMatch = (match: unknown): boolean => {
    if (match === null) return true;
    return (
      isRecord(match) &&
      typeof match.validator === "string" &&
      typeof match.similarity === "number" &&
      typeof match.word_match_ratio === "number" &&
      isStringArray(match.expected_words) &&
      isStringArray(match.recognized_words) &&
      isStringArray(match.missing_words) &&
      isStringArray(match.extra_words) &&
      Array.isArray(match.substituted_words) &&
      match.substituted_words.every(
        (word) =>
          isRecord(word) &&
          typeof word.expected === "string" &&
          typeof word.recognized === "string",
      )
    );
  };
  const isSpeechMetrics = (metrics: unknown): boolean => {
    if (metrics === null) return true;
    return (
      isRecord(metrics) &&
      typeof metrics.word_count === "number" &&
      typeof metrics.speaking_duration_seconds === "number" &&
      typeof metrics.words_per_second === "number" &&
      typeof metrics.pause_threshold_seconds === "number" &&
      typeof metrics.longest_pause_seconds === "number" &&
      Array.isArray(metrics.pauses) &&
      metrics.pauses.every(
        (pause) =>
          isRecord(pause) &&
          typeof pause.after_word === "string" &&
          typeof pause.before_word === "string" &&
          typeof pause.gap_seconds === "number",
      )
    );
  };
  const assessment = value.pronunciation_assessment;

  return (
    (value.status === "ok" || value.status === "retry_required") &&
    Array.isArray(value.retry_reasons) &&
    value.retry_reasons.every((reason) => retryReasons.includes(String(reason))) &&
    typeof value.message === "string" &&
    Number.isInteger(value.exercise_id) &&
    typeof value.recording_duration_seconds === "number" &&
    typeof recognition.engine === "string" &&
    typeof recognition.transcript === "string" &&
    typeof recognition.average_confidence === "number" &&
    typeof recognition.min_word_confidence === "number" &&
    Array.isArray(recognition.words) &&
    recognition.words.every(
      (word) =>
        isRecord(word) &&
        typeof word.word === "string" &&
        typeof word.start === "number" &&
        typeof word.end === "number" &&
        typeof word.confidence === "number",
    ) &&
    isTextMatch(value.text_match) &&
    isSpeechMetrics(value.speech_metrics) &&
    isRecord(assessment) &&
    typeof assessment.available === "boolean" &&
    (typeof assessment.provider === "string" || assessment.provider === null) &&
    (typeof assessment.overall_score === "number" || assessment.overall_score === null) &&
    (isRecord(assessment.details) || assessment.details === null)
  );
}

function invalidResponse(): ApiRequestError {
  return new ApiRequestError(
    "The server returned an invalid response. Please try again.",
    502,
    "invalid_response",
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), { cache: "no-store", ...init });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new ApiRequestError(
      "Can’t reach the server. Check that the backend is running.",
      0,
      "network_error",
    );
  }

  if (!response.ok) {
    let code = "http_error";
    let message = `The request failed (status ${response.status}).`;
    try {
      const body: unknown = await response.json();
      if (
        isRecord(body) &&
        isRecord(body.error) &&
        typeof body.error.code === "string" &&
        typeof body.error.message === "string"
      ) {
        code = body.error.code;
        message = body.error.message;
      }
    } catch {
      // Response was not JSON; keep the generic message.
    }
    throw new ApiRequestError(message, response.status, code);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw invalidResponse();
  }
}

export function getExercises(
  filters?: { phoneme?: string; difficulty?: number },
  signal?: AbortSignal,
): Promise<ExerciseListResponse> {
  const params = new URLSearchParams();
  if (filters?.phoneme) params.set("phoneme", filters.phoneme);
  if (filters?.difficulty !== undefined) params.set("difficulty", String(filters.difficulty));
  const query = params.toString();
  return request<unknown>(`/api/exercises${query ? `?${query}` : ""}`, { signal }).then((response) => {
    if (!isExerciseListResponse(response)) {
      throw invalidResponse();
    }
    return response;
  });
}

export function getExercise(id: number, signal?: AbortSignal): Promise<Exercise> {
  return request<unknown>(`/api/exercises/${id}`, { signal }).then((exercise) => {
    if (!isExercise(exercise)) throw invalidResponse();
    return exercise;
  });
}

/** Full URL for the reference MP3, or null if the exercise has none. */
export function getReferenceAudioUrl(exercise: Exercise): string | null {
  return exercise.audio_url ? apiUrl(exercise.audio_url) : null;
}

function extensionForMime(mime: string): string {
  switch (mime.split(";")[0].trim().toLowerCase()) {
    case "audio/ogg":
      return ".ogg";
    case "audio/mp4":
    case "video/mp4":
      return ".mp4";
    case "audio/wav":
    case "audio/x-wav":
    case "audio/wave":
      return ".wav";
    case "audio/x-m4a":
      return ".m4a";
    default:
      return ".webm"; // Chrome, Edge, Firefox
  }
}

/** POST /api/analyze: multipart form with `exercise_id` and `audio`. */
export function analyzeRecording(
  exerciseId: number,
  audio: Blob,
  signal?: AbortSignal,
): Promise<AnalysisResult> {
  const form = new FormData();
  form.append("exercise_id", String(exerciseId));
  form.append("audio", audio, `recording${extensionForMime(audio.type)}`);
  // Do not set Content-Type: the browser adds the multipart boundary.
  return request<unknown>("/api/analyze", { method: "POST", body: form, signal }).then((result) => {
    if (!isAnalysisResult(result)) throw invalidResponse();
    return result;
  });
}

// ---------------------------------------------------------------------------
// Accounts. Cookies are same-origin, so keep NEXT_PUBLIC_API_BASE_URL empty.
// ---------------------------------------------------------------------------

function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

export function getAuthProviders(signal?: AbortSignal): Promise<AuthProviders> {
  return request<AuthProviders>("/api/auth/providers", { signal });
}

/** Always succeeds: user is null for guests. */
export function getMe(signal?: AbortSignal): Promise<{ user: AuthUser | null }> {
  return request<{ user: AuthUser | null }>("/api/me", { signal });
}

export function registerWithEmail(
  email: string,
  password: string,
  displayName: string,
): Promise<{ user: AuthUser }> {
  return request("/api/auth/register", jsonInit("POST", { email, password, display_name: displayName }));
}

export function loginWithEmail(email: string, password: string): Promise<{ user: AuthUser }> {
  return request("/api/auth/login", jsonInit("POST", { email, password }));
}

export function logout(): Promise<{ ok: boolean }> {
  return request("/api/auth/logout", jsonInit("POST"));
}

export function updateDisplayName(displayName: string): Promise<{ user: AuthUser }> {
  return request("/api/me", jsonInit("PATCH", { display_name: displayName }));
}

export function deleteAccount(password?: string): Promise<{ deleted: boolean }> {
  return request("/api/me", jsonInit("DELETE", { confirmation: "DELETE", password }));
}

export function getProgress(signal?: AbortSignal): Promise<ProgressSummary> {
  return request<ProgressSummary>("/api/me/progress", { signal });
}

export function resetProgress(): Promise<{ ok: boolean }> {
  return request("/api/me/progress", jsonInit("DELETE"));
}

/** Google sign-in is a full-page navigation (not fetch), so we only build the URL. */
export function googleLoginUrl(next: string): string {
  return apiUrl(`/api/auth/google/login?next=${encodeURIComponent(next)}`);
}

export const EXPORT_URL = apiUrl("/api/me/export");