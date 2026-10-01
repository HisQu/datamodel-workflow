"""A stopped scan claim cannot terminate the shared worker."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from datamodel_workflow.corpus.imports.config import ScanPolicy
from datamodel_workflow.runtime.corpus_imports import ScanWorker
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict


def test_scan_page_timeout_must_fit_claim_lease() -> None:
    with pytest.raises(ValidationError) as failure:
        ScanPolicy(page_timeout_seconds=2, lease_seconds=2)
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("value_error", ())
    ]
    assert ScanPolicy(page_timeout_seconds=1, lease_seconds=2).page_timeout_seconds == 1


@pytest.mark.asyncio
async def test_owner_stop_invalidates_page_without_stopping_scheduler() -> None:
    scope = CorpusScope("project", "sources")
    claims = []

    class Scans:
        async def claim_next(self, *, scope, now, lease_seconds):
            claims.append((scope, lease_seconds))
            return {"_id": "scan", "claim_token": "old"}

        async def step(self, _corpus, _claim):
            raise SourceConflict("scan claim changed", None)

    worker = ScanWorker(
        Scans(),
        SimpleNamespace(scope=scope),
        ScanPolicy(page_timeout_seconds=1, lease_seconds=2),
    )  # type: ignore[arg-type]
    work = await worker.claim_work()
    assert work is not None
    await work
    assert claims[0][0] == scope and claims[0][1] == 2


@pytest.mark.asyncio
async def test_unexpected_scan_failure_stops_worker_without_source_detail() -> None:
    source_failure = ValueError("private source field and credential")

    class Scans:
        async def step(self, _corpus, _claim):
            raise source_failure

    worker = ScanWorker(
        Scans(),
        SimpleNamespace(scope=CorpusScope("p", "c")),
        ScanPolicy(page_timeout_seconds=1, lease_seconds=2),
    )  # type: ignore[arg-type]
    with pytest.raises(RuntimeError) as failure:
        await worker._execute({"_id": "scan"})
    assert "private" not in str(failure.value)
    assert failure.value.__context__ is source_failure
    assert failure.value.__cause__ is None and failure.value.__suppress_context__
