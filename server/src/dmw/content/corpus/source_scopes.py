"""Source scopes over a corpus version: which documents or segments (vector-search.md V-1,
selector `source_scope@1`).

A scope is one value of a closed grammar. This module holds the grammar's document and
segment forms and their batch resolution: document order in the corpus version, then
segments in reading order. Item and term forms are tool inputs; their lazy delivery uses
the frozen-manifest resolver, without changing existing batch digest semantics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Final, Literal, TypeIs

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from dmw.content.process.definition_values import ItemSelector
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.json_forms import jcs_digest
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from dmw.content.domain.documents import CorpusDocument, Segment
    from dmw.kernel.refs import CollectionVersionRef, SegmentStep

MAXIMUM_LISTED_REFERENCES: Final = 5000
MAXIMUM_COMBINED_SCOPES: Final = 20
SOURCE_SCOPE_SELECTOR: Final = "source_scope@1"

SegmentType = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]
MetadataText = Annotated[str, StringConstraints(min_length=1, max_length=500)]


class _ScopeModel(BaseModel):
    # Scopes have the same JSON shape for reads and writes. Pin the schema mode so
    # recursive scope aliases do not split Selector and StepDefinition component names.
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        use_attribute_docstrings=True,
        json_schema_mode_override="validation",
    )


class CorpusScope(_ScopeModel):
    corpus: Literal["bound"]
    """Every document of the bound corpus version."""


class SelectionScope(_ScopeModel):
    selection: Literal["bound"]
    """The whole documents of the entries the Run was started on, once each: its selected
    entries, or its subject when it selected none (E4). Like every scope, its units are in
    reference order, not in the order they were chosen. Only a Run has them, so a batch's
    own scope cannot use it."""


class DocumentsScope(_ScopeModel):
    documents: tuple[Annotated[str, StringConstraints(min_length=1, max_length=500)], ...] = Field(
        min_length=1, max_length=MAXIMUM_LISTED_REFERENCES
    )
    """Document keys, or document `VersionRef`s at the bound corpus version."""


class MetadataScope(_ScopeModel):
    metadata: dict[MetadataText, MetadataText] = Field(min_length=1, max_length=20)
    """Documents whose metadata has every one of these values."""


class SegmentsOf(_ScopeModel):
    type: SegmentType
    within: SourceScope


class SegmentsScope(_ScopeModel):
    segments: SegmentsOf
    """Segments of one type inside the documents or segments of `within`, in reading
    order; a segment of `within` counts itself when its type matches."""


class SegmentRefsScope(_ScopeModel):
    segment_refs: tuple[Annotated[str, StringConstraints(min_length=1, max_length=2000)], ...] = (
        Field(min_length=1, max_length=MAXIMUM_LISTED_REFERENCES)
    )


class UnionScope(_ScopeModel):
    union: tuple[SourceScope, ...] = Field(min_length=1, max_length=MAXIMUM_COMBINED_SCOPES)


class IntersectionScope(_ScopeModel):
    intersection: tuple[SourceScope, ...] = Field(min_length=1, max_length=MAXIMUM_COMBINED_SCOPES)


class ExceptScope(_ScopeModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)
    except_: tuple[SourceScope, SourceScope] = Field(alias="except")
    """The first scope's units that are not in the second."""


class ScopeItemFilter(_ScopeModel):
    tags: tuple[MetadataText, ...] = Field(default=(), max_length=20)
    accepted: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)


class ItemsOf(_ScopeModel):
    kind: ProjectItemKind
    filter: ScopeItemFilter = Field(default_factory=ScopeItemFilter)


class ItemsScope(_ScopeModel):
    items: ItemsOf


class TermsOf(_ScopeModel):
    term_kinds: tuple[
        Literal[
            "class", "object_property", "datatype_property", "annotation_property", "individual"
        ],
        ...,
    ] = Field(min_length=1, max_length=5)
    modules: tuple[ItemSelector, ...] = Field(default=(), max_length=100)


class TermsScope(_ScopeModel):
    terms: TermsOf


RecordKind = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,62}/[1-9][0-9]{0,5}$")]


class WithoutRecordsOf(_ScopeModel):
    within: SourceScope
    """Documents only: a scope of segments, items or terms is refused."""
    kind: RecordKind
    """The derived records' kind, such as `corpus-vectors/1`."""


class WithoutRecordsScope(_ScopeModel):
    without_records: WithoutRecordsOf
    """The documents of `within` that have no record of `kind` under the identity the
    corpus's records of that kind were last stored under; every one of them before any were
    stored. What a step that makes such records still has to do (re-encoding only changed
    documents, FR-CORPUS-3)."""


def is_without_records(scope: SourceScope) -> TypeIs[WithoutRecordsScope]:
    """Whether `scope` is `{without_records: …}`: a resolver outside B asks B instead of
    matching the variant itself (CP-13)."""
    return isinstance(scope, WithoutRecordsScope)


type SourceScope = (
    CorpusScope
    | SelectionScope
    | DocumentsScope
    | MetadataScope
    | SegmentsScope
    | SegmentRefsScope
    | UnionScope
    | IntersectionScope
    | ExceptScope
    | ItemsScope
    | TermsScope
    | WithoutRecordsScope
)


@dataclass(frozen=True, slots=True, order=True)
class ScopeUnit:
    """One document or segment a scope names, sortable in reference order."""

    document_order: int
    segment_order: int
    """-1 for the whole document; otherwise the segment's place in reading order."""
    reference: str = ""
    """A document `VersionRef` or a `SegmentRef`, in text form."""
    document_key: str = ""
    segment_path: str | None = None

    @property
    def is_segment(self) -> bool:
        return self.segment_path is not None


@dataclass(frozen=True, slots=True)
class ResolvedScope:
    corpus_version: CollectionVersionRef
    units: tuple[ScopeUnit, ...]
    digest: str
    """`sha256-jcs:` of the list of unit references in order: the same scope over the same
    corpus version always gives the same digest."""


@dataclass(frozen=True, slots=True)
class ListedDocument:
    order: int
    key: str
    reference: VersionRef


def scope_digest(units: Sequence[ScopeUnit]) -> str:
    return jcs_digest([unit.reference for unit in units])


def document_unit(document: ListedDocument) -> ScopeUnit:
    return ScopeUnit(
        document_order=document.order,
        segment_order=-1,
        reference=str(document.reference),
        document_key=document.key,
    )


def segment_units(
    listed: ListedDocument, document: CorpusDocument, *, within: SegmentPath | None, of_type: str
) -> Iterator[ScopeUnit]:
    """Segments of `of_type` in the document, or below (and at) the segment `within`."""
    for order, path, segment in _segments_in_reading_order(document.root_segment, ()):
        if segment.segment_type != of_type:
            continue
        if within is not None and path[: len(within.steps)] != within.steps:
            continue
        yield _segment_unit(listed, order, SegmentPath(steps=path))


def named_segment_unit(
    listed: ListedDocument, document: CorpusDocument, path: SegmentPath
) -> ScopeUnit | None:
    """The unit of the segment at `path`, or `None` if the document has no such segment."""
    for order, steps, _segment in _segments_in_reading_order(document.root_segment, ()):
        if steps == path.steps:
            return _segment_unit(listed, order, path)
    return None


def documents_with_metadata(
    documents: Iterable[tuple[ListedDocument, Mapping[str, str]]], wanted: Mapping[str, str]
) -> list[ScopeUnit]:
    return [
        document_unit(listed)
        for listed, metadata in documents
        if all(metadata.get(field) == value for field, value in wanted.items())
    ]


def ordered(units: Iterable[ScopeUnit]) -> tuple[ScopeUnit, ...]:
    return tuple(sorted(set(units)))


def _segment_unit(listed: ListedDocument, order: int, path: SegmentPath) -> ScopeUnit:
    reference = SegmentRef(document=listed.reference, segment_path=path)
    return ScopeUnit(
        document_order=listed.order,
        segment_order=order,
        reference=str(reference),
        document_key=listed.key,
        segment_path=str(path),
    )


def _segments_in_reading_order(
    segment: Segment, path: tuple[SegmentStep, ...]
) -> Iterator[tuple[int, tuple[SegmentStep, ...], Segment]]:
    """Every segment below `segment` (the root itself is not one), depth first."""
    order = 0
    stack: list[tuple[tuple[SegmentStep, ...], Segment]] = [
        ((*path, child.step), child) for child in reversed(segment.children)
    ]
    while stack:
        steps, current = stack.pop()
        yield order, steps, current
        order += 1
        stack.extend(((*steps, child.step), child) for child in reversed(current.children))


SegmentsOf.model_rebuild()
WithoutRecordsOf.model_rebuild()
UnionScope.model_rebuild()
IntersectionScope.model_rebuild()
ExceptScope.model_rebuild()
