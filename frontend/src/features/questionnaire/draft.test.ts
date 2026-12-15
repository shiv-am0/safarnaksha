import { beforeEach, describe, expect, it } from "vitest";

import {
  DRAFT_STORAGE_KEY,
  clearDraft,
  emptyDraft,
  loadDraft,
  saveDraft,
  type Draft,
} from "./draft";

/** An in-memory stand-in for localStorage. */
class MemoryStorage {
  private items = new Map<string, string>();
  getItem(key: string) {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.items.set(key, value);
  }
  removeItem(key: string) {
    this.items.delete(key);
  }
}

class BrokenStorage {
  getItem(): string | null {
    throw new Error("SecurityError");
  }
  setItem(): void {
    throw new Error("QuotaExceededError");
  }
  removeItem(): void {
    throw new Error("SecurityError");
  }
}

function sampleDraft(): Draft {
  return {
    ...emptyDraft("quick", new Date("2026-12-15T10:00:00Z")),
    answers: {
      destination: {
        kind: "place",
        place: {
          place_id: "fake:manali",
          name: "Manali",
          country_code: "IN",
          tags: ["mountain"],
        },
      },
      travellers: { adults: 2, children: 1, child_ages: [7], seniors: 0 },
      mood: ["calm", "playful"],
      budget: { amount: 90000 },
    },
    skipped: ["diet"],
    current: "budget",
  };
}

describe("draft storage", () => {
  let storage: MemoryStorage;
  beforeEach(() => {
    storage = new MemoryStorage();
  });

  it("round-trips a draft", () => {
    expect(saveDraft(storage, sampleDraft())).toBe(true);
    expect(loadDraft(storage)).toEqual(sampleDraft());
  });

  it("returns null when nothing is saved, or after clearing", () => {
    expect(loadDraft(storage)).toBeNull();
    saveDraft(storage, sampleDraft());
    clearDraft(storage);
    expect(loadDraft(storage)).toBeNull();
  });

  it.each([
    ["not JSON", "{oops"],
    ["wrong version", JSON.stringify({ ...sampleDraft(), version: 2 })],
    [
      "unknown mood",
      JSON.stringify({ ...sampleDraft(), answers: { mood: ["sleepy"] } }),
    ],
    [
      "unknown question id",
      JSON.stringify({ ...sampleDraft(), skipped: ["shoe_size"] }),
    ],
    [
      "wrong shape",
      JSON.stringify({ ...sampleDraft(), answers: { travellers: "two" } }),
    ],
  ])("discards a draft it can't trust (%s)", (_, raw) => {
    storage.setItem(DRAFT_STORAGE_KEY, raw);
    expect(loadDraft(storage)).toBeNull();
  });

  it("keeps working when the browser blocks storage", () => {
    const broken = new BrokenStorage();
    expect(loadDraft(broken)).toBeNull();
    expect(saveDraft(broken, sampleDraft())).toBe(false);
    expect(() => clearDraft(broken)).not.toThrow();
  });
});
