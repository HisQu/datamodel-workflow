"""Shared thread HTTP commands, conflict handling and public state."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth import get_authorized_user
from ..corpus.config import CorpusPolicy
from ..generation.context import (
    AnnotationDraft,
    CompletionSelection,
    WorkflowContextChoice,
)
from ..generation.prompts import PersonalPromptChoice
from ..generation.limits import OutputChoice
from datamodel_workflow.core.text_references import ReferenceId
from datamodel_workflow.threads.models import ModellingDraftRef, Status
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.discovery import (
    HISTORY_PAGE_SIZE,
    HISTORY_PAGE_LIMIT,
    HISTORY_SEARCH_LENGTH,
    HistoryPage,
    HistoryFilters,
    RecipeIdentity,
)
from ..threads.acceptance.service import AcceptedRevisionConflict
from ..threads.repository import ThreadConflict, ThreadRevisionConflict
from .error_contracts import domain_errors
from .thread_responses import public_thread as public_thread


def thread_scope_dependency(
    *,
    project_id: str,
    corpus_policy: CorpusPolicy | Callable[[str], bool] | None = None,
) -> Callable[..., ThreadScope]:
    """Authorize the whole thread HTTP boundary before any route source I/O."""

    def scope(
        user: Annotated[dict[str, Any], Depends(get_authorized_user)],
    ) -> ThreadScope:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        owner_id = str(user["_id"])
        if corpus_policy is not None and not (
            corpus_policy(owner_id)
            if callable(corpus_policy)
            else corpus_policy.allows_read(owner_id)
        ):
            raise HTTPException(403, "Corpus read access denied")
        return ThreadScope(project_id=project_id, owner_id=owner_id)

    return scope


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HistoryListingQuery(BaseModel):
    """Flat public query fields translated to frozen private discovery criteria."""

    model_config = ConfigDict(frozen=True)
    after: str = ""
    limit: int = Field(default=HISTORY_PAGE_SIZE, ge=1, le=HISTORY_PAGE_LIMIT)
    branch: str | None = None
    task: ReferenceId | None = None
    document_id: str | None = None
    status: Status | None = None
    q: str | None = Field(default=None, max_length=HISTORY_SEARCH_LENGTH)
    corpus_id: str | None = Field(default=None, min_length=1, max_length=120)
    created_after: datetime | None = None
    created_before: datetime | None = None

    def page(self) -> HistoryPage:
        return HistoryPage(self.after, self.limit)

    def filters(self) -> HistoryFilters:
        return HistoryFilters(
            branch=self.branch,
            task=self.task,
            document_id=self.document_id,
            status=self.status,
            q=self.q,
            corpus_id=self.corpus_id,
            created_after=self.created_after,
            created_before=self.created_before,
        )


class ThreadListingQuery(HistoryListingQuery):
    recipe_repository: str | None = Field(default=None, min_length=1, max_length=240)
    recipe_commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    recipe_path: str | None = Field(default=None, min_length=1, max_length=1024)

    def recipe(self) -> RecipeIdentity:
        return RecipeIdentity(
            self.recipe_repository, self.recipe_commit_sha, self.recipe_path
        )


class StartAnnotation(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_id: str = Field(min_length=1, max_length=120)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    lane: Literal["interactive", "batch"] = "interactive"


class StartIntent(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    task: Literal["annotation", "datamodel", "extraction"] = "annotation"
    model_draft: ModellingDraftRef | None = None

    @model_validator(mode="after")
    def source_task_needs_document(self) -> StartIntent:
        if self.model_draft is not None and self.task != "extraction":
            raise ValueError("only extraction intents can bind a modelling draft")
        if self.task != "datamodel" and not self.document_ids:
            raise ValueError("source thread requires a linked document")
        return self

    @field_validator("document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        return value


class RevisionRequest(RequestModel):
    expected_revision: int = Field(strict=True, ge=1)


class ReplaceDocuments(RevisionRequest):
    document_ids: list[ReferenceId] = Field(max_length=20)
    refresh_document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)

    @field_validator("document_ids", "refresh_document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        return value

    @model_validator(mode="after")
    def refreshed_documents_are_selected(self) -> ReplaceDocuments:
        if not set(self.refresh_document_ids).issubset(self.document_ids):
            raise ValueError("refreshed documents must remain linked")
        return self


class RunAnnotation(RevisionRequest):
    target_document_id: str = Field(min_length=1, max_length=120)
    selection: CompletionSelection
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    expected_prepared_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )


class AddMessage(RevisionRequest):
    message_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    text: str = Field(min_length=1, max_length=16000)


class EditDraft(RevisionRequest):
    draft: AnnotationDraft

    @field_validator("draft", mode="before")
    @classmethod
    def json_draft(cls, value: Any) -> AnnotationDraft:
        return AnnotationDraft.model_validate_json(json.dumps(value))


class AcceptDraft(RequestModel):
    operation_id: str = Field(min_length=1, max_length=120)
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    expected_accepted_revision: int = Field(strict=True, ge=0)


class CopyDraft(RequestModel):
    new_thread_id: str = Field(
        min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$"
    )
    branch: str = Field(min_length=1, max_length=120)


@contextmanager
def thread_errors() -> Iterator[None]:
    with domain_errors():
        try:
            yield
        except AcceptedRevisionConflict as error:
            raise HTTPException(
                409,
                detail={
                    "code": "accepted_revision_conflict",
                    "message": "Accepted example changed; refresh its revision and retry.",
                    "current": {
                        "kind": "accepted_slot",
                        **error.state.model_dump(mode="json"),
                    },
                },
            ) from None
        except ThreadConflict as error:
            with domain_errors():
                current = jsonable_encoder(public_thread(error.current))
            raise HTTPException(
                409,
                detail={
                    "code": "stale_revision"
                    if isinstance(error, ThreadRevisionConflict)
                    else "state_conflict",
                    "message": "Thread state changed; refresh and retry.",
                    "current": current,
                },
            ) from None
