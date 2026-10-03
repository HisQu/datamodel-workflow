"""One configured Git prompt set and owner-scoped, team-readable personal sets."""

from __future__ import annotations


import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal

from ..runtime.io_failures import SOURCE_FAILURES, remote_status
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from ..http_transport.auth_dependencies import get_authorized_user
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
from datamodel_workflow.http_transport.errors import domain_errors, request_data_errors
from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.datamodel.snapshots.models import SourceRequest, git_blob_sha
from ..pipeline.models import Recipe
from ..pipeline.recipes import load_recipe, resolve, resolve_output_type
from datamodel_workflow.steps.kinds.installed import REGISTRY
from ..generation.prompts import (
    PromptSource,
    configured_default_prompt_source,
    personal_prompt_path,
    selected_prompt_source,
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
        except SOURCE_FAILURES:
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
    installed_sources: tuple[SourceRequest, ...] = (),
    corpus_search_policy: CorpusSearchPolicy | None = None,
    reader: BranchReader = read_personal_branch,
    lister: BranchLister = list_personal_branch,
    writer: BranchWriter = write_personal_branch,
    date_reader: PromptDateReader = prompt_last_changed_at,
) -> APIRouter:
    """Keep Git I/O injected; authenticated route chooses all paths and refs."""
    sources = tuple(
        source
        for source in (default_source, modelling_source, *installed_sources)
        if source is not None
    )
    for source in sources:
        if source is not None:
            configured_default_prompt_source(source)
    router = APIRouter(prefix="/api/prompt-sets", tags=["prompt sets"])
    pipelines = APIRouter(prefix="/api/pipelines", tags=["pipelines"])

    def configured(task: PromptTask) -> SourceRequest:
        selected = {"annotation": default_source, "datamodel": modelling_source}[task]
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
        except SOURCE_FAILURES:
            return None

    async def checked_recipe(content: str, source: PromptSource) -> Recipe:
        with request_data_errors("Check the recipe YAML.", code="prompt.recipe.syntax"):
            recipe = load_recipe(content, source)
            resolve(recipe, REGISTRY)
        return recipe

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
                prompt_set = await checked_recipe(content, source)
            return PromptView.model_validate(
                {
                    "source": source.model_dump(mode="json"),
                    "content": content,
                    "prompt_set": prompt_set,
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
                {
                    "items": [
                        {
                            "type": item["kind"],
                            "output": item["output"],
                            "execution_mode": {
                                "ai": "provider",
                                "computed": "deterministic",
                                "human": "human",
                            }[str(item["mode"])],
                            "tools": ["lookup", "corpus_search"]
                            if corpus_search_policy is not None and item["mode"] == "ai"
                            else [],
                            "inputs": [
                                {
                                    "name": name,
                                    "accepts": " | ".join(port.types),
                                    "required": port.required,
                                    "saved_artifact": True,
                                }
                                for name, port in REGISTRY.get(
                                    str(item["kind"])
                                ).inputs.items()
                            ],
                        }
                        for item in REGISTRY.catalogue()
                    ]
                }
            )

    async def discover_starters() -> PromptStarterPage:
        with prompt_errors():
            items = []
            seen = set()
            for configured_source in sources:
                if configured_source in seen:
                    continue
                seen.add(configured_source)
                source = selected_prompt_source(configured_source)
                content = await asyncio.to_thread(read_pinned_prompt, source)
                recipe = await checked_recipe(content, source)
                result_types: dict[str, str] = {}
                for step in resolve(recipe, REGISTRY):
                    result_types[step.id] = resolve_output_type(
                        step,
                        REGISTRY.get(step.kind),
                        result_types,
                        recipe.external_inputs,
                    )
                date = await last_changed_at(source)
                items.append(
                    {
                        "id": recipe.id,
                        "recipe_id": recipe.id,
                        "name": recipe.id,
                        "source": source,
                        "result_types": tuple(dict.fromkeys(result_types.values())),
                        "display_name": recipe.id,
                        "description": "Pinned recipe from the configured Git source.",
                        "last_changed_at": date,
                        "modified_status": "verified"
                        if date is not None
                        else "unknown",
                        "components": [
                            {
                                "role": "recipe",
                                "source": source.model_dump(mode="json"),
                                "prompt_sha256": utf8_sha256(content),
                                "last_changed_at": date,
                            }
                        ],
                        "prompt_set": recipe,
                    }
                )
            return PromptStarterPage.model_validate({"items": items, "omitted": []})

    @router.get(
        "/starters", response_model=PromptStarterPage, response_model_exclude_unset=True
    )
    async def starters(
        task: Literal["datamodel"] = "datamodel",
        _: str = Depends(actor),
    ) -> PromptStarterPage:
        return await discover_starters()

    @pipelines.get(
        "/starters", response_model=PromptStarterPage, response_model_exclude_unset=True
    )
    async def pipeline_starters(_: str = Depends(actor)) -> PromptStarterPage:
        return await discover_starters()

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
                source = PromptSource(
                    repository=repo,
                    commit_sha=pinned.commit_sha,
                    path=personal_prompt_path(owner_id, set_id),
                    scope="personal",
                    owner_id=owner_id,
                )
                try:
                    prompt_set = await checked_recipe(pinned.content, source)
                except InvalidRequest:
                    continue
                if prompt_set.id != set_id:
                    continue
                items.append(
                    {
                        "set_id": set_id,
                        "source": source.model_dump(mode="json"),
                        "prompt_sha256": utf8_sha256(pinned.content),
                        "blob_sha": pinned.blob_sha,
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
                except SOURCE_FAILURES as error:
                    status = 404 if remote_status(error) == 404 else 503
                    raise HTTPException(
                        status, "personal prompt revision is unavailable"
                    ) from error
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
                prompt_set = await checked_recipe(current.content, source)
            if prompt_set.id != set_id:
                raise IntegrityViolation("personal prompt path differs from its set ID")
            return PersonalPromptView.model_validate(
                {
                    "source": source.model_dump(mode="json"),
                    "content": current.content,
                    "blob_sha": current.blob_sha,
                    "last_changed_at": await last_changed_at(source),
                    "prompt_set": prompt_set,
                    "can_write": actor_id == owner_id,
                    "can_create_copy": True,
                    "write_reason": None
                    if actor_id == owner_id
                    else "Only the owner can edit this recipe; save a copy under your name.",
                }
            )

    async def save_personal_prompt(
        set_id: str,
        body: PersonalPromptWrite,
        repo: str,
        branch: str,
        owner_id: str,
    ) -> PromptSaveResult:
        with prompt_errors():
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
            receipt: PromptWriteReceipt | None = None

            async def write(_: PromptSource, content: str) -> None:
                nonlocal receipt
                try:
                    receipt = await asyncio.to_thread(
                        writer, repo, branch, path, content, current.blob_sha
                    )
                except SOURCE_FAILURES as error:
                    if remote_status(error) in {409, 422}:
                        raise HTTPException(
                            409, "personal prompt changed during save"
                        ) from error
                    raise

            recipe = await checked_recipe(body.content, source)
            if recipe.id != set_id or source.path != personal_prompt_path(
                owner_id, recipe.id
            ):
                raise InvalidRequest(
                    "Personal recipe path differs from its ID",
                    code="prompt.personal_path_mismatch",
                )
            await write(source, body.content)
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
        repo, branch = writable(task)
        return await save_personal_prompt(set_id, body, repo, branch, owner_id)

    @pipelines.put(
        "/personal/{set_id}",
        response_model=PromptSaveResult,
        response_model_exclude_unset=True,
    )
    async def put_personal_pipeline(
        set_id: str,
        body: PersonalPromptWrite,
        repository: str = Query(min_length=1, max_length=200),
        owner_id: str = Depends(actor),
    ) -> PromptSaveResult:
        with prompt_errors():
            if repository not in {source.repository for source in sources}:
                raise InvalidRequest(
                    "Select an installed recipe repository",
                    code="recipe.repository_unavailable",
                )
            if not write_branch:
                raise HTTPException(
                    409, "Configure an explicit personal-prompt write branch."
                )
            return await save_personal_prompt(
                set_id, body, repository, write_branch, owner_id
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
            prompt_set = await checked_recipe(
                body.content, selected_prompt_source(configured(body.task))
            )
            return PromptPreviewResult.model_validate(
                {
                    "task": body.task,
                    "prompt_sha256": utf8_sha256(body.content),
                    "prompt_set": prompt_set,
                }
            )

    routes = APIRouter()
    routes.include_router(router)
    routes.include_router(pipelines)
    return routes
