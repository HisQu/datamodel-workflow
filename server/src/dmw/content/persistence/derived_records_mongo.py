"""Derived records over the document-collection port (`content/derived_records`).

Collections:
- `content_derived_records`: one record per (kind, identity, document version), keyed by
  `record_key`, its bytes as they came;
- `content_derived_record_identities`: per corpus and kind, the identity it was last stored
  under (what `without_records` compares against);
- `content_derived_record_sets`: the complete sets, one per (corpus version, kind,
  identity), written once.

All three are derived data: deleting them loses nothing that "Embed the corpus" can't make
again, and the project checkpoint leaves them out (ADR-0042).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.content.derived_records.model import (
    DerivedRecord,
    RecordIdentity,
    RecordSet,
    record_key,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import CollectionId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.refs import VersionRef

DERIVED_RECORDS_COLLECTION_NAME: Final = "content_derived_records"
RECORD_IDENTITIES_COLLECTION_NAME: Final = "content_derived_record_identities"
RECORD_SETS_COLLECTION_NAME: Final = "content_derived_record_sets"
_LOOKUP_BATCH: Final = 1000


class _RecordDocument(StoredDocument):
    id: str = Field(alias="_id")
    corpus_id: uuid.UUID
    kind: str
    identity_digest: str
    document: str
    data: bytes
    stored_at: datetime


class _IdentityDocument(StoredDocument):
    id: str = Field(alias="_id")
    corpus_id: uuid.UUID
    kind: str
    identity_digest: str
    identity: dict[str, JsonValue]
    stored_at: datetime


class _SetDocument(StoredDocument):
    id: str = Field(alias="_id")
    corpus_version: str
    kind: str
    identity_digest: str
    identity: dict[str, JsonValue]
    document_count: int
    published_by: str
    published_at: datetime


def _hex(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


@final
class MongoDerivedRecordRecords:
    __slots__ = ("_identities", "_records", "_sets")

    RECORD_INDEXES: Final = ()
    """None beyond `_id`: every read names the record's key."""
    IDENTITY_INDEXES: Final = ()
    SET_INDEXES: Final = (
        IndexDefinition(
            name="corpus_version_kind_published_at",
            keys=(
                ("corpus_version", SortDirection.ASCENDING),
                ("kind", SortDirection.ASCENDING),
                ("published_at", SortDirection.DESCENDING),
            ),
        ),
    )

    def __init__(
        self,
        records: DocumentCollection,
        identities: DocumentCollection,
        sets: DocumentCollection,
    ) -> None:
        self._records = records
        self._identities = identities
        self._sets = sets

    async def put_many(
        self,
        corpus_id: CollectionId,
        identity: RecordIdentity,
        records: Sequence[DerivedRecord],
        at: datetime,
    ) -> None:
        digest = identity.digest
        if records:
            await self._records.insert_many(
                [
                    _RecordDocument(
                        id=record_key(identity.kind, digest, record.document),
                        corpus_id=corpus_id.value,
                        kind=identity.kind,
                        identity_digest=digest,
                        document=str(record.document),
                        data=record.data,
                        stored_at=at,
                    ).to_document()
                    for record in records
                ]
            )
        fields = _IdentityDocument(
            id=_hex(str(corpus_id), identity.kind),
            corpus_id=corpus_id.value,
            kind=identity.kind,
            identity_digest=digest,
            identity=identity.identity,
            stored_at=at,
        ).to_document()
        key = {"_id": fields.pop("_id")}
        # The port has no upsert: update, else insert; a concurrent first insert makes ours a
        # duplicate, and the update after it wins.
        if await self._identities.update_one(key, {"$set": fields}):
            return
        if await self._identities.insert_one(key | fields) is InsertOutcome.DUPLICATE_KEY:
            await self._identities.update_one(key, {"$set": fields})

    async def stored(
        self, kind: str, identity_digest: str, documents: Sequence[VersionRef]
    ) -> frozenset[VersionRef]:
        by_key = {record_key(kind, identity_digest, document): document for document in documents}
        keys = list(by_key)
        found: set[VersionRef] = set()
        for start in range(0, len(keys), _LOOKUP_BATCH):
            batch = keys[start : start + _LOOKUP_BATCH]
            rows = await self._records.find_many(
                {"_id": {"$in": batch}}, sort=(), limit=None, fields=("_id",)
            )
            found.update(by_key[str(row["_id"])] for row in rows)
        return frozenset(found)

    async def read(
        self, kind: str, identity_digest: str, document: VersionRef
    ) -> DerivedRecord | None:
        found = await self._records.find_one({"_id": record_key(kind, identity_digest, document)})
        if found is None:
            return None
        stored = _RecordDocument.from_document(found)
        if stored.document != str(document) or stored.kind != kind:
            raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A stored record has another key.")
        return DerivedRecord(document=document, data=stored.data)

    async def latest_identity(self, corpus_id: CollectionId, kind: str) -> RecordIdentity | None:
        found = await self._identities.find_one({"_id": _hex(str(corpus_id), kind)})
        if found is None:
            return None
        stored = _IdentityDocument.from_document(found)
        return RecordIdentity(kind=stored.kind, identity=stored.identity)

    async def add_set(self, record_set: RecordSet) -> RecordSet:
        document = _SetDocument(
            id=_hex(str(record_set.corpus_version), record_set.kind, record_set.identity_digest),
            corpus_version=str(record_set.corpus_version),
            kind=record_set.kind,
            identity_digest=record_set.identity_digest,
            identity=record_set.identity,
            document_count=record_set.document_count,
            published_by=record_set.published_by,
            published_at=record_set.published_at,
        ).to_document()
        if await self._sets.insert_one(document) is InsertOutcome.INSERTED:
            return record_set
        existing = await self._sets.find_one({"_id": document["_id"]})
        if existing is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A recorded record set is missing.")
        return _record_set(existing)

    async def latest_set(self, corpus_version: CollectionVersionRef, kind: str) -> RecordSet | None:
        rows = await self._sets.find_many(
            {"corpus_version": str(corpus_version), "kind": kind},
            sort=(("published_at", SortDirection.DESCENDING),),
            limit=1,
        )
        return _record_set(rows[0]) if rows else None


def _record_set(document: Document) -> RecordSet:
    stored = _SetDocument.from_document(document)
    return RecordSet(
        corpus_version=CollectionVersionRef.parse(stored.corpus_version),
        kind=stored.kind,
        identity_digest=stored.identity_digest,
        identity=stored.identity,
        document_count=stored.document_count,
        published_by=stored.published_by,
        published_at=stored.published_at,
    )
