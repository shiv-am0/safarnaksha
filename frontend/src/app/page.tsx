import Link from "next/link";

import { Icon } from "@/components/ui/icon";
import { ContinuePlanningClient } from "@/features/client-screens";

const MODES = [
  {
    href: "/plan/new?mode=quick&fresh=1",
    title: "Quick plan",
    body: "11 questions, about 3 minutes. We fill in sensible defaults for the rest.",
    icon: "leaf" as const,
  },
  {
    href: "/plan/new?mode=deep&fresh=1",
    title: "Deep plan",
    body: "Around 30 questions, about 10 minutes. Stays, food, transport and the details.",
    icon: "mountain" as const,
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 py-10">
      <div className="flex flex-col gap-3">
        <h1 className="type-display">Trips that fit the way you travel</h1>
        <p className="type-body-lg text-ink-muted">
          Tell us who&apos;s going, what you love and how you like your days.
          We&apos;ll plan around your pace and budget, with real places only.
        </p>
      </div>
      <ContinuePlanningClient />
      <section aria-labelledby="start-title" className="flex flex-col gap-3">
        <h2 id="start-title" className="type-h3">
          Start a new plan
        </h2>
        <ul className="grid gap-3 sm:grid-cols-2">
          {MODES.map((mode) => (
            <li key={mode.href}>
              <Link
                href={mode.href}
                className="flex h-full flex-col gap-2 rounded-lg border border-line-strong bg-surface-card p-5 shadow-1 transition-colors duration-(--duration-fast) hover:border-brand hover:bg-brand-soft"
              >
                <Icon icon={mode.icon} size={28} className="text-brand" />
                <span className="type-h3">{mode.title}</span>
                <span className="type-body text-ink-muted">{mode.body}</span>
              </Link>
            </li>
          ))}
        </ul>
        <p className="type-caption text-ink-muted">
          You can switch from quick to deep at any time. No sign-up needed.
        </p>
      </section>
    </main>
  );
}
