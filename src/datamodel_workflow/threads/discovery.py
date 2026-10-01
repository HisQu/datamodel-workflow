"""Shared time bounds and keyset ordering for private workflow history."""

from datetime import UTC, datetime
from dataclasses import dataclass
from typing import Any

from datamodel_workflow.core.errors import InvalidRequest
from .models import Status

HISTORY_PAGE_SIZE = 50
HISTORY_PAGE_LIMIT = 200
HISTORY_SEARCH_LENGTH = 120
HISTORY_QUERY_TIMEOUT_MS = 10000
RECORDED_RECIPE_PATHS = (
    "prompt_source",
    "candidate.prompt_source",
    "candidate.recipe_source",
)


@dataclass(frozen=True)
class HistoryPage:
    after: str = ""
    limit: int = HISTORY_PAGE_SIZE


@dataclass(frozen=True)
class HistoryFilters:
    """Owner-scoped discovery criteria shared by thread and cohort histories."""

    branch: str | None = None
    task: str | None = None
    document_id: str | None = None
    status: Status | None = None
    q: str | None = None
    corpus_id: str | None = None
    created_after: datetime | None = None
    created_before: datetime | None = None


@dataclass(frozen=True)
class RecipeIdentity:
    repository: str | None = None
    commit_sha: str | None = None
    path: str | None = None


def history_search(q: str | None, limit: int) -> str:
    if not 1 <= limit <= HISTORY_PAGE_LIMIT:
        raise InvalidRequest(
            f"history listing limit must be between 1 and {HISTORY_PAGE_LIMIT}",
            code="thread.history.page_limit",
        )
    needle = q.strip() if q is not None else ""
    if len(needle) > HISTORY_SEARCH_LENGTH:
        raise InvalidRequest(
            f"history search is limited to {HISTORY_SEARCH_LENGTH} characters",
            code="thread.history.search_limit",
        )
    return needle


def created_at_filter(
    after: datetime | None, before: datetime | None
) -> dict[str, Any]:
    bounds = {
        operator: value.replace(tzinfo=UTC)
        if value.tzinfo is None
        else value.astimezone(UTC)
        for operator, value in (("$gte", after), ("$lte", before))
        if value is not None
    }
    if "$gte" in bounds and "$lte" in bounds and bounds["$gte"] > bounds["$lte"]:
        raise InvalidRequest(
            "history creation bounds are reversed",
            code="thread.history.bounds_reversed",
        )
    return {"created_at": bounds} if bounds else {}


def older_than(field: str, timestamp: datetime, identifier: str) -> dict[str, Any]:
    return {
        "$or": [
            {field: {"$lt": timestamp}},
            {field: timestamp, "_id": {"$lt": identifier}},
        ]
    }


def recorded_recipe_stages(
    repository: str | None, commit_sha: str | None, path: str | None
) -> list[dict[str, Any]]:
    """Match an original attempt's complete Git pin, including superseded attempts."""
    if not any((repository, commit_sha, path)):
        return []
    if not all((repository, commit_sha, path)):
        raise InvalidRequest(
            "recipe history requires repository, commit SHA and path together",
            code="thread.history.recipe_identity_incomplete",
        )
    return [
        {
            "$lookup": {
                "from": "thread_items",
                "let": {"thread_id": "$_id"},
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {"$eq": ["$thread_id", "$$thread_id"]},
                            "type": "attempt",
                            "$or": [
                                {
                                    f"body.prepared.{prefix}.{key}": value
                                    for key, value in (
                                        ("repository", repository),
                                        ("commit_sha", commit_sha),
                                        ("path", path),
                                    )
                                }
                                for prefix in RECORDED_RECIPE_PATHS
                            ],
                        }
                    },
                    {"$limit": 1},
                    {"$project": {"_id": 1}},
                ],
                "as": "matching_recipe",
            }
        },
        {"$match": {"matching_recipe.0": {"$exists": True}}},
        {"$unset": "matching_recipe"},
    ]
