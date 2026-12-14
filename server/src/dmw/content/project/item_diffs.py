"""The diff of a change set, item by item, with a content diff per item kind (D-12).

RDF items get the triple-level diff; competency questions, few-shot examples and process
definitions the names of changed fields. An added item diffs against nothing, a removed
one against nothing on the other side, so every triple of it is listed as added or
removed. An added item a commit recorded as the project's own version of a library version
(ADR-0037 D7, `library_edits.py`) diffs against that version and names it.
Synchronous.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.conflicts.term_changes import module_term_changes
from dmw.content.domain.project_items import FieldDiff, ItemDiff, ListedTripleDiff
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.steps import StepContent
from dmw.content.project.item_files import read_item_file
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path
from dmw.content.project.library_edits import library_edits
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.rdf.terms import n_triples_line
from dmw.content.rdf.triple_diff import diff_graphs
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.project.rdf_item_files import RdfItemCodec
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId

_EMPTY_GRAPH = CanonicalGraph(frozenset())


def diff_items(  # noqa: PLR0913 - one diff, by keyword
    store: VersionStore,
    *,
    base: GitObjectId,
    head: GitObjectId,
    codec: RdfItemCodec,
    maximum_listed_triples: int,
    read_library_blob_at: Callable[[GitObjectId], BlobReader] | None = None,
) -> tuple[ItemDiff, ...]:
    """`read_library_blob_at` reads the blobs the libraries a commit pins hold
    (`library_edits.py`); without it, a library edit is listed as added, against nothing."""
    changes = [
        (location, change)
        for change in store.changed_files(base, head)
        if (location := item_location_of_path(change.path)) is not None
    ]
    edits = (
        library_edits(
            store,
            base=base,
            head=head,
            added=[location for location, change in changes if change.old_blob is None],
            read_library_blob_at=read_library_blob_at,
        )
        if read_library_blob_at is not None
        else {}
    )
    diffs: list[ItemDiff] = []
    for location, change in changes:
        old = required_blob(store, change.old_blob) if change.old_blob is not None else None
        new = required_blob(store, change.new_blob) if change.new_blob is not None else None
        source = edits.get(location) if old is None and new is not None else None
        if source is not None:
            old = source.content
        content_diff: ListedTripleDiff | FieldDiff
        translated: tuple[tuple[str, str], ...] = ()
        if location.kind.is_rdf_graph:
            name, content_diff = _rdf_item_diff(
                old, new, codec, maximum_listed_triples, kind=location.kind
            )
        else:
            name, translated, content_diff = _field_diff(old, new, kind=location.kind)
        if source is not None and isinstance(content_diff, FieldDiff):
            # Recording its source is what makes it a copy, not an edit the person made.
            content_diff = FieldDiff(
                tuple(field for field in content_diff.changed_fields if field != "derived_from")
            )
        diffs.append(
            ItemDiff(
                kind=location.kind,
                item_id=location.item_id,
                change=change.kind,
                name=name,
                old=_reference(location, change.old_blob),
                new=_reference(location, change.new_blob),
                content=content_diff,
                library_source=None if source is None else source.source,
                translated_names=translated,
            )
        )
    return tuple(diffs)


def _reference(location: ItemLocation, blob: GitObjectId | None) -> VersionRef | None:
    return VersionRef(item_id=location.item_id, version=blob) if blob is not None else None


def _rdf_item_diff(
    old: bytes | None,
    new: bytes | None,
    codec: RdfItemCodec,
    maximum_listed_triples: int,
    *,
    kind: ProjectItemKind,
) -> tuple[str, ListedTripleDiff]:
    old_item = codec.parse(old) if old is not None else None
    new_item = codec.parse(new) if new is not None else None
    named = new_item if new_item is not None else old_item
    if named is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A file change has neither side.")
    old_graph = old_item.graph if old_item is not None else _EMPTY_GRAPH
    new_graph = new_item.graph if new_item is not None else _EMPTY_GRAPH
    triple_diff = diff_graphs(old_graph, new_graph)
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
        term_changes=(
            module_term_changes(named.header.item_id, old_graph, new_graph)
            if kind is ProjectItemKind.ONTOLOGY_MODULE and not triple_diff.is_empty
            else ()
        ),
    )


def _field_diff(
    old: bytes | None, new: bytes | None, *, kind: ProjectItemKind
) -> tuple[str, tuple[tuple[str, str], ...], FieldDiff]:
    """Its name, its names in other languages (a definition's `translations`) and what
    changed."""
    fields_of = _definition_fields if kind.is_process_definition else _content_fields
    old_fields = fields_of(old)
    new_fields = fields_of(new)
    named = new_fields or old_fields
    changed = sorted(
        field
        for field in set(old_fields) | set(new_fields)
        if old_fields.get(field) != new_fields.get(field)
    )
    name_field = "question" if kind is ProjectItemKind.COMPETENCY_QUESTION else "name"
    translations = named.get("translations")
    translated = (
        tuple(
            (language, str(text["name"]))
            for language, text in sorted(translations.items())
            if isinstance(text, dict) and text.get("name")
        )
        if isinstance(translations, dict)
        else ()
    )
    return str(named[name_field]), translated, FieldDiff(changed_fields=tuple(changed))


def _content_fields(content: bytes | None) -> dict[str, object]:
    """A question's, an example's or a derivation rule's fields, its file telling which."""
    if content is None:
        return {}
    return read_item_file(content).content.model_dump(exclude={"kind"})


def _definition_fields(content: bytes | None) -> dict[str, object]:
    """Top-level fields of a definition; a step's are its definition's."""
    if content is None:
        return {}
    definition = parse_definition(content).content
    if isinstance(definition, StepContent):
        return definition.definition.model_dump()
    return definition.model_dump(exclude={"kind"})
