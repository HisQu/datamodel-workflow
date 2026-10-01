"""Authenticated installed-source scans stay owner scoped and stage one page per step."""

import json
from datetime import UTC, datetime
from functools import partial

import pytest

from datamodel_workflow.corpus.imports.config import CorpusImportConfig, MongoConnection
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.corpus.imports.readers import (
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.runtime.corpus.imports.scan import ScanService
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.routes import corpus_imports
from tests.support.corpus import corpus_client

pytest_plugins = ("tests.support.mongo",)
EDITOR = {"x-owner": "alice", "x-level": "1"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_scan_routes_replay_scope_stop_resume_and_seal(
    disposable_mongo, monkeypatch
):
    limits = ImportLimits(max_bytes=10000, max_records=1)
    recipe = ImportRecipe(
        version=1, format="json", id_field="id", text_fields=("text",)
    )
    connection = MongoConnection(
        source_id="installed",
        label="Installed source",
        uri_env="CORPUS_SOURCE_TEST_URI",
        database="source",
        collection="records",
        recipe=recipe,
        limits=limits,
        max_time_ms=1000,
    )
    config = ProjectConfig(
        project_id="archive",
        corpus_id="sources",
        corpus_adapter="versioned",
        corpus_imports=CorpusImportConfig(connections=(connection,)),
    )
    reads: list[str | None] = []

    async def read(_connection, after):
        reads.append(after)
        identifier = "a" if after is None else "b"
        raw = json.dumps([{"id": identifier, "text": f"Source {identifier}"}]).encode()
        return MongoReadResult(
            raw,
            parse_import_bytes(raw, recipe, limits).records,
            identifier if identifier == "a" else None,
            MongoSourceDescriptor("installed", "source", "records"),
        )

    monkeypatch.setattr(
        corpus_imports,
        "create_import_router",
        partial(corpus_imports.create_import_router, mongo_reader=read),
    )
    corpus = installed_corpus_source(config, disposable_mongo)
    scans = ScanService(
        ImportService(corpus.repository, config.corpus_imports.limits),
        connections=(connection,),
        reader=read,
    )
    await scans.ensure_indexes()
    path = "/api/corpus/imports/scans"
    async with corpus_client(disposable_mongo, config) as client:
        assert (
            await client.get("/api/corpus/import-capabilities", headers=EDITOR)
        ).json()["can_scan"] is True
        assert (
            await client.get(
                "/api/corpus/import-capabilities",
                headers={
                    "x-owner": "reader",
                    "x-level": "0",
                },
            )
        ).json()["can_scan"] is False
        denied = await client.post(
            path,
            headers={"x-owner": "reader", "x-level": "0"},
            json={"operation_id": "scan-one", "connection_id": "installed"},
        )
        assert denied.status_code == 403
        injected = await client.post(
            path,
            headers=EDITOR,
            json={
                "operation_id": "scan-one",
                "connection_id": "installed",
                "uri": "mongodb://elsewhere",
            },
        )
        assert injected.status_code == 422
        assert [
            (error["loc"], error["type"]) for error in injected.json()["detail"]
        ] == [
            (["body", "uri"], "extra_forbidden"),
        ]
        started = await client.post(
            path,
            headers=EDITOR,
            json={"operation_id": "scan-one", "connection_id": "installed"},
        )
        assert started.status_code == 202, started.text
        scan_id = started.json()["scan_id"]
        created_at = started.json()["created_at"]
        assert created_at
        repeated = await client.post(
            path,
            headers=EDITOR,
            json={"operation_id": "scan-one", "connection_id": "installed"},
        )
        assert repeated.json() == started.json()
        assert reads == []
        assert (
            await client.get(
                f"{path}/{scan_id}", headers={"x-owner": "bob", "x-level": "1"}
            )
        ).status_code == 404
        assert (
            await client.get(path, headers={"x-owner": "bob", "x-level": "1"})
        ).json()["items"] == []
        listing = (await client.get(path, headers=EDITOR)).json()
        assert [row["scan_id"] for row in listing["items"]] == [scan_id]
        assert listing["items"][0]["operation_id"] == "scan-one"
        assert listing["next_after"] is None
        assert (
            await client.post(f"{path}/{scan_id}/seal", headers=EDITOR)
        ).status_code == 409

        claim = await scans.claim_next(
            corpus.scope, now=datetime.now(UTC), lease_seconds=180
        )
        assert claim is not None
        first = await scans.step(corpus, claim)
        assert first["page_count"] == 1 and first["status"] == "running"
        assert reads == [None]
        stopped = await client.post(f"{path}/{scan_id}/stop", headers=EDITOR)
        assert stopped.status_code == 200 and stopped.json()["status"] == "stopped"
        assert (
            await scans.claim_next(
                corpus.scope, now=datetime.now(UTC), lease_seconds=180
            )
            is None
        )
        resumed = await client.post(f"{path}/{scan_id}/resume", headers=EDITOR)
        assert resumed.status_code == 202 and resumed.json()["status"] == "running"
        claim = await scans.claim_next(
            corpus.scope, now=datetime.now(UTC), lease_seconds=180
        )
        assert claim is not None
        complete = await scans.step(corpus, claim)
        assert complete["status"] == "terminal" and complete["page_count"] == 2
        assert reads == [None, "a"]
        sealed = await client.post(f"{path}/{scan_id}/seal", headers=EDITOR)
        assert sealed.status_code == 201, sealed.text
        assert sealed.json()["import_id"] == scan_id
        status = (await client.get(f"{path}/{scan_id}", headers=EDITOR)).json()
        assert (
            status["status"] == "sealed" and status["generation_import_id"] == scan_id
        )
        assert status["created_at"] == created_at
        assert (
            await client.get(f"/api/corpus/imports/{scan_id}", headers=EDITOR)
        ).status_code == 200
        assert (await client.get("/api/corpus/records")).json()["items"] == []
