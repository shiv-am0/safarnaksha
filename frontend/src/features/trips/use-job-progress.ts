"use client";

import { useEffect, useEffectEvent, useReducer, useState } from "react";

import type { Schemas } from "@/lib/api/client";
import { readSse, SseHttpError } from "@/lib/sse";

import {
  applyEvent,
  fromEvents,
  parseJobEvent,
  type GenerationView,
} from "./generation";

type JobView = Schemas["JobView"];

const MAX_FAILURES = 5;

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => {
      clearTimeout(timer);
      resolve();
    });
  });
}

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
    let lastId = startAfter;
    let failures = 0;
    let finished = false;

    async function follow() {
      while (!abort.signal.aborted && !finished) {
        try {
          await readSse(`/api/v1/jobs/${job.job_id}/events`, {
            headers: {
              "X-Trip-Token": token,
              ...(lastId >= 0 ? { "Last-Event-ID": String(lastId) } : {}),
            },
            signal: abort.signal,
            onMessage: (message) => {
              const event = parseJobEvent(message.data);
              if (!event) return;
              if (message.id) lastId = Number(message.id);
              failures = 0;
              dispatch(event);
              if (event.type === "RUN_FINISHED" || event.type === "RUN_ERROR") {
                finished = true;
              }
            },
          });
        } catch (error) {
          if (abort.signal.aborted) return;
          const gone = error instanceof SseHttpError && error.status < 500;
          failures += 1;
          if (gone || failures >= MAX_FAILURES) {
            setConnectionLost(true);
            return;
          }
          await sleep(1000 * 2 ** (failures - 1), abort.signal); // 1, 2, 4, 8 s
        }
      }
      if (finished) ended();
    }

    void follow();
    return () => abort.abort();
  }, [running, job.job_id, startAfter, token]);

  return { view, connectionLost };
}
