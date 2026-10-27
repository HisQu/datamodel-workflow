"""Version labels from the merge history (ADR-0033, built provisionally): everything starts at
1.0.0, DMW proposes each bump, the person merging confirms or changes it, and the labels are
derived again from Git and the merge decisions alone. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    ItemLocation,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.reviews import ReleaseNote
from dmw.content.public.versions import ChangeReason, SemanticVersion, VersionBump
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import (
    ANNOTATION_PROMPT,
    LABELS,
    propose_annotation_workflow,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

CURATOR: Final = UserId.generate()


async def _merge(
    content: ContentModule, view: ChangeSetView, release: ReleaseNote | None = None
) -> None:
    await content.reviews.merge(
        view.record.change_set_id,
        reviewed_head=view.diff.head,
        covered_items=frozenset(
            ItemLocation(kind=item.kind, item_id=item.item_id) for item in view.diff.items
        ),
        acknowledgement=None,
        reason="Fine.",
        actor=CURATOR,
        release=release,
    )


def _prompt(view: ChangeSetView) -> ItemId:
    (prompt,) = (
        item.item_id
        for item in view.diff.items
        if item.kind is ProjectItemKind.PROMPT and item.name == ANNOTATION_PROMPT.name
    )
    return prompt


async def _reword(content: ContentModule, project: ProjectId, prompt: ItemId) -> ChangeSetView:
    reworded = ANNOTATION_PROMPT.model_copy(
        update={"text": ANNOTATION_PROMPT.text.replace("You annotate", "Annotate")}
    )
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Shorter instructions",
        edits=[ReplaceItem(item_id=prompt, content=reworded)],
        actor=CURATOR,
        admit_pins=admit_any_pins,
    )


@pytest.mark.asyncio
async def test_labels_start_at_one_and_follow_confirmed_bumps(
    content_module: ContentModule,
) -> None:
    project = ProjectId.generate()
    first = await propose_annotation_workflow(content_module, project_id=project, actor=CURATOR)
    await _merge(content_module, first)
    prompt = _prompt(first)
    versions = content_module.version_labels
    collection = (await content_module.project_content.project_content(project)).collection_id

    started = await versions.index(collection)
    assert started.current(prompt) is not None
    assert str(started.current(prompt).version) == "1.0.0"  # type: ignore[union-attr]
    assert {str(label.version) for labels in started.items.values() for label in labels} == {
        "1.0.0"
    }

    rewording = await _reword(content_module, project, prompt)
    plan = await versions.plan(rewording.record.change_set_id)
    (planned,) = plan.items
    assert (planned.item_id, str(planned.current), str(planned.proposed)) == (
        prompt,
        "1.0.0",
        "1.1.0",
    )
    assert planned.proposal is not None
    assert planned.proposal.may_change_method
    assert plan.whole.proposal is not None
    assert plan.whole.proposal.bump is VersionBump.MINOR

    with pytest.raises(DmwError) as refused:
        await _merge(
            content_module,
            rewording,
            ReleaseNote(
                note="", version_bump=None, item_bumps={ItemId.generate(): VersionBump.MAJOR}
            ),
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE

    await _merge(
        content_module,
        rewording,
        ReleaseNote(
            note="Shorter wording, same method",
            version_bump=VersionBump.PATCH,
            item_bumps={prompt: VersionBump.PATCH},
        ),
    )
    whole_before = started.current(None)
    index = await versions.index(collection)
    label = index.current(prompt)
    assert label is not None
    assert (str(label.version), label.change_line, label.confirmed) == (
        "1.0.1",
        "Shorter wording, same method",
        True,
    )
    assert ChangeReason.PROMPT_TEXT_CHANGED in label.reasons
    assert whole_before is not None
    assert index.current(None).version == whole_before.version.after(VersionBump.PATCH)  # type: ignore[union-attr]
    assert label.blob is not None
    resolved = await versions.label_of(VersionRef(item_id=prompt, version=label.blob))
    assert resolved == label

    # Derived data: forgotten and rebuilt from Git and the merge decisions, it is the same.
    content_module_context = versions._context  # noqa: SLF001 - the derived cache itself
    content_module_context.version_labels.forget(collection)
    rebuilt = await versions.index(collection)
    assert rebuilt.current(prompt) == label
    assert rebuilt.whole == index.whole


@pytest.mark.asyncio
async def test_content_versions_list_only_changes_the_workflow_reads(
    content_module: ContentModule,
) -> None:
    project = ProjectId.generate()
    first = await propose_annotation_workflow(content_module, project_id=project, actor=CURATOR)
    await _merge(content_module, first)
    prompt = _prompt(first)
    (workflow,) = (item.new for item in first.diff.items if item.kind is ProjectItemKind.WORKFLOW)
    assert workflow is not None

    unrelated = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="A question nobody's Workflow reads",
        edits=[
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which fictional places are named?",
                    sparql=None,
                    example_answer=None,
                    expected_result=None,
                    tags=(),
                )
            )
        ],
        actor=CURATOR,
        admit_pins=admit_any_pins,
    )
    await _merge(content_module, unrelated)
    await _merge(content_module, await _reword(content_module, project, prompt))
    (label_list,) = (
        item.item_id for item in first.diff.items if item.kind is ProjectItemKind.LABEL_LIST
    )
    fewer_labels = LABELS.model_copy(update={"labels": LABELS.labels[:1]})
    floating = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Persons only",
        edits=[ReplaceItem(item_id=label_list, content=fewer_labels)],
        actor=CURATOR,
        admit_pins=admit_any_pins,
    )
    await _merge(content_module, floating)

    latest = await content_module.project_content.latest_version(project)
    listed = await content_module.version_labels.content_versions(latest, workflow, limit=50)
    lines = [label.change_line for label in listed]
    assert "Shorter instructions" in lines
    assert "Persons only" in lines, "the annotation step reads the label list by floating ID"
    assert "A question nobody's Workflow reads" not in lines
    assert str(listed[-1].version) == "1.0.0"
    assert listed[0].version > SemanticVersion(1, 0, 0)
