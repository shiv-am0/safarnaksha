# BUILD_PLAN: Building Safarnaksha end-to-end with Claude

This is the "how" companion to `PRD.md` (the "what"). It maps each phase to the Claude tool that fits it best and gives you **paste-ready prompts**.

> Principle: use each Claude feature where it clearly pays off, not just because it exists. Every phase ends with an **exit checklist**; don't start the next phase until it's ticked.

---

## 1. Reality check before you start (verified 2026-12-11; re-check, these change)

| Fact | Why it matters |
|---|---|
| Claude Pro includes Claude Code, Research, Projects, memory, Claude in Chrome and Claude Design. | You can do research, design and coding on one subscription. |
| **Pro does NOT include Claude API usage.** API calls are billed separately in the Anthropic Console. | Your *running product* needs its own API key and budget. Start with a small prepaid amount and a spend limit. |
| Chat and Claude Code share your Pro usage limits. Claude Design has its **own** allowance, metered separately. | Big Claude Code sessions can use up your chat usage. Plan heavy coding sessions and keep design iterations focused. |
| Amadeus self-service APIs closed in July 2026; Booking.com's Demand API needs a managed affiliate contract. | No live booking in MVP (DECISIONS D-004). |

---

## 2. Which Claude tool for which job

| Tool | Use it for | Don't use it for |
|---|---|---|
| **Claude Project** ("Safarnaksha HQ") | Your product brain: holds PRD, decisions, research reports, prompt drafts. All PM discussion, prompt iteration and "should we…?" questions happen here. | Writing app code |
| **Research** (in a chat inside the Project) | Multi-source, cited research: competitors, APIs, pricing and terms, costs | Quick single facts (normal web search is enough) |
| **Claude Design** | Design system + high-fidelity screens + clickable prototype; hands designs to Claude Code | Final production code |
| **Claude Docs** (optional) | Keeping PRD/specs as shareable docs that testers or a co-founder can comment on | The repo copy (the repo stays the source of truth for Claude Code) |
| **Whiteboard** (optional) | Architecture diagram, user-flow map, retro board | — |
| **Claude Code** | All implementation, tests, refactors, debugging, migrations, CI, deploy scripts | Product decisions without you |
| **Claude in Chrome** | Exploratory QA of your deployed app, walking through competitor products, filling in provider sign-up forms *with you watching* | Automated tests (use Playwright for those) |
| **Memory** | Remembers your preferences across chats | Storing project specs (keep those in the Project and repo) |

---

## 3. Phase 0: Research & decisions (≈2–3 days)

### 3.1 Set up the Project
1. Create a Claude Project called **Safarnaksha HQ**.
2. Upload `PRD.md`, `DECISIONS.md` and this `BUILD_PLAN.md` to its knowledge.
3. Paste these **Project instructions**:

```
You are my AI product manager and technical advisor for Safarnaksha, a deep AI travel planner.
The project knowledge contains the PRD, decision log and build plan: treat them as the current truth.
- Challenge my assumptions; point out scope creep against the MVP list in PRD §3.
- Separate verified facts (with source and date), estimates, and opinions.
- When we make a decision, end your reply with a ready-to-paste DECISIONS.md entry
  (Context → Decision → Consequences → Revisit when).
- I'm a beginner founder: explain trade-offs simply, with concrete examples.
```

### 3.2 Research runs (one chat per prompt, Research turned on)

**R1: Competitor teardown**: *done* in `docs/research/RND-REPORT.md` §2. Re-run only for a deeper India-specific scan:
```
Research AI and offline trip-planning products used by Indian travellers in December 2026 for Himalayan, offbeat
and road trips (e.g. MakeMyTrip Myra, Thrillophilia, Indiahikes, local tour operators' planners, YouTube/Instagram
creator itineraries). For each: how plans are built, how they handle altitude, permits, road status and weather,
pricing, and what users complain about. List 5 underserved needs Safarnaksha can own. Cite sources with dates.
```

**R2: Data providers & terms**
```
For Safarnaksha's MVP (PRD §11), compare providers for: (1) places/POI grounding (Google Places API New,
Foursquare, OSM-based options), (2) map rendering (Google Maps JS, Mapbox, MapLibre + tile providers),
(3) weather forecast + climate normals (Open-Meteo and alternatives), (4) self-serve hotel content/prices
for v2 (e.g. LiteAPI, Hotelbeds, Expedia Rapid), (5) a routing travel-time MATRIX for a solver (Google Routes
API route matrix vs self-hosted OSRM on OpenStreetMap; accuracy on Himalayan roads), (6) LLM tracing (Pydantic Logfire
vs Langfuse: free tiers, self-hosting, data residency).
For each: current pricing and free usage, caching/storage terms, display/attribution requirements,
India coverage quality, self-serve sign-up (yes/no). Use primary sources (official pricing and terms pages)
and give dates. Finish with a recommended combination for MVP and the monthly cost at 1,000 and 10,000 plans/month.
```

**R3: Cost model**
```
Using current official Claude API pricing for the Sonnet and Haiku models, and the provider pricing from my
R2 report, estimate the cost per generated plan and per AI edit for Safarnaksha's pipeline (PRD §6):
assume P1 strategy ≈ 3k in / 2k out (Sonnet), P3 scoring ≈ 12k in / 4k out (Haiku, batched),
P5 compose ≈ 8k in / 6k out (Sonnet), repair ≈ 2k/1k (Haiku) in 30% of runs, edit interpretation ≈ 3k/0.5k (Sonnet),
~15 Places Text Search calls + 1 routing matrix of ~15×15 per day per plan (before caching), static prompt prefix cached. Show the arithmetic in a table,
state every assumption, then suggest 3 ways to cut cost by 50% (prompt caching, smaller model for some steps,
Places cache hit-rate). Label everything as estimates.
```
Save each report into the Project knowledge as `research/R1.md`, `R2.md`, `R3.md`, and copy them into the repo's `docs/research/` too.

### Exit checklist
- [ ] Every **VERIFY** item in the PRD is resolved or explicitly deferred
- [ ] D-003, D-007 and D-014 changed from `proposed` to `accepted` (or replaced)
- [ ] Routing matrix provider and tracing tool chosen (R2), recorded in DECISIONS.md
- [ ] 20 golden TripBriefs written (India-heavy, matching the wedge); these become the eval set in Phase 4b
- [ ] 30–50 POIs hand-tagged in a spreadsheet for one pilot region (e.g. Himachal) to seed `poi_enrichment`
- [ ] PRD §18 open questions answered
- [ ] Anthropic Console account created, spend limit set, API key stored in a password manager
- [ ] Google Cloud (or chosen provider) project with billing alerts set

---

## 4. Phase 1: Design with Claude Design (≈2–4 days)

> **Update 2026-12-15 (D-024):** standalone Claude Design closed on 14 Dec 2026 (design now lives inside Claude as an artifact type). For the MVP, only the design system (D1) is used; screens are built directly from it, so D2/D3 below are skipped.

**Order matters:** design system first, then screens, then a prototype. Keep each request focused (your Design allowance is limited).

**D1: Design system**
```
Create a design system for "Safarnaksha", a premium-but-friendly AI travel planner for Indian travellers
planning domestic and international trips. Personality: calm, curious, trustworthy, a little playful.
Needs: colour tokens (light + dark), a categorical palette of 7 colours for "days" on maps and charts
(distinguishable for colour-blind users), typography scale, spacing, radii, shadows, motion durations.
Components: buttons, choice cards with icons (single and multi select), counters, sliders, chips/tags,
progress bar, tabs, timeline block card (time, title, cost range, "why this fits you" chips, verified badge,
lock icon), stat tiles, a budget gauge, toast, drawer, skeleton loaders. WCAG 2.2 AA contrast.
```

**D2: Key screens** (one request per screen group; reference the system)
1. **Landing:** headline, "Quick plan" vs "Deep plan" choice, sample dashboard preview.
2. **Questionnaire:** one-question-per-screen cards: destination autocomplete, traveller counters, mood picker (max 3), budget with currency, activities grid, review screen with inline edit.
3. **Destination suggestions:** 3 cards with match score, season fit, budget fit.
4. **Generating:** animated step checklist driven by progress events, with fun copy.
5. **Dashboard desktop:** sticky header (budget gauge, match score), day tabs + timeline on the left, map on the right; Overview, Budget (donut + per-day bars), Intensity curve, Stays, Food, Checklists, Versions.
6. **Edit with AI drawer:** scope selector, quick-action chips, free-text box, diff view (added/removed/changed blocks), Accept/Discard.
7. **Mobile (375 px):** questionnaire, dashboard tabs, timeline, edit drawer.

Prompt pattern for each:
```
Using the Safarnaksha design system, design the <screen> described in PRD §<N> (attached).
Use realistic sample data: a 5-day Himachal trip for 2 adults + 1 child (age 7), ₹90,000 budget,
moods "calm" + "playful". Show the empty, loading and error states as well.
```

**D3: Prototype & handoff**
- Link the screens into a clickable flow: landing → questionnaire → generating → dashboard → edit.
- Export tokens and screen specs into the repo at `docs/design/` (tokens as JSON/CSS variables, plus screenshots).
- Claude Design is also available inside Claude Code, so in Phase 5 you can ask Claude Code to implement directly from the design. Still keep the exported tokens in the repo so the code has a fixed reference.

### Exit checklist
- [ ] Design system + 7 screen groups approved
- [ ] 5 people (friends) clicked through the prototype; top 3 confusions fixed
- [ ] Tokens and screenshots committed to `docs/design/`

---

## 5. Phases 2–7: Build with Claude Code

### 5.1 One-time setup
1. Install Claude Code and sign in with your Pro account (follow the official docs).
2. Create the repo, copy in `CLAUDE.md` and `docs/`, and commit. (No need for `/init`; `CLAUDE.md` already exists.)
3. Add the project config below. **VERIFY** field names against the current Claude Code docs (hooks, subagents and skills formats do change).

**`.claude/settings.json`: auto-format after edits (hook)**
```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          { "type": "command", "command": "cd backend && uv run ruff format . -q || true" },
          { "type": "command", "command": "cd frontend && pnpm -s prettier --write src --log-level silent || true" }
        ]
      }
    ]
  }
}
```
*What this teaches you:* hooks are commands Claude Code runs automatically at certain moments, so formatting never depends on Claude remembering it.

**`.claude/agents/code-reviewer.md`: review subagent**
```markdown
---
name: code-reviewer
description: Reviews the current diff for bugs, security issues, missing tests and violations of CLAUDE.md architecture rules. Use after finishing a feature, before committing.
tools: Read, Grep, Glob, Bash
---
You are a strict senior reviewer. Run `git diff` and review ONLY the changed code.
Check: correctness, error handling, CLAUDE.md rules 1–12, secrets, input validation, missing or weak tests,
N+1 queries, and unclear names. Output a list ranked by severity: file:line, problem, concrete fix.
Do not edit files.
```

**`.claude/agents/test-writer.md`: test subagent**
```markdown
---
name: test-writer
description: Writes pytest/Vitest/Playwright tests for a given module following CLAUDE.md testing rules. Use when a feature lacks tests.
tools: Read, Grep, Glob, Edit, Write, Bash
---
Write focused tests for the module you are given. Use fakes and recorded LLM fixtures; never make live API calls.
Cover the happy path, edge cases and failure paths. Run the tests and report the real results.
```

**`.claude/skills/new-pipeline-step/SKILL.md`: repeatable recipe**
```markdown
---
name: new-pipeline-step
description: Use when adding or changing a planner pipeline step (P0–P8) in backend/app/services/planner.
---
1. Define input/output Pydantic models in app/schemas/.
2. If the step uses the LLM: add prompt file app/prompts/<step>.v1.md and a Pydantic AI agent in services/llm/agents.py with a typed output_type. LLM steps never output times or ordering; that is the solver's job.
3. Implement the step as an async function with typed I/O; no I/O outside providers.
4. Record a fixture of a real response in tests/fixtures/llm/<step>/ (ask the owner before any live call).
5. Unit test with the fixture + fake providers; add a progress event for SSE.
6. Update PRD §6 if behaviour differs; add a DECISIONS.md entry if a choice was made.
```

**MCP servers (add only what you use):**
- **Playwright MCP:** lets Claude Code open your local app, click through it and take screenshots to check UI work.
- **Postgres MCP (read-only user, local DB only):** lets Claude inspect the schema and data while debugging. Never point it at production.

### 5.2 Working habits that save usage and mistakes
- **One task per session.** Use `/clear` between unrelated tasks; long sessions burn through limits and lose focus.
- **Plan mode first** for anything bigger than a small fix. Read the plan, push back, then approve.
- **One phase = one branch**, small commits, run the `code-reviewer` subagent before each merge.
- **You review every diff.** Ask "explain this file to me like I'm new to it" whenever something is unclear. This is where most of your learning happens.
- **Try first:** for one small piece per phase (marked 🎯 below), write it yourself, then ask Claude Code to review it.

### 5.3 Phase prompts (paste into Claude Code at the start of each phase)

**Phase 2: Foundations**
```
Read CLAUDE.md, docs/PRD.md §12–§14 and docs/DECISIONS.md. Enter plan mode.
Goal: scaffold the monorepo exactly as PRD §12.1: FastAPI app with /api/v1/health and /ready, config via
pydantic-settings, structured JSON logging with request_id, SQLAlchemy async + Alembic with the tables in PRD §13,
docker-compose (postgres + backend), Next.js app with Tailwind + shadcn/ui using tokens from docs/design/,
openapi-typescript generation (pnpm gen:api), GitHub Actions CI running lint, types and tests for both apps.
Fake providers enabled by default in dev. Show me the plan, then implement in small commits, explaining each new concept.
```
🎯 Try first: write the SQLAlchemy model for `trips` yourself.

**Phase 3: Questionnaire**
```
Implement PRD §5. Backend: Pydantic models for raw answers and TripBrief (with derived fields in §5.4), POST /trips,
PUT /trips/{id}/inputs, unit tests for derivation. Frontend: adaptive questionnaire following docs/design screens,
Quick/Deep modes, branching rules from §5.3 as a pure, unit-tested function, autosave, review screen.
Playwright test for a family trip and a solo trek trip (different branches). Plan mode first.
```
🎯 Try first: write the branching-rules function and its tests; then ask for a review.

**Phase 4a: Solver core (no LLM yet)**
```
Read PRD §6 and §7, DECISIONS D-009, and docs/research/RND-REPORT.md §4. Enter plan mode.
Goal: implement services/solver as a pure module. Input: candidates (place_id, lat/lng, opening hours,
preference_score, est_duration, intensity, cost), a travel-time matrix, day constraints (start/end, meal windows,
max stops, max travel minutes, locked items, budget cap). Output: an ordered schedule with times, plus status
(optimal/feasible/relaxed) and the relaxed constraints. Use OR-Tools routing with time windows and optional visits
(drop penalty = preference score). Add a relaxation order for infeasible inputs. Add the critics in services/critics.
Tests: 30 synthetic days (fixtures), opening-hours edge cases, locked items unchanged, < 1 s per day.
Explain OR-Tools concepts to me as you go (index manager, dimensions, time windows, disjunctions).
```
🎯 Try first: model ONE day by hand on paper (5 places, opening hours, travel times), then write the test case for it before Claude implements the solver.

**Phase 4b: LLM steps + full pipeline**
```
Implement P0–P8 from PRD §6 using the new-pipeline-step skill: Pydantic AI agents (strategy, scoring, compose,
repair, destination suggestions) with typed outputs and versioned prompts; Places retrieval + cache; routing
provider (fake + real per DECISIONS); orchestration in planner/pipeline.py; generation_jobs + AG-UI-shaped SSE
(D-013) with progressive STATE_DELTA updates. Then tests/evals: 20 golden India-heavy TripBriefs and the continuous
metrics in PRD §15. Use Pydantic AI test models in unit tests. Do NOT run live evals without asking me.
```
🎯 Try first: write the P3 scoring prompt v1 yourself; then compare it with Claude's version on 10 candidates.
Use the **Project** (not Claude Code) to iterate on prompt wording, comparing eval results between prompt versions.

**Phase 5: Dashboard**
```
Implement the PRD §8 dashboard from docs/design (or directly from the Claude Design files): header, day tabs + timeline,
map with day colours and marker↔card sync, budget charts, intensity curve, stays, food, activities, checklists,
risks, versions list. Skeleton loaders, responsive at 375 px, reduced-motion support. Use Playwright MCP to
screenshot desktop and mobile and compare them against the designs before saying it's done.
```

**Phase 6: Editing**
```
Implement PRD §9 and D-011: manual edits batch (PATCH, JSON Patch subset); EditOp schema (discriminated union);
edit-interpretation agent (instruction → EditOp[] or clarify); apply ops → partial re-solve of affected days →
re-compose → critics → proposed version + structured diff + summary; accept/discard; revert. Quick-action chips map
directly to ops. Property test: locked blocks never change. Edit eval set: 30 instructions → expected ops.
Frontend: Edit with AI drawer + diff view per design. Plan mode first.
```
**Phase 6b: LangGraph spike (max 2 days, separate branch, D-015)**
```
On branch spike/langgraph-edit: re-implement ONLY the edit assistant as a LangGraph graph
(interpret → apply → critics → interrupt for accept/discard → finalize), reusing our solver, critics and Pydantic
schemas. Do not touch main. Produce a comparison table vs the Pydantic AI version: lines of code, test setup effort,
latency, error handling, readability. Recommend keep/switch with reasons, and draft a DECISIONS.md entry.
```

**Phase 7: Hardening & launch**
```
Implement PRD §14A: rate limits, per-trip AI limits, daily spend alarm from llm_calls, Sentry on both apps,
PDF export and share link, privacy page, production Dockerfile, deployment config for <chosen hosts>,
and a launch checklist. Run the code-reviewer subagent over the whole backend and fix high-severity findings.
```
Then use **Claude in Chrome** for exploratory QA of the deployed app (*"Act as a first-time user planning a family trip to Coorg; report anything confusing, slow or broken, with screenshots."*), and invite 20–50 testers.

---

## 6. Rough timeline (ESTIMATE; assumes ~3–4 focused hours/day)

| Week | Phases |
|---|---|
| 1 | Phase 0 Research + Phase 1 Design |
| 2 | Phase 2 Foundations + Phase 3 Questionnaire |
| 3 | Phase 4a Solver core |
| 4–5 | Phase 4b LLM steps + pipeline + evals (the hardest part; don't rush it) |
| 6 | Phase 5 Dashboard |
| 7 | Phase 6 Editing + 6b LangGraph spike |
| 8 | Phase 7 Hardening + soft launch |

---

## 7. What you'll learn per phase (for your AI-engineering portfolio)

| Phase | Skills you can show employers |
|---|---|
| 0 | Product research, API cost modelling |
| 2 | Production FastAPI setup, migrations, CI, typed API contracts |
| 4a | **Neuro-symbolic planning**: combining LLMs with an optimisation solver (OR-Tools), constraint modelling, relaxation; rare and impressive in interviews |
| 4b | **Structured outputs with Pydantic AI, retrieve-then-choose grounding, LLM pipelines, continuous evals, tracing, cost and latency tracking** |
| 5 | Data-heavy interactive UI, maps, charts |
| 6 | LLM-as-translator into typed operations, partial re-planning, versioning, guardrails (locks); **LangGraph vs Pydantic AI trade-offs from a real spike** |
| 7 | Observability, rate limiting, security against prompt injection, deployment |

Write a short blog post or README section per phase: what you built, one problem you hit, and how you measured it. That becomes your portfolio story.
