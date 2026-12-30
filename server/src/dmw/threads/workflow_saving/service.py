"""Save as Workflow: read a Thread's path, build the definitions, and propose them as one
change set for review (reviews.md R-8). Module B validates and stores; this module only
knows what the Thread ran."""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import StepContent
from dmw.content.public.project import CreateItem
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.saved_picks import (
    OpenInput,
    PickedKind,
    accepted_entries,
    read_picks,
    save_candidate,
)
from dmw.threads.preparation.input_parts import parts_read
from dmw.threads.services.thread_log.guards import thread_not_found
from dmw.threads.workflow_saving.planning import (
    given_values,
    input_wires,
    is_asked,
    kept_defaults,
    reply_prompt,
    reply_step,
    saved_workflow,
    with_open_inputs,
    workflow_keys,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.process import PlannedInput, StepDefinition, WorkflowContent
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.content.public.services import DraftWorkflow
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.saved_picks import PickedEntry, SaveCandidate, WorkflowPick
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext

_UNWRITTEN_PROMPT: Final = f"{ItemId.generate()}@{'1' * 40}"
"""What an offered reply's step pins: no prompt is written before a save, and none is read."""
_ALONE: Final = "alone"
"""The key of a step planned alone for the list."""
_UNOPENED: Final = frozenset(
    {
        ErrorCode.RESOURCE_NOT_FOUND,
        ErrorCode.INVALID_VALUE,
        ErrorCode.DEFINITION_INVALID,
        ErrorCode.THREAD_LOG_INVALID,
    }
)
"""What a listed step, or the Workflow and path it ran on, answers when it does not open."""


@dataclass(frozen=True, slots=True)
class SavedStep:
    """One step of the saved Workflow and where it came from."""

    key: str
    entry_number: int
    step: str
    """The pinned step version."""
    created_prompt: ItemId | None
    created_step: ItemId | None


@dataclass(frozen=True, slots=True)
class SavedWorkflow:
    change_set: ChangeSetView
    steps: tuple[SavedStep, ...]


@dataclass(frozen=True, slots=True)
class SaveOffer:
    """What a save of the Run can take, as the Run stands now."""

    saved_at: int
    """The Run's last entry, which the save is made at."""
    candidates: tuple[SaveCandidate, ...]


@dataclass(frozen=True, slots=True)
class _ResolvedStep:
    """A pick's step: pinned, or created with its prompt in the same commit."""

    reference: str
    definition: StepDefinition
    edits: tuple[ItemEdit, ...]
    created_prompt: ItemId | None
    created_step: ItemId | None


@dataclass(frozen=True, slots=True)
class _OfferedStep:
    definition: StepDefinition
    asked: tuple[PlannedInput, ...]
    """What it asks a person for where no other step fills anything."""
    draft: DraftWorkflow | None
    """A Workflow of it alone: the plan its Runs' values are read by, never those values."""


@final
class WorkflowSaving:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    async def save_offer(self, thread_id: ThreadId) -> SaveOffer:
        """The entries of the Run's path the save accepts as steps, each with the inputs a person
        would give. One whose step the project may not name, or that does not open, is left out."""
        thread = await self._thread(thread_id)
        path = await self._context.log.read_path(thread)
        accepted = accepted_entries(path)
        steps: dict[str | None, _OfferedStep | None] = {}
        listed: list[tuple[PickedEntry, _OfferedStep]] = []
        for entry in accepted:
            if entry.step not in steps:
                steps[entry.step] = await _opened(self._offered_step(thread.project_id, entry))
            if (step := steps[entry.step]) is None:
                continue
            read = await _opened(self._as_read(thread, path, entry, step.definition))
            if read is not None:
                listed.append((read, step))
        screening = self._context.screening
        wires = input_wires([entry for entry, _ in listed], [step.definition for _, step in listed])
        return SaveOffer(
            saved_at=path[-1].number,
            candidates=tuple(
                save_candidate(
                    entry,
                    tuple(
                        OpenInput(
                            planned,
                            listed[wired[name][0]][0].pick.entry_number
                            if (name := planned.declaration.name) in wired
                            else None,
                        )
                        for planned in step.asked
                    ),
                    given_values(entry, path, step.definition, _ALONE, step.draft, screening),
                )
                for (entry, step), wired in zip(listed, wires, strict=True)
            ),
        )

    async def save_as_workflow(  # noqa: PLR0913 - one saving, by keyword
        self,
        thread_id: ThreadId,
        *,
        saved_at: int,
        picks: Sequence[WorkflowPick],
        name: str,
        description: str,
        actor: UserId,
    ) -> SavedWorkflow:
        """Propose the Workflow the picks make, saved at entry `saved_at` of the Thread."""
        thread = await self._thread(thread_id)
        path = await self._context.log.read_path(thread, after=0, limit=saved_at)
        picked = read_picks(path, picks, saved_at=saved_at)
        pinned = {
            position: await self._pinned_definition(thread.project_id, entry.step)
            for position, entry in enumerate(picked)
            if entry.step is not None
        }
        picked = tuple(
            [
                await self._as_read(thread, path, entry, pinned[position])
                if position in pinned
                else entry
                for position, entry in enumerate(picked)
            ]
        )
        keys = workflow_keys(
            picked,
            {
                entry.pick.entry_number: (
                    pinned[position].name
                    if position in pinned
                    else f"reply {entry.pick.entry_number}"
                )
                for position, entry in enumerate(picked)
            },
        )
        resolved = [
            await self._resolved(
                thread.project_id, name, keys[position], entry, pinned.get(position)
            )
            for position, entry in enumerate(picked)
        ]
        workflow = saved_workflow(
            name=name,
            description=description,
            picked=picked,
            keys=keys,
            steps=[step.reference for step in resolved],
            definitions=[step.definition for step in resolved],
            derived_from=str(ThreadEntryRef(thread_id=thread_id, entry_number=saved_at)),
        )
        edits = [edit for step in resolved for edit in step.edits]
        created = {
            VersionRef.parse(step.reference): edit.content
            for step in resolved
            for edit in step.edits
            if isinstance(edit, CreateItem) and isinstance(edit.content, StepContent)
        }
        draft = await self._draft(thread.project_id, workflow, created)
        definitions = dict(zip(keys, (step.definition for step in resolved), strict=True))
        kept: dict[str, JsonValue] = {}
        screening = self._context.screening
        for entry, key in zip(picked, keys, strict=True):
            if entry.pick.keep:
                given = given_values(entry, path, definitions[key], key, draft, screening)
                kept.update(kept_defaults(entry, key, given))
        if draft is not None:
            workflow = with_open_inputs(workflow, draft, definitions, kept)
        view = await self._context.content.project_change_sets.propose_change_set(
            project_id=thread.project_id,
            title=f"Save as Workflow: {workflow.name}",
            edits=[*edits, CreateItem(workflow)],
            actor=actor,
            admit_pins=NO_LIBRARY_PINS,
            origin=ChangeSetOrigin(
                thread_entries=tuple(
                    ThreadEntryRef(thread_id=thread_id, entry_number=entry.pick.entry_number)
                    for entry in picked
                )
            ),
        )
        return SavedWorkflow(
            change_set=view,
            steps=tuple(
                SavedStep(
                    key=keys[position],
                    entry_number=entry.pick.entry_number,
                    step=resolved[position].reference,
                    created_prompt=resolved[position].created_prompt,
                    created_step=resolved[position].created_step,
                )
                for position, entry in enumerate(picked)
            ),
        )

    async def _thread(self, thread_id: ThreadId) -> ThreadRecord:
        thread = await self._context.storage.threads.find(thread_id)
        if thread is None:
            raise thread_not_found(thread_id)
        return thread

    async def _draft(
        self,
        project_id: ProjectId,
        workflow: WorkflowContent,
        created: Mapping[VersionRef, StepContent] = MappingProxyType({}),
    ) -> DraftWorkflow | None:
        """What module B reads of the unsaved Workflow on the project's current content and the
        steps the save creates."""
        content = self._context.content
        return await content.process_contracts.draft_workflow(
            await content.project_content.latest_version(project_id),
            ItemId.generate(),
            workflow.model_dump(mode="json"),
            beside=created,
        )

    async def _offered_step(self, project_id: ProjectId, entry: PickedEntry) -> _OfferedStep:
        """The entry's step, with what a Workflow of it alone asks a person for: every input an
        earlier step could fill is open there."""
        if entry.step is None:
            # Its tools change no wire, and an imported reply may name more than a step can.
            bare = replace(entry, dmw_tools=(), item_tools=())
            reply = reply_step("Reply", "reply", bare, _UNWRITTEN_PROMPT)
            return _OfferedStep(reply.definition, (), None)
        definition = await self._pinned_definition(project_id, entry.step)
        alone = saved_workflow(
            name="Alone",
            description="",
            picked=[entry],
            keys=[_ALONE],
            steps=[entry.step],
            definitions=[definition],
            derived_from=None,
        )
        draft = await self._draft(project_id, alone)
        return _OfferedStep(
            definition,
            tuple(
                planned
                for plan in (() if draft is None else draft.plans)
                for planned in plan.inputs
                if is_asked(definition, planned)
            ),
            draft,
        )

    async def _as_read(
        self,
        thread: ThreadRecord,
        path: Sequence[ThreadEntry],
        entry: PickedEntry,
        definition: StepDefinition,
    ) -> PickedEntry:
        """A tool step with the part each of its inputs was read from. A step output names its
        own; any other is what the runner read on the path before the request, by the Workflow
        followed there and the key the step had in it."""
        if entry.parts is None or entry.parts.keys() == entry.input_entries.keys():
            return entry
        before = path[: entry.pick.entry_number - 1]
        outline = await self._context.outlines.path_outline(before)
        named = parts_read(
            entry.input_entries,
            definition,
            step_key=entry.step_key,
            view=fold_path(before, outline, first_own_number=thread.first_own_number),
            outline=outline,
        )
        return replace(entry, parts={**named, **entry.parts})

    async def _pinned_definition(self, project_id: ProjectId, step: str) -> StepDefinition:
        """The step version the entry ran, asked of the project before it is opened."""
        reference, content = VersionRef.parse(step), self._context.content
        await content.collection_versions.require_in_project(project_id, reference)
        return (await content.process_items.open_step(reference)).definition

    async def _resolved(
        self,
        project_id: ProjectId,
        workflow_name: str,
        key: str,
        entry: PickedEntry,
        pinned: StepDefinition | None,
    ) -> _ResolvedStep:
        """The pinned step, or for a reply turn a new prompt and step, pinned by the
        versions they will have."""
        if entry.kind is not PickedKind.REPLY_TURN and pinned is not None and entry.step:
            return _ResolvedStep(
                reference=entry.step,
                definition=pinned,
                edits=(),
                created_prompt=None,
                created_step=None,
            )
        process_items = self._context.content.process_items
        prompt_id = ItemId.generate()
        prompt = reply_prompt(workflow_name, key, entry)
        prompt_reference = await process_items.reference_for(project_id, prompt_id, prompt)
        step_id = ItemId.generate()
        step = reply_step(workflow_name, key, entry, str(prompt_reference))
        step_reference = await process_items.reference_for(project_id, step_id, step)
        return _ResolvedStep(
            reference=str(step_reference),
            definition=step.definition,
            edits=(CreateItem(prompt, item_id=prompt_id), CreateItem(step, item_id=step_id)),
            created_prompt=prompt_id,
            created_step=step_id,
        )


async def _opened[Found](answer: Awaitable[Found]) -> Found | None:
    """`None` where a version the log names is not the project's to name, or does not open."""
    try:
        return await answer
    except DmwError as error:
        if error.code not in _UNOPENED:
            raise
        return None
