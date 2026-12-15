"""Shape and range rules of RawAnswers (what Pydantic rejects with 422)."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas.trip_input import ALL_QUESTIONS, ESSENTIAL_QUESTIONS, Answers, RawAnswers
from tests.factories import BANGKOK, DELHI, MANALI, raw_answers_dict


def _errors(payload: dict[str, Any]) -> list[tuple[tuple[str | int, ...], str]]:
    with pytest.raises(ValidationError) as exc_info:
        RawAnswers.model_validate(payload)
    return [(err["loc"], err["type"]) for err in exc_info.value.errors()]


def test_family_trip_is_valid() -> None:
    raw = RawAnswers.model_validate(raw_answers_dict())
    assert raw.answers.travellers is not None
    assert raw.answers.travellers.child_ages == [7]


def test_question_ids_match_answer_fields_and_essentials_are_questions() -> None:
    assert set(ALL_QUESTIONS) == set(Answers.model_fields)
    assert set(ALL_QUESTIONS) >= ESSENTIAL_QUESTIONS


def test_unknown_keys_are_rejected() -> None:
    payload = raw_answers_dict()
    payload["answers"]["favourite_colour"] = "teal"

    assert (("answers", "favourite_colour"), "extra_forbidden") in _errors(payload)


def test_strings_are_trimmed() -> None:
    raw = RawAnswers.model_validate(raw_answers_dict(anything_else="  quiet places please  "))
    assert raw.answers.anything_else == "quiet places please"


@pytest.mark.parametrize(
    ("override", "expected_loc"),
    [
        ({"mood": ["calm", "romantic", "rustic", "playful"]}, ("answers", "mood")),
        ({"mood": ["calm", "calm"]}, ("answers", "mood")),
        ({"mood": []}, ("answers", "mood")),
        ({"anything_else": "x" * 1001}, ("answers", "anything_else")),
        ({"budget": {"amount": 0, "currency": "INR"}}, ("answers", "budget", "amount")),
        ({"budget": {"amount": 5000, "currency": "BTC"}}, ("answers", "budget", "currency")),
        ({"pace": "frantic"}, ("answers", "pace")),
        ({"nationality": "india"}, ("answers", "nationality")),
        ({"spend_priority": ["stay", "food"]}, ("answers", "spend_priority")),
    ],
)
def test_out_of_range_answers_are_rejected(
    override: dict[str, Any], expected_loc: tuple[str, ...]
) -> None:
    locs = [loc for loc, _ in _errors(raw_answers_dict(**override))]
    assert any(loc[: len(expected_loc)] == expected_loc for loc in locs), locs


@pytest.mark.parametrize(
    ("travellers", "message"),
    [
        ({"adults": 0, "children": 0, "child_ages": [], "seniors": 0}, "between 1 and 20"),
        ({"adults": 15, "children": 0, "child_ages": [], "seniors": 6}, "between 1 and 20"),
        ({"adults": 2, "children": 2, "child_ages": [7], "seniors": 0}, "one age for each child"),
        (
            {"adults": 2, "children": 1, "child_ages": [18], "seniors": 0},
            "less than or equal to 17",
        ),
    ],
)
def test_traveller_rules(travellers: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        RawAnswers.model_validate(raw_answers_dict(travellers=travellers))


def test_dates_must_be_in_order_and_at_most_30_days() -> None:
    backwards = {"kind": "exact", "start": "2027-03-10", "end": "2027-03-01"}
    too_long = {"kind": "exact", "start": "2027-03-01", "end": "2027-04-15"}

    with pytest.raises(ValidationError, match="on or after the start date"):
        RawAnswers.model_validate(raw_answers_dict(dates=backwards))
    with pytest.raises(ValidationError, match="at most 30 days"):
        RawAnswers.model_validate(raw_answers_dict(dates=too_long))


def test_flexible_dates_need_a_valid_month() -> None:
    ok = RawAnswers.model_validate(
        raw_answers_dict(dates={"kind": "flexible", "month": "2027-03", "num_days": 5})
    )
    assert ok.answers.dates is not None

    bad = {"kind": "flexible", "month": "2027-13", "num_days": 5}
    assert any(loc[:2] == ("answers", "dates") for loc, _ in _errors(raw_answers_dict(dates=bad)))


def test_destination_kinds() -> None:
    suggest = RawAnswers.model_validate(raw_answers_dict(destination={"kind": "suggest"}))
    shortlist = RawAnswers.model_validate(
        raw_answers_dict(destination={"kind": "shortlist", "places": [MANALI, BANGKOK]})
    )
    assert suggest.answers.destination is not None
    assert shortlist.answers.destination is not None

    with pytest.raises(ValidationError, match="must be different"):
        RawAnswers.model_validate(
            raw_answers_dict(destination={"kind": "shortlist", "places": [MANALI, MANALI]})
        )
    with pytest.raises(ValidationError):
        RawAnswers.model_validate(
            raw_answers_dict(
                destination={"kind": "shortlist", "places": [MANALI, DELHI, BANGKOK, MANALI]}
            )
        )


def test_essential_questions_cannot_be_skipped_or_surprise() -> None:
    skipped = raw_answers_dict()
    skipped["skipped"] = ["pace"]
    surprise = raw_answers_dict()
    surprise["surprise_me"] = ["destination"]

    with pytest.raises(ValidationError, match="skipped can't include essential"):
        RawAnswers.model_validate(skipped)
    with pytest.raises(ValidationError, match="surprise_me can't include essential"):
        RawAnswers.model_validate(surprise)


def test_question_cannot_be_both_skipped_and_surprise() -> None:
    payload = raw_answers_dict()
    payload["skipped"] = ["diet"]
    payload["surprise_me"] = ["diet"]

    with pytest.raises(ValidationError, match="both skipped and 'surprise me'"):
        RawAnswers.model_validate(payload)
