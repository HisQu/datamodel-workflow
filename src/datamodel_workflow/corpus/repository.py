"""Bounded source journal and recoverable current pointers on standalone Mongo."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pymongo.read_concern import ReadConcern

from ..content_hash import utf8_sha256
from ..projects.corpus_sources import SourceRecord
from ..text_references import DocumentRef, document_reference, require_document_text
from .models import (
    CorpusScope,
    SourceConflict,
    SourceRevision,
    SourceRevisionSummary,
    utc_timestamp,
    valid_id,
)
from .visibility import CorpusUnavailable, CorpusVisibility, scope_key

Row = dict[str, Any]
MAX_LISTING_CURSOR = 2048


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
    created = utc_timestamp(row["created_at"])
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
    created = utc_timestamp(row["created_at"])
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


def _listing_cursor(scope: CorpusScope, version: int, document_id: str) -> str:
    value = json.dumps((scope_key(scope), version, document_id),
                       ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(value.encode("utf-8")).decode("ascii").rstrip("=")


def _parse_listing_cursor(value: str, scope: CorpusScope) -> tuple[int, str]:
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_LISTING_CURSOR:
        raise ValueError("invalid source listing cursor")
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        encoded_scope, version, document_id = json.loads(raw.decode("utf-8"))
        if (encoded_scope != scope_key(scope)
                or type(version) is not int or version < 0):
            raise ValueError
        valid_id(document_id, "document ID")
        if _listing_cursor(scope, version, document_id) != value:
            raise ValueError
        return version, document_id
    except (ValueError, TypeError, UnicodeError) as error:
        raise ValueError("invalid source listing cursor") from error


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
        self.visibility = CorpusVisibility(database)
        self.max_sections = max_sections
        self.max_characters = max_characters
        self.after_step = after_step

    def validate_sections(self, sections: Sequence[str]) -> tuple[str, ...]:
        """Validate exactly the text and section limits that save will enforce."""
        return _validate_sections(sections, self.max_sections, self.max_characters)

    def candidate_row(self, scope: CorpusScope, document_id: str, *,
                      sections: Sequence[str], revision: str, parent: DocumentRef | None,
                      author_id: str, reason: str, origin: str,
                      fingerprint: str) -> Row:
        """Build the one immutable source revision shape for edits and imports."""
        valid_id(document_id, "document ID")
        valid_id(revision, "revision")
        valid_id(author_id, "author ID")
        valid_id(reason, "reason", maximum=2000)
        valid_id(origin, "origin")
        parts = self.validate_sections(sections)
        document = document_reference(
            project_id=scope.project_id, corpus_id=scope.corpus_id,
            document_id=document_id, revision=revision, text="\n".join(parts),
        )
        return {
            "_id": _revision_key(scope, document_id, revision),
            "project_id": scope.project_id, "corpus_id": scope.corpus_id,
            "document_id": document_id, "document": document.model_dump(),
            "sections": list(parts), "parent": parent.model_dump() if parent else None,
            "author_id": author_id, "reason": reason, "origin": origin,
            "created_at": _now(), "activated": False, "fingerprint": fingerprint,
        }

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

    async def visibility_version(self, scope: CorpusScope) -> int:
        return await self.visibility.version(scope)

    async def advance_visibility(self, scope: CorpusScope, *, expected_version: int | None,
                                 session: Any) -> int:
        return await self.visibility.advance(scope, expected_version=expected_version,
                                             session=session)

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
        row = self.candidate_row(
            scope, document_id, sections=sections, revision=record.revision, parent=None,
            author_id=origin, reason="Original source", origin=origin,
            fingerprint=_digest(("bootstrap", document.model_dump(), sections, origin)),
        )
        await self._insert_candidate(row)
        head: Row = {
            "_id": _head_key(scope, document_id), "project_id": scope.project_id,
            "corpus_id": scope.corpus_id, "document_id": document_id,
            "original_revision": record.revision, "current_revision": record.revision,
            "pending_revision": record.revision, "pending_parent": None, "sequence": 1,
        }
        async def insert(session: Any) -> bool:
            await self.heads.insert_one(head, session=session)
            return True

        try:
            inserted = await self.visibility.commit(scope, insert)
        except DuplicateKeyError:
            inserted = False
        if inserted:
            self._step("head")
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

    async def _snapshot_heads(self, scope: CorpusScope, query: Row, *, limit: int,
                              sort: list[tuple[str, int]] | None = None,
                              with_revisions: bool = False) -> tuple[int, list[Row], list[Row]]:
        """Read one versioned page; repair a pending journal and retry if seen."""
        await self.visibility.require_transactions()
        for _ in range(3):
            async with (
                self.heads.database.client.start_session() as session,
                await session.start_transaction(read_concern=ReadConcern("snapshot")),
            ):
                version = await self.visibility.version(scope, session=session)
                cursor = self.heads.find(query, session=session)
                if sort:
                    cursor = cursor.sort(sort)
                heads = await cursor.limit(limit).to_list(limit)
                keys = ([_revision_key(scope, head["document_id"], head["current_revision"])
                         for head in heads] if with_revisions else [])
                rows = (await self.revisions.find({"_id": {"$in": keys}}, session=session)
                        .limit(len(keys)).to_list(len(keys)) if keys else [])
            pending = [head for head in heads if head.get("pending_revision")]
            if not pending:
                return version, heads, rows
            for head in pending:
                await self._flush_pending(head)
        raise CorpusUnavailable("corpus head repair did not settle; retry the same operation")

    async def read_heads(self, scope: CorpusScope, ids: Sequence[str]) -> dict[str, Row]:
        """Return a coherent bounded set of current head rows for import review."""
        _, heads = await self.read_heads_with_version(scope, ids)
        return heads

    async def read_heads_with_version(self, scope: CorpusScope,
                                      ids: Sequence[str]) -> tuple[int, dict[str, Row]]:
        """Read import bases and their corpus version in one Mongo snapshot."""
        identifiers = tuple(ids)
        if isinstance(ids, (str, bytes)) or len(identifiers) > 10_000:
            raise ValueError("source batch exceeds 10000 IDs")
        for identifier in identifiers:
            valid_id(identifier, "document ID")
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("source batch has duplicate IDs")
        version, heads, _ = await self._snapshot_heads(scope, {
            "project_id": scope.project_id, "corpus_id": scope.corpus_id,
            "document_id": {"$in": list(identifiers)},
        }, limit=len(identifiers) + 1)
        if len(heads) > len(identifiers):
            raise RuntimeError("duplicate corpus heads")
        return version, {head["document_id"]: head for head in heads}

    async def current_many(self, scope: CorpusScope,
                           ids: Sequence[str]) -> dict[str, SourceRevision]:
        heads = await self.read_heads(scope, ids)
        if not heads:
            return {}
        keys = [_revision_key(scope, head["document_id"], head["current_revision"])
                for head in heads.values()]
        rows = await self.revisions.find({"_id": {"$in": keys}}).limit(len(keys)).to_list(len(keys))
        by_id = {row["document_id"]: _as_revision(row) for row in rows}
        if len(by_id) != len(heads):
            raise RuntimeError("corpus head points to missing source")
        return {identifier: by_id[identifier] for identifier in ids if identifier in by_id}

    async def list_current(self, scope: CorpusScope, *, limit: int = 50,
                           after: str | None = None) -> tuple[tuple[SourceRevision, ...], str | None]:
        """List a consistent page of managed records in document-ID order."""
        if not 1 <= limit <= 100:
            raise ValueError("source listing limit must be between 1 and 100")
        cursor_version, cursor_id = (_parse_listing_cursor(after, scope)
                                     if after is not None else (None, None))
        query: Row = {"project_id": scope.project_id, "corpus_id": scope.corpus_id}
        if after is not None:
            query["document_id"] = {"$gt": cursor_id}
        version, heads, rows = await self._snapshot_heads(
            scope, query, limit=limit + 1, sort=[("document_id", 1)],
            with_revisions=True,
        )
        if cursor_version is not None and cursor_version != version:
            raise SourceConflict("source listing cursor is stale; restart listing", None)
        page = heads[:limit]
        if not page:
            return (), None
        by_id = {row["document_id"]: _as_revision(row) for row in rows}
        if any(head["document_id"] not in by_id for head in page):
            raise RuntimeError("corpus head points to missing source")
        result = tuple(by_id[head["document_id"]] for head in page)
        next_after = _listing_cursor(scope, version, page[-1]["document_id"]) if len(heads) > limit else None
        return result, next_after

    async def read_revision(self, scope: CorpusScope, document_id: str,
                            revision: str, *, include_staged: bool = False) -> SourceRevision | None:
        valid_id(document_id, "document ID")
        valid_id(revision, "revision")
        row = await self.revisions.find_one({"_id": _revision_key(scope, document_id, revision)})
        if row and row["origin"] == "import" and not row["activated"] and not include_staged:
            return None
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
        row = self.candidate_row(
            scope, document_id, sections=parts, revision=revision, parent=parent,
            author_id=author_id, reason=reason, origin="manual", fingerprint=fingerprint,
        )
        if not previous:
            await self._insert_candidate(row)
        if expected_revision is None and head is None:
            async def insert(session: Any) -> bool:
                await self.heads.insert_one({
                    "_id": _head_key(scope, document_id),
                    "project_id": scope.project_id, "corpus_id": scope.corpus_id,
                    "document_id": document_id, "original_revision": revision,
                    "current_revision": revision, "pending_revision": revision,
                    "pending_parent": None, "sequence": 1,
                }, session=session)
                return True

            try:
                inserted = await self.visibility.commit(scope, insert)
            except DuplicateKeyError:
                inserted = False
            if inserted:
                self._step("head")
        elif head and head["current_revision"] == expected_revision:
            async def replace(session: Any) -> bool:
                result = await self.heads.update_one({
                    "_id": head["_id"], "current_revision": expected_revision,
                    "pending_revision": None, "sequence": head["sequence"],
                }, {"$set": {"current_revision": revision,
                             "pending_revision": revision,
                             "pending_parent": expected_revision,
                             "sequence": head["sequence"] + 1}}, session=session)
                return bool(result.modified_count)

            committed_head = await self.visibility.commit(scope, replace)
            if committed_head:
                self._step("head")
        await self._flush_pending(await self.heads.find_one({"_id": _head_key(scope, document_id)}))
        if await self.is_activated(scope, document_id, revision):
            committed = await self.read_revision(scope, document_id, revision)
            assert committed is not None
            return committed
        current = await self.current(scope, document_id)
        raise SourceConflict("source revision changed; review both revisions",
                             current.document if current else None, document)
