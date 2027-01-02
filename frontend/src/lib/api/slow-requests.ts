import type { Middleware } from "openapi-fetch";

/** A request still running after this long is probably waiting for a sleeping server. */
export const SLOW_AFTER_MS = 4000;
/** Requests that are slow by design (an AI call), so they don't mean "waking up". */
const SLOW_BY_DESIGN = [/\/destinations\/suggest$/];

type Listener = () => void;

/**
 * Tracks API requests that take unusually long. The free preview's backend (Render) sleeps
 * after 15 idle minutes and needs about a minute to wake (D-035); the page says so instead
 * of looking broken. `slow` is true while any tracked request has run past SLOW_AFTER_MS.
 */
export function createSlowTracker(delayMs = SLOW_AFTER_MS) {
  const timers = new Map<Request, ReturnType<typeof setTimeout>>();
  const late = new Set<Request>();
  const listeners = new Set<Listener>();
  const notify = () => listeners.forEach((listener) => listener());

  function start(request: Request) {
    if (
      SLOW_BY_DESIGN.some((pattern) =>
        pattern.test(new URL(request.url).pathname),
      )
    )
      return;
    timers.set(
      request,
      setTimeout(() => {
        late.add(request);
        if (late.size === 1) notify();
      }, delayMs),
    );
  }

  function end(request: Request) {
    clearTimeout(timers.get(request));
    timers.delete(request);
    if (late.delete(request) && late.size === 0) notify();
  }

  const middleware: Middleware = {
    onRequest({ request }) {
      start(request);
    },
    onResponse({ request }) {
      end(request);
    },
    onError({ request }) {
      end(request);
    },
  };

  return {
    middleware,
    isSlow: () => late.size > 0,
    subscribe(listener: Listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}
