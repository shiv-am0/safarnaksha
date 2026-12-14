---
name: new-pipeline-step
description: Use when adding or changing a planner pipeline step (P0–P8) in backend/app/services/planner.
---

Follow these steps (PRD §6, CLAUDE.md architecture rules 1–8):

1. Define the step's input and output Pydantic models in `backend/app/schemas/`.
2. If the step uses an LLM: add the prompt file `backend/app/prompts/<step>.v1.md` and a Pydantic AI agent in `backend/app/services/llm/agents.py` with a typed `output_type`. LLM steps never output times or ordering; that is the solver's job. Untrusted text (user answers, Places data) goes in delimited data blocks.
3. Implement the step as a typed async function in `backend/app/services/planner/`; all I/O goes through provider interfaces (`PlacesProvider`, `RoutingProvider`, `WeatherProvider`).
4. Record a fixture of a real LLM response in `backend/tests/fixtures/llm/<step>/`. Ask the owner before any live call: it costs money.
5. Unit test with the fixture and fake providers; add a progress event for SSE (D-013).
6. Update PRD §6 if behaviour differs (owner's OK first); add a `docs/DECISIONS.md` entry if a choice was made.
