"""Owner-scoped import preview, exact record inspection and recent review list."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

from typing import Any, cast

from .page_journal import PageJournal
from ....corpus.models import (
    CorpusScope,
    SourceConflict,
    utc_timestamp,
    valid_request_id,
)
from ..repository import CorpusRepository
from ....corpus.revision_encoding import corpus_identity_sha256

Row = dict[str, Any]


def _row_status(
    item: Row, actual_id: str | None, source_key: str, source_changed: bool
) -> str:
    """Classify one staged source row against its current reviewed base."""
    if source_changed or actual_id != item["expected_current_revision"]:
        return "conflict"
    if item["expected_source_key"] not in (None, source_key):
        return "conflict"
    if actual_id is None:
        return "added"
    if item["revision"] == item["base_revision"] or actual_id == item["revision"]:
        return "unchanged"
    if item["base_revision"] is None or actual_id != item["base_revision"]:
        return "conflict"
    return "changed"


class ImportReviewer:
    def __init__(self, corpus: CorpusRepository) -> None:
        self.corpus = corpus
        database = corpus.heads.database
        self.journal = PageJournal(database)
        self.manifests: Any = database["corpus_import_manifests"]
        self.receipts: Any = database["corpus_import_receipts"]
        self.sources: Any = database["corpus_import_sources"]

    @staticmethod
    def identity(scope: CorpusScope, owner_id: str) -> Row:
        valid_request_id(owner_id, "owner ID", code="corpus.import.owner_id")
        return {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "owner_id": owner_id,
        }

    async def manifest(self, scope: CorpusScope, owner_id: str, import_id: str) -> Row:
        valid_request_id(import_id, "import ID", code="corpus.import.import_id")
        row = await self.manifests.find_one(
            {"_id": import_id, **self.identity(scope, owner_id)}
        )
        if row is None:
            raise ResourceNotFound("import not found in owner/corpus scope")
        return cast(Row, row)

    async def _review(self, manifest: Row) -> Row:
        with stored_data_errors():
            if manifest.get("kind") == "generation":
                return await self.review_generation(manifest)
            if manifest.get("kind") in {"scan", "generation_build"}:
                raise SourceConflict(
                    "generation assembly is incomplete; retry sealing", None
                )
            receipt = await self.receipts.find_one({"_id": manifest["_id"]})
            if receipt:
                review = receipt["review"]
                return {
                    **review,
                    "state": "activated",
                    "created_at": utc_timestamp(review["created_at"]),
                    "retrieved_at": utc_timestamp(review["retrieved_at"]),
                }
            scope = CorpusScope(manifest["project_id"], manifest["corpus_id"])
            ids = [row["document_id"] for row in manifest["rows"]]
            visibility_version, current = await self.corpus.current_many_with_version(
                scope, ids
            )
            state = await self.sources.find_one({"_id": manifest["source_key"]})
            source_manifest = state["active_manifest_id"] if state else None
            source_changed = source_manifest != manifest["expected_source_manifest_id"]
            rows: list[Row] = []
            counts = {name: 0 for name in ("added", "changed", "unchanged", "conflict")}
            for item in manifest["rows"]:
                actual = current.get(item["document_id"])
                actual_id = actual.document.revision if actual else None
                status = _row_status(
                    item, actual_id, manifest["source_key"], source_changed
                )
                counts[status] += 1
                rows.append(
                    {
                        "document_id": item["document_id"],
                        "row_locator": item["row_locator"],
                        "text_sha256": item["text_sha256"],
                        "revision": item["revision"],
                        "base_revision": item["base_revision"],
                        "current_revision": actual_id,
                        "status": status,
                        "metadata": item["metadata"],
                    }
                )
            if await self.corpus.visibility_version(scope) != visibility_version:
                raise SourceConflict(
                    "corpus changed during import preview; review again", None
                )
            review_hash = corpus_identity_sha256(
                (
                    manifest["fingerprint"],
                    source_manifest,
                    visibility_version,
                    [
                        (row["document_id"], row["current_revision"], row["status"])
                        for row in rows
                    ],
                )
            )
            return {
                "import_id": manifest["_id"],
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "owner_id": manifest["owner_id"],
                "source": manifest["source"],
                "source_sha256": manifest["source_sha256"],
                "recipe": manifest["recipe"],
                "recipe_sha256": manifest["recipe_sha256"],
                "rights": manifest["rights"],
                "created_at": utc_timestamp(manifest["created_at"]),
                "retrieved_at": utc_timestamp(manifest["retrieved_at"]),
                "state": "staged",
                "activation_ready": False,
                "next_after": manifest.get("next_after"),
                "preview_sha256": review_hash,
                "visibility_version": visibility_version,
                "counts": counts,
                "rows": rows,
                "conflicts": [
                    row["document_id"] for row in rows if row["status"] == "conflict"
                ],
            }

    async def review_generation(self, manifest: Row) -> Row:
        with stored_data_errors():
            receipt = await self.receipts.find_one({"_id": manifest["_id"]})
            if receipt is not None:
                review = receipt["review"]
                if "rows_next_after" not in review:
                    review = {
                        **review,
                        "rows_next_after": (
                            review["rows"][-1]["document_id"]
                            if review.get("rows_truncated") and review["rows"]
                            else None
                        ),
                    }
                rows = [self._activated_absence_row(row) for row in review["rows"]]
                return {
                    **review,
                    "rows": rows,
                    "state": "activated",
                    "created_at": utc_timestamp(review["created_at"]),
                    "retrieved_at": utc_timestamp(review["retrieved_at"]),
                }
            scope = CorpusScope(manifest["project_id"], manifest["corpus_id"])
            source_state = await self.sources.find_one({"_id": manifest["source_key"]})
            active = source_state["active_manifest_id"] if source_state else None
            counts = {
                name: 0
                for name in (
                    "added",
                    "changed",
                    "unchanged",
                    "conflict",
                    "unresolved_removal",
                    "kept_absent",
                    "excluded_absent",
                )
            }
            version: int | None = None
            async for page in self.journal.pages(manifest):
                ids = tuple(item["document_id"] for item in page["rows"])
                observed_version, current = await self.corpus.current_many_with_version(
                    scope, ids
                )
                if version is None:
                    version = observed_version
                elif version != observed_version:
                    raise SourceConflict(
                        "corpus changed during generation review", None
                    )
                for item in page["rows"]:
                    actual = current.get(item["document_id"])
                    status = _row_status(
                        item,
                        actual.document.revision if actual else None,
                        manifest["source_key"],
                        active != manifest["expected_source_manifest_id"],
                    )
                    counts[status] += 1
            counts["unresolved_removal"] = manifest.get("unresolved_removals", 0)
            counts["kept_absent"] = manifest.get("kept_absent", 0)
            counts["excluded_absent"] = manifest.get("excluded_absent", 0)
            if version is None:
                version = await self.corpus.visibility_version(scope)
            counts["conflict"] += await self._stale_absence_count(
                manifest, scope, version
            )
            if await self.corpus.visibility_version(scope) != version:
                raise SourceConflict("corpus changed during generation review", None)
            digest = self.generation_preview_sha256(manifest, active, version)
            first_page = await self.generation_rows(
                scope,
                manifest["owner_id"],
                manifest["_id"],
                expected_preview_sha256=digest,
                after_id=None,
                limit=100,
            )
            rows = first_page["items"]
            return {
                "import_id": manifest["_id"],
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "owner_id": manifest["owner_id"],
                "source": manifest["source"],
                "source_sha256": manifest["source_sha256"],
                "recipe": manifest["recipe"],
                "recipe_sha256": manifest["recipe_sha256"],
                "rights": manifest["rights"],
                "created_at": utc_timestamp(manifest["created_at"]),
                "retrieved_at": utc_timestamp(manifest["retrieved_at"]),
                "state": "staged",
                "activation_ready": True,
                "next_after": None,
                "preview_sha256": digest,
                "visibility_version": version,
                "counts": counts,
                "rows": rows,
                "rows_truncated": first_page["next_after"] is not None,
                "rows_next_after": first_page["next_after"],
                "conflicts": [
                    row["document_id"] for row in rows if row["status"] == "conflict"
                ],
            }

    @staticmethod
    def generation_preview_sha256(
        manifest: Row, active: str | None, version: int
    ) -> str:
        """Bind a reviewed generation to its current publication and decision facts."""
        facts = (manifest["fingerprint"], manifest["page_digest"], active, version)
        decision_digest = manifest.get("decision_digest")
        return corpus_identity_sha256(
            (*facts, decision_digest) if decision_digest else facts
        )

    async def _stale_absence_count(
        self, manifest: Row, scope: CorpusScope, version: int
    ) -> int:
        query = {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": manifest["source_key"],
            "generation_id": manifest["_id"],
            "unverified_absence": True,
            "absence_decision": {"$exists": True},
        }
        cursor = self.corpus.generations.members.find(
            query,
            {
                "document_id": 1,
                "absence_decision.reviewed_document": 1,
            },
        )
        stale = 0
        batch: list[Row] = []

        async def compare() -> int:
            observed, current = await self.corpus.current_many_with_version(
                scope,
                tuple(row["document_id"] for row in batch),
            )
            if observed != version:
                raise SourceConflict("corpus changed during generation review", None)
            return sum(
                (
                    current[row["document_id"]].document.model_dump()
                    if row["document_id"] in current
                    else None
                )
                != row["absence_decision"]["reviewed_document"]
                for row in batch
            )

        async for member in cursor:
            batch.append(member)
            if len(batch) == 100:
                stale += await compare()
                batch.clear()
        if batch:
            stale += await compare()
        return stale

    @staticmethod
    def _activated_absence_row(row: Row) -> Row:
        if row["status"] not in {"kept_absent", "excluded_absent"}:
            return row
        reviewed = row["absence_decision"]["reviewed_document"]
        return {
            **row,
            "current_revision": (
                (reviewed["revision"] if reviewed else row["revision"])
                if row["status"] == "kept_absent"
                else None
            ),
        }

    async def _generation_review_state(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        manifest: Row,
        expected_preview_sha256: str,
    ) -> tuple[Row | None, int | None, bool]:
        """Bind review rows to an activated receipt or the current source fence."""
        receipt = await self.receipts.find_one(
            {
                "_id": import_id,
                **self.identity(scope, owner_id),
            }
        )
        if receipt is not None:
            if receipt["preview_sha256"] != expected_preview_sha256:
                raise SourceConflict(
                    "review rows use a different activated preview", None
                )
            version: int | None = None
            source_changed = False
        else:
            version = await self.corpus.visibility_version(scope)
            source = await self.sources.find_one({"_id": manifest["source_key"]})
            active = source["active_manifest_id"] if source else None
            source_changed = active != manifest["expected_source_manifest_id"]
            if (
                self.generation_preview_sha256(manifest, active, version)
                != expected_preview_sha256
            ):
                raise SourceConflict("import preview is stale; review again", None)
        return receipt, version, source_changed

    async def generation_rows(
        self,
        scope: CorpusScope,
        owner_id: str,
        import_id: str,
        *,
        expected_preview_sha256: str,
        after_id: str | None,
        limit: int,
    ) -> Row:
        """Read one keyset page from the same reviewed generation."""
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "review row limit must be between 1 and 100",
                code="corpus.import.review_page_limit",
            )
        if after_id is not None:
            valid_request_id(
                after_id, "review row cursor", code="corpus.import.review_cursor"
            )
        manifest = await self.manifest(scope, owner_id, import_id)
        if manifest.get("kind") in {"scan", "generation_build"}:
            raise SourceConflict(
                "generation assembly is incomplete; retry sealing", None
            )
        if manifest.get("kind") != "generation":
            raise InvalidRequest(
                "review rows require a sealed generation",
                code="corpus.import.sealed_generation_required",
            )
        receipt, version, source_changed = await self._generation_review_state(
            scope,
            owner_id,
            import_id,
            manifest,
            expected_preview_sha256,
        )
        query: Row = {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "source_key": manifest["source_key"],
            "generation_id": import_id,
        }
        if after_id is not None:
            query["document_id"] = {"$gt": after_id}
        members = (
            await self.corpus.generations.members.find(query)
            .sort(
                "document_id",
                1,
            )
            .limit(limit + 1)
            .to_list(limit + 1)
        )
        selected = members[:limit]
        page_ids = tuple(
            {
                member["page_import_id"]
                for member in selected
                if not member.get("unverified_absence")
            }
        )
        pages = (
            await self.manifests.find(
                {
                    "_id": {"$in": list(page_ids)},
                    **self.identity(scope, owner_id),
                    "source_key": manifest["source_key"],
                },
                {"rows": 1},
            )
            .limit(len(page_ids))
            .to_list(len(page_ids))
            if page_ids
            else []
        )
        if len(pages) != len(page_ids):
            raise IntegrityViolation("sealed generation page is missing")
        staged = {
            (page["_id"], item["document_id"]): item
            for page in pages
            for item in page["rows"]
        }
        ids = tuple(member["document_id"] for member in selected)
        if version is not None:
            observed, current = await self.corpus.current_many_with_version(scope, ids)
            if observed != version:
                raise SourceConflict("import preview is stale; review again", None)
        else:
            current = {}
        items = [
            self._member_summary(
                member,
                staged,
                current,
                receipt is not None,
                manifest["source_key"],
                source_changed,
            )
            for member in selected
        ]
        if (
            version is not None
            and await self.corpus.visibility_version(scope) != version
        ):
            raise SourceConflict("import preview is stale; review again", None)
        return {
            "items": items,
            "next_after": (items[-1]["document_id"] if len(members) > limit else None),
            "preview_sha256": expected_preview_sha256,
        }

    @staticmethod
    def _member_summary(
        member: Row,
        staged: dict[tuple[str, str], Row],
        current: dict[str, Any],
        activated: bool,
        source_key: str,
        source_changed: bool,
    ) -> Row:
        if member.get("unverified_absence"):
            decision = member.get("absence_decision")
            status = (
                {"keep": "kept_absent", "exclude": "excluded_absent"}[
                    decision["action"]
                ]
                if decision
                else "unresolved_removal"
            )
            actual = current.get(member["document_id"])
            actual_document = actual.document.model_dump() if actual else None
            if (
                decision
                and not activated
                and actual_document != decision["reviewed_document"]
            ):
                status = "conflict"
            return {
                "document_id": member["document_id"],
                "revision": member["revision"],
                "current_revision": (
                    (decision["reviewed_document"] or member).get("revision")
                    if activated and decision and decision["action"] == "keep"
                    else None
                    if activated
                    else actual.document.revision
                    if actual
                    else None
                ),
                "status": status,
                "row_locator": member["row_locator"],
                "absence_decision": decision,
            }
        item = staged.get((member["page_import_id"], member["document_id"]))
        if item is None or item["revision"] != member["revision"]:
            raise IntegrityViolation("sealed generation row is missing")
        actual = current.get(member["document_id"])
        current_revision = (
            item["expected_current_revision"]
            if activated
            else actual.document.revision
            if actual
            else None
        )
        status = _row_status(
            item, current_revision, source_key, False if activated else source_changed
        )
        return {
            "document_id": item["document_id"],
            "revision": item["revision"],
            "current_revision": current_revision,
            "status": status,
            "row_locator": item["row_locator"],
            "text_sha256": item["text_sha256"],
            "base_revision": item["base_revision"],
            "metadata": item["metadata"],
        }

    async def preview(self, scope: CorpusScope, owner_id: str, import_id: str) -> Row:
        return await self._review(await self.manifest(scope, owner_id, import_id))

    async def record(
        self, scope: CorpusScope, owner_id: str, import_id: str, document_id: str
    ) -> Row:
        """Exact proposed/current/common-base text for an owner's three-way review."""
        valid_request_id(document_id, "document ID", code="corpus.source.document_id")
        manifest = await self.manifest(scope, owner_id, import_id)
        if manifest.get("kind") in {"scan", "generation_build"}:
            raise SourceConflict(
                "generation assembly is incomplete; retry sealing", None
            )
        activated = False
        if manifest.get("kind") == "generation":
            activated = (
                await self.receipts.find_one(
                    {
                        "_id": import_id,
                        **self.identity(scope, owner_id),
                    }
                )
                is not None
            )
            member = await self.corpus.generations.members.find_one(
                {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    "source_key": manifest["source_key"],
                    "generation_id": import_id,
                    "document_id": document_id,
                }
            )
            if member is None:
                raise ResourceNotFound("record not found in import")
            if member.get("unverified_absence"):
                prior = await self.corpus.read_recorded_revision(
                    scope,
                    document_id,
                    member["revision"],
                )
                if prior is None:
                    raise IntegrityViolation(
                        "prior imported source revision is missing"
                    )
                decision = member.get("absence_decision")
                reviewed = decision.get("reviewed_document") if decision else None
                current = (
                    await self.corpus.read_recorded_revision(
                        scope,
                        document_id,
                        reviewed["revision"] if reviewed else member["revision"],
                    )
                    if activated and decision and decision["action"] == "keep"
                    else None
                    if activated
                    else await self.corpus.current(scope, document_id)
                )
                return {
                    "document_id": document_id,
                    "row_locator": member["row_locator"],
                    "metadata": {},
                    "proposed": None,
                    "current": {
                        "document": current.document.model_dump(),
                        "sections": list(current.sections),
                    }
                    if current
                    else None,
                    "base": {
                        "document": prior.document.model_dump(),
                        "sections": list(prior.sections),
                    },
                    "absence_decision": decision,
                }
            with stored_data_errors():
                manifest = await self.manifest(
                    scope, owner_id, member["page_import_id"]
                )
        item = next(
            (row for row in manifest["rows"] if row["document_id"] == document_id), None
        )
        if item is None:
            raise ResourceNotFound("record not found in import")
        proposed = await self.corpus.read_recorded_revision(
            scope,
            document_id,
            item["revision"],
            include_staged=True,
        )
        if proposed is None:
            raise IntegrityViolation("staged import revision is missing")
        current = (
            await self.corpus.read_recorded_revision(
                scope,
                document_id,
                item["expected_current_revision"],
            )
            if activated and item["expected_current_revision"]
            else None
            if activated
            else await self.corpus.current(scope, document_id)
        )
        base = (
            await self.corpus.read_recorded_revision(
                scope, document_id, item["base_revision"]
            )
            if item["base_revision"]
            else None
        )
        return {
            "document_id": document_id,
            "row_locator": item["row_locator"],
            "metadata": item["metadata"],
            "proposed": {
                "document": proposed.document.model_dump(),
                "sections": list(proposed.sections),
            },
            "current": {
                "document": current.document.model_dump(),
                "sections": list(current.sections),
            }
            if current
            else None,
            "base": {
                "document": base.document.model_dump(),
                "sections": list(base.sections),
            }
            if base
            else None,
        }

    async def list_for(
        self, scope: CorpusScope, owner_id: str, *, limit: int = 50
    ) -> list[Row]:
        if not 1 <= limit <= 100:
            raise InvalidRequest(
                "limit must be between 1 and 100", code="corpus.import.page_limit"
            )
        identity = self.identity(scope, owner_id)
        historic = (
            await self.receipts.find(identity, {"_id": 1})
            .sort(
                "activated_at",
                -1,
            )
            .limit(limit)
            .to_list(limit)
        )
        historic_ids = [row["_id"] for row in historic]
        rows = (
            await self.manifests.find(
                {
                    **identity,
                    "$or": [{"kind": "generation"}, {"_id": {"$in": historic_ids}}],
                },
                {
                    "original_bytes": 0,
                    "rows": 0,
                    "fingerprint": 0,
                },
            )
            .sort("created_at", -1)
            .limit(limit)
            .to_list(limit)
        )
        receipts = (
            await self.receipts.find(
                {
                    "_id": {"$in": [row["_id"] for row in rows]},
                    **identity,
                },
                {"_id": 1},
            )
            .limit(len(rows))
            .to_list(len(rows))
            if rows
            else []
        )
        activated = {receipt["_id"] for receipt in receipts}
        return [
            {
                "import_id": row["_id"],
                "source": row["source"],
                "source_sha256": row["source_sha256"],
                "created_at": utc_timestamp(row["created_at"]),
                "state": "activated" if row["_id"] in activated else "staged",
            }
            for row in rows
        ]
