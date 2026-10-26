"""What the knowledge services share: records, the store, the mapping, the IRIs, limits."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.persistence.datasets_mongo import (
    DATASET_VERSIONS_COLLECTION_NAME,
    DATASETS_COLLECTION_NAME,
    EXPORTS_COLLECTION_NAME,
    MongoDatasetRecords,
    MongoDatasetVersionRecords,
    MongoExportRecords,
)
from dmw.data.knowledge.persistence.extractions_mongo import (
    EXTRACTIONS_COLLECTION_NAME,
    MongoExtractionRecords,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.data.knowledge.domain.release_report_budget import ReportLimits
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.data.knowledge.services.release_sources import LateReleaseSources
    from dmw.data.knowledge.store.ports import KnowledgeGraphStore
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True)
class KnowledgeRecords:
    extractions: MongoExtractionRecords
    datasets: MongoDatasetRecords
    versions: MongoDatasetVersionRecords
    exports: MongoExportRecords

    @classmethod
    def on(cls, connection: DatabaseConnection) -> KnowledgeRecords:
        return cls(
            extractions=MongoExtractionRecords(
                connection.document_collection(EXTRACTIONS_COLLECTION_NAME)
            ),
            datasets=MongoDatasetRecords(connection.document_collection(DATASETS_COLLECTION_NAME)),
            versions=MongoDatasetVersionRecords(
                connection.document_collection(DATASET_VERSIONS_COLLECTION_NAME)
            ),
            exports=MongoExportRecords(connection.document_collection(EXPORTS_COLLECTION_NAME)),
        )

    async def ensure_ready(self) -> None:
        await self.extractions.ensure_ready()
        await self.datasets.ensure_ready()
        await self.versions.ensure_ready()
        await self.exports.ensure_ready()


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

    def mapping_for(self, project_id: str) -> ProvenanceMapping:
        return self.project_mappings.get(project_id, self.mapping)
