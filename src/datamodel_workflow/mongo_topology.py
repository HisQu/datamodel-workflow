"""Shared MongoDB deployment requirement for transactional application storage."""

from __future__ import annotations

from typing import Any

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError


class MongoDeploymentError(RuntimeError):
    """The configured MongoDB deployment cannot provide required transactions."""


async def require_transactions(database: AsyncDatabase[dict[str, Any]]) -> None:
    """Require MongoDB 5+ on a replica set before initializing application storage."""
    try:
        hello = await database.command("hello")
    except PyMongoError:
        raise MongoDeploymentError(
            "Cannot verify MongoDB deployment; configure a reachable MongoDB 5+ replica set"
        ) from None
    if not hello.get("setName") or hello.get("maxWireVersion", 0) < 13:
        raise MongoDeploymentError("DMW requires a MongoDB 5+ replica set")
