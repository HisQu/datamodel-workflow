"""One bounded, read-only page from an installed Mongo corpus source.

Connection creation and secret lookup belong to the composition boundary. This
adapter accepts a connected client, never stores its URI, and issues only find.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from bson import json_util
from pymongo.collation import Collation
from pymongo.errors import ExecutionTimeout, NetworkTimeout, PyMongoError

from .config import MongoSourceConfig
from .inputs import (
    ImportInputError,
    ParsedRecord,
    parse_records,
)
from ..models import valid_request_id


@dataclass(frozen=True)
class MongoSourceDescriptor:
    source_id: str
    database: str
    collection: str


@dataclass(frozen=True)
class MongoReadResult:
    # Canonical Extended JSON snapshot of projected Mongo values, not wire bytes.
    raw: bytes
    parsed: tuple[ParsedRecord, ...]
    next_after: str | None
    source: MongoSourceDescriptor


class MongoReadError(RuntimeError):
    def __init__(
        self,
        kind: Literal["unavailable", "timeout", "invalid_source", "limit"],
        message: str,
    ) -> None:
        super().__init__(message)
        self.kind = kind


async def read_mongo_page(
    client: Any,
    config: MongoSourceConfig,
    *,
    after_id: str | None = None,
) -> MongoReadResult:
    """Read one ID-ordered page with fixed filter/projection and no writes.

    The cursor is only a bounded preview continuation. A durable refresh must
    add its own frozen manifest, page journal and activation protocol.
    """
    identifier = config.recipe.id_field
    assert identifier is not None
    if after_id is not None:
        valid_request_id(after_id, "after ID", code="corpus.import.page_cursor")
    selected = (identifier, *config.recipe.text_fields, *config.recipe.metadata_fields)
    projection = {field: 1 for field in selected}
    if "_id" not in projection:
        projection["_id"] = 0
    query: dict[str, object] = {identifier: {"$gt": after_id}} if after_id else {}
    amount = config.limits.max_records + 1
    page: list[dict[str, object]] = []
    snapshot_parts: list[str] = []
    extra: dict[str, object] | None = None
    size = 2  # JSON array brackets.
    try:
        cursor = client[config.database][config.collection].find(query, projection)
        cursor = (
            cursor.collation(Collation(locale="simple"))
            .sort(identifier, 1)
            .limit(amount)
            .max_time_ms(config.max_time_ms)
        )
        try:
            async for row in cursor:
                if len(page) == config.limits.max_records:
                    extra = row
                    break
                selected_row = {field: row[field] for field in selected if field in row}
                encoded = json_util.dumps(
                    selected_row,
                    json_options=json_util.CANONICAL_JSON_OPTIONS,
                    sort_keys=True,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                size += len(encoded.encode()) + (1 if snapshot_parts else 0)
                if size > config.limits.max_bytes:
                    raise MongoReadError(
                        "limit", "Mongo page snapshot exceeds byte limit"
                    )
                snapshot_parts.append(encoded)
                page.append(selected_row)
        finally:
            await cursor.close()
    except (ExecutionTimeout, NetworkTimeout, TimeoutError) as error:
        raise MongoReadError("timeout", "Mongo source read timed out") from error
    except PyMongoError as error:
        raise MongoReadError(
            "unavailable", "Mongo source is unavailable or denied"
        ) from error
    except (TypeError, ValueError) as error:
        raise MongoReadError(
            "invalid_source", "Mongo source contains unsupported values"
        ) from error
    try:
        parsed = (
            parse_records(
                page, config.recipe, config.limits, locator_prefix="Mongo row"
            )
            if page
            else ()
        )
    except ImportInputError as error:
        raise MongoReadError("invalid_source", str(error)) from error
    more = extra is not None
    if extra is not None and extra.get(identifier) == parsed[-1].document_id:
        raise MongoReadError(
            "invalid_source", "Mongo source has a duplicate ID at page boundary"
        )
    next_after = parsed[-1].document_id if more else None
    raw = ("[" + ",".join(snapshot_parts) + "]").encode()
    return MongoReadResult(
        raw,
        parsed,
        next_after,
        MongoSourceDescriptor(config.source_id, config.database, config.collection),
    )
