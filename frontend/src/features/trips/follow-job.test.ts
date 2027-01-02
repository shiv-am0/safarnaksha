import { describe, expect, it } from "vitest";

import { SseHttpError, type SseMessage } from "@/lib/sse";

import { followJob } from "./follow-job";
import type { JobEvent } from "./generation";

const IDS = {
  threadId: "6f1c0a52-7a0e-4b8e-9d55-1b7c2f0d9a11",
  runId: "0b6a2f88-3c1d-4e6f-8a9b-2c3d4e5f6a7b",
};
const STARTED = { type: "RUN_STARTED", ...IDS };
const STEP = {
  type: "STEP_STARTED",
  stepName: "strategy",
  label: "Shaping your days",
};
const DONE = { type: "RUN_FINISHED", ...IDS, result: { plan_version: 1 } };

/** One scripted stream connection: events to send, then close normally or fail. */
type Connection = { events: [number, object][]; then?: Error };

function fakeStreams(connections: Connection[]) {
  const sentIds: (string | undefined)[] = [];
  const read = async (
    _url: string,
    options: {
      headers: Record<string, string>;
      onMessage: (m: SseMessage) => void;
    },
  ) => {
    sentIds.push(options.headers["Last-Event-ID"]);
    const connection = connections.shift();
    if (!connection) throw new Error("no more scripted connections");
    for (const [id, event] of connection.events) {
      options.onMessage({ id: String(id), data: JSON.stringify(event) });
    }
    if (connection.then) throw connection.then;
  };
  return { read, sentIds };
}

function follow(connections: Connection[], startAfter = -1) {
  const { read, sentIds } = fakeStreams(connections);
  const waits: number[] = [];
  const seen: JobEvent["type"][] = [];
  const result = followJob({
    jobId: "job-1",
    token: "token",
    startAfter,
    signal: new AbortController().signal,
    onEvent: (event) => seen.push(event.type),
    read: read as never,
    wait: async (ms) => {
      waits.push(ms);
    },
  });
  return { result, sentIds, waits, seen };
}

describe("followJob", () => {
  it("resumes after a stream a proxy cut short, without counting it as a failure", async () => {
    const run = follow([
      { events: [[0, STARTED]] },
      { events: [] }, // closed again before anything new
      { events: [] },
      { events: [] },
      { events: [] },
      { events: [] }, // more clean closes than the failure limit: still fine
      {
        events: [
          [1, STEP],
          [2, DONE],
        ],
      },
    ]);

    expect(await run.result).toBe("finished");
    expect(run.seen).toEqual(["RUN_STARTED", "STEP_STARTED", "RUN_FINISHED"]);
    // Each reconnect asks for events after the last one seen.
    expect(run.sentIds).toEqual([undefined, "0", "0", "0", "0", "0", "0"]);
    expect(run.waits).toEqual([1000, 1000, 1000, 1000, 1000, 1000]);
  });

  it("starts after the events the page already shows", async () => {
    const run = follow([{ events: [[5, DONE]] }], 4);

    expect(await run.result).toBe("finished");
    expect(run.sentIds).toEqual(["4"]);
  });

  it("backs off on errors and gives up after 5 in a row", async () => {
    const down = new TypeError("network down");
    const run = follow(
      Array.from({ length: 5 }, () => ({ events: [], then: down })),
    );

    expect(await run.result).toBe("lost");
    expect(run.waits).toEqual([1000, 2000, 4000, 8000]);
  });

  it("gives up at once when the job or access is gone (4xx)", async () => {
    const run = follow([{ events: [], then: new SseHttpError(404) }]);

    expect(await run.result).toBe("lost");
    expect(run.waits).toEqual([]);
  });

  it("an event resets the error count", async () => {
    const down = new TypeError("network down");
    const run = follow([
      { events: [], then: down },
      { events: [], then: down },
      { events: [[0, STARTED]], then: down },
      { events: [[1, DONE]] },
    ]);

    expect(await run.result).toBe("finished");
    expect(run.waits).toEqual([1000, 2000, 1000]);
  });
});
