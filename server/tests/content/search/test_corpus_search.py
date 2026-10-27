"""DMW's one corpus search (content.md D-16), the same cases for both engines: light mode
(SQLite FTS5) and MongoDB Search, which needs `mongot` beside the test MongoDB. All data
is fictional."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.data import build_check_engine
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import SearchIndexDefinition
from dmw.kernel.refs import SegmentPath
from dmw.threads import ThreadsStepCatalogue
from tests.content.fictional_corpora import (
    FLAT_RECORDS,
    FLAT_SEGMENTATION,
    REGISTER_RECORDS,
    REGISTER_SEGMENTATION,
)
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.support import FixedProjectCurators, version_store_provider

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.public.corpus import CorpusSearchResult
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.refs import CollectionVersionRef

ACTOR: Final = UserId.generate()
LIGHT: Final = "sqlite_fts5"
MONGODB_SEARCH: Final = "mongodb_search"

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture(
    params=[
        LIGHT,
        pytest.param(MONGODB_SEARCH, marks=pytest.mark.mongo_integration),
    ]
)
async def search_module(
    request: pytest.FixtureRequest, settings: DmwSettings, tmp_path: Path
) -> AsyncIterator[ContentModule]:
    if request.param == LIGHT:
        async with _module(settings, connection=None) as module:
            yield module
        return
    mongo_settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(mongo_settings) as connection:
        await _require_mongot(connection)
        async with _module(mongo_settings, connection=connection) as module:
            yield module


async def _require_mongot(connection: DatabaseConnection) -> None:
    probe = SearchIndexDefinition(name="probe", definition={"mappings": {"dynamic": True}})
    try:
        await connection.document_collection("content_search_probe").ensure_search_index(probe)
    except DmwError as error:
        if error.details.get("dependency") != "mongot":
            raise
        pytest.skip(f"The test MongoDB serves no MongoDB Search: mongot is missing ({error})")


def _adapters(settings: DmwSettings, connection: DatabaseConnection | None) -> dict[str, object]:
    light = light_search_adapters(settings.content.search_index_directory)
    if connection is None:
        return dict(light)
    return {
        "corpus_search": MongoCorpusSearch(
            connection.document_collection(DOCUMENTS_COLLECTION),
            connection.document_collection(VERSIONS_COLLECTION),
            ready_timeout_seconds=60,
        ),
        "corpus_entry_index": light["corpus_entry_index"],
    }


class _module:  # noqa: N801 - used as `async with _module(...)`
    def __init__(self, settings: DmwSettings, *, connection: DatabaseConnection | None) -> None:
        self._settings = settings
        self._connection = connection
        self._engine = build_check_engine(settings.data.checks)

    async def __aenter__(self) -> ContentModule:
        self._engine.start()
        return build_content_module_from_parts(
            self._settings.content,
            provider=version_store_provider(self._settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=self._engine,
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=self._settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            **_adapters(self._settings, self._connection),  # type: ignore[arg-type]
        )

    async def __aexit__(self, *_: object) -> None:
        await self._engine.stop()


async def _corpus(
    module: ContentModule,
    records: tuple[CorpusImportRecord, ...],
    segmentation: SegmentationConfiguration,
) -> CollectionVersionRef:
    corpus = await module.corpora.create_corpus(
        project_id=ProjectId.generate(), name="Fictional", segmentation=segmentation, actor=ACTOR
    )
    result = await module.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )
    return result.version


async def _keys(
    module: ContentModule,
    versions: list[CollectionVersionRef],
    query: str,
    *,
    segment_type: str | None = None,
) -> list[str]:
    result = await module.corpus_search.search(versions, query, segment_type=segment_type, limit=10)
    return [hit.document_key for hit in result.hits]


async def test_words_are_required_in_the_document_not_in_one_segment(
    search_module: ContentModule,
) -> None:
    register = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)

    result: CorpusSearchResult = await search_module.corpus_search.search(
        [register], "cleric AND benefice", segment_type=None, limit=10
    )

    (hit,) = result.hits  # head and first subentry: v1's document-level AND
    assert hit.document_key == "1/1"
    assert hit.corpus_version == register
    phrase = await search_module.corpus_search.search(
        [register], '"benefice in Sonstwo"', segment_type=None, limit=10
    )
    (located,) = phrase.hits
    assert located.segment is not None
    assert located.segment.segment_path == SegmentPath.parse("subentry.1")
    assert "[benefice in Sonstwo]" in located.snippet
    # A phrase stands within one segment: "granted." ends one subentry, "Asks" starts the next.
    assert await _keys(search_module, [register], '"granted Asks"') == []


async def test_or_alternatives_segment_types_and_folded_accents(
    search_module: ContentModule,
) -> None:
    register = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)

    assert sorted(await _keys(search_module, [register], "abbess OR layman")) == ["1/2", "1/3"]
    assert sorted(await _keys(search_module, [register], "cleric dispensation OR layman")) == [
        "1/1",
        "1/3",
    ]
    assert await _keys(search_module, [register], "Asks", segment_type="head") == []
    assert sorted(await _keys(search_module, [register], "Asks", segment_type="subentry")) == [
        "1/1",
        "1/2",
    ]
    assert await _keys(search_module, [register], "Nirgéndwo") == ["1/1"]
    # Words the parser doesn't read as syntax are words, never the engine's operators.
    assert await _keys(search_module, [register], "cleric* benefice:") == ["1/1"]


async def test_a_search_sees_only_the_versions_it_names(search_module: ContentModule) -> None:
    first = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
    second = await search_module.corpora.import_documents(
        corpus_id=first.collection_id,
        request=CorpusImportRequest(
            records=(CorpusImportRecord(key="1/4", text="Hildebrand Ausgedacht, a scribe."),),
            mode=ImportMode.UPSERT,
            segmentation=None,
        ),
        expected_version=first.commit,
        actor=ACTOR,
    )

    assert await _keys(search_module, [first], "scribe") == []
    assert await _keys(search_module, [second.version], "scribe") == ["1/4"]
    assert await _keys(search_module, [second.version], "cleric") == ["1/1"]


async def test_one_search_over_several_corpora_names_each_hits_corpus(
    search_module: ContentModule,
) -> None:
    register = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
    notes = await _corpus(search_module, FLAT_RECORDS, FLAT_SEGMENTATION)

    result = await search_module.corpus_search.search(
        [register, notes, register], "invented", segment_type=None, limit=10
    )

    assert result.corpus_versions == (register, notes)
    assert sorted((hit.document_key, hit.corpus_version == notes) for hit in result.hits) == [
        ("1/1", False),
        ("note-b", True),
    ]


async def test_fuzzy_words_need_mongodb_search(search_module: ContentModule) -> None:
    register = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)

    if search_module.corpus_search.engine.engine.value == LIGHT:
        with pytest.raises(DmwError) as refused:
            await _keys(search_module, [register], "Fabelman~1")
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert refused.value.details["search_feature"] == "fuzzy"
    else:
        assert await _keys(search_module, [register], "Fabelman~1") == ["1/1"]
        assert await _keys(search_module, [register], "Fabelman~1 dispensaton~2") == ["1/1"]


async def test_queries_without_a_word_or_corpus_are_refused(search_module: ContentModule) -> None:
    register = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)

    for query in ("  ", '""', "x" * 501):
        with pytest.raises(DmwError) as empty:
            await _keys(search_module, [register], query)
        assert empty.value.code is ErrorCode.INVALID_VALUE
    with pytest.raises(DmwError) as no_corpus:
        await _keys(search_module, [], "cleric")
    assert no_corpus.value.code is ErrorCode.INVALID_VALUE
