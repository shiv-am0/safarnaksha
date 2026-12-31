from app.schemas.pipeline import DayIdea, SearchQuery, StayBase, Strategy
from app.services.planner.strategy import DEFAULT_THEME, normalise_strategy


def _strategy(**overrides: object) -> Strategy:
    values: dict[str, object] = {
        "bases": [StayBase(area="Old Manali", why="quiet")],
        "days": [DayIdea(day_number=1, theme="Arrive", focus_queries=[1])],
        "queries": [
            SearchQuery(text="waterfall hike", purpose="activity"),
            SearchQuery(text="temple", purpose="activity"),
            SearchQuery(text="family restaurant", purpose="meal"),
            SearchQuery(text="homestay", purpose="stay"),
        ],
    }
    values.update(overrides)
    return Strategy.model_validate(values)


def test_one_day_entry_per_trip_day() -> None:
    days = [DayIdea(day_number=2, theme="Valley"), DayIdea(day_number=9, theme="Extra")]
    result = normalise_strategy(_strategy(days=days), num_days=3)
    assert [(d.day_number, d.theme) for d in result.days] == [
        (1, DEFAULT_THEME),
        (2, "Valley"),
        (3, DEFAULT_THEME),
    ]


def test_bad_base_and_query_numbers_are_fixed() -> None:
    days = [DayIdea(day_number=1, theme="Arrive", base=2, focus_queries=[1, 4, 99])]
    result = normalise_strategy(_strategy(days=days), num_days=1)
    assert result.days[0].base == 1  # only one base
    assert result.days[0].focus_queries == [1, 4]


def test_missing_meal_and_stay_searches_are_added_per_base() -> None:
    queries = [
        SearchQuery(text="temple", purpose="activity"),
        SearchQuery(text="walk", purpose="activity"),
        SearchQuery(text="lake", purpose="activity"),
        SearchQuery(text="fort", purpose="activity"),
    ]
    bases = [StayBase(area="A", why="x"), StayBase(area="B", why="y")]
    result = normalise_strategy(_strategy(queries=queries, bases=bases), num_days=1)
    added = {(q.purpose, q.base) for q in result.queries[4:]}
    assert added == {("stay", 1), ("meal", 1), ("stay", 2), ("meal", 2)}


def test_duplicate_queries_are_dropped() -> None:
    queries = [
        SearchQuery(text="Temple", purpose="activity"),
        SearchQuery(text="temple", purpose="activity"),
        SearchQuery(text="lake", purpose="activity"),
        SearchQuery(text="food", purpose="meal"),
        SearchQuery(text="hotel", purpose="stay"),
    ]
    result = normalise_strategy(_strategy(queries=queries), num_days=1)
    assert [q.text for q in result.queries] == ["Temple", "lake", "food", "hotel"]
