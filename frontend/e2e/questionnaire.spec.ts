import { randomUUID } from "node:crypto";

import { expect, test } from "@playwright/test";

import {
  answerFamilyEssentials,
  expectQuestion,
  next,
  pickPlace,
} from "./helpers";

const VIEWPORTS = [
  { name: "mobile", width: 375, height: 812 },
  { name: "desktop", width: 1280, height: 900 },
] as const;

for (const viewport of VIEWPORTS) {
  test.describe(`family trip, quick mode (${viewport.width}px)`, () => {
    test.use({ viewport: { width: viewport.width, height: viewport.height } });

    test("answers, reviews, saves and edits a trip", async ({
      page,
    }, testInfo) => {
      const shot = (name: string) =>
        page.screenshot({
          path: testInfo.outputPath(`${name}-${viewport.name}.png`),
          fullPage: true,
        });

      await page.goto("/");
      await shot("landing");
      await page.getByRole("link", { name: /Quick plan/ }).click();
      await expect(page).toHaveURL(/\/plan\/new\?mode=quick$/); // ?fresh=1 removed

      await answerFamilyEssentials(page);

      // Road trip → driving comfort is asked, even in quick mode (branching).
      await expectQuestion(page, "How many hours of driving a day feels fine?");
      await expect(page.getByText(/Question 11 of 13/)).toBeVisible();
      await next(page);

      await expectQuestion(page, "What would you love to do there?");
      await page.getByRole("button", { name: "Cafés" }).click();
      await page.getByRole("button", { name: "Scenic drives" }).click();
      await next(page);

      // Manali is tagged mountain → altitude comfort is asked.
      await expectQuestion(page, "How do you feel about high altitude?");
      await shot("question");
      await page.getByRole("radio", { name: /^Not sure/ }).check();
      await next(page);

      await expect(
        page.getByRole("heading", { level: 1, name: "Your answers" }),
      ).toBeVisible();
      await expect(page.getByText("2 adults, 1 child (age 7)")).toBeVisible();
      await expect(page.getByText("Up to 4 hours a day")).toBeVisible();
      await shot("review");
      await page.getByRole("button", { name: "Save my answers" }).click();

      await expect(page).toHaveURL(/\/trip\/[0-9a-f-]{36}$/);
      await expect(
        page.getByRole("heading", { level: 1, name: "Manali" }),
      ).toBeVisible();
      await expect(page.getByText("Saved trip · version 1")).toBeVisible();
      await expect(
        page.getByText(
          "Pace set to balanced instead of packed, because you're travelling with children.",
        ),
      ).toBeVisible();
      await expect(page.getByText("₹6,000")).toBeVisible();
      await shot("trip");

      // Edit an answer on the saved trip → version 2.
      await page.getByRole("button", { name: "Change pace" }).click();
      await page.getByRole("radio", { name: /^Relaxed/ }).check();
      await page.getByRole("button", { name: "Done" }).click();
      await page.getByRole("button", { name: "Save changes" }).click();
      await expect(page.getByText("Changes saved as version 2")).toBeVisible();
      await expect(page.getByText("Saved trip · version 2")).toBeVisible();

      // Plan it (fake places + the offline fake planner): live steps, then the days.
      await page.getByRole("button", { name: "Create my plan" }).click();
      await expect(
        page.getByRole("heading", { level: 3, name: /^Day 1 · / }),
      ).toBeVisible({ timeout: 30_000 });
      await expect(
        page.getByRole("heading", { name: /^Day \d · / }),
      ).toHaveCount(5);
      await expect(
        page.getByRole("heading", { level: 3, name: "Sample plan" }),
      ).toBeVisible();
      await expect(
        page.getByRole("link", { name: /Open in Google Maps/ }).first(),
      ).toHaveAttribute("href", /^https:\/\/www\.google\.com\/maps\//);
      await expect(
        page.getByText("Google Maps", { exact: true }).first(),
      ).toBeVisible();
      await expect(
        page.getByRole("button", { name: "Plan again with my saved answers" }),
      ).toBeEnabled();
      await shot("plan");

      // A reload shows the saved plan straight away.
      await page.reload();
      await expect(
        page.getByRole("heading", { level: 3, name: /^Day 1 · / }),
      ).toBeVisible();

      // The landing page now lists the saved trip.
      await page.goto("/");
      await expect(page.getByRole("link", { name: /Manali/ })).toBeVisible();
    });
  });
}

test("solo trek, deep mode: trek asks fitness and altitude", async ({
  page,
}) => {
  await page.goto("/plan/new?mode=deep&fresh=1");
  await expectQuestion(page, "Where would you like to go?");
  await pickPlace(page, "Where would you like to go?", "spiti", /Spiti Valley/);
  await next(page);
  await expectQuestion(page, "Where will you start from?");
  await pickPlace(page, "Where will you start from?", "chandi", /Chandigarh/);
  await next(page);
  await expectQuestion(page, "When are you travelling?");
  await page.getByRole("radio", { name: "Just the month" }).check();
  const month = new Date();
  month.setMonth(month.getMonth() + 3);
  await page
    .getByLabel("Month", { exact: true })
    .fill(month.toISOString().slice(0, 7));
  await next(page);
  await expectQuestion(page, "Who's coming along?");
  await next(page); // 1 adult is shown, and saved on Next
  await expectQuestion(page, "How would you describe the group?");
  await page.getByRole("radio", { name: /^Solo/ }).check();
  await next(page);
  await expectQuestion(page, "What's this trip for, mainly?");
  await page.getByRole("button", { name: "Adventure" }).click();
  await next(page);
  await expectQuestion(page, "What mood are you after?");
  await page.getByRole("button", { name: "Thrilling" }).click();
  await next(page);
  await expectQuestion(page, "What kind of trip sounds right?");
  await page.getByRole("button", { name: "Trek" }).click();
  await next(page);
  await expectQuestion(page, "What's the total budget?");
  await page.getByLabel("Total budget", { exact: true }).fill("40000");
  await next(page);

  // From here: skip deep questions, answer essentials, and record every question asked.
  const asked: string[] = [];
  for (let step = 0; step < 40; step += 1) {
    if (
      await page
        .getByRole("heading", { level: 1, name: "Your answers" })
        .isVisible()
    )
      break;
    const title =
      (await page.getByRole("heading", { level: 1 }).textContent()) ?? "";
    asked.push(title);
    if (title === "How full should each day be?") {
      await page.getByRole("radio", { name: /^Balanced/ }).check();
      await next(page);
    } else if (title === "What would you love to do there?") {
      await page.getByRole("button", { name: "Trekking" }).click();
      await next(page);
    } else if (title === "How active can the group be?") {
      await page.getByRole("radio", { name: /^Very fit/ }).check();
      await next(page);
    } else {
      await page.getByRole("button", { name: "Skip" }).click();
    }
    await expect(page.getByRole("heading", { level: 1 })).not.toHaveText(title);
  }

  expect(asked).toContain("How active can the group be?");
  expect(asked).toContain("How do you feel about high altitude?");
  expect(asked).not.toContain("Can everyone swim?");
  expect(asked).not.toContain("Which passport will you travel on?");
  await page.getByRole("button", { name: "Save my answers" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Spiti Valley" }),
  ).toBeVisible();
});

test("autosave: a reload resumes where you were", async ({ page }) => {
  await page.goto("/plan/new?mode=quick&fresh=1");
  await pickPlace(page, "Where would you like to go?", "goa", /^Goa/);
  await next(page);
  await expectQuestion(page, "Where will you start from?");

  await page.reload();
  await expectQuestion(page, "Where will you start from?");
  await page.getByRole("button", { name: "Back" }).click();
  await expect(
    page.getByRole("combobox", { name: "Where would you like to go?" }),
  ).toHaveValue("Goa");

  await page.goto("/");
  await expect(
    page.getByRole("link", { name: /Goa[\s\S]*Continue/ }),
  ).toBeVisible();
});

test("keyboard only: the first questions work without a mouse", async ({
  page,
}) => {
  await page.goto("/plan/new?mode=quick&fresh=1");
  await expectQuestion(page, "Where would you like to go?");

  // Tab to the place search, type, choose with the arrow keys.
  const search = page.getByRole("combobox", {
    name: "Where would you like to go?",
  });
  while (!(await search.evaluate((el) => el === document.activeElement))) {
    await page.keyboard.press("Tab");
  }
  await page.keyboard.type("rishik");
  await expect(page.getByRole("option", { name: /Rishikesh/ })).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(search).toHaveValue("Rishikesh");
  await expect(page.getByText("Checking place…")).toHaveCount(0);

  // Tab to Next and press Enter.
  const nextButton = page.getByRole("button", { name: "Next" });
  while (!(await nextButton.evaluate((el) => el === document.activeElement))) {
    await page.keyboard.press("Tab");
  }
  await page.keyboard.press("Enter");
  await expectQuestion(page, "Where will you start from?");

  // Next without an answer: told what's missing, not silently blocked.
  await page.keyboard.press("Tab");
  while (!(await nextButton.evaluate((el) => el === document.activeElement))) {
    await page.keyboard.press("Tab");
  }
  await page.keyboard.press("Enter");
  await expect(
    page.getByText("Please answer this one to continue."),
  ).toBeVisible();
});

test("suggest for me: pick one of 3 places, then plan it", async ({
  page,
}, testInfo) => {
  await page.goto("/plan/new?mode=quick&fresh=1");
  await answerFamilyEssentials(page, { suggest: true });
  await expectQuestion(page, "How many hours of driving a day feels fine?");
  await next(page);
  await expectQuestion(page, "What would you love to do there?");
  await page.getByRole("button", { name: "Cafés" }).click();
  await next(page);
  // No destination yet, so no altitude question: straight to the review.
  const review = page.getByRole("heading", { level: 1, name: "Your answers" });
  await expect(review).toBeVisible();
  await page.getByRole("button", { name: "Save my answers" }).click();
  await expect(page).toHaveURL(/\/trip\/[0-9a-f-]{36}$/);

  // The first round arrives by itself: 3 places the fake places provider found.
  await expect(
    page.getByRole("heading", { level: 2, name: "Where to go" }),
  ).toBeVisible();
  for (const name of ["Manali", "Shimla", "Kasol"]) {
    await expect(page.getByRole("heading", { level: 3, name })).toBeVisible();
  }
  await expect(
    page.getByText(/About \d+(\.5)? h by road from Delhi/).first(),
  ).toBeVisible();
  await expect(page.getByText("2 more rounds today.")).toBeVisible();

  for (const width of [1280, 375]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({
      path: testInfo.outputPath(`suggestions-${width}.png`),
      fullPage: true,
    });
  }

  // A reload shows the saved round (no new suggestions).
  await page.reload();
  await expect(
    page.getByRole("heading", { level: 3, name: "Manali" }),
  ).toBeVisible();
  await expect(page.getByText("2 more rounds today.")).toBeVisible();

  await page.getByRole("button", { name: "Choose Manali" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Manali" }),
  ).toBeVisible();
  await expect(page.getByText("Saved trip · version 2")).toBeVisible();

  await page.getByRole("button", { name: "Create my plan" }).click();
  await expect(
    page.getByRole("heading", { level: 3, name: /^Day 1 · / }),
  ).toBeVisible({ timeout: 30_000 });
});

test("a trip can't be opened without its token", async ({ page }) => {
  await page.goto(`/trip/${randomUUID()}`);
  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "We can't open this trip here",
    }),
  ).toBeVisible();
});

test("a slow server says it's waking up", async ({ page }, testInfo) => {
  // The free preview's backend sleeps when idle; simulate its slow first answer.
  const tripId = randomUUID();
  await page.route(`**/api/v1/trips/${tripId}`, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 6000));
    await route.continue();
  });
  await page.goto("/");
  await page.evaluate((id) => {
    localStorage.setItem(
      "tw:trip-tokens:v1",
      JSON.stringify({
        [id]: { token: "not-a-real-token", label: "x", savedAt: "2027-01-01" },
      }),
    );
  }, tripId);

  await page.goto(`/trip/${tripId}`);

  const notice = page.getByText(/^Waking up the planner/);
  await expect(notice).toBeVisible({ timeout: 5500 });
  await page.screenshot({ path: testInfo.outputPath("waking-up.png") });
  await expect(notice).toBeHidden({ timeout: 10_000 }); // the answer arrived
});
