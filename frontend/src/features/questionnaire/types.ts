import type { Schemas } from "@/lib/api/client";

/** Generated from the backend's Pydantic models (pnpm gen:api). Never hand-write these. */
export type Answers = Schemas["Answers"];
export type RawAnswers = Schemas["RawAnswers"];
export type TripBrief = Schemas["TripBrief"];
export type PlaceRef = Schemas["PlaceRef"];

/** Question IDs = the answer field names, so they can't drift from the backend. */
export type QuestionId = keyof Answers;
export type Mode = RawAnswers["mode"];

/** The allowed values of a single-choice answer, or of one item of a multi-choice answer. */
export type ValueOf<Q extends QuestionId> =
  NonNullable<Answers[Q]> extends readonly (infer Item)[]
    ? Item
    : NonNullable<Answers[Q]>;
