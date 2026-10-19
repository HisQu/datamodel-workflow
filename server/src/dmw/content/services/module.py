"""Build project content (module B) from its configuration and the database connection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.content.corpus.import_input import ImportLimits
from dmw.content.model.segmentation import SegmentationLimits
from dmw.content.records.mongo import MongoContentRecords
from dmw.content.services.change_sets import ChangeSetService
from dmw.content.services.collection_versions import CollectionVersionService
from dmw.content.services.context import ContentContext
from dmw.content.services.corpora import CorpusService
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.repository_layout import branch_reference

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.records.ports import ContentRecords
    from dmw.content.versioning.ports import VersionStoreProvider
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.persistence.ports import DatabaseConnection

_MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND = 1000


@dataclass(frozen=True, slots=True)
class ContentModule:
    """The services of project content. Build it with `build_content_module`."""

    corpora: CorpusService
    collection_versions: CollectionVersionService
    change_sets: ChangeSetService


def build_content_module(
    settings: ContentSettings, connection: DatabaseConnection
) -> ContentModule:
    """The module over pygit2 repositories and MongoDB records. Does no I/O."""
    provider = Pygit2VersionStoreProvider(
        root_directory=settings.repositories_root_directory,
        main_branch_name=settings.main_branch_name,
        committer=CommitterIdentity(name=settings.committer_name, email=settings.committer_email),
        synchronise_writes_to_disk=settings.synchronise_writes_to_disk,
    )
    return build_content_module_from_parts(
        settings, provider=provider, records=MongoContentRecords(connection), now=_utc_now
    )


def build_content_module_from_parts(
    settings: ContentSettings,
    *,
    provider: VersionStoreProvider,
    records: ContentRecords,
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
        maximum_listed_items=settings.maximum_listed_items,
        now=now,
    )
    return ContentModule(
        corpora=CorpusService(context),
        collection_versions=CollectionVersionService(context),
        change_sets=ChangeSetService(context),
    )


def _utc_now() -> datetime:
    """Now, at the millisecond precision MongoDB stores, so stored and returned times match."""
    now = datetime.now(UTC)
    return now.replace(
        microsecond=now.microsecond
        // _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
        * _MONGO_DATETIME_MICROSECONDS_PER_MILLISECOND
    )
