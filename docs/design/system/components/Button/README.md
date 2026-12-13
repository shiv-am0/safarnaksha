Buttons start an action; labels are verbs that say what happens ("Lock this stop", not "OK").

- `primary`: one per view. `secondary`: alternatives. `tertiary`: low-emphasis, inline. `delight`: marigold, at most one per screen, for optional playful actions ("Surprise me"); never for paying or deleting.
- `loading` keeps the button focusable and ignores repeat clicks, which prevents double submits.
- Default height is 44px for thumbs. `size="sm"` (32px) is for dense desktop rows.
- Do not disable a submit button to signal missing answers; let it be pressed and say what is missing.
