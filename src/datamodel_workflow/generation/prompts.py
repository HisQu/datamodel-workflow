"""Safe, versioned YAML prompt definitions and deterministic rendering."""

from __future__ import annotations

import re
from importlib import resources
from collections.abc import Callable, Mapping
from typing import Literal, Self, cast, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..datamodel_snapshots.models import SourceRequest
from ..text_references import DocumentRef
from .examples import EXAMPLE_TASKS, ExampleTask, MAX_ACCEPTED_EXAMPLES

_PART = re.compile(r"\{\{|\}\}|\{(?P<source>[a-z][a-z0-9_.]*)(?::(?P<count>\d+))?\}")
_COMPONENT_ID = re.compile(r"[a-z][a-z0-9_]{0,39}\Z")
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
PREPARED_CQS = "prepared.cqs"
PREPARED_ANNOTATIONS = "prepared.annotations"
SavedArtifactKind = Literal[
    "cqs", "plan", "tbox", "abox", "shacl", "model", "verification", "assessment",
]
SAVED_ARTIFACT_KINDS = frozenset(get_args(SavedArtifactKind))
PREPARED_INPUTS = {
    PREPARED_CQS: ("cqs", frozenset({"cq", "plan", "ai_review"}), "Selected CQ decision"),
    PREPARED_ANNOTATIONS: (
        "annotations", frozenset({"plan", "ai_review"}), "Selected accepted annotations",
    ),
}
MAX_PROMPT_BYTES = 128_000


def prepared_input_kind(parser: str, port: str, producer: str) -> str | None:
    """Recognize the two frozen inputs that may precede a recipe stage."""
    source = PREPARED_INPUTS.get(producer)
    return source[0] if source and source[0] == port and parser in source[1] else None


def prepared_input_options(parser: str, port: str) -> list[dict[str, str]]:
    return [{"id": name, "label": label}
            for name, (kind, consumers, label) in PREPARED_INPUTS.items()
            if kind == port and parser in consumers]


def _typed_example_marker(source: str) -> bool:
    return source in {f"examples.{task}" for task in EXAMPLE_TASKS}


def _check_marker_count(source: str, count: int | None, version: int) -> None:
    if _typed_example_marker(source):
        if version != 2 or count is None or not 1 <= count <= MAX_ACCEPTED_EXAMPLES:
            raise ValueError("typed accepted examples need version 2 and an explicit count")
    elif count is not None and (source != "examples" or not 1 <= count <= MAX_ACCEPTED_EXAMPLES):
        raise ValueError("only examples may take a count from 1 to 20")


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


class PromptMessage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: Literal["system", "developer", "user"]
    template: str = Field(min_length=1)


class PromptStage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    parser: Literal["annotation", "cq", "plan", "model", "tbox", "abox", "shacl", "verify_abox", "ai_review", "extract"]
    validator: Literal["annotation", "cq", "plan", "model", "tbox", "abox", "shacl", "verify_abox", "ai_review", "extract"]
    depends_on: tuple[str, ...] = ()
    inputs: dict[str, str] = Field(default_factory=dict, exclude_if=lambda value: not value)
    tools: tuple[Literal[
        "term_lookup", "accepted_examples", "term_details", "term_neighbors",
        "term_search", "term_contracts", "similar_examples", "source_reference",
        "corpus_search",
    ], ...] = ()
    messages: tuple[PromptMessage, ...] = ()
    review_after: bool = Field(default=False, exclude_if=lambda value: value is False)


class PromptBasedOnComponent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: Literal["annotation", "modelling"]
    source: PromptSource
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PromptBasedOn(BaseModel):
    """Starting prompt references, independent of later recipe edits or execution."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    display_name: str = Field(min_length=1, max_length=120)
    components: tuple[PromptBasedOnComponent, ...] = Field(min_length=1)


class PromptSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1, 2]
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    stages: tuple[PromptStage, ...] = Field(min_length=1)
    based_on: PromptBasedOn | None = Field(default=None, exclude_if=lambda value: value is None)
    blocks: dict[str, str] = Field(default_factory=dict, exclude_if=lambda value: not value)
    materials: dict[str, DocumentRef] = Field(default_factory=dict, exclude_if=lambda value: not value)
    external_inputs: dict[str, SavedArtifactKind] = Field(
        default_factory=dict, exclude_if=lambda value: not value,
    )

    @model_validator(mode="after")
    def known_sources_and_dependencies(self) -> Self:
        if self.schema_version != 2 and (self.blocks or self.materials or self.external_inputs):
            raise ValueError("prompt blocks and materials require schema version 2")
        if any(_COMPONENT_ID.fullmatch(alias) is None for alias in self.external_inputs):
            raise ValueError("external inputs need bounded named aliases")
        if any(_COMPONENT_ID.fullmatch(name) is None or not body.strip()
               for name, body in self.blocks.items()):
            raise ValueError("prompt blocks need named nonempty text")
        if len(self.materials) > 20 or any(
            _COMPONENT_ID.fullmatch(alias) is None for alias in self.materials
        ):
            raise ValueError("prompt materials need at most 20 named exact references")
        for name, body in self.blocks.items():
            for source, count in placeholders(body):
                if source.startswith("block."):
                    raise ValueError(f"prompt block {name} cannot include another block")
                if not (
                    source in _SOURCES
                    or _typed_example_marker(source)
                    or (source.startswith("input.") and source.count(".") == 1)
                    or (source.startswith("material.") and source.partition(".")[2] in self.materials)
                ):
                    raise ValueError(f"unknown source in prompt block {name}: {source}")
                _check_marker_count(source, count, self.schema_version)
        previous: set[str] = set()
        used_materials: set[str] = set()
        used_external: set[str] = set()
        expanded_bytes = 0
        for stage in self.stages:
            if stage.review_after and self.schema_version != 2:
                raise ValueError("stage review gates require prompt schema version 2")
            if stage.parser == "verify_abox":
                if self.schema_version != 2 or stage.messages or stage.tools:
                    raise ValueError("deterministic ABox verification has no messages or tools")
            elif not stage.messages:
                raise ValueError(f"stage {stage.id} needs prompt messages")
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
            if self.schema_version == 1 and stage.inputs:
                raise ValueError("typed stage inputs require prompt schema version 2")
            if self.schema_version == 2 and stage.depends_on:
                raise ValueError("version 2 derives dependencies from typed inputs")
            if self.schema_version == 2 and any(
                producer not in previous
                and prepared_input_kind(stage.parser, port, producer) is None
                and not (producer.startswith("external.")
                         and producer[9:] in self.external_inputs)
                for port, producer in stage.inputs.items()
            ):
                raise ValueError(f"stage {stage.id} has a later or unknown input producer")
            used_external.update(producer[9:] for producer in stage.inputs.values()
                                 if producer.startswith("external."))
            bound_markers: set[str] = set()
            expanded = expanded_stage_messages(self, stage.id)
            expanded_bytes += sum(len(message.template.encode("utf-8")) for message in expanded)
            if expanded_bytes > MAX_PROMPT_BYTES:
                raise ValueError("expanded prompt set exceeds 128 KiB")
            for message in expanded:
                for source, count in placeholders(message.template):
                    if source.startswith("stage."):
                        if self.schema_version == 2:
                            raise ValueError("version 2 uses typed input markers")
                        parts = source.split(".")
                        if (
                            len(parts) != 3
                            or parts[2] != "output"
                            or parts[1] not in previous
                            or parts[1] not in stage.depends_on
                        ):
                            raise ValueError(f"later or unknown stage output: {source}")
                    elif source.startswith("input."):
                        if self.schema_version != 2 or source.count(".") != 1:
                            raise ValueError(f"unknown prompt source: {source}")
                        port = source.partition(".")[2]
                        if port not in stage.inputs:
                            raise ValueError(f"unbound stage input: {port}")
                        bound_markers.add(port)
                    elif source.startswith("material."):
                        alias = source.partition(".")[2]
                        if self.schema_version != 2 or alias not in self.materials:
                            raise ValueError(f"unknown prompt material: {source}")
                        used_materials.add(alias)
                    elif source not in _SOURCES and not _typed_example_marker(source):
                        raise ValueError(f"unknown prompt source: {source}")
                    _check_marker_count(source, count, self.schema_version)
            if (self.schema_version == 2 and stage.parser != "verify_abox"
                    and bound_markers != set(stage.inputs)):
                raise ValueError(f"stage {stage.id} has an unused typed input")
            previous.add(stage.id)
        if used_materials != set(self.materials):
            raise ValueError("prompt has an unused material reference")
        if used_external != set(self.external_inputs):
            raise ValueError("prompt has an unused external input alias")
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
        for match in matches if match.group("source") is not None
    )


def replace_markers(
    template: str, replace: Callable[[str, int | None, str], str],
) -> str:
    """Transform safe markers while leaving escaped literal braces untouched."""
    placeholders(template)

    def substitute(match: re.Match[str]) -> str:
        source = match.group("source")
        if source is None:
            return match.group(0)
        return replace(source, int(match.group("count")) if match.group("count") else None,
                       match.group(0))

    return _PART.sub(substitute, template)


def expanded_stage_messages(prompt_set: PromptSet, stage_id: str) -> tuple[PromptMessage, ...]:
    """Insert named text once; the existing marker renderer handles its values."""
    stage = next((item for item in prompt_set.stages if item.id == stage_id), None)
    if stage is None:
        raise ValueError(f"unknown prompt stage: {stage_id}")

    expanded_bytes = sum(len(message.template.encode("utf-8")) for message in stage.messages)
    block_sizes = {name: len(body.encode("utf-8")) for name, body in prompt_set.blocks.items()}

    def expand(source: str, count: int | None, original: str) -> str:
        nonlocal expanded_bytes
        if not source.startswith("block."):
            return original
        if count is not None:
            raise ValueError("prompt block references cannot take a count")
        name = source.partition(".")[2]
        try:
            body = prompt_set.blocks[name]
        except KeyError as error:
            raise ValueError(f"unknown prompt block: {name}") from error
        expanded_bytes += block_sizes[name] - len(original.encode("utf-8"))
        if expanded_bytes > MAX_PROMPT_BYTES:
            raise ValueError("expanded prompt stage exceeds 128 KiB")
        return body

    messages = tuple(message.model_copy(update={"template": replace_markers(message.template, expand)})
                     for message in stage.messages)
    if expanded_bytes > MAX_PROMPT_BYTES:
        raise ValueError("expanded prompt stage exceeds 128 KiB")
    return messages


def stage_placeholders(prompt_set: PromptSet, stage_id: str) -> tuple[tuple[str, int | None], ...]:
    """Expose the effective markers to preparation without a second parser."""
    return tuple(marker for message in expanded_stage_messages(prompt_set, stage_id)
                 for marker in placeholders(message.template))


def example_markers(prompt_set: PromptSet) -> dict[ExampleTask, tuple[int | None, ...]]:
    """One recipe-wide task/count interpretation shared by preparation and runtime."""
    found: dict[ExampleTask, list[int | None]] = {}
    for stage in prompt_set.stages:
        for source, count in stage_placeholders(prompt_set, stage.id):
            if source == "examples":
                found.setdefault("annotation", []).append(count)
            elif _typed_example_marker(source):
                task = cast(ExampleTask, source.partition(".")[2])
                found.setdefault(task, []).append(count)
    return {task: tuple(counts) for task, counts in found.items()}


def parse_prompt_set(content: str) -> PromptSet:
    if len(content.encode("utf-8")) > MAX_PROMPT_BYTES:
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


def bundled_cq_prompt() -> str:
    """Installed prompt text for a composable proposed-question stage."""
    return resources.files(__package__).joinpath(
        "prompt_sets/cq_stage_v1.yaml"
    ).read_text(encoding="utf-8")


def bundled_artifact_stages_prompt() -> str:
    """Server-owned starter messages for independent and composed RDF stages."""
    return resources.files(__package__).joinpath(
        "prompt_sets/artifact_stages_v1.yaml"
    ).read_text(encoding="utf-8")


def prepare_prompt(content: str, source: PromptSource) -> PromptSet:
    """Validate one installed contract and its personal ownership path."""
    prompt_set = parse_prompt_set(content)
    if source.scope == "personal" and source.path != personal_prompt_path(
        source.owner_id or "", prompt_set.id
    ):
        raise ValueError("selected personal prompt path differs from its set ID")
    return prompt_set


def render_messages(
    prompt_set: PromptSet,
    stage_id: str,
    values: Mapping[str, str],
    *,
    examples: tuple[str, ...] = (),
    example_groups: Mapping[ExampleTask, tuple[str, ...]] | None = None,
) -> tuple[tuple[Literal["system", "developer", "user"], str], ...]:
    def replace(match: re.Match[str]) -> str:
        source = match.group("source")
        if source is None:
            return "{" if match.group(0) == "{{" else "}"
        if source == "examples":
            count = int(match.group("count")) if match.group("count") else len(examples)
            selected = examples[:count]
            return (
                "\n\n".join(selected)
                if selected
                else "(No annotation examples provided)"
            )
        if _typed_example_marker(source):
            count = int(match.group("count"))
            task = source.partition(".")[2]
            selected = (example_groups or {}).get(cast(ExampleTask, task), ())[:count]
            return "\n\n".join(selected) if selected else f"(No accepted {task} examples provided)"
        try:
            return values[source]
        except KeyError as exc:
            raise ValueError(f"missing prompt source: {source}") from exc

    return tuple(
        (message.role, _PART.sub(replace, message.template).strip())
        for message in expanded_stage_messages(prompt_set, stage_id)
    )
