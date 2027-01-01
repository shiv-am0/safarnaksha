"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { PageSkeleton } from "@/components/page-skeleton";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { ProgressBar } from "@/components/ui/progress-bar";
import { api, type ProblemDetails, type Schemas } from "@/lib/api/client";
import { cn } from "@/lib/utils";

import { DestinationPicker } from "./destination-picker";
import { stepsDone, type StepState } from "./generation";
import { PlanView } from "./plan-view";
import { useJobProgress } from "./use-job-progress";

type TripView = Schemas["TripView"];
type JobView = Schemas["JobView"];

class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly problem?: ProblemDetails,
  ) {
    super(`Request failed (${status})`);
  }
}

interface PlanSectionProps {
  trip: TripView;
  token: string;
  /** The answers below have unsaved edits; plans use saved answers only. */
  unsavedChanges: boolean;
}

/** "Your plan": start planning, follow it live, then read the plan (Phase 4b). */
export function PlanSection({ trip, token, unsavedChanges }: PlanSectionProps) {
  const queryClient = useQueryClient();
  const job = trip.latest_job;
  const running = job?.status === "running";
  const needsDestination = trip.trip_brief.destination.kind === "suggest";
  const refreshTrip = () =>
    queryClient.invalidateQueries({ queryKey: ["trip", trip.trip_id] });

  const plan = useQuery({
    queryKey: ["plan", trip.trip_id, trip.plan_version],
    enabled: trip.plan_version !== null,
    queryFn: async () => {
      const { data, response } = await api.GET("/api/v1/trips/{trip_id}/plan", {
        params: {
          path: { trip_id: trip.trip_id },
          header: { "x-trip-token": token },
        },
      });
      if (!data) throw new ApiError(response.status);
      return data;
    },
  });

  const start = useMutation({
    mutationFn: async () => {
      const { data, error, response } = await api.POST(
        "/api/v1/trips/{trip_id}/generate",
        {
          params: {
            path: { trip_id: trip.trip_id },
            header: { "x-trip-token": token },
          },
        },
      );
      if (!data) throw new ApiError(response.status, error as ProblemDetails);
      return data;
    },
    // On success the trip's latest job is the new one; on 409 it's the one already running.
    onSettled: refreshTrip,
  });
  const startError = start.error instanceof ApiError ? start.error : null;

  const hasPlan = trip.plan_version !== null;
  const canStart = !running && !unsavedChanges;

  // "Suggest for me": pick a destination first; this section then turns into the plan.
  if (needsDestination)
    return (
      <DestinationPicker
        trip={trip}
        token={token}
        unsavedChanges={unsavedChanges}
      />
    );

  return (
    <section aria-labelledby="plan-title" className="flex flex-col gap-3">
      <h2 id="plan-title" className="type-h2">
        Your plan
      </h2>

      {running ? (
        <GenerationProgress
          key={job.job_id}
          job={job}
          token={token}
          onEnd={refreshTrip}
        />
      ) : null}

      {!running && job?.status === "failed" ? (
        <Notice
          tone="danger"
          title={
            hasPlan
              ? "We couldn't make a new plan"
              : "We couldn't make your plan"
          }
        >
          {job.error}{" "}
          {hasPlan
            ? "Your current plan is unchanged."
            : "Your answers are safe."}
        </Notice>
      ) : null}

      {startError && startError.status !== 409 ? (
        <Notice
          tone={startError.status === 429 ? "warning" : "danger"}
          title={startError.problem?.title ?? "Couldn't start planning"}
        >
          {startError.problem?.detail ??
            "Your answers are safe. Check your connection and try again."}
        </Notice>
      ) : null}

      {!running ? (
        <div className="flex flex-col items-start gap-1">
          <Button
            variant={hasPlan ? "secondary" : "primary"}
            disabled={!canStart}
            loading={start.isPending}
            onClick={() => canStart && start.mutate()}
          >
            {hasPlan
              ? "Plan again with my saved answers"
              : job?.status === "failed"
                ? "Try again"
                : "Create my plan"}
          </Button>
          <p className="type-caption text-ink-muted">
            {unsavedChanges
              ? "Save your changes first: plans use your saved answers."
              : "Takes about a minute. You'll see each step as it happens."}
          </p>
        </div>
      ) : null}

      {hasPlan ? (
        plan.data ? (
          <PlanView plan={plan.data.plan} />
        ) : plan.isError ? (
          <Notice
            tone="danger"
            title="Couldn't load your plan"
            action={
              <Button
                variant="tertiary"
                size="sm"
                onClick={() => plan.refetch()}
              >
                Try again
              </Button>
            }
          >
            Your plan is saved. Check your connection and try again.
          </Notice>
        ) : (
          <PageSkeleton />
        )
      ) : null}
    </section>
  );
}

interface GenerationProgressProps {
  job: JobView;
  token: string;
  onEnd: () => void;
}

function GenerationProgress({ job, token, onEnd }: GenerationProgressProps) {
  const { view, connectionLost } = useJobProgress(job, token, onEnd);
  const done = stepsDone(view);
  const total = view.steps.length;
  const active = view.steps.find((s) => s.state === "active");

  return (
    <div className="flex flex-col gap-4 rounded-lg border border-line bg-surface-card p-4">
      <ProgressBar
        label="Making your plan"
        value={done}
        max={total}
        valueText={`${done} of ${total} steps done`}
      />
      {/* One polite announcement per step, not the whole list each time. */}
      <p aria-live="polite" className="sr-only">
        {active?.label ?? ""}
      </p>
      <ol className="flex flex-col gap-2">
        {view.steps.map((step) => (
          <li key={step.step} className="flex items-center gap-3">
            <StepMarker state={step.state} />
            <span
              className={cn(
                "type-body",
                step.state === "waiting" ? "text-ink-muted" : "text-ink",
              )}
            >
              {step.label}
            </span>
          </li>
        ))}
      </ol>
      {connectionLost ? (
        <Notice
          tone="warning"
          title="Lost touch with the planner"
          action={
            <Button variant="tertiary" size="sm" onClick={onEnd}>
              Check again
            </Button>
          }
        >
          Your plan may still be in the works. Check again in a moment.
        </Notice>
      ) : null}
    </div>
  );
}

const STATE_WORDS: Record<StepState, string> = {
  done: "Done",
  active: "In progress",
  waiting: "Not started",
};

function StepMarker({ state }: { state: StepState }) {
  return (
    <span className="grid size-6 shrink-0 place-items-center">
      {state === "done" ? (
        <span className="grid size-6 place-items-center rounded-pill bg-brand text-on-brand">
          <Icon icon="check" size={14} />
        </span>
      ) : state === "active" ? (
        <span className="size-5 animate-spin rounded-pill border-2 border-brand border-r-transparent motion-reduce:animate-none" />
      ) : (
        <span className="size-5 rounded-pill border-2 border-line-strong" />
      )}
      <span className="sr-only">{STATE_WORDS[state]}: </span>
    </span>
  );
}
