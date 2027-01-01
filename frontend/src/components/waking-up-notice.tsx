"use client";

import { useSyncExternalStore } from "react";

import { slowRequests } from "@/lib/api/client";

/**
 * Shown while an API request is unusually slow. On the free preview the backend sleeps after
 * 15 idle minutes and takes about a minute to wake (D-035); this says so instead of leaving
 * a spinner that looks broken.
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
          Waking up the planner. It sleeps when nobody&apos;s using it, so this
          can take up to a minute.
        </p>
      ) : null}
    </div>
  );
}
