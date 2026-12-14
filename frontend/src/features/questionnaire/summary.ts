import { destinationPlaces } from "./branching";
import {
  daysBetween,
  formatDate,
  formatMoney,
  formatMonth,
  plural,
} from "./format";
import * as O from "./options";
import { labelOf } from "./options";
import type { Answers, QuestionId } from "./types";

const list = (
  options: Parameters<typeof labelOf>[0],
  values: readonly string[] | null | undefined,
) =>
  values?.length
    ? values.map((value) => labelOf(options, value)).join(", ")
    : null;

export function countryName(code: string): string {
  try {
    return new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code;
  } catch {
    return code;
  }
}

/** One line describing an answer, for the review screen. null = not answered. */
export function describeAnswer(id: QuestionId, a: Answers): string | null {
  switch (id) {
    case "destination": {
      if (a.destination?.kind === "suggest") return "Suggest for me";
      const names = destinationPlaces(a.destination).map((place) => place.name);
      if (!names.length) return null;
      return a.destination?.kind === "shortlist"
        ? `One of ${names.join(", ")}`
        : names[0]!;
    }
    case "starting_city":
      return a.starting_city?.name ?? null;
    case "dates": {
      const d = a.dates;
      if (d?.kind === "exact") {
        return `${formatDate(d.start)} to ${formatDate(d.end)} · ${plural(daysBetween(d.start, d.end), "day")}`;
      }
      if (d?.kind === "flexible")
        return `${formatMonth(d.month)} · ${plural(d.num_days, "day")}`;
      return null;
    }
    case "travellers": {
      const t = a.travellers;
      if (!t) return null;
      const parts = [plural(t.adults ?? 0, "adult")];
      if (t.children) {
        parts.push(
          `${plural(t.children, "child", "children")} (age ${(t.child_ages ?? []).join(", ")})`,
        );
      }
      if (t.seniors) parts.push(plural(t.seniors, "senior"));
      return parts.join(", ");
    }
    case "group_type":
      return a.group_type ? labelOf(O.GROUP_TYPE, a.group_type) : null;
    case "aim":
      if (!a.aim) return null;
      return a.aim.value === "other"
        ? (a.aim.other_text ?? "Something else")
        : labelOf(O.AIM, a.aim.value);
    case "mood":
      return list(O.MOOD, a.mood);
    case "trip_type":
      return list(O.TRIP_TYPE, a.trip_type);
    case "budget":
      return a.budget
        ? `${formatMoney(a.budget.amount, a.budget.currency ?? "INR")} in total`
        : null;
    case "budget_covers":
      return list(O.BUDGET_COVERS, a.budget_covers);
    case "spend_priority":
      return a.spend_priority?.length
        ? a.spend_priority
            .map((value, i) => `${i + 1}. ${labelOf(O.SPEND_AREA, value)}`)
            .join("  ")
        : null;
    case "budget_flexibility":
      return a.budget_flexibility
        ? labelOf(O.FLEXIBILITY, a.budget_flexibility)
        : null;
    case "pace":
      return a.pace ? labelOf(O.PACE, a.pace) : null;
    case "day_rhythm":
      if (!a.day_rhythm) return null;
      return [
        labelOf(O.DAY_START, a.day_rhythm.start ?? "normal"),
        a.day_rhythm.night_owl ? "night owl" : null,
      ]
        .filter(Boolean)
        .join(", ");
    case "max_travel_time":
      return a.max_travel_time
        ? labelOf(O.MAX_TRAVEL_TIME, a.max_travel_time)
        : null;
    case "getting_there":
      return a.getting_there ? labelOf(O.GETTING_THERE, a.getting_there) : null;
    case "getting_around":
      return list(O.GETTING_AROUND, a.getting_around);
    case "driving_comfort":
      return a.driving_comfort
        ? `Up to ${plural(a.driving_comfort.max_hours_per_day, "hour")} a day`
        : null;
    case "stay_type":
      return list(O.STAY_TYPE, a.stay_type);
    case "comfort_level":
      return a.comfort_level ? labelOf(O.COMFORT_LEVEL, a.comfort_level) : null;
    case "amenities":
      return list(O.AMENITY, a.amenities);
    case "stay_location":
      return list(O.STAY_LOCATION, a.stay_location);
    case "stay_changes":
      return a.stay_changes ? labelOf(O.STAY_CHANGES, a.stay_changes) : null;
    case "activities":
      return list(O.ACTIVITY, a.activities);
    case "must_do_avoid": {
      const m = a.must_do_avoid;
      const parts = [
        m?.must_do?.length ? `Do: ${m.must_do.join(", ")}` : null,
        m?.must_avoid?.length ? `Avoid: ${m.must_avoid.join(", ")}` : null,
      ].filter(Boolean);
      return parts.length ? parts.join(" · ") : null;
    }
    case "fitness":
      return a.fitness ? labelOf(O.FITNESS, a.fitness) : null;
    case "altitude_comfort":
      return a.altitude_comfort
        ? labelOf(O.ALTITUDE_COMFORT, a.altitude_comfort)
        : null;
    case "swimming":
      return a.swimming == null ? null : a.swimming ? "Yes" : "No";
    case "diet":
      return a.diet ? labelOf(O.DIET, a.diet) : null;
    case "food_adventure":
      return a.food_adventure
        ? labelOf(O.FOOD_ADVENTURE, a.food_adventure)
        : null;
    case "allergies":
      return a.allergies || null;
    case "accessibility": {
      const needs = list(O.ACCESSIBILITY, a.accessibility?.needs);
      if (!a.accessibility) return null;
      return [needs ?? "None", a.accessibility.other_text]
        .filter(Boolean)
        .join(": ");
    }
    case "crowd_tolerance":
      return a.crowd_tolerance
        ? labelOf(O.CROWD_TOLERANCE, a.crowd_tolerance)
        : null;
    case "weather_preference":
      return a.weather_preference
        ? (list(O.WEATHER_AVOID, a.weather_preference) ?? "Don't mind")
        : null;
    case "nationality":
      return a.nationality ? countryName(a.nationality) : null;
    case "special_occasions":
      return a.special_occasions?.length
        ? a.special_occasions
            .map(
              (o) =>
                `${labelOf(O.OCCASION_KIND, o.kind)} on ${formatDate(o.date)}`,
            )
            .join(", ")
        : null;
    case "sustainability":
      return a.sustainability == null ? null : a.sustainability ? "Yes" : "No";
    case "anything_else":
      return a.anything_else || null;
  }
}
