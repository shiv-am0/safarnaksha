# docs/design

Exports from Claude Design. The UI must follow them (see CLAUDE.md).

**Product name (D-026):** the exports predate the rename and say "TripWeaver" (including the `TripWeaver.*` component namespace in the bundle). Read it as **Safarnaksha**; don't edit the exported files.

| Folder | What | Status |
| --- | --- | --- |
| `system/` | Design system (BUILD_PLAN D1): tokens, voice and usage rules, 13 component specs | Imported 2026-12-13 |
| `screens/` | Key screens + screenshots (BUILD_PLAN D2) | Not exported yet |

## system/ — what to read

- `system/README.md`: voice, Indian context (₹ lakh grouping, 12-hour time), colour, day palette, type, layout, motion and accessibility rules. **Read before any UI work.**
- `system/tokens.json`: source of truth for tokens (light + dark). `tokens.css` is generated from it as CSS variables (`:root` / `[data-theme="dark"]`).
- `system/api/tokens.md`: every token, with light/dark values and usage.
- `system/api/components/<Name>.md` and `system/components/<Name>/README.md`: props, states and usage for each component.
- `system/components/index.d.ts`: the component prop types (handy when writing our own TS props).

## How the code uses it

- **Tokens:** the frontend maps `tokens.css` variables into the Tailwind theme, so classes like `bg-surface-card` or `text-ink` resolve to tokens. No ad-hoc hex values (PRD §8).
- **Exception, Google attribution (D-027):** the "Google Maps" text next to Places content uses Google's required style (Roboto 400, 12 px, `#5E5E5E`, white in dark mode, no wrapping) via the `.google-attribution` class in `globals.css`. Don't restyle it with tokens.
- **Components:** `components/bundle.js` is a reference implementation that runs on a global `window.React`. It is **not** imported into the Next.js app. We rebuild each component as typed React + Tailwind (on shadcn/ui primitives where one fits), matching the specs and previews.
- **Previews:** `components/*/preview.html` need the Claude Design host to inject React and the bundle, so they do not render when opened directly from disk. View them in Claude Design.
- **Fonts:** Anek Latin (headings, stats) and Mukta (body), from Google Fonts. In Next.js, load them with `next/font/google` rather than the CSS `@import` in `tokens.css`.

## Adapter notes (for frontend setup)

Checked 2026-12-13 against the stack in DECISIONS D-001. No frontend existed yet, so re-check these when it is set up.

1. **shadcn/ui variable names.** shadcn components read their own variables (`--background`, `--primary`, `--border`, `--ring`, `--radius`, …). These are mapped onto design tokens in `frontend/scripts/tokens/transform.mts` (`SHADCN_MAPPING`): `--background` → `--surface-page`, `--primary` → `--brand`, `--ring` → `--focus`, `--destructive` → `--danger`, and so on. **`--accent` is the exception** (verified 2026-12-14): the design and shadcn both define a raw `--accent` variable, so they can't both exist. The design's marigold keeps the name. When adding a shadcn component, replace its `accent`/`bg-accent` classes (neutral hovers in shadcn) with `muted`/`bg-muted`.
2. **Dark mode switch.** The design switches themes with `data-theme="dark"`; Tailwind's `dark:` variant and shadcn default to a `.dark` class or the system setting. Point Tailwind's `dark:` variant at `[data-theme=dark]` and set the theme library (e.g. `next-themes`) to use the `data-theme` attribute.
3. **Charts and maps need raw values.** Map libraries draw with WebGL inside a `<canvas>`, where CSS variables don't apply, and the design's own docs (`api/tokens.md`) say SVG `fill` attributes don't reliably read `var()` (Recharts uses them). Generate a `tokens.ts` with the hex values (light and dark) from `tokens.json`.
4. **Fonts.** Load Anek Latin and Mukta with `next/font/google`, not the Google Fonts `@import` at the top of `tokens.css`.

**Also:** the radius tokens share Tailwind v4's names (`--radius-sm` … `--radius-xl`), so `rounded-md` uses the design's 10px. That's intended. Don't import `bundle.css`: it has global resets (`*`, `body`, `button`, `p, h2, h3, ul`) that override Tailwind and shadcn base styles. The type classes in `tokens.css` (`.display`, `.h1`, `.body`, `.label`, …) are global class names; turn them into Tailwind utilities rather than loading them as-is.

**Suggested wiring (Opinion):** a small script reads `system/tokens.json` and generates `frontend/src/styles/tokens.css` (variables, Tailwind theme mapping, shadcn mapping) and `frontend/src/lib/tokens.ts` (hex values for charts and maps). A re-export from Claude Design then only needs a re-run, and nobody hand-edits generated files.

## Components built so far (Phase 3)

In `frontend/src/components/ui/`, rebuilt from the specs (D-016) and shown on `/design-check`:
Button (primary / secondary / tertiary / delight, 44 px, loading), Icon (the 16 design icons,
plus lucide at the same 1.8 px stroke for gaps), ChoiceGroup, ChipGroup (multi, with a max;
`max={1}` = single choice for long lists), Counter, ProgressBar, TextField / TextArea,
PlaceAutocomplete, Notice (the Toast look, shown in place).

- Native radios, checkboxes and buttons are used where the design's reference does (keyboard and
  screen-reader behaviour for free). Base UI is used only for the place search (Combobox).
- No screens were designed yet: the landing, questionnaire, review and trip pages follow the
  system's components and rules. Compare them with the Claude Design screens when they arrive.

## Updating

Re-export from Claude Design and replace `system/` wholesale. Don't hand-edit the files: `api/` files are marked `@generated`.
