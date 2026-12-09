"""The regest view's data (`dmw-regest-view/2`, document-view.md §1 "Recorded data"): what a
document's statements say, by individual, row and term, ready to draw. Render rules (cards,
absorbing, nesting, marks by level) stay in the shared web view; mutable facts (curation
state, decisions) stay with their records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class RegestSource:
    key: str
    text: str
    start: int | None
    end: int | None
    parents: tuple[str, ...]
    kind: str | None = None
    ordinal: int | None = None
    segment_path: str | None = None
    """The read document's segment this source is, by its path; `None` for the document itself
    and for a source that is none of its segments."""


@dataclass(frozen=True, slots=True)
class RegestAnchor:
    target: str | None
    source: str | None = None
    start: int | None = None
    end: int | None = None
    quote: str | None = None
    status: Literal["placed", "missing", "invalid", "ambiguous"] = "missing"


@dataclass(frozen=True, slots=True)
class IndividualValue:
    """An individual: one the data describes (in `individuals`) or one it only names."""

    individual: str


@dataclass(frozen=True, slots=True)
class TermValue:
    """A term of the result's data model, read through `terms`."""

    term: str


@dataclass(frozen=True, slots=True)
class LiteralValue:
    literal: str
    datatype: str
    language: str | None = None


type RegestValue = IndividualValue | TermValue | LiteralValue


@dataclass(frozen=True, slots=True)
class RegestRow:
    """One thing a statement says about an individual; its classes and names are not rows."""

    subject: str
    predicate: str
    value: RegestValue


@dataclass(frozen=True, slots=True)
class RegestStatement:
    number: int
    key: str
    note: str
    subjects: tuple[str, ...]
    """The individuals it describes, in the order it first names them, those it only types or
    names included (a line that only names an individual reads with the line that uses it)."""
    rows: tuple[RegestRow, ...]
    """In its triples' order; a text given in several languages keeps the reader's."""
    evidence: tuple[RegestAnchor, ...]
    """Its placed anchors, each with its words."""
    anchors: tuple[RegestAnchor, ...]
    """Every anchor outcome, for the Technical level."""
    triples: tuple[str, ...]
    """Its triples as N-Triples lines, for Turtle and download only."""


@dataclass(frozen=True, slots=True)
class RegestDocument:
    id: str
    version: str


@dataclass(frozen=True, slots=True)
class RegestResult:
    source: str
    """A result key, or the Thread entry whose draft output this is."""
    revision: str
    """The immutable name of these statements: the result key with its revision, or the entry
    that holds the draft. A correction is a new revision; a draft never changes."""
    model: str
    """The data-model version (`<collection>@<commit>`) its terms are read in."""
    view: str | None
    """The view (`abox_view` item version) it reads with; results with the same one pool their
    individuals. `None` for none."""
    statements: tuple[RegestStatement, ...]
    derived: tuple[RegestRow, ...] = ()
    """What follows from its statements under the data model's derivation rules, such as a
    derived review status (checks.md DR-2): rebuilt on every read, never stored; classes and
    names left out, as in statements. Sorted."""
    derived_problem: str | None = None
    """Why nothing could be derived, when the rules could not run."""


@dataclass(frozen=True, slots=True)
class RegestIndividual:
    key: str
    """Its IRI; a blank node's key is scoped to its result (`_:<result>/<label>`)."""
    view: str | None
    """The view its results read with: individuals pool per view, as their results do."""
    classes: tuple[str, ...]
    name: str | None
    """Its label in the reader's language by D's one name rule, without the view's bookkeeping
    notes; `None` without a label."""
    words: str | None
    """The words of the first statement that types it."""
    mentions: tuple[RegestAnchor, ...]
    """The placed anchors of the statements that describe it."""


@dataclass(frozen=True, slots=True)
class RegestTerm:
    model: str
    iri: str
    label: str | None
    parents: tuple[str, ...]
    """Its direct superclasses or superproperties in that data-model version."""


@dataclass(frozen=True, slots=True)
class RegestView:
    """The one regest projection (M4), for recorded results and a Run's draft output alike."""

    document: RegestDocument
    parts: tuple[RegestSource, ...]
    results: tuple[RegestResult, ...]
    individuals: tuple[RegestIndividual, ...]
    """Each view's individuals, in the order their first words come in the text."""
    terms: tuple[RegestTerm, ...]
