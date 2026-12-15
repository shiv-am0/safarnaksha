"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { api, type ProblemDetails } from "@/lib/api/client";

import { rememberTrip } from "../trips/trip-access";
import { AnswersReview } from "./answers-review";
import { problemsByQuestion } from "./api-errors";
import { clearDraft, emptyDraft, loadDraft } from "./draft";
import { buildPayload, missingEssentials } from "./flow";
import type { SetAnswer } from "./inputs";
import { QUESTIONS } from "./questions";
import { describeAnswer } from "./summary";
import { useDraft } from "./use-draft";

class SaveError extends Error {
  constructor(readonly problem?: ProblemDetails) {
    super(problem?.title ?? "Couldn't save");
  }
}

/** Review all answers, fix anything, then save the trip (D-019: version 1 is created here). */
export function ReviewScreen() {
  const router = useRouter();
  const { draft, dispatch } = useDraft(
    () => loadDraft(window.localStorage) ?? emptyDraft("quick"),
  );
  const [showMissing, setShowMissing] = useState(false);
  const missing = missingEssentials(draft);

  const save = useMutation({
    mutationFn: async () => {
      const { data, error, response } = await api.POST("/api/v1/trips", {
        body: buildPayload(draft),
      });
      if (!data)
        throw new SaveError(
          response.status === 422 ? (error as ProblemDetails) : undefined,
        );
      return data;
    },
    onSuccess: (trip) => {
      rememberTrip(window.localStorage, trip.trip_id, {
        token: trip.anon_token,
        label: describeAnswer("destination", draft.answers) ?? "Your trip",
        savedAt: new Date().toISOString(),
      });
      clearDraft(window.localStorage);
      router.push(`/trip/${trip.trip_id}`);
    },
  });

  const set: SetAnswer = (id, value) => dispatch({ type: "answer", id, value });
  const serverProblems =
    save.error instanceof SaveError
      ? problemsByQuestion(save.error.problem)
      : {};
  const nothingYet = Object.keys(draft.answers).length === 0;

  if (nothingYet) {
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-10">
        <h1 className="type-h1">Nothing to review yet</h1>
        <p className="type-body text-ink-muted">
          Answer a few questions first, and they&apos;ll show up here.
        </p>
        <Link
          href="/plan/new?mode=quick"
          className="self-start type-label text-brand underline underline-offset-2"
        >
          Start a quick plan
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 pt-6 pb-28 sm:pb-10">
      <div className="flex flex-col gap-1">
        <h1 className="type-h1">Your answers</h1>
        <p className="type-body text-ink-muted">
          Check everything, change what you like, then save. You can still edit
          after saving.
        </p>
      </div>

      {showMissing && missing.length ? (
        <Notice tone="warning" title="A few answers are still needed">
          {missing.map((id) => QUESTIONS[id].reviewLabel).join(", ")}. Use
          Change next to each.
        </Notice>
      ) : null}
      {save.isError ? (
        <Notice tone="danger" title="Couldn't save your answers">
          {Object.keys(serverProblems).length
            ? "Some answers need a fix; they're marked below. Your answers are kept on this device."
            : "Something went wrong on our side. Your answers are kept on this device; try again in a moment."}
        </Notice>
      ) : null}

      <AnswersReview draft={draft} set={set} problems={serverProblems} />

      <div className="fixed inset-x-0 bottom-0 border-t border-line bg-surface-card/95 px-4 py-3 backdrop-blur sm:static sm:border-0 sm:bg-transparent sm:p-0">
        <div className="mx-auto flex max-w-3xl items-center gap-2">
          <Button
            variant="secondary"
            onClick={() => router.push(`/plan/new?mode=${draft.mode}`)}
          >
            Back to questions
          </Button>
          <Button
            className="ml-auto"
            loading={save.isPending}
            onClick={() => {
              if (missing.length) {
                setShowMissing(true);
                return;
              }
              save.mutate();
            }}
          >
            Save my answers
          </Button>
        </div>
      </div>
    </div>
  );
}
