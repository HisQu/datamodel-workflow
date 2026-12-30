"""Save as Workflow (reviews.md R-8, FR-WF-3): a Thread path becomes pinned, valid
definitions in one change set, linked to the entries they came from. The Thread log is
synthetic; the content module is real. Fictional texts only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import (
    HumanStepDefinition,
    StepContent,
    StepStart,
    StepUse,
    TextResponse,
)
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.config import SecretPatternSetting
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import WorkflowPick, WorkflowSaving
from dmw.threads.screening import SecretScreening
from dmw.threads.services.turns.outlines import OutlineReader
from tests.support import admit_any_pins
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemDiff
    from dmw.threads.domain.entries import ThreadEntry

AUTHOR: Final = UserId.generate()
REVIEW_STEP: Final = StepContent(
    kind="step",
    definition=HumanStepDefinition(
        kind="human",
        name="Check the list",
        description="A participant checks the agent's list.",
        instructions="Check the fictional list and comment.",
        inputs={},
        response=TextResponse(kind="text"),
    ),
)
MESSAGE: Final = '@agent List the monks of Sonstwo with their {tags}, as JSON {"name": …}.'


@dataclass
class _ThreadRecord:
    thread_id: ThreadId
    project_id: ProjectId
    first_own_number: int = 1


class _Threads:
    def __init__(self, record: _ThreadRecord) -> None:
        self._record = record

    async def find(self, thread_id: ThreadId) -> _ThreadRecord | None:
        return self._record if thread_id == self._record.thread_id else None


@dataclass
class _Storage:
    threads: _Threads


class _Log:
    def __init__(self, entries: list[ThreadEntry]) -> None:
        self._entries = entries

    async def read_path(
        self, _thread: object, *, after: int = 0, limit: int | None = None
    ) -> list[ThreadEntry]:
        later = [entry for entry in self._entries if entry.number > after]
        return later if limit is None else later[:limit]


@dataclass
class _Context:
    """The part of module C's service context that saving reads."""

    storage: _Storage
    log: _Log
    content: ContentModule
    outlines: OutlineReader
    screening: SecretScreening


def _saving(log: LogBuilder, project: ProjectId, content: ContentModule) -> WorkflowSaving:
    context = _Context(
        storage=_Storage(_Threads(_ThreadRecord(log.thread_id, project))),
        log=_Log(log.entries),
        content=content,
        outlines=OutlineReader(content),
        screening=SecretScreening((SecretPatternSetting(name="key", pattern="fk-[0-9a-f]{8}"),)),
    )
    return WorkflowSaving(cast("object", context))  # type: ignore[arg-type]


async def _pinned_review_step(content: ContentModule, project: ProjectId) -> str:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A review step",
        edits=[CreateItem(REVIEW_STEP)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    (item,) = view.diff.items
    return str(item.new)


@pytest.mark.asyncio
@pytest.mark.parametrize("said", [MESSAGE, "Show {{", "Show {{tag}}"])
async def test_a_thread_path_becomes_pinned_definitions_linked_to_its_entries(
    content_module: ContentModule, said: str
) -> None:
    project = ProjectId.generate()
    review_step = await _pinned_review_step(content_module, project)
    log = LogBuilder()
    log.started(workflow=False)
    message = log.message(said)
    turn = TurnId.generate()
    reply = log.requested(turn, step_key=None, covers=(message,))
    log.finished(turn, reply)
    human = log.human_step("check")
    log.entries[-1] = log.entries[-1].model_copy(
        update={"payload": log.entries[-1].payload.model_copy(update={"step": review_step})}
    )
    saved_at = log.answered(human)

    saved = await _saving(log, project, content_module).save_as_workflow(
        log.thread_id,
        saved_at=saved_at,
        picks=[
            WorkflowPick(entry_number=reply, key=None, start=StepStart.ON_REQUEST),
            WorkflowPick(entry_number=human, key=None, start=StepStart.AUTOMATIC),
        ],
        name="List and check monks",
        description="Saved from a fictional Thread.",
        actor=AUTHOR,
    )

    view = saved.change_set
    assert {item.kind for item in view.diff.items} == {
        ProjectItemKind.PROMPT,
        ProjectItemKind.STEP,
        ProjectItemKind.WORKFLOW,
    }
    assert view.record.origin is not None
    assert [str(entry) for entry in view.record.origin.thread_entries] == [
        f"{log.thread_id}#{reply}",
        f"{log.thread_id}#{human}",
    ]
    workflow_item = next(i for i in view.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    assert workflow_item.new is not None
    workflow = await content_module.process_items.open_workflow(workflow_item.new)
    assert workflow.derived_from == f"{log.thread_id}#{saved_at}"
    uses = [step for step in workflow.steps if isinstance(step, StepUse)]
    assert [step.key for step in uses] == [f"reply_{reply}", "check"]
    assert [step.start for step in uses] == [StepStart.ON_REQUEST, StepStart.AUTOMATIC]
    assert uses[1].step == review_step
    new_step = await content_module.process_items.open_step(VersionRef.parse(uses[0].step))
    prompt = await content_module.process_items.open_prompt(
        VersionRef.parse(new_step.definition.prompt)  # type: ignore[union-attr]
    )
    assert prompt.template().render({}) == said
    assert [step.created_step is not None for step in saved.steps] == [True, False]


async def _save_checked(
    content: ContentModule, project: ProjectId, review_step: str, name: str
) -> ChangeSetView:
    """Save a fictional Thread whose one human step ran `review_step` as a Workflow."""
    log = LogBuilder()
    log.started(workflow=False)
    human = log.human_step("check")
    log.entries[-1] = log.entries[-1].model_copy(
        update={"payload": log.entries[-1].payload.model_copy(update={"step": review_step})}
    )
    saved_at = log.answered(human)
    saved = await _saving(log, project, content).save_as_workflow(
        log.thread_id,
        saved_at=saved_at,
        picks=[WorkflowPick(entry_number=human, key=None, start=StepStart.AUTOMATIC)],
        name=name,
        description="Saved from a fictional Thread.",
        actor=AUTHOR,
    )
    return saved.change_set


def _saved_workflow(view: ChangeSetView) -> ItemDiff:
    (item,) = (item for item in view.diff.items if item.kind is ProjectItemKind.WORKFLOW)
    return item


@pytest.mark.asyncio
async def test_saving_under_a_held_name_changes_that_workflow_and_keeps_the_version_before(
    content_module: ContentModule,
) -> None:
    """Spec: workflow-names WN-6, `propose` end to end. Save as Workflow under an existing name
    gives a change set that changes that Workflow (WN-4: "the change set shows the Workflow as
    changed, not added"); a Run pinned to the version before keeps running it."""
    project = ProjectId.generate()
    review_step = await _pinned_review_step(content_module, project)
    first = await _save_checked(content_module, project, review_step, "Check the monks")
    await content_module.change_sets.merge_change_set(
        first.record.change_set_id, reviewed_head=first.diff.head, actor=AUTHOR, reason="First."
    )
    before = _saved_workflow(first).new
    assert before is not None

    second = _saved_workflow(
        await _save_checked(content_module, project, review_step, "check the MONKS")
    )

    assert second.change is FileChangeKind.MODIFIED
    assert second.item_id == before.item_id
    assert second.old == before
    assert second.new is not None
    saved = await content_module.process_items.open_workflow(second.new)
    assert saved.name == "check the MONKS"
    assert saved.derived_from_workflows == ()
    pinned = await content_module.process_items.open_workflow(before)
    assert pinned.name == "Check the monks"


@pytest.mark.asyncio
async def test_a_step_of_a_sub_workflow_is_saved_under_a_key_a_workflow_can_hold(
    content_module: ContentModule,
) -> None:
    """Spec: reviews.md R-8, Keys: "the step key the turn ran under, else one derived [...], made
    unique". A Run names a sub-workflow's step `outer.check` (processes.md P-13), which no
    Workflow key may be, so its key is derived from it, apart from the step already so named."""
    project = ProjectId.generate()
    review_step = await _pinned_review_step(content_module, project)
    log = LogBuilder()
    log.started(workflow=False)
    asked: list[int] = []
    for step_key in ("outer_check", "outer.check"):
        asked.append(log.human_step(step_key))
        payload = log.entries[-1].payload.model_copy(update={"step": review_step})
        log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})
        log.answered(asked[-1])

    saved = await _saving(log, project, content_module).save_as_workflow(
        log.thread_id,
        saved_at=log.entries[-1].number,
        picks=[WorkflowPick(number, None, StepStart.AUTOMATIC) for number in asked],
        name="Check twice",
        description="Saved from a fictional Thread.",
        actor=AUTHOR,
    )

    assert [step.key for step in saved.steps] == ["outer_check", "outer_check_2"]
