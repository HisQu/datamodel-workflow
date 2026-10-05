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
from ....corpus.imports.corpus_import_review import (
    ImportReviewObservation,
    ImportReviewPage,
    absence_review_is_stale,
    build_generation_preview_sha256,
    build_import_member_review,
    build_import_preview,
    build_page_import_preview,
    classify_import_row,
    render_activated_import_review,
    render_import_record,
)

Row = dict[str, Any]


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
                return render_activated_import_review(receipt["review"])
            scope = CorpusScope(manifest["project_id"], manifest["corpus_id"])
            ids = [row["document_id"] for row in manifest["rows"]]
            visibility_version, current = await self.corpus.current_many_with_version(
                scope, ids
            )
            state = await self.sources.find_one({"_id": manifest["source_key"]})
            source_manifest = state["active_manifest_id"] if state else None
            if await self.corpus.visibility_version(scope) != visibility_version:
                raise SourceConflict(
                    "corpus changed during import preview; review again", None
                )
            return build_page_import_preview(
                manifest, current, source_manifest, visibility_version
            )

    async def review_generation(self, manifest: Row) -> Row:
        with stored_data_errors():
            receipt = await self.receipts.find_one({"_id": manifest["_id"]})
            if receipt is not None:
                return render_activated_import_review(receipt["review"])
            scope = CorpusScope(manifest["project_id"], manifest["corpus_id"])
            source_state = await self.sources.find_one({"_id": manifest["source_key"]})
            active = source_state["active_manifest_id"] if source_state else None
            observation = ImportReviewObservation(
                manifest["source_key"],
                active != manifest["expected_source_manifest_id"],
            )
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
                    status = classify_import_row(
                        item,
                        actual.document.revision if actual else None,
                        observation,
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
            digest = build_generation_preview_sha256(manifest, active, version)
            first_page = await self.generation_rows(
                scope,
                manifest["owner_id"],
                manifest["_id"],
                expected_preview_sha256=digest,
                after_id=None,
                limit=100,
            )
            return build_import_preview(
                manifest,
                ImportReviewPage(
                    digest,
                    version,
                    counts,
                    tuple(first_page["items"]),
                    first_page["next_after"],
                ),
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
                absence_review_is_stale(
                    row["absence_decision"],
                    current[row["document_id"]].document
                    if row["document_id"] in current
                    else None,
                )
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
                build_generation_preview_sha256(manifest, active, version)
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
        observation = ImportReviewObservation(
            manifest["source_key"], source_changed, receipt is not None
        )
        items = [
            build_import_member_review(
                member,
                staged.get((member.get("page_import_id"), member["document_id"])),
                current.get(member["document_id"]),
                observation,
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
                return render_import_record(member, None, current, prior)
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
        return render_import_record(item, proposed, current, base)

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
