# Deploy a free preview (Vercel + Render + Neon)

Last checked: 2027-01-01. Free tiers change often: if a screen or limit below doesn't match, trust the provider's own page and update this file.

This puts Safarnaksha on the internet so friends can try it, without paying for hosting (D-035). You need about an hour, a GitHub login, and no credit card for these three services (that was true when this was written; check as you sign up).

| Part | Where | What the free plan means for us |
|---|---|---|
| Website (Next.js, `frontend/`) | **Vercel** (Hobby) | Always on and fast. Hobby is for personal, non-commercial use, so this is a preview, not a business. |
| API (FastAPI, `backend/`) | **Render** (free web service, Singapore) | 512 MB memory (a plan measured 241 MB), 0.1 CPU. **Sleeps after 15 minutes without visitors; the next visit waits about a minute** while it wakes. The site then shows "Waking up the planner". 750 free hours a month. |
| Database (Postgres) | **Neon** (free, Singapore) | 1 GB storage, 100 compute hours a month. Sleeps after 5 idle minutes and wakes in under a second. |

**What still costs money:** only OpenAI. A plan costs about $0.035 and a round of suggestions about $0.001. The app caps all trips together at 50 plans a day (`GENERATIONS_PER_DAY_GLOBAL`), so at most about $1.75 a day. Google Places stays inside its free month if you set the cap in step 5.

**How a request travels:** the browser only talks to Vercel. Vercel forwards everything under `/api/` to Render (the `rewrites` rule in `frontend/next.config.ts`). Render talks to Neon, Google and OpenAI. So API keys never reach the browser, and no CORS setup is needed.

---

## 1. Neon: the database

1. Go to https://neon.com and sign up with GitHub.
2. Create a project:
   - Name: `safarnaksha`
   - Postgres version: **16** (the same as local Docker)
   - Region: **AWS Asia Pacific (Singapore)**, next to Render's Singapore region
3. On the project dashboard, click **Connect**.
   - Turn **Connection pooling off**. You want the direct connection: our driver (asyncpg) doesn't work well behind Neon's pooler.
   - Copy the connection string. It looks like `postgresql://neondb_owner:...@ep-....ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require`.
   - Keep it somewhere private for step 2. It contains the database password.

You can paste it exactly as copied. The backend turns it into the form asyncpg needs: it switches the driver, renames `sslmode` to `ssl` and drops `channel_binding` (`asyncpg_url` in `backend/app/core/config.py`). The connection stays encrypted.

You don't create tables: the API runs the migrations itself each time it starts.

## 2. Render: the API

1. Go to https://render.com and sign up with GitHub. Allow it to see the `safarnaksha` repository.
2. Click **New → Blueprint** and pick the repository. Render reads `render.yaml` from the repo root: one free Docker web service called `safarnaksha-api` in Singapore.
3. Render asks for the values marked `sync: false`. **Paste values without the surrounding quotes** that `.env` uses: Render stores exactly what you type.

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string from step 1 |
   | `GOOGLE_PLACES_API_KEY` | your key (the same as in your local `.env`) |
   | `OPENAI_API_KEY` | your key |
   | `LLM_MODEL_MAIN` | the same as your local `.env` (for example `openai:gpt-6.1-terra`) |
   | `LLM_MODEL_FAST` | the same as your local `.env` |
   | `LLM_PRICES` | the JSON from your local `.env`, starting with `{` and ending with `}` |
   | `CORS_ORIGINS` | for now `["http://localhost:3000"]`; you set the real value in step 4 |

   The other variables come from `render.yaml`:
   - `ENV=production`
   - `USE_FAKE_PROVIDERS=false`
   - the Places limits
   - the $0.25 cap per plan
   - the daily plan cap of 50

4. Click **Apply**. The first build takes about 5–10 minutes.
   - In the service's **Logs**, look for `Running upgrade ... -> 0007` (the migrations), then `Uvicorn running on http://0.0.0.0:10000`.
   - The free plan and Docker: the Blueprint asks for `plan: free`. If Render refuses it or shows a price, open the service's **Settings → Instance type**, choose **Free**, and tell Claude, so this guide gets fixed.
5. Copy the service URL from the top of its page, for example `https://safarnaksha-api.onrender.com`.
6. Open `<that URL>/api/v1/health` in a browser. It should say `{"status":"ok"}`. `/api/v1/ready` also checks the database.

## 3. Vercel: the website

1. Go to https://vercel.com and sign up with GitHub (Hobby plan).
2. Click **Add New → Project** and import the `safarnaksha` repository.
3. Set up the project:
   - **Root Directory:** `frontend`. Vercel then detects Next.js, and pnpm from `pnpm-lock.yaml`.
   - **Environment variables:**
     - `BACKEND_URL` = the Render URL from step 2, with no slash at the end.
     - `ENABLE_EXPERIMENTAL_COREPACK` = `1`. This makes Vercel install the exact pnpm version pinned in `frontend/package.json` (`packageManager`); without it, Vercel guesses a version from the lockfile.
   - **Node.js version** (under **Build and Deployment**): the newest one offered. Next.js 16 needs 20.9 or later; CI uses 26.
4. Click **Deploy**. When it's done, Vercel shows your site's address, for example `https://safarnaksha.vercel.app`.

`BACKEND_URL` is read when the site is **built**. If you change it later, redeploy (**Deployments → ⋯ → Redeploy**).

## 4. Connect the two

On Render, open `safarnaksha-api`, go to **Environment**, and set `CORS_ORIGINS` to your Vercel address, for example `["https://safarnaksha.vercel.app"]`. Save. Render redeploys by itself.

The browser never calls Render directly, so this is only a safety net. It keeps the allowed-origins list correct if you ever call the API from the browser.

## 5. Keep Google and OpenAI inside your limits

**Google Cloud** (project `safarnaksha`):
1. Go to **APIs & Services → Places API (New) → Quotas**.
2. Set the **SearchText per day** cap to **230**. 230 × 30 days ≈ 6,900, which is inside the 7,000 free Text Search (Enterprise) calls a month for India billing (D-027). The app's own limit is 220 (`PLACES_DAILY_LIMITS` in `render.yaml`), so the app stops first, with a clear message.
3. Leave the other caps as they are: GetPlace 500, Autocomplete 1,000, everything else 0.

Each new plan uses about 14 searches, so about 15 new plans a day fit. Beyond that, people see "daily place-search limit reached" until the next day. Google's day starts at midnight Pacific time: 1:30 pm IST, or 12:30 pm while the US is on summer time.

The key stays restricted to Places API (New). It can't be locked to Render's address: free services share changing IP ranges, and fixed IPs are a paid Render feature.

**OpenAI:** in the OpenAI dashboard, open your project's limits or budget settings and set a monthly budget, for example $5. The app's caps ($0.25 per plan, 50 plans a day) are the first brake; this is the second.

## 6. Smoke test

1. Open your Vercel address. If Render was asleep, "Waking up the planner" shows while it wakes, for up to a minute.
2. Run through [manual-testing.md](manual-testing.md) §1: a quick plan for Manali. Also try **Suggest for me** (§7.2).
3. Check what it cost:
   - In Neon, open **SQL Editor** and run the `llm_calls` query from [manual-testing.md](manual-testing.md) §0.
   - Or check the `generation finished ... llm_cost_usd` lines in Render's **Logs**.

If live progress doesn't tick step by step but the plan still appears, Vercel's proxy is holding back the stream. The page reconnects by itself and never loses a step. Tell Claude and include what you saw.

## 7. Sharing with friends

- Send them the Vercel address. No sign-up is needed.
- A trip lives in the browser that made it (its key is stored there). Friends should finish a trip in one browser, and you can't see their trips from yours.
- Tell them it's a test: answers, including food and health notes, are stored in the preview database. There's no privacy policy page yet (Phase 7).
- Their feedback: ask them to message you, with the page address if something breaks.

## 8. Updating and rolling back

- **Updating:** merge a PR into `main`. Render rebuilds the API (and runs any new migrations), and Vercel rebuilds the site. Both happen automatically within a few minutes.
- **A restart during a plan** (a deploy, or Render putting the service to sleep) fails that plan with "The server restarted while planning. Please try again." That's expected.
- **Rolling back:**
  - Render: **Deploys** → pick an earlier deploy → **Rollback**.
  - Vercel: **Deployments** → an earlier one → **Promote to Production**.
  - Database migrations are not undone by a rollback. Our migrations only add tables and columns, so older code keeps working.

## 9. Optional: stop the one-minute wake-ups

750 free hours cover one service running all month (744 hours). If friends find the wake-up wait annoying, a free uptime pinger can keep the API awake. For example, cron-job.org can call `<Render URL>/api/v1/health` every 10 minutes.

`/health` doesn't touch the database, so Neon still sleeps. The downsides: the free hours are fully used, and Render may change its rules on this. Start without it.

## Troubleshooting

| What you see | Likely cause |
|---|---|
| Render deploy fails with "No open ports detected" | The server must listen on `0.0.0.0:$PORT`. The Dockerfile's `CMD` does this; check that `dockerCommand` wasn't set in Render. |
| Logs: `error parsing value for field ...` | A JSON variable (`LLM_PRICES`, `CORS_ORIGINS`, `PLACES_DAILY_LIMITS`) has extra quotes around it, or a typo. |
| Logs: `USE_FAKE_PROVIDERS=false needs GOOGLE_PLACES_API_KEY` | The Google key is missing on Render. |
| "Planning isn't set up" on the trip page | `LLM_MODEL_MAIN` or `LLM_MODEL_FAST` is missing on Render. |
| Database errors mentioning `ssl`, `sslmode` or `channel_binding` | Use the **direct** (not pooled) Neon connection string; paste it unchanged. |
| The site loads but every action fails | `BACKEND_URL` on Vercel is wrong or has a trailing slash. Fix it, then redeploy. |
| "Daily place-search limit reached" | The Google cap for the day is used up (step 5). It resets around 1:30 pm IST. |
| Vercel build fails while installing (pnpm version errors) | Check `ENABLE_EXPERIMENTAL_COREPACK=1` is set, then redeploy. If it still fails, remove that variable and redeploy: Vercel then uses its own pnpm. |
| "Planning is paused for today" | The global cap of 50 plans in 24 hours was reached. |
