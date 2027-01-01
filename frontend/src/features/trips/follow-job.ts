import { readSse, SseHttpError } from "@/lib/sse";

import { parseJobEvent, type JobEvent } from "./generation";

const MAX_FAILURES = 5;
/** Pause before reopening a stream the server (or a proxy) closed normally. */
const REOPEN_DELAY_MS = 1000;

export type FollowResult = "finished" | "lost" | "aborted";

export interface FollowJobOptions {
  jobId: string;
  token: string;
  /** The last event number already shown (-1 for none): the stream resumes after it. */
  startAfter: number;
  signal: AbortSignal;
  onEvent: (event: JobEvent) => void;
  /** Injected in tests; the real stream reader and timer otherwise. */
  read?: typeof readSse;
  wait?: (ms: number, signal: AbortSignal) => Promise<void>;
}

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
 * Follow a job's live events until it finishes. A stream can end early without an error:
 * the server closes it after 3 minutes, and a host's proxy (Vercel on the free preview) may
 * cut long responses. That's not a failure: reopen it with `Last-Event-ID` after a short
 * pause, so progress resumes with no event shown twice. Real errors back off (1, 2, 4, 8 s)
 * and give up after 5 in a row, or at once on a 4xx (the job or access is gone).
 */
export async function followJob({
  jobId,
  token,
  startAfter,
  signal,
  onEvent,
  read = readSse,
  wait = sleep,
}: FollowJobOptions): Promise<FollowResult> {
  let lastId = startAfter;
  let failures = 0;
  let finished = false;

  while (!signal.aborted) {
    try {
      await read(`/api/v1/jobs/${jobId}/events`, {
        headers: {
          "X-Trip-Token": token,
          ...(lastId >= 0 ? { "Last-Event-ID": String(lastId) } : {}),
        },
        signal,
        onMessage: (message) => {
          const event = parseJobEvent(message.data);
          if (!event) return;
          if (message.id) lastId = Number(message.id);
          failures = 0;
          onEvent(event);
          if (event.type === "RUN_FINISHED" || event.type === "RUN_ERROR") {
            finished = true;
          }
        },
      });
      if (finished) return "finished";
      await wait(REOPEN_DELAY_MS, signal); // closed early: reopen, not a failure
    } catch (error) {
      if (signal.aborted) break;
      const gone = error instanceof SseHttpError && error.status < 500;
      failures += 1;
      if (gone || failures >= MAX_FAILURES) return "lost";
      await wait(1000 * 2 ** (failures - 1), signal);
    }
  }
  return "aborted";
}
