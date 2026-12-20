"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";

export function AuthNav() {
  const { loading, user, logout } = useAuth();
  const router = useRouter();

  if (loading) return <div className="h-9 w-24" aria-hidden="true" />;

  if (!user) {
    return (
      <Link href="/signin" className="btn btn-secondary px-3! py-1.5! text-sm!">
        Sign in
      </Link>
    );
  }

  return (
    <>
      <Link href="/progress" className="rounded-md px-2 py-1 text-sm hover:bg-line/50">
        Progress
      </Link>
      <Link
        href="/account"
        className="max-w-36 truncate rounded-md px-2 py-1 text-sm hover:bg-line/50"
      >
        {user.display_name.trim() || "Your profile"}
      </Link>
      <button
        type="button"
        className="btn btn-secondary px-3! py-1.5! text-sm!"
        onClick={async () => {
          await logout();
          router.push("/");
          router.refresh();
        }}
      >
        Log out
      </button>
    </>
  );
}