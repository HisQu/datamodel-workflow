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
from dmw.content.process.definition_references import ReferencePurpose, possible_pins
from dmw.content.project.project_repository import read_item_version
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_repository import (
    MAXIMUM_REVIEWED_HISTORY,
    is_reviewed,
)
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Sequence

    from pydantic import BaseModel

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId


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
    created: frozenset[ItemId] = frozenset(),
) -> list[DefinitionProblem]:
    """Each pin of `definitions` (each under the path its problems name) the project may not
    name, read whatever data types read them (`possible_pins`), since a type can change after
    they are written. A version in project content, where a run reads pins through the
    libraries, is judged by the rule; one in a corpus by the checks that own it. A version no
    collection holds yet may be named only where no run reads it, as lineage, since a library
    could later propose exactly that version as a draft; an item the write itself creates
    (`created`) is the project's. To the project a version it may not name is not there, so the
    problem says no more than that."""

    async def pinned() -> Sequence[LibraryVersion]:
        return libraries

    admitted: dict[tuple[str, bool], bool] = {}
    problems: list[DefinitionProblem] = []
    for at, content in definitions:
        read = {path for path, _ in possible_pins(content, purpose=ReferencePurpose.RUN)}
        for path, text in possible_pins(content, purpose=ReferencePurpose.EVERY):
            key = (text, path in read)
            if key not in admitted:
                reference = VersionRef.parse(text)
                admitted[key] = await _admits(
                    context,
                    project_id,
                    reference,
                    pinned,
                    unheld=not key[1] or reference.item_id in created,
                )
            if not admitted[key]:
                problems.append(DefinitionProblem(f"{at}.{path}", UNRESOLVED_REFERENCE))
    return problems


async def _admits(
    context: ContentContext,
    project_id: ProjectId,
    reference: VersionRef,
    libraries: Callable[[], Awaitable[Sequence[LibraryVersion]]],
    *,
    unheld: bool,
) -> bool:
    """Whether the project may name `reference`; `unheld` answers for a version no collection
    holds yet."""
    record = await _collection_of(context, reference)
    if record is None:
        return unheld
    return record.kind is not CollectionKind.PROJECT_CONTENT or await _record_admits(
        context, project_id, reference, record, libraries
    )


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
        history = FirstParentHistory(store, pinned.commit, MAXIMUM_REVIEWED_HISTORY)
        return history.contains(reference.commit)
    item = read_item_version(store, reference, context.item_files)
    return item is not None and is_reviewed(store, pinned.commit, item.kind, reference)
