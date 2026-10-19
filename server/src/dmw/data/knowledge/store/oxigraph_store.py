"""`KnowledgeGraphStore` on pyoxigraph's on-disk `Store` (K-6).

The store and every pyoxigraph object live on one thread of their own (`NativeThreads`),
between `start` and `stop`; only DMW's plain values leave it. Graphs are written by one
SPARQL update per call, which Oxigraph applies as one transaction, so a crash never leaves
a graph half replaced.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, final

import pyoxigraph

from dmw.data.knowledge.graphs.rdf import canonical_n_triples
from dmw.data.knowledge.store.ports import SolutionTable
from dmw.data.native_threads import NativeThreads
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from dmw.data.knowledge.graphs.rdf import Iri, Quad
    from dmw.data.native_threads import NativeThreadsState

KNOWLEDGE_STORE_COMPONENT: Final = "knowledge-store"
_SERVICE_PATTERN: Final = re.compile(r"\bSERVICE\b", re.IGNORECASE)


@final
class OxigraphKnowledgeStore:
    """`directory` holds the store; `None` keeps it in memory (tests only)."""

    __slots__ = ("_directory", "_store", "_threads")

    def __init__(self, directory: Path | None) -> None:
        self._directory = directory
        self._threads = NativeThreads(1, component=KNOWLEDGE_STORE_COMPONENT)
        self._store: pyoxigraph.Store | None = None

    @property
    def state(self) -> NativeThreadsState:
        return self._threads.state

    async def start(self) -> None:
        self._threads.start()
        await self._threads.run(self._open)

    async def stop(self) -> None:
        if self._store is not None:
            await self._threads.run(self._close)
        await self._threads.stop()

    async def replace_graphs(self, graphs: Mapping[Iri, Sequence[Quad]]) -> None:
        if not graphs:
            return
        operations: list[str] = []
        inserts: list[str] = []
        for graph, quads in sorted(graphs.items()):
            operations.append(f"DROP SILENT GRAPH <{graph.value}> ;\nCREATE GRAPH <{graph.value}>")
            if quads:
                triples = canonical_n_triples(quads).decode()
                inserts.append(f"GRAPH <{graph.value}> {{\n{triples}}}")
        update = " ;\n".join(operations)
        if inserts:
            update += " ;\nINSERT DATA {\n" + "\n".join(inserts) + "\n}"
        await self._threads.run(lambda: self._opened().update(update))

    async def missing_graphs(self, graphs: Sequence[Iri]) -> frozenset[Iri]:
        def missing() -> frozenset[Iri]:
            store = self._opened()
            return frozenset(
                graph
                for graph in graphs
                if not store.contains_named_graph(pyoxigraph.NamedNode(graph.value))
            )

        return await self._threads.run(missing)

    async def select(
        self, query: str, *, graphs: Sequence[Iri], maximum_solutions: int
    ) -> SolutionTable:
        if _SERVICE_PATTERN.search(query) is not None:
            message = "Queries over knowledge data may not call other services."
            raise _query_invalid(message)
        if not graphs:
            return SolutionTable(variables=(), rows=(), truncated=False)
        names = [graph.value for graph in graphs]
        return await self._threads.run(lambda: self._select(query, names, maximum_solutions))

    def _open(self) -> None:
        if self._directory is None:
            self._store = pyoxigraph.Store()
        else:
            self._directory.mkdir(parents=True, exist_ok=True)
            self._store = pyoxigraph.Store(str(self._directory))

    def _close(self) -> None:
        store, self._store = self._store, None
        if store is not None and self._directory is not None:
            store.flush()
        del store

    def _opened(self) -> pyoxigraph.Store:
        if self._store is None:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The knowledge store is not open.",
                details={"dependency": "knowledge_store"},
            )
        return self._store

    def _select(self, query: str, names: list[str], maximum_solutions: int) -> SolutionTable:
        nodes: list[pyoxigraph.NamedNode | pyoxigraph.BlankNode] = [
            pyoxigraph.NamedNode(name) for name in names
        ]
        try:
            answer = self._opened().query(query, default_graph=list(nodes), named_graphs=nodes)
        except SyntaxError as error:
            message = f"The query is not valid SPARQL: {error}"
            raise _query_invalid(message) from None
        if isinstance(answer, pyoxigraph.QueryBoolean):
            return SolutionTable(
                variables=("ask",), rows=((str(bool(answer)).lower(),),), truncated=False
            )
        if not isinstance(answer, pyoxigraph.QuerySolutions):
            message = "Only SELECT and ASK queries are answered here."
            raise _query_invalid(message)
        variables = tuple(variable.value for variable in answer.variables)
        rows: list[tuple[str | None, ...]] = []
        for solution in answer:
            if len(rows) == maximum_solutions:
                return SolutionTable(variables=variables, rows=tuple(rows), truncated=True)
            rows.append(
                tuple(
                    str(value) if (value := solution[variable]) is not None else None
                    for variable in variables
                )
            )
        return SolutionTable(variables=variables, rows=tuple(rows), truncated=False)


def _query_invalid(message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "query"})
