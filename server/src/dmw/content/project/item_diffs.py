"""The diff of a change set, item by item, with a content diff per item kind (D-12).

RDF items get the triple-level diff; competency questions, few-shot examples and process
definitions the names of changed fields. An added item diffs against nothing, a removed
one against nothing on the other side, so every triple of it is listed as added or
removed. An added Workflow or step that derives from a library's version (ADR-0037 D7) is
the project's own version of that item: it diffs against that version and names it.
Synchronous.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.project_items import FieldDiff, ItemDiff, ListedTripleDiff
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.steps import StepContent
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.project.project_repository import derived_versions
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.rdf.terms import n_triples_line
from dmw.content.rdf.triple_diff import diff_graphs
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.definition_context import BlobReader
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.project.rdf_item_files import RdfItemCodec
    from dmw.content.versioning.ports import FileChange, VersionStore
    from dmw.kernel.refs import GitObjectId

_EMPTY_GRAPH = CanonicalGraph(frozenset())
_RECORDING_ANCESTRY = frozenset({ProjectItemKind.WORKFLOW, ProjectItemKind.STEP})


def diff_items(  # noqa: PLR0913 - one diff, by keyword
    store: VersionStore,
    *,
    base: GitObjectId,
    head: GitObjectId,
    codec: RdfItemCodec,
    maximum_listed_triples: int,
    read_library_blob: BlobReader | None = None,
) -> tuple[ItemDiff, ...]:
    """`read_library_blob` reads the blobs of the libraries the project pins at `base`; without
    it, a library copy is listed as added, against nothing."""
    diffs: list[ItemDiff] = []
    for change in store.changed_files(base, head):
        location = item_location_of_path(change.path)
        if location is None:
            continue
        old = required_blob(store, change.old_blob) if change.old_blob is not None else None
        new = required_blob(store, change.new_blob) if change.new_blob is not None else None
        source = (
            library_source(store, new, read_library_blob, kind=location.kind)
            if old is None and new is not None and read_library_blob is not None
            else None
        )
        if source is not None:
            old = source[1]
        content_diff: ListedTripleDiff | FieldDiff
        if location.kind.is_rdf_graph:
            name, content_diff = _rdf_item_diff(old, new, codec, maximum_listed_triples)
        else:
            name, content_diff = _field_diff(old, new, kind=location.kind)
        if source is not None and isinstance(content_diff, FieldDiff):
            # Recording its source is what makes it a copy, not an edit the person made.
            content_diff = FieldDiff(
                tuple(field for field in content_diff.changed_fields if field != "derived_from")
            )
        diffs.append(
            _item_diff(location, change, name, content_diff, None if source is None else source[0])
        )
    return tuple(diffs)


def library_source(
    store: VersionStore,
    content: bytes,
    read_library_blob: BlobReader,
    *,
    kind: ProjectItemKind,
) -> tuple[VersionRef, bytes] | None:
    """The library version a new Workflow or step of the project derives from, with its bytes:
    the first version it records (P-16) that a pinned library holds and the project's own
    repository doesn't (ADR-0037 D7). `None` for any other item, such as a project's copy of
    its own Workflow."""
    if kind not in _RECORDING_ANCESTRY:
        return None
    for source in derived_versions(parse_definition(content).content):
        if store.read_blob(source.version) is not None:
            continue
        found = read_library_blob(source.version)
        if found is not None:
            return source, found
    return None


def _item_diff(
    location: ItemLocation,
    change: FileChange,
    name: str,
    content_diff: ListedTripleDiff | FieldDiff,
    library_source: VersionRef | None,
) -> ItemDiff:
    def reference(blob: GitObjectId | None) -> VersionRef | None:
        return VersionRef(item_id=location.item_id, version=blob) if blob is not None else None

    return ItemDiff(
        kind=location.kind,
        item_id=location.item_id,
        change=change.kind,
        name=name,
        old=reference(change.old_blob),
        new=reference(change.new_blob),
        content=content_diff,
        library_source=library_source,
    )


def _rdf_item_diff(
    old: bytes | None, new: bytes | None, codec: RdfItemCodec, maximum_listed_triples: int
) -> tuple[str, ListedTripleDiff]:
    old_item = codec.parse(old) if old is not None else None
    new_item = codec.parse(new) if new is not None else None
    named = new_item if new_item is not None else old_item
    if named is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A file change has neither side.")
    triple_diff = diff_graphs(
        old_item.graph if old_item is not None else _EMPTY_GRAPH,
        new_item.graph if new_item is not None else _EMPTY_GRAPH,
    )
    return named.header.name, ListedTripleDiff(
        added_triples=tuple(
            n_triples_line(triple) for triple in triple_diff.added_triples[:maximum_listed_triples]
        ),
        removed_triples=tuple(
            n_triples_line(triple)
            for triple in triple_diff.removed_triples[:maximum_listed_triples]
        ),
        added_count=len(triple_diff.added_triples),
        removed_count=len(triple_diff.removed_triples),
        touched_terms=tuple(term.value for term in triple_diff.touched_terms),
    )


def _field_diff(
    old: bytes | None, new: bytes | None, *, kind: ProjectItemKind
) -> tuple[str, FieldDiff]:
    fields_of = (
        _definition_fields
        if kind.is_process_definition
        else _example_fields
        if kind is ProjectItemKind.FEW_SHOT_EXAMPLE
        else _question_fields
    )
    old_fields = fields_of(old)
    new_fields = fields_of(new)
    named = new_fields or old_fields
    changed = sorted(
        field
        for field in set(old_fields) | set(new_fields)
        if old_fields.get(field) != new_fields.get(field)
    )
    name_field = "question" if kind is ProjectItemKind.COMPETENCY_QUESTION else "name"
    return str(named[name_field]), FieldDiff(changed_fields=tuple(changed))


def _question_fields(content: bytes | None) -> dict[str, object]:
    if content is None:
        return {}
    return parse_competency_question(content).content.model_dump(exclude={"kind"})


def _example_fields(content: bytes | None) -> dict[str, object]:
    if content is None:
        return {}
    return parse_few_shot_example(content).content.model_dump(exclude={"kind"})


def _definition_fields(content: bytes | None) -> dict[str, object]:
    """Top-level fields of a definition; a step's are its definition's."""
    if content is None:
        return {}
    definition = parse_definition(content).content
    if isinstance(definition, StepContent):
        return definition.definition.model_dump()
    return definition.model_dump(exclude={"kind"})
