"""Operator coordinates survive sanitization without formatting runtime data."""

import json
import linecache
import sys

import pytest
from fastapi import HTTPException

from datamodel_workflow.core.diagnostics import (
    capture_exception_diagnostic,
    exception_diagnostic,
)
from datamodel_workflow.runtime.bounded_execution import SandboxFailure
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.http_transport.errors import domain_errors, server_failure


def _private_failure():
    private_local = "LOCAL-SECRET-NOT-FOR-LOGS"
    line = sys._getframe().f_lineno + 2
    try:
        raise ValueError("SOURCE-SECRET-NOT-FOR-LOGS")
    except ValueError as error:
        assert private_local
        return error, line


def test_diagnostic_identifies_exact_raise_site_without_reading_source(monkeypatch):
    error, line = _private_failure()

    def forbidden(*args, **kwargs):
        pytest.fail("Diagnostic attempted source lookup")

    with monkeypatch.context() as lookup_guard:
        lookup_guard.setattr(linecache, "getline", forbidden)
        encoded = exception_diagnostic(error)
    diagnostic = json.loads(encoded)
    assert diagnostic["exceptions"] == [
        {
            "type": "ValueError",
            "relation": "error",
            "frames_omitted": 0,
            "frames": [
                {
                    "file": _private_failure.__code__.co_filename,
                    "line": line,
                    "function": "_private_failure",
                }
            ],
        }
    ]
    assert not diagnostic["cycle"] and not diagnostic["chain_truncated"]
    assert "SOURCE-SECRET" not in encoded and "LOCAL-SECRET" not in encoded


def test_explicit_and_suppressed_context_types_survive_without_messages():
    cause, _ = _private_failure()
    try:
        try:
            raise RuntimeError("PROVIDER-SECRET") from cause
        except RuntimeError:
            raise IntegrityViolation("WRAPPER-SECRET") from None
    except IntegrityViolation as error:
        encoded = exception_diagnostic(error)
    chain = json.loads(encoded)["exceptions"]
    assert [(item["type"], item["relation"]) for item in chain] == [
        ("IntegrityViolation", "error"),
        ("RuntimeError", "context"),
        ("ValueError", "cause"),
    ]
    assert chain[-1]["frames"][-1]["function"] == "_private_failure"
    assert "SECRET" not in encoded


def test_cycles_and_long_chains_are_bounded_without_formatting_exceptions():
    class UnformattableError(Exception):
        def __str__(self):
            pytest.fail("Diagnostic formatted an exception")

        def __repr__(self):
            pytest.fail("Diagnostic rendered an exception")

    first = UnformattableError("SECRET")
    second = RuntimeError("SECRET")
    first.__cause__ = second
    second.__context__ = first
    cyclic = json.loads(exception_diagnostic(first))
    assert cyclic["cycle"] and not cyclic["chain_truncated"]
    assert [item["type"] for item in cyclic["exceptions"]] == [
        "UnformattableError",
        "RuntimeError",
    ]
    current = first
    for _ in range(20):
        replacement = UnformattableError("SECRET")
        current.__cause__ = replacement
        current = replacement
    truncated = json.loads(exception_diagnostic(first))
    assert len(truncated["exceptions"]) == 8
    assert truncated["chain_truncated"] and not truncated["cycle"]


def test_long_traceback_retains_raising_frame():
    def wrapper(depth):
        if depth:
            return wrapper(depth - 1)
        raise ValueError("DEEP-SECRET")

    with pytest.raises(ValueError) as caught:
        wrapper(50)
    item = json.loads(exception_diagnostic(caught.value))["exceptions"][0]
    assert len(item["frames"]) == 16 and item["frames_omitted"] > 0
    assert item["frames"][-1]["function"] == "wrapper"
    assert item["frames"][-1]["line"] == wrapper.__code__.co_firstlineno + 3


def test_parent_chain_and_worker_coordinates_survive_shared_formatter():
    original, line = _private_failure()
    worker_error = SandboxFailure(capture_exception_diagnostic(original))
    try:
        raise IntegrityViolation("PRIVATE-PARENT-WRAPPER") from worker_error
    except IntegrityViolation as parent_error:
        encoded = exception_diagnostic(parent_error)
    diagnostic = json.loads(encoded)
    assert [(item["type"], item["relation"]) for item in diagnostic["exceptions"]] == [
        ("IntegrityViolation", "error"),
        ("SandboxFailure", "cause"),
        ("ValueError", "worker"),
    ]
    assert diagnostic["exceptions"][0]["frames"][-1]["function"] == (
        "test_parent_chain_and_worker_coordinates_survive_shared_formatter"
    )
    assert diagnostic["exceptions"][-1]["frames"][-1] == {
        "file": _private_failure.__code__.co_filename,
        "line": line,
        "function": "_private_failure",
    }
    assert "SECRET" not in encoded and "PRIVATE-PARENT" not in encoded


def test_unrelated_diagnostic_attributes_are_not_trusted():
    error = RuntimeError("private fault")
    error.diagnostic = "private arbitrary diagnostic"
    encoded = exception_diagnostic(error)
    assert [item["type"] for item in json.loads(encoded)["exceptions"]] == [
        "RuntimeError"
    ]
    assert "private" not in encoded


@pytest.mark.parametrize("fresh_classifier", [False, True])
def test_http_error_id_links_sanitized_log_to_original_raise_site(
    caplog, fresh_classifier
):
    original, line = _private_failure()
    if fresh_classifier:
        failure = server_failure(
            IntegrityViolation("CLASSIFIER-SECRET"), cause=original
        )
    else:
        with pytest.raises(HTTPException) as caught, domain_errors():
            raise original
        failure = caught.value
    assert failure.status_code == 500
    assert failure.detail["error_id"] in caplog.text
    diagnostic = json.loads(caplog.records[-1].args[-1])
    frame = diagnostic["exceptions"][-1]["frames"][-1]
    assert (frame["file"], frame["line"], frame["function"]) == (
        _private_failure.__code__.co_filename,
        line,
        "_private_failure",
    )
    assert "SECRET" not in caplog.text + str(failure.detail)
    assert all(record.exc_info is None for record in caplog.records)
