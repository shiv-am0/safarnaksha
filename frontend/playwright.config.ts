import { existsSync } from "node:fs";
import { join } from "node:path";

import { defineConfig, devices } from "@playwright/test";

/*
 * End-to-end tests run the real stack with fake providers (no paid APIs):
 *   backend  uvicorn on :8100, against the separate safarnaksha_e2e database
 *   frontend production build (next build + next start) on :3100, forwarding /api to :8100
 * Ports differ from dev (8000/3000) so a running dev setup doesn't clash.
 * Needs Postgres running: `docker compose up -d db` (CI provides a service container).
 */
const rootEnv = join(__dirname, "..", ".env");
if (existsSync(rootEnv)) process.loadEnvFile(rootEnv); // real env vars win over the file

const BACKEND_PORT = 8100;
const FRONTEND_PORT = 3100;
const backendUrl = `http://localhost:${BACKEND_PORT}`;
const baseURL = `http://localhost:${FRONTEND_PORT}`;
const e2eDatabaseUrl = process.env.E2E_DATABASE_URL;
if (!e2eDatabaseUrl) {
  throw new Error(
    "Set E2E_DATABASE_URL (see .env.example) to run the end-to-end tests.",
  );
}

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./test-results",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  timeout: 60_000,
  use: { baseURL, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      name: "backend",
      cwd: join(__dirname, "..", "backend"),
      command:
        "uv run python -m scripts.ensure_database && uv run alembic upgrade head && " +
        `uv run uvicorn app.main:create_app --factory --port ${BACKEND_PORT}`,
      url: `${backendUrl}/api/v1/ready`,
      env: {
        DATABASE_URL: e2eDatabaseUrl,
        USE_FAKE_PROVIDERS: "true",
        LOG_LEVEL: "WARNING",
        ENV: "test",
      },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      name: "frontend",
      command: `pnpm build && pnpm start --port ${FRONTEND_PORT}`,
      url: baseURL,
      env: { BACKEND_URL: backendUrl, NEXT_TELEMETRY_DISABLED: "1" },
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
    },
  ],
});
