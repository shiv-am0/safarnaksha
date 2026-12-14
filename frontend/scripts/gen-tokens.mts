/**
 * pnpm gen:tokens: regenerate the frontend's design-token files from the Claude Design export.
 *   in:  docs/design/system/tokens.json
 *   out: src/styles/tokens.generated.css, src/lib/tokens.generated.ts
 * Runs directly with Node (built-in TypeScript type stripping), no build step.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import {
  buildTokensCss,
  buildTokensTs,
  parseTokens,
} from "./tokens/transform.mts";

const frontendDir = join(import.meta.dirname, "..");
const tokensPath = join(
  frontendDir,
  "..",
  "docs",
  "design",
  "system",
  "tokens.json",
);
const cssPath = join(frontendDir, "src", "styles", "tokens.generated.css");
const tsPath = join(frontendDir, "src", "lib", "tokens.generated.ts");

const tokens = parseTokens(JSON.parse(readFileSync(tokensPath, "utf8")));
writeFileSync(cssPath, buildTokensCss(tokens));
writeFileSync(tsPath, buildTokensTs(tokens));

console.log(
  `gen:tokens: ${tokens.colors.length} colours, ${tokens.typeStyles.length} type styles → ` +
    "src/styles/tokens.generated.css, src/lib/tokens.generated.ts",
);
