"""An item's usage (authoring-ui AU-5, build plan M2-B5): the versions `main` held, each
with the merged change set that brought it, and the steps, skills and Workflows that read
it, directly or through what they pin. Fictional definitions only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import ArtifactContent, SkillContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.content.public.services import ItemReadKind
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import (
    LABELS,
    new_reference,
    propose_annotation_workflow,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

AUTHOR: Final = UserId.generate()
GLOSSARY: Final = ArtifactContent.model_validate(
    {
        "kind": "artifact",
        "name": "Fictional glossary",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [],
        "content": "# Glossary\n\nSonstwo: an invented town.\n",
    }
)


def _skill(glossary_item: str) -> SkillContent:
    return SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "fictional-places",
            "description": "Tell invented places apart.",
            "files": [{"path": "references/glossary.md", "artifact": {"item": glossary_item}}],
            "body": "# Fictional places\n\nRead the glossary first.\n",
        }
    )


async def _merged(content_module: ContentModule, view: ChangeSetView) -> None:
    await content_module.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )


@pytest.mark.asyncio
async def test_a_label_list_lists_its_versions_and_who_reads_it(
    content_module: ContentModule,
) -> None:
    project_id = ProjectId.generate()
    first = await propose_annotation_workflow(content_module, project_id=project_id, actor=AUTHOR)
    await _merged(content_module, first)
    label_list = VersionRef.parse(new_reference(first, ProjectItemKind.LABEL_LIST, LABELS.name))
    renamed = LABELS.model_copy(update={"description": "Persons and places, renamed."})
    second = await content_module.project_change_sets.propose_change_set(
        project_id=project_id,
        title="Describe the labels better",
        edits=[ReplaceItem(item_id=label_list.item_id, content=renamed, based_on=None)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await _merged(content_module, second)
    latest = await content_module.project_content.latest_version(project_id)

    usage = await content_module.item_usage.item_usage(latest, label_list.item_id)

    assert usage.kind is ProjectItemKind.LABEL_LIST
    assert [origin.reference for origin in usage.versions] == [usage.reference, label_list]
    assert [
        origin.change_set.change_set_id if origin.change_set else None for origin in usage.versions
    ] == [second.record.change_set_id, first.record.change_set_id]
    readers = {reader.name: reader for reader in usage.readers}
    assert set(readers) == {"Annotate entities", "Annotate and model"}
    step = readers["Annotate entities"]
    assert (step.kind, step.read.kind, step.read.selected_version) == (
        ProjectItemKind.STEP,
        ItemReadKind.SELECTOR,
        None,
    ), "the step's label_list selector floats"
    workflow = readers["Annotate and model"]
    assert (workflow.read.kind, workflow.read.via) == (ItemReadKind.STEP, step.reference)


@pytest.mark.asyncio
async def test_an_artifact_is_read_by_the_skill_that_bundles_it(
    content_module: ContentModule,
) -> None:
    project_id = ProjectId.generate()
    glossary_item = ItemId.generate()
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project_id,
        title="Add the glossary and its skill",
        edits=[
            CreateItem(GLOSSARY, item_id=glossary_item),
            CreateItem(_skill(str(glossary_item))),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await _merged(content_module, view)
    latest = await content_module.project_content.latest_version(project_id)

    usage = await content_module.item_usage.item_usage(latest, glossary_item)

    (reader,) = usage.readers
    assert (reader.kind, reader.name, reader.read.kind) == (
        ProjectItemKind.SKILL,
        "fictional-places",
        ItemReadKind.BUNDLED,
    )
    (version,) = usage.versions
    assert version.change_set is not None
    assert version.change_set.change_set_id == view.record.change_set_id
