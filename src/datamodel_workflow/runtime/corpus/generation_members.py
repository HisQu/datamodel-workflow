"""Reference-only membership of published source generations."""

from __future__ import annotations

import re
from typing import Any, cast

from ...corpus.models import CorpusScope, SourceConflict

Row = dict[str, Any]


def document_id_filter(after: str | None, query_prefix: str) -> Row:
    """Use the same literal ID range in head and published-generation scans."""
    match: Row = {}
    if after is not None:
        match["$gt"] = after
    if query_prefix:
        match["$regex"] = "^" + re.escape(query_prefix)
    return {"document_id": match} if match else {}


class GenerationMembers:
    def __init__(self, database: Any) -> None:
        self.sources: Any = database["corpus_import_sources"]
        self.members: Any = database["corpus_generation_members"]
        self.receipts: Any = database["corpus_import_receipts"]

    async def ensure_indexes(self) -> None:
        await self.members.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("source_key", 1),
                ("generation_id", 1),
                ("document_id", 1),
            ],
            unique=True,
        )
        await self.members.create_index(
            [
                ("project_id", 1),
                ("corpus_id", 1),
                ("document_id", 1),
                ("generation_id", 1),
                ("revision", 1),
            ]
        )

    @staticmethod
    def _active_pipeline(scope: CorpusScope, match: Row, limit: int) -> list[Row]:
        return [
            {
                "$match": {
                    "project_id": scope.project_id,
                    "corpus_id": scope.corpus_id,
                    **match,
                }
            },
            {"$sort": {"document_id": 1}},
            {
                "$lookup": {
                    "from": "corpus_import_sources",
                    "let": {"source": "$source_key", "generation": "$generation_id"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {
                                    "$and": [
                                        {"$eq": ["$_id", "$$source"]},
                                        {
                                            "$eq": [
                                                "$active_generation_id",
                                                "$$generation",
                                            ]
                                        },
                                        {"$eq": ["$project_id", scope.project_id]},
                                        {"$eq": ["$corpus_id", scope.corpus_id]},
                                    ]
                                }
                            }
                        }
                    ],
                    "as": "active_source",
                }
            },
            {"$unwind": "$active_source"},
            {"$limit": limit},
            {"$project": {"active_source": 0}},
        ]

    async def current_members(
        self,
        scope: CorpusScope,
        ids: tuple[str, ...],
        *,
        session: Any,
    ) -> dict[str, Row]:
        if not ids:
            return {}
        cursor = await self.members.aggregate(
            self._active_pipeline(
                scope,
                {"document_id": {"$in": list(ids)}},
                len(ids) + 1,
            ),
            session=session,
        )
        rows = await cursor.to_list(len(ids) + 1)
        by_id: dict[str, Row] = {}
        for row in rows:
            if row["document_id"] in by_id:
                raise SourceConflict("active sources claim the same document ID", None)
            by_id[row["document_id"]] = row
        return by_id

    async def list_candidates(
        self,
        scope: CorpusScope,
        after: str | None,
        limit: int,
        *,
        session: Any,
        query_prefix: str = "",
    ) -> dict[str, Row]:
        query = document_id_filter(after, query_prefix)
        cursor = await self.members.aggregate(
            self._active_pipeline(
                scope,
                query,
                limit,
            ),
            session=session,
        )
        rows = await cursor.to_list(limit)
        by_id: dict[str, Row] = {}
        for row in rows:
            if row["document_id"] in by_id:
                raise SourceConflict("active sources claim the same document ID", None)
            by_id[row["document_id"]] = row
        return by_id

    async def published(
        self,
        scope: CorpusScope,
        document_id: str,
        revision: str,
        *,
        session: Any,
    ) -> bool:
        cursor = await self.members.aggregate(
            self._published_pipeline(
                scope,
                document_id,
                revision=revision,
                limit=1,
            ),
            session=session,
        )
        rows = await cursor.to_list(1)
        return bool(rows)

    async def published_for_document(
        self,
        scope: CorpusScope,
        document_id: str,
        *,
        session: Any,
        limit: int,
        before_sequence: int | None = None,
    ) -> list[Row]:
        cursor = await self.members.aggregate(
            self._published_pipeline(
                scope,
                document_id,
                limit=limit,
                before_sequence=before_sequence,
            ),
            session=session,
        )
        rows = await cursor.to_list(limit)
        return cast(list[Row], rows)

    @staticmethod
    def _published_pipeline(
        scope: CorpusScope,
        document_id: str,
        *,
        limit: int,
        revision: str | None = None,
        before_sequence: int | None = None,
    ) -> list[Row]:
        match: Row = {
            "project_id": scope.project_id,
            "corpus_id": scope.corpus_id,
            "document_id": document_id,
            "disposition": "present",
        }
        if revision is not None:
            match["revision"] = revision
        pipeline: list[Row] = [
            {"$match": match},
            {
                "$lookup": {
                    "from": "corpus_import_receipts",
                    "let": {"generation": "$generation_id", "source": "$source_key"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {
                                    "$and": [
                                        {"$eq": ["$_id", "$$generation"]},
                                        {"$eq": ["$generation_id", "$$generation"]},
                                        {"$eq": ["$source_key", "$$source"]},
                                        {"$eq": ["$project_id", scope.project_id]},
                                        {"$eq": ["$corpus_id", scope.corpus_id]},
                                    ]
                                }
                            }
                        },
                        {"$project": {"visibility_version": 1}},
                    ],
                    "as": "receipt",
                }
            },
            {"$unwind": "$receipt"},
            {
                "$group": {
                    "_id": "$revision",
                    "sequence": {"$min": "$receipt.visibility_version"},
                }
            },
        ]
        if before_sequence is not None:
            pipeline.append({"$match": {"sequence": {"$lt": before_sequence}}})
        pipeline.extend(({"$sort": {"sequence": -1, "_id": -1}}, {"$limit": limit}))
        return pipeline

    async def removed_ids(
        self,
        scope: CorpusScope,
        ids: tuple[str, ...],
    ) -> set[str]:
        members = await self.current_members(scope, ids, session=None)
        return {
            identifier
            for identifier, member in members.items()
            if member["disposition"] == "removed"
        }
