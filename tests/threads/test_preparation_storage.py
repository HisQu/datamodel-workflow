"""Offline proof of immutable preparation references and exact executable replay."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bson import BSON

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.datamodel_snapshots.models import PinnedSource
from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.modelling import renderable_modelling_stage_messages
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.preparation_storage import PreparationStorage
from datamodel_workflow.threads.prepared import make_attempt, prepared_payload
from datamodel_workflow.threads.queue import queued_work
from datamodel_workflow.threads.records import stored_item, stored_thread
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.annotation import prepared_annotation
from tests.support.extraction import PROMPT, extraction_contract, extraction_source
from tests.support.extraction import SOURCE as EXTRACTION_SOURCE
from tests.support.frozen_storage import CachedBlobs, prepared_modelling


def prepared_extraction():
    candidate = prepare_candidate(
        prompt_source=EXTRACTION_SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    return prepare_extraction(
        candidate,
        source=extraction_source(),
        intent="Extract people.",
        selection=CompletionSelection(provider="test", model="test"),
    )


@pytest.mark.asyncio
async def test_recorded_extraction_hydration_never_calls_current_semantic_owners(
    monkeypatch,
):
    prepared = prepared_extraction()
    from datamodel_workflow.extraction import candidate

    def forbidden(*args, **kwargs):
        pytest.fail("recorded hydration consulted current semantic policy")

    for name in (
        "verify_candidate",
        "report_identity",
        "parse_prompt_set",
        "resolve_installed_pipeline",
        "resolve_prompt_blocks",
    ):
        monkeypatch.setattr(candidate, name, forbidden)
    codec = PreparationStorage(CachedBlobs())
    stored = await codec.store(prepared)
    assert (await codec.load(stored)).model_dump_json() == prepared.model_dump_json()
    for changed in (
        replace(
            prepared.candidate, prompt_text=prepared.candidate.prompt_text + "\nchanged"
        ),
        replace(prepared.candidate, contract_sha256="0" * 64),
        replace(prepared.candidate, candidate_sha256="0" * 64),
    ):
        with pytest.raises(IntegrityViolation) as rejection:
            await codec.store(prepared.model_copy(update={"candidate": changed}))
        assert rejection.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "prepare", [prepared_annotation, prepared_modelling, prepared_extraction]
)
@pytest.mark.asyncio
async def test_preparation_round_trip_keeps_exact_payload_identity_and_messages(
    prepare,
):
    blobs = CachedBlobs()
    codec = PreparationStorage(blobs)
    prepared = prepare()
    original = prepared_payload(prepared)
    stored = await codec.store(prepared)
    restored = await codec.load(stored)
    assert prepared_payload(restored) == original
    assert restored.model_dump_json() == prepared.model_dump_json()
    assert json_sha256(prepared_payload(restored)) == json_sha256(original)
    if stored.kind == "datamodel":
        assert restored.input_sha256 == prepared.input_sha256
        assert restored.resolved_workflow_sha256 == prepared.resolved_workflow_sha256
        assert tuple(renderable_modelling_stage_messages(restored)) == tuple(
            renderable_modelling_stage_messages(prepared)
        )
    before = len(blobs.cache.blobs.data)
    assert await codec.store(prepared) == stored
    assert len(blobs.cache.blobs.data) == before


@pytest.mark.asyncio
async def test_compact_modelling_root_contains_references_not_closure_or_rendered_bytes():
    blobs = CachedBlobs()
    codec = PreparationStorage(blobs)
    prepared = prepared_modelling()
    # Preexisting Git rows are reused by SHA, not copied to a parallel preparation store.
    for file in prepared.inputs.target.base.modules:
        blobs.cache.put_source(
            PinnedSource(
                repository="HisQu/test",
                commit_sha="a" * 40,
                path=file.path,
                content=file.content,
            )
        )
    stored = await codec.store(prepared)
    root_bytes = await blobs.get_blob(stored.payload.sha256)
    root = json.loads(root_bytes)
    for source, reference in zip(
        prepared.inputs.target.base.modules,
        root["inputs"]["target"]["base"]["modules"],
        strict=True,
    ):
        assert reference["content"] == {"path": source.path, "sha256": source.sha256}
        assert source.content not in root_bytes
        assert f"frozen:{source.sha256}" not in blobs.cache.blobs.data
    base = root["inputs"]["target"]["base"]
    assert set(base["manifest_json"]) == {"path", "sha256"}
    assert set(base["cqs"]) == {"path", "sha256"}
    assert root["inputs"]["context"]["context_text"]["sha256"] == utf8_sha256(
        prepared.inputs.context.context_text
    )
    assert (
        root["inputs"]["context"]["context_text"]["sha256"]
        == root["resolved_workflow"]["rendered_inputs"]["common_values"][
            "datamodel.relevant"
        ]["sha256"]
    )
    assert prepared.inputs.context.context_text.encode() not in root_bytes


@pytest.mark.parametrize("corruption", ["missing", "bytes", "metadata", "path"])
@pytest.mark.asyncio
async def test_preparation_fails_closed_on_missing_corrupt_or_readdressed_facts(
    corruption,
):
    blobs = CachedBlobs()
    codec = PreparationStorage(blobs)
    stored = await codec.store(prepared_modelling())
    root = json.loads(await blobs.get_blob(stored.payload.sha256))
    address = root["inputs"]["target"]["base"]["modules"][0]["content"]["sha256"]
    if corruption == "missing":
        del blobs.cache.blobs.data[f"frozen:{address}"]
    elif corruption == "bytes":
        blobs.cache.blobs.data[f"frozen:{address}"]["content"] = b"changed bytes"
    elif corruption == "metadata":
        stored = stored.model_copy(update={"input_sha256": "0" * 64})
    else:
        root["inputs"]["target"]["base"]["modules"][0]["content"]["path"] = "other.ttl"
        altered = await codec.freeze_text(json.dumps(root), "@frozen/preparation.json")
        from datamodel_workflow.threads.preparation_storage import FrozenBlobRef

        stored = stored.model_copy(
            update={"payload": FrozenBlobRef.model_validate(altered)}
        )
    with pytest.raises(IntegrityViolation) as failure:
        await codec.load(stored)
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_pending_attempt_hydrates_in_scope_without_second_thread_payload():
    blobs = CachedBlobs()
    codec = PreparationStorage(blobs)
    prepared = prepared_modelling()
    saved = await codec.store(prepared)
    at = datetime(2026, 9, 30, tzinfo=UTC)
    documents = tuple(source.document for source in prepared.inputs.evidence.sources)
    raw, first = ThreadRepository.initial_documents(
        ThreadCreate(
            thread_id="pending",
            project_id="rg",
            owner_id="alice",
            task="datamodel",
            branch="proposal",
            documents=documents,
            initial_message="Model the source.",
        ),
        at,
    )
    attempt = make_attempt(prepared, (first["item_id"],))
    body, changes = ThreadRepository.attempt_state(
        attempt, queued_work(saved, WorkerPolicy(), at), saved
    )
    item = ThreadRepository.item_document(
        "pending", attempt.attempt_id, 2, "attempt", body, at
    )
    raw.update(**changes, pending_item=item, next_sequence=3, revision=2)
    assert "prepared" not in raw["work"]
    assert raw["work"]["attempt_item_id"] == attempt.attempt_id
    assert len(BSON.encode(raw)) < 50_000
    assert len(BSON.encode(item)) < 50_000
    item_record = stored_item(item)
    assert item_record.type == "attempt" and item_record.body.prepared == saved

    async def scoped_find(selector):
        return (
            raw
            if all(raw.get(key) == value for key, value in selector.items())
            else None
        )

    items = SimpleNamespace(
        find_one=AsyncMock(side_effect=AssertionError("pending item must win"))
    )
    repository = ThreadRepository(
        {"threads": SimpleNamespace(find_one=scoped_find), "thread_items": items},
        preparation_storage=codec,
    )
    thread = stored_thread(raw)
    assert await repository.prepared_for(thread) == prepared
    assert await repository.prepared_for(thread, attempt.attempt_id) == prepared
    items.find_one.assert_not_awaited()
    with pytest.raises(ResourceNotFound):
        await repository.prepared_for(thread.model_copy(update={"owner_id": "bob"}))
    assert ThreadScope(project_id="rg", owner_id="alice") == ThreadScope(
        project_id=thread.project_id, owner_id=thread.owner_id
    )
