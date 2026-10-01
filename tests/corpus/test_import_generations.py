"""Whole-generation page journal, cursor chain and crash replay tests."""

from __future__ import annotations

from datamodel_workflow.corpus.imports.commands import (
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)

import asyncio

import pytest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from datamodel_workflow.corpus.imports.inputs import ImportLimits
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.revision_encoding import corpus_identity_sha256
from tests.support.corpus_imports import _input, _stage, _stage_page

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_two_pages_activate_as_one_generation(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage_page(
        imports, scope, "whole-page-1", [{"id": "a", "text": "A"}]
    )
    second = await _stage_page(
        imports, scope, "whole-page-2", [{"id": "b", "text": "B"}]
    )
    assert await repository.current_many(scope, ("a", "b")) == {}
    whole = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            second["import_id"],
        ),
    )
    sealed = await disposable_mongo.corpus_import_manifests.find_one(
        {"_id": whole["import_id"]}
    )
    assert sealed is not None and "page_import_ids" not in sealed
    refs = (
        await disposable_mongo.corpus_import_page_refs.find(
            {
                "generation_id": whole["import_id"],
            }
        )
        .sort("ordinal", 1)
        .to_list(3)
    )
    assert [ref["page_import_id"] for ref in refs] == [
        first["import_id"],
        second["import_id"],
    ]
    assert whole["counts"] == {
        "added": 2,
        "changed": 0,
        "unchanged": 0,
        "conflict": 0,
        "unresolved_removal": 0,
        "kept_absent": 0,
        "excluded_absent": 0,
    }
    assert await repository.current_many(scope, ("a", "b")) == {}
    activated = await imports.activate(
        scope,
        "owner",
        whole["import_id"],
        whole["preview_sha256"],
    )
    assert activated["state"] == "activated"
    sealed_replay = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            second["import_id"],
        ),
    )
    assert sealed_replay["state"] == "activated"
    assert sealed_replay["preview_sha256"] == whole["preview_sha256"]
    assert [
        row.text for row in (await repository.current_many(scope, ("a", "b"))).values()
    ] == [
        "A",
        "B",
    ]
    assert (
        await disposable_mongo.corpus_heads.count_documents(
            {
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
            }
        )
        == 0
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generation_reservation_replays_after_partial_journal_and_rejects_other_sequence(
    disposable_mongo,
    monkeypatch,
):
    injected_failure = RuntimeError("simulated crash before second journal reference")
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage_page(imports, scope, "page-a", [{"id": "a", "text": "A"}])
    second = await _stage_page(imports, scope, "page-b", [{"id": "b", "text": "B"}])
    alternate = await _stage_page(imports, scope, "page-c", [{"id": "c", "text": "C"}])
    append = imports.journal.append

    async def interrupt_after_first(manifest, ordinal, page):
        if ordinal == 1:
            raise injected_failure
        await append(manifest, ordinal, page)

    monkeypatch.setattr(imports.journal, "append", interrupt_after_first)
    with pytest.raises(RuntimeError) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="whole",
            page_import_ids=(
                first["import_id"],
                second["import_id"],
            ),
        )
    assert failure.value is injected_failure
    assert await repository.generations.members.count_documents({}) == 0
    building = await disposable_mongo.corpus_import_manifests.find_one(
        {
            "kind": "generation_build",
            "operation_id": "whole",
        }
    )
    assert building is not None and "page_import_ids" not in building
    with pytest.raises(SourceConflict) as failure:
        await imports.preview(scope, "owner", building["_id"])
    assert failure.value.current is None and failure.value.candidate is None
    with pytest.raises(ResourceNotFound) as failure:
        await imports.preview(scope, "other", building["_id"])
    assert failure.value.code == "not_found"
    with pytest.raises(SourceConflict) as failure:
        await imports.record(scope, "owner", building["_id"], "a")
    assert failure.value.current is None and failure.value.candidate is None
    with pytest.raises(SourceConflict) as failure:
        await imports.rows(
            scope,
            "owner",
            building["_id"],
            expected_preview_sha256="a" * 64,
            after_id=None,
        )
    assert failure.value.current is None and failure.value.candidate is None
    with pytest.raises(InvalidRequest) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="whole",
            page_import_ids=(
                first["import_id"],
                alternate["import_id"],
            ),
        )
    assert failure.value.code == "corpus.generation.operation_reuse"
    monkeypatch.setattr(imports.journal, "append", append)
    completed = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            second["import_id"],
        ),
    )
    assert completed["counts"]["added"] == 2
    assert await repository.current_many(scope, ("a", "b")) == {}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generation_replays_partial_member_staging_without_publication(
    disposable_mongo,
    monkeypatch,
):
    injected_failure = RuntimeError("simulated crash during member staging")
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage_page(imports, scope, "page-a", [{"id": "a", "text": "A"}])
    second = await _stage_page(imports, scope, "page-b", [{"id": "b", "text": "B"}])
    seal_page = imports.generation_stager.seal_page
    calls = 0

    async def interrupt_after_first(*args):
        nonlocal calls
        if calls:
            raise injected_failure
        calls += 1
        await seal_page(*args)

    monkeypatch.setattr(imports.generation_stager, "seal_page", interrupt_after_first)
    with pytest.raises(RuntimeError) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="whole",
            page_import_ids=(
                first["import_id"],
                second["import_id"],
            ),
        )
    assert failure.value is injected_failure
    assert await repository.current_many(scope, ("a", "b")) == {}
    monkeypatch.setattr(imports.generation_stager, "seal_page", seal_page)
    completed = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            second["import_id"],
        ),
    )
    assert completed["counts"]["added"] == 2
    assert (
        await repository.generations.members.count_documents(
            {
                "generation_id": completed["import_id"],
            }
        )
        == 2
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_different_page_sequences_reserve_only_one_generation(
    disposable_mongo,
    monkeypatch,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage_page(imports, scope, "page-a", [{"id": "a", "text": "A"}])
    second = await _stage_page(imports, scope, "page-b", [{"id": "b", "text": "B"}])
    alternate = await _stage_page(imports, scope, "page-c", [{"id": "c", "text": "C"}])
    reserve = imports.journal.reserve
    both_ready = asyncio.Event()
    entrants = 0

    async def race(proposed):
        nonlocal entrants
        entrants += 1
        if entrants == 2:
            both_ready.set()
        await both_ready.wait()
        return await reserve(proposed)

    monkeypatch.setattr(imports.journal, "reserve", race)
    page_sets = (
        (first["import_id"], second["import_id"]),
        (first["import_id"], alternate["import_id"]),
    )
    results = await asyncio.gather(
        *(
            imports.assemble_generation(
                scope, "owner", operation_id="whole", page_import_ids=pages
            )
            for pages in page_sets
        ),
        return_exceptions=True,
    )
    conflicts = [result for result in results if isinstance(result, InvalidRequest)]
    assert len(conflicts) == 1
    assert conflicts[0].code == "corpus.generation.operation_reuse"
    completed = next(result for result in results if isinstance(result, dict))
    members = await repository.generations.members.find(
        {
            "generation_id": completed["import_id"],
        }
    ).to_list(3)
    assert {member["document_id"] for member in members} in ({"a", "b"}, {"a", "c"})
    assert len(members) == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generation_journal_gap_stays_inert_until_exact_replay(
    disposable_mongo,
    monkeypatch,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    first = await _stage_page(imports, scope, "page-a", [{"id": "a", "text": "A"}])
    second = await _stage_page(imports, scope, "page-b", [{"id": "b", "text": "B"}])
    append = imports.journal.append

    async def omit_first(manifest, ordinal, page):
        if ordinal:
            await append(manifest, ordinal, page)

    monkeypatch.setattr(imports.journal, "append", omit_first)
    with pytest.raises(IntegrityViolation) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="whole",
            page_import_ids=(
                first["import_id"],
                second["import_id"],
            ),
        )
    assert failure.value.code == "integrity_violation"
    refs = await imports.journal.refs.find({}).to_list(None)
    assert [(row["ordinal"], row["page_import_id"]) for row in refs] == [
        (1, second["import_id"])
    ]
    assert await repository.generations.members.count_documents({}) == 0
    monkeypatch.setattr(imports.journal, "append", append)
    completed = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            second["import_id"],
        ),
    )
    assert completed["counts"]["added"] == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_source_advance_during_assembly_keeps_reservation_inert(
    disposable_mongo,
    monkeypatch,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    candidate = await _stage_page(
        imports, scope, "candidate-page", [{"id": "a", "text": "A"}]
    )
    competing = await _stage(imports, scope, "competing", [{"id": "b", "text": "B"}])
    seal_page = imports.generation_stager.seal_page
    advanced = False

    async def advance_source(*args):
        nonlocal advanced
        if not advanced:
            advanced = True
            await imports.activate(
                scope, "owner", competing["import_id"], competing["preview_sha256"]
            )
        await seal_page(*args)

    monkeypatch.setattr(imports.generation_stager, "seal_page", advance_source)
    with pytest.raises(SourceConflict) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="candidate",
            page_import_ids=(candidate["import_id"],),
        )
    assert failure.value.current is None and failure.value.candidate is None
    assert (await repository.current(scope, "b")).text == "B"
    assert await repository.current(scope, "a") is None
    reserved = await disposable_mongo.corpus_import_manifests.find_one(
        {
            "kind": "generation_build",
            "operation_id": "candidate",
        }
    )
    assert reserved is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_existing_array_generation_remains_reviewable_and_replayable(
    disposable_mongo,
):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    page = await _stage_page(imports, scope, "page", [{"id": "a", "text": "A"}])
    whole = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(page["import_id"],),
    )
    staged = await disposable_mongo.corpus_import_manifests.find_one(
        {"_id": page["import_id"]}
    )
    assert staged is not None
    old_hashes = [(staged["source_sha256"], staged["fingerprint"])]
    old_fingerprint = corpus_identity_sha256(
        (
            imports.reviewer.identity(scope, "owner"),
            "whole",
            (page["import_id"],),
            old_hashes,
            None,
            0,
        )
    )
    await disposable_mongo.corpus_import_manifests.update_one(
        {"_id": whole["import_id"]},
        {
            "$set": {
                "page_import_ids": [page["import_id"]],
                "page_digest": corpus_identity_sha256((old_hashes,)),
                "fingerprint": old_fingerprint,
            },
            "$unset": {"page_count": ""},
        },
    )
    await disposable_mongo.corpus_import_page_refs.delete_many(
        {
            "generation_id": whole["import_id"],
        }
    )
    legacy = await imports.preview(scope, "owner", whole["import_id"])
    assert legacy["counts"]["added"] == 1
    await imports.activate(scope, "owner", whole["import_id"], legacy["preview_sha256"])
    replay = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(page["import_id"],),
    )
    assert replay["state"] == "activated"
    assert replay["preview_sha256"] == legacy["preview_sha256"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_missing_refresh_row_is_retained_and_seal_replay_is_stable(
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
            {"id": "a", "text": "A"},
            {"id": "b", "text": "B"},
        ],
    )
    await imports.activate(scope, "owner", first["import_id"], first["preview_sha256"])
    page = await _stage_page(
        imports, scope, "refresh-page", [{"id": "a", "text": "A2"}]
    )
    with pytest.raises(InvalidRequest) as failure:
        await imports.activate(
            scope, "owner", page["import_id"], page["preview_sha256"]
        )
    assert failure.value.code == "corpus.import.generation_required"
    generation = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="refresh-generation",
        page_import_ids=(page["import_id"],),
    )
    replay = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="refresh-generation",
        page_import_ids=(page["import_id"],),
    )
    assert replay["preview_sha256"] == generation["preview_sha256"]
    assert generation["counts"]["unresolved_removal"] == 1
    assert any(
        row["document_id"] == "b" and row["status"] == "unresolved_removal"
        for row in generation["rows"]
    )
    with pytest.raises(SourceConflict) as failure:
        await imports.activate(
            scope, "owner", generation["import_id"], generation["preview_sha256"]
        )
    assert failure.value.current is None and failure.value.candidate is None
    assert (await repository.current(scope, "a")).text == "A"
    assert (await repository.current(scope, "b")).text == "B"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_nonterminal_mongo_page_cannot_seal_or_publish(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    raw, recipe, parsed = _input([{"id": "a", "text": "A"}])
    page = await imports.stage(
        scope=scope,
        owner_id="owner",
        page=ImportPageIdentity(operation_id="mongo-page", next_after="a"),
        capture=ImportCapture(
            source={
                "kind": "installed_mongo",
                "connection_id": "installed",
                "locator": "archive.records",
            }
        ),
        payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
    )
    with pytest.raises(InvalidRequest) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="mongo-whole",
            page_import_ids=(page["import_id"],),
        )
    assert failure.value.code == "corpus.generation.terminal_required"
    assert await repository.generations.members.count_documents({}) == 0
    assert await repository.current(scope, "a") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_independent_terminal_mongo_pages_cannot_form_one_chain(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    source = {
        "kind": "installed_mongo",
        "connection_id": "installed",
        "locator": "archive.records",
    }
    pages = []
    for identifier in ("a", "b"):
        raw, recipe, parsed = _input([{"id": identifier, "text": identifier.upper()}])
        page = await imports.stage(
            scope=scope,
            owner_id="owner",
            page=ImportPageIdentity(
                operation_id=f"page-{identifier}", after_id=None, next_after=None
            ),
            capture=ImportCapture(source=source),
            payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
        )
        pages.append(page["import_id"])
    with pytest.raises(InvalidRequest) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="false-chain",
            page_import_ids=tuple(pages),
        )
    assert failure.value.code == "corpus.generation.cursor_chain"
    assert await repository.generations.members.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_ordered_terminal_mongo_chain_seals_one_generation(disposable_mongo):
    repository = CorpusRepository(disposable_mongo)
    imports = ImportService(repository, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    source = {
        "kind": "installed_mongo",
        "connection_id": "installed",
        "locator": "archive.records",
    }

    async def page(
        op: str, identifier: str, after: str | None, next_after: str | None
    ) -> dict:
        raw, recipe, parsed = _input([{"id": identifier, "text": identifier.upper()}])
        return await imports.stage(
            scope=scope,
            owner_id="owner",
            page=ImportPageIdentity(
                operation_id=op, after_id=after, next_after=next_after
            ),
            capture=ImportCapture(source=source),
            payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
        )

    first = await page("page-a", "a", None, "a")
    last = await page("page-b", "b", "a", None)
    with pytest.raises(InvalidRequest) as failure:
        await imports.assemble_generation(
            scope,
            "owner",
            operation_id="wrong-order",
            page_import_ids=(last["import_id"], first["import_id"]),
        )
    assert failure.value.code == "corpus.generation.cursor_chain"
    whole = await imports.assemble_generation(
        scope,
        "owner",
        operation_id="whole",
        page_import_ids=(
            first["import_id"],
            last["import_id"],
        ),
    )
    assert whole["activation_ready"] and whole["counts"]["added"] == 2
    assert await repository.current_many(scope, ("a", "b")) == {}
    await imports.activate(scope, "owner", whole["import_id"], whole["preview_sha256"])
    assert [
        row.text for row in (await repository.current_many(scope, ("a", "b"))).values()
    ] == [
        "A",
        "B",
    ]
