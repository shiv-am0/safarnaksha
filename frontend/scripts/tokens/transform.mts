/**
 * Pure transforms: Claude Design tokens.json → CSS (variables + Tailwind theme + shadcn
 * mapping) and a TypeScript module of raw values. No file I/O here, so it's unit-testable.
 * See docs/design/README.md ("Adapter notes") for why each section exists.
 */

export type ThemeName = "light" | "dark";
export type ThemeValue = Record<ThemeName, string>;

export interface ColorToken {
  name: string;
  value: ThemeValue;
  usage: string;
}

export interface StaticToken {
  name: string;
  value: string;
  usage: string;
}

export interface ThemedToken {
  name: string;
  value: ThemeValue;
  usage: string;
}

export interface TypeStyle {
  name: string;
  family: "display" | "body";
  fontSize: string;
  lineHeight: string;
  fontWeight: number;
}

export interface DesignTokens {
  colors: ColorToken[];
  families: Record<"display" | "body", string>;
  typeStyles: TypeStyle[];
  spacing: StaticToken[];
  radius: StaticToken[];
  shadows: ThemedToken[];
  durations: StaticToken[];
  easings: StaticToken[];
}

// ---------------------------------------------------------------------------------------
// Parsing: check the JSON has the shape we rely on, with errors that say where it doesn't.

type JsonObject = Record<string, unknown>;

function isObject(value: unknown): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function field(obj: JsonObject, key: string, path: string): unknown {
  if (!(key in obj)) throw new Error(`tokens.json: missing "${path}.${key}"`);
  return obj[key];
}

function asObject(value: unknown, path: string): JsonObject {
  if (!isObject(value))
    throw new Error(`tokens.json: "${path}" must be an object`);
  return value;
}

function asArray(value: unknown, path: string): unknown[] {
  if (!Array.isArray(value))
    throw new Error(`tokens.json: "${path}" must be an array`);
  return value;
}

function asString(value: unknown, path: string): string {
  if (typeof value !== "string" || value === "") {
    throw new Error(`tokens.json: "${path}" must be a non-empty string`);
  }
  return value;
}

function asThemeValue(value: unknown, path: string): ThemeValue {
  const obj = asObject(value, path);
  return {
    light: asString(field(obj, "light", path), `${path}.light`),
    dark: asString(field(obj, "dark", path), `${path}.dark`),
  };
}

function parseTokenList<T>(
  root: JsonObject,
  group: string,
  parseValue: (value: unknown, path: string) => T,
): { name: string; value: T; usage: string }[] {
  const list = asArray(
    field(asObject(field(root, group, ""), group), "tokens", group),
    group,
  );
  return list.map((item, i) => {
    const path = `${group}.tokens[${i}]`;
    const obj = asObject(item, path);
    return {
      name: asString(field(obj, "name", path), `${path}.name`),
      value: parseValue(field(obj, "value", path), `${path}.value`),
      usage: typeof obj.usage === "string" ? obj.usage : "",
    };
  });
}

function parseTypeStyles(typeRoot: JsonObject): TypeStyle[] {
  const groups = asArray(field(typeRoot, "groups", "type"), "type.groups");
  return groups.flatMap((group, g) => {
    const groupObj = asObject(group, `type.groups[${g}]`);
    const family = asString(
      field(groupObj, "family", `type.groups[${g}]`),
      "family",
    );
    if (family !== "display" && family !== "body") {
      throw new Error(
        `tokens.json: type.groups[${g}].family must be "display" or "body"`,
      );
    }
    const styles = asArray(
      field(groupObj, "styles", `type.groups[${g}]`),
      "styles",
    );
    return styles.map((style, s) => {
      const path = `type.groups[${g}].styles[${s}]`;
      const obj = asObject(style, path);
      const fontWeight = field(obj, "fontWeight", path);
      if (typeof fontWeight !== "number")
        throw new Error(`${path}.fontWeight must be a number`);
      return {
        name: asString(field(obj, "name", path), `${path}.name`),
        family,
        fontSize: asString(field(obj, "fontSize", path), `${path}.fontSize`),
        lineHeight: asString(
          field(obj, "lineHeight", path),
          `${path}.lineHeight`,
        ),
        fontWeight,
      };
    });
  });
}

export function parseTokens(json: unknown): DesignTokens {
  const root = asObject(json, "(root)");
  const typeRoot = asObject(field(root, "type", ""), "type");
  const families = asObject(
    field(typeRoot, "families", "type"),
    "type.families",
  );
  return {
    colors: parseTokenList(root, "color", asThemeValue),
    families: {
      display: asString(
        field(families, "display", "type.families"),
        "type.families.display",
      ),
      body: asString(
        field(families, "body", "type.families"),
        "type.families.body",
      ),
    },
    typeStyles: parseTypeStyles(typeRoot),
    spacing: parseTokenList(root, "spacing", asString),
    radius: parseTokenList(root, "radius", asString),
    shadows: parseTokenList(root, "shadow", asThemeValue),
    durations: parseTokenList(root, "duration", asString),
    easings: parseTokenList(root, "easing", asString),
  };
}

// ---------------------------------------------------------------------------------------
// CSS output

/** Font family names in tokens.json → the CSS variables next/font sets (see app/layout.tsx). */
export const NEXT_FONT_VARIABLES: Record<string, string> = {
  "Anek Latin": "--font-anek-latin",
  Mukta: "--font-mukta",
};

/**
 * shadcn/ui's variable names → design tokens (adapter note 1).
 * `--accent` is deliberately absent: the design's own `--accent` (marigold) owns that name.
 * shadcn components that use `bg-accent` for neutral hovers must use `bg-muted` instead.
 */
export const SHADCN_MAPPING: Record<string, string> = {
  background: "surface-page",
  foreground: "ink",
  card: "surface-card",
  "card-foreground": "ink",
  popover: "surface-raised",
  "popover-foreground": "ink",
  primary: "brand",
  "primary-foreground": "on-brand",
  secondary: "brand-soft",
  "secondary-foreground": "on-brand-soft",
  muted: "surface-sunken",
  "muted-foreground": "ink-muted",
  "accent-foreground": "on-accent",
  destructive: "danger",
  border: "line",
  input: "line-strong",
  ring: "focus",
  "chart-1": "day-1",
  "chart-2": "day-2",
  "chart-3": "day-3",
  "chart-4": "day-4",
  "chart-5": "day-5",
  sidebar: "surface-card",
  "sidebar-foreground": "ink",
  "sidebar-primary": "brand",
  "sidebar-primary-foreground": "on-brand",
  "sidebar-accent": "surface-sunken",
  "sidebar-accent-foreground": "ink",
  "sidebar-border": "line",
  "sidebar-ring": "focus",
};

const HEADER = `/* GENERATED by scripts/gen-tokens.ts from docs/design/system/tokens.json. Do not edit:
   change tokens.json (via Claude Design) and run \`pnpm gen:tokens\`. */`;

function cssValue(value: string): string {
  // Lowercase hex colours, like the design system's own tokens.css.
  return /^#[0-9a-fA-F]{3,8}$/.test(value) ? value.toLowerCase() : value;
}

function declaration(name: string, value: string, usage = ""): string {
  const comment = usage ? ` /* ${usage.replaceAll("*/", "")} */` : "";
  return `  --${name}: ${cssValue(value)};${comment}`;
}

function block(selector: string, lines: string[]): string {
  return `${selector} {\n${lines.join("\n")}\n}`;
}

/** Swap family names for next/font variables, e.g. "Mukta", system-ui → var(--font-mukta), system-ui */
export function withNextFontVariables(family: string): string {
  return family
    .split(",")
    .map((part) => {
      const name = part.trim().replace(/^["']|["']$/g, "");
      const variable = NEXT_FONT_VARIABLES[name];
      return variable ? `var(${variable})` : part.trim();
    })
    .join(", ");
}

function themedDeclarations(tokens: DesignTokens, theme: ThemeName): string[] {
  return [
    ...tokens.colors.map((t) => declaration(t.name, t.value[theme], t.usage)),
    ...tokens.shadows.map((t) => declaration(t.name, t.value[theme], t.usage)),
  ];
}

export function buildTokensCss(tokens: DesignTokens): string {
  const colorNames = new Set(tokens.colors.map((t) => t.name));
  for (const target of Object.values(SHADCN_MAPPING)) {
    if (!colorNames.has(target))
      throw new Error(`SHADCN_MAPPING points at unknown token "${target}"`);
  }

  const sections = [
    HEADER,

    `/* 1. Theme-dependent tokens (colours, shadows). Use these names in plain CSS:
   var(--surface-card). Dark applies under [data-theme="dark"], on <html> or any wrapper. */`,
    block(`:root,\n[data-theme="light"]`, themedDeclarations(tokens, "light")),
    block(`[data-theme="dark"]`, themedDeclarations(tokens, "dark")),

    `/* 2. Theme-independent tokens Tailwind doesn't own (its spacing scale is already 4px-based:
   p-4 = 16px = --space-4). */`,
    block(":root", [
      ...tokens.spacing.map((t) => declaration(t.name, t.value, t.usage)),
      ...tokens.durations.map((t) => declaration(t.name, t.value, t.usage)),
    ]),

    `/* 3. Scales whose names Tailwind also uses (--radius-*, --ease-*, --font-*). Defined once
   here; Tailwind emits them as the CSS variables (static = always, even if unused) and
   generates utilities: rounded-md, ease-standard, font-display. */`,
    block("@theme static", [
      ...tokens.radius.map((t) => declaration(t.name, t.value, t.usage)),
      ...tokens.easings.map((t) => declaration(t.name, t.value, t.usage)),
      declaration(
        "font-display",
        withNextFontVariables(tokens.families.display),
      ),
      declaration("font-body", withNextFontVariables(tokens.families.body)),
      declaration("font-sans", "var(--font-body)"),
    ]),

    `/* 4. Tailwind colour utilities: bg-surface-card, text-ink, border-line-strong, bg-day-3 ...
   plus shadcn/ui's names (bg-primary, text-muted-foreground ...). */`,
    block("@theme inline", [
      ...tokens.colors.map((t) => `  --color-${t.name}: var(--${t.name});`),
      ...Object.keys(SHADCN_MAPPING).map(
        (name) => `  --color-${name}: var(--${name});`,
      ),
    ]),

    `/* 5. shadcn/ui variables → design tokens. Declared on every themed element so they follow
   the nearest data-theme. */`,
    block(`:root,\n[data-theme]`, [
      ...Object.entries(SHADCN_MAPPING).map(
        ([name, token]) => `  --${name}: var(--${token});`,
      ),
      "  --radius: var(--radius-md);",
    ]),

    `/* 6. Shadows change with the theme, so they are utilities reading the variable at use time. */`,
    ...tokens.shadows.map(
      (t) => `@utility ${t.name} {\n  box-shadow: var(--${t.name});\n}`,
    ),

    `/* 7. Type styles as utilities: type-display, type-h1 ... type-caption. */`,
    ...tokens.typeStyles.map((style) => {
      const lines = [
        `  font-family: var(--font-${style.family});`,
        `  font-size: ${style.fontSize};`,
        `  line-height: ${style.lineHeight};`,
        `  font-weight: ${style.fontWeight};`,
      ];
      // Design rule: tabular figures for numbers so columns of costs and times line up.
      if (style.name === "stat")
        lines.push("  font-variant-numeric: tabular-nums;");
      return `@utility type-${style.name} {\n${lines.join("\n")}\n}`;
    }),
  ];
  return `${sections.join("\n\n")}\n`;
}

// ---------------------------------------------------------------------------------------
// TypeScript output: raw values for places CSS variables can't reach (charts, maps).

export function toCamelCase(name: string): string {
  return name.replace(/-([a-z0-9])/g, (_, char: string) => char.toUpperCase());
}

function colorObject(tokens: DesignTokens, theme: ThemeName): string {
  const entries = tokens.colors.map(
    (t) =>
      `    ${toCamelCase(t.name)}: ${JSON.stringify(cssValue(t.value[theme]))},`,
  );
  return `  ${theme}: {\n${entries.join("\n")}\n  },`;
}

function dayList(
  tokens: DesignTokens,
  prefix: string,
  theme: ThemeName,
): string {
  const days = tokens.colors
    .filter((t) => new RegExp(`^${prefix}\\d+$`).test(t.name))
    .sort(
      (a, b) =>
        Number(a.name.slice(prefix.length)) -
        Number(b.name.slice(prefix.length)),
    )
    .map((t) => JSON.stringify(cssValue(t.value[theme])));
  return `  ${theme}: [${days.join(", ")}],`;
}

export function buildTokensTs(tokens: DesignTokens): string {
  return `// GENERATED by scripts/gen-tokens.ts from docs/design/system/tokens.json. Do not edit.
// Raw token values for code that can't read CSS variables: chart libraries (SVG fill
// attributes) and WebGL maps. Everywhere else, use Tailwind classes or var(--token).

export type ThemeName = "light" | "dark";

export const colors = {
${colorObject(tokens, "light")}
${colorObject(tokens, "dark")}
} as const;

/** Day palette for map pins, routes and chart series: index 0 = day 1. Repeat after 7. */
export const dayColors = {
${dayList(tokens, "day-", "light")}
${dayList(tokens, "day-", "dark")}
} as const;

/** Text/icon colour to use on top of each day colour. */
export const onDayColors = {
${dayList(tokens, "on-day-", "light")}
${dayList(tokens, "on-day-", "dark")}
} as const;
`;
}
