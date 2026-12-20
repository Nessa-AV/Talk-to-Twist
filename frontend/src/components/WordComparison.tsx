import type { AlignedWord } from "@/lib/alignWords";

function WordChip({ item }: { item: AlignedWord }) {
  const base = "inline-flex flex-col rounded-lg px-3 py-1.5 text-lg leading-tight";

  switch (item.status) {
    case "match":
      return (
        <li className={`${base} bg-accent-soft`}>
          {item.expected}
          <span className="sr-only"> (matched)</span>
        </li>
      );
    case "substituted":
      return (
        <li className={`${base} border border-danger-ink bg-danger-soft text-danger-ink`}>
          <span className="font-medium">{item.expected}</span>
          <span className="text-xs">heard “{item.recognized}”</span>
        </li>
      );
    case "missing":
      return (
        <li className={`${base} border border-dashed border-danger-ink bg-danger-soft text-danger-ink`}>
          {item.expected}
          <span className="text-xs">not heard</span>
        </li>
      );
    case "extra":
      return (
        <li className={`${base} border border-dotted border-danger-ink bg-danger-soft text-danger-ink italic`}>
          {item.recognized}
          <span className="text-xs not-italic">extra word</span>
        </li>
      );
  }
}

export function WordComparison({ aligned }: { aligned: AlignedWord[] }) {
  return (
    <div className="space-y-3">
      <ol aria-label="Word-by-word comparison" className="flex flex-wrap gap-2">
        {aligned.map((item, index) => (
          <WordChip key={index} item={item} />
        ))}
      </ol>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-soft">
        <li>Green: heard as expected</li>
        <li>Red: a different or extra word was heard</li>
        <li>Red dashed: expected word not heard</li>
      </ul>
    </div>
  );
}