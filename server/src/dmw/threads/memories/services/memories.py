"""Keeping, saving, confirming, retiring and reading memories (memory.md MEM-2 to MEM-5,
MEM-7).

A memory is its owner's alone (J-01 (a), 29 Oct: "Yes a"): only they see it, change it,
confirm it or delete it, and only turns their agent runs read it. Everyone else is told no
such memory exists. Every permission is decided here, once, from module A's answers
(`MemoryPermissions`, asked afresh for each operation; ADR-0031 D5):
keeping needs `read_project`; what an agent saves follows the host's
own setting. Routes and tools add no second check.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.threads.memories.domain.index import memory_index_lines
from dmw.threads.memories.domain.memory import (
    MAXIMUM_NOTE_CHARACTERS,
    MAXIMUM_REASON_CHARACTERS,
    MAXIMUM_TITLE_CHARACTERS,
    AgentMemoryPolicy,
    Memory,
    MemoryAttachment,
    MemoryOrigin,
    OriginKind,
)
from dmw.threads.memories.domain.states import (
    MEMORY_STATE_MACHINE,
    OFFERED_STATES,
    MemoryEvent,
    MemoryState,
)
from dmw.threads.memories.services.memory_rules import check_text, denied, may_change, not_found

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection, Sequence
    from datetime import datetime

    from dmw.kernel.config import MemorySettings
    from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
    from dmw.threads.memories.persistence.storage import MemoryStorage
    from dmw.threads.memories.services.sources import MemorySources, ResolvedSource, SourceDraft
    from dmw.threads.ports import MemoryPermissions, MemoryRights
    from dmw.threads.screening import SecretScreening

MAXIMUM_READ: Final = 10
MAXIMUM_SEARCH_RESULTS: Final = 20
_HAND_EVENTS: Final = frozenset(
    {
        MemoryEvent.CONFIRM,
        MemoryEvent.DISCARD,
        MemoryEvent.KEEP,
        MemoryEvent.RETIRE,
        MemoryEvent.RESTORE,
    }
)
"""What the owner does by hand; the rest is the cleanup's or a reading's."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MemoryDraft:
    title: str
    note: str | None
    sources: tuple[SourceDraft, ...]


@dataclass(frozen=True, slots=True)
class MemoryReading:
    """A memory as one reader has it: a passage they can't read is missing from its source."""

    memory: Memory
    sources: tuple[ResolvedSource, ...]

    def may_discard(self, user: UserId) -> bool:
        """Whether the memory is proposed and `user` its owner."""
        return self.memory.state is MemoryState.PROPOSED and may_change(self.memory, user)

    def may_confirm(self, user: UserId) -> bool:
        """Whether `user` may discard it and every passage it rests on can be read."""
        return self.may_discard(user) and all(source.passage for source in self.sources)


@final
class Memories:
    __slots__ = (
        "_characters_per_token",
        "_now",
        "_permissions",
        "_screening",
        "_settings",
        "_sources",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - the parts of one service, by keyword
        self,
        storage: MemoryStorage,
        sources: MemorySources,
        screening: SecretScreening,
        settings: MemorySettings,
        *,
        permissions: MemoryPermissions,
        characters_per_token: int,
        now: Callable[[], datetime],
    ) -> None:
        self._permissions = permissions
        self._storage = storage
        self._sources = sources
        self._screening = screening
        self._settings = settings
        self._characters_per_token = characters_per_token
        self._now = now

    # ------------------------------------------------------------ rights

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights:
        """What `user` may do with memories in the project now, from module A."""
        return await self._permissions.rights(project_id, user)

    # ------------------------------------------------------------ creating

    async def keep(
        self,
        project_id: ProjectId,
        draft: MemoryDraft,
        actor: UserId,
        *,
        kept_in: ThreadId | None = None,
        attached_to: MemoryAttachment | None = None,
    ) -> Memory:
        """A person keeps a memory for themselves: active at once, so no review step follows.
        `kept_in`: the "Keep a memory" Thread whose step this answers."""
        self._require_enabled()
        await self._require_reader(project_id, actor)
        origin = MemoryOrigin(kind=OriginKind.PERSON, user_id=actor, turn_id=None)
        return await self._create(
            project_id,
            draft,
            origin,
            MemoryState.ACTIVE,
            reason=None,
            replaces=None,
            kept_in=kept_in,
            attached_to=attached_to,
        )

    async def save_from_turn(  # noqa: PLR0913 - keyword-only facts of one save
        self,
        *,
        project_id: ProjectId,
        turn_id: TurnId,
        host: UserId,
        draft: MemoryDraft,
        reason: str,
        replaces: MemoryId | None,
        attached_to: MemoryAttachment | None = None,
    ) -> Memory:
        """An agent saves a memory for its host in a turn the host's agent runs
        (`save_memory`): kept at once or held for the host, as the host's own setting says;
        `attached_to`, the turn's Thread and step."""
        self._require_enabled()
        await self._require_reader(project_id, host)
        policy = AgentMemoryPolicy(await self._permissions.personal_policy(host))
        if policy is AgentMemoryPolicy.OFF:
            raise denied(
                message="Your agents may not save memories: your profile's setting says so.",
                rule="agent_memory_policy_off",
            )
        if await self._storage.memories.count_saved_in_turn(turn_id) >= (
            self._settings.maximum_saves_per_turn
        ):
            raise DmwError(
                ErrorCode.TOOL_CALL_LIMIT_EXCEEDED,
                "This turn has saved as many memories as it may.",
                details={"setting": "threads.memories.maximum_saves_per_turn"},
            )
        check_text(reason, "reason", MAXIMUM_REASON_CHARACTERS, required=True)
        if replaces is not None:
            await self._check_replaceable(project_id, host, replaces)
        state = MemoryState.ACTIVE if policy is AgentMemoryPolicy.KEEP else MemoryState.PROPOSED
        origin = MemoryOrigin(kind=OriginKind.AGENT, user_id=host, turn_id=turn_id)
        return await self._create(
            project_id,
            draft,
            origin,
            state,
            reason=reason.strip(),
            replaces=replaces,
            attached_to=attached_to,
        )

    async def _create(  # noqa: PLR0913 - the parts of one record
        self,
        project_id: ProjectId,
        draft: MemoryDraft,
        origin: MemoryOrigin,
        state: MemoryState,
        *,
        reason: str | None,
        replaces: MemoryId | None,
        kept_in: ThreadId | None = None,
        attached_to: MemoryAttachment | None = None,
    ) -> Memory:
        self._check_wording(draft.title, draft.note)
        if reason:
            self._screening.reject_secrets(reason, field="reason")
        await self._check_room(project_id, origin.user_id)
        now = self._now()
        memory = Memory(
            memory_id=MemoryId.generate(),
            project_id=project_id,
            owner_user_id=origin.user_id,
            title=draft.title.strip(),
            note=draft.note.strip() if draft.note and draft.note.strip() else None,
            reason=reason,
            sources=await self._sources.anchor(project_id, draft.sources, reader=origin.user_id),
            origin=origin,
            state=state,
            confirmed_by=None,
            replaces=replaces,
            created_at=now,
            updated_at=now,
            last_used_at=None,
            use_count=0,
            stale_since=None,
            retired_at=None,
            kept_in=kept_in,
            attached_to=attached_to,
        )
        if await self._storage.memories.insert(memory) is InsertOutcome.DUPLICATE_KEY:
            # A keep Thread keeps one memory: a concurrent retry of its answer won.
            kept = await self.kept_in_thread(kept_in) if kept_in is not None else None
            if kept is None or kept.owner_user_id != origin.user_id:
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "This Thread already keeps a memory.",
                    details={"thread_id": str(kept_in)},
                )
            return kept
        if state is MemoryState.ACTIVE:
            await self._retire_replaced(memory)
        return memory

    # ------------------------------------------------------------ changing

    async def change(self, memory_id: MemoryId, event: MemoryEvent, actor: UserId) -> Memory:
        """Confirm, discard, keep, retire or restore, as its owner `actor`; confirming needs
        every passage readable for them (`MemoryReading.may_confirm`)."""
        memory = await self.visible(memory_id, actor)
        if event not in _HAND_EVENTS:
            raise denied(message=f"No one applies '{event.value}' by hand; the cleanup does.")
        changed = await self._apply(memory, event, actor)
        if changed.state is MemoryState.ACTIVE and event is MemoryEvent.CONFIRM:
            await self._retire_replaced(changed)
        return changed

    async def edit(
        self, memory_id: MemoryId, *, title: str, note: str | None, actor: UserId
    ) -> Memory:
        """New wording, from the memory's Thread or the Workflow view that uses it, for its
        owner; MEM-5's states allow it while proposed, active or stale (ADR-0031 D5)."""
        memory = await self.visible(memory_id, actor)
        self._check_wording(title, note)
        MEMORY_STATE_MACHINE.apply(memory.state, MemoryEvent.EDIT)
        reworded = await self._storage.memories.reword(
            memory,
            title=title.strip(),
            note=note.strip() if note and note.strip() else None,
            now=self._now(),
        )
        if reworded is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The memory changed while it was edited; read it again.",
                details={"memory_id": str(memory_id)},
            )
        return reworded

    async def kept_in_thread(self, thread_id: ThreadId) -> Memory | None:
        """The memory a "Keep a memory" Thread keeps: each keeps one (ADR-0031 D5)."""
        return await self._storage.memories.find_kept_in(thread_id)

    async def name_keep_thread(self, memory_id: MemoryId, thread_id: ThreadId) -> Memory:
        """The memory's own small Thread, started for it (`MemoryThreads`)."""
        named = await self._storage.memories.set_kept_in(memory_id, thread_id)
        if named is None:
            raise not_found(memory_id)
        return named

    async def delete(self, memory_id: MemoryId, actor: UserId) -> None:
        """Its owner removes the record now, from any state. Thread entries are not touched."""
        memory = await self.visible(memory_id, actor)
        await self._storage.memories.delete(memory.memory_id)

    async def _apply(self, memory: Memory, event: MemoryEvent, actor: UserId | None) -> Memory:
        target = MEMORY_STATE_MACHINE.apply(memory.state, event)
        if event is MemoryEvent.CONFIRM and not (
            actor is not None and (await self.reading(memory, actor)).may_confirm(actor)
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A memory is confirmed only while all its passages can be read.",
                details={"reason": "passages_unavailable"},
            )
        moved = await self._storage.memories.move(
            memory, event, target, actor=actor, now=self._now()
        )
        if moved is not None:
            return moved
        fresh = await self._storage.memories.find(memory.memory_id)
        if fresh is None:
            raise not_found(memory.memory_id)
        return await self._apply(fresh, event, actor)

    async def _retire_replaced(self, memory: Memory) -> None:
        """Retire the memory it replaces, if it is still the same owner's: a project memory
        stored before J-01 (a) may name another author's."""
        if memory.replaces is None:
            return
        replaced = await self._storage.memories.find(memory.replaces)
        if (
            replaced is not None
            and replaced.owner_user_id == memory.owner_user_id
            and replaced.state.is_offered
        ):
            await self._apply(replaced, MemoryEvent.REPLACE, None)

    # ------------------------------------------------------------ reading

    async def visible(self, memory_id: MemoryId, reader: UserId) -> Memory:
        """The memory, if `reader` owns it: anyone else learns no such memory exists, so this
        is the owner check of every change too."""
        memory = await self._storage.memories.find(memory_id)
        if memory is None or not memory.visible_to(reader):
            raise not_found(memory_id)
        return memory

    async def catalogue(
        self,
        project_id: ProjectId,
        reader: UserId,
        *,
        states: Sequence[MemoryState],
        attached_to: ThreadId | None = None,
        kept_in: ThreadId | None = None,
    ) -> list[MemoryReading]:
        """The catalogue: `reader`'s own memories, with their passages; `attached_to`, only
        those kept from that Thread (its memories and their keep Threads); `kept_in`, the one
        a memory's own Thread keeps."""
        memories = await self._storage.memories.list_visible(
            project_id, reader, states=states, attached_to=attached_to, kept_in=kept_in
        )
        return await self._readings(memories, reader)

    async def catalogue_of_every_project(
        self,
        reader: UserId,
        *,
        states: Sequence[MemoryState],
        readable: Callable[[Collection[ProjectId]], Awaitable[Collection[ProjectId]]],
    ) -> list[MemoryReading]:
        """`reader`'s own memories in every project they may read now, with their passages.
        `readable`: which of these projects they may, as module A decides it; asked before any
        passage is read, so a project they lost contributes nothing."""
        owned = await self._storage.memories.list_owned(reader, states=states)
        open_to_reader = await readable({memory.project_id for memory in owned})
        return await self._readings(
            [memory for memory in owned if memory.project_id in open_to_reader], reader
        )

    async def _readings(self, memories: Sequence[Memory], reader: UserId) -> list[MemoryReading]:
        passages = await self._sources.read_each(memories, reader)
        return [
            MemoryReading(memory, sources)
            for memory, sources in zip(memories, passages, strict=True)
        ]

    async def reading(self, memory: Memory, reader: UserId) -> MemoryReading:
        """The memory with the exact text of the passages `reader` may read."""
        (reading,) = await self._readings([memory], reader)
        return reading

    async def search(
        self, project_id: ProjectId, reader: UserId, query: str, *, limit: int
    ) -> list[Memory]:
        if not query.strip() or len(query) > MAXIMUM_TITLE_CHARACTERS * 4:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A search query has 1 to {MAXIMUM_TITLE_CHARACTERS * 4} characters.",
                details={"field": "query"},
            )
        return await self._storage.memories.search(
            project_id, reader, query, limit=min(max(limit, 1), MAXIMUM_SEARCH_RESULTS)
        )

    async def read_for_turn(
        self, project_id: ProjectId, host: UserId, memory_ids: Sequence[MemoryId]
    ) -> list[MemoryReading]:
        """What `read_memories` returns: the host's offered memories, with their exact
        passages, as far as the host may read them. Reading is use: it counts, and a stale
        memory is active again."""
        if not 1 <= len(memory_ids) <= MAXIMUM_READ:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Read 1 to {MAXIMUM_READ} memories at a time.",
                details={"field": "memory_ids"},
            )
        found = {
            memory.memory_id: memory
            for memory in await self._storage.memories.find_many(memory_ids)
            if memory.project_id == project_id
            and memory.visible_to(host)
            and memory.state.is_offered
        }
        missing = [memory_id for memory_id in memory_ids if memory_id not in found]
        if missing:
            raise not_found(missing[0])
        asked = [found[memory_id] for memory_id in dict.fromkeys(memory_ids)]
        readings = [
            replace(reading, memory=await self._apply(reading.memory, MemoryEvent.USE, None))
            if reading.memory.state is MemoryState.STALE
            else reading
            for reading in await self._readings(asked, host)
        ]
        await self._storage.memories.record_use(list(found), self._now())
        return readings

    async def index_for_turn(
        self, project_id: ProjectId, host: UserId, *, can_save: bool
    ) -> tuple[str, ...]:
        """The memory index of a turn the host's agent runs; empty when memories are off.
        `can_save`: the turn is offered `save_memory`, which the heading then names."""
        if not self._settings.enabled:
            return ()
        memories = await self._storage.memories.list_visible(
            project_id, host, states=OFFERED_STATES
        )
        return memory_index_lines(
            memories,
            can_save=can_save,
            budget_tokens=self._settings.memory_index_budget_tokens,
            characters_per_token=self._characters_per_token,
        )

    # ------------------------------------------------------------ checks

    def _check_wording(self, title: str, note: str | None) -> None:
        check_text(title, "title", MAXIMUM_TITLE_CHARACTERS, required=True)
        check_text(note, "note", MAXIMUM_NOTE_CHARACTERS, required=False)
        for field, text in (("title", title), ("note", note)):
            if text:
                self._screening.reject_secrets(text, field=field)

    async def _require_reader(self, project_id: ProjectId, user: UserId) -> None:
        """Keeping a memory, or having one's agent save one, needs reading the project."""
        if not (await self.rights(project_id, user)).read:
            raise denied(
                message="You may not keep memories in this project.",
                rule="memory_keep_not_permitted",
            )

    def _require_enabled(self) -> None:
        if not self._settings.enabled:
            raise denied(message="Memories are off on this installation.", rule="memories_disabled")

    async def _check_room(self, project_id: ProjectId, owner: UserId) -> None:
        maximum = self._settings.maximum_active_personal_memories
        if await self._storage.memories.count_active(project_id, owner) >= maximum:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "There are as many memories as allowed; retire some in the catalogue first.",
                details={
                    "setting": "threads.memories.maximum_active_personal_memories",
                    "limit": maximum,
                },
            )

    async def _check_replaceable(
        self, project_id: ProjectId, host: UserId, replaces: MemoryId
    ) -> None:
        replaced = await self._storage.memories.find(replaces)
        if (
            replaced is None
            or replaced.project_id != project_id
            or not replaced.visible_to(host)
            or not replaced.state.is_offered
        ):
            raise not_found(replaces)
