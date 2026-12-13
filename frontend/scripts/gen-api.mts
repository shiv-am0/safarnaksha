/**
 * pnpm gen:api: regenerate TypeScript API types from the backend's Pydantic models (D-008).
 *   1. backend writes its OpenAPI schema (no server or database needed)
 *   2. openapi-typescript turns it into src/lib/api/types.ts (committed)
 * Never hand-write API types in the frontend (CLAUDE.md rule 10). CI fails if this
 * file is stale.
 */
import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const frontendDir = join(import.meta.dirname, "..");
const backendDir = join(frontendDir, "..", "backend");
const schemaPath = join(frontendDir, "openapi.json");
const typesPath = join(frontendDir, "src", "lib", "api", "types.ts");

function run(command: string, args: string[], cwd: string): void {
  execFileSync(command, args, { cwd, stdio: "inherit" });
}

mkdirSync(join(frontendDir, "src", "lib", "api"), { recursive: true });
run(
  "uv",
  ["run", "--quiet", "python", "-m", "scripts.export_openapi", schemaPath],
  backendDir,
);
run(
  "pnpm",
  ["exec", "openapi-typescript", schemaPath, "--output", typesPath],
  frontendDir,
);
run(
  "pnpm",
  ["exec", "prettier", "--write", "--log-level", "warn", typesPath],
  frontendDir,
);
