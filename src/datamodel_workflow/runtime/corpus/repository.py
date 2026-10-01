"""Versioned corpus reads and manual-edit publication over MongoDB snapshots."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pymongo.read_concern import ReadConcern

from ...corpus.sources import SourceRecord
from datamodel_workflow.core.text_references import DocumentRef, document_reference
from .derivative_store import DerivativeStore
from .generation_members import GenerationMembers, document_id_filter
from ...corpus.revision_encoding import (
    source_revision_from_row,
    source_summary_from_row,
    corpus_identity_sha256,
    head_storage_key,
    encode_source_listing_cursor,
    corpus_timestamp,
    decode_source_history_cursor,
    decode_source_listing_cursor,
    revision_storage_key,
    validate_source_sections,
)
from ...corpus.models import (
    CorpusScope,
    RevisionCandidate,
    SourceConflict,
    SourceRevision,
    SourceRevisionSummary,
    valid_request_id,
)
from ...corpus.models import CorpusUnavailable
from .visibility import CorpusVisibility

Row = dict[str, Any]


@asynccontextmanager
async def _read_snapshot(database: Any) -> AsyncIterator[Any]:
    """One point-in-time read; never commit an otherwise read-only transaction."""
    async with database.client.start_session() as session:
        await session.start_transaction(read_concern=ReadConcern("snapshot"))
        try:
            yield session
        finally:
            if session.in_transaction:
                await session.abort_transaction()


class CorpusRepository:
    """Resolve source revisions through local heads and published generation refs.

    Manual edits use a recoverable head journal; imports publish by one source
    pointer switch. The shared visibility version fences both publications.
    """

    def __init__(
        self,
        database: Any,
        *,
        max_sections: int = 1000,
        max_characters: int = 200_000,
        after_step: Callable[[str], None] | None = None,
    ) -> None:
        if max_sections < 1 or max_characters < 1:
            raise IntegrityViolation("source limits must be positive")
        self.revisions: Any = database["corpus_revisions"]
        self.heads: Any = database["corpus_heads"]
        self.generations = GenerationMembers(database)
        self.derivatives = DerivativeStore(database, self)
        self.visibility = CorpusVisibility(database)
        self.max_sections = max_sections
        self.max_characters = max_characters
        self.after_step = after_step

    def validate_sections(self, sections: Sequence[str]) -> tuple[str, ...]:
        """Validate exactly the text and section limits that save will enforce."""
        return validate_source_sections(
            sections, self.max_sections, self.max_characters
        )

    def candidate_row(self, scope: CorpusScope, candidate: RevisionCandidate) -> Row:
        """Build the one immutable source revision shape for edits and imports."""
        document_id, revision = candidate.document_id, candidate.revision
        author_id, reason, origin = (
            candidate.author_id,
            candidate.reason,
            candidate.origin,
        )
        sections, parent, fingerprint = (
            candidate.sections,
            candidate.parent,
            candidate.fingerprint,
        )
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        valid_request_id(revision, "revision", code="corpus.source.revision")
        valid_request_id(author_id, "author ID", code="corpus.source.author_id")
        valid_request_id(reason, "reason", code="corpus.source.reason", maximum=2000)
        valid_request_id(origin, "origin", code="corpus.source.origin")
        parts = self.validate_sections(sections)
        document = document_reference(
            project_id=scope.project_id,
            corpus_id=scope.corpus_id,
            document_id=document_id,
            revision=revision,
            text="\n".join(parts),
        )
        return {
            "_id": revision_storage_key(scope, document_id, revision),
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": document_id,
            "document": document.model_dump(),
            "sections": list(parts),
            "parent": parent.model_dump() if parent else None,
            "author_id": author_id,
            "reason": reason,
            "origin": origin,
            "created_at": corpus_timestamp(),
            "activated": False,
            "fingerprint": fingerprint,
        }

    def _step(self, name: str) -> None:
        if self.after_step:
            self.after_step(name)

    async def ensure_indexes(self) -> None:
        await self.generations.ensure_indexes()
        await self.derivatives.ensure_indexes()
        await self.revisions.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("document_id", 1),
                ("activated", 1),
                ("sequence", -1),
                ("_id", -1),
            ]
        )
        await self.revisions.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("sections", "text"),
            ],
            default_language="none",
        )
        await self.heads.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("document_id", 1),
            ],
            unique=True,
        )

    async def visibility_version(self, scope: CorpusScope) -> int:
        return await self.visibility.version(scope)

    async def advance_visibility(
        self, scope: CorpusScope, *, expected_version: int | None, session: Any
    ) -> int:
        return await self.visibility.advance(
            scope, expected_version=expected_version, session=session
        )

    async def insert_candidate(self, row: Row) -> Row:
        """Insert an inert revision or verify its exact idempotent replay receipt."""
        try:
            await self.revisions.insert_one(row)
        except DuplicateKeyError:
            existing = await self.revisions.find_one({"_id": row["_id"]})
            if existing is None or existing["fingerprint"] != row["fingerprint"]:
                raise InvalidRequest(
                    "operation ID or revision reused with different source data",
                    code="corpus.source.revision_reuse",
                ) from None
            return cast(Row, existing)
        self._step("candidate")
        return row

    async def _flush_pending(self, head: Row | None) -> None:
        if not head or not head.get("pending_revision"):
            return
        revision = head["pending_revision"]
        if head["current_revision"] != revision:
            raise IntegrityViolation("corpus head has inconsistent pending revision")
        with stored_data_errors():
            scope = CorpusScope(head["project_id"], head["corpus_id"])
        key = revision_storage_key(scope, head["document_id"], revision)
        candidate = await self.revisions.find_one({"_id": key})
        if (
            candidate is None
            or candidate["document"]["revision"] != revision
            or (candidate["parent"]["revision"] if candidate["parent"] else None)
            != head["pending_parent"]
        ):
            raise IntegrityViolation("corpus head points to an invalid candidate")
        await self.revisions.update_one(
            {"_id": key, "activated": False},
            {
                "$set": {
                    "activated": True,
                    "sequence": head.get(
                        "pending_visibility_version",
                        head["sequence"],
                    ),
                }
            },
        )
        self._step("activated")
        await self.heads.update_one(
            {
                "_id": head["_id"],
                "current_revision": revision,
                "pending_revision": revision,
            },
            {"$set": {"pending_revision": None, "pending_parent": None}},
        )
        self._step("cleared")

    async def recover_head(self, scope: CorpusScope, document_id: str) -> Row | None:
        """Complete a pending manual publication before returning the current head."""
        head = await self.heads.find_one({"_id": head_storage_key(scope, document_id)})
        await self._flush_pending(head)
        return cast(
            Row | None,
            await self.heads.find_one(
                {"_id": head_storage_key(scope, document_id)},
            ),
        )

    async def bootstrap(
        self, scope: CorpusScope, record: SourceRecord, *, origin: str = "rg"
    ) -> SourceRevision:
        valid_request_id(
            record.document_id, "document ID", code="corpus.source.document_id"
        )
        valid_request_id(record.revision, "revision", code="corpus.source.revision")
        valid_request_id(origin, "origin", code="corpus.source.origin")
        sections = self.validate_sections(record.sections)
        document_id = record.document_id
        existing = await self.current(scope, document_id)
        if existing:
            return existing
        document = document_reference(
            project_id=scope.project_id,
            corpus_id=scope.corpus_id,
            document_id=document_id,
            revision=record.revision,
            text="\n".join(sections),
        )
        row = self.candidate_row(
            scope,
            RevisionCandidate(
                document_id=document_id,
                sections=sections,
                revision=record.revision,
                parent=None,
                author_id=origin,
                reason="Original source",
                origin=origin,
                fingerprint=corpus_identity_sha256(
                    ("bootstrap", document.model_dump(), sections, origin)
                ),
            ),
        )
        await self.insert_candidate(row)
        head: Row = {
            "_id": head_storage_key(scope, document_id),
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": document_id,
            "original_revision": record.revision,
            "current_revision": record.revision,
            "pending_revision": record.revision,
            "pending_parent": None,
            "sequence": 1,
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

    async def current(
        self, scope: CorpusScope, document_id: str
    ) -> SourceRevision | None:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        return (await self.current_many(scope, (document_id,))).get(document_id)

    async def _snapshot_heads(
        self,
        scope: CorpusScope,
        query: Row,
        *,
        limit: int,
        sort: list[tuple[str, int]] | None = None,
        with_revisions: bool = False,
    ) -> tuple[int, list[Row], list[Row]]:
        """Read one versioned page; repair a pending journal and retry if seen."""
        await self.visibility.require_transactions()
        for _ in range(3):
            async with _read_snapshot(self.heads.database) as session:
                version = await self.visibility.version(scope, session=session)
                cursor = self.heads.find(query, session=session)
                if sort:
                    cursor = cursor.sort(sort)
                heads = await cursor.limit(limit).to_list(limit)
                keys = (
                    [
                        revision_storage_key(
                            scope, head["document_id"], head["current_revision"]
                        )
                        for head in heads
                    ]
                    if with_revisions
                    else []
                )
                rows = (
                    await self.revisions.find({"_id": {"$in": keys}}, session=session)
                    .limit(len(keys))
                    .to_list(len(keys))
                    if keys
                    else []
                )
            pending = [head for head in heads if head.get("pending_revision")]
            if not pending:
                return version, heads, rows
            for head in pending:
                await self._flush_pending(head)
        raise CorpusUnavailable(
            "corpus head repair did not settle; retry the same operation"
        )

    async def read_heads(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> dict[str, Row]:
        """Return a coherent bounded set of current head rows for import review."""
        _, heads = await self.read_heads_with_version(scope, ids)
        return heads

    async def read_heads_with_version(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> tuple[int, dict[str, Row]]:
        """Read import bases and their corpus version in one Mongo snapshot."""
        identifiers = tuple(ids)
        if isinstance(ids, (str, bytes)) or len(identifiers) > 10_000:
            raise InvalidRequest(
                "source batch exceeds 10000 IDs", code="corpus.source.batch_limit"
            )
        for identifier in identifiers:
            valid_request_id(
                identifier, "document ID", code="corpus.source.document_id"
            )
        if len(set(identifiers)) != len(identifiers):
            raise InvalidRequest(
                "source batch has duplicate IDs", code="corpus.source.duplicate_ids"
            )
        version, heads, _ = await self._snapshot_heads(
            scope,
            {
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "document_id": {"$in": list(identifiers)},
            },
            limit=len(identifiers) + 1,
        )
        if len(heads) > len(identifiers):
            raise IntegrityViolation("duplicate corpus heads")
        return version, {head["document_id"]: head for head in heads}

    async def current_many(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> dict[str, SourceRevision]:
        _, current = await self.current_many_with_version(scope, ids)
        return current

    async def current_many_with_version(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> tuple[int, dict[str, SourceRevision]]:
        identifiers = self._current_ids(ids)
        if not identifiers:
            return await self.visibility_version(scope), {}
        await self.visibility.require_transactions()
        for _ in range(3):
            version, heads, rows, count = await self._current_snapshot(
                scope, identifiers
            )
            pending = [head for head in heads if head.get("pending_revision")]
            if pending:
                for head in pending:
                    await self._flush_pending(head)
                continue
            return version, self._current_revisions(identifiers, rows, count)
        raise CorpusUnavailable(
            "corpus head repair did not settle; retry the same operation"
        )

    async def current_references(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> tuple[int, dict[str, DocumentRef]]:
        """Read exact managed pins without repairing or bootstrapping source evidence."""
        identifiers = self._current_ids(ids)
        await self.visibility.require_transactions()
        version, heads, rows, count = await self._current_snapshot(scope, identifiers)
        if any(head.get("pending_revision") for head in heads):
            raise CorpusUnavailable("source publication is pending; retry the preview")
        current = self._current_revisions(identifiers, rows, count)
        return version, {
            identifier: row.document for identifier, row in current.items()
        }

    async def visible_references(
        self, scope: CorpusScope, references: Sequence[DocumentRef]
    ) -> set[DocumentRef]:
        """Check current or published historical pins without recovering journals."""
        selected = tuple(dict.fromkeys(references))
        _, current = await self.current_references(
            scope, tuple(dict.fromkeys(reference.document_id for reference in selected))
        )
        visible = set()
        for reference in selected:
            if (reference.project_id, reference.corpus_id) != (
                scope.project_id,
                scope.corpus_id,
            ):
                continue
            if reference.document_id not in current:
                continue
            if current[reference.document_id] == reference:
                visible.add(reference)
                continue
            row = await self.revisions.find_one(
                {
                    "_id": revision_storage_key(
                        scope, reference.document_id, reference.revision
                    )
                }
            )
            if await self._published_revision(
                scope, reference.document_id, reference.revision, row
            ):
                assert row is not None
                if source_revision_from_row(row).document == reference:
                    visible.add(reference)
        return visible

    async def _published_revision(
        self,
        scope: CorpusScope,
        document_id: str,
        revision: str,
        row: Row | None,
        *,
        session: Any = None,
    ) -> bool:
        return bool(
            row
            and (
                row["activated"]
                or await self.generations.published(
                    scope, document_id, revision, session=session
                )
            )
        )

    @staticmethod
    def _current_ids(ids: Sequence[str]) -> tuple[str, ...]:
        identifiers = tuple(ids)
        if isinstance(ids, (str, bytes)) or len(identifiers) > 10_000:
            raise InvalidRequest(
                "source batch exceeds 10000 IDs", code="corpus.source.batch_limit"
            )
        for identifier in identifiers:
            valid_request_id(
                identifier, "document ID", code="corpus.source.document_id"
            )
        if len(set(identifiers)) != len(identifiers):
            raise InvalidRequest(
                "source batch has duplicate IDs", code="corpus.source.duplicate_ids"
            )
        return identifiers

    async def _current_snapshot(
        self, scope: CorpusScope, identifiers: tuple[str, ...]
    ) -> tuple[int, list[Row], list[Row], int]:
        async with _read_snapshot(self.heads.database) as session:
            version = await self.visibility.version(scope, session=session)
            heads = (
                await self.heads.find(
                    {
                        "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id,
                        "document_id": {"$in": list(identifiers)},
                    },
                    session=session,
                )
                .limit(len(identifiers) + 1)
                .to_list(len(identifiers) + 1)
            )
            if len(heads) > len(identifiers):
                raise IntegrityViolation("duplicate corpus heads")
            members = await self.generations.current_members(
                scope, identifiers, session=session
            )
            head_by_id = {head["document_id"]: head for head in heads}
            selected = {
                identifier: self.effective_revision(
                    head_by_id.get(identifier), members.get(identifier)
                )
                for identifier in identifiers
            }
            keys = [
                revision_storage_key(scope, identifier, revision)
                for identifier, revision in selected.items()
                if revision
            ]
            rows = (
                await self.revisions.find({"_id": {"$in": keys}}, session=session)
                .limit(len(keys))
                .to_list(len(keys))
                if keys
                else []
            )
        return version, heads, rows, len(keys)

    @staticmethod
    def _current_revisions(
        identifiers: tuple[str, ...], rows: list[Row], count: int
    ) -> dict[str, SourceRevision]:
        by_id = {row["document_id"]: source_revision_from_row(row) for row in rows}
        if len(by_id) != count:
            raise IntegrityViolation("effective corpus revision is missing")
        return {
            identifier: by_id[identifier]
            for identifier in identifiers
            if identifier in by_id
        }

    @staticmethod
    def effective_revision(head: Row | None, member: Row | None) -> str | None:
        """Select the source revision visible through a manual head and generation."""
        if member is None:
            return head["current_revision"] if head else None
        if member["disposition"] == "removed":
            return None
        if (
            head is not None
            and head.get("upstream_source_key") == member["source_key"]
            and head["current_revision"] != head.get("upstream_revision")
        ):
            return cast(str, head["current_revision"])
        if head is not None and head.get("upstream_source_key") is None:
            if (
                head["current_revision"] == head["original_revision"]
                and member["original_revision"] == head["original_revision"]
            ):
                return cast(str, member["revision"])
            return cast(str, head["current_revision"])
        return cast(str, member["revision"])

    async def list_current(
        self,
        scope: CorpusScope,
        *,
        limit: int = 50,
        after: str | None = None,
        query_prefix: str = "",
    ) -> tuple[tuple[SourceRevision, ...], str | None]:
        """List a consistent page of managed records by literal document-ID prefix."""
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "source listing limit must be between 1 and 100",
                code="corpus.source.page_limit",
            )
        if not isinstance(query_prefix, str) or len(query_prefix) > 120:
            raise InvalidRequest(
                "source query prefix exceeds 120 characters",
                code="corpus.source.query_length",
            )
        cursor_version, cursor_id = (
            decode_source_listing_cursor(after, scope, query_prefix)
            if after is not None
            else (None, None)
        )
        await self.visibility.require_transactions()
        for _ in range(3):
            async with _read_snapshot(self.heads.database) as session:
                version = await self.visibility.version(scope, session=session)
                if cursor_version is not None and cursor_version != version:
                    raise SourceConflict(
                        "source listing cursor is stale; restart listing", None
                    )
                scan_after = cursor_id
                pending: list[Row] = []
                selected: dict[str, str] = {}
                while len(selected) <= limit:
                    query: Row = {
                        "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id,
                    }
                    query.update(document_id_filter(scan_after, query_prefix))
                    heads = (
                        await self.heads.find(query, session=session)
                        .sort(
                            "document_id",
                            1,
                        )
                        .limit(limit + 1)
                        .to_list(limit + 1)
                    )
                    members = await self.generations.list_candidates(
                        scope,
                        scan_after,
                        limit + 1,
                        session=session,
                        query_prefix=query_prefix,
                    )
                    head_by_id = {head["document_id"]: head for head in heads}
                    candidate_ids = sorted(set(head_by_id) | set(members))[: limit + 1]
                    if not candidate_ids:
                        break
                    for identifier in candidate_ids:
                        head = head_by_id.get(identifier)
                        if head and head.get("pending_revision"):
                            pending.append(head)
                        revision = self.effective_revision(
                            head, members.get(identifier)
                        )
                        if revision is not None:
                            selected[identifier] = revision
                    scan_after = candidate_ids[-1]
                keys = [
                    revision_storage_key(scope, identifier, revision)
                    for identifier, revision in selected.items()
                    if revision
                ]
                rows = (
                    await self.revisions.find(
                        {
                            "_id": {"$in": keys},
                        },
                        session=session,
                    )
                    .limit(len(keys))
                    .to_list(len(keys))
                    if keys
                    else []
                )
            if pending:
                for head in pending:
                    await self._flush_pending(head)
                continue
            by_id = {row["document_id"]: source_revision_from_row(row) for row in rows}
            if len(by_id) != len(keys):
                raise IntegrityViolation("effective corpus revision is missing")
            visible = [
                by_id[identifier] for identifier in selected if identifier in by_id
            ]
            page = tuple(visible[:limit])
            next_after = (
                encode_source_listing_cursor(
                    scope, version, page[-1].document.document_id, query_prefix
                )
                if page and len(visible) > limit
                else None
            )
            return page, next_after
        raise CorpusUnavailable(
            "corpus head repair did not settle; retry the same operation"
        )

    async def read_revision(
        self,
        scope: CorpusScope,
        document_id: str,
        revision: str,
        *,
        include_staged: bool = False,
    ) -> SourceRevision | None:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        valid_request_id(revision, "revision", code="corpus.source.revision")
        row = await self.revisions.find_one(
            {"_id": revision_storage_key(scope, document_id, revision)}
        )
        if (
            row
            and row["origin"] == "import"
            and not row["activated"]
            and not include_staged
            and not await self.generations.published(
                scope,
                document_id,
                revision,
                session=None,
            )
        ):
            return None
        return source_revision_from_row(row) if row else None

    async def read_recorded_revision(
        self,
        scope: CorpusScope,
        document_id: str,
        revision: str,
        *,
        include_staged: bool = False,
    ) -> SourceRevision | None:
        """Resolve identities selected from stored records using the integrity contract."""
        with stored_data_errors():
            return await self.read_revision(
                scope, document_id, revision, include_staged=include_staged
            )

    async def is_activated(
        self, scope: CorpusScope, document_id: str, revision: str
    ) -> bool:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        valid_request_id(revision, "revision", code="corpus.source.revision")
        row = await self.revisions.find_one(
            {
                "_id": revision_storage_key(scope, document_id, revision),
            },
            {"activated": 1},
        )
        if row and not row["activated"]:
            await self.recover_head(scope, document_id)
            row = await self.revisions.find_one({"_id": row["_id"]}, {"activated": 1})
        if row and row["activated"]:
            return True
        return bool(
            row
            and await self.generations.published(
                scope,
                document_id,
                revision,
                session=None,
            )
        )

    async def original(
        self, scope: CorpusScope, document_id: str
    ) -> DocumentRef | None:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        head = await self.recover_head(scope, document_id)
        if head:
            revision = head["original_revision"]
        else:
            member = (
                await self.generations.current_members(
                    scope,
                    (document_id,),
                    session=None,
                )
            ).get(document_id)
            if member is None or member["disposition"] == "removed":
                return None
            revision = member["original_revision"]
        original = await self.read_recorded_revision(scope, document_id, revision)
        if original is None:
            raise IntegrityViolation("corpus original source is missing")
        return original.document

    async def source_view(
        self,
        scope: CorpusScope,
        document_id: str,
        selected_revision: str | None = None,
    ) -> tuple[SourceRevision, SourceRevision, DocumentRef, bool]:
        """Resolve displayed current, exact pin, original and publication in one snapshot."""
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        if selected_revision is not None:
            valid_request_id(
                selected_revision, "revision", code="corpus.source.revision"
            )
        await self.visibility.require_transactions()
        for _ in range(3):
            async with _read_snapshot(self.heads.database) as session:
                head = await self.heads.find_one(
                    {
                        "_id": head_storage_key(scope, document_id),
                    },
                    session=session,
                )
                member = (
                    await self.generations.current_members(
                        scope,
                        (document_id,),
                        session=session,
                    )
                ).get(document_id)
                current_id = self.effective_revision(head, member)
                if current_id is None:
                    raise ResourceNotFound("source document not found")
                assert head is not None or member is not None
                original_id = (
                    head["original_revision"]
                    if head
                    else member["original_revision"]
                    if member
                    else current_id
                )
                selected_id = selected_revision or current_id
                ids = {current_id, original_id, selected_id}
                keys = [
                    revision_storage_key(scope, document_id, revision)
                    for revision in ids
                ]
                rows = (
                    await self.revisions.find(
                        {
                            "_id": {"$in": keys},
                        },
                        session=session,
                    )
                    .limit(len(keys))
                    .to_list(len(keys))
                )
                by_revision = {row["document"]["revision"]: row for row in rows}
                selected_row = by_revision.get(selected_id)
                activated = await self._published_revision(
                    scope, document_id, selected_id, selected_row, session=session
                )
            if head and head.get("pending_revision"):
                await self._flush_pending(head)
                continue
            if selected_row is None:
                raise ResourceNotFound("source revision not found")
            if not activated and selected_row["origin"] == "import":
                raise ResourceNotFound("source revision not found")
            if current_id not in by_revision or original_id not in by_revision:
                raise IntegrityViolation("source view points to missing revision")
            return (
                source_revision_from_row(selected_row),
                source_revision_from_row(by_revision[current_id]),
                DocumentRef.model_validate(by_revision[original_id]["document"]),
                activated,
            )
        raise CorpusUnavailable(
            "corpus head repair did not settle; retry the same operation"
        )

    async def history(
        self,
        scope: CorpusScope,
        document_id: str,
        *,
        limit: int = 50,
        before: str | None = None,
    ) -> tuple[SourceRevisionSummary, ...]:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "history limit must be between 1 and 100",
                code="corpus.history.page_limit",
            )
        await self.recover_head(scope, document_id)
        query: Row = {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": document_id,
            "activated": True,
        }
        if before is not None:
            sequence, key = decode_source_history_cursor(before)
            query["$or"] = [
                {"sequence": {"$lt": sequence}},
                {"sequence": sequence, "_id": {"$lt": key}},
            ]
        rows = (
            await self.revisions.find(query, {"sections": 0, "fingerprint": 0})
            .sort(
                [
                    ("sequence", -1),
                    ("_id", -1),
                ]
            )
            .limit(limit)
            .to_list(limit)
        )
        before_sequence = (
            decode_source_history_cursor(before)[0] if before is not None else None
        )
        members = await self.generations.published_for_document(
            scope,
            document_id,
            session=None,
            limit=limit,
            before_sequence=before_sequence,
        )
        by_revision = {row["document"]["revision"]: row for row in rows}
        missing = [member for member in members if member["_id"] not in by_revision]
        keys = [
            revision_storage_key(scope, document_id, member["_id"])
            for member in missing
        ]
        published = (
            await self.revisions.find(
                {
                    "_id": {"$in": keys},
                },
                {"sections": 0, "fingerprint": 0},
            )
            .limit(len(keys))
            .to_list(len(keys))
            if keys
            else []
        )
        published_by_revision = {row["document"]["revision"]: row for row in published}
        for member in members:
            revision = member["_id"]
            if revision in by_revision:
                continue
            row = published_by_revision.get(revision)
            if row is None:
                raise IntegrityViolation("published generation revision is missing")
            by_revision[revision] = {**row, "sequence": member["sequence"]}
        ordered = sorted(
            by_revision.values(),
            key=lambda row: (row["sequence"], row["_id"]),
            reverse=True,
        )
        if before is not None:
            sequence, key = decode_source_history_cursor(before)
            ordered = [
                row
                for row in ordered
                if (row["sequence"], row["_id"]) < (sequence, key)
            ]
        return tuple(source_summary_from_row(row) for row in ordered[:limit])

    async def _checked_save_state(
        self,
        scope: CorpusScope,
        document: DocumentRef,
        expected_revision: str | None,
        session: Any,
    ) -> tuple[Row | None, Row | None, int]:
        document_id = document.document_id
        latest_head = await self.heads.find_one(
            {
                "_id": head_storage_key(scope, document_id),
            },
            session=session,
        )
        latest_member = (
            await self.generations.current_members(
                scope,
                (document_id,),
                session=session,
            )
        ).get(document_id)
        effective = self.effective_revision(latest_head, latest_member)
        if effective != expected_revision:
            actual = (
                await self.revisions.find_one(
                    {
                        "_id": revision_storage_key(scope, document_id, effective),
                    },
                    session=session,
                )
                if effective
                else None
            )
            raise SourceConflict(
                "source revision changed; review both revisions",
                DocumentRef.model_validate(actual["document"]) if actual else None,
                document,
            )
        latest_version = await self.visibility.version(scope, session=session)
        return latest_head, latest_member, latest_version

    async def _commit_manual_head(
        self,
        scope: CorpusScope,
        document: DocumentRef,
        expected_revision: str | None,
        *,
        head: Row | None,
        current: SourceRevision | None,
    ) -> None:
        document_id, revision = document.document_id, document.revision
        if (
            head is None
            and (current.document.revision if current else None) == expected_revision
        ):

            async def insert(session: Any) -> bool:
                (
                    latest_head,
                    latest_member,
                    latest_version,
                ) = await self._checked_save_state(
                    scope,
                    document,
                    expected_revision,
                    session,
                )
                if latest_head is not None:
                    raise SourceConflict(
                        "source revision changed; review both revisions",
                        current.document if current else None,
                        document,
                    )
                await self.heads.insert_one(
                    {
                        "_id": head_storage_key(scope, document_id),
                        "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id,
                        "document_id": document_id,
                        "original_revision": (
                            latest_member["original_revision"]
                            if latest_member
                            else revision
                        ),
                        "current_revision": revision,
                        "pending_revision": revision,
                        "pending_parent": expected_revision,
                        "sequence": 1,
                        "pending_visibility_version": latest_version + 1,
                        **(
                            {
                                "upstream_source_key": latest_member["source_key"],
                                "upstream_revision": latest_member["revision"],
                            }
                            if latest_member
                            else {}
                        ),
                    },
                    session=session,
                )
                return True

            try:
                inserted = await self.visibility.commit(scope, insert)
            except DuplicateKeyError:
                inserted = False
            if inserted:
                self._step("head")
        elif (
            head
            and (current.document.revision if current else None) == expected_revision
        ):

            async def replace(session: Any) -> bool:
                (
                    latest_head,
                    latest_member,
                    latest_version,
                ) = await self._checked_save_state(
                    scope,
                    document,
                    expected_revision,
                    session,
                )
                if latest_head is None or latest_head.get("pending_revision"):
                    raise SourceConflict(
                        "source revision changed; review both revisions",
                        current.document if current else None,
                        document,
                    )
                result = await self.heads.update_one(
                    {
                        "_id": latest_head["_id"],
                        "current_revision": latest_head["current_revision"],
                        "pending_revision": None,
                        "sequence": latest_head["sequence"],
                    },
                    {
                        "$set": {
                            "current_revision": revision,
                            "pending_revision": revision,
                            "pending_parent": expected_revision,
                            "pending_visibility_version": latest_version + 1,
                            **(
                                {
                                    "upstream_source_key": latest_member["source_key"],
                                    "upstream_revision": latest_member["revision"],
                                }
                                if latest_member
                                else {}
                            ),
                            "sequence": latest_head["sequence"] + 1,
                        }
                    },
                    session=session,
                )
                return bool(result.modified_count)

            committed_head = await self.visibility.commit(scope, replace)
            if committed_head:
                self._step("head")

    async def save(
        self,
        scope: CorpusScope,
        document_id: str,
        *,
        sections: Sequence[str],
        expected_revision: str | None,
        operation_id: str,
        author_id: str,
        reason: str,
    ) -> SourceRevision:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        if expected_revision is not None:
            valid_request_id(
                expected_revision,
                "expected revision",
                code="corpus.source.expected_revision",
            )
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        valid_request_id(author_id, "author ID", code="corpus.source.author_id")
        valid_request_id(reason, "reason", code="corpus.source.reason", maximum=2000)
        parts = self.validate_sections(sections)
        revision = "edit-" + corpus_identity_sha256(
            (scope.project_id, scope.corpus_id, document_id, operation_id)
        )
        key = revision_storage_key(scope, document_id, revision)
        fingerprint = corpus_identity_sha256(
            (expected_revision, parts, author_id, reason)
        )
        previous = await self.revisions.find_one({"_id": key})
        if previous:
            if previous["fingerprint"] != fingerprint:
                raise InvalidRequest(
                    "operation ID reused with different source data",
                    code="corpus.source.operation_reuse",
                )
            if await self.is_activated(scope, document_id, revision):
                return source_revision_from_row(previous)
        parent = None
        if expected_revision is not None:
            old = await self.read_revision(scope, document_id, expected_revision)
            if old is None or not await self.is_activated(
                scope, document_id, expected_revision
            ):
                raise ResourceNotFound("expected source revision does not exist")
            parent = old.document
        _, current_rows = await self.current_many_with_version(scope, (document_id,))
        current = current_rows.get(document_id)
        head = await self.recover_head(scope, document_id)
        if (
            not previous
            and current
            and current.document.revision == expected_revision
            and current.sections == parts
        ):
            raise InvalidRequest(
                "source save has no section changes", code="corpus.source.unchanged"
            )
        document = document_reference(
            project_id=scope.project_id,
            corpus_id=scope.corpus_id,
            document_id=document_id,
            revision=revision,
            text="\n".join(parts),
        )
        row = self.candidate_row(
            scope,
            RevisionCandidate(
                document_id=document_id,
                sections=parts,
                revision=revision,
                parent=parent,
                author_id=author_id,
                reason=reason,
                origin="manual",
                fingerprint=fingerprint,
            ),
        )
        if not previous:
            await self.insert_candidate(row)

        await self._commit_manual_head(
            scope,
            document,
            expected_revision,
            head=head,
            current=current,
        )
        await self._flush_pending(
            await self.heads.find_one({"_id": head_storage_key(scope, document_id)})
        )
        if await self.is_activated(scope, document_id, revision):
            committed = await self.read_revision(scope, document_id, revision)
            assert committed is not None
            return committed
        current = await self.current(scope, document_id)
        raise SourceConflict(
            "source revision changed; review both revisions",
            current.document if current else None,
            document,
        )
