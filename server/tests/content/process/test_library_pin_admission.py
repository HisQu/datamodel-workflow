"""A project's definitions pin only what it may name (security review M-3, JD-2; C1-01): its
own items, or a version a library version it pins holds, merged there by the library's
curators. A library's draft is not the project's, so a Workflow that pins one is refused when
it is proposed, and a pin the bindings no longer admit is refused when it is merged. Fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from tests.content.fictional_definitions import new_reference, note_step
from tests.content.process.library_derivation_support import (
    AUTHOR,
    CHECK_STEP,
    merged,
    pinning,
    proposed,
    sequence,
)
from tests.content.process.test_project_libraries import bindings_artifact

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import VersionRef

DRAFT_STEP: Final = CHECK_STEP.model_copy(
    update={"definition": CHECK_STEP.definition.model_copy(update={"name": "Check the draft"})}
)
"""A step the library proposes and never merges."""


@pytest.mark.asyncio
async def test_a_workflow_pinning_a_library_draft_is_refused_when_proposed(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01 item 4; M-3, JD-2: the project pins the library at a reviewed commit; a
    step proposed in the library after it, and never merged, is not the project's, so a
    project Workflow that runs it is refused and nothing the project reads names it."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    await merged(content_module, library, [CreateItem(CHECK_STEP)])
    reviewed = await content_module.project_content.latest_version(library)
    draft_view = await proposed(content_module, library, [CreateItem(DRAFT_STEP)])
    draft = new_reference(draft_view, ProjectItemKind.STEP, DRAFT_STEP.name)
    project = await pinning(content_module, library, reviewed)

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [CreateItem(sequence("Run the draft", {"key": "check", "step": draft}))],
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    problems = refused.value.details["problems"]
    assert isinstance(problems, list)
    assert [problem["path"] for problem in problems if isinstance(problem, dict)] == [
        "edits.0.content.steps.0.step"
    ]
    latest = await content_module.project_content.latest_version(project)
    assert not await content_module.process_discovery.usages(latest, draft)


@pytest.mark.asyncio
async def test_a_default_that_could_name_a_library_draft_is_refused_whatever_its_input_takes(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01 item 4 (Sol r2 S3, S4): a declared default names a version by the data
    types it is read with, and those can change after the step is written, so a default text
    that is the exact version of a library's draft is refused even where its input takes text
    today; otherwise a later type change would make it a pin of the draft."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    await merged(content_module, library, [CreateItem(CHECK_STEP)])
    reviewed = await content_module.project_content.latest_version(library)
    draft_view = await proposed(content_module, library, [CreateItem(DRAFT_STEP)])
    draft = new_reference(draft_view, ProjectItemKind.STEP, DRAFT_STEP.name)
    project = await pinning(content_module, library, reviewed)

    with pytest.raises(DmwError) as refused:
        await proposed(content_module, project, [CreateItem(note_step("Note it", "text", draft))])

    assert refused.value.code is ErrorCode.DEFINITION_INVALID


@pytest.mark.asyncio
async def test_a_default_naming_a_version_no_collection_holds_yet_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01 item 4 (Sol r4 S7): a run reads an item default where it is found, and a
    library could later propose an item with exactly that version as a draft, so a default
    naming a version no collection holds yet, other than an item the write creates, is
    refused."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    project = await pinning(
        content_module, library, await content_module.project_content.latest_version(library)
    )
    unheld = f"{ItemId.generate()}@{'a' * 40}"

    with pytest.raises(DmwError) as refused:
        await proposed(content_module, project, [CreateItem(note_step("Read it", "item", unheld))])

    assert refused.value.code is ErrorCode.DEFINITION_INVALID


@pytest.mark.asyncio
async def test_a_pin_the_bindings_no_longer_admit_is_refused_when_merged(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01 item 4: a Workflow pinning the library's reviewed step is admitted when
    proposed; before it merges, the project's `main` pins the library at an earlier commit,
    which does not hold that step yet. The merge judges the pin with the bindings it leaves
    and refuses it."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    earlier = await content_module.project_content.latest_version(library)
    view = await merged(content_module, library, [CreateItem(CHECK_STEP)])
    step = new_reference(view, ProjectItemKind.STEP, CHECK_STEP.name)
    project = await pinning(
        content_module, library, await content_module.project_content.latest_version(library)
    )
    running = await proposed(
        content_module,
        project,
        [CreateItem(sequence("Run the check", {"key": "check", "step": step}))],
    )
    bindings = await _bindings_of(content_module, project)
    await merged(
        content_module,
        project,
        [
            ReplaceItem(
                bindings.item_id,
                bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(earlier)}),
                based_on=bindings.version,
            )
        ],
    )

    with pytest.raises(DmwError) as refused:
        await content_module.change_sets.merge_change_set(
            running.record.change_set_id,
            reviewed_head=running.diff.head,
            actor=AUTHOR,
            reason="Fictional.",
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID


async def _bindings_of(content: ContentModule, project: ProjectId) -> VersionRef:
    found = await content.project_libraries.bindings(
        await content.project_content.latest_version(project)
    )
    assert found is not None
    return found.reference
