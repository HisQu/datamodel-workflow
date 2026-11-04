"""The knowledge store port (K-6): named graphs of extraction results, queried read-only.

The store is the queryable copy of the knowledge data. The record is in MongoDB, so a
store can be deleted and rebuilt from it; exports never read from the store (K-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.kernel.rdf import Iri, Quad


@dataclass(frozen=True, slots=True)
class SolutionTable:
    """The solutions of a SELECT query, each value in N-Triples form or `None` if unbound;
    or the answer of an ASK query as one row with `ask`."""

    variables: tuple[str, ...]
    rows: tuple[tuple[str | None, ...], ...]
    truncated: bool
    """More solutions existed than the limit allowed."""


@dataclass(frozen=True, slots=True)
class ScratchUpdateResult:
    """A diff in the marker graph, evaluated without touching the knowledge store."""

    additions: tuple[Quad, ...]
    deletions: tuple[Quad, ...]
    another_graph_changed: bool
    blank_node_appeared: bool


class KnowledgeGraphStore(Protocol):
    async def scratch_update(
        self, base: Sequence[Quad], graph: Iri, updates: Sequence[str]
    ) -> ScratchUpdateResult:
        """Flatten `base` into `graph` in a fresh memory store and evaluate the updates.

        Network and graph-management operations are refused. Only plain DMW values
        escape the scratch store, which never accesses the persistent store.
        """
        ...

    async def replace_graphs(self, graphs: Mapping[Iri, Sequence[Quad]]) -> None:
        """Make each named graph hold exactly these quads, atomically per call."""
        ...

    async def drop_graphs(self, graphs: Sequence[Iri]) -> None:
        """Remove these named graphs, so the store no longer holds them; one it does not hold
        is no error. An emptied graph (`replace_graphs` with no quads) is still held."""
        ...

    async def missing_graphs(self, graphs: Sequence[Iri]) -> frozenset[Iri]:
        """The graphs among `graphs` the store does not hold."""
        ...

    async def select(
        self, query: str, *, graphs: Sequence[Iri], maximum_solutions: int
    ) -> SolutionTable:
        """Run a read-only SELECT or ASK query over `graphs` only: they form the default
        graph (their union) and the named graphs of the query. `invalid_value` for any
        other query form or a syntax error."""
        ...
