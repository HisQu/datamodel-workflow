"""Reviewed, bounded imports into the existing corpus revision authority.

Candidate revisions and exact source bytes are inert until a short MongoDB
transaction advances their document heads and records one activation receipt.
"""

from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime
from typing import Any, cast

from bson import BSON
from pymongo import InsertOne, UpdateOne
from pymongo.errors import BulkWriteError, DuplicateKeyError, PyMongoError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from ..text_references import document_reference
from .import_config import MAX_IMPORT_BYTES, MAX_IMPORT_RECORDS
from .import_inputs import ImportRecipe, ParsedImport
from .models import CorpusScope, SourceConflict, utc_timestamp, valid_id
from .repository import (
    CorpusRepository,
    _as_revision,
    _digest,
    _head_key,
    _now,
    _revision_key,
)

Row = dict[str, Any]
MAX_MANIFEST_BSON = 12_000_000


def _hash_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _source_key(scope: CorpusScope, source: Row) -> str:
    return _digest((scope.project_id, scope.corpus_id,
                    source["kind"], source["connection_id"], source["locator"]))


def _import_key(scope: CorpusScope, owner_id: str, operation_id: str) -> str:
    return _digest((scope.project_id, scope.corpus_id, owner_id, operation_id))


def _head_matches_staged_base(item: Row, head: Row | None, *, settled: bool = False) -> bool:
    """Match the reviewed head identity; activation also needs a settled journal."""
    if head is None:
        return all(item[key] is None for key in (
            "expected_current_revision", "expected_upstream_revision", "expected_source_key",
        ))
    return (head["current_revision"] == item["expected_current_revision"]
            and head.get("upstream_revision") == item["expected_upstream_revision"]
            and head.get("upstream_source_key") == item["expected_source_key"]
            and (not settled or not head.get("pending_revision")))


class ImportService:
    """One import journal around the WP26 corpus store, not another record store."""

    def __init__(self, repository: CorpusRepository) -> None:
        self.corpus = repository
        database = repository.heads.database
        self.manifests: Any = database["corpus_import_manifests"]
        self.receipts: Any = database["corpus_import_receipts"]
        self.sources: Any = database["corpus_import_sources"]

    async def ensure_indexes(self) -> None:
        await self.corpus.ensure_indexes()
        await self.manifests.create_index([
            ("project_id", 1), ("corpus_id", 1), ("owner_id", 1), ("created_at", -1),
        ])
        await self.receipts.create_index([("project_id", 1), ("corpus_id", 1), ("owner_id", 1)])

    @staticmethod
    def _identity(scope: CorpusScope, owner_id: str) -> Row:
        valid_id(owner_id, "owner ID")
        return {"project_id": scope.project_id, "corpus_id": scope.corpus_id,
                "owner_id": owner_id}

    async def _manifest(self, scope: CorpusScope, owner_id: str, import_id: str) -> Row:
        valid_id(import_id, "import ID")
        row = await self.manifests.find_one({"_id": import_id, **self._identity(scope, owner_id)})
        if row is None:
            raise LookupError("import not found in owner/corpus scope")
        return cast(Row, row)

    async def stage(
        self, *, scope: CorpusScope, owner_id: str, operation_id: str,
        source: Row, raw: bytes, recipe: ImportRecipe, parsed: ParsedImport,
        rights: Row | None = None, retrieved_at: datetime | None = None,
        request_sha256: str | None = None,
    ) -> Row:
        """Seal original bytes and candidate references after pure parsing succeeds."""
        identity = self._identity(scope, owner_id)
        valid_id(operation_id, "operation ID")
        if request_sha256 is not None and (len(request_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in request_sha256
        )):
            raise ValueError("request SHA-256 must be lowercase hexadecimal")
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_IMPORT_BYTES:
            raise ValueError(f"import requires 1 to {MAX_IMPORT_BYTES} original bytes")
        if not 1 <= len(parsed.records) <= MAX_IMPORT_RECORDS:
            raise ValueError(f"import requires 1 to {MAX_IMPORT_RECORDS} records")
        if parsed.source_sha256 != _hash_bytes(raw):
            raise ValueError("parsed input does not match original bytes")
        if set(source) - {"kind", "connection_id", "locator", "upstream_revision"}:
            raise ValueError("source descriptor contains unsupported fields")
        for name in ("kind", "connection_id", "locator"):
            valid_id(source.get(name), name)  # type: ignore[arg-type]
        if source.get("upstream_revision") is not None:
            valid_id(source["upstream_revision"], "upstream revision")
        if source["kind"] not in {"upload", "installed_mongo"}:
            raise ValueError("source kind is not installed")
        rights = rights or {}
        if set(rights) - {"license", "attribution"} or any(
            not isinstance(value, str) or len(value) > 2000 for value in rights.values()
        ):
            raise ValueError("rights metadata is invalid")
        retrieved_at = retrieved_at or _now()
        if retrieved_at.tzinfo is None:
            raise ValueError("retrieval time must be timezone-aware")
        retrieved_at = retrieved_at.astimezone(UTC)
        ids = [record.document_id for record in parsed.records]
        if len(set(ids)) != len(ids):
            raise ValueError("import contains duplicate document IDs")
        for record in parsed.records:
            valid_id(record.document_id, "document ID")
            self.corpus.validate_sections(record.sections)
        import_id = _import_key(scope, owner_id, operation_id)
        source_key = _source_key(scope, source)
        recipe_payload = recipe.model_dump(mode="json")
        recipe_sha = _digest((recipe_payload,))
        fingerprint = _digest((identity, operation_id, request_sha256, source, _hash_bytes(raw),
                               recipe_payload, rights, [(r.document_id, r.sections,
                               r.metadata, r.row_locator) for r in parsed.records]))
        previous = await self.manifests.find_one({"_id": import_id})
        if previous:
            if previous["fingerprint"] != fingerprint or any(
                previous.get(key) != value for key, value in identity.items()
            ):
                raise ValueError("import operation ID reused with different input or scope")
            return await self.preview(scope, owner_id, import_id)
        heads = await self.corpus.read_heads(scope, ids)
        source_state = await self.sources.find_one({"_id": source_key})
        base_keys = [_revision_key(scope, document_id, head["upstream_revision"])
                     for document_id, head in heads.items()
                     if head.get("upstream_source_key") == source_key
                     and head.get("upstream_revision")]
        base_rows = await self.corpus.revisions.find({
            "_id": {"$in": base_keys}, "activated": True,
        }).limit(len(base_keys)).to_list(len(base_keys)) if base_keys else []
        bases = {row["_id"]: _as_revision(row) for row in base_rows}
        if len(bases) != len(base_keys):
            raise RuntimeError("import base revision is missing")
        rows: list[Row] = []
        candidates: list[Row] = []
        for record in parsed.records:
            head = heads.get(record.document_id)
            same_source = bool(head and head.get("upstream_source_key") == source_key)
            base_revision = head.get("upstream_revision") if head and same_source else None
            base_ref = (bases[_revision_key(scope, record.document_id, base_revision)]
                        if base_revision else None)
            incoming_revision = "import-" + _digest((
                scope.project_id, scope.corpus_id, source_key, record.document_id,
                base_revision, record.text_sha256, record.sections, recipe_sha,
            ))
            if base_ref and base_ref.sections == record.sections:
                incoming_revision = cast(str, base_revision)
            document = document_reference(
                project_id=scope.project_id, corpus_id=scope.corpus_id,
                document_id=record.document_id, revision=incoming_revision,
                text="\n".join(record.sections),
            )
            if incoming_revision != base_revision:
                candidate = self.corpus.candidate_row(
                    scope, record.document_id, sections=record.sections,
                    revision=incoming_revision,
                    parent=base_ref.document if base_ref else None,
                    author_id="import", reason="Imported source", origin="import",
                    fingerprint=_digest((document.model_dump(), record.sections,
                                         base_revision, source_key, recipe_sha)),
                )
                candidates.append(candidate)
            rows.append({
                "document_id": record.document_id, "row_locator": record.row_locator,
                "metadata": record.metadata, "text_sha256": record.text_sha256,
                "revision": incoming_revision, "base_revision": base_revision,
                "expected_current_revision": head["current_revision"] if head else None,
                "expected_upstream_revision": base_revision,
                "expected_source_key": head.get("upstream_source_key") if head else None,
            })
        # Keep candidate insertion under the existing idempotency owner while
        # bounding round trips for a 500-row page. Orphans remain inert if one
        # candidate fails before the final manifest insert.
        for offset in range(0, len(candidates), 16):
            await asyncio.gather(*(self.corpus._insert_candidate(candidate)
                                   for candidate in candidates[offset:offset + 16]))
        manifest: Row = {
            "_id": import_id, **identity, "operation_id": operation_id,
            "request_sha256": request_sha256,
            "source": source, "source_key": source_key,
            "expected_source_manifest_id": source_state["active_manifest_id"] if source_state else None,
            "source_sha256": parsed.source_sha256, "original_bytes": raw,
            "recipe": recipe_payload, "recipe_sha256": recipe_sha,
            "rights": rights, "rows": rows, "created_at": _now(),
            "retrieved_at": retrieved_at,
            "fingerprint": fingerprint,
        }
        if len(BSON.encode(manifest)) > MAX_MANIFEST_BSON:
            raise ValueError("import manifest exceeds the BSON size limit")
        try:
            await self.manifests.insert_one(manifest)
        except DuplicateKeyError:
            existing = await self._manifest(scope, owner_id, import_id)
            if existing["fingerprint"] != fingerprint:
                raise ValueError("import operation ID reused with different input") from None
        return await self.preview(scope, owner_id, import_id)

    async def resume(self, scope: CorpusScope, owner_id: str, operation_id: str,
                     request_sha256: str) -> Row | None:
        """Reconcile a lost live-page response before attempting another source read."""
        valid_id(operation_id, "operation ID")
        if len(request_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in request_sha256
        ):
            raise ValueError("request SHA-256 must be lowercase hexadecimal")
        import_id = _import_key(scope, owner_id, operation_id)
        existing = await self.manifests.find_one({"_id": import_id})
        if existing is None:
            return None
        if any(existing.get(key) != value for key, value in self._identity(scope, owner_id).items()):
            raise ValueError("import operation ID belongs to a different scope")
        if existing.get("request_sha256") != request_sha256:
            raise ValueError("import operation ID reused with a different live request")
        return await self.preview(scope, owner_id, import_id)

    async def _review(self, manifest: Row) -> Row:
        receipt = await self.receipts.find_one({"_id": manifest["_id"]})
        if receipt:
            review = receipt["review"]
            return {**review, "state": "activated",
                    "created_at": utc_timestamp(review["created_at"]),
                    "retrieved_at": utc_timestamp(review["retrieved_at"])}
        scope = CorpusScope(manifest["project_id"], manifest["corpus_id"])
        ids = [row["document_id"] for row in manifest["rows"]]
        visibility_version, heads = await self.corpus.read_heads_with_version(scope, ids)
        state = await self.sources.find_one({"_id": manifest["source_key"]})
        source_manifest = state["active_manifest_id"] if state else None
        source_changed = source_manifest != manifest["expected_source_manifest_id"]
        unrelated = [item for item in manifest["rows"] if
                     (head := heads.get(item["document_id"])) and
                     head.get("upstream_source_key") != manifest["source_key"]]
        keys = [_revision_key(scope, item["document_id"], revision)
                for item in unrelated
                for revision in (heads[item["document_id"]]["current_revision"], item["revision"])]
        compared_rows = await self.corpus.revisions.find({
            "_id": {"$in": keys},
        }).limit(len(keys)).to_list(len(keys)) if keys else []
        compared = {row["_id"]: _as_revision(row) for row in compared_rows}
        rows: list[Row] = []
        counts = {name: 0 for name in ("added", "changed", "unchanged", "conflict")}
        for item in manifest["rows"]:
            head = heads.get(item["document_id"])
            current = head["current_revision"] if head else None
            upstream = head.get("upstream_revision") if head else None
            source_key = head.get("upstream_source_key") if head else None
            if not _head_matches_staged_base(item, head) or source_changed:
                status = "conflict"
            elif head is None:
                status = "added"
            elif source_key != manifest["source_key"]:
                # An unclaimed original may acquire upstream lineage after review.
                # A locally revised or differently sourced head keeps its owner.
                current_row = compared.get(_revision_key(
                    scope, item["document_id"], head["current_revision"],
                ))
                proposed = compared.get(_revision_key(scope, item["document_id"], item["revision"]))
                status = ("unchanged" if current_row and proposed and
                          current_row.sections == proposed.sections and
                          source_key is None and current == head["original_revision"]
                          else "conflict")
            elif item["revision"] == upstream:
                status = "unchanged"  # Preserve any local correction.
            elif current != upstream:
                status = "conflict"  # Upstream and local both changed from their base.
            else:
                status = "changed"
            counts[status] += 1
            rows.append({
                "document_id": item["document_id"], "row_locator": item["row_locator"],
                "text_sha256": item["text_sha256"], "revision": item["revision"],
                "base_revision": item["base_revision"], "current_revision": current,
                "status": status, "metadata": item["metadata"],
            })
        if await self.corpus.visibility_version(scope) != visibility_version:
            raise SourceConflict("corpus changed during import preview; review again", None)
        review_hash = _digest((manifest["fingerprint"], source_manifest, visibility_version,
                               [(row["document_id"], row["current_revision"], row["status"])
                                for row in rows]))
        return {
            "import_id": manifest["_id"], "project_id": scope.project_id,
            "corpus_id": scope.corpus_id, "owner_id": manifest["owner_id"],
            "source": manifest["source"], "source_sha256": manifest["source_sha256"],
            "recipe": manifest["recipe"], "recipe_sha256": manifest["recipe_sha256"],
            "rights": manifest["rights"], "created_at": utc_timestamp(manifest["created_at"]),
            "retrieved_at": utc_timestamp(manifest["retrieved_at"]),
            "state": "staged", "preview_sha256": review_hash,
            "visibility_version": visibility_version,
            "counts": counts, "rows": rows,
            "conflicts": [row["document_id"] for row in rows if row["status"] == "conflict"],
        }

    async def preview(self, scope: CorpusScope, owner_id: str, import_id: str) -> Row:
        return await self._review(await self._manifest(scope, owner_id, import_id))

    async def record(self, scope: CorpusScope, owner_id: str, import_id: str,
                     document_id: str) -> Row:
        """Exact proposed/current/common-base text for an owner's three-way review."""
        valid_id(document_id, "document ID")
        manifest = await self._manifest(scope, owner_id, import_id)
        item = next((row for row in manifest["rows"] if row["document_id"] == document_id), None)
        if item is None:
            raise LookupError("record not found in import")
        proposed = await self.corpus.read_revision(
            scope, document_id, item["revision"], include_staged=True,
        )
        if proposed is None:
            raise RuntimeError("staged import revision is missing")
        current = await self.corpus.current(scope, document_id)
        base = (await self.corpus.read_revision(scope, document_id, item["base_revision"])
                if item["base_revision"] else None)
        return {
            "document_id": document_id, "row_locator": item["row_locator"],
            "metadata": item["metadata"],
            "proposed": {"document": proposed.document.model_dump(),
                         "sections": list(proposed.sections)},
            "current": {"document": current.document.model_dump(),
                        "sections": list(current.sections)} if current else None,
            "base": {"document": base.document.model_dump(),
                     "sections": list(base.sections)} if base else None,
        }

    async def list_for(self, scope: CorpusScope, owner_id: str, *, limit: int = 50) -> list[Row]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        rows = await self.manifests.find(self._identity(scope, owner_id), {
            "original_bytes": 0, "rows": 0, "fingerprint": 0,
        }).sort("created_at", -1).limit(limit).to_list(limit)
        receipts = await self.receipts.find({
            "_id": {"$in": [row["_id"] for row in rows]},
            **self._identity(scope, owner_id),
        }, {"_id": 1}).limit(len(rows)).to_list(len(rows)) if rows else []
        activated = {receipt["_id"] for receipt in receipts}
        return [{"import_id": row["_id"], "source": row["source"],
                 "source_sha256": row["source_sha256"], "created_at": utc_timestamp(row["created_at"]),
                 "state": "activated" if row["_id"] in activated else "staged"} for row in rows]

    async def activate(self, scope: CorpusScope, owner_id: str, import_id: str,
                       expected_preview_sha256: str) -> Row:
        """Publish all changed heads or none; a receipt resolves lost commit replies."""
        manifest = await self._manifest(scope, owner_id, import_id)
        receipt = await self.receipts.find_one({"_id": import_id})
        if receipt:
            if receipt["preview_sha256"] != expected_preview_sha256:
                raise ValueError("activation replay has a different reviewed preview")
            return await self.preview(scope, owner_id, import_id)
        review = await self._review(manifest)
        if review["preview_sha256"] != expected_preview_sha256:
            raise SourceConflict("import preview is stale; review again", None)
        if review["counts"]["conflict"]:
            raise SourceConflict("import has source conflicts; review before activation", None)
        by_id = {row["document_id"]: row for row in review["rows"]}

        async def commit(session: Any) -> None:
            prior = await self.receipts.find_one({"_id": import_id}, session=session)
            if prior:
                if prior["preview_sha256"] != expected_preview_sha256:
                    raise ValueError("activation replay has a different reviewed preview")
                return
            state = await self.sources.find_one({"_id": manifest["source_key"]}, session=session)
            active = state["active_manifest_id"] if state else None
            if active != manifest["expected_source_manifest_id"]:
                raise SourceConflict("source advanced since import staging", None)
            head_keys = [_head_key(scope, item["document_id"]) for item in manifest["rows"]]
            head_rows = await self.corpus.heads.find({
                "_id": {"$in": head_keys},
            }, session=session).limit(len(head_keys)).to_list(len(head_keys))
            current_heads = {row["_id"]: row for row in head_rows}
            head_ops: list[Any] = []
            revision_ops: list[Any] = []
            existing_count = 0
            inserted_count = 0
            for item in manifest["rows"]:
                status = by_id[item["document_id"]]["status"]
                head_key = _head_key(scope, item["document_id"])
                head = current_heads.get(head_key)
                if not _head_matches_staged_base(item, head, settled=True):
                    raise SourceConflict("source changed during import activation", None)
                selector = {"_id": head_key, "current_revision": item["expected_current_revision"],
                            "pending_revision": None, "sequence": head["sequence"]} if head else {}
                if status == "unchanged":
                    if head:
                        # Validate read-only rows at commit, too. Snapshot reads alone
                        # do not conflict with a concurrent manual edit.
                        fields = {"last_reviewed_import_id": import_id}
                        if head.get("upstream_source_key") is None:
                            # Review proved exact equality with the unmodified
                            # original. Record its base without changing evidence.
                            fields.update(upstream_source_key=manifest["source_key"],
                                          upstream_revision=head["current_revision"])
                        head_ops.append(UpdateOne(selector, {
                            "$set": fields,
                        }))
                        existing_count += 1
                    continue
                if status not in {"added", "changed"}:
                    raise SourceConflict("import has unresolved conflicts", None)
                if head:
                    sequence = head["sequence"] + 1
                    head_ops.append(UpdateOne(selector, {
                        "$set": {"current_revision": item["revision"],
                                 "upstream_revision": item["revision"],
                                 "upstream_source_key": manifest["source_key"]},
                        "$inc": {"sequence": 1},
                    }))
                    existing_count += 1
                else:
                    sequence = 1
                    head_ops.append(InsertOne({
                        "_id": head_key, "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id, "document_id": item["document_id"],
                        "original_revision": item["revision"],
                        "current_revision": item["revision"], "upstream_revision": item["revision"],
                        "upstream_source_key": manifest["source_key"],
                        "pending_revision": None, "pending_parent": None, "sequence": 1,
                    }))
                    inserted_count += 1
                revision_ops.append(UpdateOne({
                    "_id": _revision_key(scope, item["document_id"], item["revision"]),
                    "activated": False,
                }, {"$set": {"activated": True, "sequence": sequence}}))
            if head_ops:
                try:
                    written = await self.corpus.heads.bulk_write(head_ops, ordered=True, session=session)
                except BulkWriteError as error:
                    failures = error.details.get("writeErrors", []) if error.details else []
                    if failures and all(failure.get("code") == 11000 for failure in failures):
                        raise SourceConflict("source changed during import activation", None) from error
                    raise
                if written.matched_count != existing_count or written.inserted_count != inserted_count:
                    raise SourceConflict("source changed during import activation", None)
            if revision_ops:
                revisions = await self.corpus.revisions.bulk_write(
                    revision_ops, ordered=True, session=session,
                )
                if revisions.matched_count != len(revision_ops):
                    raise RuntimeError("staged source revision is missing or already active")
            if state:
                result = await self.sources.update_one({
                    "_id": manifest["source_key"], "active_manifest_id": active,
                }, {"$set": {"active_manifest_id": import_id}}, session=session)
                if result.modified_count != 1:
                    raise SourceConflict("source advanced during import activation", None)
            else:
                await self.sources.insert_one({"_id": manifest["source_key"],
                    "project_id": scope.project_id, "corpus_id": scope.corpus_id,
                    "active_manifest_id": import_id}, session=session)
            await self.receipts.insert_one({
                "_id": import_id, **self._identity(scope, owner_id),
                "preview_sha256": expected_preview_sha256,
                "activated_at": _now(), "source_key": manifest["source_key"],
                "review": review,
            }, session=session)
            await self.corpus.advance_visibility(
                scope, expected_version=review["visibility_version"], session=session,
            )

        try:
            async with (
                asyncio.timeout(30),
                self.corpus.heads.database.client.start_session() as session,
                await session.start_transaction(
                    read_concern=ReadConcern("snapshot"),
                    write_concern=WriteConcern("majority"), max_commit_time_ms=10_000,
                ),
            ):
                await commit(session)
        except (PyMongoError, TimeoutError):
            # An unknown commit result may mean success. The receipt is in the
            # same transaction and remains authoritative after later edits.
            receipt = await self.receipts.find_one({"_id": import_id})
            if not receipt or receipt["preview_sha256"] != expected_preview_sha256:
                if await self.corpus.visibility_version(scope) != review["visibility_version"]:
                    raise SourceConflict("import preview is stale; review again", None) from None
                raise
        return await self.preview(scope, owner_id, import_id)
