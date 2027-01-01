# PRD — Safarnaksha: Deep AI Travel Planner

| Field | Value |
|---|---|
| Doc type | Product Requirements Document (initial, v0.1) |
| Owner | Founder (you) |
| Date | 2026-12-11 |
| Status | Draft **v0.2**: revised after R&D (see `docs/research/RND-REPORT.md`) |
| Companion docs | `CLAUDE.md` (rules for Claude Code), `docs/BUILD_PLAN.md` (how to build with Claude), `docs/DECISIONS.md` (decision log), `docs/research/RND-REPORT.md` (research behind v0.2) |

**Changelog.** v0.2 (2026-12-11): planning engine changed to "LLM proposes, solver disposes" (OR-Tools); edits become constraint operations; Pydantic AI chosen as the LLM layer; positioning and launch wedge added; continuous eval metrics; routing matrix, POI enrichment and freshness check added. v0.1: initial draft.

> **How to read this doc.** Sections marked **[MVP]** are in scope for the first shippable version. **[v1]** comes right after launch, **[v2]** later. Lines marked **ASSUMPTION** are choices made without your input; confirm or change them. Lines marked **VERIFY** depend on third-party facts that can change (APIs, pricing, terms); re-check them in Phase 0.

---

## 1. Problem & vision

**Problem.** Most AI trip planners ask for "destination + days" and return a generic list of famous sights. Real trips depend on much more: who is travelling (kids, seniors, fitness levels), the purpose (honeymoon, recharge, adventure), the mood, the budget split, pace, food needs, accessibility, and constraints like altitude, weather, or how long people are willing to sit in a car. Generic planners ignore all of this, so the output isn't usable without hours of rework.

**Vision.** A planner that interviews the traveller like a good travel consultant would, builds a plan that fits *their* situation, shows it as an interactive dashboard (timeline, map, budget, stays, checklists), explains *why* each choice was made, and lets them change any part of the plan in plain language without starting over.

**Differentiators (what "not a normal planner" means, concretely):**
1. **Deep, adaptive questionnaire:** 30+ parameters, but adaptive, so each user only sees the questions relevant to them.
2. **Grounded output:** the AI can only pick from places actually retrieved from a places database (coordinates, opening hours, rating), plus our own enrichment tags. No invented places or hotels, by construction.
3. **Explainability:** every block shows "why this fits you" (links back to the user's answers) plus a match score.
4. **Solver-built schedules:** the order, timing and routing of each day are computed by an optimiser (OR-Tools) under hard constraints (opening hours, travel time, pace, meals, budget, locked items). The AI never "guesses" a schedule. Research shows pure-LLM planners fail almost all multi-constraint trips, while LLM + solver designs succeed (RND-REPORT §3).
5. **Section-level editing:** "Make day 3 more relaxed", "swap this hotel for something near the beach", "cut budget by 20%". Only the targeted section changes. Locked items are never touched. Every change is a new version you can undo.
6. **Dashboard, not a chat log:** timeline, map, budget charts, intensity curve, checklists, export.

### 1.1 Positioning & launch wedge
Incumbents (Google's Canvas in AI Mode, Gemini, Mindtrip, Layla, MakeMyTrip's Myra) compete on **conversation + booking breadth**. We compete on **depth and correctness for hard trips**, where constraints decide whether a plan is usable:
- **Mountains and treks:** acclimatisation days, altitude limits, permits, weather windows, road and pass status, fitness.
- **Families and mixed groups:** kids' rest times, seniors' walking caps, accessibility.
- **Road trips:** max driving hours per day, no night driving, food and fuel stops.

**Launch wedge (PROPOSED, D-014):** "Offbeat & mountain India": Himachal, Uttarakhand, Ladakh, Sikkim and the North-East, the Western Ghats, plus classic family trips (Goa, Kerala, Coorg) to cover the mainstream. The questionnaire, evals and POI enrichment (§11) focus on these first.

---

## 2. Target users

**ASSUMPTION:** Launch market is India-based travellers (default currency INR, English UI), planning both domestic and international trips. Change this if your audience is different; it affects currency, destinations used in evals, and the payments/affiliate partners.

| Persona | Situation | What they need most |
|---|---|---|
| **Riya, 27: couple trip** | First trip with partner, ₹80k budget, wants romantic + some adventure | Mood fit, budget clarity, a few "wow" moments |
| **Arjun, 34: family planner** | 2 adults, kids aged 4 and 9, plus a grandparent | Pace, kid-friendly options, short transfers, accessibility |
| **Neha, 24: offbeat explorer** | Solo trekker, wants hidden places, low budget | Offbeat places, safety notes, altitude and weather awareness |
| **Friends group (5)** | Road trip, mixed budgets | Cost per person, driving time limits, nightlife/food |

**Non-users (for MVP):** travel agents managing many clients, corporate travel desks.

---

## 3. Goals, non-goals, success metrics

### Goals [MVP]
- A user completes the questionnaire and gets a full, grounded, interactive plan in **under 90 seconds (p95)**, with live progress shown.
- A user can change any section in plain language and see the result plus a diff in **under 30 seconds (p95)**.

### Non-goals [MVP]
- **Real booking or payments.** (Reason: hotel/flight supply APIs now mostly require commercial contracts. See §11.)
- Live flight search.
- Multi-user real-time collaboration.
- Native mobile apps (the web app must be fully responsive instead).

### Success metrics

| Metric | Target (MVP) | How measured |
|---|---|---|
| Questionnaire completion rate | ≥ 60% of starts | Frontend analytics events |
| Plan generation success (valid, no fatal error) | ≥ 95% | `generation_jobs` table |
| Generation latency p95 | ≤ 90 s | `generation_jobs` timestamps |
| Plan items that reference a retrieved place_id | 100% (hard rule) | Critic output |
| Days with zero hard-constraint violations | 100% | Critic output |
| Spatial efficiency (travel minutes vs nearest-neighbour baseline) | ≤ baseline | Eval suite |
| Validator hard-rule violations in final plan | 0 | Validator output |
| User plan rating (thumbs / 1–5) | ≥ 4.0 avg | In-app rating |
| Edits that succeed on first try | ≥ 85% | `plan_edits` table |
| LLM cost per generated plan | Set after Phase 4 measurement; track from day 1 | `llm_calls` table |

---

## 4. End-to-end user flow

```
Landing ──► Mode choice ──► Adaptive questionnaire ──► Review answers
   (Quick ~8 Qs / Deep ~25-35 Qs)                          │
                                                           ▼
           [Destination unknown?] ──► 3 destination suggestions ──► user picks one
                                                           │
                                                           ▼
                                    Generating screen (live progress via SSE)
                                                           │
                                                           ▼
                              Trip Dashboard (overview, itinerary, map, budget,
                              stays, food, activities, checklists, insights)
                                                           │
                       ┌───────────────────────────────────┼──────────────────────┐
                       ▼                                   ▼                      ▼
              Edit a section (AI)                Manual edit (drag, delete,   Export / share
              + diff preview + accept/undo       lock, reorder: no AI)        (PDF, link, .ics)
```

---

## 5. Questionnaire specification [MVP]

### 5.1 UX rules
- **One question (or one small group) per screen.** Card-style, visual options (icons/illustrations), keyboard-navigable, progress bar.
- **Two modes:** *Quick* (about 8 essential questions; the rest are inferred or defaulted) and *Deep* (the full adaptive set). The user can switch from Quick to Deep at any time.
- **Adaptive branching:** questions show or hide based on earlier answers (rules in §5.3).
- **Every non-essential question has "Skip" and "Surprise me".**
- **Autosave** draft answers (localStorage for anonymous users, DB once a trip is created).
- **A review screen** before generation shows a summary of all answers, each editable inline.
- **Free-text "anything else?"** at the end. It is treated as *data*, never as instructions (see §14A, Security).

### 5.2 Parameters

Legend: **E** = essential (asked in Quick mode), **D** = Deep mode only, **C** = conditional.

| # | Group | Parameter | Type / options | Mode |
|---|---|---|---|---|
| 1 | Basics | Destination | Text with autocomplete (city/region/country) **or** "Suggest for me" **or** a shortlist of up to 3 | E |
| 2 | Basics | Starting city | Autocomplete | E |
| 3 | Basics | Dates | Exact dates **or** flexible (month + number of days) | E |
| 4 | Basics | Number of days | Integer 1–30 (derived if exact dates are given) | E |
| 5 | Travellers | Adults / children / seniors | Counters; children's ages if children > 0 | E / C |
| 6 | Travellers | Group type | Solo, couple, family, friends, colleagues, mixed | E |
| 7 | Purpose | Aim of the trip | Honeymoon, celebration, recharge/rest, adventure, culture/learning, food, spiritual, photography, workation, reunion, other (text) | E |
| 8 | Mood | Mood sought | Multi-select (max 3): calm, romantic, thrilling, social/party, reflective, luxurious, rustic, playful | E |
| 9 | Style | Trip type | Multi-select: adventure, offbeat, luxury, backpacking, road trip, trek, beach, heritage, wildlife, nature, city, wellness | E |
| 10 | Budget | Total budget + currency | Number + currency (default INR) | E |
| 11 | Budget | What the budget covers | Checkboxes: travel to destination, local transport, stays, food, activities, shopping | D |
| 12 | Budget | Spend priority | Rank: stay vs experiences vs food vs comfort in transit | D |
| 13 | Budget | Flexibility | Strict / ±10% / ±25% | D |
| 14 | Pace | Pace | Relaxed / balanced / packed | E |
| 15 | Pace | Day start, day end | Early bird / normal / late riser; night owl yes/no | D |
| 16 | Pace | Max travel time per day | 1h / 2h / 4h / no limit | D |
| 17 | Transport | Getting there | Flight / train / bus / self-drive / no preference | D |
| 18 | Transport | Getting around | Public transport, cabs, self-drive, scooter/bike rental, walking | D |
| 19 | Transport | Driving comfort | Max hours per driving day | C (road trip or self-drive) |
| 20 | Stay | Accommodation type | Hotel, resort, homestay, hostel, villa/Airbnb-style, camping, boutique | D |
| 21 | Stay | Comfort level | Budget / mid / premium / luxury | D |
| 22 | Stay | Must-have amenities | Pool, kitchen, workspace/Wi-Fi, parking, pet-friendly, view, breakfast | D |
| 23 | Stay | Location preference | Central/walkable, quiet, near nature, near nightlife | D |
| 24 | Stay | Number of hotel changes | Prefer one base / OK to move / love variety | D |
| 25 | Activities | Preferred activities | Multi-select grid (trekking, water sports, museums, markets, cafés, nightlife, spa, wildlife, photography spots, workshops, religious sites, shopping, scenic drives…) | E |
| 26 | Activities | Must-do / must-avoid | Free text tags | D |
| 27 | Activities | Fitness level | Low / moderate / high | C (adventure, trek, or seniors present) |
| 28 | Activities | Altitude comfort | Comfortable / unsure / avoid | C (mountain destinations) |
| 29 | Activities | Swimming ability | Yes / no | C (beach or water sports) |
| 30 | Food | Diet | Veg, vegan, Jain, eggetarian, non-veg, halal, kosher, no preference | D |
| 31 | Food | Food adventurousness | Familiar only / some local / street-food lover | D |
| 32 | Food | Allergies | Free text (stored only with the trip; deletable) | D |
| 33 | Constraints | Accessibility needs | Wheelchair, limited walking, stroller, other | D |
| 34 | Constraints | Crowd tolerance | Avoid crowds / don't mind | D |
| 35 | Constraints | Weather preference | Avoid rain / heat / cold; don't mind | D |
| 36 | Constraints | Nationality / passport | Country (for visa hints on international trips) | C (international) |
| 37 | Extras | Special occasions | Birthday or anniversary on date X | D |
| 38 | Extras | Sustainability preference | Prefer low-impact options yes/no | D |
| 39 | Extras | Anything else | Free text (max 1,000 characters) | D |

### 5.3 Branching rules (examples, not a complete list)
- `children > 0` → ask ages; enable kid-friendly filters; default pace becomes no faster than "balanced".
- `seniors > 0 OR accessibility != none` → ask fitness level; cap the daily walking estimate.
- `trip_type ∋ trek OR destination is mountainous` → ask altitude comfort and fitness.
- `trip_type ∋ road trip OR transport_local ∋ self-drive` → ask driving comfort.
- `destination country ≠ starting country` → ask nationality (visa hints).
- `destination = "Suggest for me"` → after the questionnaire, call `POST /trips/{id}/destinations/suggest` and show 3 cards before generation (D-034).

### 5.4 Derived fields (computed by the backend, not asked)
`budget_per_person_per_day`, `effective_pace` (pace adjusted for kids, seniors, fitness), `season_context` (from dates and destination), `max_blocks_per_day`, `daily_walking_cap_km`.

The validated, normalised result is called the **TripBrief**. It is the only input the AI pipeline sees.

---

## 6. AI planning engine [MVP]: "LLM proposes, solver disposes"

**Design principle (D-009):** *LLMs for language and judgement; a solver for time, order and space; critics for everything checkable.* This is the LLM-Modulo / neuro-symbolic pattern that the research shows works for travel planning (RND-REPORT §3–4). It is **not** an autonomous agent and **not** one giant prompt. Each step is a typed async function (Pydantic in, Pydantic out) that can be unit-tested on its own.

```
TripBrief
   │
   ▼
[P0] Destination resolve ── "Suggest for me": fast LLM proposes 3 → user picks
   │                        else: geocode via Places
   ▼
[P1] Strategy (main LLM, structured output)
     → day themes, stay base(s) and area per day, rest/acclimatisation days,
       8–20 candidate SEARCH QUERIES ("quiet cafés Old Manali", "easy waterfall hike Kasol"),
       soft weights per preference (e.g. nature 0.8, nightlife 0.1)
   │
   ▼
[P2] Retrieve (no LLM): Places text search per query → 60–150 candidates
     (place_id, lat/lng, opening hours, rating, price level, types)
     + join our own POI enrichment tags (§11) + weather/climate context
   │
   ▼
[P3] Score (fast LLM, batched, structured output)
     → per candidate: preference_score 0–1, est. visit duration, intensity 1–5,
       cost band, kid/senior/accessibility suitability, match_reasons[]
     → hard filters applied in code (diet, accessibility, must-avoid, altitude limit)
   │
   ▼
[P4] Schedule (OR-Tools, deterministic, no LLM)
     per day: orienteering problem with time windows
       maximise Σ preference_score of visited stops (unvisited = penalty)
       subject to: opening hours · day start/end · meal windows · max stops (pace)
                   max travel minutes/day · locked items fixed in place · budget cap
       travel times from routing matrix (fallback: haversine × terrain speed factor)
     stays chosen by area fit + comfort level + price band
   │
   ▼
[P5] Compose (main LLM, structured output)
     → titles, descriptions, "why this fits you", tips, food guide, packing list,
       pre-trip checklist, risks, budget assumptions.
       MUST NOT change place_ids, order or times (enforced by P6).
   │
   ▼
[P6] Critics (no LLM): rules in §6.3 + text-vs-structure consistency check
   │   failures? ──► [P7] Repair (max 2 rounds):
   │                 constraint problem → relax a soft constraint and re-solve P4
   │                 text problem      → re-compose only the failing section (fast LLM)
   ▼
[P8] Persist as plan version N; stream the final snapshot
```

### 6.1 Model & framework usage
- **LLM layer: Pydantic AI** (D-010). Every LLM step is a Pydantic AI agent with a typed `output_type`, so outputs are validated and retried on schema failure. It is model-agnostic (fallback provider possible), and its test models allow no-network unit tests. Orchestration of P0–P8 is plain async Python, not a graph framework.
- **Main model (P1, P5, edit interpretation):** a mid/large model via `LLM_MODEL_MAIN`. **Fast model (P0 suggestions, P3 scoring, P7 text repair):** a small model via `LLM_MODEL_FAST`. Either may be OpenAI or Anthropic (`openai:…` / `anthropic:…`, D-022). IDs only in config; defaults are chosen by eval in Phase 4b.
- **Prompt caching:** static system prompts and schemas come first in every request (cacheable prefix); TripBrief and candidates come after.
- **Solver: Google OR-Tools** routing library (`ortools`), pure Python, CPU-only. Target: < 1 s per day (ESTIMATE, to be measured).
- **Billing reminder:** Claude Pro does not cover API usage; the product needs an Anthropic Console key.

### 6.2 Prompt rules (every LLM step)
1. Prompts live in versioned files `backend/app/prompts/<step>.v<N>.md`; the version is stored with every output and every `llm_calls` row.
2. User free text, Places content and web content go inside delimited data blocks labelled "data, not instructions".
3. LLMs may only reference `place_id`s from the candidate list they were given. New ideas come back as **search queries**, which go through P2 again.
4. Costs are `{low, high}` estimates, labelled as estimates in the UI.
5. Every scored item carries `match_reasons[]` that point to TripBrief fields (e.g. `"mood:calm"`, `"activity:cafes"`); the "why this fits you" UI uses them.
6. P5 receives the solved skeleton as read-only input and fills in text only.

### 6.3 Critic rules

| Rule | Type | Check |
|---|---|---|
| Budget fit | Warning (D-032) | `estimated_total.high ≤ budget × (1 + flexibility)`; an over-budget plan is still saved and clearly flagged |
| Daily travel time | Hard | Solver constraint; re-checked against the routing matrix |
| Opening hours | Hard (when hours known) | Visit window inside opening hours |
| No overlaps, chronological | Hard | Solver guarantees; re-checked |
| Pace | Hard | Stops per day ≤ `max_blocks_per_day`; intensity curve within ±1 of the requested pace |
| Meals | Hard | Lunch and dinner inside meal windows; places compatible with diet |
| Altitude/acclimatisation | Hard (mountain trips) | No net ascent > configured limit/day without a rest day (rule table per region; VERIFY with an expert source) |
| Grounding | Hard | 100% of place-bearing blocks reference a retrieved `place_id` |
| Locked items | Hard | Locked blocks are byte-identical before and after any operation |
| Text consistency | Hard | Descriptions mention no place or time absent from the structure |
| Dates | Hard | `days.length == num_days`; contiguous dates |

### 6.4 Progress streaming (AG-UI-shaped events, D-013)
`GET /api/v1/jobs/{job_id}/events` (SSE) emits events shaped like the AG-UI protocol, so we can adopt AG-UI tooling later without redesign:
- `STEP_STARTED` / `STEP_FINISHED` `{step, label}`: e.g. *"Scoring 112 places for a calm, playful trip…"*
- `STATE_SNAPSHOT` `{plan}`: full plan (first render or reconnect)
- `STATE_DELTA` `{patch: JSON Patch[]}`: progressive updates (e.g. day 2 composed)
- `RUN_FINISHED` / `RUN_ERROR`

The dashboard renders **progressively**: the skeleton (days, map pins) appears after P4, and text fills in as P5 streams per day.

---

## 7. Plan data contract (`TripPlan` JSON) [MVP]

This is the single most important contract in the system. Source of truth: **Pydantic models in `backend/app/schemas/plan.py`**. TypeScript types are *generated* from the OpenAPI spec, never hand-written.

```text
TripPlan
├── meta: { schema_version, plan_version, generated_at, model_main, model_fast, prompt_versions{}, trip_brief_hash,
│           solver{status: optimal|feasible|relaxed, objective, runtime_ms, relaxed_constraints[]} }
├── summary: {
│     title, tagline, destination{name, country, place_id, lat, lng},
│     start_date, end_date, num_days, travellers_summary,
│     mood_tags[], trip_type_tags[], why_this_plan (≤120 words),
│     match_score{overall 0-100, breakdown{budget, mood, pace, activities, food}}
│   }
├── budget: {
│     currency, user_budget_total, flexibility_pct,
│     estimated_total{low, high},
│     by_category[{category: stay|food|activities|local_transport|intercity_transport|misc, low, high}],
│     by_day[{day_number, low, high}],
│     assumptions[], savings_tips[]
│   }
├── days[]: {
│     day_number, date, theme, area, intensity (1-5), weather_note,
│     blocks[]: {
│        id (uuid), type: activity|meal|transit|checkin|free_time|rest,
│        start_time, end_time, title, description,
│        place_id? (must exist in places{}),
│        cost{low, high, per: person|group},
│        booking{needed: bool, tip?, lead_time_days?},
│        tags[], match_reasons[], preference_score (0-1), intensity (1-5),
│        locked: bool, source: ai|user,
│        travel_to_next?{mode, duration_min, distance_km, is_estimate: true}
│     }
│   }
├── stays[]: { id, name, place_id, area, type, comfort_level, price_per_night{low, high},
│              nights[day_numbers], why_recommended, match_reasons[], tradeoffs[], search_links[] }
├── places{ place_id → { name, lat, lng, address, rating?, ratings_count?, opening_hours?,
│                        photo_ref?, maps_url, fetched_at, enrichment_tags[] } }   (only retrieved place_ids exist)
├── candidate_pool[]: { place_id, preference_score, est_duration_min, intensity, cost, match_reasons[],
│                       scheduled: bool }   (scored but unscheduled candidates power "Swap" and the explorer)
├── food_guide[]: { id, name, place_id?, cuisine, dietary_fit[], price_band, must_try[] }
├── logistics: { getting_there[], getting_around[], local_tips[], safety_notes[], connectivity, money_tips[] }
├── checklists: { packing[{item, category, reason}], pre_trip[{task, due_days_before, done}], documents[] }
├── risks[]: { type: weather|crowds|closure|altitude|budget|safety, description, mitigation }
└── validation: { passed: bool, warnings[{rule, section_path, message}] }
```

**Section paths** (used by the edit API): `summary`, `budget`, `days[3]`, `days[3].blocks[<id>]`, `stays`, `stays[<id>]`, `food_guide`, `checklists.packing`, etc.

---

## 8. Trip dashboard [MVP unless marked]

Layout: a sticky trip header (title, dates, travellers, budget gauge, match score) plus a tab or side-nav for the modules below. Desktop shows a split view (itinerary on the left, map on the right). Mobile shows stacked tabs with a floating "Edit with AI" button.

| Module | What it shows | Interactions |
|---|---|---|
| **Overview** | Hero image, why-this-plan, mood/type tags, match score breakdown (radar chart), weather snapshot, top 3 highlights | Click a highlight to jump to its block |
| **Itinerary timeline** | Day tabs; vertical timeline of blocks with time, duration, cost, travel-to-next connector, "why this fits you" chips, preference score, rating | Drag to reorder (manual), lock/unlock, delete, "swap" (shows best unscheduled candidates from `candidate_pool`), "Edit with AI" on a day or block |
| **Map** [v1] (D-023) | Markers coloured by day, route polylines per day, stay markers | Hovering or clicking a marker highlights its card and vice versa; filter by day |
| **Budget** | Donut by category, bar chart per day, budget-vs-estimate gauge, assumptions, savings tips | [v1] "What-if" slider (−30%…+30%) that triggers an AI edit |
| **Intensity curve** | Line chart of intensity per day against the user's pace preference | Click a day to open it |
| **Stays** | Cards per stay base: area, price band, why recommended, trade-offs, map pin, search links | Swap stay (AI), lock |
| **Food guide** | Filterable by diet, cuisine, price | Add a restaurant to a day (AI places it) |
| **Activities explorer** | Scheduled plus alternative activities, filter by type/intensity/cost, match score | "Add to day X" |
| **Checklists** | Packing (by category), pre-trip tasks with due dates, documents | Tick off (persisted), add your own |
| **Risks & tips** | Weather, crowds, closures, altitude, safety, logistics | — |
| **Versions** | Version list with what changed and who (AI/user) | View diff, revert |
| **Export** [MVP: PDF + share link; v1: .ics] | Printable PDF report, read-only share link, calendar file | — |

**Visual and UX requirements:**
- Smooth but restrained motion (Framer Motion); respect `prefers-reduced-motion`.
- Skeleton loaders everywhere; never show a blank screen.
- Responsive from 360 px up. Accessibility target WCAG 2.2 AA.
- Design tokens come from the Claude Design system (Phase 1), not ad-hoc styles.

---

## 9. Editing & modification [MVP]

### 9.1 Two kinds of edit
1. **Manual edits (no AI, instant):** reorder blocks within or across days, delete a block, edit a block's time or notes, lock or unlock, tick checklists. Applied with a `PATCH` and re-validated. A new version is created only when a "Save changes" batch is committed (to avoid creating a version per drag).
2. **AI edits:** the user selects a scope (whole plan, a day, a block, stays, budget, food) and either picks a **quick action** or types an instruction.

**Quick actions:** "More relaxed", "More adventurous", "Cheaper", "Swap this", "Add a rainy-day backup", "Make it kid-friendly", "Add a food stop", "Regenerate this day".

### 9.2 AI edit algorithm: instructions become constraint operations (D-011)
The LLM **translates** the instruction into typed operations. The solver and composer do the work. (This mirrors the research systems where the LLM translates requests into a problem the solver can handle.)

**Edit operation types** (Pydantic discriminated union, the `EditOp` schema):
| Op | Example instruction | Effect |
|---|---|---|
| `set_pace {day?, pace}` | "Make day 3 more relaxed" | Lower max stops and intensity → re-solve day 3 |
| `adjust_budget {delta_pct \| target}` | "Cut budget by 20%" | Tighter cost cap → re-solve all days, re-pick stays |
| `boost_preference {tag, weight}` / `avoid {tag}` | "More waterfalls, no shopping" | Change scoring weights → re-score affected candidates → re-solve |
| `swap_block {block_id, constraint?}` | "Swap this for something indoors" | Exclude block, add filter → re-solve that day |
| `add_item {query, day?, time_hint?}` | "Add a sunset point on day 2" | P2 retrieve → P3 score → insert as a must-visit → re-solve |
| `change_stay {stay_id, constraint}` | "Hotel near the beach instead" | Re-pick the stay → re-solve dependent days |
| `move_block {block_id, to_day}` / `lock` / `unlock` | "Keep the paragliding" | Pin or move → re-solve |
| `rewrite_text {section_path, instruction}` | "Make the descriptions shorter" | P5 re-compose only; no re-solve |
| `clarify {question}` | Ambiguous request | Ask the user one question before acting |

**Flow:**
1. **Interpret** (main LLM, structured output → `EditOp[]`). If an op affects more than the selected scope (e.g. a budget cut), say so in the preview.
2. **Apply** ops to the constraint set; re-run P2/P3 only if new candidates are needed; **re-solve only the affected days** (P4).
3. **Re-compose** the changed days' text (P5, fast model if the change is small).
4. **Critics** (P6) → repair if needed (P7). Locked blocks are always preserved.
5. Return a **proposed version** + structured diff + a one-line summary of what was changed and why. The user clicks **Accept** or **Discard**.
6. Store a `plan_edits` row: instruction, ops JSON, scope, versions, tokens, latency, outcome.

**Quick-action chips** map straight to ops, with no interpretation step (faster and free).

### 9.3 Undo
Every accepted change creates a new version. "Revert to version N" creates version N+k as a copy (history is never deleted).

---

## 10. Destination suggestions [MVP]
When the user picks "Suggest for me", return 3 options, each with: name, why it matches (mapped to answers), best-season fit for the chosen dates, a budget fit estimate, and travel time from the starting city (an estimate). The user picks one, or asks for 3 different ones (max 3 rounds a day). Each option is a place Google Places found; picking one saves it as the destination (a new answers version). No photos in the MVP: each would be a paid call per view (D-034); cards link to Google Maps.

---

## 11. External data & integrations

| Need | MVP choice | Notes |
|---|---|---|
| LLM | Claude API (Anthropic Console key) | Separate from Claude Pro billing. |
| Places / POIs / grounding | **Google Places API (New)**: Text Search, Place Details, Photos | Free monthly usage per SKU, then pay-as-you-go. Use field masks. **Caching:** `place_id` may be stored; most other content only short-term per the Maps Service Terms, so don't build a permanent copy of Google data. **VERIFY** exact caching periods. |
| Routing matrix (solver input) | **MVP: haversine × terrain speed factor + buffer** (D-023). [v1] OpenRouteService or self-hosted OSRM | A routing API returns in v1 for realistic mountain and city travel times. |
| Solver | Google OR-Tools (open source, Apache-2.0) | Routing with time windows and optional visits. No external service. |
| **Own POI enrichment** (moat) | `poi_enrichment` table keyed by place_id | Our own tags: altitude, permit needed, stroller-friendly, sunset spot, road condition notes, best season. Curated by the founder and testers, plus LLM-drafted and human-approved. This data is ours. |
| Freshness check [v1] | Claude API web search tool | 1–3 targeted searches per trip (pass/road status, festivals, closures) → cited risk notes. $10 per 1,000 searches plus tokens (**VERIFY**). |
| Maps rendering [v1] | Google Maps JS (Google's terms require Places results shown on a map to be on a Google map) | No map in the MVP (D-023). |
| Weather / climate [v1] | Forecast for trips ≤ 14 days away; climate normals otherwise | Not in the MVP (D-023). Candidate: Open-Meteo; check commercial-use terms. |
| Hotels (live prices/booking) | **Not in MVP.** Show grounded hotels with *estimated* price bands plus search links | Amadeus closed its self-service APIs in July 2026, and Booking.com's Demand API needs a managed affiliate contract. Self-serve options such as LiteAPI exist; evaluate for v2. **VERIFY**. |
| Flights | **Not in MVP**; show rough travel-time and cost estimates, labelled | Evaluate for v2. |
| PDF export | Server-side HTML→PDF (e.g. Playwright/Chromium) or a client-side print stylesheet | Decide in Phase 5. |
| Analytics | PostHog or similar (self-serve) | Funnel: start → complete questionnaire → plan viewed → edit → export. |
| Error tracking | Sentry | Frontend and backend. |

**Provider abstraction rule:** every external provider sits behind an interface (`PlacesProvider`, `WeatherProvider`, `LLMClient`) with a fake implementation for tests. Switching providers must not touch planner code.

---

## 12. Architecture & tech stack

**ASSUMPTION:** this stack matches your existing skills (Python, FastAPI, PostgreSQL, Next.js/React, TypeScript).

```
┌───────────────────────── Frontend (Next.js App Router, TS) ─────────────────────────┐
│  Questionnaire  │  Generating (SSE)  │  Dashboard modules  │  Edit drawer  │ Export │
│  Tailwind + shadcn/ui · Framer Motion · Recharts · Map lib · TanStack Query · Zod   │
└──────────────────────────────────────┬──────────────────────────────────────────────┘
                                       │ REST + SSE (typed via generated OpenAPI client)
┌──────────────────────────────────────▼──────────────────────────────────────────────┐
│                         Backend (FastAPI, Python 3.12, Pydantic v2)                 │
│  api/v1 → services/planner (P0–P8) → services/llm (Pydantic AI agents, prompts)     │
│                                    → services/solver (OR-Tools day scheduler)       │
│                                    → services/places (provider + cache)             │
│                                    → services/critics (rules + repair)              │
│  Background jobs: in-process task runner + jobs table (MVP)                         │
└──────────────────────────────────────┬──────────────────────────────────────────────┘
                                       │ SQLAlchemy 2 + Alembic
                              ┌────────▼────────┐
                              │  PostgreSQL 16  │   (JSONB for plans and inputs)
                              └─────────────────┘
```

- **Background jobs [MVP]:** generation runs as an asyncio background task. Job state lives in Postgres (`generation_jobs`) so the client can reconnect. **No Celery, Redis, or Kafka in MVP.** Add a real queue (e.g. arq or Celery + Redis) only when you need multiple workers or retries across restarts. See D-006.
- **AI stack (D-010):** Pydantic AI for all LLM calls (typed outputs, retries, test models); plain async Python orchestrates P0–P8; OR-Tools for scheduling; OpenTelemetry tracing (Logfire or Langfuse, decided in Phase 0). **Not used in MVP:** LangGraph, CrewAI, the Claude Agent SDK, Pi (reasons in RND-REPORT §5). The upgrade path for durable workflows is Pydantic AI + DBOS.
- **Type sharing:** Pydantic → OpenAPI → `openapi-typescript` generates `frontend/src/lib/api/types.ts`.
- **Local dev:** `docker compose up` runs Postgres plus the backend; the frontend runs with `pnpm dev`.
- **Deploy [MVP], ASSUMPTION:** frontend on Vercel; backend as a Docker container on Render, Railway, Fly.io or AWS; managed Postgres (Neon or Supabase). Choose in Phase 0.

### 12.1 Repository layout
```
/CLAUDE.md
/docs/                PRD.md, BUILD_PLAN.md, DECISIONS.md, research/, design/ (exports from Claude Design)
/backend/
  app/
    api/v1/           trips.py, jobs.py, plans.py, destinations.py, exports.py, health.py
    core/             config.py, logging.py, security.py, rate_limit.py
    db/               models.py, session.py
    schemas/          trip_input.py, trip_brief.py, plan.py, edits.py, jobs.py
    services/
      planner/        pipeline.py, p0_destination.py, p1_strategy.py, p2_retrieve.py,
                      p3_score.py, p5_compose.py, p7_repair.py, edits/ (interpret.py, ops.py, apply.py)
      solver/         day_scheduler.py, matrix.py, relaxation.py      (pure Python, no I/O)
      llm/            agents.py (Pydantic AI agents), cost.py, prompts_loader.py, tracing.py
      routing/        base.py, google_routes.py | osrm.py, haversine.py, fake.py
      places/         base.py, google.py, fake.py, cache.py
      weather/        base.py, <provider>.py, fake.py
      critics/        rules.py, consistency.py
      enrichment/     poi_tags.py
    prompts/          p1_strategy.v1.md, p3_score.v1.md, p5_compose.v1.md, edit_interpret.v1.md, ...
  alembic/
  tests/              unit/, integration/, fixtures/llm/, evals/
/frontend/
  src/app/            (routes) /, /plan/new, /trip/[id], /trip/[id]/share
  src/components/     questionnaire/, dashboard/, map/, charts/, ui/
  src/lib/            api/ (generated types + client), store/, utils/
  e2e/                Playwright tests
/docker-compose.yml
/.github/workflows/ci.yml
```

---

## 13. Data model (PostgreSQL)

| Table | Key columns | Notes |
|---|---|---|
| `users` [v1] | id, email, created_at | MVP is anonymous-first |
| `trips` | id (uuid), owner_user_id?, anon_token_hash, share_token, status, created_at | `anon_token` is returned once and stored client-side |
| `trip_inputs` | id, trip_id, version, raw_answers JSONB, trip_brief JSONB, created_at | Versioned answers |
| `plans` | id, trip_id, version, parent_version, status (proposed/current/archived), plan JSONB, created_by (ai/user), prompt_versions JSONB, created_at | Exactly one `current` plan per trip (partial unique index) |
| `plan_edits` | id, trip_id, scope_path, kind (manual/ai/quick_action), instruction, ops JSONB, from_version, to_version, outcome, latency_ms | Edit analytics and edit evals |
| `generation_jobs` | id, trip_id, kind (generate/edit/suggest), status, current_step, pct, error, started_at, finished_at | Drives SSE |
| `llm_calls` | id, job_id, step, model, prompt_version, input_tokens, output_tokens, cost_usd_est, latency_ms, success, error | Observability and cost |
| `places_cache` | place_id, provider, query_key, data JSONB, fetched_at, expires_at | place_id kept; other data expires per the provider's caching terms (**VERIFY**) |
| `poi_enrichment` | place_id, tags JSONB (altitude_m, permit_needed, stroller_ok, best_season, road_notes…), source (founder/tester/llm_draft), approved_by, updated_at | **Our own data, our moat.** LLM drafts need human approval |
| `routing_cache` | origin_key, dest_key, mode, duration_s, distance_m, provider, expires_at | Solver input; respect terms |
| `feedback` | id, trip_id, plan_version, rating, comment | |

---

## 14. API (v1)

All routes are under `/api/v1`. JSON only. Errors use RFC 9457 problem+json.

| Method | Path | Purpose |
|---|---|---|
| POST | `/trips` | Create a trip from questionnaire answers → `{trip_id, anon_token}` |
| GET | `/trips/{id}` | Trip status, latest answers and TripBrief (token required) |
| PUT | `/trips/{id}/inputs` | Update answers (new input version) |
| GET | `/places/autocomplete?q=&kind=&session=` | Destination / starting-city suggestions via the places provider (keeps provider keys server-side); returns suggestions and the attribution to show |
| POST | `/places/resolve` | `{place_id, name, session}` → the picked place as a `PlaceRef` (country, region, our tags); ends the autocomplete session (D-027) |
| GET | `/trips/{id}/destinations/suggestions` | Latest round of suggestions and rounds left today |
| POST | `/trips/{id}/destinations/suggest` | Next round of 3 destination options for a "suggest for me" trip (D-034) |
| POST | `/trips/{id}/destinations/choose` | `{place_id}` of a suggestion → saved as the destination (new answers version) |
| POST | `/trips/{id}/generate` | Start generation → `{job_id}` |
| GET | `/jobs/{job_id}` | Job status (polling fallback) |
| GET | `/jobs/{job_id}/events` | SSE progress stream |
| GET | `/trips/{id}/plan?version=` | Current (or a specific) plan |
| GET | `/trips/{id}/versions` | Version list with summaries |
| GET | `/trips/{id}/versions/{a}/diff/{b}` | Structured diff |
| PATCH | `/trips/{id}/plan` | Manual edits batch (JSON Patch subset) → new version |
| POST | `/trips/{id}/plan/edits` | AI edit `{scope_path, instruction? , quick_action?}` → `{job_id}` → proposed version |
| POST | `/trips/{id}/plan/versions/{v}/accept` | Accept a proposed version |
| POST | `/trips/{id}/plan/revert` | `{version}` → new current version |
| GET | `/trips/{id}/export.pdf` | PDF report |
| GET | `/share/{share_token}` | Read-only plan |
| POST | `/trips/{id}/feedback` | Rating and comment |
| GET | `/health`, `/ready` | Liveness and readiness |

**Auth (MVP):** `X-Trip-Token: <anon_token>` header for write access to a trip. **[v1]** Email magic-link accounts; existing anonymous trips are claimed on sign-up.

---

## 14A. Non-functional requirements

| Area | Requirement |
|---|---|
| **Performance** | Generation p95 ≤ 90 s; edit p95 ≤ 30 s; dashboard LCP ≤ 2.5 s on 4G; first progress event ≤ 2 s after start |
| **Reliability** | LLM calls: timeout plus retry with backoff (max 2), then a clean failure message. A job survives a client disconnect (the client reconnects to SSE). |
| **Cost control** | Log tokens and estimated cost per call. Per-trip limits (MVP default: 1 generation + 20 AI edits per trip per day). Global daily spend alarm. Places field masks and caching. |
| **Security** | Secrets only in env vars (never in code or logs). Rate limiting per IP and per trip token. Input size limits. CORS allow-list. User free text and third-party content treated as untrusted data in prompts. Output always schema-validated before storage or rendering. No HTML rendering of LLM output without sanitising. |
| **Privacy** | Collect the minimum. Allergy, health and accessibility answers are stored only inside the trip and deleted with it. "Delete my trip" endpoint [v1]. No PII in logs. Privacy policy before public launch. |
| **Observability** | Structured JSON logs with `request_id` and `job_id`; `llm_calls` table; Sentry; basic dashboard (generations/day, failure rate, p95 latency, cost/day). |
| **Accessibility** | WCAG 2.2 AA; full keyboard support in the questionnaire and timeline; alt text; colour is never the only signal. |
| **Testing** | See §15. CI must pass before merge. |

---

## 15. Quality: tests & evals

| Layer | Tooling | What |
|---|---|---|
| Unit (backend) | pytest | Validators, budget math, TripBrief derivation, merge-with-locks, diff, schema round-trips |
| LLM steps | pytest + **recorded fixtures** | Each pipeline step runs against saved LLM responses (no live calls in CI) |
| Integration | pytest + test Postgres (docker) | API routes, job lifecycle, version accept/revert |
| Frontend unit | Vitest + Testing Library | Questionnaire branching logic, budget charts' data transforms |
| E2E | Playwright | Questionnaire → generation (fake LLM) → dashboard → AI edit → accept → revert → export |
| Solver | pytest (pure, no I/O) | Feasibility on synthetic days; opening-hours edge cases; locked items; relaxation order; performance (< 1 s/day) |
| **Evals** (manual trigger, live LLM) | `backend/tests/evals/` (Pydantic Evals or plain pytest) | 20 golden TripBriefs, India-heavy (Spiti road trip, Ladakh with acclimatisation, Goa with kids, Kerala with seniors, Rishikesh solo, Coorg couple, North-East offbeat…). **Continuous metrics** (RND-REPORT §7): feasibility %, temporal meal score, spatial efficiency vs nearest-neighbour baseline, preference fit (mean score, must-do coverage, zero must-avoids), pace fit, text-structure consistency, cost per plan, latency. Plus an LLM-judge rubric and **human ratings** from testers. Separate **edit eval set** (30 instructions → expected `EditOp[]`). Run before any prompt or model change; store results to compare versions. |

**Definition of Done (per feature):** tests written and passing · type checks and lint clean · no new hardcoded secrets or model IDs · `DECISIONS.md` updated if a decision was made · relevant docs updated · manually verified in the browser for UI work.

---

## 16. Release plan & milestones

| Phase | Output | Exit criteria |
|---|---|---|
| **0. Research** | Competitor teardown, API/provider choices, pricing and terms check, cost estimate | Decisions recorded in `DECISIONS.md`; all VERIFY items resolved |
| **1. Design** | Design system + key screens (landing, questionnaire, generating, dashboard, edit drawer, mobile) | Screens approved; tokens exported to `docs/design/` |
| **2. Foundations** | Repo, Docker, DB schema, CI, health endpoint, generated types | `docker compose up` works; CI green |
| **3. Questionnaire** | Adaptive questionnaire, review screen, trip creation | E2E: answers saved, branching correct |
| **4a. Solver core** | Day scheduler (OR-Tools) + critics, pure Python, fixture candidates; no LLM yet | 100% feasibility on 30 synthetic days; < 1 s/day |
| **4b. LLM steps + pipeline** | P0–P8 with Pydantic AI, Places retrieval, AG-UI-shaped SSE, evals v1 | Continuous eval metrics meet targets on the golden set; p95 ≤ 90 s |
| **5. Dashboard** | All MVP modules | E2E passes; Lighthouse a11y ≥ 90 |
| **6. Editing** | Manual edits, EditOp interpretation, partial re-solve, diff, accept, revert; **2-day LangGraph spike** on the edit assistant (compare, then decide) | ≥ 90% correct `EditOp[]` on the edit eval set; spike result recorded in DECISIONS.md |
| **7. Hardening & launch** | Rate limits, cost alarms, PDF/share, Sentry, deploy, privacy page | Soft launch to 20–50 testers |
| **v1** | Accounts, .ics export, what-if budget slider, routing API for travel times, multi-destination trips | — |
| **v2** | Hotel price/booking partner, flights, collaboration, offline mobile view, affiliate revenue | — |

---

## 17. Risks & mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Hallucinated places/hotels | Trust destroyed | Retrieve-then-choose design (P2/P3): LLMs only pick retrieved place_ids; hard critic rule |
| Solver finds no feasible plan (too many constraints) | Empty or broken days | Constraint relaxation order (drop lowest-priority soft constraints first), shown to the user as "we relaxed X because…" |
| Composer text contradicts the schedule | Confusing plan | Text-vs-structure critic; composer gets the skeleton read-only |
| Poor travel-time data in mountains | Infeasible days in reality | Routing matrix + terrain factors + buffer time; tester feedback loop into POI enrichment |
| Unrealistic prices | Bad decisions by users | Ranges only, labelled "estimate"; assumptions listed; v2 live prices |
| Slow generation | Drop-off | Two-stage pipeline, streaming progress, fast model for small steps, Places cache |
| LLM and Places costs | Burn money | Per-trip limits, field masks, caching, cost tracking from day 1 |
| Long questionnaire causes drop-off | Low completion | Quick mode, adaptive branching, skip/surprise-me, progress bar |
| Provider terms (caching, map display) | Legal exposure | Resolve all VERIFY items in Phase 0 before building P2 |
| Scope creep (bookings, social, flights) | Never ship | Strict MVP list (§3); everything else goes to v1/v2 |

---

## 18. Open questions (answer before or during Phase 0)
1. Launch market and currency: India/INR first? (ASSUMPTION above)
2. Monetisation: free with limits, freemium (paid deep mode and exports), or affiliate commissions? This affects v2 partner choice.
3. Product name and brand personality (feeds Claude Design).
4. Do you want accounts at MVP, or is anonymous-first acceptable?
5. Single-destination only at MVP, or multi-city (e.g. "Delhi → Manali → Kasol")? **Recommendation:** a single region with up to 2 stay bases at MVP (the solver handles base changes as day-level constraints); full multi-city in v1.
6. Do you accept the launch wedge "offbeat & mountain India + classic family trips" (D-014)? It decides the eval set, POI enrichment work and marketing.
7. Who can review mountain-safety rules (acclimatisation, road and pass seasons)? A trek leader or local operator as an advisor would de-risk §6.3.
