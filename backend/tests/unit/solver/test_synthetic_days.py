"""Phase 4a exit criteria (PRD §16): 30 synthetic days all solve, pass the critics, and take
under a second each; the same day always gives the same answer."""

import statistics
import time

import pytest

from app.services.critics.rules import check_day, hard_violations
from app.services.solver.day_scheduler import solve_day
from app.services.solver.models import DaySchedule
from tests.fixtures.solver.synthetic import synthetic_day

SEEDS = range(30)
MAX_SECONDS_PER_DAY = 1.0


@pytest.fixture(scope="module")
def results() -> dict[int, tuple[DaySchedule, float]]:
    solved = {}
    for seed in SEEDS:
        day, candidates = synthetic_day(seed)
        started = time.perf_counter()
        schedule = solve_day(day, candidates)
        solved[seed] = (schedule, time.perf_counter() - started)
    return solved


@pytest.mark.parametrize("seed", SEEDS)
def test_day_solves_and_passes_the_critics(
    seed: int, results: dict[int, tuple[DaySchedule, float]]
) -> None:
    day, candidates = synthetic_day(seed)
    schedule, _ = results[seed]

    assert schedule.status != "infeasible", schedule.infeasible_reason
    assert hard_violations(check_day(day, candidates, schedule)) == []
    # Locked visits stay exactly where they were put.
    for locked in day.locked:
        assert any(
            v.place_id == locked.place_id and v.start == locked.start for v in schedule.visits
        )


def test_every_day_is_fast(results: dict[int, tuple[DaySchedule, float]]) -> None:
    seconds = sorted(elapsed for _, elapsed in results.values())
    p95 = seconds[int(len(seconds) * 0.95) - 1]
    print(  # shown with `pytest -s`
        f"\nsynthetic days: median {statistics.median(seconds):.2f}s, p95 {p95:.2f}s, "
        f"max {seconds[-1]:.2f}s"
    )
    assert seconds[-1] < MAX_SECONDS_PER_DAY


def test_suite_covers_the_hard_cases(results: dict[int, tuple[DaySchedule, float]]) -> None:
    """Guard against the generator drifting into only-easy days."""
    days = [synthetic_day(seed)[0] for seed in SEEDS]
    assert sum(1 for d in days if d.locked) >= 5
    assert sum(1 for d in days if d.must_visit) >= 3
    assert sum(1 for d in days if d.budget_cap) >= 10
    assert any(s.status == "relaxed" for s, _ in results.values())


@pytest.mark.parametrize("seed", [0, 7, 13])
def test_same_day_same_answer(seed: int, results: dict[int, tuple[DaySchedule, float]]) -> None:
    day, candidates = synthetic_day(seed)
    again = solve_day(day, candidates)
    first, _ = results[seed]
    assert again.visits == first.visits
    assert again.objective == first.objective
