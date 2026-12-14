"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

import { visibleQuestions } from "./branching";
import type { Draft } from "./draft";
import { QuestionInput, type SetAnswer } from "./inputs";
import { isEssential, QUESTIONS, type Group } from "./questions";
import { describeAnswer } from "./summary";
import type { QuestionId } from "./types";
import { answerProblem, localToday } from "./validation";

const GROUP_TITLES: Record<Group, string> = {
  basics: "The basics",
  travellers: "Who's going",
  purpose: "Why and how",
  budget: "Budget",
  pace: "Pace",
  transport: "Getting about",
  stay: "Stays",
  activities: "Things to do",
  food: "Food",
  constraints: "Good to know",
  extras: "Extras",
};

interface AnswersReviewProps {
  draft: Draft;
  set: SetAnswer;
  /** Messages per question, e.g. from the server's 422 response. */
  problems?: Partial<Record<QuestionId, string>>;
}

/** Every asked question with its answer; "Change" edits it in place (PRD §5.1). */
export function AnswersReview({
  draft,
  set,
  problems = {},
}: AnswersReviewProps) {
  const [editing, setEditing] = useState<QuestionId | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const visible = visibleQuestions(draft.answers, draft.mode);

  const groups = new Map<Group, QuestionId[]>();
  for (const id of visible) {
    const group = QUESTIONS[id].group;
    groups.set(group, [...(groups.get(group) ?? []), id]);
  }

  const finishEditing = (id: QuestionId) => {
    const problem = answerProblem(id, draft.answers, localToday());
    if (problem) {
      setLocalError(problem);
      return;
    }
    setLocalError(null);
    setEditing(null);
  };

  const status = (id: QuestionId): string => {
    const summary = describeAnswer(id, draft.answers);
    if (summary) return summary;
    if (draft.surpriseMe.includes(id)) return "Surprise me";
    if (draft.skipped.includes(id)) return "Skipped";
    return isEssential(id)
      ? "Not answered yet"
      : "Not answered (we'll pick a sensible default)";
  };

  return (
    <div className="flex flex-col gap-6">
      {[...groups].map(([group, ids]) => (
        <section
          key={group}
          aria-labelledby={`group-${group}`}
          className="flex flex-col gap-2"
        >
          <h2 id={`group-${group}`} className="type-h3">
            {GROUP_TITLES[group]}
          </h2>
          <ul className="flex flex-col divide-y divide-line rounded-lg border border-line bg-surface-card">
            {ids.map((id) => {
              const problem = problems[id];
              const missing = isEssential(id) && draft.answers[id] == null;
              return (
                <li
                  key={id}
                  className="flex flex-col gap-3 p-4"
                  data-question={id}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="type-label">{QUESTIONS[id].reviewLabel}</p>
                      <p
                        className={
                          missing || problem
                            ? "type-body text-danger"
                            : "type-body break-words text-ink-muted"
                        }
                      >
                        {problem ?? status(id)}
                      </p>
                    </div>
                    {editing !== id ? (
                      <Button
                        variant="tertiary"
                        size="sm"
                        aria-label={`Change ${QUESTIONS[id].reviewLabel.toLowerCase()}`}
                        onClick={() => {
                          setLocalError(null);
                          setEditing(id);
                        }}
                      >
                        Change
                      </Button>
                    ) : null}
                  </div>
                  {editing === id ? (
                    <div className="flex flex-col gap-3 rounded-lg bg-surface-page p-3">
                      <p className="type-label">{QUESTIONS[id].title}</p>
                      <QuestionInput
                        id={id}
                        answers={draft.answers}
                        set={set}
                        legend={QUESTIONS[id].title}
                        error={localError ?? undefined}
                      />
                      <Button
                        variant="secondary"
                        className="self-start"
                        onClick={() => finishEditing(id)}
                      >
                        Done
                      </Button>
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}
