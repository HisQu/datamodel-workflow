"""The RDF engine port: what a check run asks of an RDF engine, and nothing of DMW's check rules
(ADR-0049 decision 3). The rules are written once, above it, in `check_graphs.py`,
`derivation.py`, `held_graphs.py` and `shapes_rules.py`; an adapter (`embedded/`) only stores,
parses, reasons, queries, validates and writes.

No library object crosses it. A run's store holds named graphs; triples cross as N-Triples lines
(`TripleLine`: a triple's text without its final ` .`).

- **One printing:** every line and every answer term is printed as Oxigraph prints it
  (`oxigraph_printing.py`, for every engine), so two lines are equal exactly when their triples
  are, whichever engine gave them.
- **One label space:** a blank-node label names the same node in every graph, every answer and
  every `materialise` of a run; and a label an engine gives is its own across all its runs and
  restarts (rdflib's UUID-based labels; pyoxigraph's random 128-bit ones), so lines kept from one
  run (held vocabularies) join another run only where they are the same node.
- **Graph names** under `RUN_GRAPH_PREFIX` are the rules' own; no context graph has one.

A step that cannot finish raises `CheckCannotRun` with the reason the check reports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.data.checks.outcomes import RunBudget
    from dmw.data.rdf_answers import SolutionTable
    from dmw.kernel.checks import (
        ContextGraph,
        DerivationRule,
        RdfGraphSource,
        ReasoningProfile,
    )

RUN_GRAPH_PREFIX: Final = "urn:dmw:check-run:"
"""The prefix of the graph names the rules give a run's own graphs."""

type GraphName = str
"""An IRI naming one graph of a run's store."""
type TripleLine = str
"""One triple in N-Triples form, without its final ` .`."""


@dataclass(frozen=True, slots=True)
class DatasetSpec:
    """What one run's graphs hold."""

    sources: tuple[RdfGraphSource, ...]
    """The checked graphs: the model and data, or the model and one test data."""
    context_graphs: tuple[ContextGraph, ...] = ()
    derivation_rules: tuple[DerivationRule, ...] = ()
    held: tuple[RdfGraphSource, ...] = ()
    """Held vocabularies (`CheckRequest.held`): reasoned on, never checked."""


@dataclass(frozen=True, slots=True)
class AskAnswer:
    value: bool


@dataclass(frozen=True, slots=True)
class TripleCount:
    """The answer of a CONSTRUCT or DESCRIBE query, counted."""

    count: int
    truncated: bool
    """More triples existed than the limit allowed."""


type QueryAnswer = AskAnswer | SolutionTable | TripleCount


@dataclass(frozen=True, slots=True)
class DlClassification:
    """An OWL 2 DL classification's answer; its reasons in the engine's own words."""

    consistent: bool | None
    """`None`: not decided."""
    unsatisfiable: tuple[str, ...]
    """IRIs of classes that can have no instance: entailed, also where `complete` is false."""
    complete: bool
    """Nothing left out and the consistency decided."""
    incomplete: tuple[str, ...]
    """Why the answer may be incomplete: a budget, a construct the engines lack."""
    left_out: tuple[str, ...]
    """What the engines read past (outside OWL 2 DL, or beyond them)."""
    procedure: str
    """The procedure that answered, as the engine names it."""


@dataclass(frozen=True, slots=True)
class ShaclResult:
    """One SHACL validation result. Terms are in N-Triples form, IRIs named by text."""

    focus: str | None
    path_iri: str | None
    """Only when the path is one IRI."""
    path_text: str | None
    """Any path by its structure, so equal paths read equal whichever engine wrote them."""
    value: str | None
    component: str | None
    severity: str | None
    """`None` when the result names no IRI as its severity."""
    messages: tuple[str, ...]
    """Sorted."""
    involved_asserted: bool | None
    """Whether the focus-path-value triple is asserted; `None` unless the result has a
    focus, a one-IRI path and a value. An engine leaves it `None`: it is the rules'."""
    focus_is_held: bool
    """The focus is a node only the held vocabularies state something about. An engine
    leaves it `False`: it is the rules'."""


@dataclass(frozen=True, slots=True)
class ShaclReport:
    results: tuple[ShaclResult, ...]
    note: str
    """Empty when one engine ran every shape; otherwise which engine ran what, and why."""


@dataclass(frozen=True, slots=True)
class ShapeSelection:
    """Which node shapes of a shapes graph run: all but `without`, or `only` these. A node
    shape runs with the property shapes it names; a property shape named by a shape left out
    stays where another kept shape names it (DR-3)."""

    only: tuple[str, ...] | None = None
    without: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ShaclRow:
    """One raw result of an engine, and the involved triple (focus, a one-IRI path, value) as
    a line in the run's label space, `None` unless the result has all three."""

    result: ShaclResult
    involved: TripleLine | None


@dataclass(frozen=True, slots=True)
class ShapesRun:
    rows: tuple[ShaclRow, ...]
    note: str
    """Empty when one engine ran every shape; otherwise which engine ran what, and why."""


class NotParsed(Exception):  # noqa: N818 - an answer about the source, not an error
    """The source does not parse; `syntax` is the parser's message."""

    def __init__(self, syntax: str) -> None:
        super().__init__(syntax)
        self.syntax = syntax


class NotConstruct(Exception):  # noqa: N818 - an answer about the query, not an error
    """The query is no CONSTRUCT: `syntax` is the parser's message when it does not parse,
    `None` when it parses as another form."""

    def __init__(self, syntax: str | None) -> None:
        super().__init__(syntax or "not a CONSTRUCT query")
        self.syntax = syntax


class EngineRun(Protocol):
    """One run's store. Used and closed on the thread that opened it."""

    def close(self) -> None: ...

    def load(self, graph: GraphName, source: RdfGraphSource) -> int:
        """`source` parsed into `graph`, beside what it holds, and how many triples `graph`
        holds now; each source's blank nodes its own, its prefixes kept with `graph`.
        `NotParsed` if it does not parse."""
        ...

    def materialise(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        """`graph` holds exactly `lines` from now on, their labels kept."""
        ...

    def add(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        """`graph` holds `lines` too, their labels kept."""
        ...

    def lines(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        """What the graphs hold together, each triple once."""
        ...

    def reason(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        """The OWL 2 RL closure of what the graphs hold together, that input included, each
        triple once. (A run from a kept base would return the change instead: slice-2b.md.)"""
        ...

    def engine_rules(self, graph: GraphName) -> tuple[DerivationRule, ...]:
        """CONSTRUCT rules for what this engine's reasoner leaves out of OWL 2 RL, as `graph`
        declares it (the embedded engine: property chains, prp-spo2); none for a full one."""
        ...

    def construct(self, query: str, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        """A CONSTRUCT query's triples over what the graphs hold together. `NotConstruct`
        when it does not parse or is another form."""
        ...

    def query(
        self, query: str, default: Sequence[GraphName], named: Sequence[GraphName], maximum: int
    ) -> QueryAnswer:
        """A read-only query whose default graph is the merge of `default` and whose named
        graphs are `named`. `INVALID_QUERY` if it does not parse. An answer with more than
        `maximum` solutions or triples is truncated there."""
        ...

    def validate(
        self,
        shapes: GraphName,
        data: GraphName,
        named: Sequence[GraphName],
        selection: ShapeSelection,
    ) -> ShapesRun:
        """The results of the selected node shapes of `shapes` on `data`, whose queries may
        read `named` by `GRAPH`. Raw rows: `involved_asserted` and `focus_is_held` unset."""
        ...

    def turtle(self, graph: GraphName, prefixes_of: GraphName) -> bytes:
        """`graph` as Turtle, with the prefixes the sources loaded into `prefixes_of` bound."""
        ...

    def term(self, text: str) -> str | None:
        """An N-Triples term in the one form this engine's answers print it in (a blank node
        as `_:label`); `None` if `text` does not parse as one term."""
        ...

    def classify(self, graphs: Sequence[GraphName]) -> DlClassification:
        """The OWL 2 DL classification of what the graphs hold together. An engine without an
        OWL 2 DL reasoner raises `PROFILE_UNAVAILABLE`: never an answer from another profile."""
        ...


class RdfEngine(Protocol):
    """One per check engine: opens a store per run. Thread-safe."""

    @property
    def description(self) -> str:
        """The engines and library versions it runs on, for the report's `engine`."""
        ...

    @property
    def profiles(self) -> frozenset[ReasoningProfile]:
        """The OWL 2 profiles it reasons in: `classify` needs OWL 2 DL (ADR-0049 decision 6)."""
        ...

    def open_run(self, budget: RunBudget) -> EngineRun: ...
