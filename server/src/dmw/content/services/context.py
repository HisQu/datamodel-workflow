"""What every content service needs, built once by `build_content_module`."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Protocol

from dmw.content.corpus.import_indexes import CorpusImportIndexes
from dmw.content.domain.collections import CollectionKind
from dmw.content.process.discovery.index import ProcessIndexes
from dmw.content.process.graph.cache import ProcessGraphCache
from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.services.change_sets.check_result_cache import CheckResultCache
from dmw.content.services.change_sets.head_checks import HeadCheckFlights
from dmw.content.services.versions.label_indexes import VersionLabelIndexes
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from datetime import datetime

    from dmw.content.conflicts.model import ConflictRules
    from dmw.content.corpus.import_input import ImportLimits
    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.domain.segmentation import SegmentationLimits
    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.search.attached import AttachedData
    from dmw.content.search.ports import CorpusEntryIndex, CorpusSearch
    from dmw.content.services.corpus.version_preparation import SearchPreparation
    from dmw.content.services.process.model_closure import ModelClosure
    from dmw.content.versioning.ports import ReferenceName, VersionStore, VersionStoreProvider
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import CandidateSettings
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import CollectionId, ProjectId, UserId
    from dmw.kernel.instance_iris import InstanceIris


_RESOURCE_KIND_OF_COLLECTION_KIND: Final = {
    CollectionKind.CORPUS: "corpus",
    CollectionKind.PROJECT_CONTENT: "project_content",
    CollectionKind.SOURCE: "source",
    CollectionKind.WORKSPACE: "workspace",
}


class ProjectCurators(Protocol):
    """Who curates what in a project, from accounts (module A), injected so B imports
    nothing of A. The process graph names them (process-governance.md PG-2, PS-12)."""

    async def curators_by_kind(
        self, project_id: ProjectId
    ) -> Mapping[ProjectItemKind, frozenset[UserId]]:
        """Each item kind's kind-wide curators; kinds without one are left out."""
        ...


class RequiredLibraries(Protocol):
    """The libraries every project keeps pinned, from accounts (module A): the DMW library
    once the installation has it (ADR-0037 D2). No edit drops their pins."""

    async def required_libraries(self) -> frozenset[ProjectId]: ...


class _NoRequiredLibraries:
    """For compositions without module A, such as tests of module B alone."""

    async def required_libraries(self) -> frozenset[ProjectId]:
        return frozenset()


NO_REQUIRED_LIBRARIES: Final[RequiredLibraries] = _NoRequiredLibraries()


class RecordedResults(Protocol):
    """What knowledge data (module D) recorded on a project's documents, injected so B
    imports nothing of D: its annotation results and extracted statements, accepted or
    proposed, for the attached-data filters (`search/attached.py`; F88)."""

    async def attached_to_documents(self, project_id: ProjectId) -> Sequence[AttachedData]: ...


class _NoRecordedResults:
    """For compositions without module D, such as tests of module B alone."""

    async def attached_to_documents(self, project_id: ProjectId) -> Sequence[AttachedData]:  # noqa: ARG002 - none recorded
        return ()


NO_RECORDED_RESULTS: Final[RecordedResults] = _NoRecordedResults()


class ModelCores(Protocol):
    """Which DMW process ontology a pinned closure uses where none of its modules is a
    version of it (`model_closure.py`; M-3, F73). Synchronous: it runs in the closure's
    worker thread."""

    def core(self, closure: ModelClosure) -> OntologyCore: ...


class _PackagedCores:
    """The file shipped with the server, for every closure that pins no version of the
    ontology itself."""

    def core(self, closure: ModelClosure) -> OntologyCore:  # noqa: ARG002 - one core for all
        return PACKAGED_CORE


PACKAGED_CORES: Final[ModelCores] = _PackagedCores()


@dataclass(frozen=True, slots=True)
class ContentContext:
    provider: VersionStoreProvider
    records: ContentRecords
    main_branch_name: str
    main_branch: ReferenceName
    import_limits: ImportLimits
    segmentation_limits: SegmentationLimits
    data_volume: DataVolume
    """The installation's data volume: a person's import stops below its floor."""
    item_files: ItemFileCodec
    check_engine: CheckEngine
    step_catalogue: StepCatalogue
    corpus_search: CorpusSearch
    corpus_entry_index: CorpusEntryIndex
    search_preparation: SearchPreparation
    """Prepares corpus versions' search in the background (`version_preparation.py`)."""
    maximum_search_query_characters: int
    maximum_listed_items: int
    maximum_edits_per_commit: int
    maximum_listed_diff_triples: int
    conflict_rules: ConflictRules
    maximum_listed_conflict_findings: int
    possible_duplicate_similarity: float
    maximum_comment_characters: int
    maximum_listed_discussion_entries: int
    candidates: CandidateSettings
    """Candidate proposals' thresholds and field defaults (curation-ui.md CU-6)."""
    instance_iris: InstanceIris
    """IRIs of DMW's instances under `data.identifiers.iri_base` (ADR-0012)."""
    project_curators: ProjectCurators
    now: Callable[[], datetime]
    check_results: CheckResultCache = field(default_factory=CheckResultCache)
    head_checks: HeadCheckFlights = field(default_factory=HeadCheckFlights)
    corpus_import_indexes: CorpusImportIndexes = field(default_factory=CorpusImportIndexes)
    process_indexes: ProcessIndexes = field(default_factory=ProcessIndexes)
    process_graphs: ProcessGraphCache = field(default_factory=ProcessGraphCache)
    version_labels: VersionLabelIndexes = field(default_factory=VersionLabelIndexes)
    """Semantic version labels, derived (ADR-0033, built provisionally)."""
    events: EventBus | None = None
    """Where module B tells others what it recorded (ADR-0026-D4); none in some tests."""
    required_libraries: RequiredLibraries = NO_REQUIRED_LIBRARIES
    recorded_results: RecordedResults = NO_RECORDED_RESULTS
    model_cores: ModelCores = PACKAGED_CORES

    async def collection(
        self, collection_id: CollectionId, kind: CollectionKind | None = None
    ) -> CollectionRecord:
        """The collection's record, or `RESOURCE_NOT_FOUND` (also if it is of another kind)."""
        await self.records.ensure_ready()
        record = await self.records.collections.find(collection_id)
        if record is None or (kind is not None and record.kind is not kind):
            resource_kind = (
                "collection" if kind is None else _RESOURCE_KIND_OF_COLLECTION_KIND[kind]
            )
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"No {resource_kind} has this ID.",
                details={"resource_kind": resource_kind, "collection_id": str(collection_id)},
            )
        return record

    def open_store(self, collection_id: CollectionId) -> VersionStore:
        return self.provider.open(collection_id)

    def checked_page_size(self, limit: int) -> int:
        if not 1 <= limit <= self.maximum_listed_items:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A page holds 1 to {self.maximum_listed_items} entries.",
                details={"setting": "content.maximum_listed_items", "limit": limit},
            )
        return limit


async def in_worker_thread[ResultT](work: Callable[[], ResultT]) -> ResultT:
    """Run blocking Git work off the event loop."""
    return await asyncio.to_thread(work)
