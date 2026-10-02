"""Reviewed derivative records beside, and pinned to, corpus source revisions."""

from __future__ import annotations

from datamodel_workflow.corpus.heads import effective_revision
from .head_state import source_head, generation_member

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)

import base64
import json
from datetime import datetime
from typing import Any, Protocol

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.text_references import DocumentRef
from ...corpus.derivatives import (
    LINES_RECIPE,
    DerivativeSummary,
    ReviewedDerivative,
    SegmentationProposal,
    segment_lines,
)
from ...corpus.models import (
    CorpusScope,
    SourceRevision,
    SourceConflict,
    utc_timestamp,
    valid_request_id,
)
from ...corpus.revision_encoding import (
    head_storage_key,
    corpus_timestamp,
    revision_storage_key,
)

from .generation_members import GenerationMembers
from .visibility import CorpusVisibility


class DerivativeSources(Protocol):
    """Source storage operations required to publish a reviewed derivative."""

    @property
    def max_sections(self) -> int: ...

    @property
    def heads(self) -> Any: ...

    @property
    def revisions(self) -> Any: ...

    @property
    def generations(self) -> GenerationMembers: ...

    @property
    def visibility(self) -> CorpusVisibility: ...

    async def read_revision(
        self, scope: CorpusScope, document_id: str, revision: str
    ) -> SourceRevision | None: ...

    async def recover_head(
        self, scope: CorpusScope, document_id: str
    ) -> dict[str, Any] | None: ...


class DerivativeStore:
    def __init__(self, database: Any, sources: DerivativeSources) -> None:
        self.records = database["corpus_derivatives"]
        self.sources = sources

    @staticmethod
    def _key(scope: CorpusScope, document_id: str, name: str, revision: str) -> str:
        return json_sha256(
            (scope.project_id, scope.corpus_id, document_id, name, revision)
        )

    @staticmethod
    def _cursor(scope: CorpusScope, document_id: str, row: dict[str, Any]) -> str:
        facts = (
            json_sha256((scope.project_id, scope.corpus_id, document_id)),
            utc_timestamp(row["reviewed_at"]).isoformat(),
            row["_id"],
        )
        encoded = json.dumps(facts, separators=(",", ":")).encode("ascii")
        return base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")

    @classmethod
    def _parse_cursor(
        cls, scope: CorpusScope, document_id: str, before: str
    ) -> tuple[datetime, str]:
        if not isinstance(before, str) or not 1 <= len(before) <= 2048:
            raise InvalidRequest(
                "invalid derivative cursor", code="corpus.derivative.cursor"
            )
        try:
            raw = base64.b64decode(
                before + "=" * (-len(before) % 4), altchars=b"-_", validate=True
            )
            scope_hash, instant, key = json.loads(raw.decode("ascii"))
            when = datetime.fromisoformat(instant)
            if (
                scope_hash
                != json_sha256((scope.project_id, scope.corpus_id, document_id))
                or when.tzinfo is None
                or len(key) != 64
            ):
                raise ValueError
            int(key, 16)
            if (
                cls._cursor(scope, document_id, {"reviewed_at": when, "_id": key})
                != before
            ):
                raise ValueError
            return when, key
        except (ValueError, TypeError, UnicodeError) as error:
            raise InvalidRequest(
                "invalid derivative cursor", code="corpus.derivative.cursor"
            ) from error

    async def ensure_indexes(self) -> None:
        await self.records.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("document_id", 1),
                ("reviewed_at", -1),
                ("_id", -1),
            ]
        )

    async def _reconstruct(
        self,
        scope: CorpusScope,
        source_ref: DocumentRef,
        name: str,
        *,
        max_segments: int,
    ) -> SegmentationProposal:
        if (
            source_ref.project_id != scope.project_id
            or source_ref.corpus_id != scope.corpus_id
        ):
            raise IntegrityViolation("derivative parent belongs to another corpus")
        source = await self.sources.read_revision(
            scope, source_ref.document_id, source_ref.revision
        )
        if source is None or source.document != source_ref:
            raise IntegrityViolation("derivative parent source is missing or changed")
        return segment_lines(source, name, max_segments=max_segments)

    def _bound_source(
        self, scope: CorpusScope, document_id: str, row: dict[str, Any]
    ) -> DocumentRef:
        with stored_data_errors():
            source_ref = DocumentRef.model_validate(row["source"])
            if (
                row["_id"]
                != self._key(scope, document_id, row["name"], row["revision"])
                or row["project_id"] != scope.project_id
                or row["corpus_id"] != scope.corpus_id
                or row["document_id"] != document_id
                or source_ref.project_id != scope.project_id
                or source_ref.corpus_id != scope.corpus_id
                or source_ref.document_id != document_id
            ):
                raise IntegrityViolation(
                    "stored derivative identity does not match requested document"
                )
            return source_ref

    async def _decode(
        self, scope: CorpusScope, document_id: str, row: dict[str, Any]
    ) -> ReviewedDerivative:
        with stored_data_errors():
            source_ref = self._bound_source(scope, document_id, row)
            if (row["recipe_kind"], row["recipe_version"]) != (
                LINES_RECIPE.kind,
                LINES_RECIPE.version,
            ):
                raise IntegrityViolation("unsupported stored derivative recipe")
            proposal = await self._reconstruct(
                scope,
                source_ref,
                row["name"],
                max_segments=max(len(row["segments"]), 1),
            )
            encoded = [
                {
                    "reference": segment.reference.model_dump(),
                    "text_sha256": segment.text_sha256,
                }
                for segment in proposal.segments
            ]
            if (
                proposal.revision != row["revision"]
                or encoded != row["segments"]
                or len(encoded) != row["segment_count"]
            ):
                raise IntegrityViolation(
                    "derivative no longer matches its exact parent and recipe"
                )
            return ReviewedDerivative(
                proposal.name,
                proposal.revision,
                proposal.source,
                proposal.recipe_kind,
                proposal.recipe_version,
                proposal.segments,
                row["reviewed_by"],
                row["review_reason"],
                utc_timestamp(row["reviewed_at"]),
            )

    def _summary(
        self, scope: CorpusScope, document_id: str, row: dict[str, Any]
    ) -> DerivativeSummary:
        with stored_data_errors():
            return DerivativeSummary(
                row["name"],
                row["revision"],
                self._bound_source(scope, document_id, row),
                row["recipe_kind"],
                row["recipe_version"],
                row["segment_count"],
                row["reviewed_by"],
                row["review_reason"],
                utc_timestamp(row["reviewed_at"]),
            )

    async def read(
        self, scope: CorpusScope, document_id: str, name: str, revision: str
    ) -> ReviewedDerivative | None:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        valid_request_id(name, "derivative name", code="corpus.derivative.name")
        valid_request_id(
            revision, "derivative revision", code="corpus.derivative.revision"
        )
        row = await self.records.find_one(
            {
                "_id": self._key(scope, document_id, name, revision),
            }
        )
        return await self._decode(scope, document_id, row) if row else None

    async def list(
        self,
        scope: CorpusScope,
        document_id: str,
        *,
        limit: int = 50,
        before: str | None = None,
    ) -> tuple[tuple[DerivativeSummary, ...], str | None]:
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "derivative limit must be between 1 and 100",
                code="corpus.derivative.page_limit",
            )
        query: dict[str, Any] = {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": document_id,
        }
        if before is not None:
            when, key = self._parse_cursor(scope, document_id, before)
            query["$or"] = [
                {"reviewed_at": {"$lt": when}},
                {"reviewed_at": when, "_id": {"$lt": key}},
            ]
        rows = (
            await self.records.find(query, {"segments": 0})
            .sort(
                [
                    ("reviewed_at", -1),
                    ("_id", -1),
                ]
            )
            .limit(limit + 1)
            .to_list(limit + 1)
        )
        page = rows[:limit]
        next_before = (
            self._cursor(scope, document_id, page[-1]) if len(rows) > limit else None
        )
        return tuple(
            self._summary(scope, document_id, row) for row in page
        ), next_before

    async def save(
        self,
        scope: CorpusScope,
        proposal: SegmentationProposal,
        *,
        reviewed_by: str,
        review_reason: str,
    ) -> ReviewedDerivative:
        valid_request_id(
            reviewed_by, "reviewer ID", code="corpus.derivative.reviewer_id"
        )
        valid_request_id(
            review_reason,
            "review reason",
            code="corpus.derivative.review_reason",
            maximum=2000,
        )
        source = proposal.source
        reconstructed = await self._reconstruct(
            scope,
            source,
            proposal.name,
            max_segments=self.sources.max_sections,
        )
        if reconstructed != proposal:
            raise IntegrityViolation(
                "derivative proposal does not match its exact parent and recipe"
            )
        key = self._key(scope, source.document_id, proposal.name, proposal.revision)
        existing = await self.records.find_one({"_id": key})
        if existing:
            # A repeated review of identical material returns the first immutable
            # review. Its reviewer and reason are never silently overwritten.
            return await self._decode(scope, source.document_id, existing)
        await self.sources.recover_head(scope, source.document_id)
        row = {
            "_id": key,
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": source.document_id,
            "name": proposal.name,
            "revision": proposal.revision,
            "source": source.model_dump(),
            "recipe_kind": proposal.recipe_kind,
            "recipe_version": proposal.recipe_version,
            "segment_count": len(proposal.segments),
            "segments": [
                {
                    "reference": segment.reference.model_dump(),
                    "text_sha256": segment.text_sha256,
                }
                for segment in proposal.segments
            ],
            "reviewed_by": reviewed_by,
            "review_reason": review_reason,
            "reviewed_at": corpus_timestamp(),
        }

        async def publish(session: Any) -> bool:
            replay = await self.records.find_one({"_id": key}, session=session)
            if replay:
                return False
            head = await self.sources.heads.find_one(
                {
                    "_id": head_storage_key(scope, source.document_id),
                },
                session=session,
            )
            member = (
                await self.sources.generations.current_members(
                    scope,
                    (source.document_id,),
                    session=session,
                )
            ).get(source.document_id)
            current_id = effective_revision(
                source_head(head), generation_member(member)
            )
            if current_id != source.revision:
                actual = (
                    await self.sources.revisions.find_one(
                        {
                            "_id": revision_storage_key(
                                scope, source.document_id, current_id
                            ),
                        },
                        session=session,
                    )
                    if current_id
                    else None
                )
                raise SourceConflict(
                    "source changed since derivative preview",
                    DocumentRef.model_validate(actual["document"]) if actual else None,
                )
            await self.records.insert_one(row, session=session)
            return True

        try:
            await self.sources.visibility.commit(scope, publish)
        except DuplicateKeyError:
            # A concurrent identical review won publication. Resolve its
            # immutable receipt rather than turning a harmless replay into 503.
            if await self.records.find_one({"_id": key}) is None:
                raise
        committed = await self.records.find_one({"_id": key})
        assert committed is not None
        return await self._decode(scope, source.document_id, committed)
