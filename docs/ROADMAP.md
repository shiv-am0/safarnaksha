# Safarnaksha roadmap: phase-wise build plan and study list

Written 2026-12-13. Companion to `BUILD_PLAN.md` (prompts per phase) and `PRD.md` (what to build).

## Context
You have a PRD, a build plan, a decision log and a design system, but no code yet. You asked for one plan that walks through every phase in plain words and marks the **terms and concepts you should study yourself**. It is based on `docs/BUILD_PLAN.md`, with details from `docs/PRD.md` (§3, §6–§9, §12–§18), `docs/DECISIONS.md` (D-001 to D-016) and `docs/research/RND-REPORT.md`.

How to read it:
- **Bold** marks a term to study. Each has a one-line meaning so you know what to search for.
- *Opinion* / *Estimate* labels follow your CLAUDE.md rules.
- Each phase has the same parts: **In simple words · What we build · Order of work · Done when · Try first · Study list**.

---

## The product in one paragraph
A traveller answers questions (the **questionnaire**). The backend turns the answers into a clean summary (`TripBrief`). The AI suggests *what kind* of places fit, and real places are then fetched from Google, so nothing is made up. A **solver** (a maths program) fits the best places into each day around opening hours and travel time. The AI then writes the friendly text. Automatic checks (**critics**) catch mistakes before anything is saved. The user sees a dashboard, can edit any part ("make day 3 calmer"), and every change is saved as a new version.

**Core idea (D-009): "LLM proposes, solver disposes."** The LLM is good at language and taste but bad at clocks and maps. The solver is good at clocks and maps but has no taste. Each does only what it's good at.

```
Phase 0 Research ─┐
Phase 1 Design ───┼─► Phase 2 Foundations ─► Phase 3 Questionnaire ─┐
                  │                                                   ├─► Phase 4b LLM pipeline ─► Phase 5 Dashboard ─► Phase 6 Editing ─► Phase 7 Launch
                  └─────────────────────────► Phase 4a Solver (pure) ─┘
```

## Where you are now (2026-12-13)
| Phase | Status |
|---|---|
| 0 Research | **Mostly done.** Providers decided 2026-12-15: Google Places (D-003), OpenAI or Anthropic via config (D-022), no map/routing/weather in the MVP (D-023). Google Cloud project with quota caps set up and D-014 accepted (2026-12-31). Not done: golden briefs (Phase 4b evals), POI tags (deferred, D-028). |
| 1 Design | **Partly done.** D1 design system imported and committed (`c83f51a`). Not done: D2 screens, D3 prototype, 5-person test. |
| 2 Foundations | **Done** (merged in PR #1, 2026-12-14; CI green on GitHub). Backend skeleton, DB + first migration, Docker Compose, frontend with design tokens, `gen:api`, CI, `.claude/` config. |
| 3 Questionnaire | **Done** (merged in PR #2, 2026-12-15). Trips API (anonymous tokens, versioned answers, TripBrief), fake place autocomplete, landing → questionnaire (Quick/Deep, branching, autosave) → review → saved trip. UI built from the design system before the Claude Design screens exist. |
| 4a Solver | **Done** (merged in PR #4, 2026-12-15): OR-Tools day scheduler, relaxation, trip scheduler, critics, TripBrief → day constraints. 30/30 synthetic days solve; max 0.65 s per day (D-025). |
| 4b AI pipeline | **In progress** (from 2026-12-31). Slice 1: real Google Places autocomplete with our own daily limits (D-027). Slice 2: LLM layer (Pydantic AI agents, cost logging and cap; D-029). Slice 3a: planner P0-P4 on real data (D-030). Slice 3b: P5-P8, the full pipeline produces validated, versioned plans (D-031, D-032). Slice 4: background generation jobs, live progress (SSE) and a plain plan list on the trip page (D-033). Destination suggestions ("suggest for me") and a global daily plan cap (D-034). Free preview deployment, all on Vercel with Vercel Queues for plans (D-036; Render alternative D-035; `docs/deploy-free.md`). Next: quality fixes and evals (slice 5). |
| 5–7 | Not started. MVP scope cuts (D-023, D-024): no map, routing API or weather; screens built from the design system. |

**My recommended changes to the build plan's order** (*Opinion*):
1. **Don't let Phase 0 block Phase 2.** Phase 2 (project skeleton, database, CI) uses no paid provider. Provider choices (Places, map, routing, tracing) are needed first in **Phase 4b** (Places, routing, tracing) and **Phase 5** (map). Finish R2/R3 while Phase 2 is underway.
2. **Questionnaire screens must be designed before Phase 3** and dashboard screens before Phase 5. You don't need all 7 screen groups before writing the first line of code.
3. **Phase 4a (solver) is the steepest learning curve.** Give it extra time. It's also your strongest portfolio piece.
4. **Timeline:** BUILD_PLAN estimates 8 weeks. For someone learning while building, I'd plan **14–18 weeks** at 3–4 h/day (*Estimate*). The extra time is learning, not waste.
5. If you fall behind, the **6b LangGraph spike** is the part that can move to after launch. It teaches you something but doesn't add anything for users. Moving it would need a DECISIONS update to D-015. I'm not changing it silently.

---

## How every phase is run (same routine each time)
1. New **git branch** per phase (e.g. `feat/phase-2-foundations`).
2. **Plan mode** first: Claude lists files, steps, tests and risks. You approve.
3. **Small slices:** each commit leaves the app working. **Conventional Commits** messages.
4. Tests, lint and type checks run after every slice. Claude shows you the real output.
5. Run the `code-reviewer` subagent before merging. You read every diff and ask "explain this file to me" whenever something is unclear.
6. Tick the phase's **Done when** list before starting the next phase.

**Study (applies to every phase):** **git branching and merging** (separate lines of work), **pull request** (a proposed merge others review), **Conventional Commits** (`feat:`, `fix:` prefixes), **testing pyramid** (many fast unit tests, fewer slow end-to-end tests), **CI** (Continuous Integration: tests run automatically on every push), **linter** (tool that flags risky code style) and **type checker** (tool that catches wrong types before running).

---

## Phase 0: Research and decisions (finish the rest)
**In simple words:** decide which outside services you'll pay for, what they cost, and what their terms allow, *before* building on them. Also write the test trips you'll use later to measure whether the AI is any good.

**What's left to do** (mostly you plus Claude chat/Research, little code):
- R2: choose providers for places, map display, routing matrix, weather and tracing (Logfire vs Langfuse).
- R3: estimate cost per plan and per edit.
- Resolve the 12 VERIFY items in the PRD and move D-003, D-007 and D-014 to `accepted` (or replace them).
- Answer PRD §18 open questions (accounts at MVP? single region? launch wedge?).
- Write **20 golden TripBriefs** (sample trips) and hand-tag **30–50 POIs** for Himachal.
- Create an Anthropic Console account with a **spend limit**, and a Google Cloud project with **billing alerts**.

**Done when:** BUILD_PLAN §3 exit checklist is ticked.

**Study list:**
- **API pricing models**: free tier, pay-as-you-go, **SKU** (one billable kind of call, e.g. "Place Details").
- **Field mask**: asking an API for only the fields you need; Google charges by which fields you request.
- **Terms of service: caching and attribution**: what you're allowed to store, and for how long; what logo/credit you must show.
- **Geocoding**: turning a place name into latitude/longitude.
- **Distance/route matrix**: a table of travel times between every pair of places; the solver's main input.
- **Map tiles**: the square images a map is built from. **OpenStreetMap (OSM)** is free map data; **OSRM** is a routing engine you can host yourself on OSM data.
- **LLM tokens**: units of text; you pay per input and output token. **Prompt caching** (reusing an unchanged prompt start at lower cost).
- **p95 latency**: 95% of requests finish faster than this number.
- **Golden set / eval set**: fixed sample inputs with known-good expectations, used to measure AI quality over time.
- **ADR** (Architecture Decision Record): what `DECISIONS.md` is.

---

## Phase 1: Design (finish the rest)
**In simple words:** draw every screen before coding it, so the code has a clear target. The design system (colours, fonts, building blocks) is done. Now come the actual pages.

**What's left:** D2 screens (landing, questionnaire, destination suggestions, generating, dashboard, edit drawer, mobile 375 px), each with empty, loading and error states. D3 clickable prototype. 5 friends click through it, and you fix the top 3 confusions. Export screens and screenshots to `docs/design/screens/`.

**Done when:** BUILD_PLAN §4 exit checklist is ticked. Minimum before Phase 3: questionnaire screens exported.

**Study list:**
- **Design tokens**: named design values (`--brand`, `--space-4`) shared by design and code.
- **Component states**: default, hover, focus, disabled, loading, empty, error. Every screen needs them.
- **Mobile-first / responsive design**: design for a phone first, then widen. **Breakpoints** are the widths where layout changes.
- **WCAG 2.2 AA**: the accessibility standard. **Contrast ratio** (4.5:1 for text). **Focus ring** (shows keyboard position).
- **Usability testing**: watch real people use it; **think-aloud** method (they say what they're thinking).
- **Prototype vs mockup**: a clickable flow vs a static picture.

---

## Phase 2: Foundations
**In simple words:** build the empty house: the backend server, the database, the frontend app, the scripts that run tests automatically, and the link that shares types between Python and TypeScript. There are no features yet, but everything later plugs into this.

**What we build** (PRD §12.1 layout, §13 tables, §14 health routes):
- `backend/`: FastAPI app with `/api/v1/health` and `/ready`, config from env vars, JSON logs with a `request_id`, async database session, Alembic migrations for all PRD §13 tables, problem+json errors.
- `docker-compose.yml`: Postgres 16 + backend.
- `frontend/`: Next.js + TypeScript strict + Tailwind + shadcn/ui, with tokens wired in following `docs/design/README.md` "Adapter notes" (token generator script, shadcn mapping, `data-theme` dark mode, `next/font`).
- `pnpm gen:api`: generates TS types from the backend's OpenAPI (D-008).
- `.github/workflows/ci.yml`: lint, type checks and tests for both apps.
- `.claude/`: formatting hook, `code-reviewer` and `test-writer` subagents, `new-pipeline-step` skill (BUILD_PLAN §5.1, with field names checked against current docs).
- `.env.example`, and `CLAUDE.md` commands updated.

**Order of work (slices):** backend skeleton plus health → config and logging → DB plus first migration → docker compose → frontend skeleton → tokens and fonts → type generation → CI → `.claude/` config.

**Done when:** `docker compose up -d` works from a clean checkout; `/health` and `/ready` respond; migrations apply; the frontend shows a token-styled test page in light and dark mode at 375 px and desktop; CI is green.

**Try first:** write the SQLAlchemy model for `trips` yourself.

**Study list:**
- **Monorepo**: backend and frontend in one repository.
- **uv** and **lockfile**: Python package manager; a lockfile pins exact versions so installs are reproducible.
- **ASGI / uvicorn**: how async Python web apps are served.
- **Dependency injection** (FastAPI `Depends`): the framework hands your route its DB session or settings, which makes tests easy.
- **pydantic-settings / 12-factor config**: settings come from environment variables, not code.
- **SQLAlchemy 2 async session**: the object that talks to the DB; one per request.
- **Alembic migrations**: versioned DB schema changes (`upgrade`/`downgrade`, **autogenerate**).
- **JSONB**: Postgres column storing JSON you can query. **Partial unique index**: "unique only where status = current" (D-005).
- **UUID primary keys**: random IDs that can't be guessed.
- **Docker image vs container**, **docker compose** services, **volumes** (persisted data), **healthcheck**.
- **Liveness vs readiness probe**: "is it running?" vs "can it serve traffic (DB reachable)?"
- **Middleware**: code that wraps every request (used for request IDs). **Structured logging** (logs as JSON).
- **problem+json (RFC 9457)**: a standard error response shape. **CORS**: browser rule about which sites may call your API.
- **OpenAPI** (machine-readable API description) and **code generation** (making TS types from it).
- **Next.js App Router**, **Server vs Client Components** (rendered on the server vs interactive in the browser).
- **Tailwind CSS v4 `@theme`**, **CSS custom properties** (variables), **shadcn/ui** (component code copied into your repo, built on **Radix** primitives).
- **GitHub Actions**: workflows, jobs, steps, caching.

---

## Phase 3: Questionnaire
**In simple words:** the first real feature. The user answers one question per screen, questions change based on earlier answers, answers autosave, and the backend turns the raw answers into a tidy `TripBrief` (e.g. computing trip length from dates).

**What we build** (PRD §5, §14, D-007):
- Backend: Pydantic models for raw answers and `TripBrief` (with §5.4 derived fields); `POST /trips` (returns `anon_token`, stored hashed), `PUT /trips/{id}/inputs` (new input version); `X-Trip-Token` check; tests.
- Frontend: one-question-per-screen flow, Quick/Deep modes, **branching rules as a pure function** (§5.3) with Vitest tests, autosave, review screen with inline edit.
- Playwright: a family trip and a solo trek (different branches).

**Order of work:** schemas and derivation (tests first) → endpoints and token → branching function plus tests → screens one by one → autosave → review screen → E2E.

**Prerequisite:** D-007 (anonymous-first) accepted; questionnaire screens designed.

**Done when:** E2E passes, answers are saved and versioned, branching is correct, keyboard-only use works, and it looks right at 375 px.

**Try first:** write the branching-rules function and its tests yourself, then ask for a review.

**Study list:**
- **Pydantic validators** and **computed fields**: checks and derived values on models.
- **Hashing secrets** (store `hash(token)`, never the token); **constant-time comparison** (prevents timing attacks); Python `secrets` module.
- **Idempotent** requests: repeating `PUT` gives the same result.
- **React Hook Form** and **Zod**: form state and schema validation in the browser.
- **TanStack Query mutations**: sending data to the server with loading/error states built in.
- **Debounce**: wait until the user pauses before autosaving.
- **Pure function**: same input always gives the same output, no side effects, so it's trivially testable.
- **Finite state machine** (*optional*): a clean way to model "which question comes next".
- **Accessible forms**: `label`, `fieldset`/`legend`, focus moving to the next question.
- **Where to keep a token in the browser** (localStorage vs cookie) and the **XSS** risk trade-off.
- **Playwright**: locators, assertions, test fixtures.

---

## Phase 4a: Solver core (no AI yet)
**In simple words:** the "clock and map" brain. You give it candidate places (with opening hours, how much the user will like them, how long a visit takes) and travel times. It returns the best possible day: which places, in what order, at what times, without breaking any rule. If no perfect day exists, it loosens the least important rule and says so.

**What we build** (PRD §6 P4, §6.3, D-009, RND-REPORT §4): `services/solver/` (`day_scheduler.py`, `matrix.py`, `relaxation.py`), pure Python with no I/O, using OR-Tools routing with time windows and optional visits (dropping a place costs its preference score). It respects locked items, meal windows, max stops (pace), max travel minutes and a budget cap. `services/critics/` rule checks. 30 synthetic test days.

**Order of work:** one day by hand on paper → that day as a test → simplest solver (order only) → add time windows → optional visits → locks → meals → budget → relaxation order → critics → speed test.

**Done when:** 100% feasible on 30 synthetic days, < 1 s per day, opening-hours edge cases pass, locked items never move.

**Try first:** model one day on paper (5 places, opening hours, travel times) and write its test before Claude writes the solver.

**Study list** (go slowly here; this is the most valuable learning in the project):
- **Combinatorial optimisation**: picking the best option from a huge number of combinations.
- **TSP** (Travelling Salesman Problem) → **VRP** (Vehicle Routing Problem) → **VRPTW** (VRP with time windows) → **Orienteering Problem** (you can't visit everything, so pick the most valuable set). Our day is an orienteering problem with time windows.
- **Hard vs soft constraints**: must never break vs prefer not to break.
- **Feasible vs optimal**: a valid answer vs the best answer. **Heuristic** (good enough, fast) vs **exact** methods.
- **OR-Tools routing**: `RoutingIndexManager` (maps your places to solver indexes), `RoutingModel`, **transit callback** (travel time between two stops), **dimension** (a running total, like time of day), **slack** (allowed waiting), **time windows**, **disjunction** (a stop may be skipped, at a penalty), **first solution strategy**, **guided local search**, **time limit**.
- **Constraint relaxation**: loosening rules in a fixed priority order when nothing fits.
- **Haversine distance**: straight-line distance on a sphere; the fallback when there's no routing data.
- **Determinism and seeds**: same input gives the same output (CLAUDE.md rule 5b).
- **Test fixtures** and **performance tests** (`time.perf_counter`).

---

## Phase 4b: LLM steps and the full pipeline
**In simple words:** connect everything. The AI plans the trip's themes and writes search queries. Real places are fetched. The AI scores them. The solver builds the days. The AI writes the text. Critics check it all and repairs run if needed. The user watches live progress. You also build the **evals** that tell you, with numbers, whether a prompt change made things better or worse.

**What we build** (PRD §6, §6.1–§6.4, §11, §13 `llm_calls`/`places_cache`, §15):
- `services/llm/agents.py`: Pydantic AI agents with typed `output_type`, model names from config, a `llm_calls` row per call (tokens, cost, latency, prompt version), tracing.
- `prompts/*.v1.md`: versioned prompts; untrusted data inside delimited blocks.
- Providers behind interfaces, each with a fake: `places/`, `routing/`, `weather/`, plus a Places cache with TTLs.
- `planner/pipeline.py`: P0–P8 as typed async functions; repair loop (max 2 rounds).
- `generation_jobs` + `POST /trips/{id}/generate` + **SSE** events in AG-UI shape (D-013) + polling fallback.
- `tests/fixtures/llm/` recorded responses; `tests/evals/`: 20 golden briefs + PRD §15 metrics.

**Order of work** (*Opinion*: build the **walking skeleton** first): whole pipeline end to end with **fake providers and test models only** → swap in one real step at a time (record fixtures; *live calls only with your OK*) → real Places with cache → SSE and the jobs table → evals → tune prompts using eval scores.

**Prerequisite:** Phase 0 provider decisions (Places, routing, tracing), an Anthropic API key with a spend limit.

**Done when:** eval metrics meet targets on the golden set, p95 ≤ 90 s, 100% of blocks reference a retrieved `place_id`, cost per plan is measured and recorded.

**Try first:** write the P3 scoring prompt v1 yourself; compare it with Claude's version on 10 candidates.

**Costs money:** live evals and real API calls run only when you explicitly approve.

**Study list:**
- **Structured output**: the LLM returns JSON matching a schema, not free text. **JSON Schema**.
- **Pydantic AI**: `Agent`, `output_type`, **output validation and retries**, `TestModel` / `FunctionModel` (fake LLMs for tests), usage tracking.
- **Prompt engineering basics**: system prompt, instructions, few-shot examples, keeping outputs short.
- **Prompt injection**: hostile text inside user input or web data that tries to give the AI orders. **Data delimiting** as a defence.
- **Grounding** / **retrieve-then-choose**: the LLM may only pick from real retrieved IDs. Compare with **RAG** (retrieval-augmented generation).
- **Model tiers**: big model for hard steps, small fast model for bulk steps; cost vs quality.
- **Interface / Protocol / Adapter pattern**: one `PlacesProvider` shape with a real and a fake version.
- **Caching with TTL** (time-to-live: how long cached data stays valid).
- **Timeouts**, **retries with exponential backoff and jitter** (wait longer after each failure, plus randomness).
- **asyncio**: tasks, `gather`, **Semaphore** (limit parallel calls), cancellation.
- **Background jobs**: what happens if the server restarts mid-job (D-006).
- **SSE** (Server-Sent Events): one-way live stream from server to browser; `EventSource`, reconnecting.
- **JSON Patch (RFC 6902)**: small "change this field" instructions instead of resending the whole plan.
- **AG-UI protocol**: a standard event format for agent-to-UI streaming.
- **OpenTelemetry**: **traces** and **spans** (a timeline of what happened inside one request). **LLM observability**.
- **Evals**: golden sets, metrics, **LLM-as-judge** (one model grades another), **regression** (a change made things worse), **recorded fixtures** (replaying saved responses in tests).

---

## Phase 5: Dashboard
**In simple words:** the main screen users see: day tabs and a timeline, a map with coloured pins per day, budget charts, an intensity curve, stays, food, checklists, risks and versions. It fills in live while the plan is being generated.

**What we build** (PRD §8, design screens): all MVP modules; map with day colours and marker↔card sync; Recharts budget donut, per-day bars and intensity line (colours from generated `tokens.ts`); progressive rendering from SSE (skeleton after P4, text as P5 finishes); skeletons everywhere; reduced motion; 375 px and desktop layouts.

**Order of work:** layout and header → day tabs and timeline (static data) → live data via SSE → map → charts → other modules → accessibility pass → screenshot comparison with the designs.

**Prerequisite:** map library decided (Phase 0); dashboard screens designed.

**Done when:** E2E passes, **Lighthouse** accessibility ≥ 90, checked in a browser at 375 px and desktop against the design screenshots.

**Study list:**
- **React state**: lifting state up, context, **URL state** (selected day in the URL so links work).
- **TanStack Query cache** combined with a live SSE stream; applying JSON Patch on the client.
- **Progressive rendering** and **skeleton loaders**.
- **Map concepts**: tiles, markers, layers, **GeoJSON**, **polylines**, **fitBounds**; **WebGL** maps (MapLibre) vs DOM maps.
- **Recharts**: components, responsive containers, **data transforms** (shaping data for a chart).
- **ARIA tabs pattern**, **focus management**, **aria-live** (announcing updates to screen readers).
- **prefers-reduced-motion**; **Framer Motion** layout animations.
- **Core Web Vitals**: **LCP** (how fast the main content shows); **Lighthouse** audits.
- **Code splitting / dynamic import**: load the heavy map code only when needed.

---

## Phase 6: Editing (+ 6b LangGraph spike)
**In simple words:** users change their plan two ways. **By hand:** drag, delete, lock. **With AI:** "make day 3 calmer". The AI doesn't rewrite the plan. It *translates* the request into a small typed command (`set_pace {day: 3, pace: relaxed}`), and the solver re-plans only the affected days. The user sees a before/after diff and clicks Accept or Discard. Locked items never change.

**What we build** (PRD §9, D-011): manual edit batch (`PATCH`, JSON Patch subset); `EditOp` **discriminated union**; edit-interpretation agent (instruction → `EditOp[]` or a clarifying question); apply → partial re-solve → re-compose → critics → proposed version + structured diff + summary; accept/discard/revert; quick-action chips mapped straight to ops; property test that locked blocks never change; 30-instruction edit eval; Edit drawer and diff view in the frontend.

**6b spike** (D-015, max 2 days, separate branch, not merged): the edit assistant rebuilt in LangGraph; comparison table; DECISIONS entry.

**Done when:** ≥ 90% correct `EditOp[]` on the edit eval set, edit p95 ≤ 30 s, locked-block property test passes, spike result recorded.

**Study list:**
- **Discriminated union**: one type that can be one of several shapes, told apart by a `type` field (Pydantic `Field(discriminator=...)`).
- **Command pattern**: represent actions as data so they can be checked, logged, replayed.
- **Intent → structured command**: the LLM as a translator, not a doer.
- **Structural diff** of nested JSON documents.
- **Append-only versioning**: never overwrite; every change is a new version (related idea: **event sourcing**).
- **Optimistic concurrency control**: reject an edit if the plan changed since you loaded it (version check).
- **Invariants** and **property-based testing** (**Hypothesis**: generates many random inputs to try to break a rule).
- **Human-in-the-loop**: AI proposes, human confirms.
- **LangGraph** (spike only): **state graph**, nodes, edges, **checkpointer**, **`interrupt()`** (pause for human input).

---

## Phase 7: Hardening and launch
**In simple words:** make it safe, affordable and observable for real users, then put it online and invite 20–50 testers.

**What we build** (PRD §14A): rate limits (per IP and per trip token); per-trip AI limits (1 generation + 20 edits/day); daily spend alarm from `llm_calls`; Sentry on both apps; PDF export and share link; privacy page; production Dockerfile; deploy (frontend host, backend container host, managed Postgres, chosen in Phase 0); launch checklist; full code review; exploratory QA with Claude in Chrome.

**Prerequisite:** hosting decision recorded in DECISIONS.md.

**Done when:** deployed, monitored, spend alarm tested, launch checklist ticked, first testers invited.

**Study list:**
- **Rate limiting algorithms**: **token bucket**, **sliding window**.
- **Cost guardrails**: per-request caps, daily budgets, alerts.
- **Error monitoring** (Sentry), **source maps** (readable stack traces from minified code).
- **Multi-stage Docker builds** (small, secure production images).
- **Environments**: dev, staging, production; **secrets management** on hosting platforms.
- **Running migrations on deploy**; **connection pooling** (sharing DB connections; matters on managed Postgres).
- **HTTPS**, **security headers**, **CSP** (Content Security Policy).
- **OWASP Top 10** (the most common web security risks); testing your own app for **prompt injection**.
- **PDF generation options** (headless browser vs PDF library); a decision is needed.
- **India's DPDP Act 2023** (Digital Personal Data Protection): what a privacy page and data handling must cover (*verify current rules before launch*).
- **Backups and restore**; **product analytics events** (measuring questionnaire completion etc.).

---

## How each phase is verified
- **Each phase:** its "Done when" list, plus BUILD_PLAN/PRD §16 exit criteria, with real command output shown (tests, lint, types, screenshots at 375 px and desktop for UI).
- **AI quality:** eval scores before and after any prompt or model change (live evals only with the owner's approval).
- **This roadmap:** update the "Where you are now" table when a phase finishes.

## Next steps
1. Finish Phase 0's blocking items: R2 provider choices and the D-007 decision.
2. Design and export the Phase 1 questionnaire screens.
3. Start Phase 2 on a new branch (`feat/phase-2-foundations`) in plan mode.
