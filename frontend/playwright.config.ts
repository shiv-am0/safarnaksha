import { defineConfig, devices } from "@playwright/test";

const PORT = 3100; // not 3000, so a running `pnpm dev` doesn't clash with the test server
const baseURL = `http://localhost:${PORT}`;

// End-to-end tests run against a production build (`next build` + `next start`),
// which is closer to what users get than the dev server.
export default defineConfig({
  testDir: "./e2e",
  outputDir: "./test-results",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: `pnpm build && pnpm start --port ${PORT}`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
  },
});
