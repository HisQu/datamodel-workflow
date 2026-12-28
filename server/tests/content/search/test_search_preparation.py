"""Nobody waits for a search index (D-16; the search guide's SG-8; Johannes, 16 Nov: a search
that builds its index when a person searches, "120 Sekunden", is not usable).

A corpus version is prepared in the background; a search of one still being prepared answers
at once that it is, and finds once it is prepared. An installation upgraded from the index
definition before 15 Nov, holding records, is prepared by the server's start, partial words
included, before anyone searches. All data is fictional."""

from __future__ import annotations

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.application import prepare_search_in_background
from dmw.content.domain.documents import SearchIndexState
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    SEARCH_INDEX,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.content.search.mongo_query import PROJECTION_FORMAT, SEARCH_INDEX_NAME
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.content.search.sqlite_files import CorpusIndexFiles, table_names
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.persistence.documents import SearchIndexDefinition
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.content.conftest import settings_for
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.search.corpus_search_support import (
    ACTOR,
    PREPARED_WITHIN_SECONDS,
    PREVIOUS_SEARCH_INDEX_DEFINITION,
    Recorded,
    SearchModule,
    make_corpus,
    require_mongot,
)
from tests.content.search.search_behaviour import (
    behaviour_attached,
    behaviour_records,
    behaviour_segmentation,
)
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusSearchResult
    from dmw.content.search.ports import SearchedCorpus
    from dmw.kernel.persistence.documents import DocumentCollection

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


@dataclass(frozen=True, slots=True)
class _Held:
    """The engine's preparations, held until `released`; `started` once one began."""

    started: asyncio.Event = field(default_factory=asyncio.Event)
    released: asyncio.Event = field(default_factory=asyncio.Event)


def _hold_preparation(
    monkeypatch: pytest.MonkeyPatch, engine: type[SqliteCorpusSearch | MongoCorpusSearch]
) -> _Held:
    """Holds the engine's preparation, so a search meets its version while it is being
    prepared, however fast the preparation is."""
    held = _Held()
    prepare = engine.prepare

    async def holding(self: SqliteCorpusSearch | MongoCorpusSearch, corpus: SearchedCorpus) -> None:
        held.started.set()
        await held.released.wait()
        await prepare(self, corpus)  # type: ignore[arg-type]

    monkeypatch.setattr(engine, "prepare", holding)
    return held


async def test_a_search_answers_at_once_while_its_version_is_being_prepared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_dmw_environment(monkeypatch)
    held = _hold_preparation(monkeypatch, SqliteCorpusSearch)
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

        try:
            async with asyncio.timeout(AT_ONCE_SECONDS):
                waiting = await _search(module, imported.version, "benefice")
                by_key = await _search(module, imported.version, "1/2")
        finally:
            held.released.set()
        await module.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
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
        held = _hold_preparation(monkeypatch, MongoCorpusSearch)
        async with SearchModule(
            settings, connection=connection, recorded=Recorded(), records=records
        ) as after:
            try:
                # What the application's start runs (its lifespan); no search yet.
                await prepare_search_in_background(after, asyncio.Event())
                async with asyncio.timeout(AT_ONCE_SECONDS):
                    await held.started.wait()
                    during = await _search(after, version, "Fabel")
            finally:
                held.released.set()
            await after.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
            async with asyncio.timeout(AT_ONCE_SECONDS):
                afterwards = await _search(after, version, "Fabel")
            serves = await documents.search_index_serves(SEARCH_INDEX)

    assert (during.index, during.hits) == (SearchIndexState.PREPARING, ())
    assert serves
    # A word's start finds it: today's definition, which the previous one could not answer.
    assert (afterwards.index, _keys(afterwards)) == (SearchIndexState.READY, ["1/1"])


@pytest.mark.mongo_integration
async def test_records_of_the_format_before_units_are_written_anew_with_their_units(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#218: an installation prepared before hit units has document records only, and a
    version recorded as prepared. Today's server prepares it again in the background, writing
    each record anew with its units and keeping the versions that hold it: a document search
    finds what it found, and a unit search finds the one subentry."""
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    records = InMemoryContentRecords()
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(
            settings, connection=connection, recorded=Recorded(), records=records
        ) as before:
            version = await make_corpus(before, REGISTER_RECORDS, REGISTER_SEGMENTATION)
        # The server before units: no unit records, no format, the version prepared by its key.
        documents = connection.document_collection(DOCUMENTS_COLLECTION)
        versions = connection.document_collection(VERSIONS_COLLECTION)
        await documents.delete_many({"unit_path": {"$exists": True}})
        await documents.update_many(
            {}, {"$unset": {"format": "", "units": "", "document_record": ""}}
        )
        await versions.delete_many({})
        await versions.insert_one({"_id": str(version), "documents": len(REGISTER_RECORDS)})

        async with SearchModule(
            settings, connection=connection, recorded=Recorded(), records=records
        ) as after:
            await prepare_search_in_background(after, asyncio.Event())
            await after.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
            whole = await _search(after, version, "Fabel")
            units = await after.corpus_search.search(
                [version],
                "Fabelmann dispensation",
                segment_type=None,
                limit=10,
                unit_type="subentry",
            )

    assert (whole.index, _keys(whole)) == (SearchIndexState.READY, ["1/1"])
    assert [str(hit.unit.segment_path) for hit in units.hits if hit.unit is not None] == [
        "subentry.2"
    ]
    assert units.total == 1


@pytest.mark.mongo_integration
async def test_records_of_the_format_before_label_places_are_written_anew_with_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#167, #218: an installation prepared in format 2 has units that don't say where they lie.
    Today's server prepares its versions again in the background; then a unit search takes the
    label rule, and finds and counts each unit once, no row of the older format among them."""
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    records, recorded = InMemoryContentRecords(), Recorded()
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(
            settings, connection=connection, recorded=recorded, records=records
        ) as before:
            version = await make_corpus(before, behaviour_records(), behaviour_segmentation())
            listed = await before.corpora.list_documents(version, offset=0, limit=20)
        recorded.data = behaviour_attached(
            {entry.key: entry.reference.item_id for entry in listed.documents}
        )
        # The server before: units without their places or a format, the version prepared as `@2`.
        documents = connection.document_collection(DOCUMENTS_COLLECTION)
        versions = connection.document_collection(VERSIONS_COLLECTION)
        await documents.update_many(
            {"unit_path": {"$exists": True}}, {"$unset": {"format": "", "unit_segments": ""}}
        )
        await documents.update_many({"unit_path": {"$exists": False}}, {"$set": {"format": 2}})
        await versions.delete_many({})
        await versions.insert_one({"_id": f"{version}@2", "records": 1})

        async with SearchModule(
            settings, connection=connection, recorded=recorded, records=records
        ) as after:
            unprepared = await after.search_preparation.state([version])
            await prepare_search_in_background(after, asyncio.Event())
            await after.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
            units = await after.corpus_search.search(
                [version],
                "/subentry_label:place Asks",
                segment_type=None,
                limit=10,
                unit_type="part",
            )

    assert unprepared is SearchIndexState.PREPARING
    assert (units.index, _keys(units), units.total) == (SearchIndexState.READY, ["b/1"], 1)


@pytest.mark.mongo_integration
async def test_a_record_of_an_older_format_the_index_still_holds_is_not_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While `mongot` takes in the records written anew, its index still holds the older ones,
    which name the same version. A search neither finds nor counts them. Its hits and its total
    are two reads, which may differ while the index changes, as only this test makes it do for a
    prepared version: so the index says when it holds the older records, not the search."""
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(settings, connection=connection, recorded=Recorded()) as module:
            version = await make_corpus(module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
            both = await _search(module, version, "Asks")
            documents = connection.document_collection(DOCUMENTS_COLLECTION)
            older = PROJECTION_FORMAT - 1
            changed = await documents.update_many(
                {"document_key": "1/1"}, {"$set": {"format": older}}
            )
            of_older_format: dict[str, object] = {"equals": {"path": "format", "value": older}}
            async with asyncio.timeout(SERVES_WITHIN_SECONDS):
                while True:  # polled: mongot offers nothing to await
                    held = await documents.search_count(SEARCH_INDEX.name, of_older_format)
                    if held >= changed:
                        break
                    await asyncio.sleep(0.05)
            left = await _search(module, version, "Asks")

    assert (_keys(both), both.total) == (["1/1", "1/2"], 2)
    assert (_keys(left), left.total) == (["1/2"], 1)


class _Unanswering:
    """A documents collection whose `mongot` never answers whether the index serves."""

    async def search_index_serves(self, _index: SearchIndexDefinition) -> bool:
        await asyncio.Event().wait()
        return True


class _Refusing:
    """A documents collection whose `mongot` is down."""

    async def search_index_serves(self, _index: SearchIndexDefinition) -> bool:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "mongot is down (fictional).")


@pytest.mark.parametrize("documents", [_Unanswering(), _Refusing()])
async def test_a_search_does_not_wait_for_mongot_to_say_whether_the_index_serves(
    documents: object,
) -> None:
    """mongot hangs or is down: the search answers `preparing` with its key matches."""
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
    engine = MongoCorpusSearch(documents, documents, ready_timeout_seconds=900)  # type: ignore[arg-type]

    async with asyncio.timeout(AT_ONCE_SECONDS):
        waiting = await engine.unprepared([version])

    assert waiting == {version}


async def test_asking_whether_a_light_version_is_prepared_changes_nothing(tmp_path: Path) -> None:
    """A search only reads: a file without today's tables is unprepared and stays as it
    was, and `prepare` makes them."""
    version = CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40))
    sqlite3.connect(tmp_path / f"{version.collection_id}.sqlite").close()
    engine = SqliteCorpusSearch(CorpusIndexFiles(tmp_path))

    waiting = await engine.unprepared([version])

    with closing(sqlite3.connect(tmp_path / f"{version.collection_id}.sqlite")) as connection:
        tables = table_names(connection)
    assert waiting == {version}
    assert not tables
