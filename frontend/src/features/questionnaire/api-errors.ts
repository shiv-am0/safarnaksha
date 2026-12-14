import type { ProblemDetails } from "@/lib/api/client";

import { QUESTION_ORDER } from "./questions";
import type { QuestionId } from "./types";

const QUESTION_IDS = new Set<string>(QUESTION_ORDER);

/**
 * Turn a problem+json response into messages per question. Error locations look like
 * ["answers", "budget"] (our checks) or ["body", "answers", "mood"] (FastAPI validation);
 * the question ID is whatever follows "answers".
 */
export function problemsByQuestion(
  problem: ProblemDetails | undefined,
): Partial<Record<QuestionId, string>> {
  const result: Partial<Record<QuestionId, string>> = {};
  for (const error of problem?.errors ?? []) {
    const loc = Array.isArray(error.loc) ? error.loc.map(String) : [];
    const id = loc[loc.indexOf("answers") + 1];
    if (
      loc.includes("answers") &&
      id &&
      QUESTION_IDS.has(id) &&
      !(id in result)
    ) {
      const message =
        typeof error.msg === "string" ? error.msg : "Check this answer.";
      result[id as QuestionId] = message.replace(/^Value error, /, "");
    }
  }
  return result;
}
