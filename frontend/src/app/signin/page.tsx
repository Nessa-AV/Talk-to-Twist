import type { Metadata } from "next";
import { Suspense } from "react";
import { SignInForm } from "@/components/SignInForm";

export const metadata: Metadata = { title: "Sign in" };

export default function SignInPage() {
  return (
    <div className="mx-auto max-w-md space-y-6">
      <header className="space-y-2">
        <h1 className="font-display text-3xl">Sign in to save your progress</h1>
        <p className="text-ink-soft">
          Sign in with Google or choose email. New users can create an account with either option.
        </p>
      </header>
      {/* useSearchParams() needs a Suspense boundary */}
      <Suspense fallback={null}>
        <SignInForm />
      </Suspense>
    </div>
  );
}