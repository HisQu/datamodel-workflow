"""Stage source pages and publish reviewed generations by one pointer switch.

Candidate revisions and exact source bytes remain inert until a short MongoDB
transaction moves the source generation pointer and records an activation receipt.
"""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import asyncio
import hashlib
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any, cast

from bson import BSON
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from datamodel_workflow.core.text_references import document_reference
from .inputs import ImportLimits, ParsedImport, ParsedRecord
from .commands import (
    AbsenceDecisionCommand,
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)
from .absence import AbsenceDecisions
from .page_journal import PageJournal
from .staging import GenerationStager
from .review import ImportReviewer
from ..models import (
    CorpusScope,
    RevisionCandidate,
    SourceConflict,
    SourceRevision,
    valid_request_id,
)
from ..repository import CorpusRepository
from ..revision_encoding import (
    source_revision_from_row,
    corpus_identity_sha256,
    corpus_timestamp,
    revision_storage_key,
)

Row = dict[str, Any]
MAX_MANIFEST_BSON = 12_000_000


def _hash_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def import_source_key(scope: CorpusScope, source: Row) -> str:
    """Identify one external source within the installed corpus."""
    return corpus_identity_sha256(
        (
            scope.project_id,
            scope.corpus_id,
            source["kind"],
            source["connection_id"],
            source["locator"],
        )
    )


def import_operation_key(scope: CorpusScope, owner_id: str, operation_id: str) -> str:
    """Identify one owner's idempotent capture or scan operation."""
    return corpus_identity_sha256(
        (scope.project_id, scope.corpus_id, owner_id, operation_id)
    )


def _source_base(source_key: str, member: Row | None, head: Row | None) -> str | None:
    if (
        member
        and member["source_key"] == source_key
        and member["disposition"] == "present"
    ):
        return cast(str, member["revision"])
    if head and head.get("upstream_source_key") == source_key:
        return cast(str | None, head.get("upstream_revision"))
    return None


class ImportService:
    """Journal import operations around the authoritative corpus store."""

    def __init__(self, repository: CorpusRepository, limits: ImportLimits) -> None:
        self.corpus = repository
        self.limits = limits
        self.generation_stager = GenerationStager(repository, limits)
        self.reviewer = ImportReviewer(repository)
        self.absence = AbsenceDecisions(repository, self.reviewer)
        database = repository.heads.database
        self.journal = PageJournal(database)
        self.manifests: Any = database["corpus_import_manifests"]
        self.receipts: Any = database["corpus_import_receipts"]
        self.sources: Any = database["corpus_import_sources"]

    async def ensure_indexes(self) -> None:
        await self.corpus.ensure_indexes()
        await self.journal.ensure_indexes()
        await self.manifests.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("owner_id", 1),
                ("created_at", -1),
            ]
        )
        await self.receipts.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("owner_id", 1),
                ("activated_at", -1),
            ]
        )

    @staticmethod
    def _validate_page_identity(
        operation_id: str,
        request_sha256: str | None,
        after_id: str | None,
        next_after: str | None,
    ) -> None:
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        if request_sha256 is not None and (
            len(request_sha256) != 64
            or any(character not in "0123456789abcdef" for character in request_sha256)
        ):
            raise InvalidRequest(
                "request SHA-256 must be lowercase hexadecimal",
                code="corpus.import.request_hash",
            )
        for cursor in (after_id, next_after):
            if cursor is not None:
                valid_request_id(
                    cursor, "source page cursor", code="corpus.import.page_cursor"
                )

    def _validate_import_bytes(self, raw: bytes, parsed: ParsedImport) -> None:
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= self.limits.max_bytes:
            raise InvalidRequest(
                f"import requires 1 to {self.limits.max_bytes} original bytes",
                code="corpus.import.byte_limit",
            )
        if not 1 <= len(parsed.records) <= self.limits.max_records:
            raise InvalidRequest(
                f"import requires 1 to {self.limits.max_records} records",
                code="corpus.import.record_limit",
            )
        if parsed.source_sha256 != _hash_bytes(raw):
            raise IntegrityViolation("parsed input does not match original bytes")

    @staticmethod
    def _validate_source_details(
        source: Row,
        rights: Row | None,
        retrieved_at: datetime | None,
    ) -> tuple[Row, datetime]:
        if set(source) - {"kind", "connection_id", "locator", "upstream_revision"}:
            raise InvalidRequest(
                "source descriptor contains unsupported fields",
                code="corpus.import.source_fields",
            )
        for name, code in (
            ("kind", "corpus.import.source_kind_id"),
            ("connection_id", "corpus.import.connection_id"),
            ("locator", "corpus.import.locator"),
        ):
            valid_request_id(source.get(name), name, code=code)  # type: ignore[arg-type]
        if source.get("upstream_revision") is not None:
            valid_request_id(
                source["upstream_revision"],
                "upstream revision",
                code="corpus.import.upstream_revision",
            )
        if source["kind"] not in {"upload", "installed_mongo"}:
            raise InvalidRequest(
                "source kind is not installed", code="corpus.import.source_kind"
            )
        rights = rights or {}
        if set(rights) - {"license", "attribution"} or any(
            not isinstance(value, str) or len(value) > 2000 for value in rights.values()
        ):
            raise InvalidRequest(
                "rights metadata is invalid", code="corpus.import.rights"
            )
        retrieved_at = retrieved_at or corpus_timestamp()
        if retrieved_at.tzinfo is None:
            raise InvalidRequest(
                "retrieval time must be timezone-aware",
                code="corpus.import.retrieval_timezone",
            )
        retrieved_at = retrieved_at.astimezone(UTC)
        return rights, retrieved_at

    def _validate_import_records(self, parsed: ParsedImport) -> list[str]:
        ids = [record.document_id for record in parsed.records]
        if len(set(ids)) != len(ids):
            raise InvalidRequest(
                "import contains duplicate document IDs",
                code="corpus.import.duplicate_ids",
            )
        for record in parsed.records:
            valid_request_id(
                record.document_id, "document ID", code="corpus.source.document_id"
            )
            self.corpus.validate_sections(record.sections)
        return ids

    async def _seal_manifest(
        self, scope: CorpusScope, owner_id: str, manifest: Row
    ) -> None:
        if len(BSON.encode(manifest)) > MAX_MANIFEST_BSON:
            raise InvalidRequest(
                "import manifest exceeds the BSON size limit",
                code="corpus.import.manifest_limit",
            )
        try:
            await self.manifests.insert_one(manifest)
        except DuplicateKeyError:
            existing = await self.reviewer.manifest(scope, owner_id, manifest["_id"])
            if existing["fingerprint"] != manifest["fingerprint"]:
                raise InvalidRequest(
                    "import operation ID reused with different input",
                    code="corpus.import.operation_reuse",
                ) from None

    async def stage(
        self,
        *,
        scope: CorpusScope,
        owner_id: str,
        page: ImportPageIdentity,
        capture: ImportCapture,
        payload: ImportPayload,
    ) -> Row:
        """Seal original bytes and candidate references after pure parsing succeeds."""
        operation_id, request_sha256 = page.operation_id, page.request_sha256
        after_id, next_after = page.after_id, page.next_after
        source, rights, retrieved_at = (
            capture.source,
            capture.rights,
            capture.retrieved_at,
        )
        raw, recipe, parsed = payload.raw, payload.recipe, payload.parsed
        identity = self.reviewer.identity(scope, owner_id)
        self._validate_page_identity(operation_id, request_sha256, after_id, next_after)
        self._validate_import_bytes(raw, parsed)
        rights, retrieved_at = self._validate_source_details(
            source, rights, retrieved_at
        )
        ids = self._validate_import_records(parsed)
        import_id = import_operation_key(scope, owner_id, operation_id)
        source_key = import_source_key(scope, source)
        recipe_payload = recipe.model_dump(mode="json")
        recipe_sha = corpus_identity_sha256((recipe_payload,))
        fingerprint = corpus_identity_sha256(
            (
                identity,
                operation_id,
                request_sha256,
                after_id,
                next_after,
                source,
                parsed.source_sha256,
                recipe_payload,
                rights,
                [
                    (r.document_id, r.sections, r.metadata, r.row_locator)
                    for r in parsed.records
                ],
            )
        )
        previous = await self.manifests.find_one({"_id": import_id})
        if previous:
            if any(previous.get(key) != value for key, value in identity.items()):
                raise IntegrityViolation(
                    "stored import identity differs from its operation key"
                )
            if previous["fingerprint"] != fingerprint:
                raise InvalidRequest(
                    "import operation ID reused with different input",
                    code="corpus.import.operation_reuse",
                )
            return await self.preview(scope, owner_id, import_id)
        heads = await self.corpus.read_heads(scope, ids)
        _, current = await self.corpus.current_many_with_version(scope, tuple(ids))
        active_members = await self.corpus.generations.current_members(
            scope,
            tuple(ids),
            session=None,
        )
        source_state = await self.sources.find_one({"_id": source_key})
        bases_by_id = {
            document_id: _source_base(
                source_key,
                active_members.get(document_id),
                heads.get(document_id),
            )
            for document_id in ids
        }
        base_keys = [
            revision_storage_key(scope, document_id, revision)
            for document_id, revision in bases_by_id.items()
            if revision
        ]
        base_rows = (
            await self.corpus.revisions.find(
                {
                    "_id": {"$in": base_keys},
                }
            )
            .limit(len(base_keys))
            .to_list(len(base_keys))
            if base_keys
            else []
        )
        bases = {row["_id"]: source_revision_from_row(row) for row in base_rows}
        if len(bases) != len(base_keys):
            raise IntegrityViolation("import base revision is missing")
        rows: list[Row] = []
        candidates: list[Row] = []
        for record in parsed.records:
            head = heads.get(record.document_id)
            member = active_members.get(record.document_id)
            base_revision = bases_by_id[record.document_id]
            base_ref = (
                bases[revision_storage_key(scope, record.document_id, base_revision)]
                if base_revision
                else None
            )
            incoming_revision = "import-" + corpus_identity_sha256(
                (
                    scope.project_id,
                    scope.corpus_id,
                    source_key,
                    record.document_id,
                    base_revision,
                    record.text_sha256,
                    record.sections,
                    recipe_sha,
                )
            )
            if base_ref and base_ref.sections == record.sections:
                incoming_revision = cast(str, base_revision)
            elif (
                head
                and head.get("upstream_source_key") is None
                and head["current_revision"] == head["original_revision"]
                and record.document_id in current
                and current[record.document_id].sections == record.sections
            ):
                incoming_revision = head["current_revision"]
            existing_current = current.get(record.document_id)
            if incoming_revision != base_revision and (
                existing_current is None
                or incoming_revision != existing_current.document.revision
            ):
                candidates.append(
                    self._import_candidate(
                        scope,
                        record,
                        incoming_revision,
                        base_ref,
                        base_revision,
                        source_key,
                        recipe_sha,
                    )
                )
            rows.append(
                {
                    "document_id": record.document_id,
                    "row_locator": record.row_locator,
                    "metadata": record.metadata,
                    "text_sha256": record.text_sha256,
                    "revision": incoming_revision,
                    "base_revision": base_revision,
                    "expected_current_revision": (
                        current[record.document_id].document.revision
                        if record.document_id in current
                        else None
                    ),
                    "expected_upstream_revision": base_revision,
                    "expected_source_key": (
                        member["source_key"]
                        if member
                        else head.get("upstream_source_key")
                        if head
                        else None
                    ),
                }
            )
        # Keep candidate insertion under the existing idempotency owner while
        # bounding round trips for a 500-row page. Orphans remain inert if one
        # candidate fails before the final manifest insert.
        for offset in range(0, len(candidates), 16):
            await asyncio.gather(
                *(
                    self.corpus.insert_candidate(candidate)
                    for candidate in candidates[offset : offset + 16]
                )
            )
        manifest: Row = {
            "_id": import_id,
            **identity,
            "operation_id": operation_id,
            "request_sha256": request_sha256,
            "after_id": after_id,
            "next_after": next_after,
            "source": source,
            "source_key": source_key,
            "expected_source_manifest_id": source_state["active_manifest_id"]
            if source_state
            else None,
            "source_sha256": parsed.source_sha256,
            "original_bytes": raw,
            "recipe": recipe_payload,
            "recipe_sha256": recipe_sha,
            "rights": rights,
            "rows": rows,
            "created_at": corpus_timestamp(),
            "retrieved_at": retrieved_at,
            "fingerprint": fingerprint,
        }
        await self._seal_manifest(scope, owner_id, manifest)
        return await self.preview(scope, owner_id, import_id)

    def _import_candidate(
        self,
        scope: CorpusScope,
        record: ParsedRecord,
        revision: str,
        base_ref: SourceRevision | None,
        base_revision: str | None,
        source_key: str,
        recipe_sha: str,
    ) -> Row:
        """Bind one selected import record to its exact parent and source receipt."""
        document = document_reference(
            project_id=scope.project_id,
            corpus_id=scope.corpus_id,
            document_id=record.document_id,
            revision=revision,
            text="\n".join(record.sections),
        )
        return self.corpus.candidate_row(
            scope,
            RevisionCandidate(
                document_id=record.document_id,
                sections=record.sections,
                revision=revision,
                parent=base_ref.document if base_ref else None,
                author_id="import",
                reason="Imported source",
                origin="import",
                fingerprint=corpus_identity_sha256(
                    (
                        document.model_dump(),
                        record.sections,
                        base_revision,
                        source_key,
                        recipe_sha,
                    )
                ),
            ),
        )

    async def resume(
        self, scope: CorpusScope, owner_id: str, operation_id: str, request_sha256: str
    ) -> Row | None:
        """Reconcile a lost live-page response before attempting another source read."""
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        if len(request_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in request_sha256
        ):
            raise InvalidRequest(
                "request SHA-256 must be lowercase hexadecimal",
                code="corpus.import.request_hash",
            )
        import_id = import_operation_key(scope, owner_id, operation_id)
        existing = await self.manifests.find_one({"_id": import_id})
        if existing is None:
            return None
        if any(
            existing.get(key) != value
            for key, value in self.reviewer.identity(scope, owner_id).items()
        ):
            raise IntegrityViolation(
                "stored import identity differs from its operation key"
            )
        if existing.get("request_sha256") != request_sha256:
            raise InvalidRequest(
                "import operation ID reused with a different live request",
                code="corpus.import.request_reuse",
            )
        return await self.preview(scope, owner_id, import_id)

    async def _staged_pages(
        self,
        scope: CorpusScope,
        owner_id: str,
        page_import_ids: tuple[str, ...],
    ) -> AsyncIterator[Row]:
        for page_id in page_import_ids:
            yield await self.reviewer.manifest(scope, owner_id, page_id)

    async def _inspect_pages(
        self,
        scope: CorpusScope,
        owner_id: str,
        operation_id: str,
        generation_id: str,
        basis: Row,
        pages: AsyncIterator[Row],
        terminal_after_id: str | None = None,
    ) -> Row:
        """Check one source/recipe and cursor chain while streaming page hashes."""
        source_key = basis["source_key"]
        source = basis["source"]
        recipe = basis["recipe"]
        expected_source = basis["expected_source_manifest_id"]
        page_digest = hashlib.sha256()
        source_digest = hashlib.sha256()
        row_count = 0
        page_count = 0
        last_id = ""
        expected_after: str | None = None
        retrieved_at = basis.get("retrieved_at", basis.get("last_retrieved_at"))
        async for page in pages:
            if (
                page.get("kind") is not None
                or page["source_key"] != source_key
                or page["source"] != source
                or page["recipe"] != recipe
                or page["rights"] != basis["rights"]
                or page["expected_source_manifest_id"] != expected_source
            ):
                raise InvalidRequest(
                    "generation pages must use one source and recipe",
                    code="corpus.generation.page_source",
                )
            if source["kind"] == "installed_mongo":
                if (page_count and expected_after is None) or page.get(
                    "after_id"
                ) != expected_after:
                    raise InvalidRequest(
                        "generation pages do not form one cursor chain",
                        code="corpus.generation.cursor_chain",
                    )
                expected_after = page.get("next_after")
            page_digest.update(
                corpus_identity_sha256(
                    (page["source_sha256"], page["fingerprint"])
                ).encode()
            )
            source_digest.update(page["source_sha256"].encode())
            retrieved_at = page["retrieved_at"]
            ids = tuple(item["document_id"] for item in page["rows"])
            if (
                len(set(ids)) != len(ids)
                or list(ids) != sorted(ids)
                or ids[0] <= last_id
            ):
                raise InvalidRequest(
                    "generation pages contain duplicate or unordered document IDs",
                    code="corpus.generation.document_order",
                )
            last_id = ids[-1]
            row_count += len(ids)
            page_count += 1
        if (
            source["kind"] == "installed_mongo"
            and expected_after is not None
            and (terminal_after_id is None or terminal_after_id != expected_after)
        ):
            raise InvalidRequest(
                "generation cannot seal before the terminal source page",
                code="corpus.generation.terminal_required",
            )
        if terminal_after_id is not None and terminal_after_id != (
            expected_after or last_id
        ):
            raise InvalidRequest(
                "terminal observation differs from source cursor",
                code="corpus.generation.terminal_cursor",
            )
        return {
            "_id": generation_id,
            "kind": "generation_build",
            **self.reviewer.identity(scope, owner_id),
            "operation_id": operation_id,
            "source": source,
            "source_key": source_key,
            "recipe": recipe,
            "recipe_sha256": basis["recipe_sha256"],
            "expected_source_manifest_id": expected_source,
            "page_count": page_count,
            "page_digest": page_digest.hexdigest(),
            "row_count": row_count,
            "created_at": corpus_timestamp(),
            "retrieved_at": retrieved_at,
            "source_sha256": source_digest.hexdigest(),
            "rights": basis["rights"],
        }

    async def assemble_generation(
        self,
        scope: CorpusScope,
        owner_id: str,
        *,
        operation_id: str,
        page_import_ids: tuple[str, ...],
    ) -> Row:
        """Reserve one page sequence, then seal its refs without a root page array."""
        if not page_import_ids or len(set(page_import_ids)) != len(page_import_ids):
            raise InvalidRequest(
                "generation needs distinct staged pages",
                code="corpus.generation.distinct_pages",
            )
        identity = self.reviewer.identity(scope, owner_id)
        valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
        generation_id = import_operation_key(scope, owner_id, operation_id)
        existing = await self.manifests.find_one({"_id": generation_id})
        if existing is not None and any(
            existing.get(key) != value for key, value in identity.items()
        ):
            raise IntegrityViolation(
                "stored generation identity differs from its operation key"
            )
        if existing is not None and "page_import_ids" in existing:
            if existing.get("kind") != "generation" or existing[
                "page_import_ids"
            ] != list(page_import_ids):
                raise InvalidRequest(
                    "generation operation ID reused with different pages",
                    code="corpus.generation.operation_reuse",
                )
            hashes = [
                (page["source_sha256"], page["fingerprint"])
                for page_id in page_import_ids
                for page in [await self.reviewer.manifest(scope, owner_id, page_id)]
            ]
            if existing["page_digest"] != corpus_identity_sha256((hashes,)):
                raise InvalidRequest(
                    "generation operation ID reused with different pages",
                    code="corpus.generation.operation_reuse",
                )
            return await self.preview(scope, owner_id, generation_id)
        first = await self.reviewer.manifest(scope, owner_id, page_import_ids[0])
        source_key = first["source_key"]
        source_state = await self.sources.find_one({"_id": source_key})
        expected_source = (
            existing["expected_source_manifest_id"]
            if existing
            else source_state["active_manifest_id"]
            if source_state
            else None
        )
        proposed = await self._inspect_pages(
            scope,
            owner_id,
            operation_id,
            generation_id,
            {**first, "expected_source_manifest_id": expected_source},
            self._staged_pages(scope, owner_id, page_import_ids),
        )
        reservation = await self.journal.reserve(proposed)
        if reservation["kind"] == "generation":
            return await self.preview(scope, owner_id, generation_id)
        for ordinal, page_id in enumerate(page_import_ids):
            page = await self.reviewer.manifest(scope, owner_id, page_id)
            await self.journal.append(reservation, ordinal, page)
        return await self._seal_reserved(
            scope, owner_id, reservation, proposed, source_state
        )

    async def _seal_reserved(
        self,
        scope: CorpusScope,
        owner_id: str,
        reservation: Row,
        proposed: Row,
        source_state: Row | None,
    ) -> Row:
        generation_id = reservation["_id"]
        source_key = reservation["source_key"]
        expected_source = reservation["expected_source_manifest_id"]
        current_source = await self.sources.find_one({"_id": source_key})
        if (
            current_source["active_manifest_id"] if current_source else None
        ) != expected_source:
            raise SourceConflict("source advanced during generation assembly", None)
        async for page in self.journal.pages(reservation):
            await self.generation_stager.seal_page(
                scope, source_key, generation_id, page
            )
        unresolved_removals = await self.generation_stager.carry_unseen(
            scope,
            source_key,
            generation_id,
            source_state,
        )
        final_source = await self.sources.find_one({"_id": source_key})
        if (
            final_source["active_manifest_id"] if final_source else None
        ) != expected_source:
            raise SourceConflict("source advanced during generation assembly", None)
        fingerprint = corpus_identity_sha256(
            (
                self.reviewer.identity(scope, owner_id),
                reservation["operation_id"],
                proposed["page_digest"],
                expected_source,
                unresolved_removals,
            )
        )
        result = await self.manifests.update_one(
            {
                "_id": generation_id,
                **self.reviewer.identity(scope, owner_id),
                "kind": "generation_build",
                "page_digest": proposed["page_digest"],
            },
            {
                "$set": {
                    "kind": "generation",
                    "fingerprint": fingerprint,
                    "unresolved_removals": unresolved_removals,
                }
            },
        )
        if not result.modified_count:
            sealed = await self.reviewer.manifest(scope, owner_id, generation_id)
            if (
                sealed.get("kind") != "generation"
                or sealed.get("fingerprint") != fingerprint
            ):
                raise SourceConflict("generation assembly changed concurrently", None)
        return await self.preview(scope, owner_id, generation_id)

    async def seal_scan(self, scope: CorpusScope, owner_id: str, scan_id: str) -> Row:
        """Convert one terminal scan to a sealed generation without page-ID arrays."""
        row = await self.reviewer.manifest(scope, owner_id, scan_id)
        if "scan_config_sha256" not in row:
            raise InvalidRequest(
                "generation is not an installed-source scan",
                code="corpus.generation.scan_required",
            )
        if row["kind"] == "generation":
            return await self.preview(scope, owner_id, scan_id)
        if row["kind"] not in {"scan", "generation_build"} or not row.get("terminal"):
            raise SourceConflict("scan has not observed a terminal source page", None)
        marker = await self.journal.observation(row, row["page_count"])
        if marker is None or "terminal_after_id" not in marker:
            raise IntegrityViolation("terminal scan observation is missing")
        proposed = await self._inspect_pages(
            scope,
            owner_id,
            row["operation_id"],
            scan_id,
            row,
            self.journal.pages(row),
            terminal_after_id=marker["terminal_after_id"],
        )
        if proposed["page_count"] != row["page_count"]:
            raise IntegrityViolation("scan page count changed")
        if row["kind"] == "scan":
            changes = {
                key: value
                for key, value in proposed.items()
                if key not in {"_id", "created_at"}
            }
            reserved = await self.manifests.find_one_and_update(
                {
                    "_id": scan_id,
                    **self.reviewer.identity(scope, owner_id),
                    "kind": "scan",
                    "status": "terminal",
                    "terminal": True,
                    "claim_token": {"$exists": False},
                    "page_count": row["page_count"],
                    "scan_config_sha256": row["scan_config_sha256"],
                },
                {"$set": changes},
                return_document=ReturnDocument.AFTER,
            )
            if reserved is None:
                raise SourceConflict("scan changed before generation reservation", None)
            row = cast(Row, reserved)
        elif any(
            row.get(key) != proposed[key]
            for key in ("page_digest", "page_count", "source_sha256", "row_count")
        ):
            raise IntegrityViolation("scan generation reservation differs from journal")
        source_state = await self.sources.find_one({"_id": row["source_key"]})
        return await self._seal_reserved(scope, owner_id, row, proposed, source_state)

    async def preview(self, scope: CorpusScope, owner_id: str, import_id: str) -> Row:
        return await self.reviewer.preview(scope, owner_id, import_id)

    async def rows(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        *,
        expected_preview_sha256: str,
        after_id: str | None,
        limit: int = 100,
    ) -> Row:
        return await self.reviewer.generation_rows(
            scope,
            owner_id,
            import_id,
            expected_preview_sha256=expected_preview_sha256,
            after_id=after_id,
            limit=limit,
        )

    async def decide_absence(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        decision: AbsenceDecisionCommand,
    ) -> Row:
        return await self.absence.decide(scope, owner_id, import_id, decision)

    async def record(
        self, scope: CorpusScope, owner_id: str, import_id: str, document_id: str
    ) -> Row:
        return await self.reviewer.record(scope, owner_id, import_id, document_id)

    async def list_for(
        self, scope: CorpusScope, owner_id: str, *, limit: int = 50
    ) -> list[Row]:
        return await self.reviewer.list_for(scope, owner_id, limit=limit)

    async def activate(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        expected_preview_sha256: str,
    ) -> Row:
        """Publish only a sealed whole-source generation by one pointer switch."""
        manifest = await self.reviewer.manifest(scope, owner_id, import_id)
        if manifest.get("kind") != "generation":
            raise InvalidRequest(
                "stage all source pages and seal a generation before activation",
                code="corpus.import.generation_required",
            )
        return await self._activate_generation(
            scope,
            owner_id,
            manifest,
            expected_preview_sha256,
        )

    async def _activate_generation(
        self,
        scope: CorpusScope,
        owner_id: str,
        manifest: Row,
        expected_preview_sha256: str,
    ) -> Row:
        generation_id = manifest["_id"]
        prior = await self.receipts.find_one({"_id": generation_id})
        if prior is not None:
            if prior["preview_sha256"] != expected_preview_sha256:
                raise InvalidRequest(
                    "activation replay has a different reviewed preview",
                    code="corpus.import.activation_replay",
                )
            return await self.preview(scope, owner_id, generation_id)
        review = await self.reviewer.review_generation(manifest)
        if review["preview_sha256"] != expected_preview_sha256:
            raise SourceConflict("import preview is stale; review again", None)
        if review["counts"]["conflict"] or review["counts"]["unresolved_removal"]:
            raise SourceConflict(
                "import has source conflicts; review before activation", None
            )

        async def commit(session: Any) -> None:
            receipt = await self.receipts.find_one(
                {"_id": generation_id}, session=session
            )
            if receipt is not None:
                if receipt["preview_sha256"] != expected_preview_sha256:
                    raise InvalidRequest(
                        "activation replay has a different reviewed preview",
                        code="corpus.import.activation_replay",
                    )
                return
            source_state = await self.sources.find_one(
                {
                    "_id": manifest["source_key"],
                },
                session=session,
            )
            active = source_state["active_manifest_id"] if source_state else None
            if active != manifest["expected_source_manifest_id"]:
                raise SourceConflict("source advanced since generation review", None)
            manifest_filter: Row = {
                "_id": generation_id,
                **self.reviewer.identity(scope, owner_id),
                "kind": "generation",
                "activated_at": {"$exists": False},
            }
            if manifest.get("decision_revision") is None:
                manifest_filter["decision_revision"] = {"$exists": False}
            else:
                manifest_filter["decision_revision"] = manifest["decision_revision"]
                manifest_filter["decision_digest"] = manifest["decision_digest"]
            sealed = await self.manifests.update_one(
                manifest_filter,
                {"$set": {"activated_at": corpus_timestamp()}},
                session=session,
            )
            if sealed.modified_count != 1:
                raise SourceConflict("absence decisions changed since review", None)
            if source_state:
                result = await self.sources.update_one(
                    {
                        "_id": manifest["source_key"],
                        "active_manifest_id": active,
                    },
                    {
                        "$set": {
                            "active_manifest_id": generation_id,
                            "active_generation_id": generation_id,
                        }
                    },
                    session=session,
                )
                if result.modified_count != 1:
                    raise SourceConflict(
                        "source advanced during generation activation", None
                    )
            else:
                await self.sources.insert_one(
                    {
                        "_id": manifest["source_key"],
                        "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id,
                        "active_manifest_id": generation_id,
                        "active_generation_id": generation_id,
                    },
                    session=session,
                )
            await self.receipts.insert_one(
                {
                    "_id": generation_id,
                    **self.reviewer.identity(scope, owner_id),
                    "source_key": manifest["source_key"],
                    "generation_id": generation_id,
                    "page_digest": manifest["page_digest"],
                    "preview_sha256": expected_preview_sha256,
                    "visibility_version": review["visibility_version"] + 1,
                    "activated_at": corpus_timestamp(),
                    "review": review,
                },
                session=session,
            )
            await self.corpus.advance_visibility(
                scope,
                expected_version=review["visibility_version"],
                session=session,
            )

        try:
            await self.corpus.visibility.transaction(commit)
        except (PyMongoError, TimeoutError):
            receipt = await self.receipts.find_one({"_id": generation_id})
            if receipt is None or receipt["preview_sha256"] != expected_preview_sha256:
                raise
        return await self.preview(scope, owner_id, generation_id)
