"""Frozen service and source owners supplied to the thread HTTP composition."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from ..connections.usage_models import ResourceUsagePolicy
from ..corpus.config import CorpusPolicy
from ..generation.context import PreparedRun
from datamodel_workflow.core.text_references import DocumentRef
from ..threads.cq.catalogue import CatalogueReader
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from ..threads.commands import StartAnnotation
from .thread_extraction import (
    CandidateFactory,
    PrepareExtraction,
    ReleasedPrepare,
    SavedCandidateFactory,
)
from .thread_modelling import PrepareModel
from .extraction_releases import PublishedPrepare


@dataclass(frozen=True)
class ThreadServices:
    service_factory: Callable[[], Awaitable[ThreadService]]
    check_branch: Callable[[str], Awaitable[None]]
    corpus_policy: CorpusPolicy | Callable[[str], bool] | None = None
    check_frozen_sources: CheckFrozenSources | None = None
    catalogue_reader: CatalogueReader | None = None
    usage_policy: ResourceUsagePolicy | None = None


@dataclass(frozen=True)
class ThreadPreparations:
    annotation: Callable[[StartAnnotation, ThreadScope], Awaitable[PreparedRun]]
    modelling: PrepareModel | None = None


@dataclass(frozen=True)
class ExtractionPreparations:
    candidate: CandidateFactory | None = None
    saved_candidate: SavedCandidateFactory | None = None
    run: PrepareExtraction | None = None
    released: ReleasedPrepare | None = None
    published: PublishedPrepare | None = None


@dataclass(frozen=True)
class ThreadSources:
    corpus_id: str = "rg"
    load_documents: (
        Callable[[list[str], ThreadScope], Awaitable[tuple[DocumentRef, ...]]] | None
    ) = None
    normalize_document_id: Callable[[str], str] | None = None
