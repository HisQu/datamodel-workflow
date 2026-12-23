"""`KnowledgeData`: the data side of module D, wired together (knowledge-data.md)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.companion_admissions.service import ConnectedApps
from dmw.data.knowledge.domain.release_report_budget import ReportLimits
from dmw.data.knowledge.domain.values import recorded_time
from dmw.data.knowledge.exporters.directory import DirectoryExporter
from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.data.knowledge.exporters.graph_store_client import GraphStoreClient
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.mapping import load_provenance_mapping
from dmw.data.knowledge.persistence.mongo import MongoKnowledgeRecords
from dmw.data.knowledge.researchspace.compose_runtime import ComposeResearchSpaceRuntime
from dmw.data.knowledge.researchspace.service import ResearchSpaceParts, ResearchSpacePublishing
from dmw.data.knowledge.researchspace.tool_configurator import ToolConfigurator
from dmw.data.knowledge.services.accepted_data import AcceptedData
from dmw.data.knowledge.services.context import KnowledgeContext, KnowledgePolicy
from dmw.data.knowledge.services.datasets import Datasets
from dmw.data.knowledge.services.exports import Exports
from dmw.data.knowledge.services.extractions import Extractions
from dmw.data.knowledge.services.publications import DatasetPublications
from dmw.data.knowledge.services.queries import KnowledgeQueries
from dmw.data.knowledge.services.reading_round_reruns import RoundReruns
from dmw.data.knowledge.services.reading_rounds import ReadingRounds
from dmw.data.knowledge.services.release_sources import LateReleaseSources
from dmw.data.knowledge.services.releases import Releases
from dmw.data.knowledge.services.result_erasure import ResultErasure
from dmw.data.knowledge.store.oxigraph_store import OxigraphKnowledgeStore
from dmw.kernel.config import GraphStoreTargetSettings

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime
    from pathlib import Path

    from dmw.data.knowledge.exporters.ports import DatasetExporter
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.data.knowledge.persistence.ports import KnowledgeRecords
    from dmw.data.knowledge.researchspace.ports import (
        ResearchSpaceConfigurator,
        ResearchSpaceRuntime,
    )
    from dmw.kernel.config import DataSettings, ExportSettings
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowledgeData:
    """Everything other code may ask of knowledge data. `start` opens the store; call
    `recover` once MongoDB answers, before the first request needs it."""

    extractions: Extractions
    accepted_data: AcceptedData
    reading_rounds: ReadingRounds
    round_reruns: RoundReruns
    """Validation studies: blind per-statement verdicts beside the results."""
    datasets: Datasets
    publications: DatasetPublications
    """The DCAT catalogue and the nanopublication export of a dataset's versions."""
    releases: Releases
    exports: Exports
    researchspace: ResearchSpacePublishing
    connected_apps: ConnectedApps
    queries: KnowledgeQueries
    result_erasure: ResultErasure
    """The results a set of Runs recorded, for their erasure (module C's `run_erasure`)."""
    iris: KnowledgeIris
    mapping: ProvenanceMapping
    store: OxigraphKnowledgeStore
    records: KnowledgeRecords
    release_sources: LateReleaseSources
    """Attach module B's `ReleaseSources` so releases carry model and source graphs."""

    async def recover(self) -> None:
        """Create the indexes, upgrade stored reading rounds, and fail the exports a stopped
        server left open."""
        await self.records.ensure_ready()
        await self.records.reading_rounds.upgrade_stored()
        await self.connected_apps.recover()
        await self.exports.recover()
        await self.researchspace.recover()


def build_knowledge_data(
    settings: DataSettings,
    connection: DatabaseConnection,
    *,
    now: Callable[[], datetime],
    store_directory: Path | None,
    researchspace_adapters: tuple[ResearchSpaceConfigurator, ResearchSpaceRuntime] | None = None,
) -> KnowledgeData:
    """Build without I/O. `store_directory` `None` keeps the store in memory (tests);
    `researchspace_adapters` replace the tool and Compose adapters (tests)."""
    knowledge = settings.knowledge
    mapping = load_provenance_mapping(knowledge.provenance_mapping_file)
    iris = KnowledgeIris(settings.identifiers.iri_base)
    records = MongoKnowledgeRecords(connection)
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
                report_size=records.report_size,
            ),
        ),
        now=lambda: recorded_time(now()),
        release_sources=LateReleaseSources(),
    )
    extractions = Extractions(context)
    accepted_data = AcceptedData(context, extractions)
    datasets = Datasets(context)
    exporters = _exporters(settings.exports)
    exports = Exports(context, datasets, exporters)
    researchspace = settings.researchspace
    researchspace_store = next(
        (
            GraphStoreClient(target, timeout_seconds=settings.exports.request_timeout_seconds)
            for target in settings.exports.targets
            if isinstance(target, GraphStoreTargetSettings)
            and target.id == researchspace.export_target
        ),
        None,
    )
    configurator, runtime = researchspace_adapters or (
        ToolConfigurator(researchspace),
        ComposeResearchSpaceRuntime(researchspace, researchspace_store),
    )
    researchspace_publishing = ResearchSpacePublishing(
        context,
        datasets,
        exports,
        ResearchSpaceParts(
            settings=researchspace,
            configurator=configurator,
            runtime=runtime,
        ),
    )
    return KnowledgeData(
        extractions=extractions,
        accepted_data=accepted_data,
        reading_rounds=ReadingRounds(context, accepted_data),
        round_reruns=RoundReruns(context),
        datasets=datasets,
        publications=DatasetPublications(context, datasets),
        releases=Releases(datasets, researchspace_publishing),
        exports=exports,
        researchspace=researchspace_publishing,
        connected_apps=ConnectedApps(context, datasets),
        queries=KnowledgeQueries(context, extractions),
        result_erasure=ResultErasure(context),
        iris=iris,
        mapping=mapping,
        store=store,
        records=records,
        release_sources=context.release_sources,
    )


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
