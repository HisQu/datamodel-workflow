"""Disposable Mongo journal uniqueness and branch-version compare-and-set."""

from __future__ import annotations

import asyncio

import pytest

from src.datamodel_workflow.publishing import operations as publishing_operations
from src.datamodel_workflow.publishing.operations import MongoPublicationOperations

pytest_plugins = ("tests.support.mongo",)


def _payload(*, owner: str = "alice", tag: str = "main_v1.0.0") -> dict[str, str]:
    return {"candidate": "a" * 64, "acknowledgement": "b" * 64,
            "owner": owner, "project": "project", "thread": "thread",
            "draft": "draft", "draft_revision": "1", "head": "c" * 40,
            "repository": "HisQu/test", "branch": "main", "tag": tag,
            "version": "1.0.0"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_operation_unique_scope_and_journal_replay(disposable_mongo) -> None:
    operations = MongoPublicationOperations(disposable_mongo)
    rows = await asyncio.gather(*(operations.begin("one", _payload()) for _ in range(2)))
    assert rows[0]["commit_time"] == rows[1]["commit_time"]
    assert await operations.collection.count_documents({}) == 1
    with pytest.raises(ValueError, match="another candidate"):
        await operations.begin("one", _payload(owner="bob"))
    with pytest.raises(ValueError, match="another candidate"):
        await operations.begin("two", _payload())  # same repository/tag, different op
    await operations.record_commit("one", "d" * 40)
    await operations.record_commit("one", "d" * 40)
    with pytest.raises(ValueError, match="commit changed"):
        await operations.record_commit("one", "e" * 40)
    await operations.record_tag("one")
    await operations.record_tag("one")
    assert (await operations.collection.find_one({"_id": "one"}))["tag_created"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_mongo_latest_version_recovery_never_rolls_back_newer(
    disposable_mongo, monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = disposable_mongo["ontology_branches"]

    async def collection():
        return registry

    monkeypatch.setattr(publishing_operations, "_registry_collection", collection)
    await registry.insert_one({"branch_slug": "main", "latest_version": "0.9.0"})
    operations = MongoPublicationOperations(disposable_mongo)
    await operations.begin("one", _payload())
    await operations.record_commit("one", "d" * 40)
    with pytest.raises(ValueError, match="tag exists"):
        await operations.record_latest("one", "main", "1.0.0")
    await operations.record_tag("one")
    await operations.record_latest("one", "main", "1.0.0")
    assert (await registry.find_one({"branch_slug": "main"}))["latest_version"] == "1.0.0"
    await registry.update_one({"branch_slug": "main"},
                              {"$set": {"latest_version": "2.0.0"}})
    await operations.record_latest("one", "main", "1.0.0")
    assert (await registry.find_one({"branch_slug": "main"}))["latest_version"] == "2.0.0"
    await operations.begin("older", _payload(tag="main_v0.8.0") | {"version": "0.8.0"})
    await operations.record_tag("older")
    await operations.record_latest("older", "main", "0.8.0")
    assert (await registry.find_one({"branch_slug": "main"}))["latest_version"] == "2.0.0"
