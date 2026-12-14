import { describe, expect, it } from "vitest";

import { destinationPlaces, isVisible, visibleQuestions } from "./branching";
import { QUESTION_ORDER, QUESTIONS } from "./questions";
import type { Answers, PlaceRef, QuestionId } from "./types";

const MANALI: PlaceRef = {
  place_id: "fake:manali",
  name: "Manali",
  country_code: "IN",
  tags: ["mountain", "hill_station"],
};
const GOA: PlaceRef = {
  place_id: "fake:goa",
  name: "Goa",
  country_code: "IN",
  tags: ["beach"],
};
const BANGKOK: PlaceRef = {
  place_id: "fake:bangkok",
  name: "Bangkok",
  country_code: "TH",
};
const DELHI: PlaceRef = {
  place_id: "fake:delhi",
  name: "Delhi",
  country_code: "IN",
};

const ESSENTIALS = QUESTION_ORDER.filter(
  (id) => QUESTIONS[id].visibility === "essential",
);
const CONDITIONALS = QUESTION_ORDER.filter(
  (id) => QUESTIONS[id].visibility === "conditional",
);

function conditionalsShown(
  answers: Answers,
  mode: "quick" | "deep" = "quick",
): QuestionId[] {
  return visibleQuestions(answers, mode).filter((id) =>
    CONDITIONALS.includes(id),
  );
}

describe("visibleQuestions", () => {
  it("quick mode with no answers asks exactly the 11 essentials, in order", () => {
    expect(visibleQuestions({}, "quick")).toEqual(ESSENTIALS);
    expect(ESSENTIALS).toHaveLength(11);
  });

  it("deep mode with no answers asks essentials and deep questions, but no conditionals", () => {
    const deep = visibleQuestions({}, "deep");
    expect(deep).toEqual(
      QUESTION_ORDER.filter((id) => !CONDITIONALS.includes(id)),
    );
  });

  it("a trek asks fitness and altitude comfort", () => {
    expect(conditionalsShown({ trip_type: ["trek"] })).toEqual([
      "fitness",
      "altitude_comfort",
    ]);
  });

  it("a mountain destination asks altitude comfort even without a trek", () => {
    const answers: Answers = { destination: { kind: "place", place: MANALI } };
    expect(conditionalsShown(answers)).toEqual(["altitude_comfort"]);
  });

  it("seniors make fitness visible, in quick mode too", () => {
    const answers: Answers = { travellers: { adults: 1, seniors: 2 } };
    expect(conditionalsShown(answers, "quick")).toEqual(["fitness"]);
  });

  it("accessibility needs make fitness visible", () => {
    expect(
      conditionalsShown({ accessibility: { needs: ["stroller"] } }, "deep"),
    ).toEqual(["fitness"]);
    expect(conditionalsShown({ accessibility: { needs: [] } }, "deep")).toEqual(
      [],
    );
  });

  it.each<[string, Answers]>([
    ["beach trip", { trip_type: ["beach"] }],
    ["water sports", { activities: ["water_sports", "cafes"] }],
  ])("asks about swimming for a %s", (_, answers) => {
    expect(conditionalsShown(answers)).toEqual(["swimming"]);
  });

  it.each<[string, Answers]>([
    ["road trip", { trip_type: ["road_trip"] }],
    ["driving around", { getting_around: ["self_drive"] }],
    ["driving there", { getting_there: "self_drive" }],
  ])("asks about driving comfort for a %s", (_, answers) => {
    expect(conditionalsShown(answers)).toEqual(["driving_comfort"]);
  });

  it("asks for the passport only when a destination is in another country", () => {
    const abroad: Answers = {
      starting_city: DELHI,
      destination: { kind: "place", place: BANGKOK },
    };
    const shortlist: Answers = {
      starting_city: DELHI,
      destination: { kind: "shortlist", places: [GOA, BANGKOK] },
    };
    expect(conditionalsShown(abroad)).toEqual(["nationality"]);
    expect(conditionalsShown(shortlist)).toContain("nationality");
    expect(
      conditionalsShown({
        starting_city: DELHI,
        destination: { kind: "place", place: GOA },
      }),
    ).toEqual([]); // domestic: no passport question
    expect(
      conditionalsShown({
        starting_city: DELHI,
        destination: { kind: "suggest" },
      }),
    ).toEqual([]);
    // Starting city not answered yet: we can't tell.
    expect(
      conditionalsShown({ destination: { kind: "place", place: BANGKOK } }),
    ).toEqual([]);
  });

  it("the result always follows QUESTION_ORDER", () => {
    const everything: Answers = {
      trip_type: ["trek", "beach", "road_trip"],
      starting_city: DELHI,
      destination: { kind: "place", place: BANGKOK },
    };
    const shown = visibleQuestions(everything, "deep");
    const positions = shown.map((id) => QUESTION_ORDER.indexOf(id));
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
    expect(shown).toEqual(expect.arrayContaining(CONDITIONALS));
  });
});

describe("isVisible", () => {
  it("never hides essentials and hides deep questions in quick mode", () => {
    expect(isVisible("budget", {}, "quick")).toBe(true);
    expect(isVisible("diet", {}, "quick")).toBe(false);
    expect(isVisible("diet", {}, "deep")).toBe(true);
  });
});

describe("destinationPlaces", () => {
  it("returns one place, all shortlisted places, or none for 'suggest'", () => {
    expect(destinationPlaces({ kind: "place", place: GOA })).toEqual([GOA]);
    expect(
      destinationPlaces({ kind: "shortlist", places: [GOA, MANALI] }),
    ).toEqual([GOA, MANALI]);
    expect(destinationPlaces({ kind: "suggest" })).toEqual([]);
    expect(destinationPlaces(undefined)).toEqual([]);
  });
});
