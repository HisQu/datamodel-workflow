"""What the knowledge services share: records, the store, the mapping, the IRIs, limits."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.data.knowledge.domain.release_report_budget import ReportLimits
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.data.knowledge.persistence.ports import KnowledgeRecords
    from dmw.data.knowledge.services.release_sources import LateReleaseSources
    from dmw.data.knowledge.store.ports import KnowledgeGraphStore


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowledgePolicy:
    """`[data.knowledge]` limits."""

    maximum_listed_extractions: int
    maximum_members_per_version: int
    maximum_package_quads: int
    maximum_query_characters: int
    maximum_query_solutions: int
    report_limits: ReportLimits
    """A release's check report (D4)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowledgeContext:
    records: KnowledgeRecords
    store: KnowledgeGraphStore
    mapping: ProvenanceMapping
    """The mapping in force for new results and versions."""
    project_mappings: dict[str, ProvenanceMapping]
    iris: KnowledgeIris
    policy: KnowledgePolicy
    now: Callable[[], datetime]
    release_sources: LateReleaseSources
    """Module B's model and source graphs for a release, attached once B exists (K-10)."""
    graph_rebuilds: asyncio.Lock = field(default_factory=asyncio.Lock)
    """Held to write a lost result graph back and to erase a result: one never undoes the
    other (F158 part 3, Sol delta S14). One server process holds the store."""

    def mapping_for(self, project_id: str) -> ProvenanceMapping:
        return self.project_mappings.get(project_id, self.mapping)
