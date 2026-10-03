"""Disposable Mongo journal uniqueness and branch-version compare-and-set."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from datamodel_workflow.runtime.publication_operations import MongoPublicationOperations

pytest_plugins = ("tests.support.mongo",)


def _payload(*, owner: str = "alice", tag: str = "main_v1.0.0") -> dict[str, str]:
    return {
        "candidate": "a" * 64,
        "acknowledgement": "b" * 64,
        "owner": owner,
        "project": "project",
        "thread": "thread",
        "draft": "draft",
        "draft_revision": "1",
        "head": "c" * 40,
        "repository": "HisQu/test",
        "branch": "main",
        "tag": tag,
        "version": "1.0.0",
    }


def _branch(version="0.9.0", *, project="project", repository="HisQu/test"):
    return {
        "project_id": project,
        "repository": repository,
        "branch_slug": "main",
        "latest_version": version,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_operation_unique_scope_and_journal_replay(
    disposable_mongo,
) -> None:
    operations = MongoPublicationOperations(
        disposable_mongo, registry_collection="ontology_branches"
    )
    rows = await asyncio.gather(
        *(operations.begin("one", _payload()) for _ in range(2))
    )
    assert rows[0]["commit_time"] == rows[1]["commit_time"]
    assert await operations.collection.count_documents({}) == 1
    with pytest.raises(InvalidRequest) as failure:
        await operations.begin("one", _payload(owner="bob"))
    assert failure.value.code == "publication.operation.candidate_conflict"
    with pytest.raises(InvalidRequest) as failure:
        await operations.begin("two", _payload())  # same repository/tag, different op
    assert failure.value.code == "publication.operation.candidate_conflict"
    await operations.record_commit("one", "d" * 40)
    await operations.record_commit("one", "d" * 40)
    with pytest.raises(IntegrityViolation) as failure:
        await operations.record_commit("one", "e" * 40)
    assert failure.value.code == "integrity_violation"
    await operations.record_tag("one")
    await operations.record_tag("one")
    assert (await operations.collection.find_one({"_id": "one"}))["tag_created"]
    with pytest.raises(ResourceNotFound) as failure:
        await operations.record_latest("one")
    assert failure.value.code == "not_found"
    assert not (await operations.collection.find_one({"_id": "one"})).get(
        "latest_updated"
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_latest_version_recovery_never_rolls_back_newer(
    disposable_mongo,
) -> None:
    registry = disposable_mongo["reviewed_branches"]
    await registry.insert_one(_branch())
    await registry.insert_one(_branch("9.0.0", project="foreign"))
    await registry.insert_one(_branch("8.0.0", repository="HisQu/foreign"))
    operations = MongoPublicationOperations(
        disposable_mongo, registry_collection="reviewed_branches"
    )
    await operations.begin("one", _payload() | {"branch": " Main "})
    await operations.record_commit("one", "d" * 40)
    with pytest.raises(IntegrityViolation) as failure:
        await operations.record_latest("one")
    assert failure.value.code == "integrity_violation"
    await operations.record_tag("one")
    await operations.record_latest("one")
    assert (await registry.find_one({"branch_slug": "main"}))[
        "latest_version"
    ] == "1.0.0"
    assert (await registry.find_one({"project_id": "foreign"}))[
        "latest_version"
    ] == "9.0.0"
    assert (await registry.find_one({"repository": "HisQu/foreign"}))[
        "latest_version"
    ] == "8.0.0"
    assert (
        await registry.find_one({"project_id": "project", "repository": "HisQu/test"})
    )["latest_release"] == {
        "version": "1.0.0",
        "tag": "main_v1.0.0",
        "commit_sha": "d" * 40,
    }
    await registry.update_one(
        {"branch_slug": "main"}, {"$set": {"latest_version": "2.0.0"}}
    )
    await operations.record_latest("one")
    assert (await registry.find_one({"branch_slug": "main"}))[
        "latest_version"
    ] == "2.0.0"
    await operations.begin("older", _payload(tag="main_v0.8.0") | {"version": "0.8.0"})
    await operations.record_tag("older")
    await operations.record_latest("older")
    assert (await registry.find_one({"branch_slug": "main"}))[
        "latest_version"
    ] == "2.0.0"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_missing_operation_and_invalid_id_do_not_mutate_journal_or_registry(
    disposable_mongo,
) -> None:
    operations = MongoPublicationOperations(
        disposable_mongo, registry_collection="reviewed_branches"
    )
    await operations.registry.insert_one(_branch())
    with pytest.raises(InvalidRequest) as failure:
        await operations.begin("", _payload())
    assert failure.value.code == "publication.operation.id_required"
    for command in (
        operations.record_commit("missing", "d" * 40),
        operations.record_tag("missing"),
        operations.record_latest("missing"),
    ):
        with pytest.raises(ResourceNotFound) as failure:
            await command
        assert failure.value.code == "not_found"
    assert await operations.collection.count_documents({}) == 0
    assert (await operations.registry.find_one({"branch_slug": "main"}))[
        "latest_version"
    ] == "0.9.0"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_corrupt_frozen_operation_cannot_advance_registry(
    disposable_mongo,
) -> None:
    operations = MongoPublicationOperations(
        disposable_mongo, registry_collection="reviewed_branches"
    )
    await operations.registry.insert_one(_branch())
    await operations.begin("one", _payload())
    await operations.record_tag("one")
    await operations.collection.update_one(
        {"_id": "one"}, {"$set": {"version": "corrupt"}}
    )
    with pytest.raises(IntegrityViolation) as failure:
        await operations.record_latest("one")
    assert failure.value.code == "integrity_violation"
    assert (await operations.registry.find_one({"branch_slug": "main"}))[
        "latest_version"
    ] == "0.9.0"
    assert not (await operations.collection.find_one({"_id": "one"})).get(
        "latest_updated"
    )


@pytest.mark.asyncio
async def test_missing_journal_after_successful_insert_is_integrity_failure() -> None:
    async def completed(*_args, **_kwargs):
        return None

    collection = SimpleNamespace(
        create_index=completed, insert_one=completed, find_one=completed
    )
    operations = MongoPublicationOperations(
        {"publication_operations": collection, "reviewed_branches": None},
        registry_collection="reviewed_branches",
    )
    with pytest.raises(IntegrityViolation) as failure:
        await operations.begin("one", _payload())
    assert failure.value.code == "integrity_violation"
