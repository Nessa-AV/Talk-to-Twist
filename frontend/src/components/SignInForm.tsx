"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useAuth } from "@/context/AuthContext";
import {
  errorMessage,
  getAuthProviders,
  googleLoginUrl,
  isAbortError,
  loginWithEmail,
  registerWithEmail,
} from "@/lib/api";
import type { AuthProviders } from "@/lib/types";

const OAUTH_ERRORS: Record<string, string> = {
  google_failed: "Google sign-in didn’t complete. Please try again.",
  google_email_unverified: "Your Google account has no verified email address, so we can’t use it.",
};

type ProvidersState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; providers: AuthProviders };

function safeNext(raw: string | null): string {
  return raw && raw.startsWith("/") && !raw.startsWith("//") && !raw.includes("\\") ? raw : "/";
}

export function SignInForm({ initialMode = "signin" }: { initialMode?: "signin" | "signup" }) {
  const params = useSearchParams();
  const router = useRouter();
  const { user, loading, setUser } = useAuth();

  const next = safeNext(params.get("next"));
  const oauthError = OAUTH_ERRORS[params.get("error") ?? ""] ?? null;

  const [providersState, setProvidersState] = useState<ProvidersState>({ status: "loading" });
  const [providersAttempt, setProvidersAttempt] = useState(0);
  const [showEmail, setShowEmail] = useState(false);
  const [mode, setMode] = useState<"signin" | "signup">(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [googleError, setGoogleError] = useState(false);

  const emailInputRef = useRef<HTMLInputElement>(null);

  // Ask the backend which sign-in methods are really configured.
  useEffect(() => {
    const controller = new AbortController();
    getAuthProviders(controller.signal)
      .then((providers) => setProvidersState({ status: "ready", providers }))
      .catch((err) => {
        if (controller.signal.aborted || isAbortError(err)) return;
        setProvidersState({ status: "error" });
      });
    return () => controller.abort();
  }, [providersAttempt]);

  // Already signed in: go where the user was heading.
  useEffect(() => {
    if (!loading && user) router.replace(next);
  }, [loading, user, next, router]);

  // The "Continue with email" button disappears when the form opens,
  // so move keyboard focus to the first field.
  useEffect(() => {
    if (showEmail) emailInputRef.current?.focus();
  }, [showEmail]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response =
        mode === "signin"
          ? await loginWithEmail(email, password)
          : await registerWithEmail(email, password, name);
      setUser(response.user);
      router.replace(next);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function retryProviders() {
    setProvidersState({ status: "loading" });
    setProvidersAttempt((n) => n + 1);
  }

  function handleGoogleClick() {
    setGoogleError(false);
    if (providersState.status === "ready" && providersState.providers.google === true) {
      window.location.assign(googleLoginUrl(next));
      return;
    }

    setGoogleError(true);
    if (
      process.env.NODE_ENV === "development" &&
      providersState.status === "ready" &&
      providersState.providers.google === false
    ) {
      console.warn("/api/auth/providers reported google:false");
    }
  }

  const providersReady = providersState.status === "ready";
  const emailEnabled = providersState.status === "ready" && providersState.providers.email === true;

  return (
    <div className="space-y-6">
      {oauthError && (
        <p role="alert" className="rounded-lg bg-danger-soft p-4 text-danger-ink">
          {oauthError}
        </p>
      )}

      {providersState.status === "error" && (
        <div role="alert" className="space-y-3 rounded-lg bg-danger-soft p-4 text-danger-ink">
          <p>We can’t reach the server, so sign-in isn’t available right now.</p>
          <button type="button" onClick={retryProviders} className="btn btn-secondary">
            Try again
          </button>
        </div>
      )}

      <div className="space-y-3">
        <button type="button" onClick={handleGoogleClick} className="btn btn-secondary w-full">
          Continue with Google
        </button>
        {googleError && (
          <p role="alert" className="text-sm text-danger-ink">
            Google sign-in isn&apos;t available right now.
          </p>
        )}
      </div>

      <div className="flex items-center gap-3 text-xs font-medium tracking-wide text-ink-soft">
        <span aria-hidden="true" className="h-px flex-1 bg-line" />
        <span>OR CONTINUE WITH EMAIL</span>
        <span aria-hidden="true" className="h-px flex-1 bg-line" />
      </div>

      {!showEmail && (
        <div className="space-y-3">
          <button
            type="button"
            onClick={() => setShowEmail(true)}
            disabled={!emailEnabled}
            className="btn btn-secondary w-full"
          >
            Continue with email
          </button>
          {providersReady && !emailEnabled && (
            <p role="status" className="text-sm text-ink-soft">
              Email sign-in is unavailable right now.
            </p>
          )}
        </div>
      )}

      {showEmail && emailEnabled && (
        <form onSubmit={handleSubmit} className="space-y-4 rounded-xl border border-line bg-surface p-5">
          <div role="group" aria-label="Email account" className="flex gap-2">
            <button type="button" className="chip" aria-pressed={mode === "signin"} onClick={() => setMode("signin")}>
              Sign in
            </button>
            <button type="button" className="chip" aria-pressed={mode === "signup"} onClick={() => setMode("signup")}>
              Create account
            </button>
          </div>

          {mode === "signup" && (
            <div className="space-y-1">
              <label htmlFor="name" className="text-sm font-medium">
                Name <span className="font-normal text-ink-soft">(optional)</span>
              </label>
              <input
                id="name"
                type="text"
                autoComplete="name"
                maxLength={50}
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-lg border border-line px-3 py-2"
              />
            </div>
          )}

          <div className="space-y-1">
            <label htmlFor="email" className="text-sm font-medium">
              Email
            </label>
            <input
              id="email"
              ref={emailInputRef}
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-line px-3 py-2"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="password" className="text-sm font-medium">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={mode === "signup" ? 10 : undefined}
              maxLength={128}
              autoComplete={mode === "signup" ? "new-password" : "current-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-line px-3 py-2"
            />
            {mode === "signup" && <p className="text-xs text-ink-soft">At least 10 characters.</p>}
          </div>

          {error && (
            <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger-ink">
              {error}
            </p>
          )}

          <button type="submit" disabled={busy} className="btn btn-primary w-full">
            {busy ? "Please wait…" : mode === "signin" ? "Sign in" : "Create account"}
          </button>
        </form>
      )}

      <p className="text-center text-sm text-ink-soft">
        {mode === "signin" ? (
          <>
            New to Talk to Twist?{" "}
            <Link href={`/signup?next=${encodeURIComponent(next)}`} className="underline hover:text-ink">
              Create an account
            </Link>
          </>
        ) : (
          <>
            Already have an account?{" "}
            <Link href={`/signin?next=${encodeURIComponent(next)}`} className="underline hover:text-ink">
              Sign in
            </Link>
          </>
        )}
      </p>

      <p className="text-sm text-ink-soft">
        By continuing you agree to the{" "}
        <Link href="/privacy" className="underline hover:text-ink">
          Privacy Policy
        </Link>
        . You can practice without an account; signing in only saves your progress.
      </p>
    </div>
  );
}