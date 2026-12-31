import { Icon } from "@/components/ui/icon";
import type { Schemas } from "@/lib/api/client";

import {
  formatClock,
  formatDate,
  formatMoney,
  formatMoneyRange,
} from "../questionnaire/format";

type TripPlan = Schemas["TripPlan"];
type Day = Schemas["Day"];
type Block = Schemas["Block"];

// Full class names (Tailwind only keeps classes it can see in the source).
const DAY_BADGE = [
  "bg-day-1 text-on-day-1",
  "bg-day-2 text-on-day-2",
  "bg-day-3 text-on-day-3",
  "bg-day-4 text-on-day-4",
  "bg-day-5 text-on-day-5",
  "bg-day-6 text-on-day-6",
  "bg-day-7 text-on-day-7",
];

/** Past seven days the palette repeats, keeping the number (design system rule). */
function dayBadge(dayNumber: number): string {
  return DAY_BADGE[(dayNumber - 1) % DAY_BADGE.length] ?? DAY_BADGE[0]!;
}

/**
 * The plan as a plain day-by-day list (Phase 4b). The full dashboard comes in Phase 5.
 * All text here is plain text (React escapes it), never HTML from the model.
 */
export function PlanView({ plan }: { plan: TripPlan }) {
  const { summary, budget } = plan;
  const allowance =
    budget.user_budget_total * (1 + budget.flexibility_pct / 100);
  const overBudget = budget.estimated_total.high > allowance;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 rounded-lg border border-line bg-surface-card p-4">
        <h3 className="type-h3">{summary.title}</h3>
        <p className="type-body text-ink-muted">{summary.tagline}</p>
        <p className="type-body">{summary.why_this_plan}</p>
        <dl className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <dt className="type-body-sm text-ink-muted">
              Estimated total, for your group
            </dt>
            <dd className="type-label tabular-nums">
              {formatMoneyRange(
                budget.estimated_total.low,
                budget.estimated_total.high,
                budget.currency,
              )}
            </dd>
            <dd className="type-caption text-ink-muted">Estimate</dd>
          </div>
          <div>
            <dt className="type-body-sm text-ink-muted">Your budget</dt>
            <dd className="type-label tabular-nums">
              {formatMoney(budget.user_budget_total, budget.currency)}
            </dd>
          </div>
        </dl>
        {overBudget ? (
          <p className="flex items-start gap-2 type-body-sm text-ink">
            <Icon icon="alert" size={18} className="mt-0.5 text-warning" />
            The high end of this estimate is above your budget. Costs are
            estimates: check stay prices before you book.
          </p>
        ) : null}
      </div>

      {plan.stays.length ? (
        <section aria-labelledby="stays-title" className="flex flex-col gap-2">
          <h3 id="stays-title" className="type-h3">
            Where you&apos;ll stay
          </h3>
          {plan.stays.map((stay) => (
            <div
              key={stay.id}
              className="rounded-lg border border-line bg-surface-card p-4"
            >
              <p className="type-label">{stay.name}</p>
              <p className="type-body-sm text-ink-muted">
                {stay.area} ·{" "}
                {formatMoneyRange(
                  stay.price_per_night.low,
                  stay.price_per_night.high,
                  budget.currency,
                )}{" "}
                a night for your group · Estimate
              </p>
              <p className="mt-1 type-body-sm">{stay.why_recommended}</p>
            </div>
          ))}
        </section>
      ) : null}

      {plan.days.map((day) => (
        <DayCard
          key={day.day_number}
          day={day}
          places={plan.places}
          currency={budget.currency}
        />
      ))}
    </div>
  );
}

interface DayCardProps {
  day: Day;
  places: TripPlan["places"];
  currency: string;
}

function DayCard({ day, places, currency }: DayCardProps) {
  const titleId = `day-${day.day_number}-title`;
  return (
    <article
      aria-labelledby={titleId}
      className="rounded-lg border border-line bg-surface-card p-4"
    >
      <header className="flex items-start gap-3">
        <span
          aria-hidden
          className={`grid size-9 shrink-0 place-items-center rounded-pill type-label ${dayBadge(day.day_number)}`}
        >
          {day.day_number}
        </span>
        <div>
          <h3 id={titleId} className="type-h3">
            Day {day.day_number} · {formatDate(day.date)}
          </h3>
          <p className="type-body-sm text-ink-muted">
            {[day.theme, day.area, day.rest_day ? "Rest day" : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      </header>
      <ol className="mt-2 divide-y divide-line">
        {day.blocks.map((block) => (
          <BlockRow
            key={block.id}
            block={block}
            mapsUrl={
              block.place_id ? places[block.place_id]?.maps_url : undefined
            }
            currency={currency}
          />
        ))}
      </ol>
      {/* Google requires its attribution next to place content (D-027). */}
      <p translate="no" className="google-attribution mt-2 text-right">
        Google Maps
      </p>
    </article>
  );
}

interface BlockRowProps {
  block: Block;
  mapsUrl: string | undefined;
  currency: string;
}

function BlockRow({ block, mapsUrl, currency }: BlockRowProps) {
  const per = block.cost_per === "group" ? "for your group" : "per person";
  return (
    <li className="grid grid-cols-[5.25rem_1fr] gap-3 py-3">
      <p className="type-body-sm text-ink-muted tabular-nums">
        <time>{formatClock(block.start_time)}</time>
        <span className="sr-only"> to </span>
        <span aria-hidden> –</span>
        <br />
        <time>{formatClock(block.end_time)}</time>
      </p>
      <div className="flex min-w-0 flex-col gap-1">
        <p className="type-label">{block.title}</p>
        <p className="type-body-sm">{block.description}</p>
        {block.tip ? (
          <p className="type-body-sm text-ink-muted">Tip: {block.tip}</p>
        ) : null}
        {block.booking.needed ? (
          <p className="type-body-sm text-ink-muted">
            Book ahead{block.booking.tip ? `: ${block.booking.tip}` : "."}
          </p>
        ) : null}
        {block.cost.high > 0 ? (
          <p className="type-caption text-ink-muted tabular-nums">
            {formatMoneyRange(block.cost.low, block.cost.high, currency)} {per}{" "}
            · Estimate
          </p>
        ) : null}
        {mapsUrl ? (
          <a
            href={mapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="self-start type-body-sm text-brand underline underline-offset-2"
          >
            Open in Google Maps
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        ) : null}
      </div>
    </li>
  );
}
