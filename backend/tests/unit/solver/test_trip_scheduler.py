from app.services.solver.models import DaySchedule, LockedVisit
from app.services.solver.trip_scheduler import solve_trip
from tests.fixtures.solver.places import CAFE_1947, HADIMBA, MUSEUM, OLD_MANALI, VASHISHT, day, hm


def _places(schedule: DaySchedule) -> list[str]:
    return [v.place_id for v in schedule.visits if v.place_id]


def test_no_place_is_repeated_across_days() -> None:
    pool = [HADIMBA, VASHISHT, MUSEUM, OLD_MANALI, CAFE_1947]
    days = solve_trip(
        [(day(day_number=1, max_stops=2), pool), (day(day_number=2, max_stops=2), pool)]
    )

    activities = [p for d in days for p in _places(d) if p != "cafe_1947"]
    assert len(activities) == len(set(activities)) == 4
    # The café can be lunch on day 1 only; day 2 falls back to meal breaks.
    assert sum(p == "cafe_1947" for d in days for p in _places(d)) == 1


def test_a_later_lock_keeps_its_place_even_if_used_earlier() -> None:
    pool = [HADIMBA, VASHISHT]
    days = solve_trip(
        [
            (day(day_number=1), pool),
            (day(day_number=2, locked=(LockedVisit(place_id="hadimba", start=hm("10:00")),)), pool),
        ]
    )

    assert "hadimba" in _places(days[0])
    assert "hadimba" in _places(days[1])


def test_days_keep_their_numbers_and_order() -> None:
    days = solve_trip([(day(day_number=n), [HADIMBA]) for n in (1, 2, 3)])
    assert [d.day_number for d in days] == [1, 2, 3]
