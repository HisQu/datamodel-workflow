"""Which instance-data results use a term (the Data model's term lens, K-6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.rdf import Iri, term_text

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class TermUse:
    """How one instance-data result uses a term."""

    record: ExtractionRecord
    individuals: int
    """Individuals typed with the term (`rdf:type`)."""
    statements: int
    """Triples whose predicate is the term."""


async def uses_of_term(
    context: KnowledgeContext,
    project_id: ProjectId,
    term: Iri,
    ensure_in_store: Callable[[Sequence[ExtractionRecord]], Awaitable[None]],
) -> list[TermUse]:
    """The instance-data results that use `term`: individuals typed with it as a class, and
    statements with it as a property. One query over the store's assertion graphs (K-6), so a
    class and a property are read alike; each result keeps its state from its record."""
    records = await context.records.extractions.list_of_project(
        project_id, state=None, limit=None, instance_data_only=True
    )
    await ensure_in_store(records)
    by_graph = {context.iris.extraction(record.facts.key): record for record in records}
    iri = term_text(term)
    table = await context.store.select(
        "SELECT ?g (COUNT(DISTINCT ?typed) AS ?individuals) (COUNT(?used) AS ?statements) "
        f"WHERE {{ GRAPH ?g {{ {{ ?typed a {iri} }} UNION {{ ?used {iri} ?value }} }} }} "
        "GROUP BY ?g",
        graphs=list(by_graph),
        maximum_solutions=context.policy.maximum_listed_extractions,
    )
    uses = [
        TermUse(
            record=by_graph[Iri(graph[1:-1])],
            individuals=_count(individuals),
            statements=_count(statements),
        )
        for graph, individuals, statements in table.rows
        if graph is not None and Iri(graph[1:-1]) in by_graph
    ]
    return sorted(uses, key=lambda use: use.record.recorded_at, reverse=True)


def _count(value: str | None) -> int:
    """An aggregate's value, as the store writes it: `"3"^^<xsd:integer>`."""
    return 0 if value is None else int(value.split('"')[1])
