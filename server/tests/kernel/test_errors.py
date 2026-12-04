"""The error model: stable codes, problem details, unknown exceptions kept as causes."""

from __future__ import annotations

import re

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import INTERNAL_ERROR_MESSAGE, DmwError, to_dmw_error
from dmw.kernel.ids import RequestId
from dmw.kernel.problem_details import problem_details_for


def test_error_codes_are_unique_snake_case_and_map_to_error_statuses() -> None:
    identifiers = [code.identifier for code in ErrorCode]

    assert len(set(identifiers)) == len(identifiers)
    assert all(re.fullmatch(r"[a-z]+(_[a-z]+)*", identifier) for identifier in identifiers)
    assert all(code.http_status >= 400 for code in ErrorCode)


def test_problem_details_carry_code_message_details_and_request_id_but_not_the_cause() -> None:
    request_id = RequestId.generate()
    error = DmwError(
        ErrorCode.INVALID_VERSION_REFERENCE,
        "The version of a version reference is invalid.",
        details={"invalid_part": "version"},
        cause=ValueError("internal fact that must stay in the logs"),
    )

    problem = problem_details_for(error, request_id=request_id, instance="/fictional/path")
    serialised = problem.model_dump(mode="json", by_alias=True)

    assert serialised == {
        "type": "urn:dmw:error:invalid_version_reference",
        "title": "Invalid version reference",
        "status": 400,
        "detail": "The version of a version reference is invalid.",
        "instance": "/fictional/path",
        "code": "invalid_version_reference",
        "request_id": str(request_id),
        "details": {"invalid_part": "version"},
    }
    assert "internal fact" not in str(serialised)


def test_unknown_exception_becomes_internal_error_that_keeps_it_as_cause() -> None:
    original = KeyError("fictional internal key")

    error = to_dmw_error(original)

    assert error.code is ErrorCode.INTERNAL_ERROR
    assert error.message == INTERNAL_ERROR_MESSAGE
    assert error.cause is original
    assert error.__cause__ is original


def test_dmw_error_passes_through_unchanged() -> None:
    error = DmwError(ErrorCode.ROUTE_NOT_FOUND, "No route matches this path.")

    assert to_dmw_error(error) is error
