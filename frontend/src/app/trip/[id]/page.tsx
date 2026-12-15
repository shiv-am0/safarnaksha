import type { Metadata } from "next";

import { TripClient } from "@/features/client-screens";

export const metadata: Metadata = {
  title: "Your trip · TripWeaver",
  robots: { index: false },
};

export default function TripPage() {
  return (
    <main className="flex flex-1 flex-col">
      <TripClient />
    </main>
  );
}
