"""Rule codes survive transport while parser and stored-data boundaries stay distinct."""

import pytest
from fastapi import HTTPException
from pydantic import BaseModel

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.routes.error_contracts import domain_errors, request_data_errors


class _CallerPayload(BaseModel):
    count: int


def test_caller_rule_requires_an_explicit_code_and_http_preserves_it():
    with pytest.raises(TypeError):
        InvalidRequest("Select a source.")
    with pytest.raises(HTTPException) as rejected, domain_errors():
        raise InvalidRequest(
            "Select a matching source.",
            code="source.revision_mismatch",
            issues=({"loc": ["source"], "type": "revision_mismatch"},),
        )
    assert rejected.value.status_code == 422
    assert rejected.value.detail == {
        "code": "source.revision_mismatch",
        "message": "Select a matching source.",
        "errors": ({"loc": ["source"], "type": "revision_mismatch"},),
    }


def test_request_parser_has_its_boundary_code_and_omits_private_input():
    with (
        pytest.raises(InvalidRequest) as rejected,
        request_data_errors("Check the input fields.", code="input.schema_invalid"),
    ):
        _CallerPayload.model_validate({"count": "private caller value"})
    assert rejected.value.code == "input.schema_invalid"
    assert rejected.value.issues == ({"loc": ["count"], "type": "int_parsing"},)
    assert "private" not in str(rejected.value) + repr(rejected.value.issues)


def test_explicit_rule_passes_through_parser_boundary_with_its_own_code():
    with (
        pytest.raises(InvalidRequest) as rejected,
        request_data_errors("Check the input fields.", code="input.schema_invalid"),
    ):
        raise InvalidRequest("Select another source.", code="source.revision_mismatch")
    assert rejected.value.code == "source.revision_mismatch"


def test_parser_failure_inside_stored_data_is_an_integrity_failure():
    with pytest.raises(IntegrityViolation) as rejected, stored_data_errors():
        raise InvalidRequest("private stored value", code="source.revision_mismatch")
    assert rejected.value.code == "integrity_violation"
    assert "private" not in str(rejected.value)


def test_unexpected_value_error_in_use_case_is_an_internal_failure(caplog):
    with pytest.raises(HTTPException) as rejected, domain_errors():
        raise ValueError("private unexpected state")
    assert rejected.value.status_code == 500
    assert rejected.value.detail["code"] == "internal_error"
    assert "private" not in str(rejected.value.detail) + caplog.text
