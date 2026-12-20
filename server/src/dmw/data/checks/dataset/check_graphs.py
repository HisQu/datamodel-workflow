"""The graphs one check run works on, and every rule about them, written once over the engine
port (`ports.py`; ADR-0049 decision 3). The check semantics (`engine.py`, `consistency.py`,
`competency_questions.py`, `shapes.py`, `test_data.py`) reach RDF through this class only.

- **asserted:** every model and data source, loaded into one graph, each source's blank nodes its
  own; the input limit counts it with the held vocabularies and the context graphs.
- **reasoned:** the asserted graph with the held vocabularies, closed (`derivation.py`); the
  consistency checks read the whole of it.
- **closure:** the reasoned graph less what the held vocabularies hold or entail alone; an
  asserted triple stays. Without held vocabularies, all of it. Queries and shapes in OWL 2 RL
  mode read it.
- **held vocabularies** (`CheckRequest.held`, package held-imports): kept by
  `held_graphs.HeldVocabularyCache`; readable by checks as the context graph `HELD_GRAPH_IRI`; a
  shape's finding about a node only they state is dropped (`is_held_node`).
- **context graphs** (checks.md TA-2): named graphs checks may read with `GRAPH <iri>`, never
  checked and never reasoned on.

Each graph is built when first needed. A closure that could not be built fails every later
caller the same way. Leaving the context manager releases the engine's run.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final, Self

from dmw.data.checks.dataset.derivation import closure_lines
from dmw.data.checks.dataset.ports import RUN_GRAPH_PREFIX, NotParsed
from dmw.data.checks.dataset.shapes_rules import validate_shapes
from dmw.data.checks.dataset.triple_lines import (
    is_blank,
    is_iri,
    subject_of,
    terms,
)
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.rdf_answers import SolutionTable
from dmw.kernel.checks import HELD_GRAPH_IRI, CannotRunReason, InferenceMode

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from types import TracebackType

    from dmw.data.checks.dataset.held_graphs import HeldVocabularies
    from dmw.data.checks.dataset.ports import (
        DatasetSpec,
        DlClassification,
        EngineRun,
        GraphName,
        QueryAnswer,
        ShaclReport,
        TripleLine,
    )
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import ContextGraph, RdfGraphSource

ASSERTED_GRAPH_IRI: Final = f"{RUN_GRAPH_PREFIX}asserted"
CLOSURE_GRAPH_IRI: Final = f"{RUN_GRAPH_PREFIX}closure"
REASONED_GRAPH_IRI: Final = f"{RUN_GRAPH_PREFIX}reasoned"
_SCRATCH_GRAPH_IRI: Final = f"{RUN_GRAPH_PREFIX}scratch:"


class CheckGraphs:
    """Use as a context manager: leaving it closes the engine's run."""

    def __init__(
        self,
        run: EngineRun,
        spec: DatasetSpec,
        limits: CheckLimits,
        budget: RunBudget,
        *,
        held: HeldVocabularies | None,
    ) -> None:
        self._run = run
        self.spec = spec
        """What the run's graphs were opened with."""
        self._limits = limits
        self._budget = budget
        self._derivation_rules = spec.derivation_rules
        self._held = held
        self._scratch_count = 0
        self._asserted_lines: frozenset[TripleLine] | None = None
        self._asserted_subjects: frozenset[str] | None = None
        self._reasoned: tuple[TripleLine, ...] | None = None
        self._closure: tuple[TripleLine, ...] | None = None
        self._closure_failure: tuple[CannotRunReason, str] | None = None
        self._loaded: set[GraphName] = set()
        try:
            held_count = 0 if held is None else len(held.lines)
            self._asserted_count = 0
            for source in spec.sources:
                self._asserted_count = load(run, ASSERTED_GRAPH_IRI, source)
                self._require_within_input_limit(self._asserted_count + held_count)
            self._context: list[GraphName] = []
            if held is not None:
                run.materialise(HELD_GRAPH_IRI, held.lines)
                self._context.append(HELD_GRAPH_IRI)
            triple_count = self._asserted_count + held_count
            context_counts: dict[GraphName, int] = {}
            for context_graph in spec.context_graphs:
                _require_usable(context_graph)
                for source in context_graph.sources:
                    before = context_counts.get(context_graph.iri, 0)
                    context_counts[context_graph.iri] = load(run, context_graph.iri, source)
                    triple_count += context_counts[context_graph.iri] - before
                    self._require_within_input_limit(triple_count)
                if context_graph.iri not in self._context:
                    self._context.append(context_graph.iri)
        except BaseException:
            run.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        exception_traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Release the engine's run now, on this thread."""
        self._run.close()

    @property
    def asserted_triple_count(self) -> int:
        return self._asserted_count

    @property
    def closure_triple_count(self) -> int | None:
        return None if self._reasoned is None else len(self._reasoned)

    def query(self, query: str, inference: InferenceMode, maximum: int) -> QueryAnswer:
        """A read-only query on the asserted graph or the closure, by `inference`; the context
        graphs are its named graphs. `INVALID_QUERY` if it does not parse."""
        try:
            return self._run.query(query, (self._graph_for(inference),), self._context, maximum)
        except NotParsed as failure:
            raise CheckCannotRun(
                CannotRunReason.INVALID_QUERY, f"The query does not parse: {failure.syntax}"
            ) from None

    def select_reasoned(self, query: str) -> SolutionTable:
        """A SELECT query on the whole reasoned graph, the held vocabularies' axioms included,
        so a contradiction with them is found."""
        graph = (
            self._staged(REASONED_GRAPH_IRI, self.reasoned)
            if self._held is not None
            else self._graph_for(InferenceMode.OWL_2_RL)
        )
        answer = self._run.query(query, (graph,), (), sys.maxsize)
        if not isinstance(answer, SolutionTable):
            raise CheckCannotRun(
                CannotRunReason.ENGINE_FAILED, "A SELECT query on the closure gave no solutions."
            )
        return answer

    def is_asserted(self, triple: str) -> bool:
        """`triple`: one N-Triples triple without its final ` .`, its blank nodes labelled as
        the run's answers label them (one label space per run, `ports.py`)."""
        return triple in self.asserted_lines()

    def validate(
        self, shapes: RdfGraphSource, inference: InferenceMode, recorded_shapes: tuple[str, ...]
    ) -> ShaclReport:
        """The shapes' results: the `recorded_shapes` (DR-3) on the asserted graph, the rest
        in `inference`. `INVALID_SHAPES` if the shapes do not parse, name `SERVICE` in a
        SHACL-SPARQL query, or lack a recorded shape."""
        return validate_shapes(self, self._run, shapes, inference, recorded_shapes)

    def closure_turtle(self) -> bytes:
        """The closure as Turtle with the asserted graph's prefixes."""
        return self._run.turtle(self._graph_for(InferenceMode.OWL_2_RL), ASSERTED_GRAPH_IRI)

    def derived_n_triples(self, data: Sequence[RdfGraphSource]) -> bytes:
        """The derived graph of `data` (DR-2): the closure's triples that are not asserted,
        about an IRI that `data` describes or only a rule names, never about a term the data
        model describes; as sorted canonical N-Triples (the port's one printing), so equal
        inputs give equal bytes. A triple with a blank node is left out: its label changes with
        every parse, and outside this run nothing names it (extraction data has none, K-9; the
        data model's restrictions do)."""
        described = self.scratch_graph()
        for source in data:
            load(self._run, described, source)
        described_subjects = {subject_of(line) for line in self._run.lines((described,))}
        self._run.materialise(described, ())
        asserted = self.asserted_lines()
        modelled = {subject_of(line) for line in asserted} - described_subjects
        derived = sorted(
            line
            for line in self.closure()
            if is_iri(subject_of(line))
            and not is_blank(terms(line)[2])
            and subject_of(line) not in modelled
            and line not in asserted
        )
        return "".join(f"{line} .\n" for line in derived).encode()

    def described_iris(self, source: RdfGraphSource) -> frozenset[str]:
        """Every IRI `source` names as subject or object, in N-Triples form."""
        graph = self.scratch_graph()
        load(self._run, graph, source)
        described = frozenset(
            term for line in self._run.lines((graph,)) for term in terms(line)[::2] if is_iri(term)
        )
        self._run.materialise(graph, ())
        return described

    def canonical_term(self, text: str) -> str:
        """An expected answer's term in the form `query` prints it; `INVALID_EXPECTED_RESULT`
        if it is no IRI or literal."""
        canonical = self._run.term(text)
        if canonical is None:
            raise CheckCannotRun(
                CannotRunReason.INVALID_EXPECTED_RESULT,
                f"The expected term {text!r} is not an N-Triples IRI or literal: write an IRI in "
                "angle brackets (<https://…>), a literal in quotes.",
            )
        if is_blank(canonical):
            raise CheckCannotRun(
                CannotRunReason.INVALID_EXPECTED_RESULT,
                "An expected result cannot name blank nodes; they have no stable name.",
            )
        return canonical

    def asserted_lines(self) -> frozenset[TripleLine]:
        if self._asserted_lines is None:
            self._asserted_lines = frozenset(self._run.lines((ASSERTED_GRAPH_IRI,)))
        return self._asserted_lines

    def is_held_node(self, node: str) -> bool:
        """Whether only the held vocabularies state something about `node`: no shape of the
        run judges it, whatever target reached it."""
        if self._held is None or node not in self._held.subjects:
            return False
        if self._asserted_subjects is None:
            self._asserted_subjects = frozenset(subject_of(line) for line in self.asserted_lines())
        return node not in self._asserted_subjects

    def graph_for(self, inference: InferenceMode) -> GraphName:
        """The graph checks in `inference` read, built if needed."""
        return self._graph_for(inference)

    @property
    def context(self) -> tuple[GraphName, ...]:
        return tuple(self._context)

    def reasoned(self) -> tuple[TripleLine, ...]:
        """The closure of the checked graphs with the held vocabularies, built on first use. A
        closure that could not be built fails every later caller the same way."""
        if self._closure_failure is not None:
            raise CheckCannotRun(*self._closure_failure)
        if self._reasoned is None:
            self._budget.require_time()
            inputs = (ASSERTED_GRAPH_IRI, HELD_GRAPH_IRI) if self._held else (ASSERTED_GRAPH_IRI,)
            try:
                self._reasoned = closure_lines(
                    self._run, inputs, self._derivation_rules, self._limits, self._budget
                )
            except CheckCannotRun as failure:
                self._closure_failure = (failure.reason, failure.message)
                raise
        return self._reasoned

    def classify(self) -> DlClassification:
        """The OWL 2 DL classification of the checked graphs with the held vocabularies."""
        self._budget.require_time()
        inputs = (ASSERTED_GRAPH_IRI, HELD_GRAPH_IRI) if self._held else (ASSERTED_GRAPH_IRI,)
        return self._run.classify(inputs)

    def closure(self) -> tuple[TripleLine, ...]:
        """`reasoned`, less what the held vocabularies hold or entail alone; an asserted triple
        stays. Without held vocabularies, all of it."""
        if self._closure is None:
            reasoned = self.reasoned()
            if self._held is None:
                self._closure = reasoned
            else:
                theirs, asserted = self._held.closure, self.asserted_lines()
                self._closure = tuple(t for t in reasoned if t not in theirs or t in asserted)
        return self._closure

    def _graph_for(self, inference: InferenceMode) -> GraphName:
        if inference is InferenceMode.NONE:
            return ASSERTED_GRAPH_IRI
        return self._staged(CLOSURE_GRAPH_IRI, self.closure)

    def _staged(self, graph: GraphName, lines: Callable[[], tuple[TripleLine, ...]]) -> GraphName:
        if graph not in self._loaded:
            self._run.materialise(graph, lines())
            self._loaded.add(graph)
        return graph

    def scratch_graph(self) -> GraphName:
        """A graph name of its own in this run, for a source read on the side."""
        self._scratch_count += 1
        return f"{_SCRATCH_GRAPH_IRI}{self._scratch_count}"

    def _require_within_input_limit(self, triple_count: int) -> None:
        if triple_count > self._limits.maximum_input_triples:
            raise CheckCannotRun(
                CannotRunReason.INPUT_TOO_LARGE,
                "The data model, instance data and context graphs hold more than "
                f"{self._limits.maximum_input_triples} triples "
                "(data.checks.maximum_input_triples).",
            )


def load(run: EngineRun, graph: GraphName, source: RdfGraphSource) -> int:
    """`source` into `graph`, and how many triples `graph` holds now; `INVALID_INPUT` if it does
    not parse."""
    try:
        return run.load(graph, source)
    except NotParsed as failure:
        raise CheckCannotRun(
            CannotRunReason.INVALID_INPUT,
            f"The graph {source.name} does not parse: {failure.syntax}",
        ) from None


def _require_usable(context_graph: ContextGraph) -> None:
    if context_graph.iri == HELD_GRAPH_IRI:
        raise CheckCannotRun(
            CannotRunReason.INVALID_INPUT,
            f"The context graph name {HELD_GRAPH_IRI} is the held vocabularies'.",
        )
    if context_graph.iri.startswith(RUN_GRAPH_PREFIX):
        raise CheckCannotRun(
            CannotRunReason.INVALID_INPUT,
            f"The context graph name {context_graph.iri} is a check run's own "
            f"({RUN_GRAPH_PREFIX}…).",
        )
    if context_graph.problem is not None:
        raise CheckCannotRun(
            CannotRunReason.INVALID_INPUT,
            f"The context graph {context_graph.iri} cannot be built: {context_graph.problem}",
        )
