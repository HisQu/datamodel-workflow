"""Pinned recipe sources, personal revisions and safe template markers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from collections.abc import Callable, Sequence
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from datamodel_workflow.datamodel.snapshots.models import SourceRequest
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest

_PART = re.compile(r"\{\{|\}\}|\{(?P<source>[a-z][a-z0-9_.]*)(?::(?P<count>\d+))?\}")
_OWNER = re.compile(r"[A-Za-z0-9_-]{1,120}\Z")
_SET_ID = re.compile(r"[a-z][a-z0-9_-]{0,79}\Z")
MAX_PROMPT_BYTES = 128_000


@dataclass(frozen=True)
class BranchPrompt:
    commit_sha: str
    content: str | None
    blob_sha: str | None


@dataclass(frozen=True)
class PersonalPromptPage:
    items: tuple[tuple[str, BranchPrompt], ...]
    next_cursor: str | None


@dataclass(frozen=True)
class PromptWriteReceipt:
    commit_sha: str
    blob_sha: str


class PromptSource(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    repository: str
    commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    path: str
    scope: Literal["default", "personal"]
    owner_id: str | None = None

    @model_validator(mode="after")
    def personal_owner(self) -> Self:
        if (self.scope == "personal") != (self.owner_id is not None):
            raise ValueError("personal prompts need an owner; defaults have none")
        if (
            re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository) is None
            or not self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in self.path.split("/"))
        ):
            raise ValueError("prompt source must identify a repository-relative path")
        return self


def personal_prompt_path(owner_id: str, set_id: str) -> str:
    """The server, not a request, chooses an owner's Git path."""
    if _OWNER.fullmatch(owner_id) is None or _SET_ID.fullmatch(set_id) is None:
        raise InvalidRequest(
            "invalid personal prompt owner or set ID",
            code="prompt.personal_identity_invalid",
        )
    return f"prompts/personal/{owner_id}/{set_id}.yaml"


def require_personal_prompt_path(path: str) -> None:
    """Protect personal-save writers with the same owner/set path builder."""
    parts = path.split("/")
    if (
        len(parts) != 4
        or parts[:2] != ["prompts", "personal"]
        or not parts[3].endswith(".yaml")
        or personal_prompt_path(parts[2], parts[3].removesuffix(".yaml")) != path
    ):
        raise InvalidRequest(
            "personal saves require an owner-scoped personal path",
            code="prompt.personal_path_invalid",
        )


def require_installed_prompt_source(
    source: PromptSource, configured: Sequence[SourceRequest]
) -> None:
    """Authorize a selected file before fetching its exact repository bytes."""
    if not any(item.repository == source.repository for item in configured):
        raise InvalidRequest(
            "Select an installed recipe repository",
            code="recipe.repository_unavailable",
        )
    if source.scope == "personal":
        require_personal_prompt_path(source.path)
    elif not any(
        (item.repository, item.path) == (source.repository, source.path)
        for item in configured
    ):
        raise InvalidRequest(
            "Select an installed recipe path", code="recipe.source_unconfigured"
        )


def configured_default_prompt_source(source: SourceRequest) -> SourceRequest:
    """Default and personal files occupy disjoint namespaces in every config owner."""
    if source.path.startswith("prompts/personal/"):
        raise PydanticCustomError(
            "project.config.default_prompt_path_invalid",
            "configured default prompt cannot use the personal namespace",
        )
    return source


class PersonalPromptChoice(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    owner_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,120}$")
    set_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")


def selected_prompt_source(
    default: SourceRequest,
    choice: PersonalPromptChoice | None = None,
) -> PromptSource:
    """Resolve a configured default or an exact personal revision in its repository."""
    if default.ref_type != "commit":
        raise InvalidRequest(
            "configure the prompt at an exact Git commit",
            code="prompt.exact_revision_required",
        )
    if choice is None:
        return PromptSource(
            repository=default.repository,
            commit_sha=default.ref_name,
            path=default.path,
            scope="default",
        )
    return PromptSource(
        repository=default.repository,
        commit_sha=choice.commit_sha,
        path=personal_prompt_path(choice.owner_id, choice.set_id),
        scope="personal",
        owner_id=choice.owner_id,
    )


class PromptMessage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: Literal["system", "developer", "user"]
    template: str = Field(min_length=1)


class PromptBlockReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    source: PromptSource
    block_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ResolvedPromptBlock(PromptBlockReference):
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def exact_content(self) -> Self:
        if utf8_sha256(self.text) != self.sha256:
            raise ValueError(
                "resolved prompt block differs from its pinned content hash"
            )
        if any(source.startswith("block.") for source, _ in placeholders(self.text)):
            raise ValueError("shared prompt blocks cannot include another block")
        return self


def placeholders(template: str) -> tuple[tuple[str, int | None], ...]:
    """Parse literal text and safe source markers; no Python format/eval syntax."""
    matches = list(_PART.finditer(template))
    remainder = _PART.sub("", template)
    if "{" in remainder or "}" in remainder:
        raise ValueError("unsupported template expression")
    return tuple(
        (
            match.group("source"),
            int(match.group("count")) if match.group("count") else None,
        )
        for match in matches
        if match.group("source") is not None
    )


def replace_markers(
    template: str,
    replace: Callable[[str, int | None, str], str],
) -> str:
    """Transform safe markers while leaving escaped literal braces untouched."""
    placeholders(template)

    def substitute(match: re.Match[str]) -> str:
        source = match.group("source")
        if source is None:
            return match.group(0)
        return replace(
            source,
            int(match.group("count")) if match.group("count") else None,
            match.group(0),
        )

    return _PART.sub(substitute, template)
