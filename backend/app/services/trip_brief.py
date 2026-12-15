"""Derive the TripBrief from saved answers (PRD §5.4). Pure: no I/O, no clock.

The adjustment rules (pace caps, walking limits, defaults) are Assumptions chosen for the
MVP. They live together here so they're easy to find, test and tune.
Precondition: the answers passed `answer_checks.ensure_ready_to_save`.
"""

from collections.abc import Sequence
from datetime import date
from typing import Final

from app.schemas.trip_brief import (
    BriefBudget,
    BriefDates,
    BriefFood,
    BriefPace,
    BriefStay,
    BriefTransport,
    BriefTravellers,
    TripBrief,
)
from app.schemas.trip_input import (
    ALL_QUESTIONS,
    ESSENTIAL_QUESTIONS,
    Answers,
    DayRhythm,
    Destination,
    ExactDates,
    Pace,
    PlaceRef,
    QuestionId,
    RawAnswers,
    Shortlist,
    SinglePlace,
    Travellers,
)

# --- Tunable rules (Assumptions) -----------------------------------------------------------

PACE_ORDER: Final[dict[Pace, int]] = {"relaxed": 0, "balanced": 1, "packed": 2}
MAX_BLOCKS_PER_DAY: Final[dict[Pace, int]] = {"relaxed": 3, "balanced": 4, "packed": 6}
WALKING_KM_PER_DAY: Final[dict[Pace, float]] = {"relaxed": 5.0, "balanced": 8.0, "packed": 12.0}
MAX_TRAVEL_MINUTES: Final[dict[str, int | None]] = {
    "1h": 60,
    "2h": 120,
    "4h": 240,
    "no_limit": None,
}
FLEXIBILITY_PCT: Final[dict[str, int]] = {"strict": 0, "plus_10": 10, "plus_25": 25}
SHORT_TRIP_DAYS: Final = 4  # up to this many days, default to staying in one place
YOUNG_CHILD_AGE: Final = 6
MOUNTAIN_TAGS: Final = frozenset({"mountain", "hill_station", "high_altitude"})

# Defaults for questions that weren't asked (Quick mode) or were skipped.
DEFAULT_COVERS: Final = ["travel_to_destination", "local_transport", "stays", "food", "activities"]
DEFAULT_SPEND_PRIORITY: Final = ["experiences", "stay", "food", "transit_comfort"]


class IncompleteAnswersError(ValueError):
    """Raised if derive_trip_brief is called before the answers were checked."""


def _missing(question: QuestionId) -> IncompleteAnswersError:
    return IncompleteAnswersError(f"essential answer missing: {question}")


def _required[T](value: T | None, question: QuestionId) -> T:
    """For plain types. Union-typed answers use `if x is None: raise _missing(...)` instead,
    which mypy narrows precisely (it would widen a union passed through this generic)."""
    if value is None:
        raise _missing(question)
    return value


# --- Small derivations ---------------------------------------------------------------------


def months_spanned(start: date, end: date) -> list[str]:
    """Every "YYYY-MM" from start to end, inclusive: 30 Jan to 2 Feb gives 2 months."""
    months: list[str] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def derive_dates(answers: Answers) -> BriefDates:
    dates = answers.dates
    if dates is None:
        raise _missing("dates")
    if isinstance(dates, ExactDates):
        return BriefDates(
            kind="exact",
            start=dates.start,
            end=dates.end,
            num_days=(dates.end - dates.start).days + 1,
            travel_months=months_spanned(dates.start, dates.end),
        )
    return BriefDates(
        kind="flexible", month=dates.month, num_days=dates.num_days, travel_months=[dates.month]
    )


def destination_places(destination: Destination) -> list[PlaceRef]:
    if isinstance(destination, SinglePlace):
        return [destination.place]
    if isinstance(destination, Shortlist):
        return destination.places
    return []  # "suggest for me": not chosen yet


def is_international(destination: Destination, starting_city: PlaceRef) -> bool | None:
    places = destination_places(destination)
    if not places:
        return None
    return any(place.country_code != starting_city.country_code for place in places)


def is_mountain_trip(destination: Destination) -> bool:
    return any(MOUNTAIN_TAGS & set(place.tags) for place in destination_places(destination))


def _slower(a: Pace, b: Pace) -> Pace:
    return a if PACE_ORDER[a] <= PACE_ORDER[b] else b


def derive_pace(
    requested: Pace, travellers: Travellers, fitness: str | None, needs: Sequence[str]
) -> tuple[BriefPace, list[str]]:
    """Cap the pace and walking for who's travelling. Returns the pace and notes explaining it."""
    notes: list[str] = []

    pace_caps: list[tuple[Pace, str]] = []
    if travellers.children:
        pace_caps.append(("balanced", "you're travelling with children"))
    if travellers.seniors:
        pace_caps.append(("balanced", "seniors are travelling with you"))
    if fitness == "low":
        pace_caps.append(("relaxed", "you said your fitness level is low"))
    if {"wheelchair", "limited_walking"} & set(needs):
        pace_caps.append(("relaxed", "of the accessibility needs you shared"))

    effective = requested
    pace_reason = ""
    for cap, reason in pace_caps:
        if PACE_ORDER[cap] < PACE_ORDER[effective]:
            effective, pace_reason = cap, reason
    if effective != requested:
        notes.append(f"Pace set to {effective} instead of {requested}, because {pace_reason}.")

    base_km = WALKING_KM_PER_DAY[effective]
    walking_caps: list[tuple[float, str]] = []
    if any(age < YOUNG_CHILD_AGE for age in travellers.child_ages):
        walking_caps.append((4.0, "you're travelling with young children"))
    if "stroller" in needs:
        walking_caps.append((4.0, "you'll have a stroller"))
    if travellers.seniors:
        walking_caps.append((4.0, "seniors are travelling with you"))
    if "limited_walking" in needs:
        walking_caps.append((2.0, "you said walking is limited"))
    if "wheelchair" in needs:
        walking_caps.append((1.0, "we'll look for step-free routes for a wheelchair"))

    walking_km, walking_reason = base_km, ""
    for cap_km, reason in walking_caps:
        if cap_km < walking_km:
            walking_km, walking_reason = cap_km, reason
    if walking_km < base_km:
        notes.append(f"Walking kept to about {walking_km:g} km a day, because {walking_reason}.")

    pace = BriefPace(
        requested=requested,
        effective=effective,
        max_blocks_per_day=MAX_BLOCKS_PER_DAY[effective],
        daily_walking_cap_km=walking_km,
    )
    return pace, notes


def inferred_questions(raw: RawAnswers) -> list[QuestionId]:
    """Non-essential questions without an answer and not "Surprise me": we used a default."""
    surprise = set(raw.surprise_me)
    return [
        question
        for question in ALL_QUESTIONS
        if question not in ESSENTIAL_QUESTIONS
        and question not in surprise
        and getattr(raw.answers, question) is None
    ]


# --- The whole brief -----------------------------------------------------------------------


def derive_trip_brief(raw: RawAnswers) -> TripBrief:
    a = raw.answers
    destination = a.destination
    if destination is None:
        raise _missing("destination")
    starting_city = _required(a.starting_city, "starting_city")
    travellers = _required(a.travellers, "travellers")
    budget = _required(a.budget, "budget")
    aim = _required(a.aim, "aim")
    dates = derive_dates(a)
    total = travellers.adults + travellers.children + travellers.seniors

    needs = list(a.accessibility.needs) if a.accessibility else []
    fitness = a.fitness or "moderate"
    pace, notes = derive_pace(_required(a.pace, "pace"), travellers, a.fitness, needs)

    altitude_comfort = a.altitude_comfort
    if altitude_comfort is None and is_mountain_trip(destination):
        altitude_comfort = "unsure"  # be careful with altitude unless told otherwise

    default_changes = "one_base" if dates.num_days <= SHORT_TRIP_DAYS else "ok_to_move"
    flexibility = a.budget_flexibility or "plus_10"
    must = a.must_do_avoid

    return TripBrief(
        mode=raw.mode,
        destination=destination,
        starting_city=starting_city,
        international=is_international(destination, starting_city),
        dates=dates,
        travellers=BriefTravellers(
            adults=travellers.adults,
            children=travellers.children,
            child_ages=list(travellers.child_ages),
            seniors=travellers.seniors,
            total=total,
        ),
        group_type=_required(a.group_type, "group_type"),
        aim=aim.value,
        aim_other=aim.other_text,
        moods=list(_required(a.mood, "mood")),
        trip_types=list(_required(a.trip_type, "trip_type")),
        activities=list(_required(a.activities, "activities")),
        budget=BriefBudget(
            amount=budget.amount,
            currency=budget.currency,
            covers=list(a.budget_covers or DEFAULT_COVERS),
            flexibility=flexibility,
            flexibility_pct=FLEXIBILITY_PCT[flexibility],
            spend_priority=list(a.spend_priority or DEFAULT_SPEND_PRIORITY),
            per_person_per_day=round(budget.amount / total / dates.num_days),
        ),
        pace=pace,
        day_rhythm=a.day_rhythm or DayRhythm(),
        transport=BriefTransport(
            getting_there=a.getting_there or "no_preference",
            getting_around=list(a.getting_around or ["cabs", "walking"]),
            max_travel_minutes_per_day=MAX_TRAVEL_MINUTES[a.max_travel_time or "4h"],
            max_driving_hours_per_day=(
                a.driving_comfort.max_hours_per_day if a.driving_comfort else None
            ),
        ),
        stay=BriefStay(
            types=list(a.stay_type or []),
            comfort_level=a.comfort_level or "mid",
            amenities=list(a.amenities or []),
            locations=list(a.stay_location or []),
            changes=a.stay_changes or default_changes,
        ),
        must_do=list(must.must_do) if must else [],
        must_avoid=list(must.must_avoid) if must else [],
        fitness=fitness,
        altitude_comfort=altitude_comfort,
        swimming=a.swimming,
        food=BriefFood(
            diet=a.diet or "no_preference",
            adventurousness=a.food_adventure or "some_local",
            allergies=a.allergies or None,
        ),
        accessibility_needs=needs,
        accessibility_other=a.accessibility.other_text if a.accessibility else None,
        crowd_tolerance=a.crowd_tolerance or "dont_mind",
        weather_avoid=list(a.weather_preference or []),
        nationality=a.nationality,
        special_occasions=list(a.special_occasions or []),
        prefers_low_impact=bool(a.sustainability),
        anything_else=a.anything_else or None,
        inferred_fields=inferred_questions(raw),
        open_preferences=list(raw.surprise_me),
        notes=notes,
    )
