import type { ReactNode } from "react";

export function LoadingBlock({ label }: { label: string }) {
  return (
    <div role="status" className="rounded-xl border border-line bg-surface p-6 text-ink-soft">
      {label}
    </div>
  );
}

export function ErrorBlock({
  message,
  onRetry,
  children,
}: {
  message: string;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="space-y-3 rounded-xl border border-danger-ink/30 bg-danger-soft p-5 text-danger-ink"
    >
      <p className="font-medium">{message}</p>
      {(onRetry || children) && (
        <div className="flex flex-wrap items-center gap-3">
          {onRetry && (
            <button type="button" onClick={onRetry} className="btn btn-secondary">
              Try again
            </button>
          )}
          {children}
        </div>
      )}
    </div>
  );
}

export function EmptyBlock({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="space-y-2 rounded-xl border border-dashed border-line bg-surface p-6">
      <p className="font-medium">{title}</p>
      {children && <div className="text-sm text-ink-soft">{children}</div>}
    </div>
  );
}