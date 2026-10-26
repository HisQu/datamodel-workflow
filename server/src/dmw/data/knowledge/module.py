"""`KnowledgeData`: the data side of module D, wired together (knowledge-data.md)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.companion_admissions.repository import (
    ADMISSIONS_COLLECTION,
    AdmissionRepository,
)
from dmw.data.knowledge.companion_admissions.service import ConnectedApps
from dmw.data.knowledge.domain.release_report_budget import ReportLimits
from dmw.data.knowledge.exporters.directory import DirectoryExporter
from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.mapping import load_provenance_mapping
from dmw.data.knowledge.services.context import KnowledgeContext, KnowledgePolicy, KnowledgeRecords
from dmw.data.knowledge.services.datasets import Datasets
from dmw.data.knowledge.services.exports import Exports
from dmw.data.knowledge.services.extractions import Extractions
from dmw.data.knowledge.services.queries import KnowledgeQueries
from dmw.data.knowledge.services.release_sources import LateReleaseSources
from dmw.data.knowledge.store.oxigraph_store import OxigraphKnowledgeStore
from dmw.kernel.config import GraphStoreTargetSettings

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime
    from pathlib import Path

    from dmw.data.knowledge.exporters.ports import DatasetExporter
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.kernel.config import DataSettings, ExportSettings
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowledgeData:
    """Everything other code may ask of knowledge data. `start` opens the store; call
    `recover` once MongoDB answers, before the first request needs it."""

    extractions: Extractions
    datasets: Datasets
    exports: Exports
    connected_apps: ConnectedApps
    queries: KnowledgeQueries
    iris: KnowledgeIris
    mapping: ProvenanceMapping
    store: OxigraphKnowledgeStore
    records: KnowledgeRecords
    release_sources: LateReleaseSources
    """Attach module B's `ReleaseSources` so releases carry model and source graphs."""

    async def recover(self) -> None:
        """Create the indexes, and fail the exports a stopped server left open."""
        await self.records.ensure_ready()
        await self.connected_apps.recover()
        await self.exports.recover()


def build_knowledge_data(
    settings: DataSettings,
    connection: DatabaseConnection,
    *,
    now: Callable[[], datetime],
    store_directory: Path | None,
) -> KnowledgeData:
    """Build without I/O. `store_directory` `None` keeps the store in memory (tests)."""
    knowledge = settings.knowledge
    mapping = load_provenance_mapping(knowledge.provenance_mapping_file)
    iris = KnowledgeIris(settings.identifiers.iri_base)
    records = KnowledgeRecords.on(connection)
    store = OxigraphKnowledgeStore(store_directory)
    context = KnowledgeContext(
        records=records,
        store=store,
        mapping=mapping,
        project_mappings={
            project_id: load_provenance_mapping(str(file))
            for project_id, file in knowledge.project_provenance_mapping_files.items()
        },
        iris=iris,
        policy=KnowledgePolicy(
            maximum_listed_extractions=knowledge.maximum_listed_extractions,
            maximum_members_per_version=knowledge.maximum_members_per_version,
            maximum_package_quads=knowledge.maximum_package_quads,
            maximum_query_characters=knowledge.maximum_query_characters,
            maximum_query_solutions=knowledge.maximum_query_solutions,
            report_limits=ReportLimits(
                maximum_text_bytes=knowledge.maximum_check_report_text_bytes,
                maximum_report_bytes=knowledge.maximum_check_report_bytes,
                maximum_checks_per_run=settings.checks.maximum_checks_per_run,
                stored_size=connection.stored_size,
            ),
        ),
        now=lambda: _to_milliseconds(now()),
        release_sources=LateReleaseSources(),
    )
    extractions = Extractions(context)
    datasets = Datasets(context)
    return KnowledgeData(
        extractions=extractions,
        datasets=datasets,
        exports=Exports(context, datasets, _exporters(settings.exports)),
        connected_apps=ConnectedApps(
            context,
            datasets,
            AdmissionRepository(connection.document_collection(ADMISSIONS_COLLECTION)),
        ),
        queries=KnowledgeQueries(context, extractions),
        iris=iris,
        mapping=mapping,
        store=store,
        records=records,
        release_sources=context.release_sources,
    )


def _to_milliseconds(moment: datetime) -> datetime:
    """MongoDB keeps milliseconds, so a record reads back exactly as it was written."""
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


def _exporters(settings: ExportSettings) -> dict[str, DatasetExporter]:
    exporters: dict[str, DatasetExporter] = {}
    for target in settings.targets:
        if isinstance(target, GraphStoreTargetSettings):
            exporters[target.id] = GraphStoreExporter(
                target, timeout_seconds=settings.request_timeout_seconds
            )
        else:
            exporters[target.id] = DirectoryExporter(target)
    return exporters
