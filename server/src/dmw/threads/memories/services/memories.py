"""Keeping, saving, confirming, retiring and reading memories (memory.md MEM-2 to MEM-5,
MEM-7).

Every permission is decided here, once, from module A's answers (`MemoryPermissions`,
asked afresh for each operation; ADR-0031 D5, built provisionally, awaiting acceptance):
a personal memory is its owner's alone; keeping, editing and approving project memories
follow the project's rules; what an agent saves follows the project's policy for project
scope and the host's own setting for personal scope. Routes and tools add no second check.
"""

from __future__ import annotations

from dataclasses import dataclass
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
    MemoryScope,
    OriginKind,
)
from dmw.threads.memories.domain.states import (
    MEMORY_STATE_MACHINE,
    OFFERED_STATES,
    MemoryEvent,
    MemoryState,
)
from dmw.threads.memories.services.memory_rules import (
    check_text,
    denied,
    may_change,
    may_review,
    not_found,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.kernel.config import MemorySettings
    from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
    from dmw.threads.memories.persistence.storage import MemoryStorage
    from dmw.threads.memories.services.sources import MemorySources, ResolvedSource, SourceDraft
    from dmw.threads.ports import MemoryPermissions, MemoryRights
    from dmw.threads.screening import SecretScreening

MAXIMUM_READ: Final = 10
MAXIMUM_SEARCH_RESULTS: Final = 20
_OWNER_EVENTS: Final = frozenset({MemoryEvent.KEEP, MemoryEvent.RETIRE, MemoryEvent.RESTORE})
"""Events for the owner, or for a project memory whoever may edit project memories."""
_REVIEW_EVENTS: Final = frozenset({MemoryEvent.CONFIRM, MemoryEvent.DISCARD})
"""Events of a proposal: its owner for personal scope; for project scope, whoever may
approve project memories."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MemoryDraft:
    scope: MemoryScope
    title: str
    note: str | None
    sources: tuple[SourceDraft, ...]


@dataclass(frozen=True, slots=True)
class MemoryReading:
    memory: Memory
    sources: tuple[ResolvedSource, ...]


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

    # ------------------------------------------------------------ policy

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights:
        """What `user` may do with memories in the project now, from module A."""
        return await self._permissions.rights(project_id, user)

    async def policy(self, project_id: ProjectId) -> AgentMemoryPolicy:
        """What becomes of a project memory an agent saves in this project."""
        stored = await self._storage.policies.find(project_id)
        return stored or AgentMemoryPolicy(self._settings.project_agent_policy)

    async def set_policy(
        self, project_id: ProjectId, policy: AgentMemoryPolicy, actor: UserId
    ) -> AgentMemoryPolicy:
        """Built provisionally, awaiting acceptance: project administrators decide."""
        if not (await self.rights(project_id, actor)).administer:
            raise denied(message="Only a project administrator changes the agent memory policy.")
        await self._storage.policies.store(project_id, policy, actor, self._now())
        return policy

    async def _agent_policy(
        self, project_id: ProjectId, scope: MemoryScope, host: UserId
    ) -> AgentMemoryPolicy:
        if scope is MemoryScope.PERSONAL:
            return AgentMemoryPolicy(await self._permissions.personal_policy(host))
        return await self.policy(project_id)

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
        """A person keeps a memory. A personal one is active at once. A project one waits
        under the project's `confirm` policy, so a review step follows, unless the keeper
        may approve project memories: then keeping is the confirmation (ADR-0031 D5, built
        provisionally). `kept_in`: the "Keep a memory" Thread whose step this answers."""
        self._require_enabled()
        rights = await self._require_keep(project_id, draft.scope, actor)
        waits = (
            draft.scope is MemoryScope.PROJECT
            and not rights.approve
            and await self.policy(project_id) is AgentMemoryPolicy.CONFIRM
        )
        origin = MemoryOrigin(kind=OriginKind.PERSON, user_id=actor, turn_id=None)
        return await self._create(
            project_id,
            draft,
            origin,
            MemoryState.PROPOSED if waits else MemoryState.ACTIVE,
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
        """An agent saves a memory in a turn its host's agent runs (`save_memory`);
        `attached_to`, the turn's Thread and step."""
        self._require_enabled()
        await self._require_keep(project_id, draft.scope, host)
        policy = await self._agent_policy(project_id, draft.scope, host)
        if policy is AgentMemoryPolicy.OFF:
            raise denied(
                message=f"Agents may not save {draft.scope.value} memories here.",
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
            await self._check_replaceable(project_id, host, draft.scope, replaces)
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
        await self._check_room(project_id, draft.scope, origin.user_id)
        now = self._now()
        memory = Memory(
            memory_id=MemoryId.generate(),
            project_id=project_id,
            scope=draft.scope,
            owner_user_id=origin.user_id,
            title=draft.title.strip(),
            note=draft.note.strip() if draft.note and draft.note.strip() else None,
            reason=reason,
            sources=await self._sources.anchor(project_id, draft.sources),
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
        """Confirm, discard, keep, retire or restore, as `actor`."""
        memory = await self.visible(memory_id, actor)
        rights = await self.rights(memory.project_id, actor)
        if event in _OWNER_EVENTS:
            if not may_change(memory, actor, rights):
                raise denied(message="Only the memory's owner or its project's editors may.")
        elif event in _REVIEW_EVENTS:
            if not may_review(memory, actor, rights):
                raise denied(message="You may not confirm or discard this memory.")
        else:
            raise denied(message=f"No one applies '{event.value}' by hand; the cleanup does.")
        changed = await self._apply(memory, event, actor)
        if changed.state is MemoryState.ACTIVE and event is MemoryEvent.CONFIRM:
            await self._retire_replaced(changed)
        return changed

    async def edit(
        self, memory_id: MemoryId, *, title: str, note: str | None, actor: UserId
    ) -> Memory:
        """New wording, from the memory's Thread or the Workflow view that uses it, for its
        owner or the project's editors; MEM-5's states allow it while proposed, active or
        stale (ADR-0031 D5, built provisionally)."""
        memory = await self.visible(memory_id, actor)
        if not may_change(memory, actor, await self.rights(memory.project_id, actor)):
            raise denied(message="Only the memory's owner or its project's editors may.")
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
        """Remove the record now, from any state. Thread entries are not touched."""
        memory = await self.visible(memory_id, actor)
        if not may_change(memory, actor, await self.rights(memory.project_id, actor)):
            raise denied(message="Only the memory's owner or its project's editors may.")
        await self._storage.memories.delete(memory.memory_id)

    async def _apply(self, memory: Memory, event: MemoryEvent, actor: UserId | None) -> Memory:
        target = MEMORY_STATE_MACHINE.apply(memory.state, event)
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
        if memory.replaces is None:
            return
        replaced = await self._storage.memories.find(memory.replaces)
        if replaced is not None and replaced.state.is_offered:
            await self._apply(replaced, MemoryEvent.REPLACE, None)

    # ------------------------------------------------------------ reading

    async def visible(self, memory_id: MemoryId, reader: UserId) -> Memory:
        memory = await self._storage.memories.find(memory_id)
        if memory is None or not memory.visible_to(reader):
            raise not_found(memory_id)
        return memory

    async def catalogue(  # noqa: PLR0913 - the reader, then keyword-only filters
        self,
        project_id: ProjectId,
        reader: UserId,
        *,
        states: Sequence[MemoryState],
        scope: MemoryScope | None,
        attached_to: ThreadId | None = None,
        kept_in: ThreadId | None = None,
    ) -> list[MemoryReading]:
        """The catalogue: the memories `reader` may see, with their passages; `attached_to`,
        only those kept from that Thread (its memories and their keep Threads); `kept_in`,
        the one a memory's own Thread keeps."""
        memories = await self._storage.memories.list_visible(
            project_id, reader, states=states, scope=scope, attached_to=attached_to, kept_in=kept_in
        )
        return [await self.reading(memory) for memory in memories]

    async def reading(self, memory: Memory) -> MemoryReading:
        """The memory with its passages' exact text."""
        return MemoryReading(memory, await self._sources.read(memory))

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
        """What `read_memories` returns: offered memories the host may see, with their exact
        passages. Reading is use: it counts, and a stale memory is active again."""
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
        readings: list[MemoryReading] = []
        for memory_id in dict.fromkeys(memory_ids):
            memory = found[memory_id]
            if memory.state is MemoryState.STALE:
                memory = await self._apply(memory, MemoryEvent.USE, None)
            readings.append(MemoryReading(memory, await self._sources.read(memory)))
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

    async def _require_keep(
        self, project_id: ProjectId, scope: MemoryScope, user: UserId
    ) -> MemoryRights:
        """Keeping a project memory needs the project's keep rule; a personal one, reading."""
        rights = await self.rights(project_id, user)
        if not (rights.keep if scope is MemoryScope.PROJECT else rights.read):
            raise denied(
                message=f"You may not keep {scope.value} memories in this project.",
                rule="memory_keep_not_permitted",
            )
        return rights

    def _require_enabled(self) -> None:
        if not self._settings.enabled:
            raise denied(message="Memories are off on this installation.", rule="memories_disabled")

    async def _check_room(self, project_id: ProjectId, scope: MemoryScope, owner: UserId) -> None:
        personal = scope is MemoryScope.PERSONAL
        maximum = (
            self._settings.maximum_active_personal_memories
            if personal
            else self._settings.maximum_active_memories_per_project
        )
        held = await self._storage.memories.count_active(
            project_id, scope, owner if personal else None
        )
        if held >= maximum:
            setting = (
                "maximum_active_personal_memories"
                if personal
                else "maximum_active_memories_per_project"
            )
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "There are as many memories as allowed; retire some in the catalogue first.",
                details={"setting": f"threads.memories.{setting}", "limit": maximum},
            )

    async def _check_replaceable(
        self, project_id: ProjectId, host: UserId, scope: MemoryScope, replaces: MemoryId
    ) -> None:
        replaced = await self._storage.memories.find(replaces)
        if (
            replaced is None
            or replaced.project_id != project_id
            or not replaced.visible_to(host)
            or not replaced.state.is_offered
        ):
            raise not_found(replaces)
        if replaced.scope is not scope:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A memory replaces one of its own scope.",
                details={"field": "replaces"},
            )
