"""How many accepted extraction results a project holds, and how many of their statements have
complete provenance, as aggregate numbers only. Read-only. Used by `dmw-usage-counts`
(dmw.usage_counts); no fact, text or person leaves here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.curation import CurationState
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.data.knowledge.module import KnowledgeData
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True, kw_only=True)
class AcceptedResultCounts:
    accepted_results: int
    """Extraction results in curation state `accepted` now (`CURATION_STATE_MACHINE`):
    annotation sets and instance data alike."""
    accepted_instance_data_results: int
    accepted_statements: int
    """The statements of the accepted instance-data results (K-9: a statement is the
    assertion graph's unit; an annotation set has none)."""
    statements_with_complete_provenance: int
    """Statements of accepted results whose original encoding resolves
    (`resolve_encoding`): the assertion and provenance graphs rebuilt from the recorded
    facts (Thread, output entry, generation, exact document and model versions) under the
    project's provenance mapping match the digests recorded at acceptance."""
    results_without_resolvable_provenance: int
    """Accepted results whose encoding does not resolve (`configuration_invalid`)."""


async def accepted_result_counts(
    knowledge: KnowledgeData, project_id: ProjectId
) -> AcceptedResultCounts:
    """The project's counts. Reads the records and rebuilds graphs in memory; writes
    nothing and never touches the knowledge store."""
    accepted = await knowledge.records.extractions.list_of_project(
        project_id, state=CurationState.ACCEPTED, limit=None
    )
    statements = 0
    resolved_statements = 0
    unresolved = 0
    for record in accepted:
        count = len(record.facts.instance_data.statements) if record.facts.instance_data else 0
        statements += count
        try:
            knowledge.extractions.graphs(record)
        except DmwError as error:
            if error.code is not ErrorCode.CONFIGURATION_INVALID:
                raise
            unresolved += 1
            continue
        resolved_statements += count
    return AcceptedResultCounts(
        accepted_results=len(accepted),
        accepted_instance_data_results=sum(r.facts.instance_data is not None for r in accepted),
        accepted_statements=statements,
        statements_with_complete_provenance=resolved_statements,
        results_without_resolvable_provenance=unresolved,
    )
