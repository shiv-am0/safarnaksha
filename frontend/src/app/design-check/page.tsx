import type { Metadata } from "next";

import { Button } from "@/components/ui/button";

import { ComponentsShowcase } from "./components-showcase";

export const metadata: Metadata = {
  title: "Design check",
  robots: { index: false },
};

// Design check (developer page): proves tokens, fonts, dark mode and components render as
// designed. Not linked from the app; the e2e suite screenshots it.

const SURFACES = [
  "surface-page",
  "surface-card",
  "surface-sunken",
  "surface-raised",
] as const;
const FILLS = ["brand", "brand-soft", "accent", "accent-soft"] as const;
const STATUSES = [
  { name: "success", label: "On budget" },
  { name: "warning", label: "Near limit" },
  { name: "danger", label: "Over budget" },
] as const;
const DAYS = [1, 2, 3, 4, 5, 6, 7] as const;
const TYPE_STYLES = [
  { className: "type-display", sample: "Seven slow days in Kerala" },
  { className: "type-h1", sample: "Your Ladakh plan" },
  { className: "type-h2", sample: "Day 3 · Munnar" },
  { className: "type-h3", sample: "Tea estate walk" },
  { className: "type-stat", sample: "₹1,24,500" },
  {
    className: "type-body-lg",
    sample: "What does a good morning look like on holiday?",
  },
  {
    className: "type-body",
    sample: "We kept day 2 light so you can adjust to the altitude.",
  },
  { className: "type-label", sample: "Lock this stop" },
  { className: "type-caption", sample: "Price checked 2 Dec 2026" },
] as const;

function Swatch({ token }: { token: string }) {
  return (
    <li className="flex items-center gap-2">
      <span
        data-token={token}
        className="size-8 rounded-sm border border-line"
        style={{ backgroundColor: `var(--${token})` }}
      />
      <code className="type-caption text-ink-muted">{token}</code>
    </li>
  );
}

function ThemePanel({ theme }: { theme: "light" | "dark" }) {
  return (
    <section
      data-theme={theme}
      aria-label={`${theme} theme`}
      className="flex flex-col gap-6 rounded-xl bg-surface-page p-4 text-ink sm:p-6"
    >
      <h2 className="type-h2">{theme === "light" ? "Light" : "Dark"}</h2>

      <div className="flex flex-col gap-1">
        {TYPE_STYLES.map((style) => (
          <p key={style.className} className={style.className}>
            {style.sample}
          </p>
        ))}
      </div>

      <ul className="grid grid-cols-2 gap-2">
        {[...SURFACES, ...FILLS].map((token) => (
          <Swatch key={token} token={token} />
        ))}
      </ul>

      <ul className="flex flex-wrap gap-2" aria-label="Day colours">
        {DAYS.map((day) => (
          <li
            key={day}
            data-day={day}
            className="flex size-9 items-center justify-center rounded-pill ring-2 ring-surface-card type-label"
            style={{
              backgroundColor: `var(--day-${day})`,
              color: `var(--on-day-${day})`,
            }}
          >
            {day}
          </li>
        ))}
      </ul>

      <ul className="flex flex-wrap gap-2">
        {STATUSES.map((status) => (
          <li
            key={status.name}
            className="rounded-pill px-3 py-1 type-label"
            style={{
              backgroundColor: `var(--${status.name}-soft)`,
              color: `var(--${status.name})`,
            }}
          >
            {status.label}
          </li>
        ))}
      </ul>

      <div className="flex flex-col gap-3 rounded-lg bg-surface-card p-4 shadow-1">
        <p className="type-h3">Tea estate walk</p>
        <p className="type-body-sm text-ink-muted">
          About 45 minutes by cab · Estimate
        </p>
        <div className="flex flex-wrap gap-2">
          <Button>Build my trip</Button>
          <Button variant="secondary">Edit answers</Button>
          <Button variant="tertiary">Skip for now</Button>
        </div>
      </div>
    </section>
  );
}

export default function DesignCheckPage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8">
      <header>
        <h1 className="type-display">Safarnaksha</h1>
        <p className="type-body text-ink-muted">
          Design token check (temporary page).
        </p>
      </header>
      <div className="grid gap-6 md:grid-cols-2">
        <ThemePanel theme="light" />
        <ThemePanel theme="dark" />
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <div data-theme="light">
          <ComponentsShowcase />
        </div>
        <div data-theme="dark" className="text-ink">
          <ComponentsShowcase />
        </div>
      </div>
    </main>
  );
}
