"""Memories over a disposable MongoDB (memory.md): people keep them, agents save them by the
project's policy, scopes stay apart, the turn note offers an index, reads count as use, and
the cleanup flags, retires, expires and purges. Fictional people and texts only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.memories import (
    ReadMemories,
    ReadMemoriesInput,
    SaveMemory,
    SaveMemoryInput,
    SearchMemories,
    SearchMemoriesInput,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import (
    AgentMemoryPolicy,
    MemoryDraft,
    MemoryEvent,
    MemoryRights,
    MemoryScope,
    MemoryState,
    SourceDraft,
    TurnTools,
)
from dmw.threads.memories.domain.index import READ_AND_SAVE_HEADING, READ_ONLY_HEADING
from tests.support import FakePins, at, each
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.threads import ActiveTurn, LoadedThread, Memory
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PASSAGE = "We model the petitioner as a role, not a subclass, because a person petitions once."
QUOTE = "the petitioner as a role"


async def _thread(world: World, *, tools: tuple[str, ...] = ()) -> LoadedThread:
    settings = world.settings()
    if tools:
        settings = settings.model_copy(
            update={"reply_tools": TurnTools(dmw=list(tools), skill_servers=[], agent_skills=[])}
        )
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Petitioner modelling (fictional)",
        workflow=None,
        bindings=world.bindings,
        settings=settings,
        actor=world.host,
        client_key=f"memories-{len(tools)}",
    )


async def _passage(world: World, loaded: LoadedThread, text: str = PASSAGE) -> ThreadEntryRef:
    entry = await world.threads.conversation.append_message(
        loaded.thread.thread_id,
        text=text,
        mentions=(),
        client_key=f"message-{abs(hash(text))}",
        actor=world.host,
    )
    return ThreadEntryRef(thread_id=loaded.thread.thread_id, entry_number=entry.number)


def _draft(
    entry: ThreadEntryRef, *, scope: MemoryScope, title: str = "Petitioner is a role"
) -> MemoryDraft:
    return MemoryDraft(
        scope=scope,
        title=title,
        note=None,
        sources=(SourceDraft(entry=entry, quote=QUOTE),),
    )


async def _save(
    world: World, entry: ThreadEntryRef, scope: MemoryScope, *, turn: TurnId | None = None
) -> Memory:
    return await world.threads.memories.memories.save_from_turn(
        project_id=world.project_id,
        turn_id=turn or TurnId.generate(),
        host=world.host,
        draft=_draft(entry, scope=scope, title=f"Saved {scope.value} memory"),
        reason="Later turns model persons the same way.",
        replaces=None,
    )


MEMBER_RIGHTS: Final = MemoryRights(
    read=True, keep=True, edit=False, approve=False, administer=False
)
"""A reader under the shipped rules: keeps project memories, edits only their own."""


async def test_a_kept_passage_is_read_back_verbatim_and_never_invented(world: World) -> None:
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    kept = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PROJECT), world.host
    )
    assert kept.state is MemoryState.ACTIVE
    (reading,) = await memories.read_for_turn(world.project_id, world.host, [kept.memory_id])
    assert [source.text for source in reading.sources] == [QUOTE]
    assert reading.sources[0].thread_title == "Petitioner modelling (fictional)"

    invented = MemoryDraft(
        scope=MemoryScope.PROJECT,
        title="Invented",
        note=None,
        sources=(SourceDraft(entry=entry, quote="the petitioner is a subclass"),),
    )
    with pytest.raises(DmwError) as refused:
        await memories.keep(world.project_id, invented, world.host)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    elsewhere = ThreadEntryRef(thread_id=entry.thread_id, entry_number=999)
    with pytest.raises(DmwError) as missing:
        await memories.keep(
            world.project_id, _draft(elsewhere, scope=MemoryScope.PROJECT), world.host
        )
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
    with pytest.raises(DmwError) as foreign:
        await memories.keep(
            ProjectId.generate(), _draft(entry, scope=MemoryScope.PROJECT), world.host
        )
    assert foreign.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_agent_saves_follow_the_project_policy_and_the_hosts_own(world: World) -> None:
    """Project scope follows the project's policy; personal scope the host's own setting
    (ADR-0031 D5)."""
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    personal = await _save(world, entry, MemoryScope.PERSONAL)
    project = await _save(world, entry, MemoryScope.PROJECT)
    assert (personal.state, project.state) == (MemoryState.ACTIVE, MemoryState.PROPOSED)
    assert project.reason == "Later turns model persons the same way."

    permissions = world.memory_permissions
    permissions.rights_of[world.host] = MEMBER_RIGHTS
    with pytest.raises(DmwError) as not_admin:
        await memories.set_policy(world.project_id, AgentMemoryPolicy.KEEP, world.host)
    assert not_admin.value.code is ErrorCode.PERMISSION_DENIED
    del permissions.rights_of[world.host]
    await memories.set_policy(world.project_id, AgentMemoryPolicy.KEEP, world.host)
    assert (await _save(world, entry, MemoryScope.PROJECT)).state is MemoryState.ACTIVE
    permissions.personal_policies[world.host] = "confirm"
    assert (await _save(world, entry, MemoryScope.PERSONAL)).state is MemoryState.PROPOSED
    permissions.personal_policies[world.host] = "off"
    with pytest.raises(DmwError) as off:
        await _save(world, entry, MemoryScope.PERSONAL)
    assert off.value.code is ErrorCode.PERMISSION_DENIED

    turn = TurnId.generate()
    for _ in range(world.threads.settings.memories.maximum_saves_per_turn):
        await _save(world, entry, MemoryScope.PROJECT, turn=turn)
    with pytest.raises(DmwError) as limit:
        await _save(world, entry, MemoryScope.PROJECT, turn=turn)
    assert limit.value.code is ErrorCode.TOOL_CALL_LIMIT_EXCEEDED


async def test_a_confirmed_correction_retires_the_memory_it_replaces(world: World) -> None:
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    old = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PROJECT), world.host
    )
    correction = await memories.save_from_turn(
        project_id=world.project_id,
        turn_id=TurnId.generate(),
        host=world.host,
        draft=_draft(entry, scope=MemoryScope.PROJECT, title="Petitioner is a role, corrected"),
        reason="The earlier memory missed why.",
        replaces=old.memory_id,
    )
    assert correction.state is MemoryState.PROPOSED
    assert (await memories.visible(old.memory_id, world.host)).state is MemoryState.ACTIVE
    confirmed = await memories.change(correction.memory_id, MemoryEvent.CONFIRM, world.host)
    assert confirmed.confirmed_by == world.host
    assert (await memories.visible(old.memory_id, world.host)).state is MemoryState.RETIRED
    with pytest.raises(DmwError) as by_hand:
        await memories.change(old.memory_id, MemoryEvent.FLAG_STALE, world.host)
    assert by_hand.value.code is ErrorCode.PERMISSION_DENIED


async def test_personal_memories_stay_their_owners_and_out_of_other_turns(world: World) -> None:
    memories = world.threads.memories.memories
    colleague = UserId.generate()
    entry = await _passage(world, await _thread(world))
    mine = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PERSONAL), world.host
    )
    shared = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PROJECT, title="Shared"), world.host
    )
    seen = await memories.catalogue(
        world.project_id, colleague, states=[MemoryState.ACTIVE], scope=None
    )
    assert [reading.memory.memory_id for reading in seen] == [shared.memory_id]
    index = await memories.index_for_turn(world.project_id, colleague, can_save=False)
    assert str(mine.memory_id) not in "\n".join(index)
    assert str(shared.memory_id) in "\n".join(index)
    with pytest.raises(DmwError) as hidden:
        await memories.read_for_turn(world.project_id, colleague, [mine.memory_id])
    assert hidden.value.code is ErrorCode.RESOURCE_NOT_FOUND
    world.memory_permissions.rights_of[colleague] = MEMBER_RIGHTS
    with pytest.raises(DmwError) as not_theirs:
        await memories.delete(shared.memory_id, colleague)
    assert not_theirs.value.code is ErrorCode.PERMISSION_DENIED
    with pytest.raises(DmwError) as not_approver:
        await memories.change(shared.memory_id, MemoryEvent.RETIRE, colleague)
    assert not_approver.value.code is ErrorCode.PERMISSION_DENIED
    # The project's edit rule names the colleague's role: any project memory, not personal.
    world.memory_permissions.rights_of[colleague] = replace(MEMBER_RIGHTS, edit=True)
    with pytest.raises(DmwError):
        await memories.delete(mine.memory_id, colleague)
    await memories.delete(shared.memory_id, colleague)
    with pytest.raises(DmwError):
        await memories.visible(shared.memory_id, world.host)


@pytest.mark.parametrize(
    ("tools", "heading"),
    [
        (("read_memories",), READ_ONLY_HEADING),
        (("read_memories", "save_memory"), READ_AND_SAVE_HEADING),
    ],
)
async def test_a_turn_that_may_read_memories_gets_the_index_in_its_note(
    world: World, tools: tuple[str, ...], heading: str
) -> None:
    loaded = await _thread(world, tools=tools)
    entry = await _passage(world, loaded)
    kept = await world.threads.memories.memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PROJECT), world.host
    )
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text="@agent how do we model the petitioner?",
            mentions=(),
            client_key="ask-agent",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        note = str(each(at(socket.of_type("turn.start")[0], "payload"), "input")[-1])
    assert heading in note
    assert ("save_memory" in note) is ("save_memory" in tools)
    assert f"{kept.memory_id} · Petitioner is a role · project" in note


async def test_reading_is_use_and_the_cleanup_flags_retires_expires_and_purges(
    world: World,
) -> None:
    memories = world.threads.memories.memories
    cleanup = world.threads.memories.cleanup
    settings = world.threads.settings.memories
    entry = await _passage(world, await _thread(world))
    unused = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PROJECT), world.host
    )
    used = await memories.keep(
        world.project_id, _draft(entry, scope=MemoryScope.PERSONAL, title="Used"), world.host
    )
    proposal = await _save(world, entry, MemoryScope.PROJECT)

    world.clock.advance(timedelta(days=settings.stale_after_days - 1))
    await memories.read_for_turn(world.project_id, world.host, [used.memory_id])
    world.clock.advance(timedelta(days=2))
    report = await cleanup.run_now(world.project_id)
    assert (report.flagged, report.expired) == (1, 1)
    assert (await memories.visible(unused.memory_id, world.host)).state is MemoryState.STALE
    assert (await memories.visible(proposal.memory_id, world.host)).state is MemoryState.DISCARDED
    read_again = await memories.visible(used.memory_id, world.host)
    assert (read_again.state, read_again.use_count) == (MemoryState.ACTIVE, 1)

    (back,) = await memories.read_for_turn(world.project_id, world.host, [unused.memory_id])
    assert back.memory.state is MemoryState.ACTIVE, "use brings a stale memory back"
    world.clock.advance(timedelta(days=settings.stale_after_days + 1))
    flagging = await cleanup.run_now(world.project_id)
    assert (flagging.flagged, flagging.purged) == (2, 1), "the discarded proposal is past retention"
    world.clock.advance(timedelta(days=settings.grace_days + 1))
    assert (await cleanup.run_now(world.project_id)).retired == 2
    world.clock.advance(timedelta(days=settings.retention_days + 1))
    assert (await cleanup.run_now(world.project_id)).purged == 2
    remaining = await memories.catalogue(
        world.project_id, world.host, states=list(MemoryState), scope=None
    )
    assert remaining == []


@dataclass(frozen=True)
class _Turn:
    turn_id: TurnId


@dataclass(frozen=True)
class _Request:
    step_key: str | None


@dataclass(frozen=True)
class _Active:
    turn: _Turn
    request: _Request


@dataclass(frozen=True)
class _Thread:
    project_id: ProjectId
    thread_id: ThreadId


@dataclass(frozen=True)
class _Loaded:
    thread: _Thread


def _tool_context(world: World, thread_id: ThreadId) -> ToolContext:
    """Only what the memory tools read: the project, the Thread, the turn and the host."""
    return ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=cast("LoadedThread", _Loaded(_Thread(world.project_id, thread_id))),
        active=cast("ActiveTurn", _Active(_Turn(TurnId.generate()), _Request(step_key=None))),
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def test_the_mcp_tools_save_search_and_read_a_memory(world: World) -> None:
    entry = await _passage(world, await _thread(world))
    context = _tool_context(world, entry.thread_id)
    saved = await SaveMemory().run(
        context,
        SaveMemoryInput.model_validate(
            {
                "title": "Petitioner modelling",
                "note": "Petitioners are roles of persons.",
                "reason": "Asked again in every modelling Thread.",
                "scope": "personal",
                "sources": [{"entry": str(entry), "quote": QUOTE}],
            }
        ),
    )
    memory_id = str(at(saved.output.model_dump(mode="json"), "memory_id"))
    assert saved.result_summary["state"] == "active"
    assert saved.recorded_arguments["title"] is None, "a personal title stays out of the Thread"

    found = await SearchMemories().run(context, SearchMemoriesInput(query="petitioner"))
    hits = each(found.output.model_dump(mode="json"), "hits")
    assert [at(hit, "memory_id") for hit in hits] == [memory_id]
    read = await ReadMemories().run(context, ReadMemoriesInput(memory_ids=[memory_id]))
    assert at(read.output.model_dump(mode="json"), "memories", 0, "sources", 0, "text") == QUOTE
    assert read.references_read == (f"memory:{memory_id}",)
