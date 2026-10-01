"""Saved output bytes reuse preparation units and remain compact through recovery."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json
from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from bson import BSON
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import CheckpointPersistence, run_modelling
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.threads.item_storage import ItemStorage
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.modelling import model_response, plan_response
from tests.support.frozen_storage import CachedBlobs, prepared_modelling
from datamodel_workflow.threads.preparation_storage import PreparationStorage


@pytest_asyncio.fixture
async def frozen_outputs():
    prepared = prepared_modelling()
    checkpoints = []

    async def save(checkpoint, pause):
        checkpoints.append(checkpoint)

    adapter = MockAdapter(
        [
            CompletionResponse(message=Message(role="assistant", content=value))
            for value in (plan_response(), model_response())
        ]
    )
    result = await run_modelling(
        prepared,
        execution=ProviderExecution(CompletionService(adapter)),
        checkpoint=CheckpointPersistence(run_id="attempt", on_checkpoint=save),
        bounded_executor=run_bounded,
    )
    output = encode_modelling_result(prepared, result)
    assert len(checkpoints) == 2
    blobs = CachedBlobs()
    preparations = PreparationStorage(blobs)
    await preparations.store(prepared)
    return prepared, output, checkpoints, blobs, ItemStorage(preparations)


def item(kind, body):
    return stored_item(
        ThreadRepository.item_document(
            "thread", kind, 2, kind, body, datetime(2026, 9, 30, tzinfo=UTC)
        )
    )


@pytest.mark.asyncio
async def test_output_and_checkpoint_share_original_units_and_hashes(frozen_outputs):
    prepared, output, checkpoints, blobs, storage = frozen_outputs
    draft = item(
        "draft",
        {
            "attempt_id": "attempt",
            "revision": 1,
            "content": output.model_dump(mode="json"),
        },
    )
    saved_draft = await storage.freeze(draft)
    saved_checkpoint = await storage.freeze(
        item("stage_checkpoint", checkpoints[-1].model_dump(mode="json"))
    )
    for saved in (saved_draft, saved_checkpoint):
        assert len(BSON.encode(saved)) < 5_000
        restored = await storage.item(saved)
        assert restored.body.model_dump(mode="json", exclude_unset=True) == (
            draft.body.model_dump(mode="json", exclude_unset=True)
            if saved["type"] == "draft"
            else checkpoints[-1].model_dump(mode="json")
        )
        assert restored.storage_document() == saved
        assert await storage.freeze(restored) == saved
        caller_copy = restored.storage_document()
        caller_copy["body"]["revision" if restored.type == "draft" else "ordinal"] = 99
        assert restored.storage_document() == saved
        changed = restored.model_copy(
            update={
                "body": restored.body.model_copy(
                    update={"revision": 2}
                    if restored.type == "draft"
                    else {"ordinal": 99}
                )
            }
        )
        with pytest.raises(IntegrityViolation) as rejection:
            changed.storage_document()
        assert rejection.value.code == "integrity_violation"
        with pytest.raises(IntegrityViolation) as rejection:
            await storage.freeze(changed)
        assert rejection.value.code == "integrity_violation"
    restored = await storage.item(saved_draft)
    tampered_projection = deepcopy(saved_draft)
    tampered_projection["body"]["assistant_texts"] = ["tampered summary"]
    with pytest.raises(IntegrityViolation) as rejection:
        await storage.item(tampered_projection)
    assert rejection.value.code == "integrity_violation"
    assert (
        json_sha256(restored.body.content.model_dump(mode="json", exclude_unset=True))
        == saved_draft["body"]["content_sha256"]
    )
    root = json.loads(await blobs.get_blob(saved_draft["body"]["content"]["sha256"]))
    candidate = root["stages"][-1]["candidate"]
    for source in prepared.inputs.target.base.modules:
        matching = next(
            file for file in candidate["modules"] if file["path"] == source.path
        )
        if matching["sha256"] == source.sha256:
            assert matching["content"] == {"path": source.path, "sha256": source.sha256}
    count = len(blobs.cache.blobs.data)
    await storage.freeze(draft)
    await storage.freeze(
        item("stage_checkpoint", checkpoints[-1].model_dump(mode="json"))
    )
    assert len(blobs.cache.blobs.data) == count
    assert all(
        isinstance(message.get("content"), (dict, type(None)))
        for stage in root["stages"]
        for message in stage["transcript"]
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["draft", "stage_checkpoint"])
@pytest.mark.parametrize("corrupt", ["missing", "bytes", "metadata"])
async def test_output_references_fail_closed(frozen_outputs, kind, corrupt):
    _, output, checkpoints, blobs, storage = frozen_outputs
    body = (
        {
            "attempt_id": "attempt",
            "revision": 1,
            "content": output.model_dump(mode="json"),
        }
        if kind == "draft"
        else checkpoints[-1].model_dump(mode="json")
    )
    saved = await storage.freeze(item(kind, body))
    key = "content" if kind == "draft" else "checkpoint"
    address = saved["body"][key]["sha256"]
    if corrupt == "missing":
        del blobs.cache.blobs.data[f"frozen:{address}"]
    elif corrupt == "bytes":
        blobs.cache.blobs.data[f"frozen:{address}"]["content"] = b"corrupt"
    else:
        saved["body"]["content_sha256" if kind == "draft" else "checkpoint_sha256"] = (
            "0" * 64
        )
    with pytest.raises(IntegrityViolation) as rejection:
        await storage.item(saved)
    assert rejection.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_pending_output_recovery_replays_compact_original_reservation(
    frozen_outputs,
):
    _, output, _, _, storage = frozen_outputs
    saved = await storage.freeze(
        item(
            "draft",
            {
                "attempt_id": "attempt",
                "revision": 1,
                "content": output.model_dump(mode="json"),
            },
        )
    )
    raw, _ = ThreadRepository.initial_documents(
        ThreadCreate(
            thread_id="thread",
            project_id="rg",
            owner_id="alice",
            task="datamodel",
            branch="proposal",
            documents=(),
            initial_message="Model facts.",
        ),
        datetime.now(UTC),
    )
    reservation = deepcopy(saved)
    reservation["body"].pop("assistant_texts")
    raw.update(pending_item=reservation, next_sequence=3, revision=2)
    inserted = []

    async def insert(document):
        inserted.append(deepcopy(document))
        if len(inserted) > 1:
            raise DuplicateKeyError("recovery retry")

    items = SimpleNamespace(
        insert_one=insert, find_one=AsyncMock(side_effect=lambda query: inserted[0])
    )
    threads = SimpleNamespace(
        find_one=AsyncMock(side_effect=lambda query: deepcopy(raw)),
        update_one=AsyncMock(),
    )
    repository = ThreadRepository(
        {"threads": threads, "thread_items": items}, preparation_storage=storage.units
    )
    thread = await repository.decode_thread(raw)
    assert thread.pending_item.type == "draft"
    assert thread.storage_document()["pending_item"] == reservation
    await repository.recover_item("thread", thread)
    await repository.recover_item("thread", thread)
    assert inserted == [saved, saved]
    assert threads.update_one.await_count == 2
