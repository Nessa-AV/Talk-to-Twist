export function DifficultyBadge({ level }: { level: number }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-ink-soft">
      <span aria-hidden="true" className="flex gap-1">
        {Array.from({ length: 5 }, (_, index) => (
          <span
            key={index}
            className={`h-2 w-2 rounded-sm ${index < level ? "bg-accent-strong" : "bg-line"}`}
          />
        ))}
      </span>
      <span>Level {level} of 5</span>
    </span>
  );
}