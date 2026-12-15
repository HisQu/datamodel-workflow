"""Knowledge records over the kernel's document-collection port (MongoDB in the MVP).

Collections: `data_extractions` (`extractions_mongo.py`), `data_datasets`,
`data_dataset_versions` and `data_exports` (`datasets_mongo.py`),
`data_researchspace_publications` (`publications_mongo.py`), `data_companion_admissions`
(`admissions_mongo.py`), and the reading rounds' three (`reading_rounds_mongo.py`). Indexes
are created once by `ensure_ready`, which module D calls at recovery, once MongoDB answers.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.domain.reading_rounds import DocumentReading, StagedReading
from dmw.data.knowledge.persistence.admissions_mongo import (
    ADMISSIONS_COLLECTION_NAME,
    MongoAdmissionRecords,
)
from dmw.data.knowledge.persistence.datasets_mongo import (
    DATASET_VERSIONS_COLLECTION_NAME,
    DATASETS_COLLECTION_NAME,
    EXPORTS_COLLECTION_NAME,
    MongoDatasetRecords,
    MongoDatasetVersionRecords,
    MongoExportRecords,
)
from dmw.data.knowledge.persistence.extractions_mongo import (
    EXTRACTIONS_COLLECTION_NAME,
    MongoExtractionRecords,
)
from dmw.data.knowledge.persistence.publications_mongo import (
    PUBLICATIONS_COLLECTION_NAME,
    MongoPublicationRecords,
)
from dmw.data.knowledge.persistence.reading_rounds_mongo import (
    DOCUMENT_READINGS_COLLECTION_NAME,
    READING_ROUNDS_COLLECTION_NAME,
    READING_VERDICTS_COLLECTION_NAME,
    STAGED_READINGS_COLLECTION_NAME,
    MongoPersonalRecords,
    MongoReadingRoundRecords,
    item_records,
    verdict_records,
)

if TYPE_CHECKING:
    from dmw.kernel.persistence.ports import DatabaseConnection


@final
class MongoKnowledgeRecords:
    """The record stores over one database connection, and their index setup."""

    __slots__ = (
        "_collections",
        "_ready",
        "_ready_lock",
        "_version_documents",
        "admissions",
        "datasets",
        "exports",
        "extractions",
        "publications",
        "reading_rounds",
        "reading_verdicts",
        "readings",
        "staged_readings",
        "versions",
    )

    def __init__(self, connection: DatabaseConnection) -> None:
        extractions = connection.document_collection(EXTRACTIONS_COLLECTION_NAME)
        datasets = connection.document_collection(DATASETS_COLLECTION_NAME)
        versions = connection.document_collection(DATASET_VERSIONS_COLLECTION_NAME)
        exports = connection.document_collection(EXPORTS_COLLECTION_NAME)
        publications = connection.document_collection(PUBLICATIONS_COLLECTION_NAME)
        admissions = connection.document_collection(ADMISSIONS_COLLECTION_NAME)
        rounds = connection.document_collection(READING_ROUNDS_COLLECTION_NAME)
        verdicts = connection.document_collection(READING_VERDICTS_COLLECTION_NAME)
        readings = connection.document_collection(DOCUMENT_READINGS_COLLECTION_NAME)
        staged = connection.document_collection(STAGED_READINGS_COLLECTION_NAME)
        self._collections: Final = (
            (extractions, MongoExtractionRecords.INDEXES),
            (datasets, MongoDatasetRecords.INDEXES),
            (versions, MongoDatasetVersionRecords.INDEXES),
            (exports, MongoExportRecords.INDEXES),
            (publications, MongoPublicationRecords.INDEXES),
            (admissions, MongoAdmissionRecords.INDEXES),
            (rounds, MongoReadingRoundRecords.INDEXES),
            (verdicts, MongoPersonalRecords.INDEXES),
            (readings, MongoPersonalRecords.INDEXES),
            (staged, MongoPersonalRecords.INDEXES),
        )
        self.extractions: Final = MongoExtractionRecords(extractions)
        self.datasets: Final = MongoDatasetRecords(datasets)
        self.versions: Final = MongoDatasetVersionRecords(versions)
        self.exports: Final = MongoExportRecords(exports)
        self.publications: Final = MongoPublicationRecords(publications)
        self.admissions: Final = MongoAdmissionRecords(admissions)
        self.reading_rounds: Final = MongoReadingRoundRecords(rounds)
        self.reading_verdicts: Final = verdict_records(verdicts)
        self.readings: Final = item_records(readings, DocumentReading)
        self.staged_readings: Final = item_records(staged, StagedReading)
        self._version_documents: Final = versions
        self._ready: Final = asyncio.Event()
        self._ready_lock: Final = asyncio.Lock()

    def report_size(self, report: dict[str, object]) -> int:
        return self._version_documents.stored_size(report)

    async def ensure_ready(self) -> None:
        if self._ready.is_set():
            return
        async with self._ready_lock:
            if self._ready.is_set():
                return
            for collection, indexes in self._collections:
                await collection.ensure_indexes(indexes)
            self._ready.set()
