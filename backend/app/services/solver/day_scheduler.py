"""Schedule one day: pick places, order them and set times (PRD §6 P4, D-009).

A tourist day is a routing problem for one "vehicle" (the travellers) that starts and ends
at the stay, may skip places (the "orienteering problem"), and must arrive inside time
windows (opening hours, meal times). OR-Tools' routing solver handles this:

- nodes: the start, every candidate, the end (meal places appear once per meal slot)
- dimensions: running totals along the route. "time" (clock time, with waiting allowed),
  "travel" (minutes on the road), "stops" (activities), "cost" (rupees per person)
- disjunctions: "visit this node or pay a penalty". The penalty grows with the place's
  preference score, so the solver keeps the places the traveller will like most.

Deterministic: the search stops after a fixed number of solutions, not after a time limit,
so the same input gives the same day (CLAUDE.md rule 5b). A wall-clock cap only protects
against pathological inputs.
"""

import itertools
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.services.solver.matrix import Located, build_matrices
from app.services.solver.models import (
    MINUTES_PER_DAY,
    Candidate,
    DayConstraints,
    DaySchedule,
    MealSlot,
    Relaxation,
    TravelModel,
    Visit,
    Window,
)
from app.services.solver.relaxation import RELAXATION_ORDER, Limits, RelaxationStep

# --- Tunable weights (Assumptions) ---------------------------------------------------------
# Skipping a place costs this many "travel minutes": a 0.5-score place is worth a detour of
# up to ~180 minutes; the stop and travel limits decide how many actually fit.
PENALTY_BASE = 30
PENALTY_PER_SCORE = 300
# Skipping a meal is so costly that it only happens when nothing else fits.
MEAL_PENALTY = 1_000_000
# A meal break placeholder (no restaurant known yet) assumes eating near the route.
MEAL_BREAK_TRAVEL_MINUTES = 10
# Objective cost of using a placeholder instead of a known restaurant.
MEAL_BREAK_EXTRA_COST = 30
# Measured on a 25-candidate day: 50 solutions reach the same quality as 300 in ~0.4 s
# (300 runs into the 2 s cap, which would also make results timing-dependent).
SOLUTION_LIMIT = 50
SAFETY_TIME_LIMIT_SECONDS = 2
UNLIMITED = 10**7
DEFAULT_TRAVEL = TravelModel()

NodeKind = Literal["start", "end", "activity", "meal", "meal_break"]


@dataclass(frozen=True)
class _Node:
    kind: NodeKind
    point: Located
    service: int  # minutes spent here
    windows: tuple[Window, ...]  # when the visit may START
    candidate: Candidate | None = None
    meal: MealSlot | None = None
    mandatory: bool = False
    penalty: int = 0


# --- Time windows ------------------------------------------------------------------------


def _intersect(a: Sequence[Window], b: Sequence[Window]) -> tuple[Window, ...]:
    result = []
    for a_lo, a_hi in a:
        for b_lo, b_hi in b:
            lo, hi = max(a_lo, b_lo), min(a_hi, b_hi)
            if lo <= hi:
                result.append((lo, hi))
    return tuple(sorted(result))


def start_windows(
    candidate: Candidate, service: int, day_start: int, day_end: int
) -> tuple[Window, ...]:
    """When a visit may start so that it begins and ends inside opening hours and the day."""
    opening = (
        candidate.open_windows if candidate.open_windows is not None else ((0, MINUTES_PER_DAY),)
    )
    shifted = [(open_, close - service) for open_, close in opening]
    return _intersect(shifted, [(day_start, day_end - service)])


def _meal_window(day: DayConstraints, slot: MealSlot) -> Window | None:
    window = day.lunch_window if slot == "lunch" else day.dinner_window
    return None if window is None else (window[0], window[1] - day.meal_minutes)


# --- Building the nodes --------------------------------------------------------------------


@dataclass(frozen=True)
class _Problem:
    nodes: tuple[_Node, ...]
    meal_slots: tuple[MealSlot, ...]  # slots the plan should fill


def _penalty(candidate: Candidate) -> int:
    return PENALTY_BASE + round(candidate.preference_score * PENALTY_PER_SCORE)


def _build_problem(
    day: DayConstraints, candidates: Sequence[Candidate], limits: Limits
) -> _Problem:
    by_id: dict[str, Candidate] = {}
    for candidate in candidates:
        by_id.setdefault(candidate.place_id, candidate)
    for place_id in [v.place_id for v in day.locked] + list(day.must_visit):
        if place_id not in by_id:
            raise ValueError(f"locked or must-visit place {place_id!r} is not a candidate")

    locked = {visit.place_id: visit.start for visit in day.locked}
    nodes: list[_Node] = [_Node("start", day.start, 0, ((day.day_start, limits.day_end),))]
    covered_slots: set[MealSlot] = set()

    for place_id, candidate in by_id.items():
        service = day.meal_minutes if candidate.kind == "meal" else candidate.visit_minutes
        if place_id in locked:
            start = locked[place_id]
            slot = _slot_at(day, start) if candidate.kind == "meal" else None
            if slot:
                covered_slots.add(slot)
            nodes.append(
                _Node(candidate.kind, candidate, service, ((start, start),), candidate, slot, True)
            )
            continue
        windows = start_windows(candidate, service, day.day_start, limits.day_end)
        must = place_id in limits.must_visit
        if candidate.kind == "activity" or must:
            if not windows and not must:
                continue  # closed, or no opening long enough: it can only be dropped
            if not windows:
                # A must-visit that can't fit its opening hours: make it impossible (an
                # empty window would mean "any time") so relaxation can drop it instead.
                windows = ((MINUTES_PER_DAY, MINUTES_PER_DAY),)
            nodes.append(
                _Node(
                    candidate.kind,
                    candidate,
                    service,
                    windows,
                    candidate,
                    None,
                    must,
                    _penalty(candidate),
                )
            )

    slots: list[MealSlot] = [
        s for s in ("lunch", "dinner") if _meal_window(day, s) and s not in covered_slots
    ]
    for slot in slots:
        slot_window = _meal_window(day, slot)
        assert slot_window is not None  # noqa: S101  # filtered above
        meal_nodes = []
        for candidate in by_id.values():
            if (
                candidate.kind != "meal"
                or candidate.place_id in locked
                or candidate.place_id in limits.must_visit
            ):
                continue
            windows = _intersect(
                start_windows(candidate, day.meal_minutes, day.day_start, limits.day_end),
                [slot_window],
            )
            if windows:
                meal_nodes.append(
                    _Node("meal", candidate, day.meal_minutes, windows, candidate, slot)
                )
        # Always offer a placeholder too: if no restaurant fits (or the only one is taken by
        # the other meal), the time is still held for eating near the route.
        meal_nodes.append(
            _Node("meal_break", day.start, day.meal_minutes, (slot_window,), None, slot)
        )
        nodes.extend(meal_nodes)

    nodes.append(_Node("end", day.end_point, 0, ((day.day_start, limits.day_end),)))
    return _Problem(tuple(nodes), tuple(slots))


def _slot_at(day: DayConstraints, start: int) -> MealSlot | None:
    for slot in ("lunch", "dinner"):
        window = day.lunch_window if slot == "lunch" else day.dinner_window
        if window and window[0] <= start <= window[1]:
            return slot
    return None


# --- Solving -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Solved:
    order: tuple[int, ...]  # node indexes from start to end
    starts: dict[int, int]
    optimal: bool
    objective: int


def _travel(problem: _Problem, minutes: list[list[int]], i: int, j: int) -> int:
    if i == j:
        return 0
    if problem.nodes[i].kind == "meal_break" or problem.nodes[j].kind == "meal_break":
        return MEAL_BREAK_TRAVEL_MINUTES
    return minutes[i][j]


def _solve(
    day: DayConstraints, problem: _Problem, limits: Limits, minutes: list[list[int]]
) -> _Solved | None:
    nodes = problem.nodes
    end = len(nodes) - 1
    manager = pywrapcp.RoutingIndexManager(len(nodes), 1, [0], [end])
    routing = pywrapcp.RoutingModel(manager)

    def node(index: int) -> int:
        return int(manager.IndexToNode(index))

    def travel_cb(i: int, j: int) -> int:
        return _travel(problem, minutes, node(i), node(j))

    def time_cb(i: int, j: int) -> int:
        return nodes[node(i)].service + _travel(problem, minutes, node(i), node(j))

    travel_index = routing.RegisterTransitCallback(travel_cb)
    time_index = routing.RegisterTransitCallback(time_cb)

    def arc_cost_cb(i: int, j: int) -> int:
        # Objective = travel, plus a small extra for placeholders so real restaurants win.
        extra = MEAL_BREAK_EXTRA_COST if nodes[node(j)].kind == "meal_break" else 0
        return travel_cb(i, j) + extra

    routing.SetArcCostEvaluatorOfAllVehicles(routing.RegisterTransitCallback(arc_cost_cb))

    routing.AddDimension(time_index, MINUTES_PER_DAY, MINUTES_PER_DAY, False, "time")
    time_dim = routing.GetDimensionOrDie("time")
    routing.AddDimension(travel_index, 0, limits.max_travel_minutes or UNLIMITED, True, "travel")

    mandatory_stops = sum(1 for n in nodes if n.kind == "activity" and n.mandatory)
    stops_index = routing.RegisterUnaryTransitCallback(
        lambda i: 1 if nodes[node(i)].kind == "activity" else 0
    )
    routing.AddDimension(stops_index, 0, max(day.max_stops, mandatory_stops), True, "stops")
    if limits.budget_cap is not None:

        def cost_cb(i: int) -> int:
            # The cap is the activities' share of the budget; meals are budgeted separately.
            n = nodes[node(i)]
            return n.candidate.cost.low if n.candidate and n.kind == "activity" else 0

        routing.AddDimension(
            routing.RegisterUnaryTransitCallback(cost_cb), 0, limits.budget_cap, True, "cost"
        )

    solver = routing.solver()
    slot_nodes: dict[MealSlot, list[int]] = {"lunch": [], "dinner": []}
    for i, n in enumerate(nodes):
        index = (
            routing.Start(0) if i == 0 else routing.End(0) if i == end else manager.NodeToIndex(i)
        )
        _apply_windows(time_dim.CumulVar(index), n.windows)
        routing.AddVariableMinimizedByFinalizer(time_dim.CumulVar(index))
        if n.kind in ("start", "end") or n.mandatory:
            continue
        if n.meal is not None:
            slot_nodes[n.meal].append(index)
        else:
            routing.AddDisjunction([index], n.penalty)
    for indexes in slot_nodes.values():
        if indexes:
            routing.AddDisjunction(indexes, MEAL_PENALTY, 1)  # at most one meal per slot
    _one_meal_per_restaurant(routing, solver, manager, nodes)

    params = pywrapcp.DefaultRoutingSearchParameters()
    # Insertion copes with optional stops around pinned (locked) times; a greedy path
    # (PATH_CHEAPEST_ARC) failed on 1 of 30 synthetic days that had a valid answer.
    params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    )
    params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    params.solution_limit = SOLUTION_LIMIT
    params.time_limit.FromSeconds(SAFETY_TIME_LIMIT_SECONDS)
    solution = routing.SolveWithParameters(params)
    if solution is None:
        return None

    order, starts = [], {}
    index = routing.Start(0)
    while True:
        order.append(node(index))
        starts[node(index)] = solution.Value(time_dim.CumulVar(index))
        if routing.IsEnd(index):
            break
        index = solution.Value(routing.NextVar(index))
    optimal = routing.status() == routing_enums_pb2.RoutingSearchStatus.ROUTING_OPTIMAL
    return _Solved(tuple(order), starts, optimal, int(solution.ObjectiveValue()))


def _apply_windows(cumul: Any, windows: Sequence[Window]) -> None:
    """Allow starting only inside the windows (and block the gaps between them)."""
    if not windows:
        return
    cumul.SetRange(windows[0][0], windows[-1][1])
    for (_, gap_start), (gap_end, _) in itertools.pairwise(windows):
        if gap_end - gap_start > 1:
            cumul.RemoveInterval(gap_start + 1, gap_end - 1)


def _one_meal_per_restaurant(
    routing: Any, solver: Any, manager: Any, nodes: Sequence[_Node]
) -> None:
    """The same restaurant may be listed for lunch and dinner; eat there at most once."""
    copies: dict[str, list[int]] = {}
    for i, n in enumerate(nodes):
        if n.meal is not None and n.candidate is not None and not n.mandatory:
            copies.setdefault(n.candidate.place_id, []).append(int(manager.NodeToIndex(i)))
    for indexes in copies.values():
        if len(indexes) > 1:
            solver.Add(solver.Sum([routing.ActiveVar(i) for i in indexes]) <= 1)


# --- Public entry point --------------------------------------------------------------------


@dataclass(frozen=True)
class _Attempt:
    limits: Limits
    relaxed: tuple[Relaxation, ...]
    problem: _Problem
    minutes: list[list[int]]
    kms: list[list[float]]
    solved: _Solved | None


def _attempt(
    day: DayConstraints,
    candidates: Sequence[Candidate],
    travel: TravelModel,
    steps: Sequence[RelaxationStep],
) -> _Attempt:
    """Apply `steps` (in order) to the day's limits and solve once."""
    limits, relaxed = Limits.from_day(day), []
    for step in steps:
        result = step(day, limits)
        if result is not None:
            limits = result[0]
            relaxed.append(result[1])
    problem = _build_problem(day, candidates, limits)
    minutes, kms = build_matrices([n.point for n in problem.nodes], travel)
    # Quick check first: can the mandatory stops (locked, must-visit) fit on their own?
    # If not, the full search would only spend its time budget proving that.
    solved = (
        _solve(day, problem, limits, minutes)
        if _mandatory_fit(day, problem, limits, minutes)
        else None
    )
    return _Attempt(limits, tuple(relaxed), problem, minutes, kms, solved)


def _mandatory_fit(
    day: DayConstraints, problem: _Problem, limits: Limits, minutes: list[list[int]]
) -> bool:
    keep = [i for i, n in enumerate(problem.nodes) if n.kind in ("start", "end") or n.mandatory]
    if len(keep) == 2:
        return True  # nothing mandatory: dropping every optional stop is always possible
    core = _Problem(tuple(problem.nodes[i] for i in keep), problem.meal_slots)
    core_minutes = [[minutes[i][j] for j in keep] for i in keep]
    return _solve(day, core, limits, core_minutes) is not None


def solve_day(
    day: DayConstraints, candidates: Sequence[Candidate], travel: TravelModel = DEFAULT_TRAVEL
) -> DaySchedule:
    """The best day that fits; loosens rules in RELAXATION_ORDER only as far as needed."""
    started = time.perf_counter()
    applied: list[RelaxationStep] = []
    attempt = _attempt(day, candidates, travel, applied)
    for step in RELAXATION_ORDER:  # add steps one by one until the day fits
        if attempt.solved is not None:
            break
        applied.append(step)
        attempt = _attempt(day, candidates, travel, applied)
    if attempt.solved is None:
        return _infeasible(day, candidates, started)

    # Keep only the steps that were really needed, so the traveller isn't told about
    # changes that didn't matter (e.g. "more travel" when ending later was the fix).
    for step in list(applied[:-1]):
        trial = [s for s in applied if s is not step]
        trial_attempt = _attempt(day, candidates, travel, trial)
        if trial_attempt.solved is not None:
            applied, attempt = trial, trial_attempt

    assert attempt.solved is not None  # noqa: S101  # only replaced by solved attempts
    return _schedule(
        day,
        candidates,
        attempt.problem,
        attempt.solved,
        attempt.minutes,
        attempt.kms,
        list(attempt.relaxed),
        started,
    )


def _infeasible(
    day: DayConstraints, candidates: Sequence[Candidate], started: float
) -> DaySchedule:
    names = ", ".join(f"{v.place_id} at {v.start // 60:02d}:{v.start % 60:02d}" for v in day.locked)
    return DaySchedule(
        day_number=day.day_number,
        status="infeasible",
        dropped=tuple(c.place_id for c in candidates),
        infeasible_reason=f"The stops you fixed on day {day.day_number} can't all fit ({names}): "
        "they overlap, or there isn't time to travel between them.",
        runtime_ms=round((time.perf_counter() - started) * 1000),
    )


def _schedule(
    day: DayConstraints,
    candidates: Sequence[Candidate],
    problem: _Problem,
    solved: _Solved,
    minutes: list[list[int]],
    kms: list[list[float]],
    relaxed: list[Relaxation],
    started: float,
) -> DaySchedule:
    nodes = problem.nodes
    visits: list[Visit] = []
    route = solved.order
    for position, i in enumerate(route[1:-1], start=1):
        n = nodes[i]
        nxt = route[position + 1]
        is_last = nxt == route[-1]
        visits.append(
            Visit(
                place_id=n.candidate.place_id if n.candidate else None,
                kind=n.kind,  # start/end nodes are never visits
                meal=n.meal,
                start=solved.starts[i],
                end=solved.starts[i] + n.service,
                travel_to_next_minutes=0 if is_last else _travel(problem, minutes, i, nxt),
                travel_to_next_km=0.0
                if is_last or "meal_break" in (n.kind, nodes[nxt].kind)
                else kms[i][nxt],
            )
        )
    first, last = route[1] if len(route) > 2 else route[-1], route[-2]
    scheduled = {v.place_id for v in visits}
    for slot in problem.meal_slots:
        if not any(v.meal == slot for v in visits):
            relaxed.append(
                Relaxation(
                    code="meal_skipped",
                    reason=f"No time for {slot} on day {day.day_number} around your plans; "
                    "carry a snack.",
                )
            )
    return DaySchedule(
        day_number=day.day_number,
        status="relaxed" if relaxed else "optimal" if solved.optimal else "feasible",
        visits=tuple(visits),
        travel_from_start_minutes=_travel(problem, minutes, 0, first) if visits else 0,
        travel_to_end_minutes=_travel(problem, minutes, last, route[-1]) if visits else 0,
        dropped=tuple(dict.fromkeys(c.place_id for c in candidates if c.place_id not in scheduled)),
        relaxed=tuple(relaxed),
        objective=solved.objective,
        runtime_ms=round((time.perf_counter() - started) * 1000),
    )
