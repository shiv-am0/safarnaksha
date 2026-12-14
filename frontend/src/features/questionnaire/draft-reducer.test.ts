import { describe, expect, it } from "vitest";

import { emptyDraft } from "./draft";
import { draftReducer } from "./draft-reducer";

const NOW = new Date("2026-12-15T12:00:00Z");
const start = emptyDraft("quick", new Date("2026-12-15T10:00:00Z"));

describe("draftReducer", () => {
  it("sets and clears answers and updates the timestamp", () => {
    const answered = draftReducer(
      start,
      { type: "answer", id: "pace", value: "relaxed" },
      NOW,
    );
    expect(answered.answers.pace).toBe("relaxed");
    expect(answered.updatedAt).toBe(NOW.toISOString());

    const cleared = draftReducer(
      answered,
      { type: "answer", id: "pace", value: null },
      NOW,
    );
    expect("pace" in cleared.answers).toBe(false);
  });

  it("skip and surprise remove the answer and replace each other", () => {
    const answered = draftReducer(
      start,
      { type: "answer", id: "diet", value: "veg" },
      NOW,
    );
    const skipped = draftReducer(answered, { type: "skip", id: "diet" }, NOW);
    expect(skipped.answers.diet).toBeUndefined();
    expect(skipped.skipped).toEqual(["diet"]);

    const surprise = draftReducer(
      skipped,
      { type: "surprise", id: "diet" },
      NOW,
    );
    expect(surprise.skipped).toEqual([]);
    expect(surprise.surpriseMe).toEqual(["diet"]);
  });

  it("answering clears an earlier skip", () => {
    const skipped = draftReducer(start, { type: "skip", id: "diet" }, NOW);
    const answered = draftReducer(
      skipped,
      { type: "answer", id: "diet", value: "jain" },
      NOW,
    );
    expect(answered.skipped).toEqual([]);
    expect(answered.answers.diet).toBe("jain");
  });

  it("moves position and switches mode without touching answers", () => {
    const moved = draftReducer(start, { type: "go", id: "budget" }, NOW);
    const deep = draftReducer(moved, { type: "mode", mode: "deep" }, NOW);
    expect(deep.current).toBe("budget");
    expect(deep.mode).toBe("deep");
    expect(deep.answers).toEqual({});
  });

  it("never mutates the previous state", () => {
    const frozen = Object.freeze({ ...start, answers: Object.freeze({}) });
    expect(() =>
      draftReducer(
        frozen,
        { type: "answer", id: "pace", value: "packed" },
        NOW,
      ),
    ).not.toThrow();
  });
});
