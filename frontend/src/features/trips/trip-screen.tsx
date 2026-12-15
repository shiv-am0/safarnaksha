"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { PageSkeleton } from "@/components/page-skeleton";
import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api, type ProblemDetails, type Schemas } from "@/lib/api/client";

import { AnswersReview } from "../questionnaire/answers-review";
import { problemsByQuestion } from "../questionnaire/api-errors";
import type { Draft } from "../questionnaire/draft";
import { draftReducer } from "../questionnaire/draft-reducer";
import { buildPayload, missingEssentials } from "../questionnaire/flow";
import { formatMoney, plural } from "../questionnaire/format";
import type { SetAnswer } from "../questionnaire/inputs";
import { labelOf, PACE } from "../questionnaire/options";
import { QUESTIONS } from "../questionnaire/questions";
import { describeAnswer } from "../questionnaire/summary";
import { getTripToken } from "./trip-access";

type TripView = Schemas["TripView"];

class TripLoadError extends Error {
  constructor(readonly status: number) {
    super(`Trip request failed (${status})`);
  }
}

function toDraft(trip: TripView): Draft {
  return {
    version: 1,
    mode: trip.answers.mode,
    answers: trip.answers.answers,
    skipped: trip.answers.skipped ?? [],
    surpriseMe: trip.answers.surprise_me ?? [],
    current: null,
    updatedAt: trip.updated_at,
  };
}

export function TripScreen() {
  const { id } = useParams<{ id: string }>();
  const [token] = useState(() => getTripToken(window.localStorage, id));
  // Lives here, not in TripDetails: that remounts for each new version, losing its state.
  const [savedVersion, setSavedVersion] = useState<number | null>(null);

  const trip = useQuery({
    queryKey: ["trip", id],
    enabled: token !== null,
    retry: false,
    queryFn: async () => {
      const { data, response } = await api.GET("/api/v1/trips/{trip_id}", {
        params: { path: { trip_id: id }, header: { "x-trip-token": token } },
      });
      if (!data) throw new TripLoadError(response.status);
      return data;
    },
  });

  if (
    token === null ||
    (trip.error instanceof TripLoadError && trip.error.status === 404)
  ) {
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-10">
        <h1 className="type-h1">We can&apos;t open this trip here</h1>
        <p className="type-body text-ink-muted">
          Trips are tied to the browser they were saved in, until accounts
          arrive. Open it on the device where you made it, or start a new plan.
        </p>
        <Link
          href="/plan/new?mode=quick"
          className="self-start type-label text-brand underline underline-offset-2"
        >
          Start a new plan
        </Link>
      </div>
    );
  }
  if (trip.isPending) return <PageSkeleton />;
  if (trip.isError) {
    return (
      <div className="mx-auto w-full max-w-3xl px-4 py-10">
        <Notice
          tone="danger"
          title="Couldn't load your trip"
          action={
            <Button variant="tertiary" size="sm" onClick={() => trip.refetch()}>
              Try again
            </Button>
          }
        >
          Your saved answers are safe. Check your connection and try again.
        </Notice>
      </div>
    );
  }
  // Keyed by version: after saving, the editor restarts from the new saved answers.
  return (
    <TripDetails
      key={trip.data.input_version}
      trip={trip.data}
      token={token}
      savedVersion={savedVersion}
      onSaved={setSavedVersion}
    />
  );
}

interface TripDetailsProps {
  trip: TripView;
  token: string;
  savedVersion: number | null;
  onSaved: (version: number) => void;
}

function TripDetails({ trip, token, savedVersion, onSaved }: TripDetailsProps) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<Draft>(() => toDraft(trip));
  const [dirty, setDirty] = useState(false);
  const brief = trip.trip_brief;

  const save = useMutation({
    mutationFn: async () => {
      const { data, error, response } = await api.PUT(
        "/api/v1/trips/{trip_id}/inputs",
        {
          params: {
            path: { trip_id: trip.trip_id },
            header: { "x-trip-token": token },
          },
          body: buildPayload(draft),
        },
      );
      if (!data)
        throw Object.assign(new Error("save failed"), {
          status: response.status,
          problem: error as ProblemDetails,
        });
      return data;
    },
    onSuccess: async (saved) => {
      onSaved(saved.input_version);
      await queryClient.invalidateQueries({ queryKey: ["trip", trip.trip_id] });
    },
  });

  const set: SetAnswer = (id, value) => {
    setDirty(true);
    setDraft((current) => draftReducer(current, { type: "answer", id, value }));
  };
  const saveError = save.error as
    (Error & { status?: number; problem?: ProblemDetails }) | null;
  const missing = missingEssentials(draft);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 pt-6 pb-28 sm:pb-10">
      <div className="flex flex-col gap-1">
        <p className="type-caption text-ink-muted">
          Saved trip · version {trip.input_version}
        </p>
        <h1 className="type-h1">
          {describeAnswer("destination", trip.answers.answers) ?? "Your trip"}
        </h1>
        <p className="type-body text-ink-muted">
          {[
            describeAnswer("dates", trip.answers.answers),
            describeAnswer("travellers", trip.answers.answers),
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </div>

      {savedVersion ? (
        <Notice
          tone="success"
          title={`Changes saved as version ${savedVersion}`}
        >
          Earlier versions are kept.
        </Notice>
      ) : null}

      <section aria-labelledby="brief-title" className="flex flex-col gap-3">
        <h2 id="brief-title" className="type-h2">
          What we&apos;ll plan around
        </h2>
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-line bg-surface-card p-4">
            <dt className="type-body-sm text-ink-muted">Per person, per day</dt>
            <dd className="type-stat">
              {formatMoney(
                brief.budget.per_person_per_day,
                brief.budget.currency,
              )}
            </dd>
            <dd className="type-caption text-ink-muted">Estimate</dd>
          </div>
          <div className="rounded-lg border border-line bg-surface-card p-4">
            <dt className="type-body-sm text-ink-muted">Pace</dt>
            <dd className="type-stat">{labelOf(PACE, brief.pace.effective)}</dd>
            <dd className="type-caption text-ink-muted">
              Up to {plural(brief.pace.max_blocks_per_day, "stop")} a day
            </dd>
          </div>
          <div className="rounded-lg border border-line bg-surface-card p-4">
            <dt className="type-body-sm text-ink-muted">Walking</dt>
            <dd className="type-stat">~{brief.pace.daily_walking_cap_km} km</dd>
            <dd className="type-caption text-ink-muted">a day at most</dd>
          </div>
        </dl>
        {brief.notes?.length ? (
          <div className="rounded-lg bg-accent-soft p-4">
            <p className="type-label text-accent-ink">
              Adjusted for your group
            </p>
            <ul className="mt-1 list-disc pl-5 type-body text-ink">
              {brief.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          </div>
        ) : null}
        <div className="flex flex-col items-start gap-1">
          <Button disabled>Plan my trip</Button>
          <p className="type-caption text-ink-muted">
            Planning arrives in the next phase.
          </p>
        </div>
      </section>

      <section aria-labelledby="answers-title" className="flex flex-col gap-3">
        <h2 id="answers-title" className="type-h2">
          Your answers
        </h2>
        {save.isError ? (
          <Notice tone="danger" title="Couldn't save your changes">
            {saveError?.status === 409
              ? "These answers were changed somewhere else at the same time. Reload the page to see the latest."
              : "Your saved trip is unchanged. Check the marked answers and try again."}
          </Notice>
        ) : null}
        <AnswersReview
          draft={draft}
          set={set}
          problems={problemsByQuestion(saveError?.problem)}
        />
      </section>

      {dirty ? (
        <div className="fixed inset-x-0 bottom-0 border-t border-line bg-surface-card/95 px-4 py-3 backdrop-blur sm:static sm:border-0 sm:bg-transparent sm:p-0">
          <div className="mx-auto flex max-w-3xl items-center gap-2">
            {missing.length ? (
              <p className="type-body-sm text-danger">
                Still needed:{" "}
                {missing.map((id) => QUESTIONS[id].reviewLabel).join(", ")}
              </p>
            ) : null}
            <Button
              variant="secondary"
              onClick={() => {
                setDraft(toDraft(trip));
                setDirty(false);
                save.reset();
              }}
            >
              Discard changes
            </Button>
            <Button
              className="ml-auto"
              loading={save.isPending}
              onClick={() => missing.length === 0 && save.mutate()}
            >
              Save changes
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
