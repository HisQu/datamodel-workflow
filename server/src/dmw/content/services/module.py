"""Build project content (module B) from its configuration and the database connection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.corpus.import_input import ImportLimits
from dmw.content.model.segmentation import SegmentationLimits
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.records.mongo import MongoContentRecords
from dmw.content.services.change_sets import ChangeSetService
from dmw.content.services.collection_versions import CollectionVersionService
from dmw.content.services.context import ContentContext
from dmw.content.services.corpora import CorpusService
from dmw.content.services.project_change_sets import ProjectChangeSetService
from dmw.content.services.project_content import ProjectContentService
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.records.ports import ContentRecords
    from dmw.content.versioning.ports import VersionStoreProvider
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.persistence.ports import DatabaseConnection

_MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND = 1000


@dataclass(frozen=True, slots=True)
class ContentModule:
    """The services of project content. Build it with `build_content_module`."""

    corpora: CorpusService
    collection_versions: CollectionVersionService
    change_sets: ChangeSetService
    project_content: ProjectContentService
    project_change_sets: ProjectChangeSetService


def build_content_module(
    settings: ContentSettings, connection: DatabaseConnection, *, check_engine: CheckEngine
) -> ContentModule:
    """The module over pygit2 repositories and MongoDB records, checking change sets with
    `check_engine` (module D's, injected so B never imports D). Does no I/O."""
    provider = Pygit2VersionStoreProvider(
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        committer=CommitterIdentity(name=settings.committer_name, email=settings.committer_email),
        synchronise_writes_to_disk=settings.synchronise_writes_to_disk,
    )
    return build_content_module_from_parts(
        settings,
        provider=provider,
        records=MongoContentRecords(connection),
        check_engine=check_engine,
        now=_utc_now,
    )


def build_content_module_from_parts(
    settings: ContentSettings,
    *,
    provider: VersionStoreProvider,
    records: ContentRecords,
    check_engine: CheckEngine,
    now: Callable[[], datetime],
) -> ContentModule:
    """The module over any adapters, for tests and other compositions."""
    context = ContentContext(
        provider=provider,
        records=records,
        main_branch_name=settings.main_branch_name,
        main_branch=branch_reference(settings.main_branch_name),
        import_limits=ImportLimits(
            maximum_import_bytes=settings.maximum_import_bytes,
            maximum_documents_per_import=settings.maximum_documents_per_import,
            maximum_document_characters=settings.maximum_document_characters,
        ),
        segmentation_limits=SegmentationLimits(
            maximum_segment_depth=settings.maximum_segment_depth,
            maximum_boundary_pattern_length=settings.maximum_boundary_pattern_length,
        ),
        rdf_item_codec=RdfItemCodec(
            syntax=OxigraphRdfSyntax(),
            limits=RdfItemLimits(
                maximum_item_bytes=settings.maximum_item_bytes,
                maximum_item_triples=settings.maximum_item_triples,
            ),
        ),
        check_engine=check_engine,
        maximum_listed_items=settings.maximum_listed_items,
        maximum_edits_per_commit=settings.maximum_edits_per_commit,
        maximum_listed_diff_triples=settings.maximum_listed_diff_triples,
        now=now,
    )
    change_sets = ChangeSetService(context)
    project_content = ProjectContentService(context)
    return ContentModule(
        corpora=CorpusService(context),
        collection_versions=CollectionVersionService(context),
        change_sets=change_sets,
        project_content=project_content,
        project_change_sets=ProjectChangeSetService(
            context, change_sets=change_sets, project_content=project_content
        ),
    )


def _utc_now() -> datetime:
    """Now, at the millisecond precision MongoDB stores, so stored and returned times match."""
    now = datetime.now(UTC)
    return now.replace(
        microsecond=now.microsecond
        // _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
        * _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
    )
