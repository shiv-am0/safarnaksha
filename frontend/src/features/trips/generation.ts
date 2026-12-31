import type { Schemas } from "@/lib/api/client";

/**
 * Live planning progress, folded from the job's AG-UI-shaped events (backend
 * app/schemas/jobs.py). The same events come from the stream and from GET /jobs/{id}.
 */
export type JobEvent = Schemas["JobView"]["events"][number];

/** The steps in the order the backend runs them, with words for steps not started yet. */
const WAITING_LABELS: ReadonlyArray<readonly [string, string]> = [
  ["destination", "Check your destination"],
  ["strategy", "Shape your days"],
  ["retrieve", "Find real places"],
  ["score", "Match places to your trip"],
  ["schedule", "Fit it all into your days"],
  ["compose", "Write your plan"],
  ["critics", "Check every detail"],
  ["save", "Save your plan"],
];

export type StepState = "waiting" | "active" | "done";

export interface StepView {
  step: string;
  label: string;
  state: StepState;
}

export type Outcome =
  | { kind: "running" }
  | { kind: "finished"; planVersion: number }
  | { kind: "failed"; message: string };

export interface GenerationView {
  steps: StepView[];
  outcome: Outcome;
}

export function initialGeneration(): GenerationView {
  return {
    steps: WAITING_LABELS.map(([step, label]) => ({
      step,
      label,
      state: "waiting",
    })),
    outcome: { kind: "running" },
  };
}

function setStep(
  steps: StepView[],
  step: string,
  label: string,
  state: StepState,
): StepView[] {
  const known = steps.some((s) => s.step === step);
  if (!known) return [...steps, { step, label, state }]; // a step added on the backend later
  return steps.map((s) => (s.step === step ? { step, label, state } : s));
}

export function applyEvent(
  view: GenerationView,
  event: JobEvent,
): GenerationView {
  switch (event.type) {
    case "STEP_STARTED":
      return {
        ...view,
        steps: setStep(view.steps, event.stepName, event.label, "active"),
      };
    case "STEP_FINISHED":
      return {
        ...view,
        steps: setStep(view.steps, event.stepName, event.label, "done"),
      };
    case "RUN_FINISHED":
      return {
        ...view,
        outcome: { kind: "finished", planVersion: event.result.plan_version },
      };
    case "RUN_ERROR":
      return { ...view, outcome: { kind: "failed", message: event.message } };
    default:
      return view; // RUN_STARTED: nothing to show yet
  }
}

export function fromEvents(events: readonly JobEvent[]): GenerationView {
  return events.reduce(applyEvent, initialGeneration());
}

export function stepsDone(view: GenerationView): number {
  return view.steps.filter((s) => s.state === "done").length;
}

const EVENT_TYPES = new Set<JobEvent["type"]>([
  "RUN_STARTED",
  "STEP_STARTED",
  "STEP_FINISHED",
  "RUN_FINISHED",
  "RUN_ERROR",
]);

/** A stream message's data as an event, or null if it isn't one we know. */
export function parseJobEvent(data: string): JobEvent | null {
  try {
    const value: unknown = JSON.parse(data);
    if (
      typeof value === "object" &&
      value !== null &&
      "type" in value &&
      EVENT_TYPES.has(value.type as JobEvent["type"])
    ) {
      return value as JobEvent;
    }
  } catch {
    // not JSON: ignore it
  }
  return null;
}
