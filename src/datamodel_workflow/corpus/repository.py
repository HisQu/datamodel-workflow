"""Bounded source journal and recoverable current pointers on standalone Mongo."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError

from ..content_hash import utf8_sha256
from ..projects.corpus_sources import SourceRecord
from ..text_references import DocumentRef, document_reference, require_document_text
from .models import (
    CorpusScope,
    SourceConflict,
    SourceRevision,
    SourceRevisionSummary,
    valid_id,
)

Row = dict[str, Any]


def _now() -> datetime:
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def _digest(parts: Sequence[Any]) -> str:
    return utf8_sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")))


def _head_key(scope: CorpusScope, document_id: str) -> str:
    return _digest((scope.project_id, scope.corpus_id, document_id))


def _revision_key(scope: CorpusScope, document_id: str, revision: str) -> str:
    return _digest((scope.project_id, scope.corpus_id, document_id, revision))


def _validate_sections(sections: Sequence[str], maximum_sections: int,
                       maximum_characters: int) -> tuple[str, ...]:
    if isinstance(sections, (str, bytes)) or not isinstance(sections, Sequence):
        raise TypeError("sections must be a sequence of strings")
    parts = tuple(sections)
    if not 1 <= len(parts) <= maximum_sections or any(not isinstance(part, str) for part in parts):
        raise ValueError(f"source requires 1 to {maximum_sections} text sections")
    text = "\n".join(parts)
    if not text or len(text) > maximum_characters:
        raise ValueError(f"source text requires 1 to {maximum_characters} characters")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("source text must be valid UTF-8") from error
    return parts


def _as_revision(row: Row) -> SourceRevision:
    created = row["created_at"]
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    document = DocumentRef.model_validate(row["document"])
    sections = tuple(row["sections"])
    require_document_text(document, "\n".join(sections))
    return SourceRevision(
        document=document, sections=sections,
        parent=DocumentRef.model_validate(row["parent"]) if row["parent"] else None,
        author_id=row["author_id"], reason=row["reason"], created_at=created,
        origin=row["origin"],
    )


def _as_summary(row: Row) -> SourceRevisionSummary:
    created = row["created_at"]
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return SourceRevisionSummary(
        document=DocumentRef.model_validate(row["document"]),
        parent=DocumentRef.model_validate(row["parent"]) if row["parent"] else None,
        author_id=row["author_id"], reason=row["reason"], created_at=created,
        origin=row["origin"], sequence=row["sequence"],
    )


def history_cursor(summary: SourceRevisionSummary) -> str:
    """Stable cursor for history's per-document commit sequence."""
    scope = CorpusScope(summary.document.project_id, summary.document.corpus_id)
    key = _revision_key(scope, summary.document.document_id, summary.document.revision)
    value = json.dumps((summary.sequence, key), separators=(",", ":"))
    return base64.urlsafe_b64encode(value.encode("ascii")).decode("ascii").rstrip("=")


def _parse_cursor(value: str) -> tuple[int, str]:
    if not isinstance(value, str) or not 1 <= len(value) <= 512:
        raise ValueError("invalid history cursor")
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        sequence, key = json.loads(decoded)
        if (type(sequence) is not int or sequence < 1
                or not isinstance(key, str) or len(key) != 64):
            raise ValueError
        int(key, 16)
        return sequence, key
    except (ValueError, TypeError, UnicodeError) as error:
        raise ValueError("invalid history cursor") from error


class CorpusRepository:
    """Two collections: immutable revision payloads and one head per document.

    A candidate is written before the head CAS. The CAS is the commit point.
    Its pending marker is a bounded recovery journal: readers and writers finish
    its one-way activation receipt before another head can advance.
    """

    def __init__(self, database: Any, *, max_sections: int = 1000,
                 max_characters: int = 200_000,
                 after_step: Callable[[str], None] | None = None) -> None:
        if not 1 <= max_sections <= 1000 or not 1 <= max_characters <= 200_000:
            raise ValueError("source limits must be positive and at most 1000 / 200000")
        self.revisions: Any = database["corpus_revisions"]
        self.heads: Any = database["corpus_heads"]
        self.max_sections = max_sections
        self.max_characters = max_characters
        self.after_step = after_step

    def validate_sections(self, sections: Sequence[str]) -> tuple[str, ...]:
        """Validate exactly the text and section limits that save will enforce."""
        return _validate_sections(sections, self.max_sections, self.max_characters)

    def _step(self, name: str) -> None:
        if self.after_step:
            self.after_step(name)

    async def ensure_indexes(self) -> None:
        await self.revisions.create_index([
            ("project_id", 1), ("corpus_id", 1), ("document_id", 1),
            ("activated", 1), ("sequence", -1), ("_id", -1),
        ])
        await self.heads.create_index([
            ("project_id", 1), ("corpus_id", 1), ("document_id", 1),
        ], unique=True)

    async def _insert_candidate(self, row: Row) -> Row:
        try:
            await self.revisions.insert_one(row)
        except DuplicateKeyError:
            existing = await self.revisions.find_one({"_id": row["_id"]})
            if existing is None or existing["fingerprint"] != row["fingerprint"]:
                raise ValueError("operation ID or revision reused with different source data") from None
            return cast(Row, existing)
        self._step("candidate")
        return row

    async def _flush_pending(self, head: Row | None) -> None:
        if not head or not head.get("pending_revision"):
            return
        revision = head["pending_revision"]
        if head["current_revision"] != revision:
            raise RuntimeError("corpus head has inconsistent pending revision")
        key = _revision_key(CorpusScope(head["project_id"], head["corpus_id"]),
                            head["document_id"], revision)
        candidate = await self.revisions.find_one({"_id": key})
        if (candidate is None or candidate["document"]["revision"] != revision
                or (candidate["parent"]["revision"] if candidate["parent"] else None)
                != head["pending_parent"]):
            raise RuntimeError("corpus head points to an invalid candidate")
        await self.revisions.update_one({"_id": key, "activated": False},
                                        {"$set": {"activated": True,
                                                  "sequence": head["sequence"]}})
        self._step("activated")
        await self.heads.update_one({
            "_id": head["_id"], "current_revision": revision,
            "pending_revision": revision,
        }, {"$set": {"pending_revision": None, "pending_parent": None}})
        self._step("cleared")

    async def _head(self, scope: CorpusScope, document_id: str) -> Row | None:
        head = await self.heads.find_one({"_id": _head_key(scope, document_id)})
        await self._flush_pending(head)
        return cast(Row | None, await self.heads.find_one(
            {"_id": _head_key(scope, document_id)},
        ))

    async def bootstrap(self, scope: CorpusScope, record: SourceRecord, *,
                        origin: str = "rg") -> SourceRevision:
        valid_id(record.document_id, "document ID")
        valid_id(record.revision, "revision")
        valid_id(origin, "origin")
        sections = self.validate_sections(record.sections)
        document_id = record.document_id
        existing = await self.current(scope, document_id)
        if existing:
            return existing
        document = document_reference(project_id=scope.project_id, corpus_id=scope.corpus_id,
                                      document_id=document_id, revision=record.revision,
                                      text="\n".join(sections))
        row: Row = {
            "_id": _revision_key(scope, document_id, record.revision),
            "project_id": scope.project_id, "corpus_id": scope.corpus_id,
            "document_id": document_id, "document": document.model_dump(),
            "sections": list(sections), "parent": None, "author_id": origin,
            "reason": "Original source", "origin": origin,
            "created_at": _now(), "activated": False,
            "fingerprint": _digest(("bootstrap", document.model_dump(), sections, origin)),
        }
        await self._insert_candidate(row)
        head: Row = {
            "_id": _head_key(scope, document_id), "project_id": scope.project_id,
            "corpus_id": scope.corpus_id, "document_id": document_id,
            "original_revision": record.revision, "current_revision": record.revision,
            "pending_revision": record.revision, "pending_parent": None, "sequence": 1,
        }
        try:
            await self.heads.insert_one(head)
            self._step("head")
        except DuplicateKeyError:
            pass
        await self._flush_pending(await self.heads.find_one({"_id": head["_id"]}))
        current = await self.current(scope, document_id)
        assert current is not None
        return current

    async def current(self, scope: CorpusScope, document_id: str) -> SourceRevision | None:
        valid_id(document_id, "document ID")
        head = await self._head(scope, document_id)
        if not head:
            return None
        result = await self.read_revision(scope, document_id, head["current_revision"])
        if result is None:
            raise RuntimeError("corpus head points to missing source")
        return result

    async def current_many(self, scope: CorpusScope,
                           ids: Sequence[str]) -> dict[str, SourceRevision]:
        if isinstance(ids, (str, bytes)) or len(ids) > 10_000:
            raise ValueError("source batch exceeds 10000 IDs")
        identifiers = tuple(ids)
        for identifier in identifiers:
            valid_id(identifier, "document ID")
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("source batch has duplicate IDs")
        if not identifiers:
            return {}
        heads = await self.heads.find({
            "project_id": scope.project_id, "corpus_id": scope.corpus_id,
            "document_id": {"$in": list(identifiers)},
        }).limit(len(identifiers) + 1).to_list(len(identifiers) + 1)
        if len(heads) > len(identifiers):
            raise RuntimeError("duplicate corpus heads")
        if not heads:
            return {}
        for head in heads:
            await self._flush_pending(head)
        keys = [_revision_key(scope, head["document_id"], head["current_revision"])
                for head in heads]
        rows = await self.revisions.find({"_id": {"$in": keys}}).limit(len(keys)).to_list(len(keys))
        by_id = {row["document_id"]: _as_revision(row) for row in rows}
        if len(by_id) != len(heads):
            raise RuntimeError("corpus head points to missing source")
        return {identifier: by_id[identifier] for identifier in identifiers if identifier in by_id}

    async def read_revision(self, scope: CorpusScope, document_id: str,
                            revision: str) -> SourceRevision | None:
        valid_id(document_id, "document ID")
        valid_id(revision, "revision")
        row = await self.revisions.find_one({"_id": _revision_key(scope, document_id, revision)})
        return _as_revision(row) if row else None

    async def is_activated(self, scope: CorpusScope, document_id: str,
                           revision: str) -> bool:
        valid_id(document_id, "document ID")
        valid_id(revision, "revision")
        row = await self.revisions.find_one({
            "_id": _revision_key(scope, document_id, revision),
        }, {"activated": 1})
        if row and not row["activated"]:
            await self._head(scope, document_id)
            row = await self.revisions.find_one({"_id": row["_id"]}, {"activated": 1})
        return bool(row and row["activated"])

    async def original(self, scope: CorpusScope, document_id: str) -> DocumentRef | None:
        valid_id(document_id, "document ID")
        head = await self._head(scope, document_id)
        if not head:
            return None
        original = await self.read_revision(scope, document_id, head["original_revision"])
        if original is None:
            raise RuntimeError("corpus original source is missing")
        return original.document

    async def history(self, scope: CorpusScope, document_id: str, *,
                      limit: int = 50, before: str | None = None) -> tuple[SourceRevisionSummary, ...]:
        valid_id(document_id, "document ID")
        if not 1 <= limit <= 100:
            raise ValueError("history limit must be between 1 and 100")
        await self._head(scope, document_id)
        query: Row = {"project_id": scope.project_id, "corpus_id": scope.corpus_id,
                      "document_id": document_id, "activated": True}
        if before is not None:
            sequence, key = _parse_cursor(before)
            query["$or"] = [{"sequence": {"$lt": sequence}},
                            {"sequence": sequence, "_id": {"$lt": key}}]
        rows = await self.revisions.find(query, {"sections": 0, "fingerprint": 0}).sort([
            ("sequence", -1), ("_id", -1),
        ]).limit(limit).to_list(limit)
        return tuple(_as_summary(row) for row in rows)

    async def save(self, scope: CorpusScope, document_id: str, *,
                   sections: Sequence[str], expected_revision: str | None,
                   operation_id: str, author_id: str, reason: str) -> SourceRevision:
        valid_id(document_id, "document ID")
        if expected_revision is not None:
            valid_id(expected_revision, "expected revision")
        valid_id(operation_id, "operation ID")
        valid_id(author_id, "author ID")
        valid_id(reason, "reason", maximum=2000)
        parts = self.validate_sections(sections)
        revision = "edit-" + _digest((scope.project_id, scope.corpus_id, document_id, operation_id))
        key = _revision_key(scope, document_id, revision)
        fingerprint = _digest((expected_revision, parts, author_id, reason))
        previous = await self.revisions.find_one({"_id": key})
        if previous:
            if previous["fingerprint"] != fingerprint:
                raise ValueError("operation ID reused with different source data")
            if await self.is_activated(scope, document_id, revision):
                return _as_revision(previous)
        parent = None
        if expected_revision is not None:
            old = await self.read_revision(scope, document_id, expected_revision)
            if old is None or not await self.is_activated(scope, document_id, expected_revision):
                raise LookupError("expected source revision does not exist")
            parent = old.document
        head = await self._head(scope, document_id)
        if not previous and head and head["current_revision"] == expected_revision:
            current = await self.current(scope, document_id)
            if current is not None and current.sections == parts:
                raise ValueError("source save has no section changes")
        document = document_reference(project_id=scope.project_id, corpus_id=scope.corpus_id,
                                      document_id=document_id, revision=revision,
                                      text="\n".join(parts))
        row: Row = {
            "_id": key, "project_id": scope.project_id, "corpus_id": scope.corpus_id,
            "document_id": document_id, "document": document.model_dump(),
            "sections": list(parts), "parent": parent.model_dump() if parent else None,
            "author_id": author_id, "reason": reason, "origin": "manual",
            "created_at": _now(), "activated": False,
            "fingerprint": fingerprint,
        }
        if not previous:
            await self._insert_candidate(row)
        if expected_revision is None and head is None:
            try:
                await self.heads.insert_one({
                    "_id": _head_key(scope, document_id),
                    "project_id": scope.project_id, "corpus_id": scope.corpus_id,
                    "document_id": document_id, "original_revision": revision,
                    "current_revision": revision, "pending_revision": revision,
                    "pending_parent": None, "sequence": 1,
                })
                self._step("head")
            except DuplicateKeyError:
                pass
        elif head and head["current_revision"] == expected_revision:
            result = await self.heads.update_one({
                "_id": head["_id"], "current_revision": expected_revision,
                "pending_revision": None, "sequence": head["sequence"],
            }, {"$set": {"current_revision": revision,
                         "pending_revision": revision,
                         "pending_parent": expected_revision,
                         "sequence": head["sequence"] + 1}})
            if result.modified_count:
                self._step("head")
        await self._flush_pending(await self.heads.find_one({"_id": _head_key(scope, document_id)}))
        if await self.is_activated(scope, document_id, revision):
            committed = await self.read_revision(scope, document_id, revision)
            assert committed is not None
            return committed
        current = await self.current(scope, document_id)
        raise SourceConflict("source revision changed; review both revisions",
                             current.document if current else None, document)
