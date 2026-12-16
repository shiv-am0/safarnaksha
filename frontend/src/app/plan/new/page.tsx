import type { Metadata } from "next";
import { Suspense } from "react";

import { PageSkeleton } from "@/components/page-skeleton";
import { QuestionnaireClient } from "@/features/client-screens";

export const metadata: Metadata = { title: "Plan your trip · Safarnaksha" };

export default function NewPlanPage() {
  return (
    <main className="flex flex-1 flex-col">
      {/* The questionnaire reads ?mode= from the URL, which needs a Suspense boundary. */}
      <Suspense fallback={<PageSkeleton />}>
        <QuestionnaireClient />
      </Suspense>
    </main>
  );
}
