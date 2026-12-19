"""The run dataset port: one check run's graphs, which the check semantics (`engine.py`,
`consistency.py`, `competency_questions.py`, `shapes.py`, `test_data.py`) reach through DMW's
plain values only (nrese-backbone design §2). No library object crosses it: terms are
N-Triples text, graphs are RDF bytes, answers are the value types below.

An adapter (`embedded/`) builds a run's graphs from a `DatasetSpec`, reasons, queries and
validates. A step that cannot finish raises `CheckCannotRun` with the reason the check reports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, Self

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import TracebackType

    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.data.rdf_answers import SolutionTable
    from dmw.kernel.checks import ContextGraph, DerivationRule, InferenceMode, RdfGraphSource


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
    focus, a one-IRI path and a value."""
    focus_is_held: bool
    """The focus is a node only the held vocabularies state something about."""


@dataclass(frozen=True, slots=True)
class ShaclReport:
    results: tuple[ShaclResult, ...]
    note: str
    """Empty when one engine ran every shape; otherwise which engine ran what, and why."""


class RdfDataset(Protocol):
    """One run's graphs, opened by `RdfDatasets.open` and released by `close` (or by leaving
    it as a context manager) on the thread that opened it. Each graph is built when first
    needed; the closure is reasoned on once and fails every later caller the same way."""

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        exception_traceback: TracebackType | None,
    ) -> None: ...

    def close(self) -> None: ...

    @property
    def asserted_triple_count(self) -> int: ...

    @property
    def closure_triple_count(self) -> int | None:
        """`None` until the closure is built."""
        ...

    def query(self, query: str, inference: InferenceMode, maximum: int) -> QueryAnswer:
        """A read-only query on the asserted graph or the closure, by `inference`; the context
        graphs are its named graphs. `INVALID_QUERY` if it does not parse. An answer with more
        than `maximum` solutions or triples is truncated there."""
        ...

    def select_reasoned(self, query: str) -> SolutionTable:
        """A SELECT query on the whole closure, the held vocabularies' axioms included."""
        ...

    def is_asserted(self, triple: str) -> bool:
        """Whether `triple` (one N-Triples triple without its final ` .`, with the blank node
        labels this dataset's answers use) is in the asserted graph."""
        ...

    def validate(
        self, shapes: RdfGraphSource, inference: InferenceMode, recorded_shapes: tuple[str, ...]
    ) -> ShaclReport:
        """The shapes' results: the `recorded_shapes` (DR-3) on the asserted graph, the rest
        in `inference`. `INVALID_SHAPES` if the shapes do not parse, name `SERVICE` in a
        SHACL-SPARQL query, or lack a recorded shape."""
        ...

    def closure_turtle(self) -> bytes:
        """The closure as Turtle with the asserted graph's prefixes."""
        ...

    def derived_n_triples(self, data: Sequence[RdfGraphSource]) -> bytes:
        """The derived graph of `data` (DR-2), as sorted N-Triples."""
        ...

    def described_iris(self, source: RdfGraphSource) -> frozenset[str]:
        """Every IRI `source` names as subject or object, in N-Triples form."""
        ...

    def canonical_term(self, text: str) -> str:
        """An expected answer's term in the form `query` prints it; `INVALID_EXPECTED_RESULT`
        if it is no IRI or literal."""
        ...


class RdfDatasets(Protocol):
    """One per check engine; it keeps what runs share (the held vocabularies)."""

    @property
    def description(self) -> str:
        """The engines and library versions it runs on, for the report's `engine`."""
        ...

    def open(self, spec: DatasetSpec, limits: CheckLimits, budget: RunBudget) -> RdfDataset:
        """The run's graphs; `CheckCannotRun` if a source does not parse or passes `limits`."""
        ...
