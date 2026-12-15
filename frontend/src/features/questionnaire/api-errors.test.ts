import { expect, it } from "vitest";

import { problemsByQuestion } from "./api-errors";

it("maps our checks and FastAPI validation errors to questions", () => {
  const result = problemsByQuestion({
    title: "Answers incomplete",
    status: 422,
    errors: [
      {
        loc: ["answers", "budget"],
        msg: "Please answer this question.",
        type: "missing",
      },
      {
        loc: ["body", "answers", "mood"],
        msg: "Value error, items must be unique",
        type: "value_error",
      },
      {
        loc: ["body", "mode"],
        msg: "Input should be 'quick' or 'deep'",
        type: "literal_error",
      },
      { loc: ["answers", "shoe_size"], msg: "nope", type: "x" },
    ],
  });
  expect(result).toEqual({
    budget: "Please answer this question.",
    mood: "items must be unique",
  });
});

it("handles a problem without field errors", () => {
  expect(problemsByQuestion({ title: "Server error", status: 500 })).toEqual(
    {},
  );
  expect(problemsByQuestion(undefined)).toEqual({});
});
