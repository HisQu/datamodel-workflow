"""Import staging, review and atomic activation against disposable local Mongo."""

from __future__ import annotations

import json

import pytest

from src.datamodel_workflow.corpus.import_inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from src.datamodel_workflow.corpus.import_service import ImportService
from src.datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from src.datamodel_workflow.corpus.repository import CorpusRepository
from src.datamodel_workflow.corpus.service import CorpusService
from src.datamodel_workflow.projects.corpus_sources import SourceRecord

pytest_plugins = ("tests.wp5_fixtures",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_seed_capture_rereads_all_heads_after_concurrent_import(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    imports = ImportService(repository)
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(imports, scope, "seed-first", [{"id": "a", "text": "Old A"}])
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    next_import = await _stage(imports, scope, "seed-next", [
        {"id": "a", "text": "New A"}, {"id": "b", "text": "New B"},
    ])

    class ConcurrentSeed:
        async def read_current_many(self, ids):
            assert ids == ["b"]
            await imports.activate(scope, "owner", next_import["import_id"], next_import["preview_sha256"])
            return {"b": SourceRecord("b", "old-b", ("Old B",))}

    corpus = CorpusService(repository, scope, ConcurrentSeed())
    loaded = await corpus.read_current_many(("a", "b"))
    assert loaded["a"].sections == ("New A",)
    assert loaded["b"].sections == ("New B",)


def _input(rows: list[dict[str, str]]) -> tuple[bytes, ImportRecipe, object]:
    raw = json.dumps(rows, ensure_ascii=False).encode("utf-8")
    recipe = ImportRecipe(version=1, format="json", id_field="id", text_fields=("text",))
    return raw, recipe, parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))


async def _stage(service: ImportService, scope: CorpusScope, op: str,
                 rows: list[dict[str, str]], request_sha256: str | None = None) -> dict:
    raw, recipe, parsed = _input(rows)
    return await service.stage(
        scope=scope, owner_id="owner", operation_id=op,
        source={"kind": "upload", "connection_id": "upload-1", "locator": "records.json"},
        raw=raw, recipe=recipe, parsed=parsed, request_sha256=request_sha256,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_staged_import_is_private_inert_and_exact(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    preview = await _stage(service, scope, "first", [
        {"id": "a", "text": "A\r\nÄ"}, {"id": "b", "text": "B"},
    ])
    assert preview["counts"] == {"added": 2, "changed": 0, "unchanged": 0, "conflict": 0}
    assert await repository.current(scope, "a") is None
    assert await repository.read_revision(scope, "a", preview["rows"][0]["revision"]) is None
    record = await service.record(scope, "owner", preview["import_id"], "a")
    assert record["proposed"]["sections"] == ["A\r\nÄ"]
    assert record["current"] is None
    with pytest.raises(LookupError):
        await service.preview(scope, "other", preview["import_id"])
    manifest = await service.manifests.find_one({"_id": preview["import_id"]})
    assert manifest["original_bytes"] == _input([
        {"id": "a", "text": "A\r\nÄ"}, {"id": "b", "text": "B"},
    ])[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_activation_replay_and_local_correction_conflict(disposable_wp5_db):
    hello = await disposable_wp5_db.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [{"id": "a", "text": "Petcr"}])
    committed = await service.activate(scope, "owner", first["import_id"],
                                       first["preview_sha256"])
    assert committed["state"] == "activated"
    assert (await repository.current(scope, "a")).text == "Petcr"
    page, cursor = await repository.list_current(scope, limit=1)
    assert [record.document.document_id for record in page] == ["a"]
    assert cursor is None
    original = (await repository.current(scope, "a")).document.revision
    edit = await repository.save(scope, "a", sections=("Peter",), expected_revision=original,
                                 operation_id="ocr", author_id="editor", reason="OCR")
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
        await service.activate(scope, "owner", changed["import_id"],
                               changed["preview_sha256"])
    replay = await service.activate(scope, "owner", first["import_id"],
                                    first["preview_sha256"])
    assert replay["state"] == "activated"
    assert (await repository.current(scope, "a")).document == edit.document


@pytest.mark.integration
@pytest.mark.asyncio
async def test_stale_review_and_unrelated_manual_id_do_not_activate(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    await repository.save(scope, "a", sections=("local",), expected_revision=None,
                          operation_id="local", author_id="editor", reason="new")
    preview = await _stage(service, scope, "first", [{"id": "a", "text": "external"}])
    assert preview["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(scope, "owner", preview["import_id"],
                               preview["preview_sha256"])
    staged = await _stage(service, scope, "next", [{"id": "b", "text": "upstream"}])
    await repository.save(scope, "b", sections=("local",), expected_revision=None,
                          operation_id="local-b", author_id="editor", reason="new")
    with pytest.raises(SourceConflict, match="stale"):
        await service.activate(scope, "owner", staged["import_id"],
                               staged["preview_sha256"])
    assert (await repository.current(scope, "b")).text == "local"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_changed_source_lineage_stales_review_without_text_change(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [
        {"id": "a", "text": "A"}, {"id": "b", "text": "B"},
    ])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    repeated = await _stage(service, scope, "repeat", [
        {"id": "a", "text": "A"}, {"id": "b", "text": "B"},
    ])
    assert repeated["counts"]["unchanged"] == 2
    before = await repository.read_heads(scope, ("a", "b"))
    await repository.heads.update_one(
        {"_id": before["b"]["_id"]},
        {"$set": {"upstream_source_key": "different-source"}},
    )
    with pytest.raises(SourceConflict, match="stale"):
        await service.activate(scope, "owner", repeated["import_id"],
                               repeated["preview_sha256"])
    assert await service.receipts.find_one({"_id": repeated["import_id"]}) is None
    assert (await repository.current(scope, "a")).text == "A"
    assert (await repository.current(scope, "b")).text == "B"
    assert (await repository.read_heads(scope, ("a",)))["a"] == before["a"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_identical_original_adopts_source_lineage_before_changed_page(disposable_wp5_db):
    hello = await disposable_wp5_db.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    original = await repository.bootstrap(scope, SourceRecord("a", "rg-original", ("Petcr",)))

    identical = await _stage(service, scope, "adopt", [{"id": "a", "text": "Petcr"}])
    assert identical["counts"]["unchanged"] == 1
    await service.activate(scope, "owner", identical["import_id"], identical["preview_sha256"])
    head = (await repository.read_heads(scope, ("a",)))["a"]
    assert head["upstream_revision"] == original.document.revision
    assert head["upstream_source_key"]
    assert (await repository.current(scope, "a")).document == original.document

    identical_again = await _stage(service, scope, "same-after-adopt", [{"id": "a", "text": "Petcr"}])
    assert identical_again["counts"]["unchanged"] == 1
    await service.activate(scope, "owner", identical_again["import_id"],
                           identical_again["preview_sha256"])
    repeated_head = (await repository.read_heads(scope, ("a",)))["a"]
    assert repeated_head["current_revision"] == original.document.revision
    assert repeated_head["upstream_revision"] == original.document.revision
    assert repeated_head["sequence"] == head["sequence"]

    changed = await _stage(service, scope, "changed-after-adopt", [{"id": "a", "text": "Petro"}])
    assert changed["counts"]["changed"] == 1
    await service.activate(scope, "owner", changed["import_id"], changed["preview_sha256"])
    assert (await repository.current(scope, "a")).text == "Petro"
    assert (await repository.original(scope, "a")) == original.document
    assert (await repository.read_revision(scope, "a", original.document.revision)).text == "Petcr"

    current = (await repository.current(scope, "a")).document.revision
    await repository.save(scope, "a", sections=("Peter",), expected_revision=current,
                          operation_id="local-correction", author_id="editor", reason="OCR")
    upstream = await _stage(service, scope, "changed-with-correction", [{"id": "a", "text": "Petrus"}])
    assert upstream["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(scope, "owner", upstream["import_id"], upstream["preview_sha256"])


@pytest.mark.integration
@pytest.mark.asyncio
async def test_identical_other_source_does_not_take_lineage(disposable_wp5_db):
    hello = await disposable_wp5_db.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [{"id": "a", "text": "Same"}])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    head_before = (await repository.read_heads(scope, ("a",)))["a"]
    raw, recipe, parsed = _input([{"id": "a", "text": "Same"}])
    second = await service.stage(
        scope=scope, owner_id="owner", operation_id="other-source",
        source={"kind": "upload", "connection_id": "upload-2", "locator": "other.json"},
        raw=raw, recipe=recipe, parsed=parsed,
    )
    assert second["counts"]["conflict"] == 1
    with pytest.raises(SourceConflict):
        await service.activate(scope, "owner", second["import_id"], second["preview_sha256"])
    head_after = (await repository.read_heads(scope, ("a",)))["a"]
    assert head_after["upstream_source_key"] == head_before["upstream_source_key"]
    assert head_after["upstream_revision"] == head_before["upstream_revision"]
    assert (await repository.current(scope, "a")).document.revision == head_before["current_revision"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_resume_frozen_live_request_and_listing_cursor(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    assert await service.resume(scope, "owner", "page", "a" * 64) is None
    preview = await _stage(service, scope, "page", [{"id": "a", "text": "A"}], "a" * 64)
    resumed = await service.resume(scope, "owner", "page", "a" * 64)
    assert resumed is not None and resumed["import_id"] == preview["import_id"]
    with pytest.raises(ValueError, match="different live request"):
        await service.resume(scope, "owner", "page", "b" * 64)
    await repository.save(scope, "z", sections=("Z",), expected_revision=None,
                          operation_id="z", author_id="editor", reason="new")
    await repository.save(scope, "b", sections=("B",), expected_revision=None,
                          operation_id="b", author_id="editor", reason="new")
    first, cursor = await repository.list_current(scope, limit=1)
    assert [row.document.document_id for row in first] == ["b"]
    assert cursor is not None
    second, end = await repository.list_current(scope, limit=1, after=cursor)
    assert [row.document.document_id for row in second] == ["z"]
    assert end is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_failed_activation_rolls_back_all_heads(disposable_wp5_db):
    hello = await disposable_wp5_db.command("hello")
    if not hello.get("setName"):
        pytest.skip("local Mongo integration fixture is not a replica set")
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    preview = await _stage(service, scope, "rollback", [
        {"id": "a", "text": "A"}, {"id": "b", "text": "B"},
    ])
    second = preview["rows"][1]
    await repository.revisions.delete_one({
        "document_id": "b", "document.revision": second["revision"],
    })
    with pytest.raises(RuntimeError, match="missing or already active"):
        await service.activate(scope, "owner", preview["import_id"],
                               preview["preview_sha256"])
    assert await repository.current(scope, "a") is None
    assert await repository.current(scope, "b") is None
    assert await service.receipts.find_one({"_id": preview["import_id"]}) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_edit_of_unchanged_row_aborts_review(disposable_wp5_db, monkeypatch):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [{"id": "a", "text": "A"}])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    unchanged = await _stage(service, scope, "unchanged", [{"id": "a", "text": "A"}])
    assert unchanged["counts"]["unchanged"] == 1
    original = (await repository.current(scope, "a")).document.revision
    bulk = repository.heads.bulk_write
    raced: list[str] = []

    async def race(ops, *args, **kwargs):
        raced.append("unchanged")
        monkeypatch.setattr(repository.heads, "bulk_write", bulk)
        await repository.save(scope, "a", sections=("local",),
                              expected_revision=original, operation_id="local",
                              author_id="editor", reason="fix")
        return await bulk(ops, *args, **kwargs)

    monkeypatch.setattr(repository.heads, "bulk_write", race)
    with pytest.raises(SourceConflict, match="stale"):
        await service.activate(scope, "owner", unchanged["import_id"],
                               unchanged["preview_sha256"])
    assert raced == ["unchanged"]
    assert (await repository.current(scope, "a")).text == "local"
    assert await service.receipts.find_one({"_id": unchanged["import_id"]}) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_edit_of_changed_row_rolls_back_other_row(disposable_wp5_db, monkeypatch):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [
        {"id": "a", "text": "A"}, {"id": "b", "text": "B"},
    ])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    changed = await _stage(service, scope, "changed", [
        {"id": "a", "text": "A2"}, {"id": "b", "text": "B2"},
    ])
    original_b = (await repository.current(scope, "b")).document.revision
    bulk = repository.heads.bulk_write
    raced: list[str] = []

    async def race(ops, *args, **kwargs):
        raced.append("changed")
        monkeypatch.setattr(repository.heads, "bulk_write", bulk)
        await repository.save(scope, "b", sections=("local B",),
                              expected_revision=original_b, operation_id="local-b",
                              author_id="editor", reason="fix")
        return await bulk(ops, *args, **kwargs)

    monkeypatch.setattr(repository.heads, "bulk_write", race)
    with pytest.raises(SourceConflict, match="stale"):
        await service.activate(scope, "owner", changed["import_id"],
                               changed["preview_sha256"])
    assert raced == ["changed"]
    assert (await repository.current(scope, "a")).text == "A"
    assert (await repository.current(scope, "b")).text == "local B"
    assert await service.receipts.find_one({"_id": changed["import_id"]}) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_activation_response_replays_receipt_after_edit(disposable_wp5_db, monkeypatch):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    staged = await _stage(service, scope, "first", [{"id": "a", "text": "A"}])
    preview = service.preview

    async def lost_response(*args, **kwargs):
        monkeypatch.setattr(service, "preview", preview)
        raise ConnectionError("simulated lost HTTP response after commit")

    monkeypatch.setattr(service, "preview", lost_response)
    with pytest.raises(ConnectionError, match="lost HTTP response"):
        await service.activate(scope, "owner", staged["import_id"], staged["preview_sha256"])
    original = (await repository.current(scope, "a")).document.revision
    edit = await repository.save(scope, "a", sections=("local",), expected_revision=original,
                                 operation_id="local", author_id="editor", reason="fix")
    replay = await service.activate(scope, "owner", staged["import_id"],
                                    staged["preview_sha256"])
    assert replay["state"] == "activated"
    assert replay["counts"]["added"] == 1
    assert (await repository.current(scope, "a")).document == edit.document


@pytest.mark.integration
@pytest.mark.asyncio
async def test_changed_section_boundaries_create_distinct_revision(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    recipe = ImportRecipe(version=1, format="json", id_field="id",
                          text_fields=("first", "second"))

    async def stage(op: str, first: str, second: str):
        raw = json.dumps([{"id": "a", "first": first, "second": second}]).encode()
        parsed = parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))
        return await service.stage(
            scope=scope, owner_id="owner", operation_id=op,
            source={"kind": "upload", "connection_id": "upload-1", "locator": "segments.json"},
            raw=raw, recipe=recipe, parsed=parsed,
        )

    first = await stage("first", "a", "b\nc")
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    second = await stage("second", "a\nb", "c")
    assert first["rows"][0]["text_sha256"] == second["rows"][0]["text_sha256"]
    assert first["rows"][0]["revision"] != second["rows"][0]["revision"]
    assert second["counts"]["changed"] == 1
    await service.activate(scope, "owner", second["import_id"], second["preview_sha256"])
    assert (await repository.current(scope, "a")).sections == ("a\nb", "c")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pending_repair_rereads_one_coherent_head_snapshot(disposable_wp5_db, monkeypatch):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage(service, scope, "first", [
        {"id": "b", "text": "B"}, {"id": "c", "text": "C"},
    ])
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    next_import = await _stage(service, scope, "next", [
        {"id": "b", "text": "B2"}, {"id": "c", "text": "C2"},
    ])
    await repository.save(scope, "a", sections=("old",), expected_revision=None,
                          operation_id="a", author_id="editor", reason="new")

    def crash(step):
        if step == "head":
            raise RuntimeError("interrupted before pending repair")

    with pytest.raises(RuntimeError, match="interrupted"):
        await CorpusRepository(disposable_wp5_db, after_step=crash).save(
            scope, "a", sections=("new",), expected_revision=(
                await repository.current(scope, "a")).document.revision,
            operation_id="a-edit", author_id="editor", reason="fix",
        )
    repair = repository._flush_pending
    activated: list[bool] = []

    async def repair_then_import(head):
        await repair(head)
        if head["document_id"] == "a" and not activated:
            activated.append(True)
            # The manual save changed the corpus visibility version after the
            # original preview. Review again before publishing this import.
            refreshed = await service.preview(scope, "owner", next_import["import_id"])
            await service.activate(scope, "owner", next_import["import_id"],
                                   refreshed["preview_sha256"])

    monkeypatch.setattr(repository, "_flush_pending", repair_then_import)
    heads = await repository.read_heads(scope, ["a", "b", "c"])
    assert activated == [True]
    assert heads["a"]["pending_revision"] is None
    assert heads["b"]["current_revision"] == next_import["rows"][0]["revision"]
    assert heads["c"]["current_revision"] == next_import["rows"][1]["revision"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bounded_full_page_activates_atomically(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    rows = [{"id": f"d{index:03d}", "text": f"evidence {index}"}
            for index in range(500)]
    preview = await _stage(service, scope, "full", rows)
    assert preview["counts"]["added"] == 500
    committed = await service.activate(scope, "owner", preview["import_id"],
                                       preview["preview_sha256"])
    assert committed["state"] == "activated"
    assert len(await repository.current_many(scope, [row["id"] for row in rows])) == 500


@pytest.mark.integration
@pytest.mark.asyncio
async def test_metadata_recipe_refresh_reuses_exact_text_revision(disposable_wp5_db):
    repository = CorpusRepository(disposable_wp5_db)
    service = ImportService(repository)
    await service.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    raw = json.dumps([{"id": "a", "text": "same", "title": "Alpha",
                       "category": "Letter"}]).encode()

    async def stage(op: str, metadata_field: str):
        recipe = ImportRecipe(version=1, format="json", id_field="id",
                              text_fields=("text",), metadata_fields=(metadata_field,))
        parsed = parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000))
        return await service.stage(
            scope=scope, owner_id="owner", operation_id=op,
            source={"kind": "upload", "connection_id": "upload-1", "locator": "records.json"},
            raw=raw, recipe=recipe, parsed=parsed,
        )

    first = await stage("first", "title")
    await service.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    original = (await repository.current(scope, "a")).document
    refreshed = await stage("refresh", "category")
    assert refreshed["recipe_sha256"] != first["recipe_sha256"]
    assert refreshed["rows"][0]["revision"] == original.revision
    assert refreshed["counts"]["unchanged"] == 1
    assert refreshed["rows"][0]["metadata"] == {"category": "Letter"}
    await service.activate(scope, "owner", refreshed["import_id"],
                           refreshed["preview_sha256"])
    assert (await repository.current(scope, "a")).document == original
    assert len(await repository.history(scope, "a")) == 1
