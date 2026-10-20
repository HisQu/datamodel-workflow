"""Whether a step may run, by the lifecycle of what it runs (process-governance.md PG-6).

The state that counts is the one at the project's current `main`, the latest reviewed
word, not the Thread's bound content version: retiring is also the stop for a bad tool. So a
retired step, prompt, skill, tool or Workflow refuses every new turn, in new Threads and in
Threads already running that pin it, with `item_retired`; the runner records that as the
Thread's problem entry before the turn (Q-99, option a: Claude's proposal, built
provisionally, awaiting Johannes's answer). A turn already running finishes. Deprecated and
draft items run; their state is shown where they are viewed.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, final

from dmw.content.process.definition_files import lifecycle_field, parse_definition
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState, lifecycle_of
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.project.project_repository import required_blob
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.services.context import ContentContext
    from dmw.content.services.project_content import ProjectContentService
    from dmw.kernel.ids import CollectionId


@dataclass(frozen=True, slots=True)
class PinnedState:
    """One item a turn runs, with its lifecycle at the project's current `main`."""

    kind: ProjectItemKind
    reference: VersionRef
    lifecycle: ItemLifecycle


def run_pins(
    step: VersionRef, content: StepContent
) -> tuple[tuple[ProjectItemKind, VersionRef], ...]:
    """The step and the definitions it pins and runs: its prompt, skills, item tools, or
    its tool."""
    pins: list[tuple[ProjectItemKind, VersionRef]] = [(ProjectItemKind.STEP, step)]
    match content.definition:
        case AgentStepDefinition() as agent:
            pins.append((ProjectItemKind.PROMPT, VersionRef.parse(agent.prompt)))
            pins.extend(
                (ProjectItemKind.SKILL, VersionRef.parse(use.skill)) for use in agent.skills
            )
            pins.extend(
                (ProjectItemKind.TOOL, VersionRef.parse(tool)) for tool in agent.tools.item_tools
            )
        case ToolStepDefinition() as tool_step:
            if isinstance(tool_step.tool_reference, VersionRef):
                pins.append((ProjectItemKind.TOOL, tool_step.tool_reference))
        case _:
            pass
    return tuple(pins)


@final
class ProcessLifecycleService:
    __slots__ = ("_context", "_project_content")

    def __init__(self, context: ContentContext, project_content: ProjectContentService) -> None:
        self._context = context
        self._project_content = project_content

    async def states_at_main(
        self, pins: Sequence[tuple[ProjectItemKind, VersionRef]]
    ) -> tuple[PinnedState, ...]:
        """Each pinned item's lifecycle in its project's current `main`: the state of its
        latest version there. An item `main` does not hold is active (it runs only if it is
        reviewed, which other rules check)."""
        states: list[PinnedState] = []
        for kind, reference in pins:
            record = await self._project_content.collection_of_item(reference.item_id)
            lifecycle = await in_worker_thread(
                partial(self._at_main, record.collection_id, kind, reference)
            )
            states.append(PinnedState(kind=kind, reference=reference, lifecycle=lifecycle))
        return tuple(states)

    async def require_runnable(
        self, pins: Sequence[tuple[ProjectItemKind, VersionRef]]
    ) -> tuple[PinnedState, ...]:
        """The states of what a turn runs; `ITEM_RETIRED` if any is retired."""
        states = await self.states_at_main(pins)
        retired = [state for state in states if state.lifecycle.state is LifecycleState.RETIRED]
        if retired:
            first = retired[0]
            reason = f" Reason: {first.lifecycle.reason}" if first.lifecycle.reason else ""
            raise DmwError(
                ErrorCode.ITEM_RETIRED,
                f"The {first.kind.value.replace('_', ' ')} {first.reference} was retired, so "
                f"this step no longer runs, in this Thread or any other.{reason} Fork the "
                "Thread onto a Workflow that no longer uses it.",
                details={
                    "items": [str(state.reference) for state in retired],
                    "replaced_by": [
                        state.lifecycle.replaced_by
                        for state in retired
                        if state.lifecycle.replaced_by is not None
                    ],
                },
            )
        return states

    async def require_step_runnable(
        self, step: VersionRef, content: StepContent, *, workflow: VersionRef | None
    ) -> tuple[PinnedState, ...]:
        """`require_runnable` for a step turn: the step, what it pins, and its Workflow."""
        pins = run_pins(step, content)
        if workflow is not None:
            pins = ((ProjectItemKind.WORKFLOW, workflow), *pins)
        return await self.require_runnable(pins)

    def _at_main(
        self, collection_id: CollectionId, kind: ProjectItemKind, reference: VersionRef
    ) -> ItemLifecycle:
        store = self._context.open_store(collection_id)
        head = store.read_reference(self._context.main_branch)
        if head is None:
            return lifecycle_of(None)
        for path in item_paths(kind, reference.item_id):
            stored = store.read_file(head, path)
            if stored is not None:
                content = parse_definition(required_blob(store, stored.blob)).content
                return lifecycle_of(lifecycle_field(content))
        return lifecycle_of(None)
