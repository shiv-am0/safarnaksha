# R&D Report: How to build Safarnaksha better

| Field | Value |
|---|---|
| Date | 2026-12-11 |
| Scope | Competitors, academic research on LLM travel planning, agent frameworks (LangGraph, Pi, Pydantic AI, Claude Agent SDK, others), supporting tech (solvers, streaming UI, data terms) |
| Method | Web research on primary sources where available (papers, official docs and blogs, vendor pages). Secondary sources are marked as such. |
| Labels | **FACT** = verified from a source (dated) · **INFERENCE** = my conclusion from the facts · **OPINION** = judgement call · **ESTIMATE** = number not measured |

---

## 1. Executive summary

1. **The core architecture should change.** The research is consistent: LLMs alone are bad at multi-constraint itinerary planning, and "LLM + solver/verifier" designs are dramatically better. Safarnaksha should use an **LLM-Modulo / neuro-symbolic pipeline**. The LLM understands preferences, picks and scores candidates and writes the narrative. A deterministic **optimizer (Google OR-Tools)** decides order, timing and routing. Critics validate the result. *(This replaces "LLM writes the full schedule, validator checks it" in PRD v0.1.)*
2. **Framework: Pydantic AI + plain Python orchestration for MVP.** Not LangGraph, not Pi, not the Claude Agent SDK. The workflow is mostly a fixed pipeline, not an open-ended agent; Pydantic AI fits our FastAPI/Pydantic stack, and it supports durable execution and the AG-UI streaming protocol when we need them. LangGraph is a strong second choice; you can learn it through a planned spike on the edit agent (§5.6).
3. **Edits become constraint changes, not rewrites.** "Make day 3 relaxed" becomes `{day: 3, pace: relaxed}`, the solver re-plans, and the LLM rewrites the text. This is more reliable and cheaper than regenerating JSON.
4. **Positioning:** Google (Canvas in AI Mode), Mindtrip, Layla and MakeMyTrip's Myra all compete on *conversation + booking*. Our gap is **constraint-correct, explainable plans for complex groups and hard terrain** (families with kids or seniors, treks, road trips, offbeat Himalayan travel), where generic planners fail. **Recommended launch wedge: offbeat mountain and road trips in India.**

---

## 2. Competitor landscape (Dec 2026)

| Product | What it does well | Weakness or gap for us | Source |
|---|---|---|---|
| **Google AI Mode: Canvas** | Side-panel itinerary combining flights, hotels, Maps photos and reviews, refined by follow-ups | Conversation-first; generic preference capture; US-first rollout | FACT: Google blog, Nov 2025 / Jan 2026 |
| **Gemini trip planning** | Handles locations, travel times, existing plans and personal context | Same as above; tied to the Google account | FACT: Google blog, Aug 2026 |
| **Mindtrip** | Connected workspace, 40k+ guides, map + itinerary, booking, pacing and proximity awareness | Reviewer found it weak at combining constraints (transit *and* price) | FACT: mindtrip.ai (Dec 2026); Jotform review (secondary) |
| **Layla** | Conversational, live pricing, end-to-end bookable plans | Conversation-driven; reviewers note limited maps | Secondary reviews 2026 |
| **Wanderlog** | Best manual + collaborative planner, maps, route optimisation (Pro) | AI is an add-on; the user does the thinking | Secondary reviews 2026 |
| **MakeMyTrip Myra** | India incumbent; multilingual (English and Hindi, more coming), voice; specialised agents for flights, stays, visas, forex; OpenAI and Google partnerships | Booking-funnel oriented; plan depth unknown | FACT: BusinessWire Aug 2025; MMT press Feb 2026 |

**Market signal (secondary):** a Booking.com survey (reported by fast.io) found 89% of travellers want AI help with planning but only 12% trust AI to decide on its own. INFERENCE: keep the user in control (review screen, accept/discard edits, locks, "why" explanations). PRD v0.1 already does this; keep it central.

**INFERENCE (positioning):** Competing head-on with Google or MakeMyTrip on breadth or booking is a losing game for a solo founder. Compete on **depth and correctness for hard trips**:
- Mountains and treks (altitude acclimatisation days, permits, weather windows, road closures, fitness)
- Families or groups with mixed needs (kids' nap times, seniors' walking limits)
- Road trips (max driving hours, fuel and food stops, night-driving avoidance)

These are exactly where constraint-solving beats chat, and they are under-served by booking-led incumbents. **OPINION:** launch with "Himalayan & offbeat India" as the wedge, and expand later.

---

## 3. What the research says about LLM trip planning

| Finding | Evidence | Implication for Safarnaksha |
|---|---|---|
| Pure LLM agents fail at multi-constraint travel planning | TravelPlanner benchmark: GPT-4-Turbo + ReAct reached **0.6%** final pass rate (Xie et al., 2024) | Don't let the LLM own the schedule |
| LLM + formal solver nearly solves that benchmark | Neuro-symbolic SMT approach: **97%** pass rate on TravelPlanner (Hao et al., cited in ChinaTravel) | Use a solver for the hard constraints |
| On realistic human queries, neuro-symbolic is still far better than pure neural | ChinaTravel: 37.0% constraint satisfaction on human queries, **10×** over pure neural models (v5, Apr 2026) | Real users' requests are messier; keep critics and repair loops |
| LLM-Modulo (LLM generates, external critics verify, iterate) beats prompting tricks | LLM-Modulo with GPT-3.5 beat the GPT-4-Turbo baseline; CoT and Reflexion stayed ≈0% (Gundawar et al., 2024) | Deterministic critics + repair loop = right pattern |
| Spatial optimisation + LLM gives coherent, personalised city itineraries | ITINERA (EMNLP 2024): request decomposition → preference-aware POI retrieval → cluster-aware spatial optimisation → LLM generation | Cluster POIs by area per day before ordering |
| Preferences (implicit too) can be combined with a solver | Personal Travel Solver (ACL 2025): LLMs + SCIP solver + preference modules | Preference scores feed the solver's objective |
| Binary pass/fail evals are too coarse | TripCraft (ACL 2025) adds continuous metrics: temporal meal score, temporal attraction score, spatial score, ordering, persona fit | Adopt continuous eval metrics |
| Multi-agent hierarchies give modest gains | Hierarchical multi-agent planner: ~10% better budget adherence on TravelPlanner (Nimasha et al.) | Multi-agent is not where the big win is; skip it for MVP |

**INFERENCE, the design rule:** *LLMs for language and judgement; solvers for arithmetic, time and space; critics for everything that can be checked.*

---

## 4. Recommended planning architecture: "LLM proposes, solver disposes"

```
TripBrief ──► [P1] Strategy (LLM)
              day themes, stay bases/areas per day, candidate search queries,
              soft weights (e.g. nature 0.8, nightlife 0.1)
                    │
                    ▼
              [P2] Retrieve (no LLM): Places search per query → 60–150 candidates
                   with place_id, lat/lng, hours, rating, price level, type
                    │
                    ▼
              [P3] Score (fast LLM, batched): preference score 0–1 per candidate,
                   est. visit duration, intensity, cost band, match_reasons[]
                    │
                    ▼
              [P4] Schedule (OR-Tools, deterministic):
                   per day: orienteering problem with time windows
                   maximise Σ preference score
                   s.t. opening hours, day start/end, meal slots, max travel time,
                        pace (max stops), locked items fixed, budget cap
                   travel times from a routing matrix (fallback: haversine × speed factor)
                    │
                    ▼
              [P5] Compose (main LLM): titles, descriptions, why-this-fits,
                   tips, food guide, checklists, risks. Must NOT change times, order or places.
                    │
                    ▼
              [P6] Critics (no LLM): budget, overlaps, hours, diet, pace, grounding, locks,
                   + text-vs-structure consistency check
                    │ fail → [P7] Repair: relax/adjust constraints and re-solve,
                    │        or swap candidates (max 2 loops)
                    ▼
              Persist version + stream to UI
```

**Why this is better (INFERENCE):**
- **Correctness:** timing, order and travel feasibility are guaranteed by construction, not hoped for.
- **Cheaper and faster:** the expensive model writes prose for a fixed skeleton instead of reasoning through scheduling. Scoring uses the fast model.
- **Edits are natural:** most edits are constraint tweaks followed by a re-solve of only the affected days.
- **Testable:** the solver is pure Python, unit-testable without any LLM.

**OR-Tools fit:** OR-Tools solves vehicle routing with time windows (FACT: Google OR-Tools docs). A tourist day is a single-vehicle routing problem with optional visits (orienteering) and time windows. Optional visits are modelled with OR-Tools' "dropped visits with penalty" (penalty = preference score). ESTIMATE: 8–25 candidates per day solve in well under a second.

---

## 5. Agent framework evaluation

### 5.1 Is this an "agent" problem at all?
Generation is a **known, fixed sequence** (P1–P7). An autonomous tool-calling loop adds latency, cost and unpredictability without benefit. Only the **edit assistant** is agent-like (interpret the instruction → choose operations → maybe ask a clarifying question → apply). **OPINION:** you need a good *LLM layer* plus a workflow, not a heavy agent framework.

### 5.2 Comparison

| Option | What it is (FACT) | Fit for Safarnaksha (OPINION) |
|---|---|---|
| **Pydantic AI** | Python, MIT. Typed agents and structured outputs; durable execution on Temporal, DBOS, Prefect or Restate; supports the AG-UI protocol; Pydantic Evals | **Best fit.** Same mental model as FastAPI/Pydantic; typed outputs; model-agnostic (fallback provider possible); test models for no-network tests; growth path to durability and AG-UI without a rewrite |
| **LangGraph** | Graph-based agent runtime; 1.0 (Oct 2025) with durable state, streaming and human-in-the-loop as first-class, no breaking changes until 2.0. Temporal notes checkpoints alone are not full durable execution (a run lives in one process) | **Strong second.** Great when control flow branches and loops with interrupts. More concepts to learn; overkill for a linear pipeline. High job-market signal. Good candidate for the edit agent if it grows |
| **Pi** (pi.dev) | Minimal TypeScript agent harness / coding agent by Mario Zechner (now at Earendil), MIT; four core tools (read, write, edit, bash); the engine under OpenClaw; packages pi-ai, pi-agent-core | **Not a fit for the product.** It's a TypeScript *coding-agent harness* designed around shell and file tools; our backend is Python and our "agent" doesn't need a shell. Interesting as a dev tool, but you already have Claude Code |
| **Claude Agent SDK** | Anthropic's framework built on the same harness as Claude Code; file, shell, MCP, hooks, subagents | **Not a fit for the product backend:** optimised for coding and file-oriented agents, and locked to Claude. Great for *internal tools* later (e.g. an ops agent) |
| **OpenAI Agents SDK / Google ADK** | Vendor-oriented agent SDKs | No advantage here; vendor tilt |
| **CrewAI / role-based multi-agent** | "Crew of agents" abstraction | Research shows small gains from multi-agent for this task (§3); adds cost and latency |
| **Raw Anthropic SDK** | Direct API | Viable and simplest. You'd hand-roll retries, validation retries, test doubles and tracing that Pydantic AI already gives |

### 5.3 Decision
- **MVP:** Pydantic AI for every LLM call (typed outputs) + plain async Python orchestration for P1–P7 + OR-Tools solver. Keep the `generation_jobs` table + SSE (D-006).
- **Upgrade path 1 (durability):** when you run several instances or need guaranteed resume, add Pydantic AI's DBOS integration. DBOS is a lightweight durable-execution library natively integrated with Pydantic AI, so the workflow survives restarts without new infrastructure. (VERIFY DBOS's production database requirements at that time.)
- **Upgrade path 2 (agentic edit assistant):** if edit conversations become multi-turn with branching tool use and approvals, run a time-boxed **LangGraph spike** (§5.6) and adopt it only if it's clearly simpler.

### 5.4 Streaming to the UI
**AG-UI** is an open, event-based protocol for streaming agent activity (text, tool calls, state snapshots, and state deltas as JSON Patch) to frontends; Pydantic AI, LangGraph and the Claude Agent SDK all have integrations (FACT: AG-UI/Sanity/Pydantic docs).
**Decision (OPINION):** don't adopt CopilotKit in MVP. Instead, shape our SSE events like AG-UI: `STEP_STARTED`, `STEP_FINISHED`, `STATE_SNAPSHOT`, `STATE_DELTA` (JSON Patch). The dashboard can then render the plan *progressively* (days fill in as they're composed), and we can switch to real AG-UI later with little change.

### 5.5 Observability
Pydantic AI pairs natively with Logfire (OpenTelemetry). Langfuse is an open-source alternative that traces many frameworks. **Decision:** OpenTelemetry tracing from day 1 + our `llm_calls` table; choose Logfire or Langfuse in Phase 0 by free tier and data-residency needs (VERIFY).

### 5.6 Learning plan (for your career goals)
- Build the MVP on Pydantic AI (clean, typed, production-style).
- In Phase 6, do a **2-day LangGraph spike**: re-implement only the edit assistant as a LangGraph graph with an `interrupt()` for accept/discard. Compare lines of code, test effort, latency and failure handling. Record the result in DECISIONS.md. This gives you real, defensible experience with both frameworks, and you'll be able to explain in interviews when *not* to use LangGraph.

---

## 6. Data, terms and freshness

| Topic | Finding | Action |
|---|---|---|
| Google Places caching | The terms allow caching Google ID values (place_id) where the documentation permits; other content has limited or temporary caching rules (FACT: Maps Service Specific Terms) | Store `place_id` permanently; treat other fields as short-TTL cache per the docs; **don't** build a permanent POI database from Google content |
| Own POI knowledge (moat) | ITINERA keeps a user-owned POI database enriched by LLMs | Build **your own enrichment layer** keyed by place_id: tags like "altitude 3,000 m", "permit needed", "stroller-friendly", "sunset spot", curated by you and testers. This is defensible data competitors don't have |
| Travel times | Haversine estimates are poor in mountains (switchbacks) | Use a routing matrix (Google Routes API or self-hosted OSRM on OpenStreetMap) for solver inputs; keep the haversine fallback. VERIFY pricing in Phase 0 |
| Fresh info (closures, events, advisories) | The Claude API web search tool costs $10 per 1,000 searches plus tokens and returns cited results | [v1] "Freshness check" step: 1–3 targeted searches per trip (road/pass status, festivals, closures), shown as cited risk notes |
| Hotels/flights | Amadeus self-service closed July 2026; Booking.com Demand API needs a managed affiliate contract (from the earlier research) | Unchanged: no booking in MVP |
| Cost control | Prompt caching cuts repeated-context cost (cache reads are billed at a fraction of base input) | Cache the static system prompts and schema; put TripBrief after the cached prefix |

---

## 7. Evaluation upgrades
Replace "pass/fail + LLM judge" with **continuous metrics** inspired by TripCraft:
- **Feasibility:** % of days with zero hard-constraint violations (must be 100% after the solver)
- **Temporal meal score:** meals placed within sensible windows for the diet and culture
- **Spatial score:** total travel time / zig-zag index per day (lower is better) vs a nearest-neighbour baseline
- **Preference fit:** mean preference score of scheduled items; coverage of must-dos; zero must-avoids
- **Pace fit:** |planned intensity − requested pace|
- **Narrative consistency:** the text mentions no place or time absent from the structure (automated check)
- **Human rating:** 1–5 from testers on 20 golden briefs (India-heavy: Spiti, Coorg, Goa with kids, Ladakh road trip, Rishikesh solo, Kerala with seniors…)

---

## 8. Changes applied to the plan
| Doc | Change |
|---|---|
| PRD v0.2 | §1 positioning + wedge; §6 replaced with the P1–P7 solver pipeline; §7 plan fields for scores/solver; §9 edits as constraint operations; §11 routing matrix, web search, POI enrichment; §12 stack (Pydantic AI, OR-Tools); §15 continuous evals; §16 phases (solver spike); §17 new risks |
| DECISIONS | D-002 superseded by D-009 (LLM-Modulo + solver); new D-010…D-014 |
| CLAUDE.md | Stack and architecture rules updated (solver owns time/order; Pydantic AI layer) |
| BUILD_PLAN | Phase 4 split into 4a (solver) and 4b (LLM steps); LangGraph spike in Phase 6; research prompts updated |

---

## Sources (accessed 2026-12-11)
- Xie et al., *TravelPlanner* (2024): https://arxiv.org/abs/2402.01622
- Shao et al., *ChinaTravel* (v5, Apr 2026): https://arxiv.org/abs/2412.13682
- Gundawar et al., *Robust Planning with LLM-Modulo Framework: Travel Planning* (2024): https://arxiv.org/abs/2405.20625
- Tang et al., *ITINERA* (EMNLP Industry 2024): https://arxiv.org/abs/2402.07204
- Chaudhuri et al., *TripCraft* (ACL 2025): https://arxiv.org/abs/2502.20508
- Shao et al., *Personal Travel Solver* (ACL 2025): https://aclanthology.org/2025.acl-long.1339
- MIT LIDS, LLM + SMT travel agent: https://lidspreview.mit.edu/news/inroads-to-personalized-ai-trip-planning
- Nimasha et al., *LLM-based Personalized Travel Planner*: https://arxiv.org/abs/2611.25531
- Google OR-Tools VRPTW: https://developers.google.com/optimization/routing/vrptw
- LangChain/LangGraph 1.0: https://blog.langchain.com/langchain-langgraph-1dot0
- Temporal LangGraph plugin (Jul 2026): https://temporal.io/blog/temporal-langgraph-plugin-durable-execution
- Pydantic AI durable execution: https://pydantic.dev/docs/ai/durable-execution/
- Pydantic AI AG-UI: https://pydantic.dev/docs/ai/integrations/ui/ag-ui
- AG-UI protocol: https://docs.ag-ui.com/ · https://www.sanity.io/glossary/ag-ui-agent-user-interaction-protocol
- Pi: https://pi.dev/ · https://lucumr.pocoo.org/2026/1/31/pi/ · https://flaviocopes.com/pi/
- Claude Agent SDK overview (Langfuse comparison): https://langfuse.com/blog/2025-03-19-ai-agent-comparison
- Google AI Mode Canvas travel: https://blog.google/products/search/agentic-plans-booking-travel-canvas-ai-mode/
- Gemini trip planning (Aug 2026): https://blog.google/products-and-platforms/products/gemini/how-gemini-plans-trips/
- Mindtrip: https://mindtrip.ai/what-mindtrip-does
- MakeMyTrip Myra: https://www.businesswire.com/news/home/20250806170695/en · https://www.nasdaq.com/press-release/makemytrip-deepens-ai-first-strategy-openai-collaboration-2026-02-18
- Jotform AI trip planner review (secondary): https://www.jotform.com/ai/best-ai-trip-planner/
- fast.io summary of the Booking.com survey (secondary): https://fast.io/resources/best-ai-for-travel-planning-2026.md
- Google Maps Platform Service Specific Terms: https://cloud.google.com/maps-platform/terms/maps-service-terms
- Claude pricing (web search, prompt caching): https://docs.claude.com/en/docs/about-claude/pricing
