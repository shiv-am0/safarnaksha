import pytest

from app.core.middleware import resolve_request_id


def test_reuses_well_formed_incoming_id() -> None:
    assert resolve_request_id("frontend-1234.abc_DEF") == "frontend-1234.abc_DEF"


@pytest.mark.parametrize(
    "incoming",
    [None, "", "has spaces", "x" * 65, "bad\nnewline", "<script>"],
)
def test_generates_new_id_for_missing_or_unsafe_input(incoming: str | None) -> None:
    request_id = resolve_request_id(incoming)

    assert request_id != incoming
    assert len(request_id) == 32  # uuid4 hex
