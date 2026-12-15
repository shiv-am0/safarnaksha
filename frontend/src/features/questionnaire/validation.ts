import { daysBetween } from "./format";
import type { Answers, QuestionId } from "./types";

/**
 * Checks before moving to the next screen, so mistakes show where they happen. The backend
 * checks everything again on save; these only give earlier, friendlier messages.
 * Returns a message, or null if the answer is fine (or empty: emptiness is handled by
 * "required" for essentials and Skip for the rest).
 */
export function answerProblem(
  id: QuestionId,
  answers: Answers,
  today: string,
): string | null {
  switch (id) {
    case "destination": {
      const d = answers.destination;
      if (
        d?.kind === "shortlist" &&
        (d.places.length < 2 || d.places.length > 3)
      ) {
        return "A shortlist needs 2 or 3 places.";
      }
      return null;
    }
    case "dates": {
      const d = answers.dates;
      if (d?.kind === "exact") {
        if (!d.start || !d.end) return "Pick both a start and an end date.";
        if (d.start < today) return "The trip can't start in the past.";
        if (d.end < d.start)
          return "The end date must be on or after the start date.";
        if (daysBetween(d.start, d.end) > 30)
          return "A trip can be at most 30 days.";
      }
      if (d?.kind === "flexible") {
        if (!d.month) return "Pick a month.";
        if (d.month < today.slice(0, 7))
          return "Pick a month that hasn't passed.";
        if (d.num_days < 1 || d.num_days > 30)
          return "Choose between 1 and 30 days.";
      }
      return null;
    }
    case "travellers": {
      const t = answers.travellers;
      if (!t) return null;
      const total = (t.adults ?? 0) + (t.children ?? 0) + (t.seniors ?? 0);
      if (total < 1) return "Add at least one traveller.";
      if (total > 20) return "Up to 20 travellers for now.";
      const ages = t.child_ages ?? [];
      if (
        ages.length !== (t.children ?? 0) ||
        ages.some((age) => age < 0 || age > 17)
      ) {
        return "Give an age (0–17) for each child.";
      }
      return null;
    }
    case "aim":
      return answers.aim?.value === "other" && !answers.aim.other_text?.trim()
        ? "Tell us the aim in a few words."
        : null;
    case "mood":
      return (answers.mood?.length ?? 0) > 3 ? "Pick up to 3 moods." : null;
    case "budget": {
      const amount = answers.budget?.amount;
      if (amount === undefined) return null;
      return Number.isInteger(amount) && amount > 0
        ? null
        : "Enter the budget as a whole number.";
    }
    case "anything_else":
      return (answers.anything_else?.length ?? 0) > 1000
        ? "Keep it under 1,000 characters."
        : null;
    default:
      return null;
  }
}

/** "YYYY-MM-DD" for today in the traveller's own time zone. */
export function localToday(now: Date = new Date()): string {
  const offsetMs = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offsetMs).toISOString().slice(0, 10);
}
