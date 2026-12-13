Progress bars show how far through a known number of steps someone is.

- Prefer `valueText` in steps ("Question 3 of 6") over a percentage.
- If the length of a wait is unknown (the model is planning), use Skeleton and a sentence, never a fake percentage.
