"""Nobody waits for a search index (D-16; the search guide's SG-8; Johannes, 16 Nov: a search
that builds its index when a person searches, "120 Sekunden", is not usable).

A corpus version is prepared in the background; a search of one still being prepared answers
at once that it is, and finds once it is prepared. An installation upgraded from the index
definition before 15 Nov, holding records, is prepared by the server's start, partial words
included, before anyone searches. All data is fictional."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.documents import SearchIndexState
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    SEARCH_INDEX,
    MongoCorpusSearch,
)
from dmw.content.search.mongo_query import SEARCH_INDEX_NAME
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.documents import SearchIndexDefinition
from tests.content.conftest import settings_for
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.search.corpus_search_support import (
    ACTOR,
    PREVIOUS_SEARCH_INDEX_DEFINITION,
    Recorded,
    SearchModule,
    make_corpus,
    require_mongot,
)
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusSearchResult
    from dmw.content.search.ports import SearchedCorpus
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio

AT_ONCE_SECONDS: Final = 5.0
"""Far below the 120 s a search waited before; a search that prepares would not answer."""
SERVES_WITHIN_SECONDS: Final = 120.0


async def _search(
    module: ContentModule, version: CollectionVersionRef, query: str
) -> CorpusSearchResult:
    return await module.corpus_search.search([version], query, segment_type=None, limit=10)


def _keys(result: CorpusSearchResult) -> list[str]:
    return sorted(hit.document_key for hit in result.hits)


def _hold_preparation(
    monkeypatch: pytest.MonkeyPatch, engine: type[SqliteCorpusSearch | MongoCorpusSearch]
) -> asyncio.Event:
    """Holds the engine's preparation until the returned event is set, so a search meets
    its version while it is being prepared, however fast the preparation is."""
    released = asyncio.Event()
    prepare = engine.prepare

    async def held(self: SqliteCorpusSearch | MongoCorpusSearch, corpus: SearchedCorpus) -> None:
        await released.wait()
        await prepare(self, corpus)  # type: ignore[arg-type]

    monkeypatch.setattr(engine, "prepare", held)
    return released


async def test_a_search_answers_at_once_while_its_version_is_being_prepared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_dmw_environment(monkeypatch)
    released = _hold_preparation(monkeypatch, SqliteCorpusSearch)
    async with SearchModule(settings_for(tmp_path), connection=None, recorded=Recorded()) as module:
        corpus = await module.corpora.create_corpus(
            project_id=ProjectId.generate(),
            name="Fictional register",
            segmentation=REGISTER_SEGMENTATION,
            actor=ACTOR,
        )
        imported = await module.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=CorpusImportRequest(
                records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
            ),
            expected_version=None,
            actor=ACTOR,
        )

        async with asyncio.timeout(AT_ONCE_SECONDS):
            waiting = await _search(module, imported.version, "benefice")
            by_key = await _search(module, imported.version, "1/2")
        released.set()
        await module.search_preparation.until_prepared()
        found = await _search(module, imported.version, "benefice")

    assert (waiting.index, waiting.hits, waiting.total) == (SearchIndexState.PREPARING, (), 0)
    # A key needs no full-text index (the entry summaries are prepared at the import).
    assert (by_key.index, _keys(by_key)) == (SearchIndexState.PREPARING, ["1/2"])
    assert (found.index, _keys(found), found.total) == (SearchIndexState.READY, ["1/1"], 1)


async def _serves(documents: DocumentCollection, index: SearchIndexDefinition) -> None:
    async with asyncio.timeout(SERVES_WITHIN_SECONDS):
        while True:  # polled: mongot offers nothing to await
            if await documents.search_index_serves(index):
                return
            await asyncio.sleep(0.05)


@pytest.mark.mongo_integration
async def test_an_index_of_the_previous_definition_is_upgraded_by_the_start_not_by_a_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    records = InMemoryContentRecords()
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(
            settings, connection=connection, recorded=Recorded(), records=records
        ) as before:
            version = await make_corpus(before, REGISTER_RECORDS, REGISTER_SEGMENTATION)
        # The server before 15 Nov: the same records, indexed by the previous definition.
        documents = connection.document_collection(DOCUMENTS_COLLECTION)
        previous = SearchIndexDefinition(
            name=SEARCH_INDEX_NAME, definition=PREVIOUS_SEARCH_INDEX_DEFINITION
        )
        await documents.ensure_search_index(previous)
        await _serves(documents, previous)

        # The deploy: a server with today's definition starts on them. Nobody searches to
        # start the upgrade; a search while it runs answers at once that it is under way.
        released = _hold_preparation(monkeypatch, MongoCorpusSearch)
        async with SearchModule(
            settings, connection=connection, recorded=Recorded(), records=records
        ) as after:
            await after.search_preparation.request_latest()
            async with asyncio.timeout(AT_ONCE_SECONDS):
                during = await _search(after, version, "Fabel")
            released.set()
            await after.search_preparation.until_prepared()
            async with asyncio.timeout(AT_ONCE_SECONDS):
                afterwards = await _search(after, version, "Fabel")
            serves = await documents.search_index_serves(SEARCH_INDEX)

    assert (during.index, during.hits) == (SearchIndexState.PREPARING, ())
    assert serves
    # A word's start finds it: today's definition, which the previous one could not answer.
    assert (afterwards.index, _keys(afterwards)) == (SearchIndexState.READY, ["1/1"])
