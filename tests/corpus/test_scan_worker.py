"""A stopped scan claim cannot terminate the shared worker."""

from types import SimpleNamespace
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from functools import partial
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from datamodel_workflow.corpus.imports.config import ScanPolicy
from datamodel_workflow.runtime.corpus_imports import ScanWorker
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.corpus.imports.config import MongoConnection
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_records,
)
from datamodel_workflow.corpus.imports.readers import (
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.projects.administration import ProjectAccessDenied
from datamodel_workflow.runtime.corpus.imports.scan import ScanService
from datamodel_workflow.runtime import corpus_imports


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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change", ["revoked", "disabled", "removed", "retired", "source"]
)
@pytest.mark.parametrize("when", ["between_pages", "during_read", "after_stage"])
async def test_scan_worker_rechecks_policy_before_reads_staging_and_advance(
    monkeypatch, change, when
):
    scope = CorpusScope("project", "sources")
    limits = ImportLimits(max_bytes=1024, max_records=2)
    connection = MongoConnection(
        source_id="installed",
        label="Source",
        uri_env="CORPUS_SOURCE_TEST",
        database="upstream",
        collection="records",
        max_time_ms=100,
        limits=limits,
        recipe=ImportRecipe(
            version=1, format="json", id_field="id", text_fields=("text",)
        ),
    )
    state = {"changed": False}
    project = SimpleNamespace(project_id=scope.project_id, corpus_id=scope.corpus_id)

    async def current_project(*_args):
        active = state["changed"]
        selected = (
            connection.model_copy(update={"collection": "retired"})
            if active and change == "retired"
            else connection
        )
        project.corpus_imports = SimpleNamespace(
            enabled=not (active and change == "disabled"),
            connections=() if active and change == "removed" else (selected,),
        )
        return project

    async def permission(*_args):
        if state["changed"] and change == "revoked":
            raise ProjectAccessDenied("Permission revoked")

    monkeypatch.setattr(corpus_imports, "load_current_project", current_project)
    monkeypatch.setattr(corpus_imports, "require_project_permission", permission)
    now = datetime.now(UTC)
    row = {
        "_id": "scan",
        "kind": "scan",
        "project_id": scope.project_id,
        "corpus_id": scope.corpus_id,
        "owner_id": "owner",
        "operation_id": "operation",
        "created_at": now,
        "source": {"connection_id": connection.source_id},
        "source_key": "source",
        "expected_source_manifest_id": None,
        "scan_config_sha256": ScanService._selection_sha256(connection),
        "status": "running",
        "page_count": 0,
        "after_id": None,
        "claim_token": "first",
        "claim_until": now + timedelta(seconds=120),
    }
    observations = {}
    page = {
        "fingerprint": "page",
        "next_after": "a",
        "rows": [{"document_id": "a"}],
        "retrieved_at": now,
    }

    async def update(_query, changes, **_kwargs):
        row.update(changes.get("$set", {}))
        for key in changes.get("$unset", {}):
            row.pop(key, None)
        return deepcopy(row)

    async def stage(**_kwargs):
        if when == "after_stage":
            state["changed"] = True
        return {"import_id": "page"}

    async def append(_row, ordinal, saved):
        observations[ordinal] = {
            "page_import_id": "page",
            "page_fingerprint": saved["fingerprint"],
        }

    imports = SimpleNamespace(
        sources=SimpleNamespace(
            find_one=AsyncMock(
                side_effect=lambda *_: (
                    {"active_manifest_id": "advanced"}
                    if state["changed"] and change == "source"
                    else None
                )
            )
        ),
        manifests=SimpleNamespace(find_one_and_update=AsyncMock(side_effect=update)),
        reviewer=SimpleNamespace(manifest=AsyncMock(return_value=page)),
        journal=SimpleNamespace(
            observation=AsyncMock(
                side_effect=lambda _row, ordinal: observations.get(ordinal)
            ),
            append=AsyncMock(side_effect=append),
        ),
        resume=AsyncMock(return_value=None),
        stage=AsyncMock(side_effect=stage),
    )

    async def read(selected, after_id):
        assert selected == connection and after_id is None
        if when == "during_read":
            state["changed"] = True
        records = parse_records([{"id": "a", "text": "A"}], connection.recipe, limits)
        return MongoReadResult(
            b'[{"id":"a","text":"A"}]',
            records,
            "a",
            MongoSourceDescriptor("installed", "upstream", "records"),
        )

    reader = AsyncMock(side_effect=read)
    scans = ScanService(
        imports,
        connections=(connection,),
        reader=reader,
        selection_reader=partial(
            corpus_imports.current_scan_connection, SimpleNamespace(), object()
        ),
    )
    scans._row = AsyncMock(side_effect=lambda *_: deepcopy(row))
    corpus = SimpleNamespace(scope=scope, read_current_many=AsyncMock())
    worker = ScanWorker(
        scans, corpus, ScanPolicy(page_timeout_seconds=1, lease_seconds=2)
    )
    await worker._execute(deepcopy(row))
    if when == "between_pages":
        assert row["page_count"] == 1 and row["status"] == "running"
        state["changed"] = True
        row.update(claim_token="second", claim_until=now + timedelta(seconds=120))
        await worker._execute(deepcopy(row))
    expected = {
        "revoked": "access_denied",
        "disabled": "disabled",
        "removed": "configuration_changed",
        "retired": "configuration_changed",
        "source": "source_changed",
    }[change]
    assert row["status"] == "failed" and row["failure_kind"] == expected
    assert reader.await_count == 1
    assert imports.stage.await_count == (0 if when == "during_read" else 1)
    assert row["page_count"] == (1 if when == "between_pages" else 0)
    assert "claim_token" not in row
