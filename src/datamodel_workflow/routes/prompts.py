"""One configured Git prompt set and owner-scoped, team-readable personal sets."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from ..auth import get_authorized_user
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)
from .prompt_responses import (
    PersonalPromptPageView,
    PersonalPromptView,
    PromptPreviewResult,
    PromptSaveResult,
    PromptStarterPage,
    PromptView,
    StageTypePage,
)
from .error_contracts import domain_errors, request_data_errors
from ..corpus.config import CorpusSearchPolicy
from ..datamodel_snapshots.models import SourceRequest, git_blob_sha
from ..datamodel_snapshots.source import SnapshotSourceError
from ..generation.pipelines import resolve_installed_pipeline, stage_type_catalogue
from ..generation.starters import NER_OPA_STARTER_ID, build_starters
from ..generation.prompts import (
    save_personal_prompt,
    PromptSource,
    PromptSet,
    parse_prompt_set,
    personal_prompt_path,
    selected_prompt_source,
    resolve_prompt_blocks,
)
from ..runtime.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
    list_personal_branch,
    read_personal_branch,
    read_pinned_prompt,
    prompt_last_changed_at,
    write_personal_branch,
)

BranchReader = Callable[[str, str, str], BranchPrompt]
BranchLister = Callable[[str, str, str, str | None, int], PersonalPromptPage]
BranchWriter = Callable[[str, str, str, str, str | None], PromptWriteReceipt]
PromptDateReader = Callable[[PromptSource], str | None]


@contextmanager
def prompt_errors() -> Iterator[None]:
    with domain_errors():
        try:
            yield
        except (requests.RequestException, SnapshotSourceError):
            raise HTTPException(
                503,
                detail={
                    "code": "prompt_source_unavailable",
                    "message": "The prompt source is unavailable; retry the same operation.",
                },
            ) from None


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
    corpus_search_policy: CorpusSearchPolicy | None = None,
    reader: BranchReader = read_personal_branch,
    lister: BranchLister = list_personal_branch,
    writer: BranchWriter = write_personal_branch,
    date_reader: PromptDateReader = prompt_last_changed_at,
) -> APIRouter:
    """Keep Git I/O injected; authenticated route chooses all paths and refs."""
    if any(
        source and source.path.startswith("prompts/personal/")
        for source in (default_source, modelling_source)
    ):
        raise IntegrityViolation(
            "configured default prompt cannot use the personal namespace"
        )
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

    async def last_changed_at(source: PromptSource) -> str | None:
        try:
            return await asyncio.to_thread(date_reader, source)
        except (requests.RequestException, SnapshotSourceError):
            return None

    async def checked_recipe(
        content: str, task: PromptTask, source: PromptSource | None = None
    ) -> PromptSet:
        with request_data_errors("Check the recipe YAML.", code="prompt.recipe.syntax"):
            original = parse_prompt_set(content)
        effective = await asyncio.to_thread(
            resolve_prompt_blocks,
            original,
            source or selected_prompt_source(configured(task)),
            reader=read_pinned_prompt,
        )
        resolve_installed_pipeline(effective, task)
        return original

    @router.get(
        "/default", response_model=PromptView, response_model_exclude_unset=True
    )
    async def default_prompt(
        task: PromptTask = "annotation",
        _: str = Depends(actor),
    ) -> PromptView:
        with prompt_errors():
            request = configured(task)
            with stored_data_errors():
                source = selected_prompt_source(request)
            content = await asyncio.to_thread(read_pinned_prompt, source)
            with stored_data_errors():
                prompt_set = await checked_recipe(content, task, source)
            return PromptView.model_validate(
                {
                    "source": source.model_dump(mode="json"),
                    "content": content,
                    "prompt_set": prompt_set.model_dump(mode="json"),
                    "can_write": bool(write_branch),
                    "write_reason": None
                    if write_branch
                    else "Configure a personal-prompt write branch.",
                }
            )

    @router.get(
        "/stage-types", response_model=StageTypePage, response_model_exclude_unset=True
    )
    async def stage_types(
        task: Literal["datamodel"] = "datamodel",
        _: str = Depends(actor),
    ) -> StageTypePage:
        with prompt_errors():
            return StageTypePage.model_validate(
                {"items": stage_type_catalogue(search_policy=corpus_search_policy)}
            )

    @router.get(
        "/starters", response_model=PromptStarterPage, response_model_exclude_unset=True
    )
    async def starters(
        task: Literal["datamodel"] = "datamodel",
        _: str = Depends(actor),
    ) -> PromptStarterPage:
        with prompt_errors():
            try:
                with stored_data_errors():
                    model_source = selected_prompt_source(configured("datamodel"))
                model_content = await asyncio.to_thread(
                    read_pinned_prompt, model_source
                )
                with stored_data_errors():
                    available = await asyncio.to_thread(
                        build_starters,
                        model_source,
                        model_content,
                        reader=read_pinned_prompt,
                    )
            except (requests.RequestException, SnapshotSourceError):
                raise HTTPException(
                    503, "configured modelling source is unavailable"
                ) from None
            annotation: tuple[PromptSource, str] | None = None
            omitted: list[dict[str, str]] = []
            if default_source is not None:
                try:
                    with stored_data_errors():
                        ner_source = selected_prompt_source(default_source)
                    ner_content = await asyncio.to_thread(
                        read_pinned_prompt, ner_source
                    )
                    annotation = (ner_source, ner_content)
                    with stored_data_errors():
                        available = await asyncio.to_thread(
                            build_starters,
                            model_source,
                            model_content,
                            annotation,
                            reader=read_pinned_prompt,
                        )
                except (
                    IntegrityViolation,
                    requests.RequestException,
                    SnapshotSourceError,
                ):
                    omitted.append(
                        {
                            "id": NER_OPA_STARTER_ID,
                            "reason": "annotation_source_unavailable",
                        }
                    )
            else:
                omitted.append(
                    {
                        "id": NER_OPA_STARTER_ID,
                        "reason": "annotation_source_unconfigured",
                    }
                )
            component_dates: dict[tuple[str, str, str], str | None] = {}
            items: list[dict[str, Any]] = []
            for starter in available:
                components: list[dict[str, Any]] = []
                for component in starter.components:
                    source = component.source
                    key = (source.repository, source.commit_sha, source.path)
                    if key not in component_dates:
                        component_dates[key] = await last_changed_at(source)
                    components.append(
                        {
                            **component.model_dump(mode="json"),
                            "last_changed_at": component_dates[key],
                        }
                    )
                dates = [value["last_changed_at"] for value in components]
                verified = bool(dates) and all(date is not None for date in dates)
                items.append(
                    {
                        "id": starter.id,
                        "display_name": starter.display_name,
                        "description": starter.description,
                        "last_changed_at": max(
                            date for date in dates if date is not None
                        )
                        if verified
                        else None,
                        "modified_status": "verified" if verified else "unknown",
                        "components": components,
                        "prompt_set": starter.prompt_set.model_dump(mode="json"),
                    }
                )
            return PromptStarterPage.model_validate(
                {"items": items, "omitted": omitted}
            )

    @router.get(
        "/personal",
        response_model=PersonalPromptPageView,
        response_model_exclude_unset=True,
    )
    async def personal_catalogue(
        task: PromptTask = "annotation",
        cursor: str | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        owner_id: str = Depends(actor),
    ) -> PersonalPromptPageView:
        with prompt_errors():
            repo, branch = writable(task)
            page = await asyncio.to_thread(
                lister, repo, branch, owner_id, cursor, limit
            )
            items: list[dict[str, Any]] = []
            for set_id, pinned in page.items:
                if pinned.content is None or pinned.blob_sha is None:
                    raise IntegrityViolation(
                        "personal prompt listing lacks verified content"
                    )
                try:
                    prompt_set = await checked_recipe(pinned.content, task)
                except InvalidRequest:
                    continue
                if prompt_set.id != set_id:
                    continue
                source = PromptSource(
                    repository=repo,
                    commit_sha=pinned.commit_sha,
                    path=personal_prompt_path(owner_id, set_id),
                    scope="personal",
                    owner_id=owner_id,
                )
                items.append(
                    {
                        "set_id": set_id,
                        "source": source.model_dump(mode="json"),
                        "prompt_sha256": utf8_sha256(pinned.content),
                        "blob_sha": pinned.blob_sha,
                        **(
                            {
                                "applicability": prompt_set.applicability.model_dump(
                                    mode="json"
                                )
                            }
                            if prompt_set.applicability is not None
                            else {}
                        ),
                    }
                )
            return PersonalPromptPageView.model_validate(
                {"items": items, "next_cursor": page.next_cursor}
            )

    @router.get(
        "/personal/{owner_id}/{set_id}",
        response_model=PersonalPromptView,
        response_model_exclude_unset=True,
    )
    async def personal_prompt(
        owner_id: str,
        set_id: str,
        task: PromptTask = "annotation",
        commit_sha: str | None = Query(default=None, pattern=r"^[0-9a-f]{40}$"),
        actor_id: str = Depends(actor),
    ) -> PersonalPromptView:
        with prompt_errors():
            repo, branch = writable(task)
            with request_data_errors(
                "Select a valid personal prompt owner and set ID.",
                code="prompt.personal.path_invalid",
            ):
                path = personal_prompt_path(owner_id, set_id)
            if commit_sha is None:
                current = await asyncio.to_thread(reader, repo, branch, path)
            else:
                pinned_source = PromptSource(
                    repository=repo,
                    commit_sha=commit_sha,
                    path=path,
                    scope="personal",
                    owner_id=owner_id,
                )
                try:
                    content = await asyncio.to_thread(read_pinned_prompt, pinned_source)
                except requests.HTTPError as error:
                    status = (
                        404
                        if error.response is not None
                        and error.response.status_code == 404
                        else 503
                    )
                    raise HTTPException(
                        status, "personal prompt revision is unavailable"
                    ) from error
                except (requests.RequestException, SnapshotSourceError):
                    raise HTTPException(
                        503, "personal prompt revision is unavailable"
                    ) from None
                current = BranchPrompt(
                    commit_sha, content, git_blob_sha(content.encode("utf-8"))
                )
            if current.content is None:
                raise ResourceNotFound("personal prompt not found")
            source = PromptSource(
                repository=repo,
                commit_sha=current.commit_sha,
                path=path,
                scope="personal",
                owner_id=owner_id,
            )
            with stored_data_errors():
                prompt_set = await checked_recipe(current.content, task, source)
            if prompt_set.id != set_id:
                raise IntegrityViolation("personal prompt path differs from its set ID")
            return PersonalPromptView.model_validate(
                {
                    "source": source.model_dump(mode="json"),
                    "content": current.content,
                    "blob_sha": current.blob_sha,
                    "last_changed_at": await last_changed_at(source),
                    "prompt_set": prompt_set.model_dump(mode="json"),
                    "can_write": actor_id == owner_id,
                    "can_create_copy": True,
                    "write_reason": None
                    if actor_id == owner_id
                    else "Only the owner can edit this recipe; save a copy under your name.",
                }
            )

    @router.put(
        "/personal/{set_id}",
        response_model=PromptSaveResult,
        response_model_exclude_unset=True,
    )
    async def put_personal_prompt(
        set_id: str,
        body: PersonalPromptWrite,
        task: PromptTask = "annotation",
        owner_id: str = Depends(actor),
    ) -> PromptSaveResult:
        with prompt_errors():
            repo, branch = writable(task)
            with request_data_errors(
                "Select a valid personal prompt owner and set ID.",
                code="prompt.personal.path_invalid",
            ):
                path = personal_prompt_path(owner_id, set_id)
            current = await asyncio.to_thread(reader, repo, branch, path)
            if current.blob_sha != body.expected_blob_sha:
                raise HTTPException(
                    409, "personal prompt changed; reload its current blob SHA"
                )
            if current.content is not None and current.blob_sha is None:
                raise HTTPException(
                    409, "personal prompt has no verified blob identity"
                )
            source = PromptSource(
                repository=repo,
                commit_sha=current.commit_sha,
                path=path,
                scope="personal",
                owner_id=owner_id,
            )
            await checked_recipe(body.content, task, source)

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

            await save_personal_prompt(
                reader=read_pinned_prompt,
                actor_id=owner_id,
                source=source,
                content=body.content,
                writer=write,
            )
            if receipt is None:
                raise RuntimeError("prompt writer did not return a Git commit")
            saved_source = PromptSource(
                repository=repo,
                commit_sha=receipt.commit_sha,
                path=path,
                scope="personal",
                owner_id=owner_id,
            )
            return PromptSaveResult.model_validate(
                {
                    "set_id": set_id,
                    "path": path,
                    "saved": True,
                    "source": saved_source.model_dump(mode="json"),
                    "blob_sha": receipt.blob_sha,
                }
            )

    @router.post(
        "/preview",
        response_model=PromptPreviewResult,
        response_model_exclude_unset=True,
    )
    async def preview_prompt(
        body: PromptPreview,
        _: str = Depends(actor),
    ) -> PromptPreviewResult:
        with prompt_errors():
            prompt_set = await checked_recipe(body.content, body.task)
            return PromptPreviewResult.model_validate(
                {
                    "task": body.task,
                    "prompt_sha256": utf8_sha256(body.content),
                    "prompt_set": prompt_set.model_dump(mode="json"),
                }
            )

    return router
