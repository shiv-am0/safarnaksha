import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  buildTokensCss,
  buildTokensTs,
  parseTokens,
  SHADCN_MAPPING,
  toCamelCase,
  withNextFontVariables,
} from "./transform.mts";

const realTokensJson: unknown = JSON.parse(
  readFileSync(
    join(
      import.meta.dirname,
      "..",
      "..",
      "..",
      "docs",
      "design",
      "system",
      "tokens.json",
    ),
    "utf8",
  ),
);

const SPECIFIC_COLORS = [
  {
    name: "surface-page",
    value: { light: "#F4F8F7", dark: "#0E1A1C" },
    usage: "Page.",
  },
  {
    name: "accent",
    value: { light: "#F2A72E", dark: "#F2A72E" },
    usage: "Marigold.",
  },
  { name: "day-2", value: { light: "#222222", dark: "#BBBBBB" } },
  { name: "day-1", value: { light: "#111111", dark: "#AAAAAA" } },
  { name: "on-day-1", value: { light: "#FFFFFF", dark: "#000000" } },
];

/** Every token the shadcn mapping needs, so the sample is valid. */
function mappingTargetColors(exclude: string[] = []): object[] {
  const specific = new Set(SPECIFIC_COLORS.map((c) => c.name));
  return [...new Set(Object.values(SHADCN_MAPPING))]
    .filter((name) => !specific.has(name) && !exclude.includes(name))
    .map((name) => ({ name, value: { light: "#123456", dark: "#654321" } }));
}

/** A minimal valid tokens.json, small enough to reason about in assertions. */
function sampleTokens(excludeColors: string[] = []): Record<string, unknown> {
  return {
    color: {
      tokens: [...SPECIFIC_COLORS, ...mappingTargetColors(excludeColors)],
    },
    type: {
      families: {
        display: '"Anek Latin", system-ui',
        body: '"Mukta", sans-serif',
      },
      groups: [
        {
          family: "display",
          styles: [
            {
              name: "stat",
              fontSize: "28px",
              lineHeight: "32px",
              fontWeight: 650,
            },
          ],
        },
      ],
    },
    spacing: { tokens: [{ name: "space-1", value: "4px" }] },
    radius: { tokens: [{ name: "radius-md", value: "10px" }] },
    shadow: {
      tokens: [
        { name: "shadow-1", value: { light: "0 1px red", dark: "0 1px blue" } },
      ],
    },
    duration: { tokens: [{ name: "duration-fast", value: "140ms" }] },
    easing: {
      tokens: [{ name: "ease-standard", value: "cubic-bezier(0.2, 0, 0, 1)" }],
    },
  };
}

describe("parseTokens", () => {
  it("parses the real Claude Design export", () => {
    const tokens = parseTokens(realTokensJson);

    expect(tokens.colors).toHaveLength(39);
    expect(tokens.typeStyles.map((s) => s.name)).toContain("stat");
    expect(tokens.shadows[0]?.value.dark).toBeTruthy();
  });

  it("names the missing field when the shape is wrong", () => {
    const broken = sampleTokens();
    delete broken.radius;

    expect(() => parseTokens(broken)).toThrow('missing ".radius"');
  });

  it("rejects a colour without a dark value", () => {
    const broken = sampleTokens();
    broken.color = { tokens: [{ name: "ink", value: { light: "#000000" } }] };

    expect(() => parseTokens(broken)).toThrow("color.tokens[0].value.dark");
  });
});

describe("buildTokensCss", () => {
  const css = buildTokensCss(parseTokens(sampleTokens()));

  it("puts light values on :root and dark values under data-theme", () => {
    expect(css).toMatch(
      /:root,\n\[data-theme="light"\] \{\n {2}--surface-page: #f4f8f7;/,
    );
    expect(css).toMatch(
      /\[data-theme="dark"\] \{\n {2}--surface-page: #0e1a1c;/,
    );
  });

  it("maps colours to Tailwind utilities without self-references", () => {
    expect(css).toContain("--color-surface-page: var(--surface-page);");
    expect(css).not.toMatch(
      /--(radius-md|ease-standard|shadow-1): var\(--\1\)/,
    );
  });

  it("defines Tailwind-owned scales once, in @theme static", () => {
    expect(css).toMatch(
      /@theme static \{[^}]*--radius-md: 10px;[^}]*--ease-standard:/,
    );
  });

  it("never lets shadcn overwrite the design's marigold --accent", () => {
    expect(css).not.toMatch(/ {2}--accent: var\(/);
    expect(css).toContain("--accent-foreground: var(--on-accent);");
    expect(css).toContain("--primary: var(--brand);");
  });

  it("emits type styles as utilities, with tabular figures for stat", () => {
    expect(css).toMatch(
      /@utility type-stat \{[^}]*font-family: var\(--font-display\);/,
    );
    expect(css).toMatch(
      /@utility type-stat \{[^}]*font-variant-numeric: tabular-nums;/,
    );
  });

  it("emits theme-aware shadow utilities", () => {
    expect(css).toContain(
      "@utility shadow-1 {\n  box-shadow: var(--shadow-1);\n}",
    );
  });

  it("fails if the shadcn mapping points at a token that doesn't exist", () => {
    const withoutBrand = parseTokens(sampleTokens(["brand"]));

    expect(() => buildTokensCss(withoutBrand)).toThrow('unknown token "brand"');
  });

  it("works on the real Claude Design export", () => {
    expect(() => buildTokensCss(parseTokens(realTokensJson))).not.toThrow();
  });
});

describe("withNextFontVariables", () => {
  it("swaps known families for next/font variables and keeps fallbacks", () => {
    expect(
      withNextFontVariables('"Anek Latin", "Mukta", system-ui, sans-serif'),
    ).toBe("var(--font-anek-latin), var(--font-mukta), system-ui, sans-serif");
  });
});

describe("buildTokensTs", () => {
  const ts = buildTokensTs(parseTokens(sampleTokens()));

  it("lists day colours in day order, per theme", () => {
    // day-1 comes first even though the sample lists day-2 before it.
    expect(ts).toMatch(/dayColors = \{\n {2}light: \["#111111", "#222222",/);
    expect(ts).toMatch(/\n {2}dark: \["#aaaaaa", "#bbbbbb",/);
  });

  it("does not mix on-day colours into the day palette", () => {
    expect(ts).toMatch(/onDayColors = \{\n {2}light: \["#ffffff"\],/);
  });

  it("uses camelCase keys", () => {
    expect(toCamelCase("on-day-1")).toBe("onDay1");
    expect(ts).toContain('surfacePage: "#f4f8f7",');
  });
});
