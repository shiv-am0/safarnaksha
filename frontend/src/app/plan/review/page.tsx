import type { Metadata } from "next";

import { ReviewClient } from "@/features/client-screens";

export const metadata: Metadata = { title: "Review your answers · TripWeaver" };

export default function ReviewPage() {
  return (
    <main className="flex flex-1 flex-col">
      <ReviewClient />
    </main>
  );
}
