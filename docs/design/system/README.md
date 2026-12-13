TripWeaver is an AI travel planner for Indian travellers, at home and abroad. It should feel like a well-travelled friend: calm, curious, trustworthy and a little playful.

## Voice

- Speak to "you". TripWeaver is "we".
- Sentence case everywhere. No emoji. At most one exclamation mark in a whole flow.
- Ask curious, concrete questions: "What does a good morning look like on holiday?"
- Explain choices with the traveller's own answers: "Gentle pace, because you said long walks tire you."
- Be honest about certainty. Say "Estimate" unless a price or timing was checked, and show the date it was checked.
- Errors say what happened and what is safe: "Couldn't fetch train times. Your plan is unchanged."
- Playful lives in small moments (empty states, "Surprise me"), never in prices, visas, safety or errors.

## Indian context

- Money: `₹` with lakh grouping (₹1,24,500). Show ranges, and say per person or per group. For trips abroad, lead with INR and add the local currency second.
- Time: 12-hour ("7:30 am"). Dates: "Sat, 14 Nov". Abroad, label times as local.
- Do not assume diet, faith or family shape. Ask.

## Colour

- Calm comes from `surface-page`, `surface-card` and `ink`. `brand` (peacock teal) marks what you can act on or have chosen.
- `accent` (marigold) is the playful note: small, and never text. For marigold-toned words use `accent-ink`.
- Status is `success`, `warning`, `danger`, each always with an icon or words.
- Control edges use `line-strong`. `line` is decoration only.

## Days: the categorical palette

- `day-1` to `day-7` colour map pins, routes, chart series and tabs, in that order. Text on them uses the matching `on-day-N`.
- Each keeps its family across themes: blue, orange, teal, pink, olive-gold, violet, brown.
- They were chosen to stay apart under simulated protanopia, deuteranopia and tritanopia. Colour is still never the only cue: put the day number on the pin, label series directly, and give routes distinct dash patterns when lines cross.
- Over map tiles, ring each pin and casing each route in `surface-card`, because tile colours vary.
- Longer than seven days: repeat from `day-1` and keep the number, or show one week at a time. Do not add new hues.

## Type

- `display`, `h1`, `h2`, `h3` and `stat` use Anek Latin; everything else uses Mukta. Both are from Indian type foundry Ek Type and load from Google Fonts.
- Mukta also covers Devanagari, so Hindi body text works without a second family.
- Use tabular figures for times and costs so columns line up.
- Body text is `body` (16px) or larger in forms.

## Layout, shape and depth

- Design for a phone first: one column, `space-4` gutters, primary action reachable by thumb.
- 4px spacing grid (`space-1` to `space-16`).
- `radius-md` for controls, `radius-lg` for cards, `radius-xl` for drawers, `radius-pill` for chips and tabs.
- `shadow-1` at rest, `shadow-2` when locked or raised, `shadow-3` for overlays.

## Motion

- `duration-fast` for selection, `duration-base` for tabs and toasts, `duration-slow` for the drawer and gauge. `ease-playful` only for the selection tick.
- With reduced motion on, animation and transitions are removed.

## Accessibility

Target: WCAG 2.2 AA. Colour pairs named in the tokens meet 4.5:1 for text and 3:1 for control edges, focus rings and day colours against surfaces, in both themes. Focus is a 3px `focus` ring. Controls are 44px high where thumbs use them, and never below 24px. Contrast alone does not make a product conformant: test each screen with a keyboard, a screen reader, 200% zoom and a 320px width.

## Iconography

A small original set of 1.8px rounded-stroke icons ships inside the bundle (`TripWeaver.Icon`). Icons support words; icon-only buttons need an `aria-label`.

## Logo

There is no logo yet. Write "TripWeaver" in `h2` or `display` as plain type until one is designed.