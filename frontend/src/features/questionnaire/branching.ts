import { QUESTION_ORDER, QUESTIONS } from "./questions";
import type { Answers, Mode, PlaceRef, QuestionId } from "./types";

/**
 * Adaptive branching (PRD §5.3): which questions to ask, given the answers so far.
 *
 * Pure functions: same answers in, same questions out, no state, no browser APIs. That's
 * what makes the rules easy to unit-test and safe to call on every render.
 */

/** Destination tags that mean "this trip may go high" (same set as the backend). */
const MOUNTAIN_TAGS = new Set(["mountain", "hill_station", "high_altitude"]);

/** The places a destination answer names: one place, a shortlist, or none ("suggest"). */
export function destinationPlaces(
  destination: Answers["destination"],
): PlaceRef[] {
  // `destination` is a discriminated union: TypeScript narrows its type by `kind`,
  // so inside each case it knows exactly which fields exist.
  switch (destination?.kind) {
    case "place":
      return [destination.place];
    case "shortlist":
      return destination.places;
    default:
      return []; // "suggest", or not answered yet
  }
}

/** True if `list` (which may be missing) contains any of `values`. */
function hasAny<T>(
  list: readonly T[] | null | undefined,
  ...values: T[]
): boolean {
  return values.some((value) => list?.includes(value) ?? false);
}

/**
 * The rule for each conditional question. A `Record` over exactly the conditional IDs
 * would be stricter, but a switch keeps each rule next to a short comment.
 */
function conditionHolds(id: QuestionId, answers: Answers): boolean {
  const places = destinationPlaces(answers.destination);
  switch (id) {
    case "driving_comfort":
      // Road trip, or driving yourselves there or around.
      return (
        hasAny(answers.trip_type, "road_trip") ||
        hasAny(answers.getting_around, "self_drive") ||
        answers.getting_there === "self_drive"
      );
    case "fitness":
      // Physically demanding trips, seniors, or any accessibility need.
      return (
        hasAny(answers.trip_type, "trek", "adventure") ||
        (answers.travellers?.seniors ?? 0) > 0 ||
        (answers.accessibility?.needs?.length ?? 0) > 0
      );
    case "altitude_comfort":
      // A trek, or a destination tagged as mountainous.
      return (
        hasAny(answers.trip_type, "trek") ||
        places.some((place) =>
          place.tags?.some((tag) => MOUNTAIN_TAGS.has(tag)),
        )
      );
    case "swimming":
      return (
        hasAny(answers.trip_type, "beach") ||
        hasAny(answers.activities, "water_sports")
      );
    case "nationality": {
      // Only when we know both ends and they're in different countries (visa hints).
      const home = answers.starting_city?.country_code;
      return (
        home !== undefined &&
        places.some((place) => place.country_code !== home)
      );
    }
    default:
      return false; // not a conditional question
  }
}

/** Should question `id` be asked, given the answers so far and the mode? */
export function isVisible(
  id: QuestionId,
  answers: Answers,
  mode: Mode,
): boolean {
  switch (QUESTIONS[id].visibility) {
    case "essential":
      return true;
    case "deep":
      return mode === "deep";
    case "conditional":
      // Asked in both modes when relevant: fitness and altitude are safety questions,
      // so a Quick-mode trek still asks them.
      return conditionHolds(id, answers);
  }
}

/** The questions to ask, in screen order. */
export function visibleQuestions(answers: Answers, mode: Mode): QuestionId[] {
  return QUESTION_ORDER.filter((id) => isVisible(id, answers, mode));
}
