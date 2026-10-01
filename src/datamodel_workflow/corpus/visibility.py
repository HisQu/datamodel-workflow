"""Corpus-wide publication version shared by edits and reviewed imports."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from datamodel_workflow.core.content_hash import json_sha256
from ..mongo_topology import MongoDeploymentError, require_transactions
from .models import CorpusScope, SourceConflict

TRANSACTION_TIMEOUT_SECONDS = 30


def scope_key(scope: CorpusScope) -> str:
    return json_sha256((scope.project_id, scope.corpus_id))


class CorpusUnavailable(RuntimeError):
    """The installed Mongo server cannot provide atomic corpus publication."""


class CorpusVisibility:
    def __init__(self, database: Any) -> None:
        self.collection = database["corpus_visibility"]
        self.database = database

    async def require_transactions(self) -> None:
        try:
            await require_transactions(self.database)
        except MongoDeploymentError:
            raise CorpusUnavailable(
                "corpus publication requires a MongoDB 5+ replica set"
            ) from None

    async def version(self, scope: CorpusScope, *, session: Any = None) -> int:
        row = await self.collection.find_one({"_id": scope_key(scope)}, session=session)
        return int(row["version"]) if row else 0

    async def advance(
        self, scope: CorpusScope, *, expected_version: int | None, session: Any
    ) -> int:
        """Advance inside the caller's transaction; the absent row means version zero."""
        current = await self.version(scope, session=session)
        if expected_version is not None and current != expected_version:
            raise SourceConflict("corpus visibility changed; review again", None)
        if current == 0:
            try:
                await self.collection.insert_one(
                    {
                        "_id": scope_key(scope),
                        "project_id": scope.project_id,
                        "corpus_id": scope.corpus_id,
                        "version": 1,
                    },
                    session=session,
                )
            except DuplicateKeyError as error:
                raise _VisibilityRace from error
            return 1
        result = await self.collection.update_one(
            {"_id": scope_key(scope), "version": current},
            {"$inc": {"version": 1}},
            session=session,
        )
        if result.modified_count != 1:
            raise SourceConflict("corpus visibility changed; review again", None)
        return current + 1

    async def transaction(self, mutation: Callable[[Any], Awaitable[Any]]) -> Any:
        """Run one bounded corpus write transaction without implying publication."""
        await self.require_transactions()
        async with asyncio.timeout(TRANSACTION_TIMEOUT_SECONDS):
            async with self.database.client.start_session() as session:
                return await session.with_transaction(
                    mutation,
                    read_concern=ReadConcern("snapshot"),
                    write_concern=WriteConcern("majority"),
                    max_commit_time_ms=10_000,
                )

    async def commit(
        self, scope: CorpusScope, mutation: Callable[[Any], Awaitable[bool]]
    ) -> bool:
        """Commit a head mutation and its fence together; retry safe Mongo races."""
        await self.require_transactions()

        async def transaction(session: Any) -> bool:
            changed = await mutation(session)
            if changed:
                await self.advance(scope, expected_version=None, session=session)
            return changed

        async with asyncio.timeout(TRANSACTION_TIMEOUT_SECONDS):
            for attempt in range(3):
                try:
                    return cast(bool, await self.transaction(transaction))
                except _VisibilityRace:
                    if attempt == 2:
                        raise
        raise RuntimeError("corpus visibility retry exhausted")


class _VisibilityRace(SourceConflict):
    """Concurrent first publication created the scope row."""

    def __init__(self) -> None:
        super().__init__("corpus visibility changed; review again", None)
