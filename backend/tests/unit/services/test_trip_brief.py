"""TripBrief derivation: defaults, derived fields and the pace/walking adjustment rules."""

from datetime import date
from typing import Any

import pytest

from app.services.trip_brief import (
    IncompleteAnswersError,
    derive_trip_brief,
    months_spanned,
)
from tests.factories import BANGKOK, DELHI, MANALI, raw_answers

COUPLE = {"adults": 2, "children": 0, "child_ages": [], "seniors": 0}


def test_family_trip_brief() -> None:
    brief = derive_trip_brief(raw_answers())

    assert brief.dates.num_days == 5
    assert brief.travellers.total == 3
    assert brief.budget.per_person_per_day == 6000  # 90,000 / 3 people / 5 days
    assert brief.international is False
    assert brief.altitude_comfort == "unsure"  # Manali is tagged mountain, not asked in Quick
    assert brief.season_context is None


def test_quick_mode_defaults_are_listed_as_inferred() -> None:
    brief = derive_trip_brief(raw_answers())

    assert brief.budget.flexibility == "plus_10"
    assert brief.budget.flexibility_pct == 10
    assert brief.transport.max_travel_minutes_per_day == 240
    assert brief.stay.comfort_level == "mid"
    assert brief.food.diet == "no_preference"
    assert "diet" in brief.inferred_fields
    assert "destination" not in brief.inferred_fields  # essentials are never inferred


def test_surprise_me_is_an_open_preference_not_an_inferred_one() -> None:
    raw = raw_answers()
    raw.surprise_me = ["stay_type"]

    brief = derive_trip_brief(raw)

    assert brief.open_preferences == ["stay_type"]
    assert "stay_type" not in brief.inferred_fields


def test_answered_deep_questions_are_used() -> None:
    brief = derive_trip_brief(
        raw_answers(
            mode="deep",
            diet="jain",
            budget_flexibility="strict",
            max_travel_time="no_limit",
            stay_changes="love_variety",
            driving_comfort={"max_hours_per_day": 5},
            must_do_avoid={"must_do": ["Rohtang Pass"], "must_avoid": ["malls"]},
        )
    )

    assert brief.food.diet == "jain"
    assert brief.budget.flexibility_pct == 0
    assert brief.transport.max_travel_minutes_per_day is None
    assert brief.transport.max_driving_hours_per_day == 5
    assert brief.stay.changes == "love_variety"
    assert brief.must_do == ["Rohtang Pass"]
    assert "diet" not in brief.inferred_fields


@pytest.mark.parametrize(
    ("overrides", "requested", "effective", "walking_km", "note_part"),
    [
        # Family with a 7-year-old asked for packed: capped at balanced.
        ({}, "packed", "balanced", 8.0, "travelling with children"),
        # Couple, packed: no change, no note.
        ({"travellers": COUPLE}, "packed", "packed", 12.0, None),
        # Seniors cap the pace and the walking.
        (
            {"travellers": {"adults": 1, "children": 0, "child_ages": [], "seniors": 2}},
            "packed",
            "balanced",
            4.0,
            "seniors are travelling with you",
        ),
        # Low fitness wins over children: relaxed.
        ({"fitness": "low"}, "packed", "relaxed", 5.0, "fitness level is low"),
        # Wheelchair: relaxed and about 1 km.
        (
            {"travellers": COUPLE, "accessibility": {"needs": ["wheelchair"]}},
            "balanced",
            "relaxed",
            1.0,
            "accessibility needs",
        ),
        # Toddler (age 3): walking capped at 4 km.
        (
            {"travellers": {"adults": 2, "children": 1, "child_ages": [3], "seniors": 0}},
            "balanced",
            "balanced",
            4.0,
            "young children",
        ),
        # A slower request than any cap stays as requested.
        ({"travellers": COUPLE}, "relaxed", "relaxed", 5.0, None),
    ],
)
def test_pace_and_walking_adjustments(
    overrides: dict[str, Any],
    requested: str,
    effective: str,
    walking_km: float,
    note_part: str | None,
) -> None:
    brief = derive_trip_brief(raw_answers(pace=requested, **overrides))

    assert brief.pace.requested == requested
    assert brief.pace.effective == effective
    assert brief.pace.max_blocks_per_day == {"relaxed": 3, "balanced": 4, "packed": 6}[effective]
    assert brief.pace.daily_walking_cap_km == walking_km
    if note_part is None:
        assert brief.notes == []
    else:
        assert any(note_part in note for note in brief.notes), brief.notes


def test_pace_note_reads_naturally() -> None:
    brief = derive_trip_brief(raw_answers())

    assert brief.notes[0] == (
        "Pace set to balanced instead of packed, because you're travelling with children."
    )


@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        ({"kind": "place", "place": MANALI}, False),
        ({"kind": "place", "place": BANGKOK}, True),
        ({"kind": "shortlist", "places": [MANALI, BANGKOK]}, True),
        ({"kind": "suggest"}, None),
    ],
)
def test_international(destination: dict[str, Any], expected: bool | None) -> None:
    assert derive_trip_brief(raw_answers(destination=destination)).international is expected


def test_non_mountain_trip_leaves_altitude_unknown() -> None:
    brief = derive_trip_brief(raw_answers(destination={"kind": "place", "place": DELHI}))
    assert brief.altitude_comfort is None


def test_flexible_dates() -> None:
    brief = derive_trip_brief(
        raw_answers(dates={"kind": "flexible", "month": "2027-03", "num_days": 3})
    )

    assert brief.dates.num_days == 3
    assert brief.dates.travel_months == ["2027-03"]
    assert brief.stay.changes == "one_base"  # short trip: stay in one place
    assert brief.budget.per_person_per_day == 10000


def test_long_trip_defaults_to_moving_bases() -> None:
    dates = {"kind": "exact", "start": "2027-03-01", "end": "2027-03-10"}
    assert derive_trip_brief(raw_answers(dates=dates)).stay.changes == "ok_to_move"


def test_months_spanned_crosses_years() -> None:
    assert months_spanned(date(2026, 12, 30), date(2027, 1, 2)) == ["2026-12", "2027-01"]
    assert months_spanned(date(2027, 3, 1), date(2027, 3, 31)) == ["2027-03"]


def test_missing_essential_raises() -> None:
    with pytest.raises(IncompleteAnswersError, match="pace"):
        derive_trip_brief(raw_answers(pace=None))
