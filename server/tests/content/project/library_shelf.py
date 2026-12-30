"""A library whose guide has an older, a pinned and a later version and a draft, and a project that
pins it and holds a guide and a document of its own. Fictional content only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import PromptContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.content.project.test_project_reads import _holding
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.public.project import ChangeSetView


def guide(text: str) -> PromptContent:
    return PromptContent(kind="prompt", name="Fictional guide", text=text)


@dataclass(frozen=True, slots=True, kw_only=True)
class Shelf:
    """A project that pins one version of a library, and the versions of the library's guide."""

    content: ContentModule
    project: ProjectId
    run: CollectionVersionRef
    """The project's `main`: what its Runs are bound to."""
    bindings: ItemId
    own: VersionRef
    own_older: VersionRef
    library: ProjectId
    newest: CollectionVersionRef
    """The library's version after the pinned one."""
    older: VersionRef
    pinned: VersionRef
    later: VersionRef
    draft: VersionRef
    added_later: VersionRef
    """Another item, which only the library's newest version holds."""
    foreign: VersionRef
    document: VersionRef
    """A document of the project's own corpus."""

    def outside(self) -> tuple[VersionRef, ...]:
        """What the project does not hold, the last two of no collection at all."""
        never = VersionRef(self.pinned.item_id, GitObjectId("e" * 40))
        nowhere = VersionRef(ItemId.generate(), GitObjectId("e" * 40))
        return self.later, self.draft, self.added_later, self.foreign, never, nowhere


def _guide_of(view: ChangeSetView, name: str = "Fictional guide") -> VersionRef:
    return VersionRef.parse(new_reference(view, ProjectItemKind.PROMPT, name))


async def drafted_change(
    content: ContentModule, project: ProjectId, edits: list[ItemEdit]
) -> ChangeSetView:
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional draft",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def library_shelf(content: ContentModule) -> Shelf:
    library = ProjectId.generate()
    holding = await _holding(content)
    project = holding.project
    first = await merged(
        content,
        library,
        [CreateItem(bindings_artifact(ModuleKind.LIBRARY)), CreateItem(guide("Older words"))],
    )
    older = _guide_of(first)
    second = await merged(content, library, [ReplaceItem(older.item_id, guide("Pinned words"))])
    pinned_version = await content.project_content.latest_version(library)
    another = PromptContent(kind="prompt", name="Another guide", text="Another guide's words")
    third = await merged(
        content,
        library,
        [ReplaceItem(older.item_id, guide("Later words")), CreateItem(another)],
    )
    drafted = await drafted_change(
        content, library, [ReplaceItem(older.item_id, guide("Draft words"))]
    )
    pins = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(pinned_version)})
    started = await merged(
        content, project, [CreateItem(pins), CreateItem(guide("Own older words"))]
    )
    own_older = _guide_of(started)
    revised = await merged(content, project, [ReplaceItem(own_older.item_id, guide("Own words"))])
    elsewhere = await merged(content, ProjectId.generate(), [CreateItem(guide("Foreign words"))])
    return Shelf(
        content=content,
        project=project,
        run=await content.project_content.latest_version(project),
        bindings=VersionRef.parse(
            new_reference(started, ProjectItemKind.ARTIFACT, pins.name)
        ).item_id,
        own=_guide_of(revised),
        own_older=own_older,
        library=library,
        newest=await content.project_content.latest_version(library),
        older=older,
        pinned=_guide_of(second),
        later=_guide_of(third),
        draft=_guide_of(drafted),
        added_later=_guide_of(third, another.name),
        foreign=_guide_of(elsewhere),
        document=VersionRef.parse(holding.document),
    )
