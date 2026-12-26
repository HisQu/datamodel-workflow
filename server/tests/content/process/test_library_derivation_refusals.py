"""What a derivation refuses before any write (PK-12): a version the chosen Workflow doesn't
run, a stale pin of the project's own Workflow, the same derivation saved twice, and more
edits than one commit may make. Nothing is proposed or committed for any of them. Fictional
content only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import (
    CreateItem,
    DeriveItem,
    ProjectItemKind,
    RemoveItem,
    ReplaceItem,
    SaveIntent,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import (
    changed_step,
    library_with_root,
    merged,
    newer_library_step,
    pinning_project,
    proposed,
    sequence,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.config import DmwSettings


@pytest.fixture
def settings(tmp_path: Path, request: pytest.FixtureRequest) -> DmwSettings:
    """The content settings, with `content.maximum_edits_per_commit` set where a test asks."""
    repositories = (tmp_path / "repositories").as_posix()
    search_indexes = (tmp_path / "search-indexes").as_posix()
    limit = getattr(request, "param", None)
    return settings_with_local_configuration(
        tmp_path,
        f'[content]\nrepositories_root_directory = "{repositories}"\n'
        f'search_index_directory = "{search_indexes}"\n'
        "synchronise_writes_to_disk = false\n"
        + ("" if limit is None else f"maximum_edits_per_commit = {limit}\n"),
    )


@pytest.mark.asyncio
async def test_a_version_the_workflow_does_not_run_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: brief acceptance "a stale source": naming the library's newer version of a step,
    which the chosen root doesn't run, is refused before anything is written."""
    library, version = await library_with_root(content_module)
    moved = await newer_library_step(content_module, library)
    version = await content_module.project_content.latest_version(library.project)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=moved,
                    content=await changed_step(content_module, library.step),
                    within=library.root,
                )
            ],
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["source"] == str(moved)


@pytest.mark.asyncio
async def test_a_project_workflow_pinned_at_an_older_version_is_a_conflict(
    content_module: ContentModule,
) -> None:
    """Spec: D-8's `based_on`: a derivation within an older version of the project's own
    Workflow would overwrite what changed since, so it fails as a stale read."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    first = sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await merged(content_module, project, [CreateItem(first)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))
    await merged(
        content_module,
        project,
        [
            ReplaceItem(
                own.item_id,
                first.model_copy(update={"description": "Runs the fictional annotation."}),
                based_on=own.version,
            )
        ],
    )

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.step,
                    content=await changed_step(content_module, library.step),
                    within=own,
                )
            ],
        )

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT


@pytest.mark.asyncio
async def test_a_derivation_goes_on_only_from_the_version_of_its_copy_it_names(
    content_module: ContentModule,
) -> None:
    """Spec: content.md D-17: `based_on` is the version the editor read, for a derivation's copy
    as for any item: another one there, or none any more, is a conflict, never a new copy.
    So is a held copy saved as `new`. The form says `new` where it saw none: after a lost
    answer, one another person changed may be merged by then. An agent that says `new` of its
    own earlier copy is refused too; what it says by default, `continue`, goes on."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    content = await changed_step(content_module, library.step)
    first = DeriveItem(library.step, content, within=None, item_id=ItemId.generate())
    copy = (await merged(content_module, project, [first])).diff.items[0].new
    assert copy is not None
    renamed = content.definition.model_copy(update={"name": "Annotate places"})
    again = content.model_copy(update={"definition": renamed})
    view = await merged(
        content_module, project, [replace(first, content=again, based_on=copy.version)]
    )
    now = view.diff.items[0].new
    assert now is not None
    assert now.item_id == copy.item_id

    for stale, current in (
        (replace(first, based_on=copy.version), str(now)),
        (replace(first, intent=SaveIntent.NEW), str(now)),
        (replace(first, based_on=now.version), None),
    ):
        if current is None:
            await merged(content_module, project, [RemoveItem(ProjectItemKind.STEP, now.item_id)])
        with pytest.raises(DmwError) as refused:
            await proposed(content_module, project, [stale])
        assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
        assert refused.value.details["current_version"] == current


@pytest.mark.asyncio
async def test_a_copy_id_that_names_another_of_the_projects_items_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: Sol R3-1: a derivation continues only its own copy, the item that records exactly
    its source. Naming another of the project's items as the copy is refused before any write,
    so a derivation never overwrites an unrelated item."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    other = sequence("Other process", {"key": "annotation", "workflow": str(library.flow)})
    view = await merged(content_module, project, [CreateItem(other)])
    unrelated = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Other process"))

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.flow,
                    content=other,
                    within=library.root,
                    item_id=unrelated.item_id,
                )
            ],
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["item_id"] == str(unrelated.item_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("settings", [3], indirect=True)
async def test_a_derivation_larger_than_one_commit_may_be_is_refused_before_any_write(
    content_module: ContentModule,
) -> None:
    """Spec: brief item 1, `content.maximum_edits_per_commit`: the limit counts the edits a
    derivation expands to (here 3 copies and the bindings), and nothing is proposed."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    before = await content_module.project_change_sets.list_change_sets(
        project, state=None, limit=50
    )

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.step,
                    content=await changed_step(content_module, library.step),
                    within=library.root,
                )
            ],
        )

    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    after = await content_module.project_change_sets.list_change_sets(project, state=None, limit=50)
    assert len(after) == len(before)
