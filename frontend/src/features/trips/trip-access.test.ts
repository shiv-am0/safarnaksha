import { describe, expect, it } from "vitest";

import {
  TRIP_TOKENS_KEY,
  getTripToken,
  loadSavedTrips,
  rememberTrip,
} from "./trip-access";

class MemoryStorage {
  items = new Map<string, string>();
  getItem(key: string) {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.items.set(key, value);
  }
}

const ID_A = "6f1c0a52-7a0e-4b8e-9d55-1b7c2f0d9a11";
const ID_B = "0b6a2f88-3c1d-4e6f-8a9b-2c3d4e5f6a7b";

describe("trip access tokens", () => {
  it("remembers several trips and finds each token", () => {
    const storage = new MemoryStorage();
    rememberTrip(storage, ID_A, {
      token: "tok-a",
      label: "Manali",
      savedAt: "2026-12-15",
    });
    rememberTrip(storage, ID_B, {
      token: "tok-b",
      label: "Goa",
      savedAt: "2026-12-15",
    });

    expect(getTripToken(storage, ID_A)).toBe("tok-a");
    expect(getTripToken(storage, ID_B)).toBe("tok-b");
    expect(Object.keys(loadSavedTrips(storage))).toHaveLength(2);
  });

  it("returns nothing for unknown trips or a corrupted store", () => {
    const storage = new MemoryStorage();
    expect(getTripToken(storage, ID_A)).toBeNull();
    storage.setItem(TRIP_TOKENS_KEY, "{not json");
    expect(loadSavedTrips(storage)).toEqual({});
    storage.setItem(
      TRIP_TOKENS_KEY,
      JSON.stringify({ "not-a-uuid": { token: "x" } }),
    );
    expect(loadSavedTrips(storage)).toEqual({});
  });
});
