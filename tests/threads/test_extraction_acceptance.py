"""Acceptance journal/CAS recovery over prevalidated immutable extraction records.

Domain release/evidence/check authority is tested by the released research loop;
these tests inject that producer boundary to force exact storage interleavings.
"""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from copy import deepcopy
from types import SimpleNamespace

import pytest

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.acceptance.extraction import (
    ExtractionAcceptCommand,
    _head_operation,
    _members,
    extraction_visible,
    reserve_dataset,
)
from datamodel_workflow.core.scopes import AcceptedScope
from datamodel_workflow.threads.repository import ThreadConflict
from tests.support.threads import create_reviewable

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _record(command, *, key="dataset-head"):
    record = {
        "content": {"summary": "A checked draft.", "abox": ""},
        "provenance": {"operation_id": command.operation_id},
        "dataset": {
            "key": key,
            "expected_revision": command.expected_dataset_revision,
            "revision": command.expected_dataset_revision + 1,
            "members": [{"source": command.document.model_dump(mode="json")}],
            "manifest_sha256": "a" * 64,
            "check_sha256": "b" * 64,
        },
    }
    record["record_sha256"] = json_sha256(record)
    return record


async def _prepared(service, monkeypatch, *, thread="one", expected_dataset_revision=0):
    owner, document, _ = await create_reviewable(service.repository, thread_id=thread)
    await service.repository.threads.update_one(
        {"_id": thread}, {"$set": {"task": "extraction", "status": "accepted"}}
    )
    request = ExtractionAcceptCommand(
        **owner.model_dump(),
        thread_id=thread,
        operation_id="accept-" + thread,
        draft_item_id=thread + ":draft:1",
        draft_revision=1,
        expected_accepted_revision=0,
        document=document,
        release_sha256="c" * 64,
        expected_dataset_revision=expected_dataset_revision,
        dataset_review_revision="review:dataset:1",
    )

    async def record_for(command, task):
        assert task == "extraction"
        accepted_scope = AcceptedScope(
            project_id=command.project_id,
            branch="main",
            task="extraction",
            snapshot_sha256=command.release_sha256,
            document=command.document,
        )
        return accepted_scope.model_dump(mode="json"), _record(command)

    monkeypatch.setattr(service, "_record_for", record_for)
    operation = await service._prepare(request, "extraction")
    return owner, request, operation


@pytest.mark.parametrize(
    "crash_step",
    [
        "dataset_reserved",
        "slot_written",
        "audit_written",
        "published",
        "share_finalized",
        "finalizing",
        "slot_finalized",
    ],
)
async def test_extraction_recovery_keeps_dataset_hidden_until_all_audits_finish(
    disposable_mongo, monkeypatch, crash_step
):
    checks = []

    async def authorize(_repository, scope, refs):
        checks.append((scope.owner_id, refs))

    service = AcceptanceService(
        disposable_mongo, check_sources=authorize, bounded_executor=run_bounded
    )
    owner, command, operation = await _prepared(service, monkeypatch)
    error = RuntimeError("Injected storage crash")

    def crash(step):
        if step == crash_step:
            raise error

    with pytest.raises(RuntimeError) as caught:
        await service._finish(operation, command, after_step=crash)
    assert caught.value is error
    assert (
        await service.accepted_only(AcceptedScope.model_validate(operation["scope"]))
        is None
    )
    assert (
        await service.accepted_state(AcceptedScope.model_validate(operation["scope"]))
        is None
    )
    result = await service.recover(command.operation_id, owner)
    assert result["accepted_revision"] == 1
    accepted = await service.accepted_only(
        AcceptedScope.model_validate(operation["scope"])
    )
    assert accepted["content"]["summary"] == "A checked draft."
    assert await service.accept_extraction(command) == result
    assert checks and all(refs == (command.document,) for _owner, refs in checks)
    head = await service.slots.find_one({"_id": "dataset-head"})
    assert head["published"] and head["pending_operation_id"] is None
    assert "members" not in head["current"]


async def test_different_records_cannot_both_publish_against_one_dataset_revision(
    disposable_mongo, monkeypatch
):
    async def authorize(*_args):
        pass

    service = AcceptanceService(
        disposable_mongo, check_sources=authorize, bounded_executor=run_bounded
    )
    _owner, first, first_op = await _prepared(service, monkeypatch, thread="one")
    _owner, second, second_op = await _prepared(service, monkeypatch, thread="two")
    # Both operations finished the producer check before either head reservation.
    await reserve_dataset(service, first_op)
    with pytest.raises(ThreadConflict) as rejected:
        await service._finish(second_op, second)
    assert rejected.value.current is None
    assert await service.slots.count_documents({"scope.task": "extraction"}) == 0
    assert (
        await service.repository.get(second.thread_id, second)
    ).accept_operation_id is None
    await service._finish(first_op, first)
    with pytest.raises(ThreadConflict):
        await service._finish(second_op, second)
    assert await service.slots.count_documents({"scope.task": "extraction"}) == 1


async def test_revocation_on_recovery_cannot_publish_reserved_dataset(
    disposable_mongo, monkeypatch
):
    denied = False

    async def authorize(*_args):
        if denied:
            raise CorpusReadAccessDenied("Current source access revoked")

    service = AcceptanceService(
        disposable_mongo, check_sources=authorize, bounded_executor=run_bounded
    )
    owner, command, operation = await _prepared(service, monkeypatch)
    await reserve_dataset(service, operation)
    denied = True
    with pytest.raises(CorpusReadAccessDenied):
        await service._finish(operation, command)
    assert (
        await service.accepted_only(AcceptedScope.model_validate(operation["scope"]))
        is None
    )
    assert await service.slots.count_documents({"scope.task": "extraction"}) == 0
    denied = False
    assert (await service.recover(command.operation_id, owner))[
        "accepted_revision"
    ] == 1


async def test_next_head_preserves_prior_visibility_after_publish_marker_crash(
    disposable_mongo, monkeypatch
):
    async def authorize(*_args):
        pass

    service = AcceptanceService(
        disposable_mongo, check_sources=authorize, bounded_executor=run_bounded
    )
    _owner, first, first_op = await _prepared(service, monkeypatch, thread="one")
    await service._finish(first_op, first)
    # Force the actual crash interval: published head exists but permanent marker did not persist.
    await service.operations.update_one(
        {"_id": first.operation_id}, {"$unset": {"dataset_published": ""}}
    )
    _owner, _second, second_op = await _prepared(
        service, monkeypatch, thread="two", expected_dataset_revision=1
    )
    await reserve_dataset(service, second_op)
    assert (await service.operations.find_one({"_id": first.operation_id}))[
        "dataset_published"
    ] is True
    assert await extraction_visible(service, first_op["record"])
    # The new pending operation remains hidden while the historical operation stays visible.
    assert not await extraction_visible(service, second_op["record"])


@pytest.mark.parametrize("damage", ["missing", "incomplete", "record", "manifest"])
async def test_published_head_cannot_reset_to_empty_when_prior_facts_are_damaged(
    disposable_mongo, monkeypatch, damage
):
    async def authorize(*_args):
        pass

    service = AcceptanceService(
        disposable_mongo, check_sources=authorize, bounded_executor=run_bounded
    )
    _owner, command, operation = await _prepared(service, monkeypatch)
    await service._finish(operation, command)
    if damage == "missing":
        await service.operations.delete_one({"_id": command.operation_id})
    elif damage == "incomplete":
        await service.operations.update_one(
            {"_id": command.operation_id}, {"$set": {"state": "prepared"}}
        )
    elif damage == "record":
        await service.operations.update_one(
            {"_id": command.operation_id}, {"$set": {"record.content.abox": "tampered"}}
        )
    else:
        await service.slots.update_one(
            {"_id": "dataset-head"}, {"$set": {"current.manifest_sha256": "d" * 64}}
        )
    head = await service.slots.find_one({"_id": "dataset-head"})
    with pytest.raises(IntegrityViolation) as rejection:
        await _head_operation(service, deepcopy(head))
    assert rejection.value.code == "integrity_violation"
    assert head["revision"] == 1


async def test_composition_reads_exact_member_rdf_without_historical_dataset_payload(
    disposable_mongo,
):
    from datamodel_workflow.core.text_references import document_reference

    source = document_reference(
        project_id="other", corpus_id="csv", document_id="1", revision="1", text="Name"
    )
    scope = AcceptedScope(
        project_id="other",
        branch="reviewed",
        task="extraction",
        snapshot_sha256="c" * 64,
        document=source,
    )
    abox = '<https://example.test/person> <https://example.test/name> "Name" .'
    entry = {
        "operation_id": "accepted",
        "member_id": "person",
        "revision": "review:1",
        "source": source.model_dump(mode="json"),
        "rdf_sha256": utf8_sha256(abox),
    }
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    collection = service.operations
    await collection.insert_one(
        {
            "_id": "accepted",
            "state": "complete",
            "scope": scope.model_dump(mode="json"),
            "record": {
                "member": entry,
                "content": {"abox": abox},
                "dataset": {
                    "historical_graph": "Historical full-corpus bytes must stay out of this read."
                },
            },
        }
    )
    observed = []

    class MemberCursor:
        def __init__(self, cursor):
            self.cursor = cursor

        def limit(self, count):
            self.cursor = self.cursor.limit(count)
            return self

        async def to_list(self, count):
            rows = await self.cursor.to_list(count)
            assert all("dataset" not in row["record"] for row in rows)
            observed.extend(rows)
            return rows

    def find(query, projection=None):
        assert (
            projection is not None
        )  # A full historical operation read is outside this boundary.
        return MemberCursor(collection.find(query, projection))

    service.operations = SimpleNamespace(find=find)
    members = await _members(service, [entry], scope=scope)
    assert members[0].rdf.content == abox.encode()
    assert members[0].source == source
    assert len(observed) == 1
    with pytest.raises(IntegrityViolation) as rejection:
        await _members(
            service, [entry], scope=scope.model_copy(update={"branch": "foreign"})
        )
    assert rejection.value.code == "integrity_violation"
