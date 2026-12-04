"""Resolve a recorded extraction's encoding without guessing configuration history."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.graphs.instance_assertions import statement_quads
from dmw.data.knowledge.graphs.packages import extraction_graphs
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.data.knowledge.graphs.packages import ExtractionGraphs
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class ResolvedEncoding:
    """Encoding inputs whose reconstructed graphs match the recorded identity."""

    mapping: ProvenanceMapping
    iris: KnowledgeIris
    graphs: ExtractionGraphs
    facts: ExtractionFacts

    def statement(self, number: int, document: VersionRef | None) -> list[Quad]:
        """One statement under this already verified encoding."""
        return statement_quads(self.facts, self.mapping, self.iris, number, document=document)


def resolve_encoding(context: KnowledgeContext, record: ExtractionRecord) -> ResolvedEncoding:
    """Legacy records retain digests, not configuration history. A current candidate
    is resolvable only when both graph digests, mapping version and quad count match.
    Never infer historical terms from a version label or rewrite the record."""
    mapping = context.mapping_for(record.facts.project_id)
    graphs = extraction_graphs(record.facts, mapping, context.iris)
    if graphs.digests(mapping) != record.digests:
        raise DmwError(
            ErrorCode.CONFIGURATION_INVALID,
            "The original encoding context of this extraction result cannot be resolved.",
            details={"resource_kind": "extraction", "extraction": str(record.facts.key)},
        )
    return ResolvedEncoding(mapping, context.iris, graphs, record.facts)
