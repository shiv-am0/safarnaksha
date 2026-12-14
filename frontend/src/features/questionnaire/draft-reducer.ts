import type { Draft } from "./draft";
import type { Answers, Mode, QuestionId } from "./types";

/**
 * Every change to the questionnaire goes through this one pure function (a "reducer":
 * (state, action) → new state). React's useReducer calls it; tests call it directly.
 */
export type DraftAction =
  | { type: "answer"; id: QuestionId; value: Answers[QuestionId] | null }
  | { type: "skip"; id: QuestionId }
  | { type: "surprise"; id: QuestionId }
  | { type: "go"; id: QuestionId }
  | { type: "mode"; mode: Mode }
  | { type: "replace"; draft: Draft };

const without = (list: QuestionId[], id: QuestionId) =>
  list.filter((item) => item !== id);

export function draftReducer(
  draft: Draft,
  action: DraftAction,
  now: Date = new Date(),
): Draft {
  const touched = (next: Omit<Draft, "updatedAt">): Draft => ({
    ...next,
    updatedAt: now.toISOString(),
  });

  switch (action.type) {
    case "answer": {
      const answers: Answers = { ...draft.answers };
      if (action.value == null) delete answers[action.id];
      else (answers as Record<QuestionId, unknown>)[action.id] = action.value;
      // Answering replaces an earlier Skip / Surprise me.
      return touched({
        ...draft,
        answers,
        skipped: without(draft.skipped, action.id),
        surpriseMe: without(draft.surpriseMe, action.id),
      });
    }
    case "skip":
    case "surprise": {
      const answers: Answers = { ...draft.answers };
      delete answers[action.id];
      const skipped = without(draft.skipped, action.id);
      const surpriseMe = without(draft.surpriseMe, action.id);
      return touched({
        ...draft,
        answers,
        skipped: action.type === "skip" ? [...skipped, action.id] : skipped,
        surpriseMe:
          action.type === "surprise" ? [...surpriseMe, action.id] : surpriseMe,
      });
    }
    case "go":
      return touched({ ...draft, current: action.id });
    case "mode":
      return touched({ ...draft, mode: action.mode });
    case "replace":
      return action.draft;
  }
}
