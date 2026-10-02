"""Corpus transport rejects corruption without rendering driver or source text."""

import httpx
import pytest
from fastapi import FastAPI
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError

from datamodel_workflow.corpus.models import SourceConflict
from datamodel_workflow.corpus.models import CorpusUnavailable
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.http_transport.errors import domain_errors, map_source_error
from datamodel_workflow.runtime.corpus.errors import corpus_storage_errors


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (
            InvalidRequest(
                "Select an allowed page size.", code="corpus.source.page_limit"
            ),
            422,
            "corpus.source.page_limit",
        ),
        (ResourceNotFound("private source identifier"), 404, "not_found"),
        (SourceConflict("private source state", None), 409, "source_conflict"),
        (CorpusUnavailable("private driver credentials"), 503, "source_unavailable"),
        (PyMongoError("private driver credentials"), 503, "source_unavailable"),
        (
            ServerSelectionTimeoutError("private database URI"),
            503,
            "source_unavailable",
        ),
        (TimeoutError("private timeout context"), 503, "source_unavailable"),
        (
            IntegrityViolation("private corrupted source text"),
            500,
            "integrity_violation",
        ),
        (ValueError("private unexpected error"), 500, "internal_error"),
        (RuntimeError("private systemic failure"), 500, "internal_error"),
        (KeyError("private missing internal field"), 500, "internal_error"),
    ],
)
async def test_corpus_typed_error_contract(error, status, code, caplog):
    app = FastAPI()

    @app.get("/source")
    async def source():
        with domain_errors(map_source_error):
            raise error

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/source")
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert "private" not in response.text + caplog.text
    if status == 500:
        assert response.json()["detail"]["error_id"] in caplog.text


@pytest.mark.parametrize("error_type", [PyMongoError, ServerSelectionTimeoutError])
def test_corpus_driver_translation_sanitizes_message_and_cause(error_type):
    with pytest.raises(CorpusUnavailable) as failure, corpus_storage_errors():
        raise error_type("private database URI and credentials")
    assert (
        str(failure.value)
        == "Source temporarily unavailable; retry the same operation."
    )
    assert failure.value.__cause__ is None
    assert failure.value.__suppress_context__


@pytest.mark.parametrize("error_type", [RuntimeError, ValueError, KeyError])
def test_corpus_driver_boundary_preserves_unrelated_failures(error_type):
    original = error_type("internal failure")
    with pytest.raises(error_type) as failure, corpus_storage_errors():
        raise original
    assert failure.value is original
