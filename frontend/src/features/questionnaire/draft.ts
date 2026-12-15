import { z } from "zod";

import * as O from "./options";
import { QUESTION_ORDER } from "./questions";
import type { Answers, Mode, QuestionId } from "./types";

/**
 * The questionnaire in progress, autosaved in the browser (D-019). It's read back from
 * localStorage, which is untrusted (old app versions, other tabs, hand edits), so it's
 * parsed with Zod: anything that doesn't match is discarded instead of crashing a screen.
 */
export interface Draft {
  version: 1;
  mode: Mode;
  answers: Answers;
  skipped: QuestionId[];
  surpriseMe: QuestionId[];
  /** Where the traveller was, to resume there. */
  current: QuestionId | null;
  updatedAt: string;
}

export const DRAFT_STORAGE_KEY = "tw:questionnaire-draft:v1";

function enumOf<const V extends string>(options: readonly { value: V }[]) {
  return z.enum(options.map((option) => option.value) as [V, ...V[]]);
}

const listOf = <T extends z.ZodType>(item: T) => z.array(item).nullish();

const placeRef = z.object({
  place_id: z.string(),
  name: z.string(),
  region: z.string().nullish(),
  country_code: z.string(),
  tags: z.array(z.string()).optional(),
});

/** Mirrors the generated `Answers` type; the annotation makes any drift a type error. */
export const answersSchema = z.object({
  destination: z
    .discriminatedUnion("kind", [
      z.object({ kind: z.literal("place"), place: placeRef }),
      z.object({ kind: z.literal("shortlist"), places: z.array(placeRef) }),
      z.object({ kind: z.literal("suggest") }),
    ])
    .nullish(),
  starting_city: placeRef.nullish(),
  dates: z
    .discriminatedUnion("kind", [
      z.object({
        kind: z.literal("exact"),
        start: z.string(),
        end: z.string(),
      }),
      z.object({
        kind: z.literal("flexible"),
        month: z.string(),
        num_days: z.number().int(),
      }),
    ])
    .nullish(),
  travellers: z
    .object({
      adults: z.number().int().optional(),
      children: z.number().int().optional(),
      child_ages: z.array(z.number().int()).optional(),
      seniors: z.number().int().optional(),
    })
    .nullish(),
  group_type: enumOf(O.GROUP_TYPE).nullish(),
  aim: z
    .object({ value: enumOf(O.AIM), other_text: z.string().nullish() })
    .nullish(),
  mood: listOf(enumOf(O.MOOD)),
  trip_type: listOf(enumOf(O.TRIP_TYPE)),
  budget: z
    .object({ amount: z.number(), currency: enumOf(O.CURRENCY).optional() })
    .nullish(),
  budget_covers: listOf(enumOf(O.BUDGET_COVERS)),
  spend_priority: listOf(enumOf(O.SPEND_AREA)),
  budget_flexibility: enumOf(O.FLEXIBILITY).nullish(),
  pace: enumOf(O.PACE).nullish(),
  day_rhythm: z
    .object({
      start: enumOf(O.DAY_START).optional(),
      night_owl: z.boolean().optional(),
    })
    .nullish(),
  max_travel_time: enumOf(O.MAX_TRAVEL_TIME).nullish(),
  getting_there: enumOf(O.GETTING_THERE).nullish(),
  getting_around: listOf(enumOf(O.GETTING_AROUND)),
  driving_comfort: z.object({ max_hours_per_day: z.number().int() }).nullish(),
  stay_type: listOf(enumOf(O.STAY_TYPE)),
  comfort_level: enumOf(O.COMFORT_LEVEL).nullish(),
  amenities: listOf(enumOf(O.AMENITY)),
  stay_location: listOf(enumOf(O.STAY_LOCATION)),
  stay_changes: enumOf(O.STAY_CHANGES).nullish(),
  activities: listOf(enumOf(O.ACTIVITY)),
  must_do_avoid: z
    .object({
      must_do: z.array(z.string()).optional(),
      must_avoid: z.array(z.string()).optional(),
    })
    .nullish(),
  fitness: enumOf(O.FITNESS).nullish(),
  altitude_comfort: enumOf(O.ALTITUDE_COMFORT).nullish(),
  swimming: z.boolean().nullish(),
  diet: enumOf(O.DIET).nullish(),
  food_adventure: enumOf(O.FOOD_ADVENTURE).nullish(),
  allergies: z.string().nullish(),
  accessibility: z
    .object({
      needs: z.array(enumOf(O.ACCESSIBILITY)).optional(),
      other_text: z.string().nullish(),
    })
    .nullish(),
  crowd_tolerance: enumOf(O.CROWD_TOLERANCE).nullish(),
  weather_preference: listOf(enumOf(O.WEATHER_AVOID)),
  nationality: z.string().nullish(),
  special_occasions: listOf(
    z.object({
      kind: enumOf(O.OCCASION_KIND),
      date: z.string(),
      note: z.string().nullish(),
    }),
  ),
  sustainability: z.boolean().nullish(),
  anything_else: z.string().nullish(),
}) satisfies z.ZodType<Answers>;

const questionId = z.enum(QUESTION_ORDER);

const draftSchema = z.object({
  version: z.literal(1),
  mode: z.enum(["quick", "deep"]),
  answers: answersSchema,
  skipped: z.array(questionId),
  surpriseMe: z.array(questionId),
  current: questionId.nullable(),
  updatedAt: z.string(),
}) satisfies z.ZodType<Draft>;

export function emptyDraft(mode: Mode, now: Date = new Date()): Draft {
  return {
    version: 1,
    mode,
    answers: {},
    skipped: [],
    surpriseMe: [],
    current: null,
    updatedAt: now.toISOString(),
  };
}

type KeyValueStore = Pick<Storage, "getItem" | "setItem" | "removeItem">;

/** The saved draft, or null if there is none or it can't be trusted. */
export function loadDraft(storage: KeyValueStore): Draft | null {
  let raw: string | null;
  try {
    raw = storage.getItem(DRAFT_STORAGE_KEY);
  } catch {
    return null; // storage blocked (private mode, disabled site data)
  }
  if (raw === null) return null;
  try {
    const parsed = draftSchema.safeParse(JSON.parse(raw));
    return parsed.success ? parsed.data : null;
  } catch {
    return null; // not JSON
  }
}

/** Returns false if the browser refused (full or blocked storage); the app keeps working. */
export function saveDraft(storage: KeyValueStore, draft: Draft): boolean {
  try {
    storage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(draft));
    return true;
  } catch {
    return false;
  }
}

export function clearDraft(storage: KeyValueStore): void {
  try {
    storage.removeItem(DRAFT_STORAGE_KEY);
  } catch {
    // nothing to do
  }
}
