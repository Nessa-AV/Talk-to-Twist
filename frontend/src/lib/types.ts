// Mirrors the Flask API responses (see backend README).

export interface Exercise {
  id: number;
  text: string;
  ipa: string;
  difficulty: number; // 1-5
  description: string | null;
  target_phonemes: string[];
  has_audio: boolean;
  audio_url: string | null; // e.g. "/api/exercises/3/audio"
  created_at: string;
  updated_at: string;
}

export interface ExerciseListResponse {
  exercises: Exercise[];
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}

export type AnalysisStatus = "ok" | "retry_required";

export type RetryReason =
  | "no_speech_recognized"
  | "low_recognition_confidence"
  | "low_text_similarity";

export interface RecognizedWord {
  word: string;
  start: number;
  end: number;
  confidence: number;
}

export interface Recognition {
  engine: string;
  transcript: string;
  average_confidence: number;
  min_word_confidence: number;
  words: RecognizedWord[];
}

export interface SubstitutedWord {
  expected: string;
  recognized: string;
}

export interface TextMatch {
  validator: string;
  similarity: number; // 0-100
  word_match_ratio: number; // 0-1
  expected_words: string[];
  recognized_words: string[];
  missing_words: string[];
  substituted_words: SubstitutedWord[];
  extra_words: string[];
}

export interface PauseInfo {
  after_word: string;
  before_word: string;
  gap_seconds: number;
}

export interface SpeechMetrics {
  word_count: number;
  speaking_duration_seconds: number;
  words_per_second: number;
  pause_threshold_seconds: number;
  pauses: PauseInfo[];
  longest_pause_seconds: number;
}

export interface PronunciationAssessment {
  available: boolean;
  provider: string | null;
  overall_score: number | null;
  details: Record<string, unknown> | null;
}

export interface AnalysisResult {
  status: AnalysisStatus;
  retry_reasons: RetryReason[];
  message: string;
  exercise_id: number;
  recording_duration_seconds: number;
  recognition: Recognition;
  attempt_saved: boolean;
  text_match: TextMatch | null; // null when nothing was recognized
  speech_metrics: SpeechMetrics | null; // null when nothing was recognized
  pronunciation_assessment: PronunciationAssessment;
}






export interface AuthUser {
  id: number;
  email: string;
  email_verified: boolean;
  display_name: string;
  has_password: boolean;
  providers: string[]; // e.g. ["google"]
  created_at: string;
}

export interface AuthProviders {
  google: boolean;
  email: boolean;
}

export interface ProgressSummary {
  totals: {
    attempts: number;
    average_similarity: number | null;
    last_attempt_at: string | null;
  };
  exercises: {
    exercise_id: number;
    text: string;
    attempts: number;
    average_similarity: number;
    best_similarity: number;
    last_attempt_at: string;
  }[];
  problem_words: { word: string; times: number; missing: number; substituted: number }[];
  phonemes: { symbol: string; attempts: number; average_similarity: number }[];
  recent: {
    id: number;
    exercise_id: number;
    text: string;
    created_at: string;
    similarity: number;
    words_per_second: number;
  }[];
}