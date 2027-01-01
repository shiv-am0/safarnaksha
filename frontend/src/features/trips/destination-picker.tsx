"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { api, type ProblemDetails, type Schemas } from "@/lib/api/client";
import { cn } from "@/lib/utils";

import {
  BUDGET_FIT,
  formatRoadTime,
  roundsLeftText,
  shouldSuggestFirst,
  type DestinationSuggestions,
  type SuggestedDestination,
} from "./destinations";

type TripView = Schemas["TripView"];

class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly problem?: ProblemDetails,
  ) {
    super(`Request failed (${status})`);
  }
}

const TONE_CLASSES = {
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
} as const;

interface DestinationPickerProps {
  trip: TripView;
  token: string;
  unsavedChanges: boolean;
}

/** "Suggest for me" (PRD §10): three grounded ideas to pick from, then planning as usual. */
export function DestinationPicker({
  trip,
  token,
  unsavedChanges,
}: DestinationPickerProps) {
  const queryClient = useQueryClient();
  const tripId = trip.trip_id;
  const key = ["suggestions", tripId];
  const auth = { "x-trip-token": token };

  const saved = useQuery({
    queryKey: key,
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/v1/trips/{trip_id}/destinations/suggestions",
        { params: { path: { trip_id: tripId }, header: auth } },
      );
      if (!data) throw new ApiError(response.status);
      return data;
    },
  });

  const suggest = useMutation({
    mutationFn: async () => {
      const { data, error, response } = await api.POST(
        "/api/v1/trips/{trip_id}/destinations/suggest",
        { params: { path: { trip_id: tripId }, header: auth } },
      );
      if (!data) throw new ApiError(response.status, error as ProblemDetails);
      return data;
    },
    onSuccess: (data) => queryClient.setQueryData(key, data),
  });

  const choose = useMutation({
    mutationFn: async (placeId: string) => {
      const { data, error, response } = await api.POST(
        "/api/v1/trips/{trip_id}/destinations/choose",
        {
          params: { path: { trip_id: tripId }, header: auth },
          body: { place_id: placeId },
        },
      );
      if (!data) throw new ApiError(response.status, error as ProblemDetails);
      return data;
    },
    // The trip now has a destination: the page shows "Create my plan" instead of this.
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["trip", tripId] }),
  });

  // The first round is made without a click, once (a ref survives re-renders).
  const askedFirst = useRef(false);
  const { mutate: suggestNow } = suggest;
  useEffect(() => {
    if (!askedFirst.current && shouldSuggestFirst(saved.data, unsavedChanges)) {
      askedFirst.current = true;
      suggestNow();
    }
  }, [saved.data, unsavedChanges, suggestNow]);

  const data: DestinationSuggestions | undefined = saved.data;
  const options = data?.latest?.options ?? [];
  const loading = saved.isPending || suggest.isPending;
  const error = [suggest.error, choose.error].find(
    (e): e is ApiError => e instanceof ApiError,
  );
  const from = trip.trip_brief.starting_city.name;

  return (
    <section aria-labelledby="where-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="where-title" className="type-h2">
          Where to go
        </h2>
        <p className="type-body text-ink-muted">
          You asked us to suggest a destination. These fit your dates, budget
          and the kind of trip you want. Pick one and we&apos;ll plan it.
        </p>
      </div>

      {/* Announce the result of a round, not every re-render. */}
      <p aria-live="polite" className="sr-only">
        {suggest.isPending
          ? "Finding places that fit your trip"
          : options.length
            ? `${options.length} places suggested`
            : ""}
      </p>

      {error ? (
        <Notice
          tone={error.status === 429 ? "warning" : "danger"}
          title={error.problem?.title ?? "Something went wrong"}
        >
          {error.problem?.detail ??
            "Your answers are safe. Check your connection and try again."}
        </Notice>
      ) : null}

      {saved.isError ? (
        <Notice
          tone="danger"
          title="Couldn't load your suggestions"
          action={
            <Button
              variant="tertiary"
              size="sm"
              onClick={() => saved.refetch()}
            >
              Try again
            </Button>
          }
        />
      ) : null}

      {loading ? (
        <SuggestionSkeletons busy={suggest.isPending} />
      ) : (
        <ul className="grid gap-3 md:grid-cols-3">
          {options.map((option) => (
            <li key={option.place_id} className="flex">
              <SuggestionCard
                option={option}
                from={from}
                disabled={unsavedChanges || choose.isPending}
                choosing={
                  choose.isPending && choose.variables === option.place_id
                }
                onChoose={() => choose.mutate(option.place_id)}
              />
            </li>
          ))}
        </ul>
      )}

      {data && !loading ? (
        <div className="flex flex-col items-start gap-1">
          <Button
            variant="secondary"
            disabled={
              data.rounds_left === 0 || unsavedChanges || choose.isPending
            }
            onClick={() => suggest.mutate()}
          >
            {options.length ? "Show me 3 others" : "Suggest places"}
          </Button>
          <p className="type-caption text-ink-muted">
            {unsavedChanges
              ? "Save your changes first: suggestions use your saved answers."
              : roundsLeftText(data.rounds_left)}
          </p>
        </div>
      ) : null}
    </section>
  );
}

interface SuggestionCardProps {
  option: SuggestedDestination;
  from: string;
  disabled: boolean;
  choosing: boolean;
  onChoose: () => void;
}

function SuggestionCard({
  option,
  from,
  disabled,
  choosing,
  onChoose,
}: SuggestionCardProps) {
  const fit = BUDGET_FIT[option.budget_fit];
  const titleId = `suggestion-${option.place_id}`;
  return (
    <article
      aria-labelledby={titleId}
      className="flex w-full flex-col gap-3 rounded-lg border border-line bg-surface-card p-4 shadow-1"
    >
      <div className="flex flex-col gap-1">
        <h3 id={titleId} className="type-h3">
          {option.name}
        </h3>
        {option.region ? (
          <p className="type-caption text-ink-muted">{option.region}</p>
        ) : null}
      </div>

      <ul className="flex list-disc flex-col gap-1 pl-5 type-body-sm">
        {option.why.map((point) => (
          <li key={point}>{point}</li>
        ))}
      </ul>

      <dl className="flex flex-col gap-2 type-body-sm">
        <div>
          <dt className="type-label">When you&apos;re going</dt>
          <dd className="text-ink-muted">{option.season_fit}</dd>
        </div>
        <div>
          <dt className="sr-only">Budget</dt>
          <dd className="flex flex-col items-start gap-1">
            <span
              className={cn(
                "rounded-pill px-2 py-0.5 type-caption",
                TONE_CLASSES[fit.tone],
              )}
            >
              {fit.label}
            </span>
            <span className="text-ink-muted">{option.budget_note}</span>
          </dd>
        </div>
        {option.travel_minutes !== null ? (
          <div>
            <dt className="sr-only">Travel time</dt>
            <dd className="flex items-center gap-1 text-ink-muted">
              <Icon icon="pin" size={16} />
              {formatRoadTime(option.travel_minutes)} from {from} · Estimate
            </dd>
          </div>
        ) : null}
      </dl>

      <a
        href={option.maps_url}
        target="_blank"
        rel="noopener noreferrer"
        className="self-start type-body-sm text-brand underline underline-offset-2"
      >
        Open in Google Maps
        <span className="sr-only"> (opens in a new tab)</span>
      </a>

      <div className="mt-auto flex flex-col gap-2">
        <Button disabled={disabled} loading={choosing} onClick={onChoose}>
          Choose {option.name}
        </Button>
        {/* Google requires its attribution next to place content (D-027). */}
        <p translate="no" className="google-attribution text-right">
          Google Maps
        </p>
      </div>
    </article>
  );
}

function SuggestionSkeletons({ busy }: { busy: boolean }) {
  return (
    <div aria-busy="true" className="flex flex-col gap-2">
      {busy ? (
        <p className="type-body-sm text-ink-muted">
          Finding places that fit your trip. This can take up to 20 seconds.
        </p>
      ) : null}
      <div className="grid gap-3 md:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="h-64 animate-pulse rounded-lg bg-surface-sunken motion-reduce:animate-none"
          />
        ))}
      </div>
    </div>
  );
}
