"""One configured Git prompt set and owner-scoped, team-readable personal sets."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any, Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from ..auth import get_authorized_user
from ..content_hash import utf8_sha256
from ..datamodel_snapshots.models import SourceRequest
from ..generation.pipelines import resolve_installed_pipeline, stage_type_catalogue
from ..generation.prompts import (
    PromptSource,
    parse_prompt_set,
    personal_prompt_path,
    selected_prompt_source,
)
from ..generation.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
    list_personal_branch,
    read_personal_branch,
    read_pinned_prompt,
    save_personal_prompt,
    write_personal_branch,
)

BranchReader = Callable[[str, str, str], BranchPrompt]
BranchLister = Callable[[str, str, str, str | None, int], PersonalPromptPage]
BranchWriter = Callable[[str, str, str, str, str | None], PromptWriteReceipt]


class PersonalPromptWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=128000)
    expected_blob_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")


PromptTask = Literal["annotation", "datamodel"]


class PromptPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: PromptTask
    content: str = Field(min_length=1, max_length=128000)


def create_prompt_router(
    *,
    default_source: SourceRequest | None,
    modelling_source: SourceRequest | None,
    write_branch: str | None,
    reader: BranchReader = read_personal_branch,
    lister: BranchLister = list_personal_branch,
    writer: BranchWriter = write_personal_branch,
) -> APIRouter:
    """Keep Git I/O injected; authenticated route chooses all paths and refs."""
    if any(source and source.path.startswith("prompts/personal/")
           for source in (default_source, modelling_source)):
        raise ValueError("configured default prompt cannot use the personal namespace")
    router = APIRouter(prefix="/api/prompt-sets", tags=["prompt sets"])

    def configured(task: PromptTask) -> SourceRequest:
        selected = default_source if task == "annotation" else modelling_source
        if selected is None:
            raise HTTPException(409, f"Configure a {task} prompt repository.")
        return selected

    def writable(task: PromptTask) -> tuple[str, str]:
        repo = configured(task).repository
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
    async def default_prompt(
        task: PromptTask = "annotation", _: str = Depends(actor),
    ) -> dict[str, Any]:
        request = configured(task)
        try:
            source = selected_prompt_source(request)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        content = await asyncio.to_thread(read_pinned_prompt, source)
        try:
            prompt_set = parse_prompt_set(content)
            resolve_installed_pipeline(prompt_set, task)
        except ValueError as error:
            raise HTTPException(409, "configured default prompt is invalid") from error
        return {
            "source": source.model_dump(mode="json"),
            "content": content,
            "prompt_set": prompt_set.model_dump(mode="json"),
            "can_write": bool(write_branch),
            "write_reason": None if write_branch else "Configure a personal-prompt write branch.",
        }

    @router.get("/stage-types")
    async def stage_types(
        task: Literal["datamodel"] = "datamodel", _: str = Depends(actor),
    ) -> dict[str, Any]:
        return {"items": stage_type_catalogue()}

    @router.get("/personal")
    async def personal_catalogue(
        task: PromptTask = "annotation", cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        owner_id: str = Depends(actor),
    ) -> dict[str, Any]:
        repo, branch = writable(task)
        try:
            page = await asyncio.to_thread(lister, repo, branch, owner_id, cursor, limit)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        items: list[dict[str, Any]] = []
        for set_id, pinned in page.items:
            if pinned.content is None or pinned.blob_sha is None:
                raise HTTPException(409, "personal prompt listing lacks verified content")
            try:
                prompt_set = parse_prompt_set(pinned.content)
                resolve_installed_pipeline(prompt_set, task)
            except ValueError:
                continue
            if prompt_set.id != set_id:
                continue
            source = PromptSource(
                repository=repo, commit_sha=pinned.commit_sha,
                path=personal_prompt_path(owner_id, set_id),
                scope="personal", owner_id=owner_id,
            )
            items.append({
                "set_id": set_id, "source": source.model_dump(mode="json"),
                "prompt_sha256": utf8_sha256(pinned.content),
                "blob_sha": pinned.blob_sha,
            })
        return {"items": items, "next_cursor": page.next_cursor}

    @router.get("/personal/{owner_id}/{set_id}")
    async def personal_prompt(
        owner_id: str, set_id: str, task: PromptTask = "annotation",
        actor_id: str = Depends(actor),
    ) -> dict[str, Any]:
        repo, branch = writable(task)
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
            resolve_installed_pipeline(prompt_set, task)
        except ValueError as error:
            raise HTTPException(409, "stored personal prompt is invalid") from error
        if prompt_set.id != set_id:
            raise HTTPException(409, "personal prompt path differs from its set ID")
        return {
            "source": source.model_dump(mode="json"),
            "content": current.content,
            "blob_sha": current.blob_sha,
            "prompt_set": prompt_set.model_dump(mode="json"),
            "can_write": actor_id == owner_id,
            "can_create_copy": True,
            "write_reason": None if actor_id == owner_id else "Only the owner can edit this recipe; save a copy under your name.",
        }

    @router.put("/personal/{set_id}")
    async def put_personal_prompt(
        set_id: str, body: PersonalPromptWrite, task: PromptTask = "annotation",
        owner_id: str = Depends(actor),
    ) -> dict[str, Any]:
        repo, branch = writable(task)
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
        try:
            resolve_installed_pipeline(parse_prompt_set(body.content), task)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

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

    @router.post("/preview")
    async def preview_prompt(
        body: PromptPreview, _: str = Depends(actor),
    ) -> dict[str, Any]:
        try:
            prompt_set = parse_prompt_set(body.content)
            resolve_installed_pipeline(prompt_set, body.task)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {
            "task": body.task,
            "prompt_sha256": utf8_sha256(body.content),
            "prompt_set": prompt_set.model_dump(mode="json"),
        }

    return router
