import type { QuestionId } from "./types";

/**
 * - essential: asked in Quick and Deep mode, required to save (PRD §5.2 "E")
 * - deep: asked in Deep mode only (PRD "D")
 * - conditional: asked only when earlier answers make it relevant (PRD "C", rules in branching.ts)
 */
export type Visibility = "essential" | "deep" | "conditional";

export type Group =
  | "basics"
  | "travellers"
  | "purpose"
  | "budget"
  | "pace"
  | "transport"
  | "stay"
  | "activities"
  | "food"
  | "constraints"
  | "extras";

export interface QuestionDef {
  group: Group;
  visibility: Visibility;
  /** Shown as the screen heading. Voice: speak to "you", curious and concrete. */
  title: string;
  hint?: string;
  /** Short label for the review screen. */
  reviewLabel: string;
}

/** Every question; `Record<QuestionId, …>` makes a missing or unknown ID a type error. */
export const QUESTIONS: Record<QuestionId, QuestionDef> = {
  destination: {
    group: "basics",
    visibility: "essential",
    title: "Where would you like to go?",
    hint: "One place, a shortlist of up to 3, or let us suggest.",
    reviewLabel: "Destination",
  },
  starting_city: {
    group: "basics",
    visibility: "essential",
    title: "Where will you start from?",
    reviewLabel: "Starting from",
  },
  dates: {
    group: "basics",
    visibility: "essential",
    title: "When are you travelling?",
    hint: "Exact dates, or just the month and how many days.",
    reviewLabel: "Dates",
  },
  travellers: {
    group: "travellers",
    visibility: "essential",
    title: "Who's coming along?",
    reviewLabel: "Travellers",
  },
  group_type: {
    group: "travellers",
    visibility: "essential",
    title: "How would you describe the group?",
    reviewLabel: "Group",
  },
  aim: {
    group: "purpose",
    visibility: "essential",
    title: "What's this trip for, mainly?",
    reviewLabel: "Aim",
  },
  mood: {
    group: "purpose",
    visibility: "essential",
    title: "What mood are you after?",
    hint: "Pick up to 3.",
    reviewLabel: "Mood",
  },
  trip_type: {
    group: "purpose",
    visibility: "essential",
    title: "What kind of trip sounds right?",
    hint: "Pick as many as you like.",
    reviewLabel: "Trip style",
  },
  budget: {
    group: "budget",
    visibility: "essential",
    title: "What's the total budget?",
    hint: "For everyone, for the whole trip. A rough number is fine.",
    reviewLabel: "Budget",
  },
  budget_covers: {
    group: "budget",
    visibility: "deep",
    title: "What should the budget cover?",
    reviewLabel: "Budget covers",
  },
  spend_priority: {
    group: "budget",
    visibility: "deep",
    title: "Where would you rather spend more?",
    hint: "Put the most important first.",
    reviewLabel: "Spend priority",
  },
  budget_flexibility: {
    group: "budget",
    visibility: "deep",
    title: "How firm is the budget?",
    reviewLabel: "Budget flexibility",
  },
  pace: {
    group: "pace",
    visibility: "essential",
    title: "How full should each day be?",
    reviewLabel: "Pace",
  },
  day_rhythm: {
    group: "pace",
    visibility: "deep",
    title: "What does a good morning look like on holiday?",
    reviewLabel: "Day rhythm",
  },
  max_travel_time: {
    group: "pace",
    visibility: "deep",
    title: "How long are you happy to travel in a day?",
    hint: "Moving between places, not the journey there and back.",
    reviewLabel: "Travel per day",
  },
  getting_there: {
    group: "transport",
    visibility: "deep",
    title: "How would you like to get there?",
    reviewLabel: "Getting there",
  },
  getting_around: {
    group: "transport",
    visibility: "deep",
    title: "How would you like to get around?",
    reviewLabel: "Getting around",
  },
  driving_comfort: {
    group: "transport",
    visibility: "conditional",
    title: "How many hours of driving a day feels fine?",
    reviewLabel: "Driving per day",
  },
  stay_type: {
    group: "stay",
    visibility: "deep",
    title: "What kind of places do you like to stay in?",
    reviewLabel: "Stay type",
  },
  comfort_level: {
    group: "stay",
    visibility: "deep",
    title: "How comfortable should stays be?",
    reviewLabel: "Comfort",
  },
  amenities: {
    group: "stay",
    visibility: "deep",
    title: "Anything a stay must have?",
    reviewLabel: "Must-have amenities",
  },
  stay_location: {
    group: "stay",
    visibility: "deep",
    title: "Where should stays be?",
    reviewLabel: "Stay location",
  },
  stay_changes: {
    group: "stay",
    visibility: "deep",
    title: "Happy to change stays during the trip?",
    reviewLabel: "Changing stays",
  },
  activities: {
    group: "activities",
    visibility: "essential",
    title: "What would you love to do there?",
    hint: "Pick as many as you like.",
    reviewLabel: "Activities",
  },
  must_do_avoid: {
    group: "activities",
    visibility: "deep",
    title: "Anything you must do, or want to avoid?",
    hint: "Type a few words and press Enter. Up to 20 each.",
    reviewLabel: "Must do / avoid",
  },
  diet: {
    group: "food",
    visibility: "deep",
    title: "Any food preferences?",
    reviewLabel: "Diet",
  },
  food_adventure: {
    group: "food",
    visibility: "deep",
    title: "How adventurous are you with food?",
    reviewLabel: "Food adventure",
  },
  allergies: {
    group: "food",
    visibility: "deep",
    title: "Any allergies we should plan around?",
    hint: "Stored only with this trip, and deleted with it.",
    reviewLabel: "Allergies",
  },
  accessibility: {
    group: "constraints",
    visibility: "deep",
    title: "Any accessibility needs?",
    reviewLabel: "Accessibility",
  },
  crowd_tolerance: {
    group: "constraints",
    visibility: "deep",
    title: "How do you feel about crowds?",
    reviewLabel: "Crowds",
  },
  weather_preference: {
    group: "constraints",
    visibility: "deep",
    title: "Any weather you'd rather avoid?",
    reviewLabel: "Weather",
  },
  fitness: {
    group: "activities",
    visibility: "conditional",
    title: "How active can the group be?",
    hint: "Plan for the least active person.",
    reviewLabel: "Fitness",
  },
  altitude_comfort: {
    group: "activities",
    visibility: "conditional",
    title: "How do you feel about high altitude?",
    reviewLabel: "Altitude",
  },
  swimming: {
    group: "activities",
    visibility: "conditional",
    title: "Can everyone swim?",
    reviewLabel: "Swimming",
  },
  nationality: {
    group: "constraints",
    visibility: "conditional",
    title: "Which passport will you travel on?",
    hint: "For visa hints. We'll flag anything to check.",
    reviewLabel: "Passport",
  },
  special_occasions: {
    group: "extras",
    visibility: "deep",
    title: "Celebrating anything on the trip?",
    reviewLabel: "Special occasions",
  },
  sustainability: {
    group: "extras",
    visibility: "deep",
    title: "Prefer low-impact options where possible?",
    reviewLabel: "Low-impact options",
  },
  anything_else: {
    group: "extras",
    visibility: "deep",
    title: "Anything else we should know?",
    hint: "Up to 1,000 characters.",
    reviewLabel: "Anything else",
  },
};

/**
 * Screen order. A conditional question comes after every answer its rule reads
 * (e.g. fitness after accessibility), so answering a later question never reveals a
 * question the traveller has already passed.
 */
export const QUESTION_ORDER = [
  "destination",
  "starting_city",
  "dates",
  "travellers",
  "group_type",
  "aim",
  "mood",
  "trip_type",
  "budget",
  "budget_covers",
  "spend_priority",
  "budget_flexibility",
  "pace",
  "day_rhythm",
  "max_travel_time",
  "getting_there",
  "getting_around",
  "driving_comfort",
  "stay_type",
  "comfort_level",
  "amenities",
  "stay_location",
  "stay_changes",
  "activities",
  "must_do_avoid",
  "diet",
  "food_adventure",
  "allergies",
  "accessibility",
  "crowd_tolerance",
  "weather_preference",
  "fitness",
  "altitude_comfort",
  "swimming",
  "nationality",
  "special_occasions",
  "sustainability",
  "anything_else",
] as const satisfies readonly QuestionId[];

export function isEssential(id: QuestionId): boolean {
  return QUESTIONS[id].visibility === "essential";
}
