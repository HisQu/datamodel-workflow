"""Derived records: store them from a tool's upload, say which documents lack one, mark a
corpus version's set complete, and read exact records back (`content/derived_records`).

The service never looks inside a record. It checks only what it owns: that each record
names a document version of the corpus version it was made for (no foreign or stale
writes), that an upload names each document once, and that a set is complete before it is
marked so.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.derived_records.model import (
    DerivedRecord,
    PublishOutcome,
    PublishResult,
    RecordIdentity,
    RecordSet,
)
from dmw.content.derived_records.upload_lines import records_in_upload
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable

    from dmw.content.process.value_kinds import DerivedRecordsValue
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef

_STORE_BATCH: Final = 200
"""Records written per database call, at most."""
_STORE_BATCH_BYTES: Final = 8 * 1024 * 1024
"""And at most about this many bytes of records held before they are written."""


@dataclass(frozen=True, slots=True)
class StoredRecords:
    count: int


@final
class DerivedRecordService:
    __slots__ = ("_context", "_corpora")

    def __init__(self, context: ContentContext, corpora: CorpusService) -> None:
        self._context = context
        self._corpora = corpora

    async def store(
        self,
        corpus_version: CollectionVersionRef,
        identity: RecordIdentity,
        records: AsyncIterator[DerivedRecord],
    ) -> StoredRecords:
        """Store a tool's records for `corpus_version`, in batches as they arrive. Each must
        name a document version of that corpus version, once. A failure part way leaves the
        batches before it stored; they are valid records, and no set is complete until
        `publish` finds every document. The identity becomes the corpus's latest of its kind
        even with no record at all, so a changed encoder or table that found nothing to do
        under the old identity makes every document missing for the next run
        (`without_records`), and the set converges."""
        await self._context.records.ensure_ready()
        documents = await self._corpora.document_references(corpus_version)
        store = self._context.records.derived_records
        seen: set[VersionRef] = set()
        batch: list[DerivedRecord] = []
        held = 0
        async for record in records:
            if record.document not in documents:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A record names a document version outside the bound corpus version.",
                    details={"document": str(record.document)},
                )
            if record.document in seen:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "An upload names one document version twice.",
                    details={"document": str(record.document)},
                )
            seen.add(record.document)
            batch.append(record)
            held += len(record.data)
            if len(batch) >= _STORE_BATCH or held >= _STORE_BATCH_BYTES:
                await store.put_many(
                    corpus_version.collection_id, identity, batch, self._context.now()
                )
                batch, held = [], 0
        if batch or not seen:
            await store.put_many(corpus_version.collection_id, identity, batch, self._context.now())
        return StoredRecords(count=len(seen))

    async def store_upload(
        self,
        corpus_version: CollectionVersionRef,
        value: DerivedRecordsValue,
        lines: AsyncIterator[bytes],
    ) -> StoredRecords:
        """Store the records of a `derived_records` output from its uploaded file's lines
        (`upload_lines.py`); `TOOL_FAILED` if the file holds other records than the value
        states, or another number of them."""
        identity = RecordIdentity(kind=value.kind, identity=dict(value.identity))
        stored = await self.store(corpus_version, identity, records_in_upload(lines, identity))
        if stored.count != value.record_count:
            raise DmwError(
                ErrorCode.TOOL_FAILED,
                "The records file holds another number of records than its output states.",
                details={"stated": value.record_count, "found": stored.count},
            )
        return stored

    async def publish(
        self,
        corpus_version: CollectionVersionRef,
        identity: RecordIdentity,
        published_by: ThreadEntryRef,
    ) -> PublishResult:
        """Mark the set complete if every document of `corpus_version` has a record of
        `identity`; otherwise say how many still lack one, and mark nothing."""
        await self._context.records.ensure_ready()
        documents = await self._corpora.document_references(corpus_version)
        store = self._context.records.derived_records
        present = await store.stored(identity.kind, identity.digest, sorted(documents, key=str))
        missing = len(documents) - len(present)
        if missing:
            return PublishResult(
                outcome=PublishOutcome.INCOMPLETE,
                document_count=len(documents),
                missing_count=missing,
                record_set=None,
            )
        record_set = await store.add_set(
            RecordSet(
                corpus_version=corpus_version,
                kind=identity.kind,
                identity_digest=identity.digest,
                identity=identity.identity,
                document_count=len(documents),
                published_by=str(published_by),
                published_at=self._context.now(),
            )
        )
        return PublishResult(
            outcome=PublishOutcome.PUBLISHED,
            document_count=len(documents),
            missing_count=0,
            record_set=record_set,
        )

    async def complete_set(
        self, corpus_version: CollectionVersionRef, kind: str
    ) -> RecordSet | None:
        """The complete set of `kind` published last for exactly this corpus version."""
        await self._context.records.ensure_ready()
        return await self._context.records.derived_records.latest_set(corpus_version, kind)

    async def without_records(
        self, corpus_id: CollectionId, kind: str, documents: Iterable[VersionRef]
    ) -> frozenset[VersionRef]:
        """Which of `documents` have no record of `kind` under the identity the corpus's
        records of that kind were last stored under; all of them if none ever were."""
        await self._context.records.ensure_ready()
        wanted = sorted(set(documents), key=str)
        store = self._context.records.derived_records
        identity = await store.latest_identity(corpus_id, kind)
        if identity is None:
            return frozenset(wanted)
        return frozenset(wanted) - await store.stored(kind, identity.digest, wanted)

    async def read(self, record_set: RecordSet, document: VersionRef) -> DerivedRecord:
        """A record of a complete set; `STORED_CONTENT_INVALID` if the set lost it."""
        return await self.read_record(record_set.kind, record_set.identity_digest, document)

    async def read_record(
        self, kind: str, identity_digest: str, document: VersionRef
    ) -> DerivedRecord:
        """The record of one document under one identity; `STORED_CONTENT_INVALID` if a
        record a frozen input or a complete set names is gone."""
        await self._context.records.ensure_ready()
        record = await self._context.records.derived_records.read(kind, identity_digest, document)
        if record is None:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "A derived record that a complete set names is missing.",
                details={"document": str(document), "kind": kind},
            )
        return record
