import createClient from "openapi-fetch";

import { createSlowTracker } from "./slow-requests";
import type { components, paths } from "./types";

/**
 * Typed API client. Paths, request bodies and responses all come from the generated
 * types.ts (pnpm gen:api), so a backend change that breaks the frontend fails typecheck.
 * Relative base URL: requests go to this origin's /api, which Next.js forwards to the
 * backend (see next.config.ts).
 */
export const api = createClient<paths>({ baseUrl: "" });

/** Requests running unusually long (a sleeping free server waking up); see WakingUpNotice. */
export const slowRequests = createSlowTracker();
api.use(slowRequests.middleware);

export type Schemas = components["schemas"];
export type ProblemDetails = Schemas["ProblemDetails"];
