"""Memories become personal only (J-01 (a)): the upgrade at every start gives each stored
project memory back to its author, loses nothing, names a memory whose author is gone, and
then has nothing to upgrade. Fictional memories in a disposable MongoDB only."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.ids import UserId
from dmw.threads import MemoryEvent, MemoryRights, MemoryState
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME
from dmw.threads.memories.persistence.retired_scope import RETIRED_POLICIES_COLLECTION_NAME
from dmw.threads.memories.upgrades.personal_only import FormerProjectMemory, PersonalOnlyReport
from tests.threads.memories.test_memories import _draft, _passage, _save, _thread

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.threads import Memory
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_LOGGER: Final = "dmw.threads.memories.upgrades.personal_only"


async def _stored_before(world: World) -> tuple[list[Memory], Memory, UserId]:
    """Memories as the release before J-01 stored them: each with its scope, three of them
    project memories, one of those by an author who has since left; and a project's agent
    policy for project memories."""
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    gone = UserId.generate()
    project = await memories.keep(world.project_id, _draft(entry, title="Julian dates"), world.host)
    left = await memories.keep(world.project_id, _draft(entry, title="Saints' days"), gone)
    personal = await memories.keep(world.project_id, _draft(entry, title="My reminder"), world.host)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    waiting = await _save(world, entry)
    stored = world.connection.document_collection(MEMORIES_COLLECTION_NAME)
    for memory, scope in ((project, "project"), (left, "project"), (personal, "personal")):
        await stored.update_one({"_id": memory.memory_id.value}, {"$set": {"scope": scope}})
    await stored.update_one({"_id": waiting.memory_id.value}, {"$set": {"scope": "project"}})
    await world.connection.document_collection(RETIRED_POLICIES_COLLECTION_NAME).insert_one(
        {
            "_id": world.project_id.value,
            "project": "confirm",
            "changed_by": world.host.value,
            "changed_at": datetime(2026, 10, 28, tzinfo=UTC),
        }
    )
    world.memory_permissions.rights_of[gone] = MemoryRights(read=False, administer=False)
    return [project, left, personal, waiting], left, gone


async def _scoped(stored: DocumentCollection) -> int:
    return await stored.count({"scope": {"$exists": True}})


async def test_project_memories_go_back_to_their_authors_and_nothing_is_lost(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    before, left, gone = await _stored_before(world)
    stored = world.connection.document_collection(MEMORIES_COLLECTION_NAME)
    policies = world.connection.document_collection(RETIRED_POLICIES_COLLECTION_NAME)
    assert (await _scoped(stored), await policies.count({})) == (4, 1)
    memories = world.threads.memories.memories
    # The release's code reads every memory as its owner's already, scope or not.
    assert [
        await memories.visible(memory.memory_id, memory.owner_user_id) for memory in before
    ] == before

    with caplog.at_level(logging.INFO, logger=_LOGGER):
        report = await world.threads.memories.personal_only.run()
    assert report == PersonalOnlyReport(
        made_personal=3,
        authors_gone=(FormerProjectMemory(left.memory_id, world.project_id),),
        already_personal=1,
        project_policies=1,
    )
    assert [record.getMessage() for record in caplog.records] == [
        "Memories personal only: kept a former project memory whose author can no longer read "
        "its project",
        "Memories personal only: upgraded",
    ]

    assert (await _scoped(stored), await policies.count({})) == (0, 0)
    after = [await memories.visible(memory.memory_id, memory.owner_user_id) for memory in before]
    assert after == before, "state, passages, Thread and use are as they were"
    assert after[1].owner_user_id == gone, "kept for its author, for the administrators to decide"
    assert [memory.state for memory in after] == [
        MemoryState.ACTIVE,
        MemoryState.ACTIVE,
        MemoryState.ACTIVE,
        MemoryState.PROPOSED,
    ]
    colleague = UserId.generate()
    assert await memories.catalogue(world.project_id, colleague, states=list(MemoryState)) == []

    caplog.clear()
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        again = await world.threads.memories.personal_only.run()
    assert again.nothing_to_upgrade
    assert again.authors_gone == ()
    assert [record.getMessage() for record in caplog.records] == [
        "Memories personal only: nothing to upgrade"
    ]
    assert [
        await memories.visible(memory.memory_id, memory.owner_user_id) for memory in before
    ] == before


async def test_a_former_project_proposal_never_retires_another_authors_memory(
    world: World,
) -> None:
    """Before J-01 (a) an agent could propose a correction of anyone's project memory. Once
    both are personal, confirming the correction leaves the other author's memory alone."""
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    alice = UserId.generate()
    hers = await memories.keep(world.project_id, _draft(entry, title="Julian dates"), alice)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    correction = await _save(world, entry)
    stored = world.connection.document_collection(MEMORIES_COLLECTION_NAME)
    for memory, extra in ((hers, {}), (correction, {"replaces": hers.memory_id.value})):
        await stored.update_one(
            {"_id": memory.memory_id.value}, {"$set": {"scope": "project", **extra}}
        )
    await world.threads.memories.personal_only.run()

    confirmed = await memories.change(correction.memory_id, MemoryEvent.CONFIRM, world.host)
    assert confirmed.state is MemoryState.ACTIVE
    assert (await memories.visible(hers.memory_id, alice)).state is MemoryState.ACTIVE
