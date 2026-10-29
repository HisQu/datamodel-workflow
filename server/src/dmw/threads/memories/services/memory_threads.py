"""Each memory's own small Thread (ADR-0031 D5, refined 27 Oct: "its own small thread";
built provisionally, awaiting acceptance).

A person who keeps a memory through "Keep a memory" answers its keep step, so that run is
the memory's Thread. A memory kept elsewhere, by an agent's `save_memory` in its turn or
by the HTTP keep route, gets one here: a run of the project's "Review memories" (the
Workflow whose `purpose` is `review_memories`, its libraries' included), started by the
memory's owner. A proposed memory waits in its review step, run with the memory as its
value; an active one needs no review, so the step is skipped and the run completes. The
step is found by its response kind, never by name. A project whose content has no such
Workflow keeps the memory without a Thread.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import HumanStepDefinition, ReviewMemoryResponse, WorkflowPurpose
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.memories.domain.memory import MemoryScope
from dmw.threads.memories.domain.states import MemoryState
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.services.thread_actions.memory_answers import REVIEW_MEMORY_RESPONSE

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import MemoryId, ThreadId, UserId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef
    from dmw.threads.domain.path_types import WorkflowOutline
    from dmw.threads.memories.domain.memory import Memory
    from dmw.threads.memories.domain.states import MemoryEvent
    from dmw.threads.memories.services.memories import Memories
    from dmw.threads.services.thread_actions.conversation import Conversation
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner import Runner

_PERSONAL_TITLE: Final = "A personal memory"
"""A personal memory's title stays out of a Thread others can list (MEM-4)."""


@final
class MemoryThreads:
    __slots__ = ("_content", "_conversation", "_hosting", "_memories", "_runner", "_starts")

    def __init__(  # noqa: PLR0913 - the parts, by keyword
        self,
        *,
        content: ContentModule,
        memories: Memories,
        starts: ThreadStarts,
        hosting: Hosting,
        conversation: Conversation,
        runner: Runner,
    ) -> None:
        self._content = content
        self._memories = memories
        self._starts = starts
        self._hosting = hosting
        self._conversation = conversation
        self._runner = runner

    async def decide(self, memory_id: MemoryId, event: MemoryEvent, actor: UserId) -> Memory:
        """Confirm or discard a proposal from outside its Thread (the HTTP route): through
        the review step waiting in its own Thread, so the Thread settles too, as the change
        set routes answer through their review step (ADR-0026); directly when none waits."""
        memory = await self._memories.visible(memory_id, actor)
        waiting = await self._waiting_review(memory)
        if waiting is None:
            return await self._memories.change(memory_id, event, actor)
        await self._conversation.record_human_input(
            waiting[0],
            answers_entry=waiting[1],
            comment=None,
            choice=event.value,
            result=None,
            client_key=f"memory-{event.value}-{memory_id}-{waiting[1]}",
            actor=actor,
        )
        return await self._memories.visible(memory_id, actor)

    async def _waiting_review(self, memory: Memory) -> tuple[ThreadId, int] | None:
        """The memory's Thread and its waiting `review_memory` request for this memory."""
        if memory.kept_in is None:
            return None
        loaded = await self._runner.load(memory.kept_in)
        waiting = loaded.view.open_human_step
        if waiting is None or loaded.view.state is ThreadState.CLOSED:
            return None
        request = next((item for item in loaded.path if item.number == waiting.request_entry), None)
        payload = request.payload if request is not None else None
        if (
            not isinstance(payload, HumanStepRequestedPayload)
            or payload.response.get("kind") != REVIEW_MEMORY_RESPONSE
        ):
            return None
        reviewed = payload.reviewed_input()
        named = (
            reviewed.value.value
            if reviewed is not None and isinstance(reviewed.value, ToolValueOutput)
            else reviewed.text
            if reviewed is not None
            else None
        )
        if str(named).strip() != str(memory.memory_id):
            return None
        return memory.kept_in, waiting.request_entry

    async def ensure_keep_thread(self, memory: Memory) -> Memory:
        """The memory with its own Thread, started now if it has none."""
        if memory.kept_in is not None:
            return memory
        version = await self._content.project_content.latest_version(memory.project_id)
        workflow = await self._review_workflow(version)
        if workflow is None:
            return memory
        owner = memory.owner_user_id
        loaded = await self._starts.start(
            project_id=memory.project_id,
            title=memory.title if memory.scope is MemoryScope.PROJECT else _PERSONAL_TITLE,
            workflow=workflow,
            bindings=ThreadBindings(
                content_version=str(version), corpus_version=None, subject=None
            ),
            settings=None,
            actor=owner,
            client_key=f"memory-thread-{memory.memory_id}",
        )
        thread_id = loaded.thread.thread_id
        named = await self._memories.name_keep_thread(memory.memory_id, thread_id)
        review = await self._review_step(loaded.outline)
        if review is None:
            return named
        step_key, memory_input = review
        if memory.state is MemoryState.PROPOSED:
            await self._conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.STEP,
                step_key=step_key,
                step=None,
                input_entries={},
                input_values={memory_input: str(memory.memory_id)},
                client_key=f"memory-review-{memory.memory_id}",
                actor=owner,
            )
        else:
            await self._hosting.workflow_action(
                thread_id,
                event=WorkflowEventKind.SKIPPED,
                step_key=step_key,
                expected_last_entry=loaded.view.last_number,
                actor=owner,
            )
        return named

    async def _review_workflow(self, version: CollectionVersionRef) -> VersionRef | None:
        listing = await self._content.process_contracts.list_workflows(version, text_filter=None)
        return next(
            (
                entry.reference
                for entry in listing.workflows
                if entry.purpose is WorkflowPurpose.REVIEW_MEMORIES
            ),
            None,
        )

    async def _review_step(self, outline: WorkflowOutline | None) -> tuple[str, str] | None:
        """The first `review_memory` step: its key and the input naming the memory."""
        for step in outline.steps if outline is not None else ():
            if step.kind != "human":
                continue
            definition = (await self._content.process_items.open_step(step.step)).definition
            if isinstance(definition, HumanStepDefinition) and isinstance(
                definition.response, ReviewMemoryResponse
            ):
                return step.key, definition.response.input
        return None
