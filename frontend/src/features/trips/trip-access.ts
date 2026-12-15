import { z } from "zod";

/**
 * Trip access tokens, kept in this browser (D-007: anonymous-first). The token is the only
 * way to open or change a saved trip until accounts exist (v1): clearing site data loses it.
 */
export const TRIP_TOKENS_KEY = "tw:trip-tokens:v1";

const savedTripSchema = z.object({
  token: z.string().min(1).max(100),
  label: z.string().max(200),
  savedAt: z.string(),
});
export type SavedTrip = z.infer<typeof savedTripSchema>;

const storeSchema = z.record(z.string().uuid(), savedTripSchema);

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

export function loadSavedTrips(
  storage: KeyValueStore,
): Record<string, SavedTrip> {
  try {
    const raw = storage.getItem(TRIP_TOKENS_KEY);
    if (!raw) return {};
    const parsed = storeSchema.safeParse(JSON.parse(raw));
    return parsed.success ? parsed.data : {};
  } catch {
    return {};
  }
}

export function getTripToken(
  storage: KeyValueStore,
  tripId: string,
): string | null {
  return loadSavedTrips(storage)[tripId]?.token ?? null;
}

export function rememberTrip(
  storage: KeyValueStore,
  tripId: string,
  trip: SavedTrip,
): boolean {
  try {
    storage.setItem(
      TRIP_TOKENS_KEY,
      JSON.stringify({ ...loadSavedTrips(storage), [tripId]: trip }),
    );
    return true;
  } catch {
    return false;
  }
}
