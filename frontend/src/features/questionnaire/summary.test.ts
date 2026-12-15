import { describe, expect, it } from "vitest";

import { countryName, describeAnswer } from "./summary";

describe("describeAnswer", () => {
  it("describes the essentials in plain words", () => {
    expect(
      describeAnswer("destination", {
        destination: {
          kind: "shortlist",
          places: [
            { place_id: "fake:goa", name: "Goa", country_code: "IN" },
            { place_id: "fake:gokarna", name: "Gokarna", country_code: "IN" },
          ],
        },
      }),
    ).toBe("One of Goa, Gokarna");
    expect(
      describeAnswer("dates", {
        dates: { kind: "exact", start: "2027-02-13", end: "2027-02-17" },
      }),
    ).toBe("Sat, 13 Feb to Wed, 17 Feb · 5 days");
    expect(
      describeAnswer("dates", {
        dates: { kind: "flexible", month: "2027-03", num_days: 1 },
      }),
    ).toBe("March 2027 · 1 day");
    expect(
      describeAnswer("travellers", {
        travellers: { adults: 2, children: 1, child_ages: [7], seniors: 1 },
      }),
    ).toBe("2 adults, 1 child (age 7), 1 senior");
    expect(describeAnswer("budget", { budget: { amount: 124500 } })).toBe(
      "₹1,24,500 in total",
    );
    expect(describeAnswer("mood", { mood: ["calm", "playful"] })).toBe(
      "Calm, Playful",
    );
    expect(
      describeAnswer("aim", {
        aim: { value: "other", other_text: "Board exam break" },
      }),
    ).toBe("Board exam break");
  });

  it("returns null for unanswered questions, but describes explicit 'no'", () => {
    expect(describeAnswer("pace", {})).toBeNull();
    expect(describeAnswer("swimming", { swimming: false })).toBe("No");
    expect(
      describeAnswer("weather_preference", { weather_preference: [] }),
    ).toBe("Don't mind");
  });

  it("names countries", () => {
    expect(countryName("TH")).toBe("Thailand");
  });
});
