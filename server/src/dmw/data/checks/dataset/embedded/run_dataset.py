"""The embedded adapter's `RdfDataset`: a run's `CheckGraphs` with the port's operations.

Queries run read-only (`query`, never `update`) on the run's in-memory Oxigraph store, and
their solutions are read one by one, up to the limit. Every answer leaves as N-Triples text
and DMW's value types; no pyoxigraph or rdflib object does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyoxigraph
from rdflib import URIRef

from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs, parse_turtle_graph
from dmw.data.checks.dataset.embedded.shapes_validation import validate_shapes
from dmw.data.checks.dataset.ports import AskAnswer, TripleCount
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.rdf_answers import SolutionTable
from dmw.kernel.checks import CannotRunReason

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.data.checks.dataset.embedded.check_graphs import HeldVocabularies
    from dmw.data.checks.dataset.embedded.shacl.validators import ShaclValidator
    from dmw.data.checks.dataset.ports import DatasetSpec, QueryAnswer, ShaclReport
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.checks import InferenceMode, RdfGraphSource

_PROBE_SUBJECT: Final = "<urn:dmw:check-run:probe>"


class EmbeddedDataset(CheckGraphs):
    def __init__(
        self,
        spec: DatasetSpec,
        limits: CheckLimits,
        budget: RunBudget,
        *,
        held: HeldVocabularies | None,
        validator: ShaclValidator,
    ) -> None:
        super().__init__(
            spec.sources, limits, budget, spec.context_graphs, spec.derivation_rules, held=held
        )
        self._validator = validator

    @property
    def asserted_triple_count(self) -> int:
        return len(self.asserted)

    def query(self, query: str, inference: InferenceMode, maximum: int) -> QueryAnswer:
        default_graph = self.sparql_graphs(inference)
        try:
            answer = self.sparql_store().query(
                query, default_graph=default_graph, named_graphs=self.context_graph_nodes()
            )
        except SyntaxError as error:
            raise CheckCannotRun(
                CannotRunReason.INVALID_QUERY, f"The query does not parse: {error}"
            ) from error
        if isinstance(answer, pyoxigraph.QueryBoolean):
            return AskAnswer(value=bool(answer))
        if isinstance(answer, pyoxigraph.QuerySolutions):
            variables = tuple(variable.value for variable in answer.variables)
            rows, truncated = _bounded(
                (tuple(_text(solution[variable]) for variable in variables) for solution in answer),
                maximum,
            )
            return SolutionTable(variables=variables, rows=tuple(rows), truncated=truncated)
        triples, truncated = _bounded((str(triple) for triple in answer), maximum)
        return TripleCount(count=len(triples), truncated=truncated)

    def select_reasoned(self, query: str) -> SolutionTable:
        solutions = self.sparql_store().query(query, default_graph=self.reasoning_graphs())
        if not isinstance(solutions, pyoxigraph.QuerySolutions):
            raise CheckCannotRun(
                CannotRunReason.ENGINE_FAILED, "A SELECT query on the closure gave no solutions."
            )
        variables = tuple(variable.value for variable in solutions.variables)
        rows = tuple(
            tuple(_text(solution[variable]) for variable in variables) for solution in solutions
        )
        return SolutionTable(variables=variables, rows=rows, truncated=False)

    def validate(
        self, shapes: RdfGraphSource, inference: InferenceMode, recorded_shapes: tuple[str, ...]
    ) -> ShaclReport:
        return validate_shapes(self, self._validator, shapes, inference, recorded_shapes)

    def described_iris(self, source: RdfGraphSource) -> frozenset[str]:
        graph = parse_turtle_graph(source)
        return frozenset(
            node.n3()
            for triple in graph
            for node in (triple[0], triple[2])
            if isinstance(node, URIRef)
        )

    def canonical_term(self, text: str) -> str:
        """The one N-Triples form Oxigraph prints, so equal terms compare equal however they
        were written."""
        try:
            (quad,) = pyoxigraph.parse(
                f"{_PROBE_SUBJECT} {_PROBE_SUBJECT} {text} .", pyoxigraph.RdfFormat.N_TRIPLES
            )
        except (SyntaxError, ValueError) as error:
            raise CheckCannotRun(
                CannotRunReason.INVALID_EXPECTED_RESULT,
                f"The expected term {text!r} is not an N-Triples IRI or literal: write an IRI in "
                "angle brackets (<https://…>), a literal in quotes.",
            ) from error
        if isinstance(quad.object, pyoxigraph.BlankNode):
            raise CheckCannotRun(
                CannotRunReason.INVALID_EXPECTED_RESULT,
                "An expected result cannot name blank nodes; they have no stable name.",
            )
        return str(quad.object)


def _bounded[ValueT](values: Iterable[ValueT], maximum: int) -> tuple[list[ValueT], bool]:
    """At most `maximum` values, and whether more were left."""
    collected: list[ValueT] = []
    for value in values:
        if len(collected) >= maximum:
            return collected, True
        collected.append(value)
    return collected, False


def _text(term: object) -> str | None:
    return None if term is None else str(term)
