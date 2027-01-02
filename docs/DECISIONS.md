# Decision log (lightweight ADRs)

Format for each entry: **Context → Decision → Consequences → Revisit when.**
Status values: `accepted`, `proposed`, `superseded by D-xxx`.
Add new entries at the bottom. Never delete old entries; supersede them instead.

---

## D-001: Tech stack · `accepted` · 2026-12-11
- **Context:** The solo founder knows Python, FastAPI, PostgreSQL and Next.js/React/TypeScript. Speed of learning and shipping matters more than novelty.
- **Decision:** FastAPI + Pydantic v2 + SQLAlchemy 2 + PostgreSQL on the backend; Next.js App Router + TypeScript + Tailwind + shadcn/ui on the frontend.
- **Consequences:** Two languages and two deploy targets, but each is the strongest choice for its side (Python for AI work, React for rich UI).
- **Revisit when:** never for MVP.

## D-002: Fixed pipeline of LLM steps, not an autonomous agent framework · `superseded by D-009` · 2026-12-11
- **Context:** The plan must be grounded, validated and fast. An open-ended agent loop (or a framework like LangGraph) adds unpredictability, latency and debugging cost. A single giant prompt is hard to test and hallucinates more.
- **Decision:** Seven explicit steps (PRD §6). LLM steps are typed functions with structured outputs; validation is deterministic code.
- **Consequences:** Easy to unit-test with fixtures, easy to measure per step. Less "magic" flexibility.
- **Revisit when:** You need dynamic tool use the pipeline can't express (e.g. live booking negotiation). Then evaluate an agent loop for that one feature, and learn LangGraph there.

## D-003: Google Places API (New) for grounding · `accepted` · 2026-12-11 (accepted 2026-12-15)
- **Context:** The top product risk is hallucinated places and hotels. We need real IDs, coordinates, hours and photos.
- **Decision:** Places Text Search + Details + Photos with strict field masks, plus a Postgres cache (`place_id` kept; other content short-lived, per Google's terms). Daily quota caps and a budget alert in Cloud Console keep usage inside the free monthly per-SKU allowance at tester scale. With no map in the MVP (D-023), Places content is shown with the Google logo and required attributions.
- **Consequences:** Pay-as-you-go cost beyond the free monthly usage; caching and display terms must be respected.
- **Resolved 2026-12-15:** compared with Geoapify, Foursquare Open Source Places and Photon (OpenStreetMap-based); Google has the best Indian opening hours, ratings and photos, which scoring and the solver depend on. Results shown on a map must use a Google map (relevant when a map returns, v1). The fake provider (D-020) stays for tests and local dev.

## D-004: No live hotel or flight booking in MVP · `accepted` · 2026-12-11
- **Context:** Amadeus closed its self-service APIs in July 2026; Booking.com's Demand API requires a managed affiliate contract. Bookings add payments, refunds and support load.
- **Decision:** Show grounded hotels with estimated price bands and outbound search links.
- **Consequences:** No booking revenue at MVP. Prices are clearly labelled as estimates.
- **Revisit when:** You have users and a monetisation plan. Evaluate self-serve hotel APIs (e.g. LiteAPI) and affiliate programmes for v2.

## D-005: Plans stored as versioned JSONB documents · `accepted` · 2026-12-11
- **Context:** The plan is a deep nested document that is always read and written as a whole and needs undo/diff.
- **Decision:** `plans.plan` JSONB, append-only versions, one `current` per trip (partial unique index). Validated by Pydantic on every write.
- **Consequences:** Simple reads, easy diff and revert. Cross-trip analytics on blocks need JSONB queries (acceptable).
- **Revisit when:** You need relational queries across many plans' blocks at scale.

## D-006: Background jobs = asyncio task + `generation_jobs` table, progress via SSE · `accepted` · 2026-12-11
- **Context:** Generation takes 30–90 s. The user must see progress and survive a page refresh.
- **Decision:** Run the pipeline as an in-process async task, persist step progress in Postgres, stream it with Server-Sent Events, and offer a polling fallback.
- **Consequences:** A server restart kills in-flight jobs (they are marked failed and the user can retry). Single-instance friendly.
- **Revisit when:** You run multiple backend instances or need guaranteed retries. Then move to arq or Celery + Redis.

## D-007: Anonymous-first trips with a trip token · `accepted` · 2026-12-11 (accepted 2026-12-15)
- **Context:** Sign-up walls hurt questionnaire completion.
- **Decision:** Creating a trip returns an `anon_token` (stored as a SHA-256 hash, sent back in the `X-Trip-Token` header) used for reads and writes of that trip; a separate read-only `share_token` is used for sharing. Accounts come in v1, and anonymous trips can be claimed on sign-up.
- **Revisit when:** The owner decides accounts are needed at MVP (PRD §18 Q4).

## D-008: TypeScript types generated from OpenAPI · `accepted` · 2026-12-11
- **Context:** The plan schema is large and will change often; hand-maintained TS types will drift from the backend.
- **Decision:** Pydantic is the source of truth → FastAPI OpenAPI → `openapi-typescript` → `frontend/src/lib/api/types.ts`. CI fails if the generated types are stale.
- **Revisit when:** never for MVP.

## D-009: "LLM proposes, solver disposes" planning engine · `accepted` · 2026-12-11
- **Context:** R&D (RND-REPORT §3) shows pure LLM agents fail multi-constraint travel planning (0.6% on TravelPlanner), while LLM + solver/critic designs do far better (97% on TravelPlanner; 10× better on ChinaTravel's human queries). ITINERA shows spatial optimisation + LLM gives coherent city itineraries.
- **Decision:** Pipeline P0–P8 (PRD §6). LLMs do strategy, candidate scoring and text. Google OR-Tools schedules each day (orienteering with time windows). Deterministic critics plus a repair loop. LLMs may only choose retrieved place_ids.
- **Consequences:** Correct-by-construction schedules, cheaper LLM usage, partial re-solves for edits. Adds a solver module to learn and test. Plan quality now depends on good candidate scoring and travel-time data.
- **Revisit when:** Solver latency or plan variety becomes a problem (e.g. too "optimal" and samey). Then add diversity terms or LLM post-selection among the top-k solutions.

## D-010: Pydantic AI as the LLM layer; no agent framework for orchestration · `accepted` · 2026-12-11
- **Context:** Options evaluated: LangGraph 1.0, Pydantic AI, Pi, Claude Agent SDK, OpenAI Agents SDK, Google ADK, CrewAI, raw SDK (RND-REPORT §5). Generation is a fixed pipeline; only the edit assistant is agent-like.
- **Decision:** Pydantic AI agents with typed outputs for every LLM call; plain async Python for orchestration. Pi (a TypeScript coding-agent harness) and the Claude Agent SDK (a coding/file-oriented harness) don't fit a Python product backend. LangGraph adds graph and checkpoint concepts we don't need for a linear pipeline.
- **Consequences:** Small surface area, typed I/O, model-agnostic, test models for offline tests, upgrade path to DBOS/Temporal durability and the AG-UI protocol. Less job-market signal than LangGraph, which is addressed by D-015's spike.
- **Revisit when:** The edit assistant needs multi-turn branching with approvals and many tools; or we need multi-day durable workflows.

## D-011: Edits are typed constraint operations (EditOp), not section rewrites · `accepted` · 2026-12-11
- **Context:** Rewriting JSON sections with an LLM risks breaking constraints and locked items, and costs more.
- **Decision:** The LLM translates an instruction into `EditOp[]` (PRD §9.2). Ops change the constraint set → partial re-solve → re-compose changed days. Quick actions map directly to ops.
- **Consequences:** Reliable, testable edits (an eval set of instruction → expected ops). Some free-form requests need a `clarify` op or `rewrite_text`.
- **Revisit when:** Users frequently ask for things that no op can express. Then add new op types based on `plan_edits` logs.

## D-012: Data ownership: store place_id, enrich with our own POI tags · `accepted` · 2026-12-11
- **Context:** Google's terms allow caching place IDs but restrict caching other content. Mountain and offbeat planning needs data Google doesn't provide (altitude, permits, road notes, stroller-friendliness).
- **Decision:** Keep place_id permanently, other Places data on short TTLs per the terms. Build a `poi_enrichment` table of our own tags (LLM-drafted, human-approved).
- **Consequences:** A growing proprietary dataset (the moat); manual curation effort.
- **Revisit when:** We sign a content partnership or license a POI dataset.

## D-013: SSE events shaped like the AG-UI protocol; progressive rendering · `accepted` · 2026-12-11
- **Context:** AG-UI is an open protocol for agent→UI streaming (state snapshots, JSON-Patch deltas, step events) supported by Pydantic AI, LangGraph and others. CopilotKit adds a frontend dependency we don't need yet.
- **Decision:** Our own SSE endpoint emits AG-UI-shaped events (`STEP_*`, `STATE_SNAPSHOT`, `STATE_DELTA`, `RUN_*`). No CopilotKit in MVP.
- **Consequences:** Progressive dashboard rendering; easy migration to AG-UI tooling later.
- **Revisit when:** We add a chat-style co-pilot panel. Then evaluate CopilotKit + AG-UI.

## D-014: Launch wedge: offbeat & mountain India + classic family trips · `accepted` · 2026-12-11 (accepted 2026-12-31)
- **Context:** Google, Mindtrip, Layla and MakeMyTrip compete on conversation and booking. Our advantage (solver + deep questionnaire) matters most for hard-constraint trips.
- **Decision:** Focus evals, POI enrichment, questionnaire defaults and marketing on Himalayan, offbeat and road-trip travel in India, plus 3–4 mainstream family destinations.
- **Revisit when:** The owner decides (PRD §18 Q6), or tester data shows demand elsewhere.

## D-015: Time-boxed LangGraph spike on the edit assistant · `accepted` · 2026-12-11
- **Context:** The owner wants LangGraph experience for AI-engineering roles; the edit flow (interpret → propose → human accept/discard) maps to LangGraph's interrupt pattern.
- **Decision:** In Phase 6, spend at most 2 days re-implementing only the edit assistant in LangGraph on a branch. Compare lines of code, test effort, latency and failure handling against the Pydantic AI version. Record the result.
- **Consequences:** Real comparative experience; at most 2 days of cost; production code changes only if the spike clearly wins.

## D-016: Claude Design component bundle is a reference, not a dependency · `accepted` · 2026-12-13
- **Context:** The Claude Design export (`docs/design/system/`) includes `components/bundle.js`, `bundle.css` and `index.d.ts`. The bundle is plain JS that expects React 18 as a global `window.React`; `bundle.css` contains global resets (`*`, `body`, `button`, `p, h2, h3, ul`); `index.d.ts` uses `any`. Our frontend is Next.js (React 19, ES module imports), Tailwind + shadcn/ui and strict TypeScript (D-001).
- **Decision:** Do not import `bundle.js`, `bundle.css` or `index.d.ts` into the app. Rebuild each component as typed React + Tailwind, on shadcn/ui primitives where one fits, following the component specs, previews and prop types as reference. Tokens are used: generated from `tokens.json` into CSS variables, Tailwind/shadcn mappings and a `tokens.ts` for charts and maps (see `docs/design/README.md`, "Adapter notes").
- **Consequences:** 13 components to rebuild by hand, but they match our stack, types and tests, and no global CSS leaks into shadcn. Visual drift from the design is possible, so compare against the previews and screenshots during UI review.
- **Revisit when:** Claude Design can export ES-module, typed React components that work with React 19 and Tailwind.

## D-017: Each phase adds its own database tables · `accepted` · 2026-12-14
- **Context:** BUILD_PLAN's Phase 2 prompt asks for all PRD §13 tables up front. Most of them (plans, jobs, llm_calls, caches) belong to features designed in later phases, so their columns would be guesses.
- **Decision:** Phase 2's first migration creates only `trips` and `trip_inputs`. Every later phase adds its tables in its own Alembic migration, designed when the feature is built. A test (`tests/integration/test_migrations.py`) fails if models and migrations drift apart.
- **Consequences:** More, smaller migrations; no unused columns to fix later. The owner practises migrations several times.
- **Revisit when:** never for MVP.

## D-018: shadcn/ui components built on Base UI · `accepted` · 2026-12-14
- **Context:** The shadcn CLI (v4) asks which primitive library its components use: Base UI (its current default), Radix (the long-time default), React Aria or ui-sdk. Phase 2 initialised with the default.
- **Decision:** Base UI (owner accepted 2026-12-14). It is shadcn's current default, so new components and examples target it, and it is actively maintained. Radix has the most tutorials and Q&A online.
- **Consequences:** Only the Button uses it so far; switching means re-running `shadcn init` with `--base radix` and re-adding components, which is cheap until Phase 3 adds more.
- **Revisit when:** The owner prefers Radix's larger body of examples, or a component we need is missing from Base UI.

## D-019: Questionnaire answers autosave in the browser until the review screen · `accepted` · 2026-12-15
- **Context:** PRD §5.1 asks for autosave ("localStorage for anonymous users, DB once a trip is created") but doesn't say when a trip is created. Creating it on the first answer would leave many abandoned trips and many tiny versions.
- **Decision:** While answering, the draft lives only in the browser (localStorage). "Save my answers" on the review screen creates the trip (input version 1); each later save creates a new version. Answers are stored as `{schema_version, mode, answers, skipped[], surprise_me[]}`, so old drafts and versions can be migrated when the shape changes. Answers to questions hidden by branching are dropped before sending.
- **Consequences:** No half-finished trips in the database; a draft doesn't follow the user to another device until it is saved.
- **Revisit when:** Accounts arrive (v1), or testers lose drafts often.

## D-020: Fake curated place data for autocomplete in Phase 3 · `accepted` · 2026-12-15
- **Context:** Destination and starting-city autocomplete need place data, and the branching rules need to know whether a destination is mountainous or abroad. The real provider (D-003) isn't chosen yet and costs money per call.
- **Decision:** `GET /api/v1/places/autocomplete` goes through a `PlacesProvider` interface. Phase 3 ships only the fake implementation: a hand-made list of places (India-heavy, some international) with country code and tags (`mountain`, `beach`, ...). `USE_FAKE_PROVIDERS=false` refuses to start until a real provider exists.
- **Consequences:** No key or cost; limited place coverage in testing. Place IDs are prefixed `fake:` so they're never mistaken for real ones.
- **Revisit when:** Phase 4b adds the real provider (after D-003 is decided).

## D-021: Conditional questions are asked in Quick mode too · `accepted` · 2026-12-15
- **Context:** PRD §5.1 says Quick mode asks about 8 essential questions and infers the rest. Some conditional questions (PRD §5.3: fitness, altitude comfort, swimming, driving comfort, passport) matter for safety or legality on the trips that trigger them.
- **Decision:** A conditional question is asked in both modes whenever its rule holds (rules in `frontend/src/features/questionnaire/branching.ts`). A Quick-mode trek therefore also asks fitness and altitude comfort. Quick mode has 11 essential questions (PRD §5.2 "E"), plus any triggered conditionals.
- **Consequences:** Quick mode can be 1–3 questions longer for some trips; safety-relevant answers aren't silently defaulted.
- **Revisit when:** Testers find Quick mode too long; then keep only fitness and altitude in Quick mode.

## D-022: LLM provider from config; OpenAI and Anthropic both supported · `accepted` · 2026-12-15
- **Context:** The owner has an OpenAI key and may also use Anthropic. D-010 made Pydantic AI the model-agnostic LLM layer.
- **Decision:** `LLM_MODEL_MAIN` and `LLM_MODEL_FAST` hold Pydantic AI model strings with the provider prefix (`openai:<model>` or `anthropic:<model>`). Each provider's key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) is required only if a configured model uses it; the app refuses to start otherwise. Main and fast models may come from different providers.
- **Consequences:** Switching providers is an `.env` change; Phase 4b evals compare models on the golden set before choosing defaults. Costs are logged per call with per-provider prices from config. Provider-only features (e.g. a vendor's web search) stay out of the MVP.
- **Revisit when:** one provider is clearly better and simpler to keep alone.

## D-023: No map, routing service or weather in the MVP · `accepted` · 2026-12-15
- **Context:** The owner wants the leanest MVP. Map display, a travel-time matrix API and weather each add an account, keys, terms and cost.
- **Decision:** For the MVP, travel times come from straight-line (haversine) distance × a terrain speed factor + buffer time, the solver's planned fallback. The dashboard has no map module; places link out by `place_id`/coordinates. No weather provider: `season_context` stays empty. All three return in v1 behind provider interfaces (Google Maps JS for display when Places data is mapped; OpenRouteService or self-hosted OSRM for travel times; Open-Meteo for weather were the candidates).
- **Consequences:** Fewer moving parts and no extra costs. Mountain and city travel times are rougher; conservative terrain factors and buffers keep days feasible, and tester feedback tunes them. No visual map until v1.
- **Revisit when:** testers report unrealistic travel times or ask for a map; then v1.

## D-024: MVP screens built from the design system, without Claude Design screens · `accepted` · 2026-12-15
- **Context:** Standalone Claude Design closed on 14 Dec 2026, and the owner prefers not to wait for screen designs.
- **Decision:** Remaining screens (generating, dashboard, edit drawer) are built directly from the design system in `docs/design/system/` and its README rules, as the Phase 3 screens were. They are reviewed through Playwright screenshots at 375 px and 1280 px.
- **Consequences:** No design step blocks Phases 5 and 6. Layouts may change if screens are designed later.
- **Revisit when:** a designer or Claude Design screens are available after the MVP.

## D-025: Solver rules and assumptions (Phase 4a) · `accepted` · 2026-12-15
- **Context:** The day scheduler (OR-Tools routing, D-009) needs concrete numbers and rules; the owner asked for sensible defaults, recorded here so they can be tuned from tester feedback.
- **Decision:**
  - *Travel (D-023):* straight-line km × 1.35 detour ÷ speed (mountain 22, city 18, other 35 km/h) + 5 min per leg; places closer than 150 m are a 3-minute walk.
  - *Day:* starts 7:00 / 9:00 / 10:30 by morning rhythm; back at the stay by 21:30 (night owls 23:00). Lunch 12:30–14:30, dinner 19:30–21:30 (night owls 20:00–22:30), 60 minutes each. Stops per day = effective pace (3/4/6, meals not counted). "No travel limit" = 8 hours.
  - *Budget:* the per-day cap is 35% of the per-person daily budget and counts activities only; no cap when the budget doesn't cover activities.
  - *Objective:* skipping a place costs 30 + 300 × its preference score (in travel minutes); skipping a meal costs 1,000,000; a meal placeholder (no known restaurant) costs 30 extra, so real restaurants win.
  - *Relaxation order*, used only when locked or must-visit stops can't fit: lift the travel cap → end the day 60 min later → drop the budget cap → drop must-visits. Only the steps that were needed are kept and shown to the traveller. Locked stops are never moved.
  - *Search:* parallel cheapest insertion, then guided local search stopped after 50 solutions (deterministic). A quick check of mandatory stops alone detects impossible days fast. 2 s safety cap.
- **Consequences:** 30 synthetic days all solve and pass the critics; median 0.35 s, slowest 0.65 s per day. Numbers live in `services/solver/day_scheduler.py`, `matrix.py`, `relaxation.py` and `services/planner/day_constraints.py`.
- **Revisit when:** testers report unrealistic days (tune speeds, windows, shares), or a routing API arrives (v1).

## D-026: Product name is Safarnaksha · `accepted` · 2026-12-16
- **Context:** "TripWeaver" was a working name and is already used by others; "Tripweave" (App Store) and "RoamWeave" (a travel planner) are also too close.
- **Decision:** The product is **Safarnaksha** (*safar* = journey, *naksha* = map or layout). It replaces the old name everywhere the repo owns it: UI text, page titles, API title, package names, docs, the Docker Compose project, and the Postgres user and database names. The Claude Design export in `docs/design/system/` stays as exported; its `TripWeaver.*` names mean Safarnaksha (see `docs/design/README.md`).
- **Consequences:** On 16 Dec 2026, safarnaksha.com, .in and .app were unregistered and a web search found no product with this name; a trademark search (IP India, classes 9, 39 and 42) is still to be done by the owner. Local setups must update `.env` and start a new Compose project, because the database volume name changes; the old volume is kept until deleted by hand. The GitHub repo and the local folder keep the name `tripweaver` until the owner renames them.
- **Revisit when:** the trademark search finds a conflict.

## D-027: Google Places usage, storage and attribution · `accepted` · 2026-12-31
- **Context:** Phase 4b switches the app from fake place data to Google Places API (New) (D-003). Google's terms limit what may be stored, and Google bills by the most expensive field requested.
- **Decision:**
  - *Storage* (Places policies and Maps Service Terms §15, read 2026-12-31): we store Google **place IDs** indefinitely (allowed). Latitude/longitude may be cached for at most **30 days**; when the pipeline needs them (slice 3) they go into a cache with `expires_at`, never into plan versions. Names, addresses, ratings, opening hours and photos are **not stored**: they are used during a request or generation job and dropped. Plans keep place IDs and our own fields (LLM-written titles and text, times, costs); place links use Google's Maps URL with the place ID.
  - *Picked destinations:* the questionnaire saves a `PlaceRef` (place ID, the suggestion's name, region, country, our tags). Assumption: a locality name the traveller picked is their answer, not a copy of Google's business data. Revisit if Google's terms are read otherwise.
  - *Autocomplete:* sessions (a browser-made token per search) end with a Place Details call for `id,addressComponents` only (Essentials tier). The name comes from the picked suggestion, avoiding the Pro-tier `displayName`. Destinations use the types `locality`, `administrative_area_level_1`, `colloquial_area`, `natural_feature`, `national_park` (found Spiti Valley, Kullu, Valley of Flowers in live tests); starting cities use `(cities)`.
  - *Tags:* Google has no "mountain" tag, so our tags come from our curated list (`services/places/data/known_places.json`, matched by name or alias and country) plus a Himalayan-region rule (`services/places/tags.py`).
  - *Limits:* every call counts against our own daily limit (`provider_usage`, `PLACES_DAILY_LIMITS`, default SearchText 250, GetPlace 450, Autocomplete 900), below the caps set in Google Cloud (300 / 500 / 1,000; other methods 0). Our day follows Google's quota day (UTC−8). A used-up quota is never retried; 5xx and network errors are retried twice with backoff and jitter.
  - *Attribution:* wherever Places content is shown without a Google map, the text "Google Maps" (`translate="no"`, Roboto 400, 12 px, #5E5E5E or white) sits inside the same box, e.g. the suggestions list (`.google-attribution`).
- **Consequences:** No long-lived copy of Google data; plan pages show our own text and link out to Google Maps. Re-solving a plan later (Phase 6) re-fetches coordinates and opening hours. Opening hours, rating and price level are Enterprise-tier fields for Text Search (7,000 free calls a month for India billing), which the pipeline needs.
- **Revisit when:** Google's terms change, or we add a Google map (then the Maps JS attribution rules apply).

## D-028: Phase 4b defaults chosen by the owner · `accepted` · 2026-12-31
- **Context:** Before Phase 4b, the owner accepted Claude's recommendations on six open questions.
- **Decision:**
  - Running the app uses real providers (`USE_FAKE_PROVIDERS=false`); tests, CI and Playwright stay on fakes and recorded LLM replies (CLAUDE.md testing rules).
  - LLM observability through our own `llm_calls` table (tokens, cost, latency, prompt version) and structured logs; no hosted tracing service in the MVP.
  - `poi_enrichment`: table and join built, no tags written yet.
  - Cost caps: a generation stops after $0.25 of LLM calls (to be tuned once real costs are measured); about $10 of live calls for the whole phase; every eval run is still approved separately.
  - Scope: one region per trip with at most 2 stay bases (PRD §18 Q5).
  - Mountain safety: a cautious altitude rule from published medical guidance, shown as general guidance (details and sources in a later entry).
- **Consequences:** No external tracing account; debugging relies on `llm_calls` and logs. Multi-city trips wait for v1.
- **Revisit when:** debugging generation gets hard without traces (consider Logfire), or testers ask for multi-city trips.

## D-029: Initial LLM models, prices and call limits · `accepted` · 2026-12-31
- **Context:** Slice 2 of Phase 4b needs working models before the evals can choose (D-022). The owner's OpenAI key lists the gpt-6.x family (`GET /v1/models`, 2026-12-31).
- **Decision:**
  - *Models (config only):* `LLM_MODEL_MAIN=openai:gpt-6.1-terra` (strategy, compose), `LLM_MODEL_FAST=openai:gpt-6-luna` (destination pick, scoring, text repair). The evals also try `gpt-6.2-sol` as the main model.
  - *Prices:* our own table in `LLM_PRICES` (USD per 1M tokens, input / cached input / output), from OpenAI's pricing page (Standard, short context ≤ 272k input tokens, read 2026-12-31): Terra 1.00 / 0.05 / 5.00, Luna 0.10 / 0.01 / 0.50, Sol 2.00 / 0.10 / 10.00. Not `genai-prices` (bundled with Pydantic AI): its 2026-12-31 data shows the long-context rates for these models, which would double our estimates.
  - *Limits per step:* at most 3 requests (1 plus 2 retries after output that fails validation), 60 s timeout per request. The per-plan cap (D-028) is checked before each call; failed calls' tokens still count.
  - *Logging:* one `llm_calls` row per step (tokens, cached tokens, requests, cost, latency, prompt version, error class). Never prompt or output text, and never error messages (they can echo traveller input).
  - *Quiet library:* Pydantic AI's start-up banner and daily online version check are switched off (`PYDANTIC_AI_NO_BANNER`, `PYDANTIC_AI_NO_VERSION_CHECK`).
- **Consequences:** A live check (`scripts.llm_ping`, 2026-12-31): Terra 103 in / 30 out tokens, $0.000253, 5.5 s; Luna 103 / 27, $0.000024, 1.9 s. Prices must be updated by hand when OpenAI changes them or a model changes.
- **Revisit when:** the Phase 4b evals pick other models, or OpenAI changes prices.

## D-030: Planner steps P0-P4: rules and assumptions · `accepted` · 2026-12-31
- **Context:** Slice 3a of Phase 4b builds the first half of the pipeline (PRD §6): destination, strategy, retrieval, scoring and scheduling. Real Google data showed problems the fake data hid.
- **Decision:**
  - *P0:* a single place is located (no LLM). A shortlist is decided by the fast model, which can only answer with a ref from the list (anything else falls back to the first option). "Suggest for me" needs the traveller's pick first (slice 4).
  - *P1:* the main model's strategy is normalised in code instead of re-asked: exactly one day entry per trip day, base and query numbers clamped, duplicate queries dropped, a stay and a meal search added per base if missing. No times or ordering (D-009).
  - *P2:* queries are searched as "<query> in <destination>" within 25 km of their base (4 at a time). Google's types decide the purpose: lodging is a stay, food places are meals, anything else is an activity. Service businesses (car rental, travel agents, banks…) are dropped. Duplicate listings are merged into the most-rated one: same distinctive name words within 2 km, or one name containing the other within 600 m. At most 150 candidates. Names are NFKC-normalised.
  - *P3:* the fast model scores places to visit and eat in batches of 25 (3 at a time), seeing short refs ("c7"), never place IDs; answers for unknown refs are ignored. Exclusions (must-avoid, diet, accessibility, safety) are applied in code. Stays are not scored by the model.
  - *P4:* a day's pool is every scored place within 25 km of its base and open on that date; places from the day's focus queries get +0.2. Rest days allow one activity. Stays: rating + popularity − distance − price-level gap to the comfort level. Flexible dates use the month's first days (Assumption: only decides which weekdays' hours apply).
  - *Coordinates:* kept in `places_cache` for at most 30 days (D-027), refreshed by every search, expired rows deleted on each write.
  - *Tests:* real LLM replies are recorded on our fake place data (`scripts.record_llm_fixtures`) and replayed by a fake model keyed by a hash of instructions + prompt; a changed prompt fails loudly until re-recorded.
- **Consequences:** Live run on real Google data (2026-12-31, Manali family, 5 days): 126 places considered, every day feasible with real restaurants at lunch and dinner, 5 LLM calls, $0.0071, 29 s for P0-P4. Known gaps, for the evals: a day can sit idle until lunch when its stop limit is reached early; restaurants are never repeated across days; must-dos only steer searches (not enforced as must-visits); the altitude rule comes with the critics (P6).
- **Revisit when:** eval results or testers point at one of the gaps.

## D-031: Cautious altitude rule · `accepted` · 2026-12-31
- **Context:** D-028 asked for a cautious altitude rule from published medical guidance, shown as general guidance. Mountain trips are part of the launch wedge (D-014).
- **Decision:** Guidance used (Wilderness Medical Society, as summarised by the CDC Yellow Book and AAFP, read 2026-12-31): avoid going up to sleep at ≥ 2,750 m in one day; above 3,000 m raise sleeping altitude by ≤ 500 m a night; a rest day per 1,000 m gained. Our plans have ≤ 2 bases in one region, so: **the first day at any base where you sleep at ≥ 2,750 m is a rest day**, applied right after the strategy (P1) and re-checked by the plan checks. Elevations come from a curated table (`services/critics/data/elevations.json`, approximate, from public sources); an unknown place tagged `high_altitude` counts as high. Plans that sleep high get an altitude risk saying it is general guidance, not medical advice. The "rest day every 3–4 days" wording seen in secondary sources is not used.
- **Consequences:** Leh, Spiti (Kaza) and similar trips start with an easy day. Ascent between two high bases is not yet checked against the 500 m rule (two bases rarely differ that much within one region).
- **Revisit when:** an expert (PRD §18 Q7) reviews the rule, or multi-region trips arrive (v1).

## D-032: Planner steps P5-P8: text, checks, repair, saving · `accepted` · 2026-12-31
- **Context:** Slice 3b completes the pipeline (PRD §6): compose, critics, repair, persist.
- **Decision:**
  - *P5:* one main-model call per day (in parallel, 3 at a time) plus one for the whole trip. The model sees stops as refs ("b3") with a part of the day, never clock times, and returns text by ref; skipped stops get plain default text.
  - *Money:* activities and meals from the scored per-person costs × travellers (a meal break costs the median scored meal); stays = the model's price per night for the group × nights (num_days − 1); local transport, the return journey and extras are the model's whole-trip estimates. Food and activities are never part of the model's estimates. If the return journey comes back as 0, the budget says it isn't included.
  - *Plan contract:* `places` holds only a Google Maps link (built from the place ID) and our tags (D-027). Titles, descriptions and stay names are our text.
  - *P6:* the solver's critics (hours, meals, pace, travel, per-day budget, grounding, repeats) plus plan checks in `services/validation/plan.py`: dates, order and overlaps, grounding, no clock times in text, pace (rest days ≤ 1 stop), altitude (D-031), locked blocks unchanged, and budget fit.
  - *Budget fit is a warning, not a hard failure:* the solver can't change stay or travel prices, so an over-budget plan is still useful when clearly flagged. Confirmed by the owner on 2026-12-31; PRD §6.3 updated.
  - *P7 (max 2 rounds):* days whose text mentions clock times are rewritten by the fast model; times that survive are removed in code. Any other hard problem means no plan is saved and the traveller sees a plain error.
  - *P8:* `plans` table, append-only (only `status` moves current → archived), one current plan per trip enforced by a partial unique index; the trip row is locked while saving; unvalidated plans are refused.
  - *Limits:* a whole run stops after 120 s or at the per-plan cost cap (D-028), with a readable error.
- **Consequences:** Live run on real Google data (2026-12-31, Manali family, 5 days): 11 LLM calls, $0.034, 65 s; validation passed with 4 warnings (3 unknown opening hours; estimate above budget because the high end of activity costs is generous). Known gaps for the evals: generous high-end activity prices; idle mornings when the stop limit is reached early (D-030).
- **Revisit when:** evals measure price accuracy and pace.

## D-033: Generation jobs, live progress and the fake planner · `accepted` · 2026-12-31
- **Context:** Phase 4b slice 4 runs the pipeline from the app: a background job per generation, live progress in the browser (PRD §14, D-006, D-013), and a way to run it in e2e tests without paid calls.
- **Decision:**
  - *Jobs:* `POST /trips/{id}/generate` creates a `generation_jobs` row (status `running`) and starts an asyncio task; it returns 202 with the job ID. A partial unique index allows one running job per trip (a second start gets 409). Each trip may start 3 generations in 24 hours, failed ones included (`GENERATIONS_PER_TRIP_PER_DAY`; 429 beyond), on top of the $0.25 cap per plan. Trips whose destination is "suggest for me" get 409 until suggestions are built (next PR).
  - *Table vs PRD §13:* no `queued` status (jobs start at once), `created_at` instead of `started_at`, plus `input_version`, `plan_version` and `steps` (the progress log). `llm_calls.job_id` now references the job.
  - *Progress:* the planner's step reports are appended to `steps` (JSONB `||`, no read-modify-write). `GET /jobs/{id}` and `GET /jobs/{id}/events` (SSE) return the same AG-UI-shaped events, built from the row: RUN_STARTED, STEP_STARTED/FINISHED with a label, then RUN_FINISHED (with the plan version) or RUN_ERROR. Each event's position is its SSE id; a reconnect with `Last-Event-ID` resumes after it. The stream re-reads the row every 0.5 s (no in-memory pub/sub) and closes after 180 s. STATE_SNAPSHOT/DELTA wait for the Phase 5 dashboard.
  - *Auth:* both job routes need the trip's `X-Trip-Token`, so the browser reads the stream with `fetch()` (EventSource can't send headers) and reconnects itself with backoff.
  - *Proxy:* the stream sends `Cache-Control: no-cache, no-transform`; without it the Next.js server gzips it and every event arrives at the end (measured 2026-12-31).
  - *Restarts:* on startup, jobs still `running` are marked failed ("The server restarted while planning"); on shutdown, running tasks are cancelled and marked failed. One process only (D-006).
  - *Fake planner:* with `USE_FAKE_PROVIDERS=true` the LLMs are a deterministic fake (`services/llm/fake.py`) that answers each step from its output type and the refs in the prompt, with text marked as sample text. Recorded real replies stay the unit-test fixtures (they need exact prompts).
  - *UI:* the trip page shows "Create my plan", a live step list, then a plain day-by-day list with Google Maps links and attribution. The dashboard is Phase 5.
- **Consequences:** Live run through the browser (2026-12-31, real Google + OpenAI, Manali family): plan shown after 66 s, 12 LLM calls linked to the job, $0.035. Planning can't survive a restart and runs in one process; a queue (arq/Celery) is the upgrade path (D-006).
- **Revisit when:** more than one backend process, or generations need retries across restarts.

## D-034: Destination suggestions ("suggest for me") and a global daily plan cap · `accepted` · 2027-01-01
- **Context:** Trips whose destination is "suggest for me" stopped at "pick a destination first" (D-033). The owner also wants a free preview to share with friends, which needs a guard on total spend (2027-01-01).
- **Decision:**
  - *Flow:* after saving answers, the trip page asks for suggestions once by itself and shows 3 cards; picking one saves a **new answers version** with that place as the destination (`kind: place`), then planning runs as usual. Rounds are saved, so a reload shows the same cards without a new call.
  - *Retrieve, then choose (rule 5):* the fast model (`destination_suggest.v1`) proposes 4 places in India by name (why it fits, season fit, budget fit as fits / tight / over, all rough). Each is looked up with Text Search asking for `places.id` only (the cheapest Text Search SKU, "Essentials IDs Only"); ideas Google can't find are dropped and at most 3 are shown. Earlier suggestions are passed in as data so later rounds differ.
  - *Travel estimate:* straight-line distance from the starting city × 1.3, at 45 km/h for hill destinations (our tags) and 55 km/h otherwise, rounded up to 30 minutes, labelled "Estimate". Live check: Delhi to Bharatpur 4.5 h, Ramnagar 6 h, Nainital 7 h (real drives about 4, 5-6 and 6.5-7 h).
  - *Storage (D-027):* `destination_suggestions` keeps per round the place IDs, our own text (the model's name for the place, reasons, notes) and the travel minutes. No Google names or coordinates. Picking a place calls Place Details for `addressComponents` (Essentials), as the search box does.
  - *Routes, changed from PRD §14:* `GET /trips/{id}/destinations/suggestions`, `POST /trips/{id}/destinations/suggest`, `POST /trips/{id}/destinations/choose`, all behind the trip token, instead of an open `POST /destinations/suggest` with raw answers, so only a trip's owner can spend suggestion calls.
  - *Limits:* 3 rounds per trip in 24 hours (PRD §10 says 3 rounds; per day matches plan generations). A round costs one fast-model call (live: $0.0013, 16 s) plus 4 ID-only searches and up to 4 Place Details calls.
  - *No photos (PRD §10 asked for 3):* each photo is a paid Place Photo call on every view, and photos need author attribution. Cards link to Google Maps instead.
  - *Global cap:* at most `GENERATIONS_PER_DAY_GLOBAL` (default 50) plan generations across all trips in 24 hours; then 429 "Planning is paused for today". Suggestions are refused too, since nothing could be planned. Two starts at the same moment can overshoot by one (accepted). In practice Google's daily Text Search quota stops plans earlier (about 14 searches per plan).
- **Consequences:** The whole flow works offline in e2e (the fake planner suggests fake places). Live run (2027-01-01): suggestions in 19 s, then a Bharatpur plan in 42 s; trip total $0.035. The fast model's reply takes 12-16 s, most of the wait.
- **Revisit when:** testers find the wait too long (ask for 3 ideas, or lower the model's reasoning effort), want photos, or trips abroad are supported.

## D-035: Free preview hosting on Vercel + Render + Neon · `accepted` · 2027-01-01
- **Context:** The owner wants to share a sample with friends without paying for hosting (2027-01-01). The backend needs one long-running process: generation jobs are asyncio tasks and progress streams over SSE (D-006, D-033). So serverless functions don't fit it.
- **Decision:**
  - *Hosts (free tiers, checked 2027-01-01):*
    - frontend on **Vercel Hobby** (personal, non-commercial use)
    - backend as a Docker web service on **Render free** in Singapore (512 MB, 0.1 CPU; sleeps after 15 idle minutes and takes about 1 minute to wake; 750 hours a month)
    - Postgres on **Neon free** in Singapore (1 GB, 100 compute hours a month; sleeps after 5 minutes)
  - *Not chosen:* an Oracle Cloud always-free VM. Its ARM allowance was halved in 2026, it needs a card, idle VMs get reclaimed, and the owner would run the server. Vercel + Render + Neon need no server care and redeploy on every merge.
  - *Wiring:* the browser only talks to Vercel; the existing `/api` rewrite forwards to Render. `render.yaml` is the Render Blueprint (validated against Render's JSON schema). Secrets and model IDs are typed into Render's dashboard (`sync: false`), never committed.
  - *Image:* the Dockerfile's default command now serves production (migrations, then one uvicorn process on `$PORT`, no reload); docker compose sets the old `--reload` command for development.
  - *Database URL:* `DATABASE_URL` accepts libpq-style URLs as pasted from Neon. The scheme becomes `postgresql+asyncpg`, `sslmode` becomes asyncpg's `ssl`, and `channel_binding` (unsupported by asyncpg) is dropped. TLS and SCRAM authentication remain. Neon's direct endpoint is used, not its pooler.
  - *Sleeping server:* the frontend shows "Waking up the planner" while any API request (except slow-by-design suggestions) runs longer than 4 s. The progress stream reopens after a normal close with `Last-Event-ID` and a 1 s pause, without counting it as a failure, in case a proxy cuts long responses.
  - *Staying free:* the Google console's daily SearchText cap drops to 230 (about 6,900 a month, inside the 7,000 free Enterprise calls, D-027) and the app's own limit to 220. The Places key can't be IP-restricted: Render's free outbound IPs are shared ranges, and dedicated IPs are paid. OpenAI is the only cost: about $0.035 a plan, at most about $1.75 a day under the global cap (D-034).
- **Consequences:**
  - Measured locally (2027-01-01) with the production image and real providers: 127 MiB idle, 241 MiB peak during a plan, the plan done in 53 s.
  - The first visitor after a quiet spell waits about a minute. A restart or sleep during a plan fails it with the restart message.
  - Whether live progress streams step by step through Vercel's proxy is unverified until the owner deploys; the reopen logic keeps it correct either way.
  - Whether Render's free plan accepts a Docker service through a Blueprint wasn't confirmed from Render's docs (the free-plan page couldn't be read); the guide says what to do if it doesn't.
- **Revisit when:** friends find the wake-up wait too long (paid instance or a keep-awake ping), usage outgrows the free tiers, or the preview turns commercial (Vercel Hobby forbids that).

## D-036: Everything on Vercel; plans run through Vercel Queues there · `accepted` · 2027-01-02
- **Context:** The owner wants the whole preview (website, API, database) on Vercel rather than Render (2027-01-02). Vercel runs Python as serverless functions (Fluid compute): several instances at once, at most 300 s per request on Hobby, and no documented Python way to keep working after a response (JS has `waitUntil`). D-006's in-process asyncio task could die once POST /generate returns, and D-035's startup rule ("fail every running job") would fail plans another instance is still running.
- **Decision:**
  - *Job launchers:* `generation_jobs` stays the source of truth. `JOB_LAUNCHER=inprocess` (default: local, tests, e2e, Render) keeps D-006's asyncio task. `JOB_LAUNCHER=vercel_queue` sends a message with just the job ID to a Vercel Queue topic (`generation`, idempotency key = job ID). A queue-triggered function (`app/queues/generation.py`, declared in `[[tool.vercel.subscribers]]`) runs it with up to 300 s; the queue keeps the message leased meanwhile. If sending fails, the job fails with "Couldn't start planning" (503).
  - *Run once:* a runner claims a job first (`generation_jobs.started_at`, set by a conditional UPDATE). A later delivery of the same message does nothing. The consumer allows 2 attempts, so a first attempt that died before claiming still gets planned.
  - *Dead runs:* a job still running 6 minutes after it was created (the pipeline stops at 120 s, a function at 300 s) is failed with "Planning was interrupted". This happens at startup in queue mode (in-process mode still fails all running jobs at startup: they were its own), when a trip or job is read, and before a trip starts a new plan.
  - *Package:* `vercel-queue` 0.11.x (official Vercel SDK; the Queues service is beta, on all plans, 1M operations a month free on Hobby). Its embedded queue service tests the whole path locally (POST /generate → send → delivery → consumer → plan saved).
  - *Vercel setup:*
    - `[tool.vercel]` in `backend/pyproject.toml` declares the entry (`app.asgi:app`, a module-level app) and the build step (`scripts/vercel_build.py`: `alembic upgrade head` when `VERCEL_ENV=production` only).
    - Neon comes from the Vercel Marketplace. Its integration sets `DATABASE_URL` (pooled) and `DATABASE_URL_UNPOOLED`; the app and migrations prefer the direct one (asyncpg prepared statements don't work through PgBouncer).
    - Function region Singapore, next to the database. The API project builds production only, so previews never touch the database.
  - *Consumer services:* the consumer opens a fresh engine and HTTP client per message and closes them afterwards. A pool can't cross event loops, and setup costs well under a second of a roughly 1-minute plan.
- **Consequences:**
  - No Render wake-up minute; cold starts take seconds (*Estimate*).
  - The Hobby plan's monthly allowances (4 h Active CPU, 360 GB-h memory, 1M invocations) pause the deployment when used up, rather than billing.
  - D-006 and CLAUDE.md rule 11 now name two launchers. D-035 (Render) remains a documented alternative in the guide's appendix.
  - Queue behaviour on real Vercel (subscriber registration, OIDC auth, lease renewal) is verified only by the SDK's embedded service until the owner deploys.
- **Revisit when:** Queues leave beta or change their API, plans need retries across failures, usage outgrows Hobby, or the preview turns commercial.
