"""The NRESE engine: the port's operations (`ports.py`) on an NRESE server's repositories, called
through `dmw.data.nrese.client`, one run at a time. It holds no check rule: those are
`check_graphs.py`'s and its neighbours'.

- **Two repositories per run.** `store` (reasoning disabled) holds every graph of the run by its
  name and answers every query over what is asserted. `reasoner` (`owl2-rl`) holds the one input
  of the latest `reason`. Both are deleted when the run closes.
- **Printing is Oxigraph's** (`oxigraph_printing.py`), as in the embedded engine. A source is
  parsed here with pyoxigraph, which keeps a literal's lexical form (the embedded engine parses
  with rdflib, which rewrites some typed literals: finding of 19 Dec); NRESE's answers are read
  back and printed as Oxigraph prints them.
- **One label space, by translation.** A source's blank nodes get pyoxigraph's fresh random
  128-bit labels, so a label is this engine's own across runs and server restarts. NRESE gives
  every payload fresh labels of its own (G-4; `preserveNodeId` only on a transaction's removals),
  so each payload also says which run label each of its blank nodes has, in a graph of markers
  that is read once; every answer is printed with the run's labels. Temporary, until NRESE keeps
  a payload's labels. One `reason` input is one payload, so reasoning is unaffected; but a blank
  node two graphs of the store share is two nodes on NRESE, so a query joining them by `GRAPH`
  finds nothing where the embedded engine finds it. That breaks the port's one label space:
  open, until NRESE keeps a payload's labels or the store goes to NRESE as one payload.
- **Reasoning.** NRESE's OWL 2 RL closure includes property chains (prp-spo2), so this engine
  adds no rules of its own. NRESE refuses to hold an inconsistent input (until G-24), so `reason`
  cannot run on one; the reason names NRESE's rule.
- **OWL 2 DL.** `classify` sends what the graphs hold, as one payload without label markers, to
  a third repository (reasoning disabled) and reads its classification; NRESE stops it when the
  call's time is up.
- **SHACL** on NRESE comes in slice 5 (design.md §7). Until then `validate` is not built and the
  engine is never chosen for a run that validates.
"""

from __future__ import annotations

from contextlib import contextmanager
from http import HTTPStatus
from importlib.metadata import version
from typing import TYPE_CHECKING, Final, final
from uuid import uuid4

import pyoxigraph

from dmw.data.checks.dataset.oxigraph_printing import (
    N_TRIPLES,
    bounded,
    n_triples_text,
    term_text,
    value_text,
)
from dmw.data.checks.dataset.ports import (
    RUN_GRAPH_PREFIX,
    AskAnswer,
    DlClassification,
    NotConstruct,
    NotParsed,
    TripleCount,
)
from dmw.data.checks.dataset.triple_lines import is_blank, terms
from dmw.data.checks.outcomes import CheckCannotRun
from dmw.data.nrese.client import (
    N_TRIPLES as N_TRIPLES_MEDIA,
)
from dmw.data.nrese.client import (
    SPARQL_RESULTS_JSON,
    DatasetScope,
    NreseClient,
    NreseReasoning,
    NreseRefusal,
    NreseUnreachable,
)
from dmw.data.rdf_answers import SolutionTable
from dmw.kernel.checks import CannotRunReason, ReasoningProfile

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from dmw.data.checks.dataset.ports import (
        GraphName,
        QueryAnswer,
        ShapeSelection,
        ShapesRun,
        TripleLine,
    )
    from dmw.data.checks.outcomes import RunBudget
    from dmw.kernel.checks import DerivationRule, RdfGraphSource

_EVERYTHING: Final = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"
_ANY_ANSWER: Final = f"{N_TRIPLES_MEDIA}, {SPARQL_RESULTS_JSON}"
_MARKER: Final = f"{RUN_GRAPH_PREFIX}label"
_MARKERS: Final = f"{RUN_GRAPH_PREFIX}labels:"
_NOT_PARSED: Final = frozenset({"bad-request", "plain-text"})
"""A 400's problem types that say a query does not parse (`plain-text`: NRESE's plain profile)."""
_LEAST_CALL_SECONDS: Final = 1.0
_CLOSE_SECONDS: Final = 30.0
"""How long `close` waits for NRESE to delete a run's repositories, also past the run's
deadline."""


@final
class NreseEngine:
    """Thread-safe: each run has its own repositories."""

    __slots__ = ("_build", "_client", "_query_timeout_ms")

    def __init__(self, client: NreseClient, *, build: str, query_timeout_ms: int) -> None:
        """`build`: the server's `/version`, read once by the caller."""
        self._client = client
        self._build = build
        self._query_timeout_ms = query_timeout_ms

    @property
    def description(self) -> str:
        return f"NRESE {self._build} (pyoxigraph {version('pyoxigraph')})"

    @property
    def profiles(self) -> frozenset[ReasoningProfile]:
        return frozenset({ReasoningProfile.OWL_2_RL, ReasoningProfile.OWL_2_DL})

    def open_run(self, budget: RunBudget) -> NreseRun:
        return NreseRun(self._client, budget, self._query_timeout_ms)


class NreseRun:
    def __init__(self, client: NreseClient, budget: RunBudget, query_timeout_ms: int) -> None:
        self._client = client
        self._budget = budget
        self._query_timeout_ms = min(query_timeout_ms, int(budget.maximum_run_seconds * 1000))
        name = f"dmw-check-run-{uuid4().hex}"
        self._store = name
        self._reasoner = f"{name}-reasoner"
        self._classifier = f"{name}-classifier"
        self._created: list[str] = []
        self._prefixes: dict[GraphName, dict[str, str]] = {}
        self._labels: dict[str, str] = {}
        """NRESE's label of a node to the run's, from every payload's markers."""
        self._payloads = 0
        try:
            self._repository(self._store, NreseReasoning.DISABLED)
        except CheckCannotRun:
            self.close()  # a create whose answer was lost may still have made it
            raise

    def close(self) -> None:
        for repository in self._created:
            try:
                self._client.delete_repository(repository, _CLOSE_SECONDS)
            except (NreseRefusal, NreseUnreachable):
                continue  # A server that lost it or went away holds nothing of the run.
        self._created.clear()

    def load(self, graph: GraphName, source: RdfGraphSource) -> int:
        parser = pyoxigraph.parse(
            source.turtle, pyoxigraph.RdfFormat.TURTLE, rename_blank_nodes=True
        )
        try:
            lines = tuple(dict.fromkeys(str(quad.triple) for quad in parser))
        except SyntaxError as error:
            raise NotParsed(str(error)) from error
        self._prefixes.setdefault(graph, {}).update(parser.prefixes)
        self.add(graph, lines)
        with self._answer() as seconds:
            return self._client.size(self._store, graph, seconds)

    def materialise(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        self._put(self._store, graph, lines, replace=True)

    def add(self, graph: GraphName, lines: Iterable[TripleLine]) -> None:
        added = tuple(lines)
        if added:
            self._put(self._store, graph, added, replace=False)

    def lines(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        return self._triples(
            self._store, _EVERYTHING, DatasetScope(infer=False, default_graphs=graphs)
        )

    def reason(self, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        if self._reasoner not in self._created:
            self._repository(self._reasoner, NreseReasoning.OWL_2_RL)
        self._put(self._reasoner, None, self.lines(graphs), replace=True)
        return self._triples(self._reasoner, _EVERYTHING, DatasetScope(infer=True))

    def engine_rules(self, graph: GraphName) -> tuple[DerivationRule, ...]:  # noqa: ARG002
        return ()

    def construct(self, query: str, graphs: Sequence[GraphName]) -> tuple[TripleLine, ...]:
        try:
            body = self._query(
                query,
                DatasetScope(infer=False, default_graphs=graphs),
                CannotRunReason.INFERENCE_TOO_LARGE,  # a derivation rule: a closure step
            )
        except NotParsed as failure:
            raise NotConstruct(failure.syntax) from None
        if _is_results(body):
            raise NotConstruct(None)
        return self._lines(body)

    def query(
        self, query: str, default: Sequence[GraphName], named: Sequence[GraphName], maximum: int
    ) -> QueryAnswer:
        body = self._query(
            query,
            DatasetScope(infer=False, default_graphs=default, named_graphs=named),
            CannotRunReason.RESULT_TOO_LARGE,
        )
        if not _is_results(body):
            triples, truncated = bounded(self._lines(body), maximum)
            return TripleCount(count=len(triples), truncated=truncated)
        answer = pyoxigraph.parse_query_results(body, pyoxigraph.QueryResultsFormat.JSON)
        if isinstance(answer, pyoxigraph.QueryBoolean):
            return AskAnswer(value=bool(answer))
        variables = tuple(variable.value for variable in answer.variables)
        rows, truncated = bounded(
            (tuple(self._ours(solution[v]) for v in variables) for solution in answer), maximum
        )
        return SolutionTable(variables=variables, rows=tuple(rows), truncated=truncated)

    def validate(
        self,
        shapes: GraphName,
        data: GraphName,
        named: Sequence[GraphName],
        selection: ShapeSelection,
    ) -> ShapesRun:
        message = "SHACL on NRESE comes in slice 5 (design.md §7)."
        raise NotImplementedError(message)

    def classify(self, graphs: Sequence[GraphName]) -> DlClassification:
        if self._classifier not in self._created:
            self._repository(self._classifier, NreseReasoning.DISABLED)
        # Without `_put`'s label markers: classification reads every graph, and a marker
        # would make a blank class expression an individual too. Its answer names IRIs only.
        payload = "".join(f"{line} .\n" for line in self.lines(graphs)).encode()
        with self._answer() as seconds:
            self._client.send_statements(self._classifier, payload, replace=True, seconds=seconds)
        with self._answer() as seconds:
            answer = self._client.classification(self._classifier, seconds)
        return DlClassification(
            consistent=answer.consistent,
            unsatisfiable=tuple(answer.unsatisfiable),
            complete=answer.complete,
            incomplete=tuple(answer.incomplete),
            left_out=() if answer.outside_profile is None else tuple(answer.outside_profile.what),
            procedure=answer.engine,
        )

    def turtle(self, graph: GraphName, prefixes_of: GraphName) -> bytes:
        triples = (
            quad.triple
            for quad in pyoxigraph.parse(n_triples_text(self.lines((graph,))), N_TRIPLES)
        )
        written = pyoxigraph.serialize(
            triples, format=pyoxigraph.RdfFormat.TURTLE, prefixes=self._prefixes.get(prefixes_of)
        )
        return b"" if written is None else written

    def term(self, text: str) -> str | None:
        return term_text(text)

    def _repository(self, repository: str, reasoning: NreseReasoning) -> None:
        self._created.append(repository)  # before the call: a lost answer may have made it
        with self._answer() as seconds:
            self._client.create_repository(
                repository, reasoning, query_timeout_ms=self._query_timeout_ms, seconds=seconds
            )

    def _put(
        self,
        repository: str,
        graph: GraphName | None,
        lines: Iterable[TripleLine],
        *,
        replace: bool,
    ) -> None:
        """`lines` into `graph` (the default graph for `None`; with `replace`, all it holds,
        or all the repository holds for `None`), and their blank nodes' run labels learnt."""
        sent = tuple(lines)
        self._payloads += 1
        markers = f"{_MARKERS}{self._payloads}"
        blanks = {term for line in sent for term in terms(line) if is_blank(term)}
        target = "" if graph is None else f" <{graph}>"
        payload = "".join(
            (
                *(f"{line}{target} .\n" for line in sent),
                *(f'{blank} <{_MARKER}> "{blank[2:]}" <{markers}> .\n' for blank in blanks),
            )
        )
        with self._answer() as seconds:
            if replace and graph is not None:
                self._client.remove_graph(repository, graph, seconds)
            self._client.send_statements(
                repository,
                payload.encode(),
                replace=replace and graph is None,
                seconds=seconds,
                preserve_labels=True,  # run-unique labels; NRESE keeps them from v1.5.2
            )
        if blanks:
            self._learn_labels(repository, markers)

    def _learn_labels(self, repository: str, markers: GraphName) -> None:
        query = f"SELECT ?node ?label WHERE {{ GRAPH <{markers}> {{ ?node <{_MARKER}> ?label }} }}"
        with self._answer() as seconds:
            body = self._client.query(
                repository,
                query,
                DatasetScope(infer=False, named_graphs=(markers,)),
                accept=SPARQL_RESULTS_JSON,
                seconds=seconds,
            )
        answer = pyoxigraph.parse_query_results(body, pyoxigraph.QueryResultsFormat.JSON)
        if not isinstance(answer, pyoxigraph.QuerySolutions):
            raise CheckCannotRun(CannotRunReason.ENGINE_FAILED, "NRESE answered no solutions.")
        for solution in answer:
            node, label = solution["node"], solution["label"]
            if isinstance(node, pyoxigraph.BlankNode) and isinstance(label, pyoxigraph.Literal):
                self._labels[node.value] = label.value

    def _ours(self, term: object) -> str | None:
        """An answer's term with the run's label for a blank node NRESE named."""
        if isinstance(term, pyoxigraph.BlankNode):
            return f"_:{self._labels.get(term.value, term.value)}"
        return value_text(term)

    def _lines(self, n_triples: bytes) -> tuple[TripleLine, ...]:
        """An N-Triples answer as lines with the run's labels, markers left out."""
        return tuple(
            dict.fromkeys(
                " ".join(str(self._ours(term)) for term in (q.subject, q.predicate, q.object))
                for q in pyoxigraph.parse(n_triples, N_TRIPLES)
                if q.predicate.value != _MARKER
            )
        )

    def _triples(self, repository: str, query: str, scope: DatasetScope) -> tuple[TripleLine, ...]:
        with self._answer() as seconds:
            body = self._client.query(
                repository, query, scope, accept=N_TRIPLES_MEDIA, seconds=seconds
            )
        return self._lines(body)

    def _query(self, query: str, scope: DatasetScope, too_large: CannotRunReason) -> bytes:
        """A query of the rules' own; `NotParsed` when NRESE says it does not parse, and
        `too_large` when it refuses the query past its memory budget (413)."""
        with self._answer(too_large) as seconds:
            try:
                return self._client.query(
                    self._store, query, scope, accept=_ANY_ANSWER, seconds=seconds
                )
            except NreseRefusal as refusal:
                if refusal.status == HTTPStatus.BAD_REQUEST and refusal.problem in _NOT_PARSED:
                    raise NotParsed(refusal.detail) from None
                raise

    @contextmanager
    def _answer(
        self, too_large: CannotRunReason = CannotRunReason.ENGINE_FAILED
    ) -> Iterator[float]:
        """A call's bound: what is left of the run's time, and at least a second (the rules
        check the deadline between checks, as for the embedded engine); NRESE's refusal or
        silence as the reason the step cannot run."""
        left = self._budget.deadline - self._budget.clock()
        try:
            yield min(max(left, _LEAST_CALL_SECONDS), self._budget.maximum_run_seconds)
        except NreseUnreachable as failure:
            reason = (
                CannotRunReason.TIME_LIMIT_EXCEEDED
                if failure.timed_out
                else CannotRunReason.ENGINE_FAILED
            )
            raise CheckCannotRun(reason, f"NRESE did not answer: {failure}") from None
        except NreseRefusal as refusal:
            raise _cannot_run(refusal, too_large) from None


def _cannot_run(refusal: NreseRefusal, too_large: CannotRunReason) -> CheckCannotRun:
    if refusal.problem == "reasoner-reject":
        return CheckCannotRun(
            CannotRunReason.INVALID_INPUT,
            f"NRESE holds no inconsistent graph yet (G-24), and this one breaks OWL 2 RL rule "
            f"{refusal.rule or 'unnamed'}: {refusal.detail}",
        )
    if refusal.problem == "timeout":
        return CheckCannotRun(CannotRunReason.TIME_LIMIT_EXCEEDED, str(refusal))
    if refusal.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE:
        # The query's memory past NRESE's budget: the same input is refused again.
        return CheckCannotRun(
            too_large, f"NRESE refused the query past its memory budget: {refusal}"
        )
    return CheckCannotRun(CannotRunReason.ENGINE_FAILED, str(refusal))


def _is_results(body: bytes) -> bool:
    """SPARQL results JSON, not N-Triples (which never starts with `{`)."""
    return body.lstrip()[:1] == b"{"
