"""Safe, versioned YAML prompt definitions and deterministic rendering."""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib import resources
from collections.abc import Awaitable, Callable, Mapping
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..datamodel_snapshots.models import SourceRequest

_TOKEN = re.compile(r"\{(?P<source>[a-z][a-z0-9_.]*)(?::(?P<count>\d+))?\}")
_SOURCES = frozenset(
    {
        "intent",
        "allowed_labels",
        "category_names",
        "guidelines",
        "examples",
        "document.header",
        "document.subentries",
        "datamodel.relevant",
        "sources",
        "interpretation_policy",
        "proposal_schema",
        "frozen_constraints",
    }
)
_OWNER = re.compile(r"[A-Za-z0-9_-]{1,120}\Z")
_SET_ID = re.compile(r"[a-z][a-z0-9_-]{0,79}\Z")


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
        raise ValueError("invalid personal prompt owner or set ID")
    return f"prompts/personal/{owner_id}/{set_id}.yaml"


@dataclass(frozen=True)
class BranchPrompt:
    commit_sha: str
    content: str | None
    blob_sha: str | None


@dataclass(frozen=True)
class PromptWriteReceipt:
    commit_sha: str
    blob_sha: str


class PersonalPromptChoice(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    owner_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,120}$")
    set_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")


def selected_prompt_source(
    default: SourceRequest, choice: PersonalPromptChoice | None = None,
) -> PromptSource:
    """Resolve a configured default or an exact personal revision in its repository."""
    if default.ref_type != "commit":
        raise ValueError("configure the prompt at an exact Git commit")
    if choice is None:
        return PromptSource(
            repository=default.repository, commit_sha=default.ref_name,
            path=default.path, scope="default",
        )
    return PromptSource(
        repository=default.repository, commit_sha=choice.commit_sha,
        path=personal_prompt_path(choice.owner_id, choice.set_id),
        scope="personal", owner_id=choice.owner_id,
    )


def read_personal_branch(repository: str, branch: str, path: str) -> BranchPrompt:
    """Read a verified branch head and its exact file, or the absent file at that head."""
    import requests

    from ..runtime.snapshots import get_snapshot_source

    source = get_snapshot_source()
    resolved = source.resolve_ref(repository, "branch", branch)
    try:
        pinned = source.read_pinned_file(repository, resolved.commit_sha, path)
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != 404:
            raise
        return BranchPrompt(resolved.commit_sha, None, None)
    return BranchPrompt(
        resolved.commit_sha, pinned.content.decode("utf-8"), pinned.expected_blob_sha
    )


def write_personal_branch(
    repository: str, branch: str, path: str, content: str, expected_blob_sha: str | None
) -> PromptWriteReceipt:
    """Use the existing GitHub App writer with explicit branch and blob CAS."""
    from ..datamodel_snapshots.models import git_blob_sha
    from ..github_io import REPO_OWNER, _put_github_file

    owner, separator, repo_name = repository.partition("/")
    if separator != "/" or owner != REPO_OWNER or not repo_name:
        raise ValueError(
            "personal prompt repository must use the configured GitHub App owner"
        )
    result = _put_github_file(
        repo_name,
        path,
        content,
        "Update personal workflow prompt",
        branch=branch,
        sha=expected_blob_sha,
    )
    commit = result.get("commit") if isinstance(result, dict) else None
    file = result.get("content") if isinstance(result, dict) else None
    commit_sha = commit.get("sha") if isinstance(commit, dict) else None
    blob_sha = file.get("sha") if isinstance(file, dict) else None
    if (
        not isinstance(commit_sha, str)
        or re.fullmatch(r"[0-9a-f]{40}", commit_sha) is None
        or blob_sha != git_blob_sha(content.encode("utf-8"))
    ):
        raise RuntimeError(
            "GitHub write response lacks the exact commit and content identity"
        )
    return PromptWriteReceipt(commit_sha=commit_sha, blob_sha=blob_sha)


class PromptMessage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: Literal["system", "developer", "user"]
    template: str = Field(min_length=1)


class PromptStage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    parser: Literal["annotation", "plan", "model", "extract"]
    validator: Literal["annotation", "plan", "model", "extract"]
    depends_on: tuple[str, ...] = ()
    tools: tuple[Literal[
        "term_lookup", "accepted_examples", "term_details", "term_neighbors",
        "term_search", "term_contracts", "similar_examples", "source_reference",
    ], ...] = ()
    messages: tuple[PromptMessage, ...] = Field(min_length=1)


class PromptSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1]
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    stages: tuple[PromptStage, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def known_sources_and_dependencies(self) -> Self:
        previous: set[str] = set()
        for stage in self.stages:
            if stage.parser != stage.validator:
                raise ValueError("stage parser and validator must have the same contract")
            if len(set(stage.tools)) != len(stage.tools):
                raise ValueError("stage tools must be unique")
            if stage.id in previous:
                raise ValueError(f"duplicate stage {stage.id}")
            if any(dependency not in previous for dependency in stage.depends_on):
                raise ValueError(
                    f"stage {stage.id} depends on a later or unknown stage"
                )
            for message in stage.messages:
                for source, count in placeholders(message.template):
                    if source.startswith("stage."):
                        parts = source.split(".")
                        if (
                            len(parts) != 3
                            or parts[2] != "output"
                            or parts[1] not in previous
                            or parts[1] not in stage.depends_on
                        ):
                            raise ValueError(f"later or unknown stage output: {source}")
                    elif source not in _SOURCES:
                        raise ValueError(f"unknown prompt source: {source}")
                    if count is not None and (
                        source != "examples" or not 1 <= count <= 20
                    ):
                        raise ValueError("only examples may take a count from 1 to 20")
            previous.add(stage.id)
        return self


def placeholders(template: str) -> tuple[tuple[str, int | None], ...]:
    """Parse literal text and safe source markers; no Python format/eval syntax."""
    matches = list(_TOKEN.finditer(template))
    remainder = _TOKEN.sub("", template)
    if "{" in remainder or "}" in remainder:
        raise ValueError("unsupported template expression")
    return tuple(
        (
            match.group("source"),
            int(match.group("count")) if match.group("count") else None,
        )
        for match in matches
    )


def parse_prompt_set(content: str) -> PromptSet:
    if len(content.encode("utf-8")) > 128_000:
        raise ValueError("prompt set exceeds 128 KiB")
    try:
        payload = yaml.safe_load(content)
    except yaml.YAMLError as error:
        raise ValueError("invalid prompt YAML") from error
    if not isinstance(payload, dict):
        raise ValueError("prompt set must be a YAML mapping")
    return PromptSet.model_validate(payload)


def bundled_annotation_prompt() -> str:
    """First pinned-NER prompt port, before a Git prompt revision is selected."""
    return (
        resources.files(__package__)
        .joinpath("prompt_sets/rg_annotation_v1.yaml")
        .read_text(encoding="utf-8")
    )


def bundled_modelling_prompt() -> str:
    """Versioned Mode A JSON revision of the pinned OPA modelling policy."""
    return resources.files(__package__).joinpath(
        "prompt_sets/rg_modelling_v1.yaml"
    ).read_text(encoding="utf-8")


def prepare_prompt(content: str, source: PromptSource) -> PromptSet:
    """Validate one installed contract and its personal ownership path."""
    prompt_set = parse_prompt_set(content)
    if source.scope == "personal" and source.path != personal_prompt_path(
        source.owner_id or "", prompt_set.id
    ):
        raise ValueError("selected personal prompt path differs from its set ID")
    return prompt_set


def read_pinned_prompt(source: PromptSource) -> str:
    """Read verified bytes through the shared snapshot/Git cache at an exact commit."""
    from ..runtime.snapshots import get_snapshot_source

    pinned = get_snapshot_source().read_pinned_file(
        source.repository,
        source.commit_sha,
        source.path,
    )
    return pinned.content.decode("utf-8")


def render_messages(
    prompt_set: PromptSet,
    stage_id: str,
    values: Mapping[str, str],
    *,
    examples: tuple[str, ...] = (),
) -> tuple[tuple[Literal["system", "developer", "user"], str], ...]:
    stage = next((item for item in prompt_set.stages if item.id == stage_id), None)
    if stage is None:
        raise ValueError(f"unknown prompt stage: {stage_id}")

    def replace(match: re.Match[str]) -> str:
        source = match.group("source")
        if source == "examples":
            count = int(match.group("count")) if match.group("count") else len(examples)
            selected = examples[:count]
            return (
                "\n\n".join(selected)
                if selected
                else "(No annotation examples provided)"
            )
        try:
            return values[source]
        except KeyError as exc:
            raise ValueError(f"missing prompt source: {source}") from exc

    return tuple(
        (message.role, _TOKEN.sub(replace, message.template).strip())
        for message in stage.messages
    )


async def save_personal_prompt(
    *,
    actor_id: str,
    source: PromptSource,
    content: str,
    writer: Callable[[PromptSource, str], Awaitable[None]],
) -> PromptSet:
    """Enforce edit ownership before the injected Git/cache writer is invoked."""
    if source.scope != "personal" or source.owner_id != actor_id:
        raise PermissionError("only the personal prompt owner may edit this file")
    prompt_set = parse_prompt_set(content)
    if source.path != personal_prompt_path(actor_id, prompt_set.id):
        raise ValueError("personal prompt path must match its owner and set ID")
    await writer(source, content)
    return prompt_set
