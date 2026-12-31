"""Put the solved skeleton and the composed text together into a TripPlan (PRD §7).

Everything structural (blocks, times, place IDs, costs of scheduled places, totals, match
score) comes from code; only words and a few estimates come from the model.

Money (all estimates, in the brief's currency):
- activities and meals: the scored per-person cost of each scheduled place x travellers;
  a meal break without a restaurant costs the median scored meal;
- stays: the model's price per night for the group x nights (num_days - 1 in total);
- local transport, intercity transport and extras: the model's whole-trip estimates.
"""

import hashlib
import statistics
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote

from app.schemas.pipeline import DayText, StayNote, TripText
from app.schemas.plan import (
    Block,
    Booking,
    BudgetCategory,
    CategoryCost,
    Checklists,
    Day,
    DayCost,
    FoodGuideItem,
    Logistics,
    MatchScore,
    PackingItem,
    PlaceInfo,
    PlaceLink,
    PlanBudget,
    PlanMeta,
    PoolItem,
    PreTripTask,
    Range,
    Risk,
    SolverInfo,
    Stay,
    Summary,
    Travel,
    TripPlan,
    Validation,
)
from app.schemas.trip_brief import TripBrief
from app.services.critics.altitude import high_bases
from app.services.planner.compose import block_refs, meal_place_refs
from app.services.planner.context import Skeleton, SolvedDay

MAPS_URL = "https://www.google.com/maps/search/?api=1&query={query}&query_place_id={place_id}"


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def maps_url(label: str, place_id: str) -> str:
    """Google's documented Maps URL: opens the place by ID; `query` is the fallback text."""
    return MAPS_URL.format(query=quote(label), place_id=quote(place_id))


def brief_hash(brief: TripBrief) -> str:
    return hashlib.sha256(brief.model_dump_json().encode()).hexdigest()


def travellers_summary(brief: TripBrief) -> str:
    people = brief.travellers
    parts = [f"{people.adults} adult{'s' if people.adults != 1 else ''}"]
    if people.children:
        ages = ", ".join(str(age) for age in people.child_ages)
        parts.append(f"{people.children} child{'ren' if people.children != 1 else ''} ({ages})")
    if people.seniors:
        parts.append(f"{people.seniors} senior{'s' if people.seniors != 1 else ''}")
    return ", ".join(parts)


def _median_meal(skeleton: Skeleton) -> Range:
    meals = [c for c in skeleton.candidates.values() if c.purpose == "meal"]
    if not meals:
        return Range(low=0, high=0)
    return Range(
        low=round(statistics.median(c.cost_low for c in meals)),
        high=round(statistics.median(c.cost_high for c in meals)),
    )


def build_day(day: SolvedDay, text: DayText, skeleton: Skeleton, meal_break_cost: Range) -> Day:
    texts = {block.ref: block for block in text.blocks}
    blocks: list[Block] = []
    intensities: list[int] = []
    for ref, visit in block_refs(day).items():
        words = texts[ref]
        candidate = skeleton.candidates.get(visit.place_id or "")
        if candidate is not None and visit.kind == "activity":
            intensities.append(candidate.intensity)
        cost = (
            Range(low=candidate.cost_low, high=candidate.cost_high)
            if candidate
            else meal_break_cost
        )
        travel = None
        if visit.travel_to_next_minutes:
            travel = Travel(
                duration_min=visit.travel_to_next_minutes, distance_km=visit.travel_to_next_km
            )
        blocks.append(
            Block(
                id=f"d{day.day_number}-{ref}",
                type="meal" if visit.kind in ("meal", "meal_break") else "activity",
                start_time=clock(visit.start),
                end_time=clock(visit.end),
                title=words.title,
                description=words.description,
                tip=words.tip,
                place_id=visit.place_id,
                cost=cost,
                booking=Booking(needed=words.booking_needed, tip=words.booking_tip),
                match_reasons=candidate.match_reasons if candidate else [],
                preference_score=candidate.preference_score if candidate else None,
                intensity=candidate.intensity if candidate else None,
                travel_to_next=travel,
            )
        )
    return Day(
        day_number=day.day_number,
        date=day.date,
        theme=day.theme,
        area=text.area,
        intensity=max(1, round(statistics.mean(intensities))) if intensities else 1,
        rest_day=day.rest_day,
        blocks=blocks,
    )


def nights_per_base(skeleton: Skeleton) -> dict[int, list[int]]:
    """Each day's night is spent at that day's base, except the last day (going home)."""
    nights: dict[int, list[int]] = {}
    for day in skeleton.days[:-1]:
        nights.setdefault(day.base_number, []).append(day.day_number)
    return nights


def build_stays(skeleton: Skeleton, brief: TripBrief, trip: TripText) -> list[Stay]:
    notes: Mapping[int, StayNote] = {note.base: note for note in trip.stay_notes}
    nights = nights_per_base(skeleton)
    stays = []
    for choice in skeleton.stays:
        note = notes.get(choice.base_number)
        low = note.price_per_night_low if note else 0
        stays.append(
            Stay(
                id=f"stay-{choice.base_number}",
                name=note.title if note else f"A stay in {choice.area}",
                place_id=choice.stay.place_id if choice.stay else None,
                area=choice.area,
                type=(choice.stay.primary_type or "lodging") if choice.stay else "any",
                comfort_level=brief.stay.comfort_level,
                price_per_night=Range(
                    low=low, high=max(low, note.price_per_night_high if note else 0)
                ),
                nights=nights.get(choice.base_number, []),
                why_recommended=note.why_recommended if note else "",
                match_reasons=[f"comfort:{brief.stay.comfort_level}"],
                tradeoffs=list(note.tradeoffs) if note else [],
                search_links=[maps_url(f"hotels in {choice.area}", choice.stay.place_id)]
                if choice.stay
                else [],
            )
        )
    return stays


def build_budget(
    brief: TripBrief, days: list[Day], stays: list[Stay], trip: TripText
) -> PlanBudget:
    people = brief.travellers.total
    num_days = len(days)

    def per_type(day: Day, kind: str) -> Range:
        blocks = [b for b in day.blocks if b.type == kind]
        return Range(
            low=sum(b.cost.low for b in blocks) * people,
            high=sum(b.cost.high for b in blocks) * people,
        )

    stay_by_night = {night: stay.price_per_night for stay in stays for night in stay.nights}
    costs = trip.costs
    local = Range(
        low=costs.local_transport_low,
        high=max(costs.local_transport_low, costs.local_transport_high),
    )
    categories: dict[BudgetCategory, Range] = {
        "stay": Range(
            low=sum(s.price_per_night.low * len(s.nights) for s in stays),
            high=sum(s.price_per_night.high * len(s.nights) for s in stays),
        ),
        "food": Range(
            low=sum(per_type(d, "meal").low for d in days),
            high=sum(per_type(d, "meal").high for d in days),
        ),
        "activities": Range(
            low=sum(per_type(d, "activity").low for d in days),
            high=sum(per_type(d, "activity").high for d in days),
        ),
        "local_transport": local,
        "intercity_transport": Range(
            low=costs.intercity_low, high=max(costs.intercity_low, costs.intercity_high)
        ),
        "misc": Range(low=costs.misc_low, high=max(costs.misc_low, costs.misc_high)),
    }
    by_day = []
    for day in days:
        night = stay_by_night.get(day.day_number, Range(low=0, high=0))
        meal, act = per_type(day, "meal"), per_type(day, "activity")
        by_day.append(
            DayCost(
                day_number=day.day_number,
                low=meal.low + act.low + night.low + local.low // num_days,
                high=meal.high + act.high + night.high + local.high // num_days,
            )
        )
    return PlanBudget(
        currency=brief.budget.currency,
        user_budget_total=brief.budget.amount,
        flexibility_pct=brief.budget.flexibility_pct,
        estimated_total=Range(
            low=sum(r.low for r in categories.values()),
            high=sum(r.high for r in categories.values()),
        ),
        by_category=[
            CategoryCost(category=k, low=r.low, high=r.high) for k, r in categories.items()
        ],
        by_day=by_day,
        assumptions=[
            f"Activity and meal prices are per-person estimates x {people} travellers.",
            f"Stays: {num_days - 1} nights at the estimated price per night for your group.",
            "Daily totals leave out travel to and from the destination and extras.",
            *_travel_note(brief, costs.intercity_high),
            *trip.budget_assumptions,
        ],
        savings_tips=list(trip.savings_tips),
    )


def _travel_note(brief: TripBrief, intercity_high: int) -> list[str]:
    """Say so plainly when travel to the destination isn't in the total."""
    if intercity_high > 0:
        return []
    return [f"Travel to and from {brief.starting_city.name} isn't included in this estimate."]


def match_score(brief: TripBrief, days: list[Day], budget: PlanBudget) -> MatchScore:
    scores = [b.preference_score for d in days for b in d.blocks if b.preference_score is not None]
    activity_scores = [
        b.preference_score
        for d in days
        for b in d.blocks
        if b.type == "activity" and b.preference_score is not None
    ]
    meals = [b for d in days for b in d.blocks if b.type == "meal"]
    with_place = sum(1 for b in meals if b.place_id)
    limit = budget.user_budget_total * (100 + budget.flexibility_pct) / 100
    over = max(0.0, budget.estimated_total.high - limit) / max(limit, 1)
    stops = [sum(1 for b in d.blocks if b.type == "activity") for d in days]
    pace_gap = statistics.mean(max(0, s - brief.pace.max_blocks_per_day) for s in stops)
    breakdown = {
        "mood": round(100 * statistics.mean(scores)) if scores else 50,
        "activities": round(100 * statistics.mean(activity_scores)) if activity_scores else 50,
        "food": round(100 * with_place / len(meals)) if meals else 50,
        "budget": max(0, round(100 * (1 - over))),
        "pace": max(0, round(100 - 25 * pace_gap)),
    }
    return MatchScore(overall=round(statistics.mean(breakdown.values())), breakdown=breakdown)


def solver_info(skeleton: Skeleton) -> SolverInfo:
    statuses = {day.schedule.status for day in skeleton.days}
    status: Literal["optimal", "feasible", "relaxed"] = (
        "relaxed" if "relaxed" in statuses else "feasible" if "feasible" in statuses else "optimal"
    )
    return SolverInfo(
        status=status,
        runtime_ms=sum(day.schedule.runtime_ms for day in skeleton.days),
        relaxed_constraints=[r.reason for day in skeleton.days for r in day.schedule.relaxed],
    )


def assemble_plan(
    brief: TripBrief,
    skeleton: Skeleton,
    day_texts: list[DayText],
    trip: TripText,
    *,
    models: Mapping[str, str],
    prompt_versions: Mapping[str, str],
    now: datetime | None = None,
) -> TripPlan:
    meal_break_cost = _median_meal(skeleton)
    days = [
        build_day(day, text, skeleton, meal_break_cost)
        for day, text in zip(skeleton.days, day_texts, strict=True)
    ]
    stays = build_stays(skeleton, brief, trip)
    budget = build_budget(brief, days, stays, trip)
    scheduled = {b.place_id for d in days for b in d.blocks if b.place_id}

    places: dict[str, PlaceInfo] = {}
    for day in days:
        for block in day.blocks:
            if block.place_id:
                places[block.place_id] = PlaceInfo(
                    maps_url=maps_url(block.title, block.place_id),
                    enrichment_tags=skeleton.candidates[block.place_id].enrichment,
                )
    for stay in stays:
        if stay.place_id:
            places[stay.place_id] = PlaceInfo(maps_url=maps_url(stay.name, stay.place_id))

    meal_refs = meal_place_refs(skeleton)
    food_guide = [
        FoodGuideItem(
            id=f"food-{i}",
            name=entry.name,
            place_id=meal_refs.get(entry.ref or ""),
            cuisine=entry.cuisine,
            dietary_fit=list(entry.dietary_fit),
            price_band=entry.price_band,
            must_try=list(entry.must_try),
        )
        for i, entry in enumerate(trip.food_guide, start=1)
    ]
    risks = [
        Risk(type=r.type, description=r.description, mitigation=r.mitigation) for r in trip.risks
    ]
    destination = skeleton.destination
    if high_bases(skeleton.strategy, destination.name, destination.tags) and not any(
        r.type == "altitude" for r in risks
    ):
        risks.append(
            Risk(
                type="altitude",
                description="You'll sleep at high altitude (2,750 m or more).",
                mitigation=(
                    "Your first day there is a rest day. Go up slowly, drink water, avoid "
                    "alcohol, and descend if you feel unwell. General guidance, not medical "
                    "advice: check with a doctor before the trip."
                ),
            )
        )
    first, last = skeleton.days[0].date, skeleton.days[-1].date
    pool = [
        PoolItem(
            place_id=c.record.place_id,
            purpose="meal" if c.purpose == "meal" else "activity",
            preference_score=c.preference_score,
            est_duration_min=c.visit_minutes,
            intensity=c.intensity,
            cost=Range(low=c.cost_low, high=c.cost_high),
            match_reasons=c.match_reasons,
            scheduled=c.record.place_id in scheduled,
        )
        for c in skeleton.candidates.values()
        if c.purpose != "stay"
    ]
    return TripPlan(
        meta=PlanMeta(
            plan_version=0,  # set when saved (P8)
            generated_at=now or datetime.now(UTC),
            model_main=models["main"],
            model_fast=models["fast"],
            prompt_versions=dict(prompt_versions),
            trip_brief_hash=brief_hash(brief),
            solver=solver_info(skeleton),
        ),
        summary=Summary(
            title=trip.title,
            tagline=trip.tagline,
            destination=PlaceLink(
                name=destination.name,
                country_code=destination.country_code,
                place_id=destination.place_id,
            ),
            start_date=first,
            end_date=last,
            num_days=len(days),
            travellers_summary=travellers_summary(brief),
            mood_tags=list(brief.moods),
            trip_type_tags=list(brief.trip_types),
            why_this_plan=trip.why_this_plan,
            match_score=match_score(brief, days, budget),
        ),
        budget=budget,
        days=days,
        stays=stays,
        places=places,
        candidate_pool=pool,
        food_guide=food_guide,
        logistics=Logistics(
            getting_there=list(trip.getting_there),
            getting_around=list(trip.getting_around),
            local_tips=list(trip.local_tips),
            safety_notes=list(trip.safety_notes),
            connectivity=trip.connectivity,
            money_tips=list(trip.money_tips),
        ),
        checklists=Checklists(
            packing=[
                PackingItem(item=p.item, category=p.category, reason=p.reason) for p in trip.packing
            ],
            pre_trip=[
                PreTripTask(task=t.task, due_days_before=t.due_days_before) for t in trip.pre_trip
            ],
            documents=list(trip.documents),
        ),
        risks=risks,
        validation=Validation(passed=False, warnings=[]),  # set by the critics (P6)
    )
