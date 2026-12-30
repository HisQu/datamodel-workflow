"""Save as Workflow: read a Thread's path, build the definitions, and propose them as one
change set for review (reviews.md R-8). Module B validates and stores; this module only
knows what the Thread ran."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.public.project import CreateItem
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.saved_picks import PickedKind, read_picks, save_candidates
from dmw.threads.services.thread_log.guards import thread_not_found
from dmw.threads.workflow_saving.planning import (
    reply_prompt,
    reply_step,
    saved_workflow,
    workflow_keys,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import StepDefinition
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.domain.saved_picks import PickedEntry, SaveCandidate, WorkflowPick
    from dmw.threads.services.dependencies import ServiceContext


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


@final
class WorkflowSaving:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    async def save_offer(self, thread_id: ThreadId) -> SaveOffer:
        """The entries of the Run's path the save accepts as steps."""
        path = (await self._context.runner.load(thread_id)).path
        return SaveOffer(saved_at=path[-1].number, candidates=save_candidates(path))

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
        thread = await self._context.storage.threads.find(thread_id)
        if thread is None:
            raise thread_not_found(thread_id)
        path = await self._context.log.read_path(thread, after=0, limit=saved_at)
        picked = read_picks(path, picks, saved_at=saved_at)
        pinned = {
            position: await self._pinned_definition(thread.project_id, entry.step)
            for position, entry in enumerate(picked)
            if entry.step is not None
        }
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
