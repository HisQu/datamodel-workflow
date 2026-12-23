"""M3-9-C7: entry summaries are a disposable cache primed after imports and merges."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from typing import TYPE_CHECKING, final

import pytest

from dmw.content import build_content_module_from_parts
from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetState
from dmw.content.public.corpus import (
    CorpusImportProvenance,
    CorpusImportRequest,
    ImportMode,
    SourceVersionChange,
)
from dmw.content.search.ports import EntryOrder
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_entry_index import SqliteEntryIndex
from dmw.content.search.sqlite_files import CorpusIndexFiles
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads import ThreadsStepCatalogue
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content import ContentModule
    from dmw.content.domain.documents import DocumentListing
    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.refs import CollectionVersionRef

ACTOR = UserId.generate()


@final
class UnwritableEntrySummaries:
    """`CorpusEntryIndex` whose import-time priming fails; selection still works."""

    def __init__(self, entries: SqliteEntryIndex) -> None:
        self._entries = entries

    def index_entries(
        self,
        corpus_version: CollectionVersionRef,  # noqa: ARG002
        documents: Callable[[], Sequence[IndexedDocument]],  # noqa: ARG002
        *,
        superseded: GitObjectId | None = None,  # noqa: ARG002
    ) -> None:
        raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "The fictional index is read-only.")

    def search_entries(
        self,
        corpus_version: CollectionVersionRef,
        documents: Callable[[], Sequence[IndexedDocument]],
        *,
        query: str,
        offset: int,
        limit: int,
        restriction: DocumentRestriction | None = None,
        order: EntryOrder = EntryOrder.CREATION,
    ) -> DocumentListing:
        return self._entries.search_entries(
            corpus_version,
            documents,
            query=query,
            offset=offset,
            limit=limit,
            restriction=restriction,
            order=order,
        )


@pytest.mark.asyncio
async def test_a_failed_priming_neither_fails_a_merge_nor_skips_its_import_listeners(
    settings: DmwSettings,
) -> None:
    # Spec C7: the merge is committed before priming; the source is still marked imported.
    check_engine = build_check_engine(settings.data.checks)
    check_engine.start()
    files = CorpusIndexFiles(settings.content.search_index_directory)
    try:
        content = build_content_module_from_parts(
            settings.content,
            data_volume=DataVolume.of(settings.content),
            provider=version_store_provider(settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=check_engine,
            step_catalogue=ThreadsStepCatalogue(),
            corpus_search=SqliteCorpusSearch(files),
            corpus_entry_index=UnwritableEntrySummaries(SqliteEntryIndex(files)),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
        )
        imported: list[tuple[CollectionId, CollectionId, GitObjectId]] = []

        async def mark_imported(
            source: CollectionId, corpus: CollectionId, commit: GitObjectId
        ) -> None:
            imported.append((source, corpus, commit))

        content.corpus_change_sets.on_source_imported(mark_imported)
        corpus = (
            await content.corpora.create_corpus(
                project_id=ProjectId.generate(),
                name="Invented register",
                segmentation=REGISTER_SEGMENTATION,
                actor=ACTOR,
            )
        ).record.collection_id
        await content.corpora.import_documents(
            corpus_id=corpus,
            request=CorpusImportRequest(
                records=REGISTER_RECORDS[:1], mode=ImportMode.REPLACE_ALL, segmentation=None
            ),
            expected_version=None,
            actor=ACTOR,
        )
        source = CollectionId.generate()
        proposed = await content.corpus_change_sets.propose_import(
            corpus_id=corpus,
            request=CorpusImportRequest(
                records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
            ),
            title="Invented source update",
            actor=ACTOR,
            origin=ChangeSetOrigin(()),
            provenance=CorpusImportProvenance(
                tool="fictional-tool",
                runtime="fictional-runtime",
                environment_digest=None,
                source_files=(),
                import_sha256="sha256:" + "1" * 64,
                mode=ImportMode.REPLACE_ALL,
                source_version=SourceVersionChange(str(source), None, "2" * 40),
            ),
        )
        assert proposed is not None
        merged = await content.corpus_change_sets.merge(
            proposed.record.change_set_id,
            reviewed_head=proposed.head,
            actor=ACTOR,
            reason="Curator checked the fictional documents.",
        )
    finally:
        await check_engine.stop()
    assert merged.record.state is ChangeSetState.MERGED
    assert imported == [(source, corpus, GitObjectId("2" * 40))]


@pytest.mark.asyncio
async def test_chunked_imports_keep_only_the_newest_versions_entries(
    content_module: ContentModule, settings: DmwSettings
) -> None:
    # Spec C7: a seed's chunks prime the latest version, not a copy per superseded chunk.
    corpora = content_module.corpora
    corpus = (
        await corpora.create_corpus(
            project_id=ProjectId.generate(),
            name="Invented register",
            segmentation=REGISTER_SEGMENTATION,
            actor=ACTOR,
        )
    ).record.collection_id
    version = (await corpora.latest_version(corpus)).commit
    for record in REGISTER_RECORDS:
        result = await corpora.import_documents(
            corpus_id=corpus,
            request=CorpusImportRequest(
                records=(record,), mode=ImportMode.UPSERT, segmentation=None
            ),
            expected_version=version,
            actor=ACTOR,
        )
        version = result.version.commit
    index = settings.content.search_index_directory / f"{corpus}.sqlite"
    with closing(sqlite3.connect(index)) as connection:
        primed = connection.execute("SELECT DISTINCT commit_id FROM version_entries").fetchall()
    assert primed == [(str(version),)]
