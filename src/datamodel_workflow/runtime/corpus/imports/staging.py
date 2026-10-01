"""Reference-only generation staging and unresolved prior membership."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

from typing import Any, cast

from pymongo import UpdateOne

from ....corpus.imports.inputs import ImportLimits
from ....corpus.models import CorpusScope
from ..repository import CorpusRepository
from ....corpus.revision_encoding import corpus_identity_sha256

Row = dict[str, Any]


class GenerationStager:
    def __init__(self, corpus: CorpusRepository, limits: ImportLimits) -> None:
        self.corpus = corpus
        self.limits = limits

    async def seal_page(
        self,
        scope: CorpusScope,
        source_key: str,
        generation_id: str,
        page: Row,
    ) -> None:
        """Persist and verify one page of immutable revision references."""
        ids = tuple(item["document_id"] for item in page["rows"])
        heads = await self.corpus.read_heads(scope, ids)
        prior_members = await self.corpus.generations.current_members(
            scope,
            ids,
            session=None,
        )
        operations = []
        by_id = {item["document_id"]: item for item in page["rows"]}
        for item in page["rows"]:
            head = heads.get(item["document_id"])
            prior_member = prior_members.get(item["document_id"])
            member = {
                "_id": corpus_identity_sha256((generation_id, item["document_id"])),
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": generation_id,
                "document_id": item["document_id"],
                "revision": item["revision"],
                "original_revision": (
                    head["original_revision"]
                    if head
                    else prior_member["original_revision"]
                    if prior_member
                    else item["revision"]
                ),
                "disposition": "present",
                "row_locator": item["row_locator"],
                "page_import_id": page["_id"],
                "prior_upstream_revision": item["base_revision"],
            }
            operations.append(
                UpdateOne({"_id": member["_id"]}, {"$setOnInsert": member}, upsert=True)
            )
        members = self.corpus.generations.members
        await members.bulk_write(operations, ordered=False)
        stored = (
            await members.find(
                {
                    "_id": {
                        "$in": [
                            corpus_identity_sha256((generation_id, identifier))
                            for identifier in ids
                        ]
                    },
                }
            )
            .limit(len(ids))
            .to_list(len(ids))
        )
        if len(stored) != len(ids) or any(
            row["generation_id"] != generation_id
            or row["source_key"] != source_key
            or row["revision"] != by_id[row["document_id"]]["revision"]
            for row in stored
        ):
            raise IntegrityViolation(
                "generation page replay differs from staged references"
            )

    async def carry_unseen(
        self,
        scope: CorpusScope,
        source_key: str,
        generation_id: str,
        source_state: Row | None,
    ) -> int:
        """Retain absent prior evidence and mark it unresolved before a pointer flip."""
        if not source_state:
            return 0
        if source_state.get("active_generation_id"):
            prior = self.corpus.generations.members.find(
                {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    "source_key": source_key,
                    "generation_id": source_state["active_generation_id"],
                    "disposition": "present",
                }
            ).sort("document_id", 1)
        else:
            prior = self.corpus.heads.find(
                {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    "upstream_source_key": source_key,
                }
            ).sort("document_id", 1)
        current = self.corpus.generations.members.find(
            {
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": generation_id,
            }
        ).sort("document_id", 1)
        current_iter = current.__aiter__()
        candidate = await anext(current_iter, None)
        batch: list[UpdateOne] = []
        async for old in prior:
            while (
                candidate is not None and candidate["document_id"] < old["document_id"]
            ):
                candidate = await anext(current_iter, None)
            if candidate is not None and candidate["document_id"] == old["document_id"]:
                continue
            retained = {
                "_id": corpus_identity_sha256((generation_id, old["document_id"])),
                "project_id": scope.project_id,
                "corpus_id": scope.corpus_id,
                "source_key": source_key,
                "generation_id": generation_id,
                "document_id": old["document_id"],
                "revision": old.get("revision", old.get("upstream_revision")),
                "original_revision": old["original_revision"],
                "disposition": "present",
                "row_locator": old.get("row_locator", "prior import"),
                "unverified_absence": True,
            }
            batch.append(
                UpdateOne(
                    {"_id": retained["_id"]}, {"$setOnInsert": retained}, upsert=True
                )
            )
            if len(batch) == self.limits.max_records:
                await self.corpus.generations.members.bulk_write(batch, ordered=False)
                batch.clear()
        if batch:
            await self.corpus.generations.members.bulk_write(batch, ordered=False)
        return cast(
            int,
            await self.corpus.generations.members.count_documents(
                {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    "source_key": source_key,
                    "generation_id": generation_id,
                    "unverified_absence": True,
                }
            ),
        )
