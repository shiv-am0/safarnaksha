from pathlib import Path

from scripts.export_openapi import build_openapi_schema, main


def test_schema_lists_v1_routes_and_problem_details() -> None:
    schema = build_openapi_schema()

    assert "/api/v1/health" in schema["paths"]
    assert "/api/v1/ready" in schema["paths"]
    assert "ProblemDetails" in schema["components"]["schemas"]


def test_main_writes_stable_json(tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"

    assert main(["export_openapi", str(first)]) == 0
    assert main(["export_openapi", str(second)]) == 0
    assert first.read_text() == second.read_text()


def test_main_requires_an_output_path() -> None:
    assert main(["export_openapi"]) == 2
