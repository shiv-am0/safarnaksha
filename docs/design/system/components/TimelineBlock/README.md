The timeline block is one stop in a day: when, what, what it costs and why it was chosen.

- Give cost as a range (`costMin`, `costMax`, in rupees). Equal values show one amount. State per person or per group in `costNote`.
- Pass `verified={{on: '2 Dec 2026'}}` only when your system really checked the price or opening hours against a source. Without it the block says "Estimate". Never default it to true.
- `reasons`: up to three short facts drawn from the traveller's own answers. Do not invent preferences.
- The lock keeps a stop during replanning. Your app must honour it server-side.
