import { expect, type Page } from "@playwright/test";

/** An ISO date `days` from today (trips must start in the future). */
export function isoDaysFromNow(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export async function expectQuestion(page: Page, title: string): Promise<void> {
  const heading = page.getByRole("heading", { level: 1, name: title });
  await expect(heading).toBeVisible();
  await expect(heading).toBeFocused(); // focus moves to each new question
}

export async function next(page: Page): Promise<void> {
  await page.getByRole("button", { name: /^(Next|Review answers)$/ }).click();
}

/** Type into a place search and pick the suggestion that matches `option`. */
export async function pickPlace(
  page: Page,
  field: string,
  text: string,
  option: RegExp,
) {
  await page.getByRole("combobox", { name: field }).fill(text);
  await page.getByRole("option", { name: option }).click();
  await expect(page.getByRole("combobox", { name: field })).not.toHaveValue(
    text,
  );
  // Picking asks the server for the place's details; wait until that's done.
  await expect(page.getByText("Checking place…")).toHaveCount(0);
}

/**
 * Quick-mode essentials for BUILD_PLAN's sample: 5 days in Manali, 2 adults + a 7-year-old.
 * With `suggest`, the traveller asks us to suggest the destination instead.
 */
export async function answerFamilyEssentials(
  page: Page,
  { suggest = false }: { suggest?: boolean } = {},
): Promise<void> {
  await expectQuestion(page, "Where would you like to go?");
  if (suggest) {
    await page.getByRole("radio", { name: /^Suggest for me/ }).check();
  } else {
    await pickPlace(page, "Where would you like to go?", "manal", /Manali/);
  }
  await next(page);

  await expectQuestion(page, "Where will you start from?");
  await pickPlace(page, "Where will you start from?", "delh", /Delhi/);
  await next(page);

  await expectQuestion(page, "When are you travelling?");
  await page.getByLabel("Start", { exact: true }).fill(isoDaysFromNow(60));
  await page.getByLabel("End", { exact: true }).fill(isoDaysFromNow(64));
  await expect(page.getByText("5 days")).toBeVisible();
  await next(page);

  await expectQuestion(page, "Who's coming along?");
  await page.getByRole("button", { name: "Add adult" }).click();
  await page.getByRole("button", { name: "Add child" }).click();
  await page.getByLabel("Child 1").selectOption("7");
  await next(page);

  await expectQuestion(page, "How would you describe the group?");
  await page.getByRole("radio", { name: /^Family/ }).check();
  await next(page);

  await expectQuestion(page, "What's this trip for, mainly?");
  await page.getByRole("button", { name: "Recharge and rest" }).click();
  await next(page);

  await expectQuestion(page, "What mood are you after?");
  await page.getByRole("button", { name: "Calm" }).click();
  await page.getByRole("button", { name: "Playful" }).click();
  await next(page);

  await expectQuestion(page, "What kind of trip sounds right?");
  await page.getByRole("button", { name: "Nature" }).click();
  await page.getByRole("button", { name: "Road trip" }).click();
  await next(page);

  await expectQuestion(page, "What's the total budget?");
  await page.getByLabel("Total budget", { exact: true }).fill("90000");
  await expect(page.getByText(/₹90,000 in total/)).toBeVisible();
  await expect(page.getByText(/about ₹6,000 per person per day/)).toBeVisible();
  await next(page);

  await expectQuestion(page, "How full should each day be?");
  await page.getByRole("radio", { name: /^Packed/ }).check();
  await next(page);
}
