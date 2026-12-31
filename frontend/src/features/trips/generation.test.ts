import { describe, expect, it } from "vitest";

import {
  applyEvent,
  fromEvents,
  initialGeneration,
  parseJobEvent,
  stepsDone,
  type JobEvent,
} from "./generation";

const IDS = {
  threadId: "6f1c0a52-7a0e-4b8e-9d55-1b7c2f0d9a11",
  runId: "0b6a2f88-3c1d-4e6f-8a9b-2c3d4e5f6a7b",
};

describe("planning progress", () => {
  it("starts with every step waiting", () => {
    const view = initialGeneration();

    expect(view.steps.map((s) => s.step)).toEqual([
      "destination",
      "strategy",
      "retrieve",
      "score",
      "schedule",
      "compose",
      "critics",
      "save",
    ]);
    expect(view.steps.every((s) => s.state === "waiting")).toBe(true);
    expect(view.outcome).toEqual({ kind: "running" });
  });

  it("shows the backend's words as steps start and finish", () => {
    const view = fromEvents([
      { type: "RUN_STARTED", ...IDS },
      {
        type: "STEP_STARTED",
        stepName: "destination",
        label: "Checking your destination",
      },
      {
        type: "STEP_FINISHED",
        stepName: "destination",
        label: "Planning Manali",
      },
      {
        type: "STEP_STARTED",
        stepName: "strategy",
        label: "Shaping your days",
      },
    ]);

    expect(view.steps.slice(0, 3)).toEqual([
      { step: "destination", label: "Planning Manali", state: "done" },
      { step: "strategy", label: "Shaping your days", state: "active" },
      { step: "retrieve", label: "Find real places", state: "waiting" },
    ]);
    expect(stepsDone(view)).toBe(1);
  });

  it("ends with the plan version or the error message", () => {
    const finished = applyEvent(initialGeneration(), {
      type: "RUN_FINISHED",
      ...IDS,
      result: { plan_version: 2 },
    });
    const failed = applyEvent(initialGeneration(), {
      type: "RUN_ERROR",
      message: "Planning took too long. Please try again.",
    });

    expect(finished.outcome).toEqual({ kind: "finished", planVersion: 2 });
    expect(failed.outcome).toEqual({
      kind: "failed",
      message: "Planning took too long. Please try again.",
    });
  });

  it("keeps a step it doesn't know, at the end", () => {
    const view = applyEvent(initialGeneration(), {
      type: "STEP_STARTED",
      stepName: "weather",
      label: "Checking the weather",
    });

    expect(view.steps.at(-1)).toEqual({
      step: "weather",
      label: "Checking the weather",
      state: "active",
    });
  });
});

describe("parseJobEvent", () => {
  it("accepts known event types only", () => {
    const event: JobEvent = { type: "RUN_ERROR", message: "Stopped." };

    expect(parseJobEvent(JSON.stringify(event))).toEqual(event);
    expect(parseJobEvent('{"type":"SOMETHING_ELSE"}')).toBeNull();
    expect(parseJobEvent("not json")).toBeNull();
    expect(parseJobEvent("null")).toBeNull();
  });
});
