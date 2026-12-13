import json
import logging
import sys

from app.core.logging import JsonFormatter, request_id_var


def _record(msg: str = "hello", **extra: object) -> logging.LogRecord:
    record = logging.makeLogRecord({"name": "test", "levelname": "INFO", "msg": msg})
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_formats_record_as_json_with_core_fields() -> None:
    entry = json.loads(JsonFormatter().format(_record("trip created")))

    assert entry["msg"] == "trip created"
    assert entry["level"] == "INFO"
    assert entry["logger"] == "test"
    assert "ts" in entry
    assert "request_id" not in entry  # no request in progress


def test_includes_request_id_from_context() -> None:
    token = request_id_var.set("abc123")
    try:
        entry = json.loads(JsonFormatter().format(_record()))
    finally:
        request_id_var.reset(token)

    assert entry["request_id"] == "abc123"


def test_includes_extra_fields_and_serialises_unknown_types() -> None:
    entry = json.loads(JsonFormatter().format(_record(status=200, when=object)))

    assert entry["status"] == 200
    assert isinstance(entry["when"], str)  # fell back to str() instead of crashing


def test_includes_exception_traceback() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = _record()
        record.exc_info = sys.exc_info()

    entry = json.loads(JsonFormatter().format(record))

    assert "ValueError: boom" in entry["exc_info"]


def test_drops_uvicorn_colour_codes() -> None:
    entry = json.loads(JsonFormatter().format(_record(color_message="\x1b[36mhi\x1b[0m")))

    assert "color_message" not in entry
