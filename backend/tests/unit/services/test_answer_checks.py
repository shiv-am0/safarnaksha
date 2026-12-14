from datetime import timedelta

from app.services.answer_checks import find_problems
from tests.factories import TODAY, raw_answers


def test_complete_answers_have_no_problems() -> None:
    assert find_problems(raw_answers(), TODAY) == []


def test_missing_essentials_are_listed_in_question_order() -> None:
    problems = find_problems(raw_answers(pace=None, destination=None), TODAY)

    assert [(p.loc, p.type) for p in problems] == [
        (["answers", "destination"], "missing"),
        (["answers", "pace"], "missing"),
    ]


def test_deep_only_questions_are_not_required() -> None:
    assert find_problems(raw_answers(mode="deep"), TODAY) == []


def test_aim_other_needs_text() -> None:
    problems = find_problems(raw_answers(aim={"value": "other"}), TODAY)

    assert [p.loc for p in problems] == [["answers", "aim", "other_text"]]


def test_exact_dates_in_the_past_are_rejected() -> None:
    yesterday = TODAY - timedelta(days=1)
    dates = {"kind": "exact", "start": yesterday.isoformat(), "end": TODAY.isoformat()}

    problems = find_problems(raw_answers(dates=dates), TODAY)

    assert [p.type for p in problems] == ["date_in_past"]


def test_trip_starting_today_is_fine() -> None:
    dates = {"kind": "exact", "start": TODAY.isoformat(), "end": TODAY.isoformat()}
    assert find_problems(raw_answers(dates=dates), TODAY) == []


def test_flexible_month_rules() -> None:
    def problem_types(month: str) -> list[str]:
        dates = {"kind": "flexible", "month": month, "num_days": 4}
        return [p.type for p in find_problems(raw_answers(dates=dates), TODAY)]

    assert problem_types("2026-12") == []  # the current month is still possible
    assert problem_types("2026-11") == ["date_in_past"]
    assert problem_types("2028-12") == []  # 24 months ahead
    assert problem_types("2029-01") == ["date_too_far"]
