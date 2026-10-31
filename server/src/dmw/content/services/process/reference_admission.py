"""Which exact versions a project's references may name (security review M-3, JD-2): anything
of its own collections, or what a library version it pins holds, directly or through a
library. Of a library, that is an item version in the pinned commit's tree or the first-parent
history before it, merged there by the library's curators (P-5's `is_reviewed`), or a commit on
that history. The library's drafts and its versions after the pin are not the project's.

`ProjectLibraryService.may_reference` asks it about what the project's `main` pins; a write of
the project's definitions asks it about every pin the write leaves (`unadmitted_pins`), against
the libraries the write leaves pinned (`change_sets/pin_admission.py`, C1-01).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.definition_context import UNRESOLVED_REFERENCE, DefinitionProblem
from dmw.content.process.definition_references import possible_pins
from dmw.content.project.project_repository import read_item_version
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_repository import (
    MAXIMUM_REVIEWED_HISTORY,
    is_reviewed,
)
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Sequence

    from pydantic import BaseModel

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.kernel.ids import CollectionId, ProjectId


async def may_reference_in(
    context: ContentContext,
    project_id: ProjectId,
    reference: VersionRef | SegmentRef | CollectionVersionRef,
    libraries: Callable[[], Awaitable[Sequence[LibraryVersion]]],
) -> bool:
    """Whether the project's references may name this exact version, with `libraries` the
    library versions it pins, read only for another project's reference."""
    record = await _collection_of(context, reference)
    return record is not None and await _record_admits(
        context, project_id, reference, record, libraries
    )


async def unadmitted_pins(
    context: ContentContext,
    project_id: ProjectId,
    definitions: Iterable[tuple[str, BaseModel]],
    *,
    libraries: Sequence[LibraryVersion],
) -> list[DefinitionProblem]:
    """Each pin of `definitions` (each under the path its problems name) the project may not
    name: every version they could make a run read, whatever data types they are read with
    (`possible_pins`), since a type can change after they are written. Only a version in
    project content is judged, the one place a run reads a pin from through the libraries;
    a version in a corpus, or in no collection yet (an item the write itself creates), is
    left to the checks that own it. To the project a version it may not name is not there,
    so the problem says no more than that."""

    async def pinned() -> Sequence[LibraryVersion]:
        return libraries

    admitted: dict[str, bool] = {}
    problems: list[DefinitionProblem] = []
    for at, content in definitions:
        for path, text in possible_pins(content):
            if text not in admitted:
                reference = VersionRef.parse(text)
                record = await _collection_of(context, reference)
                admitted[text] = (
                    record is None
                    or record.kind is not CollectionKind.PROJECT_CONTENT
                    or await _record_admits(context, project_id, reference, record, pinned)
                )
            if not admitted[text]:
                problems.append(DefinitionProblem(f"{at}.{path}", UNRESOLVED_REFERENCE))
    return problems


async def _record_admits(
    context: ContentContext,
    project_id: ProjectId,
    reference: VersionRef | SegmentRef | CollectionVersionRef,
    record: CollectionRecord,
    libraries: Callable[[], Awaitable[Sequence[LibraryVersion]]],
) -> bool:
    if record.project_id == project_id:
        return True
    if record.kind is not CollectionKind.PROJECT_CONTENT or isinstance(reference, SegmentRef):
        return False
    pinned = next(
        (
            library.version
            for library in await libraries()
            if library.version.collection_id == record.collection_id
        ),
        None,
    )
    return pinned is not None and await in_worker_thread(
        lambda: _pinned_version_holds(context, pinned, reference)
    )


async def _collection_of(
    context: ContentContext, reference: VersionRef | SegmentRef | CollectionVersionRef
) -> CollectionRecord | None:
    await context.records.ensure_ready()
    match reference:
        case CollectionVersionRef():
            collection_id: CollectionId | None = reference.collection_id
        case SegmentRef():
            collection_id = await context.records.item_locations.collection_of(
                reference.document.item_id
            )
        case VersionRef():
            collection_id = await context.records.item_locations.collection_of(reference.item_id)
    if collection_id is None:
        return None
    return await context.records.collections.find(collection_id)


def _pinned_version_holds(
    context: ContentContext,
    pinned: CollectionVersionRef,
    reference: VersionRef | CollectionVersionRef,
) -> bool:
    """Whether the pinned library version holds the reference: a commit on its first-parent
    history, or an item version in its tree or that history (P-5's `is_reviewed`)."""
    store = context.open_store(pinned.collection_id)
    if isinstance(reference, CollectionVersionRef):
        history = store.first_parent_history(pinned.commit, MAXIMUM_REVIEWED_HISTORY)
        return any(commit.commit == reference.commit for commit in history)
    item = read_item_version(store, reference, context.item_files)
    return item is not None and is_reviewed(store, pinned.commit, item.kind, reference)
