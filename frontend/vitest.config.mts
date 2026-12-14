import tsconfigPaths from "vite-tsconfig-paths";
import { defineConfig } from "vitest/config";

// Unit tests for logic (pure functions, data transforms). Component tests (jsdom +
// Testing Library) are added in Phase 3 when the first component needs one.
export default defineConfig({
  plugins: [tsconfigPaths()],
  test: {
    environment: "node",
    include: ["src/**/*.test.ts", "scripts/**/*.test.ts"],
    // Formatting tests expect Indian conventions (₹ lakh grouping, "Sat, 13 Feb").
    env: { TZ: "UTC" },
  },
});
