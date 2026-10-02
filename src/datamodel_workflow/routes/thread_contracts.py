"""Shared thread HTTP commands, conflict handling and public state."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth import get_authorized_user
from ..corpus.config import CorpusPolicy
from ..generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from ..generation.prompts import PersonalPromptChoice
from datamodel_workflow.core.limits import OutputChoice
from datamodel_workflow.core.text_references import ReferenceId
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope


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


class StartIntent(RequestModel):
    recipe_id: str | None = Field(default=None, min_length=1, max_length=120)
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    task: Literal["annotation", "datamodel", "extraction"] = "annotation"
    model_draft: ModellingDraftRef | None = None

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


class AcceptDraft(RequestModel):
    operation_id: str = Field(min_length=1, max_length=120)
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    expected_accepted_revision: int = Field(strict=True, ge=0)
