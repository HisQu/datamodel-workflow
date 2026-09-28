"""Reviewed missing-row decisions for sealed installed-source scans."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import pytest

from src.datamodel_workflow.corpus.imports.config import CorpusImportConfig, MongoConnection
from src.datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe, parse_import_bytes
from src.datamodel_workflow.corpus.imports.mongo_source import MongoReadResult, MongoSourceDescriptor
from src.datamodel_workflow.corpus.imports.scan import ScanService
from src.datamodel_workflow.corpus.imports.service import ImportService
from src.datamodel_workflow.corpus.models import SourceConflict
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.projects.corpus_sources import installed_corpus_source
from tests.support.corpus import corpus_client

pytest_plugins = ("tests.support.mongo",)
EDITOR = {"x-owner": "alice", "x-level": "1"}


async def _installed_scan_fixture(database):
    limits = ImportLimits(max_bytes=100_000, max_records=200)
    recipe = ImportRecipe(version=1, format="json", id_field="id", text_fields=("text",))
    connection = MongoConnection(
        source_id="installed", label="Installed source", uri_env="CORPUS_SOURCE_TEST_URI",
        database="source", collection="records", recipe=recipe, limits=limits,
        max_time_ms=1000,
    )
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned",
        corpus_imports=CorpusImportConfig(connections=(connection,), limits=limits),
    )
    corpus = installed_corpus_source(config, database)
    imports = ImportService(corpus.repository, limits)
    rows = []

    async def read(_connection, after):
        assert after is None
        raw = json.dumps(rows).encode()
        return MongoReadResult(
            raw, parse_import_bytes(raw, recipe, limits).records, None,
            MongoSourceDescriptor("installed", "source", "records"),
        )

    scans = ScanService(imports, connections=(connection,), reader=read)
    await scans.ensure_indexes()

    async def seal(operation, source_rows):
        rows[:] = source_rows
        started = await scans.start(corpus.scope, "alice", operation, "installed")
        claim = await scans.claim_next(corpus.scope, now=datetime.now(UTC), lease_seconds=180)
        assert claim is not None and claim["_id"] == started["scan_id"]
        assert (await scans.step(corpus, claim))["status"] == "terminal"
        return await scans.seal(corpus.scope, "alice", started["scan_id"])

    return corpus, imports, config, seal


@pytest.mark.integration
@pytest.mark.asyncio
async def test_sealed_scan_keep_then_exclude_preserves_evidence_and_rejects_stale(
    disposable_mongo,
):
    corpus, imports, config, seal = await _installed_scan_fixture(disposable_mongo)
    scope = corpus.scope
    original = await seal("original", [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}])
    await imports.activate(scope, "alice", original["import_id"], original["preview_sha256"])
    pinned = (await corpus.repository.current(scope, "b")).document.revision
    await corpus.repository.save(
        scope, "b", sections=("B corrected",), expected_revision=pinned,
        operation_id="local-fix", author_id="alice", reason="transcription",
    )
    missing = await seal("missing", [{"id": "a", "text": "A"}])
    assert missing["counts"]["unresolved_removal"] == 1
    comparison = await imports.record(scope, "alice", missing["import_id"], "b")
    assert comparison["proposed"] is None
    assert comparison["base"]["sections"] == ["B"]
    assert comparison["current"]["sections"] == ["B corrected"]
    page_refs = await disposable_mongo.corpus_import_page_refs.find({
        "generation_id": missing["import_id"],
    }).to_list(10)
    assert page_refs and all(isinstance(ref["ordinal"], int) for ref in page_refs)
    route = f"/api/corpus/imports/{missing['import_id']}/absence-decisions"
    keep_body = {
        "operation_id": "keep-b", "document_id": "b", "action": "keep",
        "reason": "Retain the verified prior record", "expected_preview_sha256": missing["preview_sha256"],
    }
    async with corpus_client(disposable_mongo, config) as client:
        assert (await client.post(route, headers={"x-owner": "reader", "x-level": "0"},
                                  json=keep_body)).status_code == 403
        assert (await client.post(route, headers={"x-owner": "bob", "x-level": "1"},
                                  json=keep_body)).status_code == 404
        kept_response = await client.post(route, headers=EDITOR, json=keep_body)
        assert kept_response.status_code == 200, kept_response.text
        kept = kept_response.json()
        assert kept["counts"] == {"unresolved_removal": 0, "kept_absent": 1,
                                  "excluded_absent": 0}
        assert kept["row"]["status"] == "kept_absent"
        assert kept["decision"]["actor_id"] == "alice"
        assert (await client.post(route, headers=EDITOR, json=keep_body)).json() == kept
        assert await disposable_mongo.corpus_import_page_refs.count_documents({
            "generation_id": missing["import_id"],
        }) == len(page_refs)
        assert await disposable_mongo.corpus_import_decisions.count_documents({
            "generation_id": missing["import_id"],
        }) == 1
        assert (await client.post(route, headers=EDITOR,
                                  json={**keep_body, "reason": "Different"})).status_code == 422
        assert (await client.post(route, headers=EDITOR, json={
            **keep_body, "operation_id": "stale-keep",
        })).status_code == 409
        fresh = (await client.get(f"/api/corpus/imports/{missing['import_id']}",
                                  headers=EDITOR)).json()
        assert fresh["preview_sha256"] == kept["preview_sha256"]
        assert fresh["counts"]["unresolved_removal"] == 0
        assert (await client.post(f"/api/corpus/imports/{missing['import_id']}/activate",
                                  headers=EDITOR, json={
                                      "expected_preview_sha256": missing["preview_sha256"],
                                  })).status_code == 409
        reviewed_revision = kept["decision"]["reviewed_document"]["revision"]
        assert reviewed_revision == comparison["current"]["document"]["revision"]
        await corpus.repository.save(
            scope, "b", sections=("B corrected again",), expected_revision=reviewed_revision,
            operation_id="local-fix-again", author_id="alice", reason="second transcription",
        )
        stale = (await client.get(f"/api/corpus/imports/{missing['import_id']}",
                                  headers=EDITOR)).json()
        assert stale["counts"]["conflict"] == 1
        assert stale["rows"][-1]["status"] == "conflict"
        assert stale["rows"][-1]["absence_decision"]["reviewed_document"]["revision"] == reviewed_revision
        assert (await client.post(f"/api/corpus/imports/{missing['import_id']}/activate",
                                  headers=EDITOR, json={
                                      "expected_preview_sha256": stale["preview_sha256"],
                                  })).status_code == 409
        reviewed_again = await client.post(route, headers=EDITOR, json={
            **keep_body, "operation_id": "review-new-correction",
            "expected_preview_sha256": stale["preview_sha256"],
        })
        assert reviewed_again.status_code == 200, reviewed_again.text
        revised = reviewed_again.json()
        assert revised["conflict_delta"] == -1
        assert revised["decision"]["reviewed_document"]["revision"] != reviewed_revision
        activated = await client.post(f"/api/corpus/imports/{missing['import_id']}/activate",
                                      headers=EDITOR, json={
                                          "expected_preview_sha256": revised["preview_sha256"],
                                      })
        assert activated.status_code == 200, activated.text
        assert (await corpus.repository.current(scope, "b")).text == "B corrected again"

        next_missing = await seal("missing-again", [{"id": "a", "text": "A"}])
        exclude_route = f"/api/corpus/imports/{next_missing['import_id']}/absence-decisions"
        exclude = await client.post(exclude_route, headers=EDITOR, json={
            "operation_id": "exclude-b", "document_id": "b", "action": "exclude",
            "reason": "Confirmed absent from the current source",
            "expected_preview_sha256": next_missing["preview_sha256"],
        })
        assert exclude.status_code == 200, exclude.text
        excluded = exclude.json()
        assert excluded["counts"] == {"unresolved_removal": 0, "kept_absent": 0,
                                      "excluded_absent": 1}
        assert excluded["row"]["status"] == "excluded_absent"
        assert (await client.post(f"/api/corpus/imports/{next_missing['import_id']}/activate",
                                  headers=EDITOR, json={
                                      "expected_preview_sha256": excluded["preview_sha256"],
                                  })).status_code == 200
        assert await corpus.repository.current(scope, "b") is None
        assert (await corpus.repository.read_revision(scope, "b", pinned)).text == "B"
        historical = await imports.record(scope, "alice", next_missing["import_id"], "b")
        assert historical["base"]["sections"] == ["B"]
        assert historical["current"] is None
        assert (await client.post(exclude_route, headers=EDITOR, json={
            "operation_id": "after-activation", "document_id": "b", "action": "keep",
            "reason": "Too late", "expected_preview_sha256": excluded["preview_sha256"],
        })).status_code == 409
        assert (await client.post(exclude_route, headers=EDITOR, json={
            "operation_id": "exclude-b", "document_id": "b", "action": "exclude",
            "reason": "Confirmed absent from the current source",
            "expected_preview_sha256": next_missing["preview_sha256"],
        })).json() == excluded


@pytest.mark.integration
@pytest.mark.asyncio
async def test_absence_reversal_fences_activation_and_decision_does_not_scan_members(
    disposable_mongo, monkeypatch,
):
    corpus, imports, _, seal = await _installed_scan_fixture(disposable_mongo)
    scope = corpus.scope
    old = await seal("many", [{"id": f"d{i:03d}", "text": str(i)} for i in range(102)])
    await imports.activate(scope, "alice", old["import_id"], old["preview_sha256"])
    fresh = await seal("fewer", [{"id": f"d{i:03d}", "text": str(i)} for i in range(101)])
    assert fresh["rows_next_after"] == "d099"
    later = await imports.rows(
        scope, "alice", fresh["import_id"],
        expected_preview_sha256=fresh["preview_sha256"], after_id="d099",
    )
    assert later["items"][-1]["status"] == "unresolved_removal"

    async def no_pages(*args, **kwargs):
        raise AssertionError("a decision must not scan page observations")

    with monkeypatch.context() as patch:
        patch.setattr(imports.journal, "pages", no_pages)
        kept = await imports.decide_absence(
            scope, "alice", fresh["import_id"], operation_id="keep-last",
            document_id="d101", action="keep", reason="Retain",
            expected_preview_sha256=fresh["preview_sha256"],
        )
    assert kept["counts"]["unresolved_removal"] == 0
    with pytest.raises(SourceConflict, match="stale"):
        await imports.rows(scope, "alice", fresh["import_id"],
                           expected_preview_sha256=fresh["preview_sha256"], after_id="d099")

    reviewed = asyncio.Event()
    resume = asyncio.Event()
    original_review = imports.reviewer.review_generation

    async def held_review(manifest):
        result = await original_review(manifest)
        reviewed.set()
        await resume.wait()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(imports.reviewer, "review_generation", held_review)
        activating = asyncio.create_task(imports.activate(
            scope, "alice", fresh["import_id"], kept["preview_sha256"],
        ))
        await asyncio.wait_for(reviewed.wait(), 10)
        excluded = await imports.decide_absence(
            scope, "alice", fresh["import_id"], operation_id="reverse-last",
            document_id="d101", action="exclude", reason="Confirmed absent",
            expected_preview_sha256=kept["preview_sha256"],
        )
        assert excluded["counts"] == {"unresolved_removal": 0,
                                      "kept_absent": 0, "excluded_absent": 1}
        resume.set()
        with pytest.raises(SourceConflict, match="decisions changed"):
            await activating
    assert (await corpus.repository.current(scope, "d101")).text == "101"
    await imports.activate(scope, "alice", fresh["import_id"], excluded["preview_sha256"])
    assert await corpus.repository.current(scope, "d101") is None
    page = await imports.rows(scope, "alice", fresh["import_id"],
                              expected_preview_sha256=excluded["preview_sha256"],
                              after_id="d099")
    assert page["items"][-1]["status"] == "excluded_absent"
    assert page["items"][-1]["current_revision"] is None
