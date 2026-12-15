import { describe, expect, it } from "vitest";

import { answersSchema } from "./draft";
import { QUESTION_ORDER, QUESTIONS } from "./questions";

describe("question registry", () => {
  it("orders every question exactly once", () => {
    expect(new Set(QUESTION_ORDER).size).toBe(QUESTION_ORDER.length);
    expect([...QUESTION_ORDER].sort()).toEqual(Object.keys(QUESTIONS).sort());
  });

  it("has the 11 essential questions of PRD §5.2 (the backend requires the same set)", () => {
    const essentials = QUESTION_ORDER.filter(
      (id) => QUESTIONS[id].visibility === "essential",
    );
    expect(essentials).toEqual([
      "destination",
      "starting_city",
      "dates",
      "travellers",
      "group_type",
      "aim",
      "mood",
      "trip_type",
      "budget",
      "pace",
      "activities",
    ]);
  });

  it("covers every answer the draft schema knows", () => {
    expect(Object.keys(answersSchema.shape).sort()).toEqual(
      [...QUESTION_ORDER].sort(),
    );
  });

  it("asks questions in the traveller's voice", () => {
    for (const id of QUESTION_ORDER) {
      expect(QUESTIONS[id].title).toMatch(/\?$/);
    }
  });
});
