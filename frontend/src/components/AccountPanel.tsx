"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useAuth } from "@/context/AuthContext";
import {
  deleteAccount,
  errorMessage,
  EXPORT_URL,
  resetProgress,
  updateDisplayName,
} from "@/lib/api";
import type { AuthUser } from "@/lib/types";
import { LoadingBlock } from "./StatusBlocks";

const PROVIDER_LABELS: Record<string, string> = { google: "Google" };

function ProfileSection({ user, onUpdated }: { user: AuthUser; onUpdated: (u: AuthUser) => void }) {
  const [name, setName] = useState(user.display_name);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const methods = [
    ...user.providers.map((p) => PROVIDER_LABELS[p] ?? p),
    ...(user.has_password ? ["Email and password"] : []),
  ];

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const response = await updateDisplayName(name);
      onUpdated(response.user);
      setMessage({ ok: true, text: "Saved." });
    } catch (err) {
      setMessage({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="profile-heading" className="space-y-4 rounded-xl border border-line bg-surface p-6">
      <h2 id="profile-heading" className="text-lg font-semibold">
        Your details
      </h2>
      <dl className="grid gap-4 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-ink-soft">Email</dt>
          <dd className="mt-0.5 break-all">
            {user.email}{" "}
            <span className="text-ink-soft">({user.email_verified ? "verified" : "not verified"})</span>
          </dd>
        </div>
        <div>
          <dt className="text-ink-soft">Sign-in methods</dt>
          <dd className="mt-0.5">{methods.join(", ") || "None"}</dd>
        </div>
        <div>
          <dt className="text-ink-soft">Member since</dt>
          <dd className="mt-0.5">{new Date(user.created_at).toLocaleDateString()}</dd>
        </div>
      </dl>
      <form onSubmit={save} className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="display-name" className="text-sm font-medium">
            Display name
          </label>
          <input
            id="display-name"
            type="text"
            required
            maxLength={50}
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-lg border border-line px-3 py-2"
          />
        </div>
        <button type="submit" disabled={busy || name.trim() === user.display_name} className="btn btn-secondary">
          Save
        </button>
        {message && (
          <p role={message.ok ? "status" : "alert"} className={message.ok ? "text-sm text-accent-strong" : "text-sm text-danger-ink"}>
            {message.text}
          </p>
        )}
      </form>
    </section>
  );
}

function DataSection() {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function reset() {
    setBusy(true);
    setMessage(null);
    try {
      await resetProgress();
      setMessage({ ok: true, text: "Your progress was cleared." });
      setConfirming(false);
    } catch (err) {
      setMessage({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="data-heading" className="space-y-4 rounded-xl border border-line bg-surface p-6">
      <h2 id="data-heading" className="text-lg font-semibold">
        Your data
      </h2>
      <p className="text-sm text-ink-soft">
        We store your account details and practice results (scores, speed, pauses, and the words that
        weren’t recognized). We never store your recordings.
      </p>
      <div className="flex flex-wrap gap-3">
        <a href={EXPORT_URL} download className="btn btn-secondary">
          Download my data
        </a>
        {!confirming ? (
          <button type="button" className="btn btn-secondary" onClick={() => setConfirming(true)}>
            Clear my progress
          </button>
        ) : (
          <>
            <button type="button" className="btn btn-dark" disabled={busy} onClick={() => void reset()}>
              {busy ? "Clearing…" : "Yes, clear all progress"}
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </>
        )}
      </div>
      {message && (
        <p role={message.ok ? "status" : "alert"} className={message.ok ? "text-sm text-accent-strong" : "text-sm text-danger-ink"}>
          {message.text}
        </p>
      )}
    </section>
  );
}

function DeleteSection({ user, onDeleted }: { user: AuthUser; onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const [phrase, setPhrase] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function remove(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await deleteAccount(user.has_password ? password : undefined);
      onDeleted();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="delete-heading" className="space-y-4 rounded-xl border border-danger-ink/30 bg-surface p-6">
      <h2 id="delete-heading" className="text-lg font-semibold">
        Delete account
      </h2>
      <p className="text-sm text-ink-soft">
        This permanently deletes your account, sign-in methods and all progress. It can’t be undone.
      </p>
      {!open ? (
        <button type="button" className="btn btn-secondary border-danger-ink/40! text-danger-ink!" onClick={() => setOpen(true)}>
          Delete my account…
        </button>
      ) : (
        <form onSubmit={remove} className="space-y-3">
          <div className="space-y-1">
            <label htmlFor="delete-phrase" className="text-sm font-medium">
              Type DELETE to confirm
            </label>
            <input
              id="delete-phrase"
              type="text"
              autoComplete="off"
              value={phrase}
              onChange={(e) => setPhrase(e.target.value)}
              className="rounded-lg border border-line px-3 py-2"
            />
          </div>
          {user.has_password && (
            <div className="space-y-1">
              <label htmlFor="delete-password" className="text-sm font-medium">
                Your password
              </label>
              <input
                id="delete-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="rounded-lg border border-line px-3 py-2"
              />
            </div>
          )}
          {error && (
            <p role="alert" className="text-sm text-danger-ink">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={busy || phrase !== "DELETE" || (user.has_password && password === "")}
              className="btn btn-dark"
            >
              {busy ? "Deleting…" : "Permanently delete"}
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

export function AccountPanel() {
  const { loading, user, setUser, logout } = useAuth();
  const router = useRouter();

  if (loading) return <LoadingBlock label="Loading your account…" />;

  if (!user) {
    return (
      <div className="space-y-4 rounded-xl border border-line bg-surface p-6">
        <p>Sign in to see your account.</p>
        <Link href="/signin?next=/account" className="btn btn-primary">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <ProfileSection key={user.id} user={user} onUpdated={setUser} />
      <DataSection key={user.id} />
      <section aria-labelledby="session-heading" className="space-y-3 rounded-xl border border-line bg-surface p-6">
        <h2 id="session-heading" className="text-lg font-semibold">
          Session
        </h2>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={async () => {
            await logout();
            router.push("/");
          }}
        >
          Log out
        </button>
      </section>
      <DeleteSection
        key={user.id}
        user={user}
        onDeleted={() => {
          setUser(null);
          router.replace("/");
        }}
      />
    </div>
  );
}