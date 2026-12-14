"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { ProgressBar } from "@/components/ui/progress-bar";

import { clearDraft, emptyDraft, loadDraft, type Draft } from "./draft";
import { draftReducer, type DraftAction } from "./draft-reducer";
import {
  nextQuestion,
  previousQuestion,
  progress,
  resumeQuestion,
} from "./flow";
import { QuestionInput, type SetAnswer } from "./inputs";
import { isEssential, QUESTIONS } from "./questions";
import { SPEND_AREA } from "./options";
import type { Answers, Mode, QuestionId } from "./types";
import { useDraft } from "./use-draft";
import { answerProblem, localToday } from "./validation";

/**
 * Questions whose input shows a starting value before it's touched (a counter at 4, a
 * ranked list in default order). Pressing Next saves what's on screen, so what the
 * traveller saw is what gets saved.
 */
const SHOWN_DEFAULTS: Partial<{ [Q in QuestionId]: NonNullable<Answers[Q]> }> =
  {
    travellers: { adults: 1, children: 0, child_ages: [], seniors: 0 },
    driving_comfort: { max_hours_per_day: 4 },
    spend_priority: SPEND_AREA.map((option) => option.value),
  };

/** Start fresh (?fresh=1 from the landing page) or continue the saved draft. */
function initialDraft(mode: Mode, fresh: boolean): Draft {
  if (fresh) clearDraft(window.localStorage);
  const existing = fresh ? null : loadDraft(window.localStorage);
  // Asking for Deep on an existing Quick draft upgrades it; answers are kept.
  const draft = !existing
    ? emptyDraft(mode)
    : mode === "deep" && existing.mode === "quick"
      ? { ...existing, mode: "deep" as const }
      : existing;
  // Pin the position now. Without it, "current" would be recomputed as the first
  // unanswered question, and answering it would jump straight to the next screen.
  return { ...draft, current: resumeQuestion(draft) };
}

export function QuestionnaireScreen() {
  const router = useRouter();
  const params = useSearchParams();
  const requestedMode: Mode = params.get("mode") === "deep" ? "deep" : "quick";
  const fresh = params.get("fresh") === "1";
  const { draft, dispatch, storageWorks } = useDraft(() =>
    initialDraft(requestedMode, fresh),
  );
  const [error, setError] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  const current = resumeQuestion(draft);
  const question = QUESTIONS[current];
  const essential = isEssential(current);
  const { step, total } = progress(draft, current);

  // Drop ?fresh=1 from the URL so a reload continues instead of wiping the draft again.
  useEffect(() => {
    if (fresh) router.replace(`/plan/new?mode=${draft.mode}`);
  }, [fresh, draft.mode, router]);

  // Move keyboard and screen-reader focus to each new question.
  useEffect(() => {
    headingRef.current?.focus();
  }, [current]);

  const set: SetAnswer = (id, value) => {
    setError(null);
    dispatch({ type: "answer", id, value });
  };

  /** Apply an action, then move to the next question (or the review) in one step. */
  const advance = (action?: DraftAction) => {
    const after = action ? draftReducer(draft, action) : draft;
    const next = nextQuestion(after, current);
    setError(null);
    if (next) {
      dispatch({ type: "replace", draft: { ...after, current: next } });
    } else {
      dispatch({ type: "replace", draft: after });
      router.push("/plan/review");
    }
  };

  const onNext = () => {
    // Apply the value shown on screen first (if untouched), then check the answer.
    const shown = SHOWN_DEFAULTS[current];
    const useShown = draft.answers[current] == null && shown !== undefined;
    const answers = useShown
      ? { ...draft.answers, [current]: shown }
      : draft.answers;
    const problem =
      essential && answers[current] == null
        ? "Please answer this one to continue."
        : answerProblem(current, answers, localToday());
    if (problem) {
      setError(problem);
      return;
    }
    advance(
      useShown ? { type: "answer", id: current, value: shown } : undefined,
    );
  };

  const onBack = () => {
    const previous = previousQuestion(draft, current);
    setError(null);
    if (previous) dispatch({ type: "go", id: previous });
    else router.push("/");
  };

  const isLast = nextQuestion(draft, current) === null;

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-4 pt-6 pb-28 sm:pb-10">
      <div className="flex flex-col gap-2">
        <ProgressBar
          label={draft.mode === "quick" ? "Quick plan" : "Deep plan"}
          value={step}
          max={total}
          valueText={`Question ${step} of ${total}`}
        />
        <div className="flex flex-wrap items-center justify-between gap-2 type-caption text-ink-muted">
          <span aria-live="polite">
            {storageWorks
              ? "Answers are saved on this device as you go."
              : "This browser isn't letting us save, so keep this tab open."}
          </span>
          {draft.mode === "quick" ? (
            <button
              type="button"
              className="min-h-6 type-caption text-brand underline underline-offset-2"
              onClick={() => dispatch({ type: "mode", mode: "deep" })}
            >
              Want more detail? Switch to the deep plan
            </button>
          ) : null}
        </div>
      </div>

      <section aria-labelledby="question-title" className="flex flex-col gap-4">
        <h1
          id="question-title"
          ref={headingRef}
          tabIndex={-1}
          className="type-h2 outline-none"
        >
          {question.title}
        </h1>
        {question.hint ? (
          <p className="-mt-2 type-body text-ink-muted">{question.hint}</p>
        ) : null}
        <QuestionInput
          key={current}
          id={current}
          answers={draft.answers}
          set={set}
          legend={question.title}
          error={error ?? undefined}
        />
      </section>

      {/* Fixed to the bottom on phones, so the main action is within thumb reach. */}
      <div className="fixed inset-x-0 bottom-0 border-t border-line bg-surface-card/95 px-4 py-3 backdrop-blur sm:static sm:border-0 sm:bg-transparent sm:p-0">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center gap-2">
          <Button variant="secondary" onClick={onBack}>
            Back
          </Button>
          {!essential ? (
            <>
              <Button
                variant="tertiary"
                onClick={() => advance({ type: "skip", id: current })}
              >
                Skip
              </Button>
              <Button
                variant="delight"
                icon="leaf"
                onClick={() => advance({ type: "surprise", id: current })}
              >
                Surprise me
              </Button>
            </>
          ) : null}
          <Button className="ml-auto" onClick={onNext}>
            {isLast ? "Review answers" : "Next"}
          </Button>
        </div>
      </div>
    </div>
  );
}
