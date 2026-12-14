import { describe, expect, it } from "vitest";

import { emptyDraft, type Draft } from "./draft";
import {
  buildPayload,
  isSettled,
  missingEssentials,
  nextQuestion,
  previousQuestion,
  progress,
  resumeQuestion,
} from "./flow";
import { answerProblem } from "./validation";

function draft(overrides: Partial<Draft> = {}): Draft {
  return {
    ...emptyDraft("quick", new Date("2026-12-15T00:00:00Z")),
    ...overrides,
  };
}

describe("navigation", () => {
  it("moves through visible questions and stops at the ends", () => {
    const d = draft();
    expect(previousQuestion(d, "destination")).toBeNull();
    expect(nextQuestion(d, "destination")).toBe("starting_city");
    expect(nextQuestion(d, "budget")).toBe("pace"); // deep-only budget questions skipped
    expect(nextQuestion(d, "activities")).toBeNull(); // last essential → review
  });

  it("includes conditional questions once they apply", () => {
    const d = draft({ answers: { trip_type: ["trek"] } });
    expect(nextQuestion(d, "activities")).toBe("fitness");
    expect(progress(d, "fitness")).toEqual({ step: 12, total: 13 });
  });

  it("resumes at the saved question, or the first one not yet dealt with", () => {
    expect(resumeQuestion(draft({ current: "mood" }))).toBe("mood");
    const answered = draft({ answers: { destination: { kind: "suggest" } } });
    expect(resumeQuestion(answered)).toBe("starting_city");
    // A saved position that's no longer asked (deep question, quick mode) falls back.
    expect(resumeQuestion(draft({ current: "diet" }))).toBe("destination");
  });
});

describe("settled and missing", () => {
  it("treats skipped and 'surprise me' as settled", () => {
    const d = draft({
      mode: "deep",
      skipped: ["diet"],
      surpriseMe: ["stay_type"],
    });
    expect(isSettled("diet", d)).toBe(true);
    expect(isSettled("stay_type", d)).toBe(true);
    expect(isSettled("amenities", d)).toBe(false);
  });

  it("lists essentials still missing", () => {
    expect(
      missingEssentials(draft({ answers: { pace: "relaxed" } })),
    ).not.toContain("pace");
    expect(missingEssentials(draft())).toHaveLength(11);
  });
});

describe("buildPayload", () => {
  it("drops answers to questions that are no longer asked", () => {
    const d = draft({
      mode: "deep",
      answers: { trip_type: ["city"], swimming: true, diet: "veg" },
    });
    const payload = buildPayload(d);
    expect(payload.answers).toEqual({ trip_type: ["city"], diet: "veg" });
  });

  it("drops deep answers in quick mode, and keeps the mode", () => {
    const payload = buildPayload(
      draft({ answers: { pace: "packed", diet: "veg" } }),
    );
    expect(payload.mode).toBe("quick");
    expect(payload.answers).toEqual({ pace: "packed" });
  });

  it("keeps skip / surprise only for visible, unanswered, non-essential questions", () => {
    const d = draft({
      mode: "deep",
      answers: { diet: "veg" },
      skipped: ["diet", "amenities", "swimming"],
      surpriseMe: ["stay_type"],
    });
    const payload = buildPayload(d);
    expect(payload.skipped).toEqual(["amenities"]);
    expect(payload.surprise_me).toEqual(["stay_type"]);
  });
});

describe("answerProblem", () => {
  const today = "2026-12-15";
  it.each([
    [
      {
        dates: {
          kind: "exact" as const,
          start: "2026-12-10",
          end: "2026-12-12",
        },
      },
      "past",
    ],
    [
      {
        dates: {
          kind: "exact" as const,
          start: "2027-01-10",
          end: "2027-01-05",
        },
      },
      "on or after",
    ],
    [
      {
        dates: {
          kind: "exact" as const,
          start: "2027-01-01",
          end: "2027-02-15",
        },
      },
      "30 days",
    ],
    [
      { dates: { kind: "flexible" as const, month: "2026-11", num_days: 4 } },
      "passed",
    ],
  ])("flags bad dates %#", (answers, message) => {
    expect(answerProblem("dates", answers, today)).toContain(message);
  });

  it("accepts a valid trip starting today and the current month", () => {
    expect(
      answerProblem(
        "dates",
        { dates: { kind: "exact", start: today, end: today } },
        today,
      ),
    ).toBeNull();
    expect(
      answerProblem(
        "dates",
        { dates: { kind: "flexible", month: "2026-12", num_days: 3 } },
        today,
      ),
    ).toBeNull();
  });

  it("needs an age for each child", () => {
    const missingAge = {
      travellers: { adults: 2, children: 2, child_ages: [7] },
    };
    expect(answerProblem("travellers", missingAge, today)).toContain("age");
    const none = {
      travellers: { adults: 0, children: 0, child_ages: [], seniors: 0 },
    };
    expect(answerProblem("travellers", none, today)).toContain("at least one");
  });

  it("checks aim text, mood count and budget", () => {
    expect(
      answerProblem("aim", { aim: { value: "other" } }, today),
    ).not.toBeNull();
    expect(
      answerProblem(
        "mood",
        { mood: ["calm", "romantic", "rustic", "playful"] },
        today,
      ),
    ).not.toBeNull();
    expect(
      answerProblem("budget", { budget: { amount: 0 } }, today),
    ).not.toBeNull();
    expect(
      answerProblem("budget", { budget: { amount: 90000 } }, today),
    ).toBeNull();
  });
});

describe("regression: answering doesn't move the position", () => {
  it("a pinned position stays put after its question is answered", () => {
    const pinned = draft({ current: resumeQuestion(draft()) });
    const answered = {
      ...pinned,
      answers: { destination: { kind: "suggest" as const } },
    };
    expect(resumeQuestion(answered)).toBe("destination");
  });
});
