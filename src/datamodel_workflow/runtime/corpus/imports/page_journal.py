"""Bounded, owner-scoped references to staged pages of one generation."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from collections.abc import AsyncIterator
from typing import Any, cast

from pymongo.errors import DuplicateKeyError

from ....corpus.revision_encoding import corpus_identity_sha256, corpus_timestamp

Row = dict[str, Any]


class PageJournal:
    def __init__(self, database: Any) -> None:
        self.refs: Any = database["corpus_import_page_refs"]
        self.manifests: Any = database["corpus_import_manifests"]

    async def ensure_indexes(self) -> None:
        await self.refs.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("owner_id", 1),
                ("generation_id", 1),
                ("ordinal", 1),
            ],
            unique=True,
        )

    async def reserve(self, proposed: Row) -> Row:
        """Bind an operation ID to one immutable page sequence before member writes."""
        identity = {
            key: proposed[key] for key in ("project_id", "corpus_id", "owner_id")
        }
        try:
            await self.manifests.insert_one(proposed)
            return proposed
        except DuplicateKeyError:
            prior = await self.manifests.find_one({"_id": proposed["_id"], **identity})
            if (
                prior is None
                or prior.get("kind") not in {"generation_build", "generation"}
                or prior.get("page_digest") != proposed["page_digest"]
                or prior.get("page_count") != proposed["page_count"]
                or prior.get("expected_source_manifest_id")
                != proposed["expected_source_manifest_id"]
            ):
                raise InvalidRequest(
                    "generation operation ID reused with different pages",
                    code="corpus.generation.operation_reuse",
                ) from None
            return cast(Row, prior)

    async def append(self, manifest: Row, ordinal: int, page: Row) -> None:
        """A retry can only replay the same page at the same ordinal."""
        ref = {
            "_id": corpus_identity_sha256((manifest["_id"], ordinal)),
            "project_id": manifest["project_id"],
            "corpus_id": manifest["corpus_id"],
            "owner_id": manifest["owner_id"],
            "generation_id": manifest["_id"],
            "ordinal": ordinal,
            "page_import_id": page["_id"],
            "page_fingerprint": page["fingerprint"],
        }
        try:
            await self.refs.insert_one(ref)
        except DuplicateKeyError:
            prior = await self.refs.find_one({"_id": ref["_id"]})
            if prior is None or any(
                prior.get(key) != value for key, value in ref.items()
            ):
                raise InvalidRequest(
                    "generation page replay differs from reserved sequence",
                    code="corpus.generation.page_replay",
                ) from None

    async def observation(self, manifest: Row, ordinal: int) -> Row | None:
        return cast(
            Row | None,
            await self.refs.find_one(
                {
                    "_id": corpus_identity_sha256((manifest["_id"], ordinal)),
                    "project_id": manifest["project_id"],
                    "corpus_id": manifest["corpus_id"],
                    "owner_id": manifest["owner_id"],
                    "generation_id": manifest["_id"],
                    "ordinal": ordinal,
                }
            ),
        )

    async def append_terminal(
        self, manifest: Row, ordinal: int, after_id: str | None
    ) -> None:
        """Remember an empty terminal read before advancing the scan cursor."""
        ref = {
            "_id": corpus_identity_sha256((manifest["_id"], ordinal)),
            "project_id": manifest["project_id"],
            "corpus_id": manifest["corpus_id"],
            "owner_id": manifest["owner_id"],
            "generation_id": manifest["_id"],
            "ordinal": ordinal,
            "terminal_after_id": after_id,
            "observed_at": corpus_timestamp(),
        }
        try:
            await self.refs.insert_one(ref)
        except DuplicateKeyError:
            prior = await self.observation(manifest, ordinal)
            if prior is None or any(
                prior.get(key) != value
                for key, value in ref.items()
                if key != "observed_at"
            ):
                raise IntegrityViolation(
                    "terminal observation differs from reserved scan"
                ) from None

    async def pages(self, manifest: Row) -> AsyncIterator[Row]:
        """Stream a sealed or reserved generation, including old local array manifests."""
        identity = {
            key: manifest[key] for key in ("project_id", "corpus_id", "owner_id")
        }
        if "page_import_ids" in manifest:
            for page_id in manifest["page_import_ids"]:
                page = await self.manifests.find_one({"_id": page_id, **identity})
                if page is None:
                    raise IntegrityViolation("sealed generation page is missing")
                yield page
            return
        query = {
            **identity,
            "generation_id": manifest["_id"],
            "page_import_id": {"$exists": True},
        }
        ordinal = 0
        async for ref in self.refs.find(query).sort("ordinal", 1):
            if ref["ordinal"] != ordinal:
                raise IntegrityViolation("generation page journal has a gap")
            page = await self.manifests.find_one(
                {"_id": ref["page_import_id"], **identity}
            )
            if page is None or page["fingerprint"] != ref["page_fingerprint"]:
                raise IntegrityViolation("sealed generation page is missing or changed")
            yield page
            ordinal += 1
        if ordinal != manifest["page_count"]:
            raise IntegrityViolation("generation page journal is incomplete")
