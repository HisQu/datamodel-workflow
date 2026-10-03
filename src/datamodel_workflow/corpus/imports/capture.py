"""Capture one installed Mongo page through the shared import staging boundary."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from collections.abc import Awaitable, Callable

from .config import MongoConnection
from .commands import ImportCapture, ImportPageIdentity, ImportPayload
from .inputs import ParsedImport
from .readers import MongoReadError, MongoReader
from .ports import ImportCaptureStore
from ..service import CorpusService
from ..ports import SourceRevisions


async def capture_installed_mongo_page[Revisions: SourceRevisions](
    corpus: CorpusService[Revisions],
    imports: ImportCaptureStore,
    connection: MongoConnection,
    *,
    owner_id: str,
    operation_id: str,
    after_id: str | None,
    reader: MongoReader,
    check_access: Callable[[], Awaitable[None]] | None = None,
) -> dict[str, Any] | None:
    """Return a staged preview, or None for a real empty terminal observation."""
    request_hash = hashlib.sha256(
        json.dumps(
            {
                "selection": connection.model_dump(
                    mode="json", exclude={"uri_env", "label"}
                ),
                "after_id": after_id,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    prior = await imports.resume(corpus.scope, owner_id, operation_id, request_hash)
    if prior is not None:
        return prior
    if check_access is not None:
        await check_access()
    page = await reader(connection, after_id)
    if check_access is not None:
        await check_access()
    if not page.parsed:
        if page.next_after is not None:
            raise MongoReadError(
                "invalid_source", "Empty Mongo page has a continuation cursor"
            )
        return None
    await corpus.read_current_many(tuple(row.document_id for row in page.parsed))
    if check_access is not None:
        await check_access()
    return await imports.stage(
        scope=corpus.scope,
        owner_id=owner_id,
        page=ImportPageIdentity(
            operation_id=operation_id,
            request_sha256=request_hash,
            after_id=after_id,
            next_after=page.next_after,
        ),
        capture=ImportCapture(
            source={
                "kind": "installed_mongo",
                "connection_id": connection.source_id,
                "locator": f"{connection.database}.{connection.collection}",
            }
        ),
        payload=ImportPayload(
            raw=page.raw,
            recipe=connection.recipe,
            parsed=ParsedImport(hashlib.sha256(page.raw).hexdigest(), page.parsed),
        ),
    )
