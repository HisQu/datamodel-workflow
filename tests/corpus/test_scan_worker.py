"""A stopped scan claim cannot terminate the shared worker."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from src.datamodel_workflow.corpus.imports.config import ScanPolicy
from src.datamodel_workflow.corpus.imports.worker import ScanWorker
from src.datamodel_workflow.corpus.models import CorpusScope, SourceConflict


def test_scan_page_timeout_must_fit_claim_lease() -> None:
    with pytest.raises(ValidationError, match="shorter than its claim lease"):
        ScanPolicy(page_timeout_seconds=2, lease_seconds=2)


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

    worker = ScanWorker(Scans(), SimpleNamespace(scope=scope),
                        ScanPolicy(page_timeout_seconds=1, lease_seconds=2))  # type: ignore[arg-type]
    work = await worker.claim_work()
    assert work is not None
    await work
    assert claims[0][0] == scope and claims[0][1] == 2


@pytest.mark.asyncio
async def test_unexpected_scan_failure_stops_worker_without_source_detail() -> None:
    class Scans:
        async def step(self, _corpus, _claim):
            raise ValueError("private source field and credential")

    worker = ScanWorker(Scans(), SimpleNamespace(scope=CorpusScope("p", "c")),
                        ScanPolicy(page_timeout_seconds=1, lease_seconds=2))  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="installed source scan worker stopped") as failure:
        await worker._execute({"_id": "scan"})
    assert "private" not in str(failure.value)
