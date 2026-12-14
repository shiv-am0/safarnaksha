import { visibleQuestions } from "./branching";
import type { Draft } from "./draft";
import { isEssential } from "./questions";
import type { Answers, QuestionId, RawAnswers } from "./types";

/** Answered, skipped or "Surprise me": the traveller has dealt with this question. */
export function isSettled(id: QuestionId, draft: Draft): boolean {
  return (
    draft.answers[id] != null ||
    draft.skipped.includes(id) ||
    draft.surpriseMe.includes(id)
  );
}

/** Where to resume: the saved position if still asked, else the first unsettled question. */
export function resumeQuestion(draft: Draft): QuestionId {
  const visible = visibleQuestions(draft.answers, draft.mode);
  if (draft.current && visible.includes(draft.current)) return draft.current;
  return (
    visible.find((id) => !isSettled(id, draft)) ??
    visible[visible.length - 1] ??
    "destination"
  );
}

/** The next question after `current`, or null at the end (→ review). */
export function nextQuestion(
  draft: Draft,
  current: QuestionId,
): QuestionId | null {
  const visible = visibleQuestions(draft.answers, draft.mode);
  return visible[visible.indexOf(current) + 1] ?? null;
}

/** The question before `current`, or null at the start. */
export function previousQuestion(
  draft: Draft,
  current: QuestionId,
): QuestionId | null {
  const visible = visibleQuestions(draft.answers, draft.mode);
  const index = visible.indexOf(current);
  return index > 0 ? (visible[index - 1] ?? null) : null;
}

export function progress(
  draft: Draft,
  current: QuestionId,
): { step: number; total: number } {
  const visible = visibleQuestions(draft.answers, draft.mode);
  return {
    step: Math.max(visible.indexOf(current), 0) + 1,
    total: visible.length,
  };
}

/** Essential questions still missing an answer (they can't be skipped). */
export function missingEssentials(draft: Draft): QuestionId[] {
  return visibleQuestions(draft.answers, draft.mode).filter(
    (id) => isEssential(id) && draft.answers[id] == null,
  );
}

/**
 * The request body for saving. Only questions that are still asked are sent: if the
 * traveller answered "swimming" and then removed the beach, that answer is dropped, so the
 * backend never sees stale answers (the draft keeps it in case they add the beach back).
 */
export function buildPayload(draft: Draft): RawAnswers {
  const visible = visibleQuestions(draft.answers, draft.mode);
  const answers: Answers = {};
  for (const id of visible) {
    const value = draft.answers[id];
    if (value != null) (answers as Record<QuestionId, unknown>)[id] = value;
  }
  const unanswered = (id: QuestionId) =>
    visible.includes(id) && !isEssential(id) && answers[id] == null;
  return {
    schema_version: 1,
    mode: draft.mode,
    answers,
    skipped: draft.skipped.filter(unanswered),
    surprise_me: draft.surpriseMe.filter(unanswered),
  };
}
