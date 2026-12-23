"""The second part of `search_prepare_bench.py`: RG's corpus as a DMW corpus repository, and how
long the engine's own `prepare` takes on it, reading each version's documents from git.

RG's documents go into a corpus with RG's segmentation (`server/seed/rg/corpus`), in imports of
10,000, through the content module the tests build (in-memory records, a search that prepares
nothing, so the timed `prepare` is the only one). Then, with `MongoCorpusSearch`:

1. listing the latest version's documents, and reading and cutting each one (the git part);
2. preparing that version the first time: every document read, written, marked and counted;
3. preparing a new version in which 10 documents changed: what a new version of a prepared
   corpus costs;
4. preparing a second corpus of RG's size beside it, for mongot's memory.

Runs from `server/` with the server's tests and the RG tool on the path (`search_prepare_bench.py`).
"""

from __future__ import annotations

import asyncio
import json
import tempfile
import time
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw_rg.documents import compose_document
from dmw_rg.source import VolumeReader, find_volumes
from pymongo import AsyncMongoClient
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider
from tests.support import settings_with_local_configuration

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.corpus.corpus_repository import indexed_documents
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.content.search.ports import SearchedCorpus, SearchEngineDescription
from dmw.content.search.segment_texts import indexed_texts
from dmw.data import build_check_engine
from dmw.kernel.config import SearchEngine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import MongoDatabaseConnection
from dmw.threads import ThreadsStepCatalogue

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

_SEGMENTATION: Final = (
    Path(__file__).resolve().parents[1] / "server/seed/rg/corpus/segmentation.json"
)
_IMPORT_CHUNK: Final = 10_000
_CHANGED: Final = 10
_ACTOR: Final = UserId.generate()


class _Unsearched:
    """A `CorpusSearch` that prepares nothing, for the imports: only the timed `prepare` runs."""

    description = SearchEngineDescription(SearchEngine.SQLITE_FTS5, frozenset())

    async def search(self, *_: object, **__: object) -> list[object]:
        return []

    async def count(self, *_: object, **__: object) -> int:
        return 0

    async def unprepared(self, versions: Sequence[CollectionVersionRef]) -> frozenset[object]:
        return frozenset(versions)

    async def prepare(self, corpus: SearchedCorpus) -> None:
        pass


def rg_import_records(rg_data: Path) -> list[CorpusImportRecord]:
    composed = (
        compose_document(read.entry, volume).document
        for volume in find_volumes(rg_data)
        for read in VolumeReader(volume).entries()
        if read.entry is not None
    )
    return [
        CorpusImportRecord(key=document.key, text=document.text, metadata=document.metadata)
        for document in composed
        if document is not None
    ]


async def _imported(
    module: ContentModule, name: str, records: Sequence[CorpusImportRecord]
) -> CollectionVersionRef:
    segmentation = SegmentationConfiguration.model_validate(
        json.loads(_SEGMENTATION.read_text(encoding="utf-8"))
    )
    corpus = await module.corpora.create_corpus(
        project_id=ProjectId.generate(), name=name, segmentation=segmentation, actor=_ACTOR
    )
    version = corpus.latest_version
    for start in range(0, len(records), _IMPORT_CHUNK):
        result = await module.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=CorpusImportRequest(
                records=tuple(records[start : start + _IMPORT_CHUNK]),
                mode=ImportMode.UPSERT,
                segmentation=None,
            ),
            expected_version=None,
            actor=_ACTOR,
        )
        version = result.version
    return version


async def measure_from_git(
    rg_data: Path, url: str, database_name: str, phase: Callable[[str], None]
) -> dict[str, object]:
    """`database_name` is leased by the caller, which gives it back (resets it)."""
    report: dict[str, object] = {}
    records = rg_import_records(rg_data)
    with tempfile.TemporaryDirectory(prefix="spb-") as folder:
        root = Path(folder)
        repositories, indexes = (root / "repositories").as_posix(), (root / "indexes").as_posix()
        settings = settings_with_local_configuration(
            root,
            f'[content]\nrepositories_root_directory = "{repositories}"\n'
            f'search_index_directory = "{indexes}"\nsynchronise_writes_to_disk = false\n',
        )
        checks = build_check_engine(settings.data.checks)
        checks.start()
        provider = version_store_provider(Path(repositories))
        module = build_content_module_from_parts(
            settings.content,
            data_volume=DataVolume.of(settings.content),
            provider=provider,
            records=InMemoryContentRecords(),
            check_engine=checks,
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            corpus_search=_Unsearched(),  # type: ignore[arg-type]
            corpus_entry_index=light_search_adapters(Path(indexes))["corpus_entry_index"],
        )
        try:
            phase("import RG into a corpus repository")
            started = time.monotonic()
            rg = await _imported(module, "RG", records)
            report["seconds_importing_rg"] = round(time.monotonic() - started, 1)
            store = provider.open(rg.collection_id)

            phase("git: list and read the version")
            started = time.monotonic()
            listed = await asyncio.to_thread(indexed_documents, store, rg.commit)
            listing = time.monotonic() - started
            started = time.monotonic()
            await asyncio.to_thread(lambda: [indexed_texts(each.read()) for each in listed])
            report["git"] = {
                "documents": len(listed),
                "seconds_listing": round(listing, 1),
                "seconds_reading_and_cutting": round(time.monotonic() - started, 1),
            }

            client: AsyncMongoClient[dict[str, object]] = AsyncMongoClient(url)
            connection = MongoDatabaseConnection(client[database_name])
            engine = MongoCorpusSearch(
                connection.document_collection(DOCUMENTS_COLLECTION),
                connection.document_collection(VERSIONS_COLLECTION),
                ready_timeout_seconds=1800,
            )

            def searched(version: CollectionVersionRef) -> SearchedCorpus:
                opened = provider.open(version.collection_id)
                return SearchedCorpus(version, partial(indexed_documents, opened, version.commit))

            async def timed(label: str, version: CollectionVersionRef) -> None:
                phase(label)
                started = time.monotonic()
                await engine.prepare(searched(version))
                report[label] = round(time.monotonic() - started, 1)

            await timed("seconds preparing RG the first time (index created)", rg)
            changed = [
                record.model_copy(update={"text": record.text + " (geändert)"})
                for record in records[:_CHANGED]
            ]
            phase("import a new version with 10 changed documents")
            newer = await module.corpora.import_documents(
                corpus_id=rg.collection_id,
                request=CorpusImportRequest(
                    records=tuple(changed), mode=ImportMode.UPSERT, segmentation=None
                ),
                expected_version=None,
                actor=_ACTOR,
            )
            await timed("seconds preparing a new RG version, 10 documents changed", newer.version)

            phase("import a second corpus of RG's size")
            twin = await _imported(module, "RG twin", records)
            await timed("seconds preparing a second corpus of RG's size", twin)
            report["unprepared_after"] = len(await engine.unprepared([rg, newer.version, twin]))
            await client.close()
        finally:
            await module.search_preparation.until_prepared(5)
            await checks.stop()
    return report
