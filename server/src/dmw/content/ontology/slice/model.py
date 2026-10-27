"""What the ontology slice takes and gives (content D-19): the entry's evidence in, a small
connected part of the ontology with a reason for every term out. Plain values only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import OntologyTerm
    from dmw.content.ontology.schema_graph import Edge
    from dmw.content.ontology.slice.surfaces import TextUnit


class Signal(StrEnum):
    """Why a term is in the slice, or a candidate for it."""

    ANNOTATION = "annotation"
    """A reviewed annotation's label stands for the term, or a caller asked for it."""
    ANNOTATION_QUOTE = "annotation_quote"
    """An annotation's quote names the term, inside its label's subtree."""
    LEXICAL = "lexical"
    """The text names the term by a label or trigger form."""
    SIMILAR_EXAMPLE = "similar_example"
    """Accepted examples similar to this entry use the term."""
    ANCESTOR = "ancestor"
    """A parent of a term in the slice, or the class of an individual: where terms belong."""
    PROPERTY = "property"
    """A property between terms of the slice, or one of an anchor class's own."""
    ENDPOINT = "endpoint"
    """The domain or range of a property in the slice."""


class Tier(StrEnum):
    ANCHOR = "anchor"
    """What the entry's evidence names."""
    STRUCTURE = "structure"
    RELATION = "relation"
    STUB = "stub"
    """Named by a property in the slice; shown by label only."""


class SliceStatus(StrEnum):
    COMPLETE = "complete"
    NO_EVIDENCE = "no_evidence"
    """No evidence named any term."""


@dataclass(frozen=True, slots=True)
class AnnotationEvidence:
    quote: str
    label: str
    term: str | None
    """The IRI the label stands for (label lists, L-1), if it has one."""
    segment: str | None = None


@dataclass(frozen=True, slots=True)
class ExampleEvidence:
    """One accepted modelling example similar to the entry, and the terms its model uses."""

    reference: str
    terms: frozenset[str]
    model_version: str | None = None
    """The model version the example was accepted or renewed at, recorded with each use."""


@dataclass(frozen=True, slots=True)
class SliceRequest:
    units: tuple[TextUnit, ...]
    """The entry's text, segment by segment, and its expanded reading."""
    annotations: tuple[AnnotationEvidence, ...] = ()
    similar_examples: tuple[ExampleEvidence, ...] = ()
    """The similar accepted examples, already cut off by their owner's eligibility rules."""
    hints: tuple[str, ...] = ()
    """IRIs a caller asks to include as anchors (an agent widening a slice)."""


@dataclass(frozen=True, slots=True)
class Reason:
    signal: Signal
    detail: str
    """What matched, or which term or example led here, in a few words."""
    unit: int | None = None
    start: int | None = None
    end: int | None = None
    source: str | None = None
    """An example reference, an annotation's segment, or the term this one was reached from."""


@dataclass(frozen=True, slots=True)
class SliceTerm:
    term: OntologyTerm
    tier: Tier
    reasons: tuple[Reason, ...]


@dataclass(frozen=True, slots=True)
class Candidate:
    """A term weaker evidence named, not in the slice: a form many terms share, or a term
    fewer than half the similar examples use. The agent may read it on demand."""

    iri: str
    reasons: tuple[Reason, ...]


@dataclass(frozen=True, slots=True)
class SelectedSlice:
    terms: tuple[SliceTerm, ...]
    """By tier, then IRI."""
    edges: tuple[Edge, ...]
    """The schema edges among the slice's terms."""
    candidates: tuple[Candidate, ...]
    uncovered: tuple[str, ...]
    """Annotations that named no term."""
    status: SliceStatus
    example_uses: tuple[ExampleEvidence, ...]
    """The examples whose terms the slice used, each with the version it was accepted at."""

    def iris(self) -> tuple[str, ...]:
        return tuple(entry.term.iri for entry in self.terms)
