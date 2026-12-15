"use client";

import Link from "next/link";
import { useState } from "react";

import { visibleQuestions } from "../questionnaire/branching";
import { loadDraft } from "../questionnaire/draft";
import { isSettled } from "../questionnaire/flow";
import { describeAnswer } from "../questionnaire/summary";
import { loadSavedTrips } from "../trips/trip-access";

/** A plan in progress and trips saved in this browser, if any. */
export function ContinuePlanning() {
  const [draft] = useState(() => loadDraft(window.localStorage));
  const [trips] = useState(() =>
    Object.entries(loadSavedTrips(window.localStorage)).sort(([, a], [, b]) =>
      b.savedAt.localeCompare(a.savedAt),
    ),
  );
  if (!draft && trips.length === 0) return null;

  const visible = draft ? visibleQuestions(draft.answers, draft.mode) : [];
  const settled = draft
    ? visible.filter((id) => isSettled(id, draft)).length
    : 0;

  return (
    <section aria-labelledby="continue-title" className="flex flex-col gap-3">
      <h2 id="continue-title" className="type-h3">
        Pick up where you left off
      </h2>
      {draft ? (
        <Link
          href={`/plan/new?mode=${draft.mode}`}
          className="flex items-center justify-between gap-3 rounded-lg border border-brand bg-brand-soft p-4 text-on-brand-soft"
        >
          <span>
            <span className="block type-label">
              {describeAnswer("destination", draft.answers) ??
                "A plan in progress"}
            </span>
            <span className="block type-body-sm">
              {settled} of {visible.length} questions answered
            </span>
          </span>
          <span className="type-label">Continue</span>
        </Link>
      ) : null}
      {trips.length ? (
        <ul className="flex flex-col gap-2" aria-label="Saved trips">
          {trips.map(([tripId, trip]) => (
            <li key={tripId}>
              <Link
                href={`/trip/${tripId}`}
                className="flex items-center justify-between gap-3 rounded-lg border border-line bg-surface-card p-4"
              >
                <span className="type-label">{trip.label}</span>
                <span className="type-body-sm text-brand">Open</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      {draft ? (
        <p className="type-caption text-ink-muted">
          Starting a new plan below replaces the one in progress.
        </p>
      ) : null}
    </section>
  );
}
