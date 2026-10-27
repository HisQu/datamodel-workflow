"""Answers to the memory steps of "Keep a memory" and "Review memories" (ADR-0031 D5,
built provisionally, awaiting acceptance): the memories package's side of the
conversation's `MemoryAnswering`.

Both write through the memories service, the one write path for memories; nothing here
stores a memory or decides a permission. A `keep_memory` answer keeps the passages as a
memory whose Thread is this one, attached to the origin the step's input names. The step's
`result` is the memory's ID; a memory active at once ends the Workflow, so no review step
follows. A `review_memory` answer confirms or discards the memory its input names; a
retry that finds it already moved changes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ThreadId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.memories.domain.memory import MemoryAttachment, MemoryScope
from dmw.threads.memories.domain.states import MemoryEvent, MemoryState
from dmw.threads.memories.services.memories import MemoryDraft
from dmw.threads.memories.services.memory_rules import denied, may_review
from dmw.threads.memories.services.sources import SourceDraft
from dmw.threads.services.thread_actions.memory_answers import KeptMemory

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.entries import HumanStepInput, HumanStepRequestedPayload
    from dmw.threads.memories.services.memories import Memories
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.thread_actions.memory_answers import KeepMemoryAnswer
    from dmw.threads.services.turns.runner_parts import LoadedThread

_STEP_SEPARATOR: Final = "/"
_DECISIONS: Final = {
    "confirm": (MemoryEvent.CONFIRM, MemoryState.ACTIVE),
    "discard": (MemoryEvent.DISCARD, MemoryState.DISCARDED),
}


@final
class MemoryStepAnswers:
    __slots__ = ("_memories", "_storage")

    def __init__(self, memories: Memories, storage: ThreadsStorage) -> None:
        self._memories = memories
        self._storage = storage

    async def reviewers_among(
        self, project_id: ProjectId, request: HumanStepRequestedPayload, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """Who among `people` may confirm or discard the memory a review step shows, by the
        rule `review` checks (`may_review`); nobody if the step names no memory."""
        try:
            memory_id = _memory_id(request.reviewed_input())
        except DmwError:
            return frozenset()
        found: set[UserId] = set()
        for person in people:
            try:
                memory = await self._memories.visible(memory_id, person)
            except DmwError:
                continue
            rights = await self._memories.rights(project_id, person)
            if memory.project_id == project_id and may_review(memory, person, rights):
                found.add(person)
        return frozenset(found)

    async def keep(
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        answer: KeepMemoryAnswer | None,
        actor: UserId,
    ) -> KeptMemory:
        if answer is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "A keep memory step is answered with the memory: a title and its passages.",
                details={"field": "memory"},
            )
        thread = loaded.thread
        # One memory per keep Thread: an answer retried after its entry failed to append
        # finds the memory it kept the first time.
        kept = await self._memories.kept_in_thread(thread.thread_id)
        if kept is not None and kept.owner_user_id != actor:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This Thread already keeps another person's memory.",
                details={"memory_id": str(kept.memory_id)},
            )
        memory = kept or await self._memories.keep(
            thread.project_id,
            MemoryDraft(
                scope=MemoryScope(answer.scope),
                title=answer.title,
                note=answer.note,
                sources=tuple(
                    SourceDraft(
                        entry=passage.entry, quote=passage.quote, occurrence=passage.occurrence
                    )
                    for passage in answer.passages
                ),
            ),
            actor,
            kept_in=thread.thread_id,
            attached_to=await self._origin(loaded, request),
        )
        value = str(memory.memory_id)
        # SEAM(types-ontology): a `Memory` value once ADR-0032 reserves the type.
        return KeptMemory(
            result=ToolValueOutput(
                output_kind="value",
                value_kind=ValueKind.TEXT,
                value=value,
                digest=jcs_digest(value),
            ),
            ends_workflow=memory.state is MemoryState.ACTIVE,
        )

    async def review(
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        choice: str | None,
        actor: UserId,
    ) -> None:
        decision = _DECISIONS.get(choice or "")
        if decision is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "A memory review is answered with `confirm` or `discard`.",
                details={"field": "choice"},
            )
        event, reached = decision
        memory_id = _memory_id(request.reviewed_input())
        memory = await self._memories.visible(memory_id, actor)
        if memory.project_id != loaded.thread.project_id:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The reviewed memory belongs to another project than the Thread.",
                details={"memory_id": str(memory_id)},
            )
        if not may_review(memory, actor, await self._memories.rights(memory.project_id, actor)):
            raise denied(message="You may not confirm or discard this memory.")
        if memory.state is not reached:
            await self._memories.change(memory_id, event, actor)

    async def _origin(
        self, loaded: LoadedThread, request: HumanStepRequestedPayload
    ) -> MemoryAttachment | None:
        """The origin the step's `origin` input names, if it is a Thread of this project."""
        slot = request.response.get("origin")
        given = next((item for item in request.inputs if item.slot == slot), None)
        text = given.text.strip() if given is not None else ""
        if not text:
            return None
        thread_text, _, step_key = text.partition(_STEP_SEPARATOR)
        try:
            thread_id = ThreadId.parse(thread_text)
        except DmwError as error:
            raise _invalid_origin(text) from error
        origin = await self._storage.threads.find(thread_id)
        if origin is None or origin.project_id != loaded.thread.project_id:
            raise _invalid_origin(text)
        return MemoryAttachment(thread_id=thread_id, step_key=step_key or None)


def _memory_id(reviewed: HumanStepInput | None) -> MemoryId:
    value = reviewed.value if reviewed is not None else None
    text = (
        value.value
        if isinstance(value, ToolValueOutput)
        else reviewed.text
        if reviewed is not None
        else None
    )
    try:
        return MemoryId.parse(str(text).strip())
    except DmwError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The review step names no memory.",
            details={"field": "memory"},
        ) from error


def _invalid_origin(text: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        "The origin names no Thread of this project.",
        details={"field": "input_values.origin", "origin": text},
    )
