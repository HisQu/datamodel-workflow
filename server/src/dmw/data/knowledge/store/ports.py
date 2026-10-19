"""The knowledge store port (K-6): named graphs of extraction results, queried read-only.

The store is the queryable copy of the knowledge data. The record is in MongoDB, so a
store can be deleted and rebuilt from it; exports never read from the store (K-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.graphs.rdf import Iri, Quad


@dataclass(frozen=True, slots=True)
class SolutionTable:
    """The solutions of a SELECT query, each value in N-Triples form or `None` if unbound;
    or the answer of an ASK query as one row with `ask`."""

    variables: tuple[str, ...]
    rows: tuple[tuple[str | None, ...], ...]
    truncated: bool
    """More solutions existed than the limit allowed."""


class KnowledgeGraphStore(Protocol):
    async def replace_graphs(self, graphs: Mapping[Iri, Sequence[Quad]]) -> None:
        """Make each named graph hold exactly these quads, atomically per call."""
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
