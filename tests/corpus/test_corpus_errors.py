"""Corpus transport rejects corruption without rendering driver or source text."""

import httpx
import pytest
from fastapi import FastAPI

from datamodel_workflow.corpus.models import SourceConflict
from datamodel_workflow.corpus.visibility import CorpusUnavailable
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.routes.corpus import source_errors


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
        (
            IntegrityViolation("private corrupted source text"),
            500,
            "integrity_violation",
        ),
        (ValueError("private unexpected error"), 500, "internal_error"),
        (KeyError("private missing internal field"), 500, "internal_error"),
    ],
)
async def test_corpus_typed_error_contract(error, status, code, caplog):
    app = FastAPI()

    @app.get("/source")
    async def source():
        with source_errors():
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
