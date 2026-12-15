"""Is a set of answers complete enough to save as a trip?

Shape and ranges are already checked by `RawAnswers` (Pydantic). These are the business
rules on top: every essential question answered, and dates not in the past. `today` is a
parameter so tests don't depend on the real date.
"""

from dataclasses import asdict, dataclass
from datetime import date

from app.core.errors import AppError
from app.schemas.trip_input import (
    ALL_QUESTIONS,
    ESSENTIAL_QUESTIONS,
    ExactDates,
    FlexibleDates,
    RawAnswers,
)

# How far ahead a trip may start (keeps junk dates out; Assumption, easy to change).
MAX_MONTHS_AHEAD = 24


@dataclass(frozen=True)
class AnswerProblem:
    loc: list[str | int]
    msg: str
    type: str


class AnswersIncompleteError(AppError):
    status_code = 422
    title = "Answers incomplete"

    def __init__(self, problems: list[AnswerProblem]) -> None:
        super().__init__(
            "Some answers are missing or not valid yet.",
            errors=[asdict(problem) for problem in problems],
        )


def _months_between(earlier: date, later: date) -> int:
    return (later.year - earlier.year) * 12 + (later.month - earlier.month)


def _date_problems(raw: RawAnswers, today: date) -> list[AnswerProblem]:
    dates = raw.answers.dates
    loc: list[str | int] = ["answers", "dates"]
    if isinstance(dates, ExactDates):
        if dates.start < today:
            return [AnswerProblem(loc, "The trip can't start in the past.", "date_in_past")]
        if _months_between(today, dates.start) > MAX_MONTHS_AHEAD:
            return [AnswerProblem(loc, "Pick dates within the next 2 years.", "date_too_far")]
    if isinstance(dates, FlexibleDates):
        year, month = (int(part) for part in dates.month.split("-"))
        months_ahead = _months_between(today, date(year, month, 1))
        if months_ahead < 0:
            return [AnswerProblem(loc, "Pick a month that hasn't passed.", "date_in_past")]
        if months_ahead > MAX_MONTHS_AHEAD:
            return [AnswerProblem(loc, "Pick a month within the next 2 years.", "date_too_far")]
    return []


def find_problems(raw: RawAnswers, today: date) -> list[AnswerProblem]:
    """All reasons these answers can't be saved yet, in question order (empty = OK)."""
    answers = raw.answers
    problems = [
        AnswerProblem(["answers", question], "Please answer this question.", "missing")
        for question in ALL_QUESTIONS
        if question in ESSENTIAL_QUESTIONS and getattr(answers, question) is None
    ]
    if answers.aim is not None and answers.aim.value == "other" and not answers.aim.other_text:
        problems.append(
            AnswerProblem(
                ["answers", "aim", "other_text"], "Tell us the aim in a few words.", "missing"
            )
        )
    problems.extend(_date_problems(raw, today))
    return problems


def ensure_ready_to_save(raw: RawAnswers, today: date) -> None:
    """Raise AnswersIncompleteError (422) listing every problem, or return if all is well."""
    problems = find_problems(raw, today)
    if problems:
        raise AnswersIncompleteError(problems)
