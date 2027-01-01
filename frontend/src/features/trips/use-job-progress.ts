"use client";

import { useEffect, useEffectEvent, useReducer, useState } from "react";

import type { Schemas } from "@/lib/api/client";

import { followJob } from "./follow-job";
import { applyEvent, fromEvents, type GenerationView } from "./generation";

type JobView = Schemas["JobView"];

/**
 * Follow a running job's live events. Starts from the events the page already has, then
 * reads the stream; after a dropped connection it reconnects with `Last-Event-ID`, so no
 * event is shown twice. `onEnd` runs once the job finished or failed.
 * Mount it with `key={job.job_id}`: a new job starts from fresh state.
 */
export function useJobProgress(
  job: JobView,
  token: string,
  onEnd: () => void,
): { view: GenerationView; connectionLost: boolean } {
  const [view, dispatch] = useReducer(applyEvent, job.events, fromEvents);
  const [connectionLost, setConnectionLost] = useState(false);
  // Where the stream starts: after the events the page had on mount. Fixed, so a later
  // refetch of the trip can't make it skip events this view hasn't seen. (Seeing an event
  // twice is harmless: applying it again gives the same view.)
  const [startAfter] = useState(job.events.length - 1);
  const ended = useEffectEvent(onEnd);
  const running = job.status === "running";

  useEffect(() => {
    if (!running) return;
    const abort = new AbortController();
    void followJob({
      jobId: job.job_id,
      token,
      startAfter,
      signal: abort.signal,
      onEvent: dispatch,
    }).then((result) => {
      if (result === "finished") ended();
      if (result === "lost") setConnectionLost(true);
    });
    return () => abort.abort();
  }, [running, job.job_id, startAfter, token]);

  return { view, connectionLost };
}
