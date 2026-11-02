"""In-memory derived records, with the contract of `MongoDerivedRecordRecords`
(`content/persistence/derived_records_mongo.py`): the first record under a key stays, a set
is recorded once per corpus version, kind and identity, and the latest set is the one
published last."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.public.corpus import DerivedRecord, RecordIdentity, RecordSet
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


class InMemoryDerivedRecordRecords:
    def __init__(self) -> None:
        self.records: dict[tuple[str, str, VersionRef], DerivedRecord] = {}
        self.identities: dict[tuple[CollectionId, str], RecordIdentity] = {}
        self.sets: list[RecordSet] = []

    async def put_many(
        self,
        corpus_id: CollectionId,
        identity: RecordIdentity,
        records: Sequence[DerivedRecord],
        at: datetime,
    ) -> None:
        del at
        for record in records:
            self.records.setdefault((identity.kind, identity.digest, record.document), record)
        self.identities[corpus_id, identity.kind] = identity

    async def stored(
        self, kind: str, identity_digest: str, documents: Sequence[VersionRef]
    ) -> frozenset[VersionRef]:
        return frozenset(
            document for document in documents if (kind, identity_digest, document) in self.records
        )

    async def read(
        self, kind: str, identity_digest: str, document: VersionRef
    ) -> DerivedRecord | None:
        return self.records.get((kind, identity_digest, document))

    async def latest_identity(self, corpus_id: CollectionId, kind: str) -> RecordIdentity | None:
        return self.identities.get((corpus_id, kind))

    async def add_set(self, record_set: RecordSet) -> RecordSet:
        for existing in self.sets:
            if (existing.corpus_version, existing.kind, existing.identity_digest) == (
                record_set.corpus_version,
                record_set.kind,
                record_set.identity_digest,
            ):
                return existing
        self.sets.append(record_set)
        return record_set

    async def latest_set(self, corpus_version: CollectionVersionRef, kind: str) -> RecordSet | None:
        matching = [
            record_set
            for record_set in self.sets
            if record_set.corpus_version == corpus_version and record_set.kind == kind
        ]
        return max(matching, key=lambda record_set: record_set.published_at, default=None)
