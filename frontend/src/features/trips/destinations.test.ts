import { describe, expect, it } from "vitest";

import {
  formatRoadTime,
  roundsLeftText,
  shouldSuggestFirst,
  type DestinationSuggestions,
} from "./destinations";

const EMPTY: DestinationSuggestions = { latest: null, rounds_left: 3 };

describe("formatRoadTime", () => {
  it("shows hours to the nearest half hour", () => {
    expect(formatRoadTime(810)).toBe("About 13.5 h by road");
    expect(formatRoadTime(780)).toBe("About 13 h by road");
    expect(formatRoadTime(60)).toBe("About 1 h by road");
  });

  it("shows minutes under an hour", () => {
    expect(formatRoadTime(30)).toBe("About 30 min by road");
  });
});

describe("shouldSuggestFirst", () => {
  it("asks once when nothing was suggested yet", () => {
    expect(shouldSuggestFirst(EMPTY, false)).toBe(true);
  });

  it("waits for the saved state, unsaved edits, and rounds left", () => {
    expect(shouldSuggestFirst(undefined, false)).toBe(false);
    expect(shouldSuggestFirst(EMPTY, true)).toBe(false);
    expect(shouldSuggestFirst({ latest: null, rounds_left: 0 }, false)).toBe(
      false,
    );
  });

  it("never repeats a saved round", () => {
    const saved: DestinationSuggestions = {
      rounds_left: 2,
      latest: {
        round: 1,
        input_version: 1,
        created_at: "2027-01-01T10:00:00Z",
        options: [],
      },
    };
    expect(shouldSuggestFirst(saved, false)).toBe(false);
  });
});

describe("roundsLeftText", () => {
  it("counts the rounds left and explains the end", () => {
    expect(roundsLeftText(2)).toBe("2 more rounds today.");
    expect(roundsLeftText(1)).toBe("1 more round today.");
    expect(roundsLeftText(0)).toContain("That's all the suggestions for today");
  });
});
