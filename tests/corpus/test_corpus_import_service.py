"""Import staging, review and atomic activation against disposable local Mongo."""

from __future__ import annotations

from datamodel_workflow.corpus.imports.commands import (
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)

import json
from dataclasses import replace

from functools import partial

import pytest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from pymongo.errors import PyMongoError

from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.runtime.corpus.search import search_current
from datamodel_workflow.corpus.sources import SourceRecord

from tests.support.corpus_imports import _input, _stage, _stage_page

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_seed_capture_rereads_all_heads_after_concurrent_import(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(imports, scope, "seed-first", [{"id": "a", "text": "Old A"}])
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    next_import = await _stage(
        imports,
        scope,
        "seed-next",
        [
            {"id": "a", "text": "New A"},
            {"id": "b", "text": "New B"},
        ],
    )

    class ConcurrentSeed:
        async def read_current_many(self, ids):
            assert ids == ["b"]
            await imports.activate(
                scope, "owner", next_import["import_id"], next_import["preview_sha256"]
            )
            return {"b": SourceRecord("b", "old-b", ("Old B",))}

    corpus = CorpusService(
        repository, scope, ConcurrentSeed(), search=partial(search_current, repository)
    )
    loaded = await corpus.read_current_many(("a", "b"))
    assert loaded["a"].sections == ("New A",)
    assert loaded["b"].sections == ("New B",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_rows_reach_conflict_after_first_hundred_and_fence_stale_cursor(
    disposable_mongo,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    await repository.save(
        scope,
        "d100",
        sections=("local",),
        expected_revision=None,
        operation_id="local",
        author_id="editor",
        reason="new",
    )
    rows = [{"id": f"d{index:03d}", "text": f"source {index}"} for index in range(102)]
    preview = await _stage(imports, scope, "large", rows)
    assert preview["counts"]["conflict"] == 1
    assert len(preview["rows"]) == 100
    assert preview["rows_next_after"] == "d099"
    later = await imports.rows(
        scope,
        "owner",
        preview["import_id"],
        expected_preview_sha256=preview["preview_sha256"],
        after_id=preview["rows_next_after"],
    )
    assert [(row["document_id"], row["status"]) for row in later["items"]] == [
        ("d100", "conflict"),
        ("d101", "added"),
    ]
    assert later["next_after"] is None
    with pytest.raises(ResourceNotFound) as failure:
        await imports.rows(
            scope,
            "other",
            preview["import_id"],
            expected_preview_sha256=preview["preview_sha256"],
            after_id=None,
        )
    assert failure.value.code == "not_found"
    await repository.save(
        scope,
        "unrelated",
        sections=("edit",),
        expected_revision=None,
        operation_id="edit",
        author_id="editor",
        reason="new",
    )
    with pytest.raises(SourceConflict) as failure:
        await imports.rows(
            scope,
            "owner",
            preview["import_id"],
            expected_preview_sha256=preview["preview_sha256"],
            after_id="d099",
        )
    assert failure.value.current is None and failure.value.candidate is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_activated_review_rows_preserve_historical_status_after_manual_edit(
    disposable_mongo,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    preview = await _stage(
        imports,
        scope,
        "large",
        [{"id": f"d{index:03d}", "text": f"source {index}"} for index in range(102)],
    )
    await imports.activate(
        scope, "owner", preview["import_id"], preview["preview_sha256"]
    )
    await imports.receipts.update_one(
        {"_id": preview["import_id"]},
        {"$unset": {"review.rows_next_after": ""}},
    )
    historical = await imports.preview(scope, "owner", preview["import_id"])
    assert historical["rows_next_after"] == "d099"
    original = (await repository.current(scope, "d100")).document.revision
    await repository.save(
        scope,
        "d100",
        sections=("local correction",),
        expected_revision=original,
        operation_id="correction",
        author_id="editor",
        reason="fix",
    )
    later = await imports.rows(
        scope,
        "owner",
        preview["import_id"],
        expected_preview_sha256=preview["preview_sha256"],
        after_id="d099",
    )
    assert [
        (row["document_id"], row["status"], row["current_revision"])
        for row in later["items"]
    ] == [
        ("d100", "added", None),
        ("d101", "added", None),
    ]
    record = await imports.record(scope, "owner", preview["import_id"], "d100")
    assert record["current"] is None
    assert (await repository.current(scope, "d100")).text == "local correction"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unresolved_absence_after_hundred_has_pinned_comparison(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(
        imports,
        scope,
        "first",
        [{"id": f"d{index:03d}", "text": f"source {index}"} for index in range(102)],
    )
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    refresh = await _stage(
        imports,
        scope,
        "refresh",
        [{"id": f"d{index:03d}", "text": f"source {index}"} for index in range(101)],
    )
    assert refresh["counts"]["unresolved_removal"] == 1
    later = await imports.rows(
        scope,
        "owner",
        refresh["import_id"],
        expected_preview_sha256=refresh["preview_sha256"],
        after_id=refresh["rows_next_after"],
    )
    assert [(row["document_id"], row["status"]) for row in later["items"]] == [
        ("d100", "unchanged"),
        ("d101", "unresolved_removal"),
    ]
    record = await imports.record(scope, "owner", refresh["import_id"], "d101")
    assert record["proposed"] is None
    assert record["base"]["sections"] == ["source 101"]
    assert record["current"]["sections"] == ["source 101"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_initial_review_page_merges_early_absence_before_present_rows(
    disposable_mongo,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(
        imports,
        scope,
        "first",
        [
            {"id": "a000", "text": "old"},
            *[{"id": f"b{index:03d}", "text": str(index)} for index in range(101)],
        ],
    )
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    refresh = await _stage(
        imports,
        scope,
        "refresh",
        [{"id": f"b{index:03d}", "text": str(index)} for index in range(101)],
    )
    assert refresh["rows"][0]["document_id"] == "a000"
    assert refresh["rows"][0]["status"] == "unresolved_removal"
    assert len(refresh["rows"]) == 100
    assert refresh["rows_next_after"] == "b098"
    later = await imports.rows(
        scope,
        "owner",
        refresh["import_id"],
        expected_preview_sha256=refresh["preview_sha256"],
        after_id=refresh["rows_next_after"],
    )
    assert [row["document_id"] for row in later["items"]] == ["b099", "b100"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pointer_switch_rolls_back_with_receipt_failure(
    disposable_mongo, monkeypatch
):
    injected_failure = RuntimeError("receipt insertion interrupted")
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(imports, scope, "first", [{"id": "a", "text": "A"}])
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    changed = await _stage(imports, scope, "changed", [{"id": "a", "text": "A2"}])
    version = await repository.visibility_version(scope)

    async def fail_receipt(*args, **kwargs):
        raise injected_failure

    monkeypatch.setattr(imports.receipts, "insert_one", fail_receipt)
    with pytest.raises(RuntimeError) as failure:
        await imports.activate(
            scope, "owner", changed["import_id"], changed["preview_sha256"]
        )
    assert failure.value is injected_failure
    assert (await repository.current(scope, "a")).text == "A"
    assert await repository.visibility_version(scope) == version


@pytest.mark.integration
@pytest.mark.asyncio
async def test_manual_edit_during_generation_switch_wins_without_partial_publication(
    disposable_mongo,
    monkeypatch,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(imports, scope, "first", [{"id": "a", "text": "A"}])
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    repeated = await _stage(imports, scope, "repeat", [{"id": "a", "text": "A"}])
    assert repeated["counts"]["unchanged"] == 1
    original = (await repository.current(scope, "a")).document.revision
    update = imports.sources.update_one
    raced: list[bool] = []

    async def edit_before_pointer(*args, **kwargs):
        monkeypatch.setattr(imports.sources, "update_one", update)
        await repository.save(
            scope,
            "a",
            sections=("local A",),
            expected_revision=original,
            operation_id="local",
            author_id="editor",
            reason="correction",
        )
        raced.append(True)
        return await update(*args, **kwargs)

    monkeypatch.setattr(imports.sources, "update_one", edit_before_pointer)
    with pytest.raises((SourceConflict, PyMongoError)):
        await imports.activate(
            scope, "owner", repeated["import_id"], repeated["preview_sha256"]
        )
    assert raced == [True]
    assert (await repository.current(scope, "a")).text == "local A"
    assert await imports.receipts.find_one({"_id": repeated["import_id"]}) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_staged_import_is_private_inert_and_exact(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    preview = await _stage_page(
        service,
        scope,
        "first",
        [
            {"id": "a", "text": "A\r\nÄ"},
            {"id": "b", "text": "B"},
        ],
    )
    assert preview["counts"] == {
        "added": 2,
        "changed": 0,
        "unchanged": 0,
        "conflict": 0,
    }
    assert await repository.current(scope, "a") is None
    assert (
        await repository.read_revision(scope, "a", preview["rows"][0]["revision"])
        is None
    )
    record = await service.record(scope, "owner", preview["import_id"], "a")
    assert record["proposed"]["sections"] == ["A\r\nÄ"]
    assert record["current"] is None
    with pytest.raises(ResourceNotFound) as failure:
        await service.preview(scope, "other", preview["import_id"])
    assert failure.value.code == "not_found"
    manifest = await service.manifests.find_one({"_id": preview["import_id"]})
    assert (
        manifest["original_bytes"]
        == _input(
            [
                {"id": "a", "text": "A\r\nÄ"},
                {"id": "b", "text": "B"},
            ]
        )[0]
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_activation_replay_and_local_correction_conflict(disposable_mongo):
    hello = await disposable_mongo.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [{"id": "a", "text": "Petcr"}])
    committed = await service.activate(
        scope, "owner", first["import_id"], first["preview_sha256"]
    )
    assert committed["state"] == "activated"
    assert (await repository.current(scope, "a")).text == "Petcr"
    page, cursor = await repository.list_current(scope, limit=1)
    assert [record.document.document_id for record in page] == ["a"]
    assert cursor is None
    original = (await repository.current(scope, "a")).document.revision
    edit = await repository.save(
        scope,
        "a",
        sections=("Peter",),
        expected_revision=original,
        operation_id="ocr",
        author_id="editor",
        reason="OCR",
    )
    same = await _stage(service, scope, "same", [{"id": "a", "text": "Petcr"}])
    assert same["counts"]["unchanged"] == 1
    await service.activate(scope, "owner", same["import_id"], same["preview_sha256"])
    assert (await repository.current(scope, "a")).document == edit.document
    changed = await _stage(service, scope, "changed", [{"id": "a", "text": "Petro"}])
    assert changed["counts"]["conflict"] == 1
    details = await service.record(scope, "owner", changed["import_id"], "a")
    assert details["base"]["sections"] == ["Petcr"]
    assert details["current"]["sections"] == ["Peter"]
    assert details["proposed"]["sections"] == ["Petro"]
    with pytest.raises(SourceConflict):
        await service.activate(
            scope, "owner", changed["import_id"], changed["preview_sha256"]
        )
    replay = await service.activate(
        scope, "owner", first["import_id"], first["preview_sha256"]
    )
    assert replay["state"] == "activated"
    assert (await repository.current(scope, "a")).document == edit.document


@pytest.mark.integration
@pytest.mark.asyncio
async def test_stale_review_and_unrelated_manual_id_do_not_activate(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    await repository.save(
        scope,
        "a",
        sections=("local",),
        expected_revision=None,
        operation_id="local",
        author_id="editor",
        reason="new",
    )
    preview = await _stage(service, scope, "first", [{"id": "a", "text": "external"}])
    assert preview["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(
            scope, "owner", preview["import_id"], preview["preview_sha256"]
        )
    staged = await _stage(service, scope, "next", [{"id": "b", "text": "upstream"}])
    await repository.save(
        scope,
        "b",
        sections=("local",),
        expected_revision=None,
        operation_id="local-b",
        author_id="editor",
        reason="new",
    )
    with pytest.raises(SourceConflict) as failure:
        await service.activate(
            scope, "owner", staged["import_id"], staged["preview_sha256"]
        )
    assert failure.value.current is None and failure.value.candidate is None
    assert (await repository.current(scope, "b")).text == "local"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_identical_original_adopts_source_lineage_before_changed_page(
    disposable_mongo,
):
    hello = await disposable_mongo.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    original = await repository.bootstrap(
        scope, SourceRecord("a", "rg-original", ("Petcr",))
    )

    identical = await _stage(service, scope, "adopt", [{"id": "a", "text": "Petcr"}])
    assert identical["counts"]["unchanged"] == 1
    await service.activate(
        scope, "owner", identical["import_id"], identical["preview_sha256"]
    )
    assert (await repository.current(scope, "a")).document == original.document
    first_member = (
        await repository.generations.current_members(
            scope,
            ("a",),
            session=None,
        )
    )["a"]
    assert first_member["revision"] == original.document.revision

    identical_again = await _stage(
        service, scope, "same-after-adopt", [{"id": "a", "text": "Petcr"}]
    )
    assert identical_again["counts"]["unchanged"] == 1
    await service.activate(
        scope, "owner", identical_again["import_id"], identical_again["preview_sha256"]
    )
    assert (await repository.current(scope, "a")).document == original.document
    assert len(await repository.history(scope, "a")) == 1

    changed = await _stage(
        service, scope, "changed-after-adopt", [{"id": "a", "text": "Petro"}]
    )
    assert changed["counts"]["changed"] == 1
    await service.activate(
        scope, "owner", changed["import_id"], changed["preview_sha256"]
    )
    assert (await repository.current(scope, "a")).text == "Petro"
    assert (await repository.source_view(scope, "a"))[2] == original.document
    assert (
        await repository.read_revision(scope, "a", original.document.revision)
    ).text == "Petcr"

    current = (await repository.current(scope, "a")).document.revision
    await repository.save(
        scope,
        "a",
        sections=("Peter",),
        expected_revision=current,
        operation_id="local-correction",
        author_id="editor",
        reason="OCR",
    )
    upstream = await _stage(
        service, scope, "changed-with-correction", [{"id": "a", "text": "Petrus"}]
    )
    assert upstream["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(
            scope, "owner", upstream["import_id"], upstream["preview_sha256"]
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_identical_other_source_does_not_take_lineage(disposable_mongo):
    hello = await disposable_mongo.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [{"id": "a", "text": "Same"}])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    before = (await repository.current(scope, "a")).document
    raw, recipe, parsed = _input([{"id": "a", "text": "Same"}])
    page = await service.stage(
        scope=scope,
        owner_id="owner",
        page=ImportPageIdentity(operation_id="other-source"),
        capture=ImportCapture(
            source={
                "kind": "upload",
                "connection_id": "upload-2",
                "locator": "other.json",
            }
        ),
        payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
    )
    second = await service.assemble_generation(
        scope,
        "owner",
        operation_id="other-source-generation",
        page_import_ids=(page["import_id"],),
    )
    assert second["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(
            scope, "owner", second["import_id"], second["preview_sha256"]
        )
    assert (await repository.current(scope, "a")).document == before


@pytest.mark.integration
@pytest.mark.asyncio
async def test_resume_frozen_live_request_and_listing_cursor(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    assert await service.resume(scope, "owner", "page", "a" * 64) is None
    preview = await _stage_page(
        service, scope, "page", [{"id": "a", "text": "A"}], "a" * 64
    )
    resumed = await service.resume(scope, "owner", "page", "a" * 64)
    assert resumed is not None and resumed["import_id"] == preview["import_id"]
    with pytest.raises(InvalidRequest) as failure:
        await service.resume(scope, "owner", "page", "b" * 64)
    assert failure.value.code == "corpus.import.request_reuse"
    await repository.save(
        scope,
        "z",
        sections=("Z",),
        expected_revision=None,
        operation_id="z",
        author_id="editor",
        reason="new",
    )
    await repository.save(
        scope,
        "b",
        sections=("B",),
        expected_revision=None,
        operation_id="b",
        author_id="editor",
        reason="new",
    )
    first, cursor = await repository.list_current(scope, limit=1)
    assert [row.document.document_id for row in first] == ["b"]
    assert cursor is not None
    second, end = await repository.list_current(scope, limit=1, after=cursor)
    assert [row.document.document_id for row in second] == ["z"]
    assert end is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_activation_response_replays_receipt_after_edit(
    disposable_mongo, monkeypatch
):
    injected_failure = ConnectionError("simulated lost HTTP response after commit")
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    staged = await _stage(service, scope, "first", [{"id": "a", "text": "A"}])
    preview = service.preview

    async def lost_response(*args, **kwargs):
        monkeypatch.setattr(service, "preview", preview)
        raise injected_failure

    monkeypatch.setattr(service, "preview", lost_response)
    with pytest.raises(ConnectionError) as failure:
        await service.activate(
            scope, "owner", staged["import_id"], staged["preview_sha256"]
        )
    assert failure.value is injected_failure
    original = (await repository.current(scope, "a")).document.revision
    edit = await repository.save(
        scope,
        "a",
        sections=("local",),
        expected_revision=original,
        operation_id="local",
        author_id="editor",
        reason="fix",
    )
    replay = await service.activate(
        scope, "owner", staged["import_id"], staged["preview_sha256"]
    )
    assert replay["state"] == "activated"
    assert replay["counts"]["added"] == 1
    assert (await repository.current(scope, "a")).document == edit.document


@pytest.mark.integration
@pytest.mark.asyncio
async def test_changed_section_boundaries_create_distinct_revision(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    recipe = ImportRecipe(
        version=1, format="json", id_field="id", text_fields=("first", "second")
    )

    async def stage(op: str, first: str, second: str):
        raw = json.dumps([{"id": "a", "first": first, "second": second}]).encode()
        parsed = parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))
        page = await service.stage(
            scope=scope,
            owner_id="owner",
            page=ImportPageIdentity(operation_id=op),
            capture=ImportCapture(
                source={
                    "kind": "upload",
                    "connection_id": "upload-1",
                    "locator": "segments.json",
                }
            ),
            payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
        )
        return await service.assemble_generation(
            scope,
            "owner",
            operation_id=f"{op}-generation",
            page_import_ids=(page["import_id"],),
        )

    first = await stage("first", "a", "b\nc")
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    second = await stage("second", "a\nb", "c")
    assert first["rows"][0]["text_sha256"] == second["rows"][0]["text_sha256"]
    assert first["rows"][0]["revision"] != second["rows"][0]["revision"]
    assert second["counts"]["changed"] == 1
    await service.activate(
        scope, "owner", second["import_id"], second["preview_sha256"]
    )
    assert (await repository.current(scope, "a")).sections == ("a\nb", "c")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bounded_full_page_activates_atomically(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    rows = [
        {"id": f"d{index:03d}", "text": f"evidence {index}"} for index in range(500)
    ]
    preview = await _stage(service, scope, "full", rows)
    assert preview["counts"]["added"] == 500
    committed = await service.activate(
        scope, "owner", preview["import_id"], preview["preview_sha256"]
    )
    assert committed["state"] == "activated"
    assert len(await repository.current_many(scope, [row["id"] for row in rows])) == 500


@pytest.mark.integration
@pytest.mark.asyncio
async def test_metadata_recipe_refresh_reuses_exact_text_revision(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    service = ImportService(repository, ImportLimits())
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    raw = json.dumps(
        [{"id": "a", "text": "same", "title": "Alpha", "category": "Letter"}]
    ).encode()

    async def stage(op: str, metadata_field: str):
        recipe = ImportRecipe(
            version=1,
            format="json",
            id_field="id",
            text_fields=("text",),
            metadata_fields=(metadata_field,),
        )
        parsed = parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))
        page = await service.stage(
            scope=scope,
            owner_id="owner",
            page=ImportPageIdentity(operation_id=op),
            capture=ImportCapture(
                source={
                    "kind": "upload",
                    "connection_id": "upload-1",
                    "locator": "records.json",
                }
            ),
            payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
        )
        return await service.assemble_generation(
            scope,
            "owner",
            operation_id=f"{op}-generation",
            page_import_ids=(page["import_id"],),
        )

    first = await stage("first", "title")
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    original = (await repository.current(scope, "a")).document
    refreshed = await stage("refresh", "category")
    assert refreshed["recipe_sha256"] != first["recipe_sha256"]
    assert refreshed["rows"][0]["revision"] == original.revision
    assert refreshed["counts"]["unchanged"] == 1
    assert refreshed["rows"][0]["metadata"] == {"category": "Letter"}
    await service.activate(
        scope, "owner", refreshed["import_id"], refreshed["preview_sha256"]
    )
    assert (await repository.current(scope, "a")).document == original
    assert len(await repository.history(scope, "a")) == 1


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_phase, error_type, code, reached",
    [
        (
            "bytes",
            InvalidRequest,
            "corpus.import.byte_limit",
            ("_validate_import_bytes",),
        ),
        (
            "integrity",
            IntegrityViolation,
            "integrity_violation",
            ("_validate_import_bytes",),
        ),
        (
            "source",
            InvalidRequest,
            "corpus.import.source_fields",
            ("_validate_import_bytes", "_validate_source_details"),
        ),
        (
            "rights",
            InvalidRequest,
            "corpus.import.rights",
            ("_validate_import_bytes", "_validate_source_details"),
        ),
        (
            "records",
            InvalidRequest,
            "corpus.import.duplicate_ids",
            (
                "_validate_import_bytes",
                "_validate_source_details",
                "_validate_import_records",
            ),
        ),
    ],
)
async def test_stage_rejects_invalid_phases_in_order_before_writing(
    disposable_mongo,
    monkeypatch,
    invalid_phase,
    error_type,
    code,
    reached,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    scope = CorpusScope("project", "corpus")
    raw, recipe, parsed = _input([{"id": "a", "text": "Exact text"}])
    # Later failures remain present so moving validation cannot change the first
    # reported error or leave inert candidates behind on an invalid request.
    parsed = replace(parsed, records=parsed.records * 2)
    source = {"kind": "upload", "connection_id": "file", "locator": "source"}
    rights = {}
    if invalid_phase in {"bytes", "integrity", "source"}:
        source["unsupported"] = "invalid"
    if invalid_phase == "bytes":
        raw = b""
    elif invalid_phase == "integrity":
        parsed = replace(parsed, source_sha256="0" * 64)
    elif invalid_phase == "rights":
        rights = {"unsupported": "invalid"}
    phases = []

    def observed(name, validate):
        def checked(*args):
            phases.append(name)
            return validate(*args)

        return checked

    for name in (
        "_validate_import_bytes",
        "_validate_source_details",
        "_validate_import_records",
    ):
        monkeypatch.setattr(imports, name, observed(name, getattr(imports, name)))
    with pytest.raises(error_type) as failure:
        await imports.stage(
            scope=scope,
            owner_id="owner",
            page=ImportPageIdentity(operation_id="invalid"),
            capture=ImportCapture(source=source, rights=rights),
            payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
        )
    assert failure.value.code == code
    assert tuple(phases) == reached
    assert await imports.manifests.count_documents({}) == 0
    assert await repository.revisions.count_documents({}) == 0
    assert await repository.heads.count_documents({}) == 0
