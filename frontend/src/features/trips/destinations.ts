import type { Schemas } from "@/lib/api/client";

export type DestinationSuggestions = Schemas["DestinationSuggestions"];
export type SuggestedDestination = Schemas["SuggestedDestination"];
type BudgetFit = SuggestedDestination["budget_fit"];

/** The chip shown for the model's budget estimate (PRD §10: "a budget fit estimate"). */
export const BUDGET_FIT: Record<
  BudgetFit,
  { label: string; tone: "success" | "warning" | "danger" }
> = {
  fits: { label: "Fits your budget", tone: "success" },
  tight: { label: "Tight on budget", tone: "warning" },
  over: { label: "Over your budget", tone: "danger" },
};

/** 810 → "About 13.5 h by road"; 30 → "About 30 min by road". Always an estimate. */
export function formatRoadTime(minutes: number): string {
  if (minutes < 60) return `About ${minutes} min by road`;
  const hours = Math.round((minutes / 60) * 2) / 2; // nearest half hour
  return `About ${hours} h by road`;
}

/**
 * Make the first round by ourselves only once, when nothing was suggested yet. Reloads then
 * show the saved round instead of spending another AI call.
 */
export function shouldSuggestFirst(
  data: DestinationSuggestions | undefined,
  unsavedChanges: boolean,
): boolean {
  return (
    data !== undefined &&
    data.latest === null &&
    data.rounds_left > 0 &&
    !unsavedChanges
  );
}

/** Caption under "Show me 3 others". */
export function roundsLeftText(roundsLeft: number): string {
  if (roundsLeft === 0)
    return "That's all the suggestions for today. Pick one, or choose a place yourself in your answers below.";
  return roundsLeft === 1
    ? "1 more round today."
    : `${roundsLeft} more rounds today.`;
}
