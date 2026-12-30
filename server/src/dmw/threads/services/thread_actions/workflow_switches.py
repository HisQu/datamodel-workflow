"""Starting a Workflow on a Thread that exists: attaching one to a free Thread, or switching
at any step from the one it follows to another, fed by the outputs made so far (threads.md
T-7; F126; ADR-0040).

- **Options** (`options`, writes nothing): what the Thread's steps made so far, and the
  Workflows module B finds compatible with it, each prepared with the outputs it would
  carry and the inputs still missing; or the one Workflow named, with the person's choice
  of output for an input. A start's documents stand in while nothing was made (F123).
- **Switch** (`switch`, the host): one `workflow_event: started` entry that names the
  Workflow left and its furthest settled step, the outputs carried into the new one's
  inputs, the values given, and the waiting human request it withdraws (RF-03). Nothing
  runs by itself (T-7). Refused while a turn is open (`thread_busy`), in a batch item's
  Thread, which follows its batch's Workflow (D3; a follow-up), and while the first step of
  the Workflow switched to lacks a required input (ADR-0040 D5); a later step's are asked
  when it is due (W-7 B). Switching is new work, as a fork is: a Workflow that runs anything
  retired or withdrawn is refused (PG-6, SOT-03b).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import DESTINATION_SEPARATOR, DisabledCode, ValueSource
from dmw.content.public.services import MadeOutput, PrepareIntent, RunScope
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import user_author
from dmw.threads.domain.projected_values import projected_value
from dmw.threads.domain.workflow_event_entries import (
    CarriedOutput,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.domain.workflow_switch import furthest_settled, made_so_far
from dmw.threads.preparation.wiring_facts import available_types, entry_types
from dmw.threads.services.thread_actions.start_values import read_builtin_inputs
from dmw.threads.services.thread_log.guards import (
    require_host,
    require_no_open_turn,
    require_writer,
)
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import StepPlan
    from dmw.content.public.services import Preparation
    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import EarlierOutput, PathView
    from dmw.threads.domain.projected_values import ProjectedValue
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts


@dataclass(frozen=True, slots=True)
class OutputChoice:
    """An output made so far, named by its entry and part."""

    entry: int
    part: str


class SwitchRefusal(StrEnum):
    BATCH_ITEM = "batch_item"
    """The Thread runs one item of a batch, which follows its batch's Workflow."""


@dataclass(frozen=True, slots=True)
class MadeSoFar:
    """An output the Thread's steps made, as a switch offers it."""

    made: EarlierOutput
    value: ProjectedValue
    """What it gave, as a person reads it at a glance (WD-4); its entry shows all of it."""
    step_name: str | None
    """The name of the step version that made it; `None` when that version does not read."""


@dataclass(frozen=True, slots=True)
class SwitchOptions:
    made: tuple[MadeSoFar, ...]
    """What the Thread's steps made so far, oldest first; each prepared Workflow's carried
    inputs name one by its index here."""
    preparation: Preparation
    """The compatible Workflows, without the one the Thread follows; or the one named."""
    refused: SwitchRefusal | None
    """Why no Workflow can start on this Thread; `None` when one can."""


@final
class WorkflowSwitches:
    __slots__ = ("_context", "_runs_in_batch", "_starts")

    def __init__(
        self,
        context: ServiceContext,
        starts: ThreadStarts,
        runs_in_batch: Callable[[ThreadId], Awaitable[bool]],
    ) -> None:
        self._context = context
        self._starts = starts
        self._runs_in_batch = runs_in_batch
        """`BatchReads.runs_in_batch`, handed in by the module (a sibling layer)."""

    async def options(
        self,
        thread_id: ThreadId,
        *,
        workflow: VersionRef | None,
        carried: Mapping[str, OutputChoice],
        values: Mapping[str, JsonValue],
    ) -> SwitchOptions:
        """The Workflows that can start on the Thread now, or the one named, prepared with
        what its steps made so far."""
        view = (await self._context.runner.load(thread_id)).view
        made = made_so_far(view)
        preparation = await self._prepare(view, made, workflow, carried, values)
        if workflow is None and view.workflow is not None:
            followed = VersionRef.parse(view.workflow).item_id
            preparation = replace(
                preparation,
                workflows=tuple(
                    item
                    for item in preparation.workflows
                    if item.entry.reference.item_id != followed
                ),
            )
        refused = await self._refusal(thread_id)
        names = await self._step_names(made)
        return SwitchOptions(
            made=tuple(
                MadeSoFar(
                    made=item,
                    value=projected_value(item.part, item.output),
                    step_name=None if item.output.step is None else names.get(item.output.step),
                )
                for item in made
            ),
            preparation=preparation,
            refused=refused,
        )

    async def switch(  # noqa: PLR0913 - keyword-only facts of one action
        self,
        thread_id: ThreadId,
        *,
        workflow: VersionRef,
        carried: Mapping[str, OutputChoice],
        values: Mapping[str, JsonValue],
        expected_last_entry: int,
        actor: UserId,
    ) -> ThreadEntry:
        """Start `workflow` on the Thread, leaving the one it follows (F126)."""
        loaded = await self._context.runner.load(thread_id)
        view = loaded.view
        require_host(view, actor)
        require_writer(view, actor)  # a closed Run is read-only
        if await self._refusal(thread_id) is SwitchRefusal.BATCH_ITEM:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This Thread runs one item of a batch, which follows the batch's Workflow.",
                details={"field": "workflow", "rule": SwitchRefusal.BATCH_ITEM.value},
            )
        require_no_open_turn(view)
        await self._starts.check_references(loaded.thread.project_id, workflow)
        await self._starts.check_workflow_lifecycle(
            workflow, view.bindings.content_version, scope=RunScope.NEW_WORK
        )
        outline = await self._context.outlines.outline(str(workflow), view.bindings.content_version)
        await self._starts.admission.require_start(loaded.thread.project_id, outline, actor)
        version = CollectionVersionRef.parse(view.bindings.content_version)
        start_values = await self._context.content.process_contracts.start_values(
            version, workflow, available_types(view.bindings), values
        )
        read_builtin_inputs(outline, start_values)
        made = made_so_far(view)
        (prepared,) = (await self._prepare(view, made, workflow, carried, values)).workflows
        unfit = next(
            (
                reason
                for reason in prepared.readiness.reasons
                if reason.code is DisabledCode.INVALID_VALUE
                and reason.source is ValueSource.CARRIED_OUTPUT
            ),
            None,
        )
        if unfit is not None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The output chosen for an input does not fit it.",
                details={"field": f"carried.{unfit.input}", "rule": "output_does_not_fit"},
            )
        _require_first_step_inputs(prepared.steps)
        waiting = view.open_human_step
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=WorkflowEventPayload(
                    kind="workflow_event",
                    event=WorkflowEventKind.STARTED,
                    step_key=None,
                    workflow=str(workflow),
                    from_workflow=view.workflow,
                    after_step=None if view.workflow is None else furthest_settled(view),
                    carried=tuple(
                        CarriedOutput(
                            destination=item.destination,
                            entry=made[item.output].output.entry,
                            part=made[item.output].part,
                        )
                        for item in prepared.carried
                    ),
                    input_values=dict(start_values),
                    supersedes=None if waiting is None else waiting.request_entry,
                ),
            ),
            expected_last=expected_last_entry,
        )
        await self._context.runner.advance(thread_id)
        return appended.entry

    async def _prepare(
        self,
        view: PathView,
        made: tuple[EarlierOutput, ...],
        workflow: VersionRef | None,
        carried: Mapping[str, OutputChoice],
        values: Mapping[str, JsonValue],
    ) -> Preparation:
        return await self._context.content.process_contracts.prepare(
            PrepareIntent(
                version=CollectionVersionRef.parse(view.bindings.content_version),
                available=available_types(view.bindings),
                wanted_output=None,
                workflow=workflow,
                values=values,
                started_from=entry_types(view.bindings),
                made=tuple(
                    MadeOutput(
                        step=None
                        if item.output.step is None
                        else VersionRef.parse(item.output.step),
                        part=item.part,
                        kind=item.output.kind,
                        preview=projected_value(item.part, item.output).model_dump(mode="json"),
                    )
                    for item in made
                ),
                carried={
                    destination: _index_of(made, destination, choice)
                    for destination, choice in carried.items()
                },
            )
        )

    async def _step_names(self, made: tuple[EarlierOutput, ...]) -> dict[str, str]:
        """The name of each step version that made an output, as the person knows the step;
        a version that no longer reads is left out."""
        names: dict[str, str] = {}
        for step in {item.output.step for item in made if item.output.step is not None}:
            try:
                content = await self._context.content.process_items.open_step(
                    VersionRef.parse(step)
                )
            except DmwError:
                continue
            names[step] = content.definition.name
        return names

    async def _refusal(self, thread_id: ThreadId) -> SwitchRefusal | None:
        return SwitchRefusal.BATCH_ITEM if await self._runs_in_batch(thread_id) else None


def _require_first_step_inputs(plans: tuple[StepPlan, ...]) -> None:
    """The first step of the Workflow switched to has every required input it takes: carried,
    given, or filled by the Thread (ADR-0040 D5); a later step's are asked when it is due
    (W-7 B). `invalid_value` naming the first one missing, as a start's value problems do."""
    first = plans[0] if plans else None
    missing = (
        ()
        if first is None
        else tuple(reason for reason in first.reasons if reason.code in _MISSING)
    )
    if first is None or not missing:
        return
    fields = [
        f"input_values.{first.key}{DESTINATION_SEPARATOR}{reason.input}" for reason in missing
    ]
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "The Workflow's first step still needs a value: give it here, or carry an output in.",
        details={
            "field": fields[0],
            "rule": missing[0].code.value,
            "problems": [
                {"field": field, "rule": reason.code.value}
                for field, reason in zip(fields, missing, strict=True)
            ],
        },
    )


_MISSING: Final = frozenset(
    {DisabledCode.MISSING_INPUT, DisabledCode.MISSING_CONTEXT, DisabledCode.UNBOUND_ROLE}
)


def _index_of(made: tuple[EarlierOutput, ...], destination: str, choice: OutputChoice) -> int:
    """The index of the chosen output among those made so far."""
    found = next(
        (
            index
            for index, item in enumerate(made)
            if item.output.entry == choice.entry and item.part == choice.part
        ),
        None,
    )
    if found is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The output chosen for an input is not one this Thread made.",
            details={"field": f"carried.{destination}", "rule": "not_made_here"},
        )
    return found
