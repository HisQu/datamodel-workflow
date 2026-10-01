"""Authenticated GitHub push invalidation for the shared snapshot cache."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..datamodel_snapshots.source import SnapshotSource
from datamodel_workflow.core.context import RefType


class SnapshotWebhookResponse(BaseModel):
    success: bool
    invalidated: bool


def create_github_webhook_router(
    *,
    secret: str,
    repositories: frozenset[str],
    source_factory: Callable[[], SnapshotSource],
) -> APIRouter:
    router = APIRouter()

    @router.post("/api/github/snapshot-webhook", response_model=SnapshotWebhookResponse)
    async def snapshot_webhook(request: Request) -> SnapshotWebhookResponse:
        if not secret:
            raise HTTPException(503, "GitHub webhook is not configured.")
        body = await request.body()
        if len(body) > 1_048_576:
            raise HTTPException(413, "Webhook payload is too large.")
        expected = (
            "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        )
        signature = request.headers.get("X-Hub-Signature-256", "")
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            raise HTTPException(401, "Invalid GitHub webhook signature.")
        event = request.headers.get("X-GitHub-Event")
        if event == "ping":
            return SnapshotWebhookResponse(success=True, invalidated=False)
        if event != "push":
            return SnapshotWebhookResponse(success=True, invalidated=False)
        try:
            payload = json.loads(body)
            repository = payload["repository"]["full_name"]
            ref = payload["ref"]
            if not isinstance(repository, str) or not isinstance(ref, str):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise HTTPException(400, "Invalid GitHub push payload.") from None
        if repository not in repositories:
            raise HTTPException(403, "Repository is not configured for this instance.")
        ref_type: RefType
        if ref.startswith("refs/heads/"):
            ref_type, ref_name = "branch", ref.removeprefix("refs/heads/")
        elif ref.startswith("refs/tags/"):
            ref_type, ref_name = "tag", ref.removeprefix("refs/tags/")
        else:
            raise HTTPException(400, "Unsupported GitHub push ref.")
        if not ref_name:
            raise HTTPException(400, "GitHub push ref is empty.")
        await asyncio.to_thread(
            source_factory().invalidate,
            repository,
            ref_type=ref_type,
            ref_name=ref_name,
        )
        return SnapshotWebhookResponse(success=True, invalidated=True)

    return router
