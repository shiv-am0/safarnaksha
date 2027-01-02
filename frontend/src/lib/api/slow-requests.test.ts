import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createSlowTracker } from "./slow-requests";

const request = (path: string) => new Request(`http://localhost${path}`);

type Hook = (args: { request: Request }) => unknown;

function hooks(tracker: ReturnType<typeof createSlowTracker>) {
  const m = tracker.middleware as unknown as Record<string, Hook>;
  return {
    start: (r: Request) => m.onRequest!({ request: r }),
    done: (r: Request) => m.onResponse!({ request: r }),
    fail: (r: Request) => m.onError!({ request: r }),
  };
}

describe("slow request tracker", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("says slow only after the delay, and clears when the request ends", () => {
    const tracker = createSlowTracker(4000);
    const changes = vi.fn();
    tracker.subscribe(changes);
    const { start, done } = hooks(tracker);
    const trip = request("/api/v1/trips/abc");

    start(trip);
    vi.advanceTimersByTime(3999);
    expect(tracker.isSlow()).toBe(false);
    vi.advanceTimersByTime(1);
    expect(tracker.isSlow()).toBe(true);
    done(trip);
    expect(tracker.isSlow()).toBe(false);
    expect(changes).toHaveBeenCalledTimes(2);
  });

  it("fast requests never count", () => {
    const tracker = createSlowTracker(4000);
    const { start, done } = hooks(tracker);
    const quick = request("/api/v1/health");

    start(quick);
    vi.advanceTimersByTime(100);
    done(quick);
    vi.advanceTimersByTime(10_000);
    expect(tracker.isSlow()).toBe(false);
  });

  it("stays slow until every late request has ended, errors included", () => {
    const tracker = createSlowTracker(4000);
    const { start, done, fail } = hooks(tracker);
    const a = request("/api/v1/trips/a");
    const b = request("/api/v1/trips/b");

    start(a);
    start(b);
    vi.advanceTimersByTime(5000);
    fail(a);
    expect(tracker.isSlow()).toBe(true);
    done(b);
    expect(tracker.isSlow()).toBe(false);
  });

  it("ignores suggestions, which are slow by design", () => {
    const tracker = createSlowTracker(4000);
    const { start } = hooks(tracker);

    start(request("/api/v1/trips/abc/destinations/suggest"));
    vi.advanceTimersByTime(20_000);
    expect(tracker.isSlow()).toBe(false);
  });
});
