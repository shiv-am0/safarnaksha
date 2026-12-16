import { expect, type Page, test } from "@playwright/test";

import { colors, dayColors } from "../src/lib/tokens.generated";

// Phase 2 smoke test: the design tokens reach the browser correctly in both themes,
// at phone and desktop widths. Screenshots are saved for a visual check.

const VIEWPORTS = [
  { name: "mobile", width: 375, height: 812 },
  { name: "desktop", width: 1280, height: 900 },
] as const;

/** "#0b6a66" → "rgb(11, 106, 102)", the format browsers report computed colours in. */
function hexToRgb(hex: string): string {
  const value = Number.parseInt(hex.slice(1), 16);
  return `rgb(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255})`;
}

async function computedStyle(
  page: Page,
  selector: string,
  property: string,
): Promise<string> {
  return page
    .locator(selector)
    .first()
    .evaluate(
      (el, prop) => getComputedStyle(el).getPropertyValue(prop),
      property,
    );
}

for (const viewport of VIEWPORTS) {
  test.describe(`design check at ${viewport.width}px`, () => {
    test.use({ viewport: { width: viewport.width, height: viewport.height } });

    test("applies light and dark tokens, fonts and layout", async ({
      page,
    }, testInfo) => {
      await page.goto("/design-check");
      await expect(
        page.getByRole("heading", { level: 1, name: "Safarnaksha" }),
      ).toBeVisible();

      for (const theme of ["light", "dark"] as const) {
        const panel = `section[data-theme="${theme}"]`;
        expect(
          await computedStyle(
            page,
            `${panel} [data-token="brand"]`,
            "background-color",
          ),
        ).toBe(hexToRgb(colors[theme].brand));
        expect(await computedStyle(page, panel, "background-color")).toBe(
          hexToRgb(colors[theme].surfacePage),
        );
        expect(
          await computedStyle(
            page,
            `${panel} [data-day="3"]`,
            "background-color",
          ),
        ).toBe(hexToRgb(dayColors[theme][2]));
        // shadcn's primary button uses the design's brand colour (adapter mapping).
        const button = page
          .locator(panel)
          .getByRole("button", { name: "Build my trip" });
        expect(
          await button.evaluate((el) => getComputedStyle(el).backgroundColor),
        ).toBe(hexToRgb(colors[theme].brand));
      }

      expect(await computedStyle(page, "h1", "font-family")).toContain(
        "Anek Latin",
      );
      expect(await computedStyle(page, "body", "font-family")).toContain(
        "Mukta",
      );
      expect(
        await computedStyle(page, ".type-stat", "font-variant-numeric"),
      ).toBe("tabular-nums");

      // No sideways scrolling on a phone.
      const overflow = await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);

      await page.screenshot({
        path: testInfo.outputPath(`design-check-${viewport.name}.png`),
        fullPage: true,
      });
    });
  });
}
