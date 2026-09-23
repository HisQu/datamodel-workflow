"""One configured Git prompt set and owner-scoped, team-readable personal sets."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..auth import get_authorized_user
from ..generation.context import PromptSource
from ..generation.prompts import (
    BranchPrompt,
    parse_prompt_set,
    personal_prompt_path,
    read_personal_branch,
    PromptWriteReceipt,
    read_pinned_prompt,
    save_personal_prompt,
    write_personal_branch,
)

BranchReader = Callable[[str, str, str], BranchPrompt]
BranchWriter = Callable[[str, str, str, str, str | None], PromptWriteReceipt]


class PersonalPromptWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=128000)
    expected_blob_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")


def create_prompt_router(
    *,
    repository: str | None,
    default_commit_sha: str | None,
    default_path: str | None,
    write_branch: str | None,
    reader: BranchReader = read_personal_branch,
    writer: BranchWriter = write_personal_branch,
) -> APIRouter:
    """Keep Git I/O injected; authenticated route chooses all paths and refs."""
    if default_path and default_path.startswith("prompts/personal/"):
        raise ValueError("configured default prompt cannot use the personal namespace")
    router = APIRouter(prefix="/api/prompt-sets", tags=["annotation prompt sets"])

    def configured() -> str:
        if not repository:
            raise HTTPException(409, "Configure a shared prompt repository.")
        return repository

    def writable() -> tuple[str, str]:
        repo = configured()
        if not write_branch:
            raise HTTPException(
                409, "Configure an explicit personal-prompt write branch."
            )
        return repo, write_branch

    def actor(user: dict[str, Any] = Depends(get_authorized_user)) -> str:
        identifier = str(user.get("_id") or "")
        if not identifier:
            raise HTTPException(401, "Authentication required")
        return identifier

    @router.get("/default")
    async def default_prompt(_: str = Depends(actor)) -> dict[str, Any]:
        repo = configured()
        if not default_commit_sha or not default_path:
            raise HTTPException(
                409, "Configure a default prompt at an exact Git commit."
            )
        source = PromptSource(
            repository=repo,
            commit_sha=default_commit_sha,
            path=default_path,
            scope="default",
        )
        content = await asyncio.to_thread(read_pinned_prompt, source)
        try:
            prompt_set = parse_prompt_set(content)
        except ValueError as error:
            raise HTTPException(409, "configured default prompt is invalid") from error
        return {
            "source": source.model_dump(mode="json"),
            "content": content,
            "prompt_set": prompt_set.model_dump(mode="json"),
        }

    @router.get("/personal/{owner_id}/{set_id}")
    async def personal_prompt(
        owner_id: str, set_id: str, _: str = Depends(actor)
    ) -> dict[str, Any]:
        repo, branch = writable()
        try:
            path = personal_prompt_path(owner_id, set_id)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        current = await asyncio.to_thread(reader, repo, branch, path)
        if current.content is None:
            raise HTTPException(404, "personal prompt not found")
        source = PromptSource(
            repository=repo,
            commit_sha=current.commit_sha,
            path=path,
            scope="personal",
            owner_id=owner_id,
        )
        try:
            prompt_set = parse_prompt_set(current.content)
        except ValueError as error:
            raise HTTPException(409, "stored personal prompt is invalid") from error
        if prompt_set.id != set_id:
            raise HTTPException(409, "personal prompt path differs from its set ID")
        return {
            "source": source.model_dump(mode="json"),
            "content": current.content,
            "blob_sha": current.blob_sha,
            "prompt_set": prompt_set.model_dump(mode="json"),
        }

    @router.put("/personal/{set_id}")
    async def put_personal_prompt(
        set_id: str, body: PersonalPromptWrite, owner_id: str = Depends(actor)
    ) -> dict[str, Any]:
        repo, branch = writable()
        try:
            path = personal_prompt_path(owner_id, set_id)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        current = await asyncio.to_thread(reader, repo, branch, path)
        if current.blob_sha != body.expected_blob_sha:
            raise HTTPException(
                409, "personal prompt changed; reload its current blob SHA"
            )
        if current.content is not None and current.blob_sha is None:
            raise HTTPException(409, "personal prompt has no verified blob identity")
        source = PromptSource(
            repository=repo,
            commit_sha=current.commit_sha,
            path=path,
            scope="personal",
            owner_id=owner_id,
        )

        receipt: PromptWriteReceipt | None = None

        async def write(_: PromptSource, content: str) -> None:
            nonlocal receipt
            try:
                receipt = await asyncio.to_thread(
                    writer, repo, branch, path, content, current.blob_sha
                )
            except requests.HTTPError as error:
                if error.response is not None and error.response.status_code in {
                    409,
                    422,
                }:
                    raise HTTPException(
                        409, "personal prompt changed during save"
                    ) from error
                raise

        try:
            await save_personal_prompt(
                actor_id=owner_id, source=source, content=body.content, writer=write
            )
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        if receipt is None:
            raise RuntimeError("prompt writer did not return a Git commit")
        saved_source = PromptSource(
            repository=repo,
            commit_sha=receipt.commit_sha,
            path=path,
            scope="personal",
            owner_id=owner_id,
        )
        return {
            "set_id": set_id,
            "path": path,
            "saved": True,
            "source": saved_source.model_dump(mode="json"),
            "blob_sha": receipt.blob_sha,
        }

    return router
