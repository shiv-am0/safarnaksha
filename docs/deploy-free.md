# Deploy a free preview, all on Vercel

Last checked: 2027-01-02. Free tiers and dashboards change often: if a screen or limit below doesn't match, trust Vercel's own page and update this file.

This puts Safarnaksha on the internet so friends can try it, without paying for hosting (D-036). Everything lives in one Vercel account: the website, the API and the database (Neon, added from Vercel's Marketplace). You need about an hour and a GitHub login.

| Part | Vercel project or service | What the free (Hobby) plan means for us |
|---|---|---|
| Website (Next.js, `frontend/`) | project **safarnaksha-web** | Always on and fast. Hobby is for personal, non-commercial use, so this is a preview, not a business. |
| API (FastAPI, `backend/`) | project **safarnaksha-api**, Python functions | Starts on demand. After a quiet spell the first request takes a few seconds; the site shows "Waking up the planner" if it takes longer than 4 s. Each request may run at most 300 s. |
| Plan generation | a **Vercel Queue** consumer in the API project | A plan runs in its own function, triggered by a queue message, so it keeps going after "Create my plan" returns. |
| Database (Postgres) | **Neon**, from the Vercel Marketplace | 1 GB storage (some Neon pages say 0.5 GB), 100 compute hours a month. Sleeps after 5 idle minutes and wakes in under a second. |

**Hobby limits, per month:** 4 hours of Active CPU, 360 GB-hours of provisioned memory, 1 million function invocations and 1 million queue operations (Vercel docs, 2027-01-02).
- A plan uses roughly 8 s of CPU, so about 1,500 plans fit (*Estimate*).
- **If a limit runs out, Vercel pauses the deployment** (visitors see a 503 error) for the rest of the 30 days. It doesn't bill you.
- Watch it on the **Usage** page. The app's own cap (50 plans a day) keeps usage modest.

**What still costs money:** only OpenAI. A plan costs about $0.035 and a round of suggestions about $0.001. With the 50-plans-a-day cap, that's at most about $1.75 a day. Google Places stays inside its free month if you set the cap in step 5.

**How a request travels:**
1. The browser only talks to the website. The website forwards everything under `/api/` to the API project (the `rewrites` rule in `frontend/next.config.ts`).
2. **Create my plan** saves a job and puts a message on the queue. Vercel then starts the consumer (`backend/app/queues/generation.py`), which plans and writes each step to the database.
3. The page's live progress reads those steps, whichever API instance answers.

API keys never reach the browser, and no CORS setup is needed.

---

## 1. The API project and its database

1. Go to https://vercel.com and sign up with GitHub (Hobby plan). Allow access to the `safarnaksha` repository.
2. Click **Add New → Project**, import `safarnaksha`, and set it up:
   - **Project name:** `safarnaksha-api`
   - **Root Directory:** `backend`. Vercel detects FastAPI. It reads `backend/pyproject.toml`: the app entry (`app.asgi:app`), the build step and the queue consumer are declared there under `[tool.vercel]`. Python 3.12 comes from `.python-version`.
   - Don't deploy yet. If Vercel deploys at once, let that first attempt fail; you'll redeploy in step 3.
3. Create the database from this project: **Storage → Create Database → Neon (Serverless Postgres)**.
   - Region: **Singapore** (AWS ap-southeast-1)
   - Plan: **Free**
   - Connect it to `safarnaksha-api` for **Production**.
   - Vercel then adds `DATABASE_URL` (through Neon's connection pooler) and `DATABASE_URL_UNPOOLED` (direct). The backend uses the direct one when both exist: our database driver, asyncpg, needs a direct connection, and so do migrations.
4. **Settings → Functions → Function Region:** **Singapore (sin1)**, next to the database. Hobby allows one region.
5. **Settings → Git → Ignored Build Step:** choose **Only build production**. Pushed branches then don't create API previews, and nothing but `main` touches the database.
6. **Settings → Environment Variables**, for **Production**. Paste values **without the surrounding quotes** that `.env` uses:

   | Variable | Value |
   |---|---|
   | `ENV` | `production` |
   | `USE_FAKE_PROVIDERS` | `false` |
   | `JOB_LAUNCHER` | `vercel_queue` (plans run through the queue) |
   | `GOOGLE_PLACES_API_KEY` | your key (the same as in your local `.env`) |
   | `PLACES_DAILY_LIMITS` | `{"SearchText": 220, "GetPlace": 450, "Autocomplete": 900}` |
   | `OPENAI_API_KEY` | your key |
   | `LLM_MODEL_MAIN`, `LLM_MODEL_FAST` | the same as your local `.env` |
   | `LLM_PRICES` | the JSON from your local `.env`, starting with `{` and ending with `}` |
   | `LLM_MAX_COST_PER_PLAN_USD` | `0.25` |
   | `GENERATIONS_PER_DAY_GLOBAL` | `50` |
   | `CORS_ORIGINS` | for now `["http://localhost:3000"]`; you set it in step 4 |

   `DATABASE_URL` and `DATABASE_URL_UNPOOLED` are already there from step 3. Don't change them.
7. **Deployments → Redeploy** (or push to `main`).
   - The build log should show `vercel_build: applying migrations` and then `migrations done`. The build step creates the tables, on production deploys only (`backend/scripts/vercel_build.py`).
   - When it's live, open `https://<api project address>/api/v1/health` (the address is at the top of the project page). It should say `{"status":"ok"}`. `/api/v1/ready` also checks the database.
8. **Check the queue consumer exists:** the deployment's **Functions** (or **Queues**) tab should list the generation consumer (`app.queues.generation`). If it doesn't, see Troubleshooting.

## 2. The website project

1. **Add New → Project**, import `safarnaksha` again, and set it up:
   - **Project name:** `safarnaksha-web`
   - **Root Directory:** `frontend`. Vercel detects Next.js, and pnpm from `pnpm-lock.yaml`.
   - **Environment variables:**
     - `BACKEND_URL` = the API project's address from step 1.7, with no slash at the end.
     - `ENABLE_EXPERIMENTAL_COREPACK` = `1`. This makes Vercel install the exact pnpm version pinned in `frontend/package.json`.
   - **Node.js version** (under **Build and Deployment**): the newest one offered. Next.js 16 needs 20.9 or later; CI uses 26.
2. Click **Deploy**. When it's done, Vercel shows the site's address, for example `https://safarnaksha-web.vercel.app`.

`BACKEND_URL` is read when the site is **built**. If you change it later, redeploy the website.

## 3. Connect the two

In `safarnaksha-api`, open **Settings → Environment Variables** and set `CORS_ORIGINS` to the website's address, for example `["https://safarnaksha-web.vercel.app"]`. Then redeploy the API.

The browser never calls the API directly, so this is only a safety net.

## 4. Keep Google and OpenAI inside your limits

**Google Cloud** (project `safarnaksha`):
1. Go to **APIs & Services → Places API (New) → Quotas**.
2. Set the **SearchText per day** cap to **230**. 230 × 30 days ≈ 6,900, which is inside the 7,000 free Text Search (Enterprise) calls a month for India billing (D-027). The app's own limit is 220 (step 1.6), so the app stops first, with a clear message.
3. Leave the other caps as they are: GetPlace 500, Autocomplete 1,000, everything else 0.

Each new plan uses about 14 searches, so about 15 new plans a day fit. Beyond that, people see "daily place-search limit reached" until Google's day restarts at midnight Pacific time: 1:30 pm IST, or 12:30 pm while the US is on summer time.

The key stays restricted to Places API (New). It can't also be locked to an IP address: Vercel functions don't have fixed outbound addresses on Hobby.

**OpenAI:** in the OpenAI dashboard, open your project's limits or budget settings and set a monthly budget, for example $5. The app's caps ($0.25 per plan, 50 plans a day) are the first brake; this is the second.

## 5. Smoke test

1. Open the website. On a first visit after a quiet spell, "Waking up the planner" may show for a few seconds.
2. Run through [manual-testing.md](manual-testing.md) §1: a quick plan for Manali. Also try **Suggest for me** (§7.2).
3. While a plan runs:
   - The API project's **Logs** show a queue invocation of the consumer, and later `generation finished ... llm_cost_usd`.
   - In Neon (Vercel **Storage → your database → Open in Neon → SQL Editor**), the `generation_jobs` and `llm_calls` queries from [manual-testing.md](manual-testing.md) §0 show the job and its cost.
4. Check **Usage** after a few plans, to see how fast the Hobby allowances go.

If live progress doesn't tick step by step but the plan still appears, a proxy is holding back the stream. The page reconnects by itself and never loses a step. Tell Claude and include what you saw.

## 6. Sharing with friends

- Send them the website address. No sign-up is needed.
- A trip lives in the browser that made it (its key is stored there). Friends should finish a trip in one browser, and you can't see their trips from yours.
- Tell them it's a test: answers, including food and health notes, are stored in the preview database. There's no privacy policy page yet (Phase 7).
- Their feedback: ask them to message you, with the page address if something breaks.

## 7. Updating and rolling back

- **Updating:** merge a PR into `main`. Vercel rebuilds both projects (the API build applies any new migrations first).
- **A plan interrupted mid-run** (a crashed instance) ends after about 6 minutes with "Planning was interrupted. Please try again." That's expected and rare.
- **Rolling back:** **Deployments** → an earlier deployment → **Promote to Production**, in each project. Database migrations are not undone by a rollback. Our migrations only add tables and columns, so older code keeps working.

## Troubleshooting

| What you see | Likely cause |
|---|---|
| API build fails importing the app, or with `database_url` missing | Step 1.3 or 1.6 isn't done for **Production**, or the build ran before the database was connected. Fix it, then redeploy. |
| Logs: `error parsing value for field ...` | A JSON variable (`LLM_PRICES`, `CORS_ORIGINS`, `PLACES_DAILY_LIMITS`) has extra quotes around it, or a typo. |
| Logs: `USE_FAKE_PROVIDERS=false needs GOOGLE_PLACES_API_KEY` | The Google key is missing. |
| "Planning isn't set up" on the trip page | `LLM_MODEL_MAIN` or `LLM_MODEL_FAST` is missing. |
| "Couldn't start planning" on every plan | The queue message couldn't be sent. Check the API logs for `couldn't queue a job`; errors such as `ConsumerRegistryNotConfiguredError` or `TokenResolutionError` mean the project isn't set up for Vercel Queues (step 1.8). As a stopgap, set `JOB_LAUNCHER=inprocess` and redeploy: plans then run in the request's function, which may be cut off on Vercel. Tell Claude. |
| Plans stay at the first step, then "interrupted" after about 6 minutes | The consumer never ran. Check step 1.8 and the consumer's logs. |
| Database errors mentioning `ssl`, `sslmode`, `channel_binding` or prepared statements | `DATABASE_URL_UNPOOLED` is missing: reconnect the Neon database to the project (step 1.3). |
| The site loads but every action fails | `BACKEND_URL` on the website is wrong or has a trailing slash. Fix it, then redeploy the website. |
| Website build fails while installing (pnpm version errors) | Check `ENABLE_EXPERIMENTAL_COREPACK=1` is set, then redeploy. If it still fails, remove that variable and redeploy: Vercel then uses its own pnpm. |
| "Daily place-search limit reached" | The Google cap for the day is used up (step 4). It resets around 1:30 pm IST. |
| "Planning is paused for today" | The app's global cap of 50 plans in 24 hours was reached. |
| 503 `DEPLOYMENT_PAUSED` | A Hobby monthly limit ran out (see the top of this page). It comes back after the 30-day period, or by moving the project to a paid team. |

---

## Appendix: API on Render instead (D-035)

The API can also run as one always-on process on Render's free plan, with plans as in-process tasks (`JOB_LAUNCHER=inprocess`, the default). Its catch is that the free instance sleeps after 15 idle minutes and takes about a minute to wake.
- Use `render.yaml` (a Render Blueprint: **New → Blueprint** in Render, then fill in the `sync: false` values).
- Use a Neon project created on neon.com: its direct connection string works pasted as `DATABASE_URL`.
- The website then points `BACKEND_URL` at the Render service.
- Everything else in this guide still applies.
