import Link from "next/link";

export default function NotFound() {
  return (
    <div className="max-w-xl space-y-4">
      <h1 className="font-display text-3xl">Page not found</h1>
      <p className="text-ink-soft">That page doesn’t exist.</p>
      <Link href="/" className="btn btn-primary">
        Back to exercises
      </Link>
    </div>
  );
}