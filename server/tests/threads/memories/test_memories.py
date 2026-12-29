"""Memories over a disposable MongoDB (memory.md): people keep them, agents save them by
their host's own setting, every memory stays its owner's (J-01 (a)), the turn note offers an
index, reads count as use, and the cleanup flags, retires, expires and purges. Fictional
people and texts only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import pytest
from pydantic import ValidationError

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
    MemoryDraft,
    MemoryEvent,
    MemoryRights,
    MemoryState,
    SourceDraft,
    TurnTools,
)
from dmw.threads.memories.domain.index import READ_AND_SAVE_HEADING, READ_ONLY_HEADING
from tests.support import FakeMergeRules, FakePins, at, each
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.threads import ActiveTurn, LoadedThread, Memory, PersonalMemoryPolicyName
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


def _draft(entry: ThreadEntryRef, *, title: str = "Petitioner is a role") -> MemoryDraft:
    return MemoryDraft(title=title, note=None, sources=(SourceDraft(entry=entry, quote=QUOTE),))


async def _save(world: World, entry: ThreadEntryRef, *, turn: TurnId | None = None) -> Memory:
    return await world.threads.memories.memories.save_from_turn(
        project_id=world.project_id,
        turn_id=turn or TurnId.generate(),
        host=world.host,
        draft=_draft(entry, title="Saved memory"),
        reason="Later turns model persons the same way.",
        replaces=None,
    )


async def test_a_kept_passage_is_read_back_verbatim_and_never_invented(world: World) -> None:
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    kept = await memories.keep(world.project_id, _draft(entry), world.host)
    assert kept.state is MemoryState.ACTIVE
    (reading,) = await memories.read_for_turn(world.project_id, world.host, [kept.memory_id])
    (source,) = reading.sources
    assert source.passage is not None
    passage = source.passage
    assert (passage.thread_title, passage.text) == ("Petitioner modelling (fictional)", QUOTE)

    invented = MemoryDraft(
        title="Invented",
        note=None,
        sources=(SourceDraft(entry=entry, quote="the petitioner is a subclass"),),
    )
    with pytest.raises(DmwError) as refused:
        await memories.keep(world.project_id, invented, world.host)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    elsewhere = ThreadEntryRef(thread_id=entry.thread_id, entry_number=999)
    with pytest.raises(DmwError) as missing:
        await memories.keep(world.project_id, _draft(elsewhere), world.host)
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
    with pytest.raises(DmwError) as foreign:
        await memories.keep(ProjectId.generate(), _draft(entry), world.host)
    assert foreign.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_agent_saves_follow_the_hosts_own_setting(world: World) -> None:
    """What an agent saves for its host is kept at once, held for the host, or refused, as
    the host's own setting says (ADR-0031 D5); no project setting decides it (J-01 (a))."""
    entry = await _passage(world, await _thread(world))
    saved = await _save(world, entry)
    assert (saved.state, saved.owner_user_id) == (MemoryState.ACTIVE, world.host)
    assert saved.reason == "Later turns model persons the same way."
    permissions = world.memory_permissions
    permissions.personal_policies[world.host] = "confirm"
    assert (await _save(world, entry)).state is MemoryState.PROPOSED
    permissions.personal_policies[world.host] = "off"
    with pytest.raises(DmwError) as off:
        await _save(world, entry)
    assert off.value.code is ErrorCode.PERMISSION_DENIED
    permissions.personal_policies[world.host] = "keep"
    permissions.rights_of[world.host] = MemoryRights(read=False, administer=False)
    with pytest.raises(DmwError) as no_reader:
        await _save(world, entry)
    assert no_reader.value.code is ErrorCode.PERMISSION_DENIED
    del permissions.rights_of[world.host]

    turn = TurnId.generate()
    for _ in range(world.threads.settings.memories.maximum_saves_per_turn):
        await _save(world, entry, turn=turn)
    with pytest.raises(DmwError) as limit:
        await _save(world, entry, turn=turn)
    assert limit.value.code is ErrorCode.TOOL_CALL_LIMIT_EXCEEDED


async def test_a_confirmed_correction_retires_the_memory_it_replaces(world: World) -> None:
    memories = world.threads.memories.memories
    entry = await _passage(world, await _thread(world))
    old = await memories.keep(world.project_id, _draft(entry), world.host)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    correction = await memories.save_from_turn(
        project_id=world.project_id,
        turn_id=TurnId.generate(),
        host=world.host,
        draft=_draft(entry, title="Petitioner is a role, corrected"),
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


async def test_a_memory_stays_its_owners_and_out_of_other_turns(world: World) -> None:
    """Invariant 3 for every memory (J-01 (a)): another member, even one who administers the
    project, neither sees, reads, changes nor deletes it; its owner does all of that."""
    memories = world.threads.memories.memories
    colleague = UserId.generate()
    entry = await _passage(world, await _thread(world))
    mine = await memories.keep(world.project_id, _draft(entry), world.host)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    proposal = await _save(world, entry)

    seen = await memories.catalogue(world.project_id, colleague, states=list(MemoryState))
    assert seen == []
    assert await memories.index_for_turn(world.project_id, colleague, can_save=False) == ()
    with pytest.raises(DmwError) as hidden:
        await memories.read_for_turn(world.project_id, colleague, [mine.memory_id])
    assert hidden.value.code is ErrorCode.RESOURCE_NOT_FOUND
    for attempt in (
        memories.change(mine.memory_id, MemoryEvent.RETIRE, colleague),
        memories.change(proposal.memory_id, MemoryEvent.CONFIRM, colleague),
        memories.edit(mine.memory_id, title="Taken over", note=None, actor=colleague),
        memories.delete(mine.memory_id, colleague),
    ):
        with pytest.raises(DmwError) as refused:
            await attempt
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND

    edited = await memories.edit(mine.memory_id, title="Mine", note="Kept", actor=world.host)
    assert (edited.title, edited.note) == ("Mine", "Kept")
    discarded = await memories.change(proposal.memory_id, MemoryEvent.DISCARD, world.host)
    assert discarded.state is MemoryState.DISCARDED
    await memories.delete(mine.memory_id, world.host)
    with pytest.raises(DmwError):
        await memories.visible(mine.memory_id, world.host)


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
    world.memory_permissions.personal_policies[world.host] = (
        "keep" if "save_memory" in tools else "off"
    )
    entry = await _passage(world, loaded)
    kept = await world.threads.memories.memories.keep(world.project_id, _draft(entry), world.host)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text="How do we model the petitioner?",
            mentions=(),
            client_key="ask-agent",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        note = str(at(each(at(socket.of_type("turn.start")[0], "payload"), "input")[-1], "text"))
    assert heading in note
    assert ("save_memory" in note) is ("save_memory" in tools)
    assert f"- {kept.memory_id} · Petitioner is a role\n" in f"{note}\n"


@pytest.mark.parametrize("tools", [(), ("read_memories", "save_memory")])
async def test_each_turn_offers_saving_by_the_hosts_current_preference(
    world: World, tools: tuple[str, ...]
) -> None:
    """Spec: D-4 / PK-10: one personal preference supersedes a Thread's tool opt-in."""
    loaded = await _thread(world, tools=tools)
    policies: tuple[PersonalMemoryPolicyName, ...] = ("off", "keep", "confirm", "off")
    async with connected(world) as socket:
        for number, policy in enumerate(policies, start=1):
            world.memory_permissions.personal_policies[world.host] = policy
            await world.threads.conversation.append_message(
                loaded.thread.thread_id,
                text=f"Fictional question {number}",
                mentions=(),
                client_key=f"policy-{number}",
                actor=world.host,
            )
            if number == 1:
                await world.threads.hosting.attach(
                    loaded.thread.thread_id, world.connector_id, world.host
                )
            await socket.wait_for("turn.start", count=number)
            start = at(socket.of_type("turn.start")[-1], "payload")
            offered = each(at(at(start, "tools"), "dmw"))
            assert offered.count("save_memory") == (0 if policy == "off" else 1)
            turn_id = str(at(start, "turn_id"))
            socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
            socket.push("turn.finished", finished_payload(turn_id))
            await socket.wait_for("turn.finished.ack", count=number)


async def test_reading_is_use_and_the_cleanup_flags_retires_expires_and_purges(
    world: World,
) -> None:
    memories = world.threads.memories.memories
    cleanup = world.threads.memories.cleanup
    settings = world.threads.settings.memories
    entry = await _passage(world, await _thread(world))
    unused = await memories.keep(world.project_id, _draft(entry), world.host)
    used = await memories.keep(world.project_id, _draft(entry, title="Used"), world.host)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    proposal = await _save(world, entry)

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
    remaining = await memories.catalogue(world.project_id, world.host, states=list(MemoryState))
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
        merge_rules=FakeMergeRules(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def test_the_mcp_tools_save_search_and_read_a_memory(world: World) -> None:
    entry = await _passage(world, await _thread(world))
    context = _tool_context(world, entry.thread_id)
    arguments = {
        "title": "Petitioner modelling",
        "note": "Petitioners are roles of persons.",
        "reason": "Asked again in every modelling Thread.",
        "sources": [{"entry": str(entry), "quote": QUOTE}],
    }
    with pytest.raises(ValidationError):
        SaveMemoryInput.model_validate({**arguments, "scope": "project"})
    saved = await SaveMemory().run(context, SaveMemoryInput.model_validate(arguments))
    memory_id = str(at(saved.output.model_dump(mode="json"), "memory_id"))
    assert saved.result_summary["state"] == "active"
    assert "title" not in saved.recorded_arguments, "a memory's title stays out of the Thread"

    found = await SearchMemories().run(context, SearchMemoriesInput(query="petitioner"))
    hits = each(found.output.model_dump(mode="json"), "hits")
    assert [at(hit, "memory_id") for hit in hits] == [memory_id]
    read = await ReadMemories().run(context, ReadMemoriesInput(memory_ids=[memory_id]))
    assert at(read.output.model_dump(mode="json"), "memories", 0, "sources", 0, "text") == QUOTE
    assert read.references_read == (f"memory:{memory_id}",)
