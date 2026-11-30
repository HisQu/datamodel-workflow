"""Whether work may start or go on, by the lifecycle of what it runs (process-governance.md
PG-6, Q-99 decided (c) by Johannes, 2026-10-20).

The state that counts is the one at the project's current `main`, the latest reviewed
word, not the Thread's bound content version. Two scopes:

- **New work** (a new Thread, a new batch, starting a planned batch) refuses a Workflow
  that runs anything retired (`item_retired`) or withdrawn (`item_withdrawn`).
- **Running work** (the next turn of a running Thread, an item of a batch already started)
  refuses only what is withdrawn: retiring is housekeeping and lets running work finish on
  its pinned versions, withdrawing stops a bad apple everywhere. The runner records the
  refusal as the Thread's problem entry before the turn; a turn already running finishes.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_files import lifecycle_field, parse_definition
from dmw.content.process.lifecycle import ItemLifecycle, lifecycle_of
from dmw.content.process.steps import AgentStepDefinition
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.steps import StepDefinition
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.process.process_listing import WorkflowListing
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import CollectionVersionRef


class RunScope(StrEnum):
    NEW_WORK = "new_work"
    """A new Thread or batch: neither retired nor withdrawn items start."""
    RUNNING_WORK = "running_work"
    """Work already running: only withdrawn items stop it."""


@dataclass(frozen=True, slots=True)
class PinnedState:
    """One item a turn runs, with its lifecycle at the project's current `main`."""

    kind: ProjectItemKind
    reference: VersionRef
    lifecycle: ItemLifecycle


def run_pins(
    step: VersionRef, definition: StepDefinition
) -> tuple[tuple[ProjectItemKind, VersionRef], ...]:
    """The step and the definitions it pins and runs: its prompt, skills, item tools, or
    its tool."""
    pins: list[tuple[ProjectItemKind, VersionRef]] = [(ProjectItemKind.STEP, step)]
    match definition:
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
        case TalkStepDefinition() as talk_step:
            pins.append((ProjectItemKind.PROMPT, VersionRef.parse(talk_step.prompt)))
        case _:
            pass
    return tuple(pins)


@final
class ProcessLifecycleService:
    __slots__ = ("_context", "_process_items", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        project_content: ProjectContentService,
        process_items: ProcessItemService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._process_items = process_items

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
        self, pins: Sequence[tuple[ProjectItemKind, VersionRef]], *, scope: RunScope
    ) -> tuple[PinnedState, ...]:
        """The states of what the work runs, refused by each state's own rule: `ITEM_WITHDRAWN`
        if any may not keep running, and for new work `ITEM_RETIRED` if any starts none."""
        states = await self.states_at_main(pins)
        withdrawn = [s for s in states if not s.lifecycle.state.keeps_running]
        if withdrawn:
            raise _refusal(
                ErrorCode.ITEM_WITHDRAWN,
                withdrawn,
                "was withdrawn as wrong or unsafe, so nothing runs it any more, in this "
                "Thread or any other. Its results are listed for re-review (PCQ-9).",
            )
        retired = [s for s in states if not s.lifecycle.state.starts_new_work]
        if retired and scope is RunScope.NEW_WORK:
            raise _refusal(
                ErrorCode.ITEM_RETIRED,
                retired,
                "was retired, so no new Thread or batch starts with it; work already "
                "running finishes. Start from a Workflow that no longer uses it.",
            )
        return states

    async def current_workflows(self, listing: WorkflowListing) -> WorkflowListing:
        """`listing` with each Workflow's lifecycle at its own project's `main`, the current
        word: one a library retired there shows retired where it is pinned (#251)."""
        states = await self.states_at_main(
            [(ProjectItemKind.WORKFLOW, entry.reference) for entry in listing.workflows]
        )
        return replace(
            listing,
            workflows=tuple(
                replace(entry, lifecycle=state.lifecycle)
                for entry, state in zip(listing.workflows, states, strict=True)
            ),
        )

    async def starts_new_work(self, workflow: VersionRef, version: CollectionVersionRef) -> bool:
        """Whether `require_workflow_startable` lets new work start on the Workflow at
        content version `version`: what a start offers."""
        states = await self.states_at_main(await self._pins(workflow, version))
        return all(state.lifecycle.state.starts_new_work for state in states)

    async def require_step_runnable(
        self, step: VersionRef, definition: StepDefinition, *, workflow: VersionRef | None
    ) -> tuple[PinnedState, ...]:
        """The next turn of running work: the step, what it pins, and its Workflow."""
        pins = run_pins(step, definition)
        if workflow is not None:
            pins = ((ProjectItemKind.WORKFLOW, workflow), *pins)
        return await self.require_runnable(pins, scope=RunScope.RUNNING_WORK)

    async def require_workflow_startable(
        self, workflow: VersionRef, version: CollectionVersionRef, *, scope: RunScope
    ) -> tuple[PinnedState, ...]:
        """Work on a Workflow version at content version `version`: it, its sub-workflows,
        and every step with what it pins."""
        return await self.require_runnable(await self._pins(workflow, version), scope=scope)

    async def _pins(
        self, workflow: VersionRef, version: CollectionVersionRef
    ) -> list[tuple[ProjectItemKind, VersionRef]]:
        references = await self._process_items.run_versions(workflow, version)
        pins: list[tuple[ProjectItemKind, VersionRef]] = []
        for reference in sorted(references, key=str):
            item = await self._project_content.open_item(reference)
            if isinstance(item, ProcessItemVersion):
                pins.append((item.kind, reference))
        return pins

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


def _refusal(code: ErrorCode, ended: Sequence[PinnedState], what: str) -> DmwError:
    first = ended[0]
    reason = f" Reason: {first.lifecycle.reason}" if first.lifecycle.reason else ""
    return DmwError(
        code,
        f"The {first.kind.value.replace('_', ' ')} {first.reference} {what}{reason}",
        details={
            "items": [str(state.reference) for state in ended],
            "replaced_by": [
                state.lifecycle.replaced_by
                for state in ended
                if state.lifecycle.replaced_by is not None
            ],
        },
    )
