import {
  Binoculars,
  Briefcase,
  Building2,
  Bus,
  Camera,
  Car,
  Coffee,
  Flame,
  Heart,
  HeartHandshake,
  Landmark,
  MoreHorizontal,
  Music,
  Palette,
  PartyPopper,
  Plane,
  ShoppingBag,
  Sparkles,
  Tent,
  Train,
  TreePine,
  Users,
  Utensils,
  Waves,
} from "lucide-react";

import type { ChoiceOption } from "@/components/ui/choice-group";

import type { ValueOf } from "./types";

/**
 * Builds an option list and checks, at compile time, that it covers every value the backend
 * allows. If the backend adds an option, typecheck fails here until it gets a label.
 */
function optionsFor<T extends string>() {
  return <const O extends readonly ChoiceOption<T>[]>(
    options: O &
      ([Exclude<T, O[number]["value"]>] extends [never]
        ? unknown
        : { missingOptions: Exclude<T, O[number]["value"]> }),
  ): O => options;
}

export const GROUP_TYPE = optionsFor<ValueOf<"group_type">>()([
  { value: "solo", label: "Solo" },
  { value: "couple", label: "Couple" },
  { value: "family", label: "Family" },
  { value: "friends", label: "Friends" },
  { value: "colleagues", label: "Colleagues" },
  { value: "mixed", label: "Mixed group" },
]);

export const AIM = optionsFor<NonNullable<ValueOf<"aim">["value"]>>()([
  { value: "recharge", label: "Recharge and rest", icon: "leaf" },
  { value: "adventure", label: "Adventure", icon: "mountain" },
  { value: "culture", label: "Culture and learning", icon: "heritage" },
  { value: "food", label: "Food", icon: "food" },
  { value: "celebration", label: "A celebration", icon: PartyPopper },
  { value: "honeymoon", label: "Honeymoon", icon: Heart },
  { value: "spiritual", label: "Spiritual", icon: Flame },
  { value: "photography", label: "Photography", icon: Camera },
  { value: "workation", label: "Workation", icon: Briefcase },
  { value: "reunion", label: "Reunion", icon: Users },
  { value: "other", label: "Something else", icon: MoreHorizontal },
]);

export const MOOD = optionsFor<ValueOf<"mood">>()([
  { value: "calm", label: "Calm" },
  { value: "romantic", label: "Romantic" },
  { value: "thrilling", label: "Thrilling" },
  { value: "social", label: "Social" },
  { value: "reflective", label: "Reflective" },
  { value: "luxurious", label: "Luxurious" },
  { value: "rustic", label: "Rustic" },
  { value: "playful", label: "Playful" },
]);

export const TRIP_TYPE = optionsFor<ValueOf<"trip_type">>()([
  { value: "nature", label: "Nature", icon: TreePine },
  { value: "beach", label: "Beach", icon: "wave" },
  { value: "heritage", label: "Heritage", icon: "heritage" },
  { value: "trek", label: "Trek", icon: "mountain" },
  { value: "road_trip", label: "Road trip", icon: Car },
  { value: "adventure", label: "Adventure", icon: Flame },
  { value: "offbeat", label: "Offbeat", icon: Sparkles },
  { value: "wildlife", label: "Wildlife", icon: Binoculars },
  { value: "city", label: "City", icon: Building2 },
  { value: "wellness", label: "Wellness", icon: "leaf" },
  { value: "luxury", label: "Luxury" },
  { value: "backpacking", label: "Backpacking", icon: Tent },
]);

export const CURRENCY = optionsFor<
  NonNullable<ValueOf<"budget">["currency"]>
>()([
  { value: "INR", label: "₹ INR" },
  { value: "USD", label: "$ USD" },
  { value: "EUR", label: "€ EUR" },
  { value: "GBP", label: "£ GBP" },
  { value: "AED", label: "AED" },
  { value: "SGD", label: "SGD" },
  { value: "THB", label: "THB" },
]);

export const BUDGET_COVERS = optionsFor<ValueOf<"budget_covers">>()([
  { value: "travel_to_destination", label: "Getting there and back" },
  { value: "local_transport", label: "Getting around" },
  { value: "stays", label: "Stays" },
  { value: "food", label: "Food" },
  { value: "activities", label: "Activities and tickets" },
  { value: "shopping", label: "Shopping" },
]);

export const SPEND_AREA = optionsFor<ValueOf<"spend_priority">>()([
  { value: "experiences", label: "Experiences" },
  { value: "stay", label: "Where we stay" },
  { value: "food", label: "Food" },
  { value: "transit_comfort", label: "Comfort while travelling" },
]);

export const FLEXIBILITY = optionsFor<ValueOf<"budget_flexibility">>()([
  { value: "strict", label: "Strict", description: "Stay within it" },
  { value: "plus_10", label: "A little room", description: "Up to 10% over" },
  {
    value: "plus_25",
    label: "Flexible",
    description: "Up to 25% over for the right thing",
  },
]);

export const PACE = optionsFor<ValueOf<"pace">>()([
  {
    value: "relaxed",
    label: "Relaxed",
    description: "2–3 things a day, long breaks",
  },
  { value: "balanced", label: "Balanced", description: "3–4 things a day" },
  { value: "packed", label: "Packed", description: "As much as fits" },
]);

export const DAY_START = optionsFor<
  NonNullable<ValueOf<"day_rhythm">["start"]>
>()([
  { value: "early", label: "Early bird", description: "Out by 7 am" },
  { value: "normal", label: "Normal", description: "Out by 9 am" },
  { value: "late", label: "Late riser", description: "Out by 11 am" },
]);

export const MAX_TRAVEL_TIME = optionsFor<ValueOf<"max_travel_time">>()([
  { value: "1h", label: "Up to 1 hour" },
  { value: "2h", label: "Up to 2 hours" },
  { value: "4h", label: "Up to 4 hours" },
  { value: "no_limit", label: "No limit" },
]);

export const GETTING_THERE = optionsFor<ValueOf<"getting_there">>()([
  { value: "flight", label: "Flight", icon: Plane },
  { value: "train", label: "Train", icon: Train },
  { value: "bus", label: "Bus", icon: Bus },
  { value: "self_drive", label: "Drive ourselves", icon: Car },
  { value: "no_preference", label: "No preference" },
]);

export const GETTING_AROUND = optionsFor<ValueOf<"getting_around">>()([
  { value: "cabs", label: "Cabs" },
  { value: "public_transport", label: "Public transport" },
  { value: "self_drive", label: "Drive ourselves" },
  { value: "scooter", label: "Scooter or bike rental" },
  { value: "walking", label: "Walking" },
]);

export const STAY_TYPE = optionsFor<ValueOf<"stay_type">>()([
  { value: "hotel", label: "Hotel" },
  { value: "resort", label: "Resort" },
  { value: "homestay", label: "Homestay" },
  { value: "boutique", label: "Boutique" },
  { value: "villa", label: "Villa or apartment" },
  { value: "hostel", label: "Hostel" },
  { value: "camping", label: "Camping" },
]);

export const COMFORT_LEVEL = optionsFor<ValueOf<"comfort_level">>()([
  { value: "budget", label: "Budget", description: "Clean and simple" },
  { value: "mid", label: "Mid-range", description: "Comfortable" },
  { value: "premium", label: "Premium", description: "A treat" },
  { value: "luxury", label: "Luxury", description: "The best available" },
]);

export const AMENITY = optionsFor<ValueOf<"amenities">>()([
  { value: "breakfast", label: "Breakfast included" },
  { value: "workspace", label: "Wi-Fi and workspace" },
  { value: "parking", label: "Parking" },
  { value: "view", label: "A view" },
  { value: "pool", label: "Pool" },
  { value: "kitchen", label: "Kitchen" },
  { value: "pet_friendly", label: "Pet-friendly" },
]);

export const STAY_LOCATION = optionsFor<ValueOf<"stay_location">>()([
  { value: "central", label: "Central and walkable" },
  { value: "quiet", label: "Quiet" },
  { value: "near_nature", label: "Near nature" },
  { value: "near_nightlife", label: "Near nightlife" },
]);

export const STAY_CHANGES = optionsFor<ValueOf<"stay_changes">>()([
  { value: "one_base", label: "One base", description: "Unpack once" },
  {
    value: "ok_to_move",
    label: "Happy to move",
    description: "If it saves travel time",
  },
  {
    value: "love_variety",
    label: "Love variety",
    description: "New place, new feel",
  },
]);

export const ACTIVITY = optionsFor<ValueOf<"activities">>()([
  { value: "scenic_drives", label: "Scenic drives", icon: Car },
  { value: "trekking", label: "Trekking", icon: "mountain" },
  { value: "cafes", label: "Cafés", icon: Coffee },
  { value: "markets", label: "Markets", icon: ShoppingBag },
  { value: "food_walks", label: "Food walks", icon: Utensils },
  { value: "museums", label: "Museums", icon: Landmark },
  { value: "religious_sites", label: "Religious sites", icon: Flame },
  { value: "wildlife", label: "Wildlife", icon: Binoculars },
  { value: "water_sports", label: "Water sports", icon: Waves },
  { value: "photography", label: "Photo spots", icon: Camera },
  { value: "workshops", label: "Workshops", icon: Palette },
  { value: "spa", label: "Spa", icon: HeartHandshake },
  { value: "nightlife", label: "Nightlife", icon: Music },
  { value: "shopping", label: "Shopping", icon: ShoppingBag },
]);

export const FITNESS = optionsFor<ValueOf<"fitness">>()([
  {
    value: "low",
    label: "Easy does it",
    description: "Short walks, few stairs",
  },
  {
    value: "moderate",
    label: "Moderate",
    description: "A few hours on foot is fine",
  },
  {
    value: "high",
    label: "Very fit",
    description: "Long hikes and steep climbs",
  },
]);

export const ALTITUDE_COMFORT = optionsFor<ValueOf<"altitude_comfort">>()([
  {
    value: "comfortable",
    label: "Comfortable",
    description: "Been high before, felt fine",
  },
  {
    value: "unsure",
    label: "Not sure",
    description: "We'll plan rest days to adjust",
  },
  { value: "avoid", label: "Keep it low", description: "Avoid high places" },
]);

export const DIET = optionsFor<ValueOf<"diet">>()([
  { value: "no_preference", label: "No preference" },
  { value: "veg", label: "Vegetarian" },
  { value: "non_veg", label: "Non-vegetarian" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "jain", label: "Jain" },
  { value: "vegan", label: "Vegan" },
  { value: "halal", label: "Halal" },
  { value: "kosher", label: "Kosher" },
]);

export const FOOD_ADVENTURE = optionsFor<ValueOf<"food_adventure">>()([
  {
    value: "familiar",
    label: "Familiar food",
    description: "What we know we like",
  },
  { value: "some_local", label: "Some local", description: "Try a few things" },
  {
    value: "street_food",
    label: "Street food lover",
    description: "Bring it on",
  },
]);

export const ACCESSIBILITY = optionsFor<
  ValueOf<"accessibility">["needs"] extends readonly (infer N)[] | undefined
    ? N & string
    : never
>()([
  { value: "wheelchair", label: "Wheelchair access" },
  { value: "limited_walking", label: "Limited walking" },
  { value: "stroller", label: "Stroller-friendly" },
  { value: "other", label: "Something else" },
]);

export const CROWD_TOLERANCE = optionsFor<ValueOf<"crowd_tolerance">>()([
  { value: "avoid", label: "Avoid crowds" },
  { value: "dont_mind", label: "Don't mind" },
]);

export const WEATHER_AVOID = optionsFor<ValueOf<"weather_preference">>()([
  { value: "rain", label: "Avoid rain" },
  { value: "heat", label: "Avoid heat" },
  { value: "cold", label: "Avoid cold" },
]);

export const OCCASION_KIND = optionsFor<
  ValueOf<"special_occasions"> extends { kind: infer K } ? K & string : never
>()([
  { value: "birthday", label: "Birthday" },
  { value: "anniversary", label: "Anniversary" },
  { value: "other", label: "Other" },
]);

export const YES_NO = [
  { value: "yes", label: "Yes" },
  { value: "no", label: "No" },
] as const;

/** Look up an option's label, e.g. for the review screen. */
export function labelOf(
  options: readonly ChoiceOption<string>[],
  value: string,
): string {
  return options.find((option) => option.value === value)?.label ?? value;
}
