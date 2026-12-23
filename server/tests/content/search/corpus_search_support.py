"""What the corpus search tests share: a content module on either engine, light mode (SQLite
FTS5) or MongoDB Search, module D's recorded results as the tests set them, and fictional
corpora made in one import."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.public.corpus import CorpusImportRequest, ImportMode, SearchSnippet
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import SearchIndexDefinition
from dmw.threads import ThreadsStepCatalogue
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.public.corpus import AttachedData, CorpusImportRecord
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.refs import CollectionVersionRef

ACTOR: Final = UserId.generate()
LIGHT: Final = "sqlite_fts5"
PREPARED_WITHIN_SECONDS: Final = 120.0
"""How long a test waits for the background preparation it asked for."""
MONGODB_SEARCH: Final = "mongodb_search"
_FOLDED: Final = "dmw_folded"
PREVIOUS_SEARCH_INDEX_DEFINITION: Final[dict[str, object]] = {
    "analyzer": _FOLDED,
    "searchAnalyzer": _FOLDED,
    "analyzers": [
        {
            "name": _FOLDED,
            "charFilters": [],
            "tokenizer": {"type": "standard"},
            "tokenFilters": [{"type": "lowercase"}, {"type": "asciiFolding"}],
        }
    ],
    "mappings": {
        "dynamic": False,
        "fields": {
            "segments": {"type": "string", "analyzer": _FOLDED},
            "segments_by_type": {"type": "document", "dynamic": True},
            "version_keys": {"type": "token"},
            "item_id": {"type": "token"},
        },
    },
}
"""The index definition the server ran until the 15 Nov deploy (`f58d9ba89`): one analyzer,
no word starts. An installation upgraded from it holds this index and its records."""


class Recorded:
    """Module D's port: the results a test records on documents."""

    def __init__(self) -> None:
        self.data: list[AttachedData] = []

    async def attached_to_documents(self, project_id: ProjectId) -> list[AttachedData]:  # noqa: ARG002 - one project per test
        return self.data


async def require_mongot(connection: DatabaseConnection) -> None:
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


class SearchModule:
    """A content module searching with the engine `connection` names: `async with
    SearchModule(...) as module`."""

    def __init__(
        self,
        settings: DmwSettings,
        *,
        connection: DatabaseConnection | None,
        recorded: Recorded,
        records: InMemoryContentRecords | None = None,
    ) -> None:
        """`records`: the content records to keep, as a server restarted on them does."""
        self._settings = settings
        self._connection = connection
        self._recorded = recorded
        self._records = records or InMemoryContentRecords()
        self._engine = build_check_engine(settings.data.checks)
        self._module: ContentModule | None = None

    async def __aenter__(self) -> ContentModule:
        self._engine.start()
        self._module = build_content_module_from_parts(
            self._settings.content,
            data_volume=DataVolume.of(self._settings.content),
            provider=version_store_provider(self._settings.content.repositories_root_directory),
            records=self._records,
            check_engine=self._engine,
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=self._settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            recorded_results=self._recorded,
            **_adapters(self._settings, self._connection),  # type: ignore[arg-type]
        )
        return self._module

    async def __aexit__(self, *_: object) -> None:
        if self._module is not None:
            # Bounded: a preparation a test holds is stopped, never waited for forever.
            await self._module.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
        await self._engine.stop()


async def make_corpus(
    module: ContentModule,
    records: tuple[CorpusImportRecord, ...],
    segmentation: SegmentationConfiguration,
) -> CollectionVersionRef:
    """A new corpus of a new project holding `records` in one version, prepared for search."""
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
    # The import asks for the version's search in the background; the tests search it next.
    await module.search_preparation.until_prepared(PREPARED_WITHIN_SECONDS)
    return result.version


def marked(snippet: SearchSnippet | None) -> str | None:
    """A snippet with its matches' spans written as `[` `]`, so a test reads where it matches;
    the product never writes marks into the text (#218)."""
    if snippet is None:
        return None
    pieces: list[str] = []
    position = 0
    for start, end in snippet.matches:
        pieces += [snippet.text[position:start], "[", snippet.text[start:end], "]"]
        position = end
    return "".join([*pieces, snippet.text[position:]])
