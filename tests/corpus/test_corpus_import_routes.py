"""Real HTTP-to-revision-store import acceptance, without external source writes."""

import json
from functools import partial

import pytest
from pymongo.errors import PyMongoError

from datamodel_workflow.corpus.imports.config import (
    CorpusImportConfig,
    MongoConnection,
)
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.imports.readers import (
    MongoReadResult,
    MongoSourceDescriptor,
)
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.models import CorpusUnavailable
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.routes import corpus_imports
from tests.support.corpus import corpus_client

pytest_plugins = ("tests.support.mongo",)
EDITOR = {"x-owner": "alice", "x-level": "1"}
RECIPE = {"version": 1, "format": "json", "id_field": "id", "text_fields": ["text"]}


async def upload(client, raw, *, operation="upload", recipe=None, headers=None):
    return await client.post(
        "/api/corpus/imports/upload",
        headers=headers or EDITOR,
        files={"file": ("corpus.json", raw, "application/json")},
        data={"recipe": json.dumps(recipe or RECIPE), "operation_id": operation},
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_upload_private_review_activate_reload_and_opaque_record(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned"
    )
    service = installed_corpus_source(config, disposable_mongo)
    await ImportService(service.repository, ImportLimits()).ensure_indexes()
    raw = json.dumps(
        [{"id": "archive/Ä 42", "text": "Petcr\r\nSecond"}], ensure_ascii=False
    ).encode()
    async with corpus_client(disposable_mongo, config) as client:
        staged = await upload(client, raw)
        assert staged.status_code == 201, staged.text
        preview = staged.json()
        assert preview["created_at"].endswith(("+00:00", "Z"))
        assert preview["retrieved_at"].endswith(("+00:00", "Z"))
        path = f"/api/corpus/imports/{preview['import_id']}"
        assert (await client.get("/api/corpus/records")).json()["items"] == []
        assert (
            await client.get(path, headers={"x-owner": "bob", "x-level": "1"})
        ).status_code == 404
        record = await client.get(
            path + "/record", params={"document_id": "archive/Ä 42"}, headers=EDITOR
        )
        assert record.json()["proposed"]["sections"] == ["Petcr\r\nSecond"]
        assert (await client.get("/api/corpus/imports", headers=EDITOR)).json()[
            "items"
        ][0]["import_id"] == preview["import_id"]
        request = {"expected_preview_sha256": preview["preview_sha256"]}
        committed = await client.post(path + "/activate", headers=EDITOR, json=request)
        assert committed.status_code == 200, committed.text
        assert committed.json()["state"] == "activated"
        assert committed.json()["retrieved_at"] == preview["retrieved_at"]
        assert (
            await client.post(path + "/activate", headers=EDITOR, json=request)
        ).json() == committed.json()
        records = (await client.get("/api/corpus/records")).json()
        assert [item["document_id"] for item in records["items"]] == ["archive/Ä 42"]
        source = await client.get(
            "/api/corpus/source", params={"document_id": "archive/Ä 42"}
        )
        assert source.json()["revision"]["sections"] == ["Petcr\r\nSecond"]
        assert "original_bytes" not in (await client.get(path, headers=EDITOR)).text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_rows_route_is_scoped_bounded_and_stale_after_edit(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned"
    )
    service = installed_corpus_source(config, disposable_mongo)
    await ImportService(service.repository, ImportLimits()).ensure_indexes()
    raw = json.dumps(
        [{"id": f"d{index:03d}", "text": str(index)} for index in range(102)]
    ).encode()
    async with corpus_client(disposable_mongo, config) as client:
        staged = await upload(client, raw)
        assert staged.status_code == 201, staged.text
        preview = staged.json()
        assert preview["rows_next_after"] == "d099"
        path = f"/api/corpus/imports/{preview['import_id']}/rows"
        query = {
            "expected_preview_sha256": preview["preview_sha256"],
            "after_id": preview["rows_next_after"],
        }
        assert (
            await client.get(
                path,
                params=query,
                headers={
                    "x-owner": "bob",
                    "x-level": "1",
                },
            )
        ).status_code == 404
        excessive = await client.get(
            path, params={**query, "limit": 101}, headers=EDITOR
        )
        assert excessive.status_code == 422
        assert [
            (error["loc"], error["type"]) for error in excessive.json()["detail"]
        ] == [
            (["query", "limit"], "less_than_equal"),
        ]
        later = await client.get(path, params=query, headers=EDITOR)
        assert later.status_code == 200, later.text
        assert [row["document_id"] for row in later.json()["items"]] == ["d100", "d101"]
        assert later.json()["next_after"] is None
        await service.repository.save(
            service.scope,
            "unrelated",
            sections=("local",),
            expected_revision=None,
            operation_id="local",
            author_id="editor",
            reason="new",
        )
        assert (await client.get(path, params=query, headers=EDITOR)).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unresolved_absence_record_route_shows_prior_and_current(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned"
    )
    service = installed_corpus_source(config, disposable_mongo)
    await ImportService(service.repository, ImportLimits()).ensure_indexes()
    async with corpus_client(disposable_mongo, config) as client:
        first = await upload(
            client, b'[{"id":"a","text":"A"},{"id":"b","text":"B"}]', operation="first"
        )
        assert first.status_code == 201, first.text
        preview = first.json()
        activated = await client.post(
            f"/api/corpus/imports/{preview['import_id']}/activate",
            headers=EDITOR,
            json={"expected_preview_sha256": preview["preview_sha256"]},
        )
        assert activated.status_code == 200, activated.text
        refresh = await upload(client, b'[{"id":"a","text":"A"}]', operation="refresh")
        assert refresh.status_code == 201, refresh.text
        stage = refresh.json()
        assert stage["counts"]["unresolved_removal"] == 1
        record = await client.get(
            f"/api/corpus/imports/{stage['import_id']}/record",
            params={"document_id": "b"},
            headers=EDITOR,
        )
        assert record.status_code == 200, record.text
        assert record.json()["proposed"] is None
        assert record.json()["base"]["sections"] == ["B"]
        assert record.json()["current"]["sections"] == ["B"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_upload_limits_and_auth_fail_before_staging(disposable_mongo):
    config = ProjectConfig(
        corpus_imports=CorpusImportConfig(
            limits=ImportLimits(max_bytes=100, max_records=2)
        )
    )
    calls = []
    async with corpus_client(disposable_mongo, config, calls=calls) as client:
        denied = await upload(
            client, b"[]", headers={"x-owner": "reader", "x-level": "0"}
        )
        assert denied.status_code == 403
        assert calls == []
        assert (await upload(client, b"x" * 101)).status_code == 413
        assert (
            await upload(client, b"x" * 70000)
        ).status_code == 413  # transport cap, before full form parse
        bad_encoding = await upload(client, b"\xff")
        assert bad_encoding.status_code == 422
        assert bad_encoding.json()["detail"]["code"] == "corpus.import.input_encoding"
        duplicate = await upload(
            client, b'[{"id":"x","text":"a"},{"id":"x","text":"b"}]'
        )
        assert duplicate.status_code == 422
        assert duplicate.json()["detail"]["code"] == "corpus.import.duplicate_ids"
        assert calls == []
        assert await disposable_mongo.corpus_import_manifests.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_installed_mongo_preview_retry_reads_once_and_rejects_caller_target(
    disposable_mongo, monkeypatch
):
    limits = ImportLimits(max_bytes=10000, max_records=2)
    recipe = ImportRecipe.model_validate(RECIPE)
    connection = MongoConnection(
        source_id="rg",
        label="Existing records",
        uri_env="CORPUS_SOURCE_RG_URI",
        database="source",
        collection="RG_raw",
        recipe=recipe,
        limits=limits,
        max_time_ms=1000,
    )
    config = ProjectConfig(corpus_imports=CorpusImportConfig(connections=(connection,)))
    reads = []

    async def read(selection, after):
        reads.append((selection.source_id, after))
        raw = b'[{"id":"10100001","text":"Original"}]'
        parsed = parse_import_bytes(raw, recipe, limits)
        return MongoReadResult(
            raw, parsed.records, None, MongoSourceDescriptor("rg", "source", "RG_raw")
        )

    monkeypatch.setattr(
        corpus_imports,
        "create_import_router",
        partial(corpus_imports.create_import_router, mongo_reader=read),
    )
    async with corpus_client(disposable_mongo, config) as client:
        request = {"connection_id": "rg", "operation_id": "read-once"}
        first = await client.post(
            "/api/corpus/imports/mongo", headers=EDITOR, json=request
        )
        assert first.status_code == 201, first.text
        repeated = await client.post(
            "/api/corpus/imports/mongo", headers=EDITOR, json=request
        )
        assert repeated.json() == first.json()
        assert reads == [("rg", None)]
        changed = await client.post(
            "/api/corpus/imports/mongo",
            headers=EDITOR,
            json={**request, "after_id": "10100002"},
        )
        assert changed.status_code == 422
        assert changed.json()["detail"]["code"] == "corpus.import.request_reuse"
        injected = await client.post(
            "/api/corpus/imports/mongo",
            headers=EDITOR,
            json={**request, "uri": "mongodb://elsewhere"},
        )
        assert injected.status_code == 422
        assert [
            (error["loc"], error["type"]) for error in injected.json()["detail"]
        ] == [
            (["body", "uri"], "extra_forbidden"),
        ]
        assert len(reads) == 1
        assert (
            "uri_env"
            not in (
                await client.get("/api/corpus/import-capabilities", headers=EDITOR)
            ).text
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_import_cannot_shadow_an_uncaptured_legacy_source(disposable_mongo):
    await disposable_mongo.RG_raw.insert_one(
        {"id": "existing", "header": "Original", "subentries": []}
    )
    async with corpus_client(disposable_mongo, ProjectConfig()) as client:
        staged = await upload(client, b'[{"id":"existing","text":"Replacement"}]')
        assert staged.status_code == 201, staged.text
        preview = staged.json()
        assert preview["counts"]["conflict"] == 1
        result = await client.post(
            f"/api/corpus/imports/{preview['import_id']}/activate",
            headers=EDITOR,
            json={"expected_preview_sha256": preview["preview_sha256"]},
        )
        assert result.status_code == 409
        source = await client.get(
            "/api/corpus/source", params={"document_id": "existing"}
        )
        assert source.json()["revision"]["sections"] == ["Original"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unavailable_activation_has_actionable_service_status(
    disposable_mongo, monkeypatch
):
    async def unavailable(*args):
        raise CorpusUnavailable("corpus publication requires a MongoDB 5+ replica set")

    monkeypatch.setattr(ImportService, "activate", unavailable)
    async with corpus_client(disposable_mongo, ProjectConfig()) as client:
        response = await client.post(
            "/api/corpus/imports/staged/activate",
            headers=EDITOR,
            json={"expected_preview_sha256": "a" * 64},
        )
        assert response.status_code == 503
        assert response.json()["detail"] == {
            "code": "source_unavailable",
            "message": "Source temporarily unavailable; retry the same operation.",
        }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_records_route_accepts_long_cursor_and_maps_stale_to_conflict(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned"
    )
    service = installed_corpus_source(config, disposable_mongo)
    first, second = "😀" * 200, "🦊" * 200
    for identifier in (first, second):
        await service.repository.save(
            service.scope,
            identifier,
            sections=(identifier,),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )
    async with corpus_client(disposable_mongo, config) as client:
        for invalid_cursor in ("", "YQ"):
            invalid = await client.get(
                "/api/corpus/records", params={"after": invalid_cursor}
            )
            assert invalid.status_code == 422
            assert invalid.json()["detail"]["code"] == "corpus.source.cursor"
        filtered = await client.get(
            "/api/corpus/records", params={"q": first[:1], "limit": 1}
        )
        assert filtered.status_code == 200, filtered.text
        assert [item["document_id"] for item in filtered.json()["items"]] == [first]
        assert filtered.json()["next_after"] is None
        page = await client.get("/api/corpus/records", params={"limit": 1})
        assert page.status_code == 200, page.text
        cursor = page.json()["next_after"]
        assert len(cursor) > 512
        mismatch = await client.get(
            "/api/corpus/records", params={"limit": 1, "after": cursor, "q": first[:1]}
        )
        assert mismatch.status_code == 422
        assert mismatch.json()["detail"]["code"] == "corpus.source.cursor"
        following = await client.get(
            "/api/corpus/records", params={"limit": 1, "after": cursor}
        )
        assert following.status_code == 200, following.text
        assert [item["document_id"] for item in following.json()["items"]] == [second]
        current = await service.repository.current(service.scope, second)
        await service.repository.save(
            service.scope,
            second,
            sections=("edited",),
            expected_revision=current.document.revision,
            operation_id="edit",
            author_id="editor",
            reason="correction",
        )
        stale = await client.get(
            "/api/corpus/records", params={"limit": 1, "after": cursor}
        )
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "source_conflict"
        assert (
            stale.json()["detail"]["message"]
            == "The source changed; refresh and retry."
        )


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        CorpusUnavailable("corpus publication requires a MongoDB 5+ replica set"),
        PyMongoError("mongodb://reader:secret@private-host/source"),
    ],
)
async def test_records_route_maps_unavailable_without_connection_details(
    disposable_mongo,
    monkeypatch,
    error,
):
    async def unavailable(*args, **kwargs):
        raise error

    monkeypatch.setattr(CorpusRepository, "list_current", unavailable)
    async with corpus_client(disposable_mongo, ProjectConfig()) as client:
        response = await client.get("/api/corpus/records")
        assert response.status_code == 503
        assert "secret" not in response.text
        assert "private-host" not in response.text
