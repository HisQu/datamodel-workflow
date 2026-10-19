"""Logs: one JSON object per line, request ID attached, secrets and prompts redacted."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from dmw.kernel.ids import RequestId
from dmw.kernel.structured_logging import REDACTED_VALUE, bound_request_id, log_fields

if TYPE_CHECKING:
    from tests.support import JsonLogCapture

_logger = logging.getLogger("tests.structured_logging")


def test_log_line_carries_bound_request_id_and_redacts_sensitive_fields(
    json_logs: JsonLogCapture,
) -> None:
    request_id = RequestId.generate()

    with bound_request_id(request_id):
        _logger.info(
            "Fictional step finished",
            extra=log_fields(
                step="annotate",
                api_key="fictional-key-123",
                prompt_text="Fictional prompt body",
                connection={"mongo_connection_url": "mongodb://u:p@db.invalid", "attempts": 2},
                headers=[{"Authorization": "Bearer fictional"}],
            ),
        )
    _logger.info("Outside any request")

    inside, outside = json_logs.entries()
    assert inside["request_id"] == str(request_id)
    assert inside["message"] == "Fictional step finished"
    assert inside["fields"] == {
        "step": "annotate",
        "api_key": REDACTED_VALUE,
        "prompt_text": REDACTED_VALUE,
        "connection": {"mongo_connection_url": REDACTED_VALUE, "attempts": 2},
        "headers": [{"Authorization": REDACTED_VALUE}],
    }
    assert "request_id" not in outside


def _fail_with_chained_cause() -> None:
    fictional_lookup: dict[str, str] = {}
    try:
        _ = fictional_lookup["fictional root cause"]
    except KeyError as root_cause:
        message = "fictional wrapper"
        raise RuntimeError(message) from root_cause


def test_exception_is_written_with_its_traceback_and_cause(json_logs: JsonLogCapture) -> None:
    try:
        _fail_with_chained_cause()
    except RuntimeError:
        _logger.exception("Fictional failure")

    (entry,) = json_logs.entries()
    exception_text = entry["exception"]
    assert isinstance(exception_text, str)
    assert "Traceback" in exception_text
    assert "KeyError: 'fictional root cause'" in exception_text
    assert "RuntimeError: fictional wrapper" in exception_text
