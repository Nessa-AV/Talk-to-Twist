export function PhonemeTags({ phonemes }: { phonemes: string[] }) {
  if (phonemes.length === 0) return null;
  return (
    <ul className="flex flex-wrap items-center gap-1.5" aria-label="Target sounds">
      {phonemes.map((phoneme) => (
        <li key={phoneme} className="rounded-md border border-line bg-paper px-2 py-0.5 text-sm">
          /{phoneme}/
        </li>
      ))}
    </ul>
  );
}