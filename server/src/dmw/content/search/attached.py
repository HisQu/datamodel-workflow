"""What is attached to a corpus document, and the filters DMW's one search and the
document lists take over it (F88, F91; carry-over CO-12, amended 28 Oct).

The ideas are Simeon's (`legacy/dmw/datamodel-workflow` at `7d072dff`, `routes/regests.py`;
`HisQu/MongoDBAPI` `feature/regest_search` at `81a2cf6c`, `ontologies.py`): a hit shows its
most developed form, and documents are filtered by the annotation labels and the ontology
terms attached to them, every one named required. They are re-implemented generically:

- Kinds are the DMW process ontology's classes, never a corpus's own segment types:
  `dmwp:Annotation` for annotations, `dmwp:ExtractedStatements` for statements extracted from
  the document. The ontology orders them by `dmwp:developmentStage`; a document's most
  developed form is its kind of the highest stage, or nothing attached (v1's ontology,
  annotated and raw regests). Their states are the ontology's `dmwp:AttachmentState`s.
- Labels are named by their label list and key, so two lists' labels never merge.
- Terms are the model terms the data uses: the classes and properties of its statements,
  and the terms its labels stand for (the label list's `ontology_terms`, in the project's
  latest version of the list; `document_attachments.py`, D2).

Only data in the project, accepted or proposed, counts; rejected, withdrawn and superseded
data is not attached.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Final, Self, override

from dmw.content.process.graph.renamed_classes import current_class_iri
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.search.matching import text_matches
from dmw.content.search.query import AllTerms, PhraseTerm, SearchQuery
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import SegmentPath

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


class AttachedKind(StrEnum):
    """A kind of data attached to documents, by its class in the DMW process ontology."""

    ANNOTATION = "Annotation"
    EXTRACTION_RESULT = "ExtractedStatements"

    @property
    def iri(self) -> Iri:
        return DMWP.term(self.value)

    @classmethod
    def of_iri(cls, iri: str) -> AttachedKind:
        """The kind a class IRI names, a renamed class's old IRI included, so an older
        search link keeps working."""
        current = current_class_iri(iri)
        for kind in cls:
            if kind.iri.value == current:
                return kind
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Attached data is an annotation or an extraction result of the DMW process ontology.",
            details={"field": "attached", "allowed": [kind.iri.value for kind in cls]},
        )


def _development_order() -> tuple[AttachedKind, ...]:
    stages = DMWP.development_stages
    missing = [kind.value for kind in AttachedKind if kind.value not in stages]
    if missing:
        message = f"dmwp:{', dmwp:'.join(missing)} has no dmwp:developmentStage."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    return tuple(sorted(AttachedKind, key=lambda kind: stages[kind.value], reverse=True))


DEVELOPMENT_ORDER: Final = _development_order()
"""The kinds from the most developed to the least, as the ontology orders them."""


class AttachedState(StrEnum):
    ACCEPTED = "Accepted"
    """Part of the project's data: merged, or accepted by its curators."""
    PROPOSED = "Proposed"
    """Waiting for its curators."""

    @property
    def iri(self) -> Iri:
        return DMWP.term(self.value)


@dataclass(frozen=True, slots=True)
class LabelRef:
    """A label of a label list item, whichever version of the list a set used. Not ordered:
    item IDs have no order, so a listing orders labels by their text."""

    label_list: ItemId
    key: str

    @override
    def __str__(self) -> str:
        return f"{self.label_list}#{self.key}"

    @classmethod
    def parse(cls, text: str) -> Self:
        label_list, separator, key = text.partition("#")
        if not separator or not key:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A label is named `<label list item ID>#<key>`.",
                details={"field": "label"},
            )
        return cls(ItemId.parse(label_list), key)


@dataclass(frozen=True, slots=True)
class LabelPlace:
    """A kind of segment a label's annotation lies in, a segment's parents included (F141;
    Simeon's header and subentry labels, generic): from the annotation's segment path."""

    label: LabelRef
    segment_type: str

    @override
    def __str__(self) -> str:
        return f"{self.segment_type}:{self.label}"

    @classmethod
    def parse(cls, text: str) -> Self:
        """`<segment type>:<label list item ID>#<key>`: a segment type has no `:`."""
        segment_type, _, label = text.partition(":")
        return cls(LabelRef.parse(label), segment_type)


@dataclass(frozen=True, slots=True)
class ItemSegment:
    """A segment of a document, in whichever of its versions: where a label lies, or a hit
    unit or its context (#167, #218). Its text is the key both engines index and filter by."""

    item_id: ItemId
    segment_path: SegmentPath

    @override
    def __str__(self) -> str:
        return f"{self.item_id}/{self.segment_path}"


@dataclass(frozen=True, slots=True)
class LabelMark:
    """One annotation's label on a document: the text it marks, and the segment it lies in."""

    label: LabelRef
    segment_path: SegmentPath
    quote: str

    @property
    def segment_types(self) -> frozenset[str]:
        """The kinds of segment it lies in, its segment's parents included."""
        return frozenset(step.segment_type for step in self.segment_path.steps)

    def segments_in(self, document: ItemId) -> frozenset[ItemSegment]:
        """Its segment and that segment's parents, in `document`."""
        steps = self.segment_path.steps
        return frozenset(
            ItemSegment(document, SegmentPath(steps[:end])) for end in range(1, len(steps) + 1)
        )

    @property
    def places(self) -> frozenset[LabelPlace]:
        return frozenset(
            LabelPlace(self.label, segment_type) for segment_type in self.segment_types
        )


@dataclass(frozen=True, slots=True)
class LabelNamed:
    """A label named by its key in any label list, as the search field names it (Simeon's
    `/header_label` and `/subentry_label`; the keys compared without regard to case): it must
    lie in one of `segment_types`, and with a `value`, mark a text holding that value."""

    key: str
    segment_types: frozenset[str]
    value: str | None = None

    def found_in(self, attachments: DocumentAttachments) -> bool:
        return all(marks_of(attachments) for marks_of in self.conditions)

    @property
    def conditions(self) -> tuple[Callable[[DocumentAttachments], frozenset[LabelMark]], ...]:
        """What it asks of a document, or of a unit and its context: each names the marks that
        meet it. A value asks twice, as v1's search does: this label marks a text that contains
        it, in any case, and a text marked in the place, by whichever label, holds its words
        whole, folded."""
        return (self._marks,) if self.value is None else (self._marks, self._marks_with_words)

    def _marks(self, attachments: DocumentAttachments) -> frozenset[LabelMark]:
        value = (self.value or "").casefold()
        return frozenset(
            mark
            for mark in self._placed(attachments)
            if mark.label.key.casefold() == self.key.casefold() and value in mark.quote.casefold()
        )

    def _marks_with_words(self, attachments: DocumentAttachments) -> frozenset[LabelMark]:
        words = SearchQuery((AllTerms((PhraseTerm(self.value or ""),)),))
        return frozenset(
            mark for mark in self._placed(attachments) if text_matches(words, [mark.quote])
        )

    def _placed(self, attachments: DocumentAttachments) -> Iterable[LabelMark]:
        return (mark for mark in attachments.label_marks if mark.segment_types & self.segment_types)


@dataclass(frozen=True, slots=True)
class AttachedData:
    """Data attached to one document: what a content annotation set, or one result recorded
    in knowledge data, says on it. A set or result on several documents gives one each."""

    document: ItemId
    kind: AttachedKind
    state: AttachedState
    label_list: VersionRef | None
    """The label list version its annotations used; `None` for statements."""
    labels: frozenset[LabelRef]
    terms: frozenset[str]
    """IRIs of the model terms it uses."""
    label_marks: frozenset[LabelMark] = frozenset()
    """What its labels mark and where; none for statements, which lie in no segment."""
    texts: frozenset[str] = frozenset()
    """The literal texts its statements say on the document (module D's; F141), for a search in
    attached statements; none for annotations, whose quotes are the document's own text."""


@dataclass(frozen=True, slots=True)
class DocumentAttachments:
    """What is attached to one document, over all its versions."""

    states: Mapping[AttachedKind, AttachedState]
    """Each attached kind's state: accepted when any of its data is."""
    labels: frozenset[LabelRef]
    terms: frozenset[str]
    label_marks: frozenset[LabelMark] = frozenset()
    texts: frozenset[str] = frozenset()
    """What its statements say, proposed or accepted (F141)."""
    accepted_texts: frozenset[str] = frozenset()
    """What its accepted statements say: all "accepted data only" lets a search match."""

    @property
    def label_places(self) -> frozenset[LabelPlace]:
        """The kinds of segment its labels lie in (F141)."""
        return frozenset(place for mark in self.label_marks for place in mark.places)

    def texts_counted(self, *, accepted_only: bool) -> frozenset[str]:
        """What its statements say that a search in them matches, by the filter's states."""
        return self.accepted_texts if accepted_only else self.texts

    @property
    def forms(self) -> tuple[tuple[AttachedKind, AttachedState], ...]:
        """The attached kinds, the most developed first: the first is the document's
        most developed form."""
        return tuple((kind, self.states[kind]) for kind in DEVELOPMENT_ORDER if kind in self.states)

    def labels_in(self, segment_type: str | None) -> frozenset[LabelRef]:
        """Its labels, or with a kind of segment, the labels that lie in it."""
        if segment_type is None:
            return self.labels
        return frozenset(
            place.label for place in self.label_places if place.segment_type == segment_type
        )


def attachments_by_document(attached: Iterable[AttachedData]) -> dict[ItemId, DocumentAttachments]:
    states: dict[ItemId, dict[AttachedKind, AttachedState]] = {}
    labels: dict[ItemId, set[LabelRef]] = {}
    marks: dict[ItemId, set[LabelMark]] = {}
    terms: dict[ItemId, set[str]] = {}
    texts: dict[ItemId, set[str]] = {}
    accepted_texts: dict[ItemId, set[str]] = {}
    for data in attached:
        held = states.setdefault(data.document, {})
        if held.get(data.kind) is not AttachedState.ACCEPTED:
            held[data.kind] = data.state
        labels.setdefault(data.document, set()).update(data.labels)
        marks.setdefault(data.document, set()).update(data.label_marks)
        terms.setdefault(data.document, set()).update(data.terms)
        texts.setdefault(data.document, set()).update(data.texts)
        if data.state is AttachedState.ACCEPTED:
            accepted_texts.setdefault(data.document, set()).update(data.texts)
    return {
        document: DocumentAttachments(
            states=kinds,
            labels=frozenset(labels[document]),
            terms=frozenset(terms[document]),
            label_marks=frozenset(marks[document]),
            texts=frozenset(texts[document]),
            accepted_texts=frozenset(accepted_texts.get(document, ())),
        )
        for document, kinds in states.items()
    }


@dataclass(frozen=True, slots=True)
class AttachedWith:
    """Documents with every kind, label and term named attached."""

    kinds: frozenset[AttachedKind]
    labels: frozenset[LabelRef]
    terms: frozenset[str]
    accepted_only: bool
    """Count only accepted data."""
    named: frozenset[LabelNamed] = frozenset()
    """Labels the search field names by key, each where it must lie (Simeon's commands)."""
    placed: frozenset[LabelPlace] = frozenset()
    """Labels named with the kind of segment each must lie in, whatever the search is limited
    to: v1's header and subentry labels side by side."""


@dataclass(frozen=True, slots=True)
class NothingAttached:
    """Documents with nothing attached (with `accepted_only`, nothing accepted)."""

    accepted_only: bool


type AttachedFilter = AttachedWith | NothingAttached


@dataclass(frozen=True, slots=True)
class OnlyDocuments:
    """Search or list only these documents."""

    item_ids: frozenset[ItemId]
    labelled_segments: tuple[frozenset[ItemSegment], ...] = ()
    """For each label the filter names, the segments it lies in, their parents included
    (#167, #218). A unit hit, and the part a citation names whatever the hits are, is left
    only where, for each, it or its context is one of them: the label is on the unit or on
    its head (PRV-188). A whole-document hit ignores them."""

    def leaves_unit(self, unit: ItemSegment, context: ItemSegment | None) -> bool:
        """Whether every label it names lies on `unit` or on its `context`: what each engine
        asks in its own filter, here for a part a citation names (`corpus_keys.py`)."""
        return all(unit in each or context in each for each in self.labelled_segments)


@dataclass(frozen=True, slots=True)
class ExceptDocuments:
    """Search or list every document but these."""

    item_ids: frozenset[ItemId]


type DocumentRestriction = OnlyDocuments | ExceptDocuments


def restriction_of(
    attached: Sequence[AttachedData],
    wanted: AttachedFilter,
    *,
    segment_type: str | None = None,
    by_unit: bool = False,
) -> DocumentRestriction:
    """Which documents `wanted` leaves, as the engines and the entry index take it, and where
    each label it names lies, for a unit hit and for a citation's part, whatever the hits are.
    A search limited to a kind of segment (F141) takes the labels named from that kind only.
    With `by_unit`, the hits are units, so a label that lies in no segment leaves none. Kinds
    and terms count over the whole document."""
    counted = attachments_by_document(
        data
        for data in attached
        if not wanted.accepted_only or data.state is AttachedState.ACCEPTED
    )
    if isinstance(wanted, NothingAttached):
        return ExceptDocuments(frozenset(counted))
    left = {
        document: attachments
        for document, attachments in counted.items()
        if wanted.kinds <= attachments.states.keys()
        and wanted.labels <= attachments.labels_in(segment_type)
        and wanted.placed <= attachments.label_places
        and wanted.terms <= attachments.terms
        and all(named.found_in(attachments) for named in wanted.named)
    }
    labelled = _labelled_segments(left, wanted, segment_type)
    if by_unit and not all(labelled):  # a label that lies in no segment is on no unit
        return OnlyDocuments(frozenset())
    return OnlyDocuments(frozenset(left), labelled)


def _labelled_segments(
    left: Mapping[ItemId, DocumentAttachments], wanted: AttachedWith, segment_type: str | None
) -> tuple[frozenset[ItemSegment], ...]:
    """For each label `wanted` names, the segments of the documents left that it lies in, and
    for a label's value those its whole words lie in too; in a search limited to a kind of
    segment, only those of that kind, as the documents are left."""
    conditions: list[Callable[[DocumentAttachments], Iterable[LabelMark]]] = [
        *(partial(_marks_of, label, segment_type) for label in wanted.labels),
        *(partial(_marks_of, place.label, place.segment_type) for place in wanted.placed),
        *(condition for named in wanted.named for condition in named.conditions),
    ]
    return tuple(
        frozenset(
            segment
            for document, attachments in left.items()
            for mark in marks_of(attachments)
            for segment in mark.segments_in(document)
        )
        for marks_of in conditions
    )


def _marks_of(
    label: LabelRef, segment_type: str | None, attachments: DocumentAttachments
) -> Iterable[LabelMark]:
    return (
        mark
        for mark in attachments.label_marks
        if mark.label == label and (segment_type is None or segment_type in mark.segment_types)
    )


@dataclass(frozen=True, slots=True)
class AttachedChoices:
    """What a filter can name in a project, each with how many documents have it."""

    kinds: Mapping[AttachedKind, int]
    """Documents with each kind attached, the most developed kind first."""
    labels: Mapping[LabelRef, int]
    label_segments: Mapping[LabelRef, Mapping[str, int]]
    """Documents with each label per kind of segment it lies in (F141), for a search limited
    to one."""
    label_lists: Mapping[ItemId, VersionRef]
    """A version of each label list the labels are in, to name them by."""
    stated_documents: int
    """Documents whose attached statements say a text (F141), for a search in them."""
    terms: Mapping[str, int]
    terms_named_at: CollectionVersionRef | None
    """The model version to name the terms by (PC-5): the project's latest; `None` without
    project content."""


def choices_of(
    attached: Sequence[AttachedData], *, terms_named_at: CollectionVersionRef | None
) -> AttachedChoices:
    by_document = attachments_by_document(attached).values()
    label_lists = {
        data.label_list.item_id: data.label_list for data in attached if data.label_list is not None
    }
    kinds: dict[AttachedKind, int] = {}
    labels: dict[LabelRef, int] = {}
    label_segments: dict[LabelRef, dict[str, int]] = {}
    terms: dict[str, int] = {}
    for attachments in by_document:
        for kind in attachments.states:
            kinds[kind] = kinds.get(kind, 0) + 1
        for label in attachments.labels:
            labels[label] = labels.get(label, 0) + 1
        for place in attachments.label_places:
            counts = label_segments.setdefault(place.label, {})
            counts[place.segment_type] = counts.get(place.segment_type, 0) + 1
        for term in attachments.terms:
            terms[term] = terms.get(term, 0) + 1
    return AttachedChoices(
        kinds={kind: kinds[kind] for kind in DEVELOPMENT_ORDER if kind in kinds},
        labels=dict(sorted(labels.items(), key=_by_label_text)),
        label_segments={
            label: dict(sorted(counts.items()))
            for label, counts in sorted(label_segments.items(), key=_by_label_text)
        },
        label_lists=label_lists,
        stated_documents=sum(1 for attachments in by_document if attachments.texts),
        terms=dict(sorted(terms.items())),
        terms_named_at=terms_named_at,
    )


def _by_label_text(entry: tuple[LabelRef, object]) -> str:
    return str(entry[0])
