import { ExerciseList } from "@/components/ExerciseList";

export default function HomePage() {
  return (
    <div className="space-y-12">
      <section className="max-w-2xl space-y-4">
        <p className="text-sm font-medium text-accent-strong">English pronunciation practice</p>
        <h1 className="font-display text-4xl leading-tight sm:text-5xl">
          Say it clearly. Then say it fast.
        </h1>
        <p className="text-lg text-ink-soft">
          Pick a tongue twister, listen to the reference recording, record yourself, and see which
          words the speech recognizer caught.
        </p>
      </section>

      <section aria-labelledby="exercises-heading" className="space-y-5">
        <h2 id="exercises-heading" className="text-xl font-semibold">
          Tongue twisters
        </h2>
        <ExerciseList />
      </section>
    </div>
  );
}