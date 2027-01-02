"use client";

import { useSyncExternalStore } from "react";

import { slowRequests } from "@/lib/api/client";

/**
 * Shown while an API request is unusually slow. Free hosting starts the backend on demand
 * after a quiet spell (a few seconds on Vercel, about a minute on Render; D-035, D-036); this
 * says so instead of leaving a spinner that looks broken.
 */
export function WakingUpNotice() {
  // useSyncExternalStore: React's way to read a value kept outside React (the tracker).
  const slow = useSyncExternalStore(
    slowRequests.subscribe,
    slowRequests.isSlow,
    () => false, // server render: nothing is slow yet
  );
  return (
    <div role="status" aria-live="polite">
      {slow ? (
        <p className="bg-accent-soft px-4 py-2 text-center type-body-sm text-accent-ink">
          Waking up the planner. The first visit after a quiet spell takes a
          little longer.
        </p>
      ) : null}
    </div>
  );
}
