import type { Metadata } from "next";
import { Suspense } from "react";
import { SignInForm } from "@/components/SignInForm";

export const metadata: Metadata = { title: "Create account" };

export default function SignupPage() {
  return (
    <div className="mx-auto max-w-md space-y-6">
      <header className="space-y-2">
        <h1 className="font-display text-3xl">Create your account</h1>
        <p className="text-ink-soft">
          Continue with Google or choose email to create your Talk to Twist account.
        </p>
      </header>
      <Suspense fallback={null}>
        <SignInForm initialMode="signup" />
      </Suspense>
    </div>
  );
}
