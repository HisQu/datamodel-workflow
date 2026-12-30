"""A library whose guide has an older, a pinned and a later version and a draft, and a project that
pins it and holds a guide and a document of its own. Fictional content only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import PromptContent
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.services.corpus.corpora import CorpusService
from dmw.content.services.project.project_content import ProjectContentService
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.content.project.test_project_reads import _holding
from tests.support import admit_any_pins

if TYPE_CHECKING:
    import pytest
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.public.corpus import DocumentVersion
    from dmw.content.public.project import ChangeSetView, ProjectItemVersion

SHELF: Final = "http://example.invalid/shelf#"
RECORDS: Final[JsonValue] = {
    "kind": "derived_records",
    "version": 1,
    "record_kind": "corpus-vectors/1",
    "documents_of": "candidates",
}
"""The records selector of a step whose input `candidates` names the examples it ranks."""
RANK_TOOL: Final = TOOL_FILE.replace(
    '[inputs.units]\n// accepts = ["text_units"]\n// required = true',
    '[inputs.candidates]\n// accepts = ["item_refs", "text_units"]\n// required = false\n//\n'
    '// [inputs.records]\n// accepts = ["text_units"]\n// required = true',
)
"""A tool file that ranks `candidates` by their `records`."""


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


def example(name: str, uses: str, source: str | None = None) -> FewShotExampleContent:
    """An example whose output uses the class `uses` of the shelf's namespace."""
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"{name}: a fictional petition.",
        source=source,
        output_turtle=f"@prefix ex: <{SHELF}> .\nex:one a ex:{uses} .\n",
        notes="",
        tags=(),
    )


async def shelf_examples(shelf: Shelf) -> tuple[list[VersionRef], VersionRef]:
    """The examples the project holds, the library's, whose version its `main` pins from now on,
    then its own; and a draft of the library's."""
    content, kind = shelf.content, ProjectItemKind.FEW_SHOT_EXAMPLE
    theirs = await merged(
        content, shelf.library, [CreateItem(example("Library example", "Lantern"))]
    )
    newest = await content.project_content.latest_version(shelf.library)
    pins = bindings_artifact(ModuleKind.PROJECT, libraries={str(shelf.library): str(newest)})
    own = await merged(
        content,
        shelf.project,
        [ReplaceItem(shelf.bindings, pins), CreateItem(example("Own example", "Petition"))],
    )
    pinned = VersionRef.parse(new_reference(theirs, kind, "Library example"))
    revised: list[ItemEdit] = [ReplaceItem(pinned.item_id, example("Draft example", "Petition"))]
    draft = await drafted_change(content, shelf.library, revised)
    return (
        [pinned, VersionRef.parse(new_reference(own, kind, "Own example"))],
        VersionRef.parse(new_reference(draft, kind, "Draft example")),
    )


def watch_opened(patch: pytest.MonkeyPatch) -> list[VersionRef]:
    """Each version of an item or a document opened from now on."""
    seen: list[VersionRef] = []
    open_item, open_document = ProjectContentService.open_item, CorpusService.open_document

    async def item(service: ProjectContentService, reference: VersionRef) -> ProjectItemVersion:
        seen.append(reference)
        return await open_item(service, reference)

    async def document(service: CorpusService, reference: VersionRef) -> DocumentVersion:
        seen.append(reference)
        return await open_document(service, reference)

    patch.setattr(ProjectContentService, "open_item", item)
    patch.setattr(CorpusService, "open_document", document)
    return seen
