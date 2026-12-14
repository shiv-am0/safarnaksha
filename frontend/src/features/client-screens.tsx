"use client";

import dynamic from "next/dynamic";

import { PageSkeleton } from "@/components/page-skeleton";

/*
 * These screens read the browser's localStorage (drafts, trip tokens), which doesn't exist
 * on the server. `ssr: false` renders them only in the browser; the server sends the
 * skeleton, so there's never a mismatch between server HTML and the first browser render.
 */
export const QuestionnaireClient = dynamic(
  () =>
    import("./questionnaire/questionnaire-screen").then(
      (m) => m.QuestionnaireScreen,
    ),
  { ssr: false, loading: () => <PageSkeleton /> },
);

export const ReviewClient = dynamic(
  () => import("./questionnaire/review-screen").then((m) => m.ReviewScreen),
  { ssr: false, loading: () => <PageSkeleton /> },
);

export const TripClient = dynamic(
  () => import("./trips/trip-screen").then((m) => m.TripScreen),
  {
    ssr: false,
    loading: () => <PageSkeleton />,
  },
);

export const ContinuePlanningClient = dynamic(
  () => import("./landing/continue-planning").then((m) => m.ContinuePlanning),
  { ssr: false },
);
