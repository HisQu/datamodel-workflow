"""Safe, versioned YAML prompt definitions and deterministic rendering."""

from __future__ import annotations

from ..core.result_kinds import (
    PREPARED_CQS,
    PREPARED_ANNOTATIONS,
    SavedArtifactKind,
    PREPARED_INPUT_KINDS,
)

import re
from importlib import resources
from collections.abc import Awaitable, Callable, Mapping
from typing import Literal, Protocol, Self, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..datamodel_snapshots.models import SourceRequest
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.core.text_references import DocumentRef
from .examples import EXAMPLE_TASKS, ExampleTask
from .limits import MAX_ACCEPTED_EXAMPLES
from .applicability import RecipeApplicability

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
        "workflow_context",
        "proposal_schema",
        "frozen_constraints",
    }
)
_OWNER = re.compile(r"[A-Za-z0-9_-]{1,120}\Z")
_SET_ID = re.compile(r"[a-z][a-z0-9_-]{0,79}\Z")
PREPARED_INPUTS = {
    PREPARED_CQS: (
        PREPARED_INPUT_KINDS[PREPARED_CQS],
        frozenset({"cq", "plan", "ai_review"}),
        "Selected CQ decision",
    ),
    PREPARED_ANNOTATIONS: (
        PREPARED_INPUT_KINDS[PREPARED_ANNOTATIONS],
        frozenset({"plan", "ai_review"}),
        "Selected accepted annotations",
    ),
}
MAX_PROMPT_BYTES = 128_000


def prepared_input_kind(parser: str, port: str, producer: str) -> str | None:
    """Recognize the two frozen inputs that may precede a recipe stage."""
    source = PREPARED_INPUTS.get(producer)
    return source[0] if source and source[0] == port and parser in source[1] else None


def prepared_input_options(parser: str, port: str) -> list[dict[str, str]]:
    return [
        {"id": name, "label": label}
        for name, (kind, consumers, label) in PREPARED_INPUTS.items()
        if kind == port and parser in consumers
    ]


def _typed_example_marker(source: str) -> bool:
    return source in {f"examples.{task}" for task in EXAMPLE_TASKS}


def _check_marker_count(source: str, count: int | None) -> None:
    if _typed_example_marker(source):
        if count is None or not 1 <= count <= MAX_ACCEPTED_EXAMPLES:
            raise ValueError("typed accepted examples need an explicit bounded count")
    elif count is not None and (
        source != "examples" or not 1 <= count <= MAX_ACCEPTED_EXAMPLES
    ):
        raise ValueError(
            f"only examples may take a count from 1 to {MAX_ACCEPTED_EXAMPLES}"
        )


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


class PromptStage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    parser: Literal[
        "annotation",
        "cq",
        "plan",
        "model",
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
        "ai_review",
        "extract",
    ]
    validator: Literal[
        "annotation",
        "cq",
        "plan",
        "model",
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
        "ai_review",
        "extract",
    ]
    depends_on: tuple[str, ...] = ()
    inputs: dict[str, str] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    tools: tuple[
        Literal[
            "term_lookup",
            "accepted_examples",
            "term_details",
            "term_neighbors",
            "term_search",
            "term_contracts",
            "similar_examples",
            "source_reference",
            "corpus_search",
        ],
        ...,
    ] = ()
    messages: tuple[PromptMessage, ...] = ()
    feedback: tuple[PromptMessage, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    finish: tuple[PromptMessage, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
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


class PromptDefinition(BaseModel):
    """Shared immutable field shapes for authored recipes and recorded execution facts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    applicability: RecipeApplicability | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    stages: tuple[PromptStage, ...] = Field(min_length=1)
    based_on: PromptBasedOn | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    blocks: dict[str, str] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    block_sources: dict[str, PromptBlockReference] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    resolved_block_sources: dict[str, ResolvedPromptBlock] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    materials: dict[str, DocumentRef] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    external_inputs: dict[str, SavedArtifactKind] = Field(
        default_factory=dict,
        exclude_if=lambda value: not value,
    )


class ResolvedPromptSet(PromptDefinition):
    """Frozen execution structure, independent of current recipe authoring rules."""

    schema_version: Literal[2]

    @model_validator(mode="after")
    def known_sources_and_dependencies(self) -> Self:
        positions = {stage.id: index for index, stage in enumerate(self.stages)}
        if len(positions) != len(self.stages):
            raise ValueError("resolved prompt stages must have distinct identities")
        for index, stage in enumerate(self.stages):
            if any(
                producer not in positions or positions[producer] >= index
                for producer in stage.depends_on
            ):
                raise ValueError("resolved dependencies must precede their consumer")
            if any(
                producer in positions and positions[producer] >= index
                for producer in stage.inputs.values()
            ):
                raise ValueError("resolved typed producers must precede their consumer")
        return self


class PromptSet(PromptDefinition):
    schema_version: Literal[2]

    @model_validator(mode="after")
    def known_sources_and_dependencies(self) -> Self:
        _validate_prompt_blocks(self)
        previous: set[str] = set()
        used_materials: set[str] = set()
        used_external: set[str] = set()
        expanded_bytes = 0
        for stage in self.stages:
            _validate_stage_structure(self, stage, previous)
            used_external.update(
                producer[9:]
                for producer in stage.inputs.values()
                if producer.startswith("external.")
            )
            pending_blocks = any(
                source.startswith("block.") and source[6:] in self.block_sources
                for message in (*stage.messages, *stage.feedback, *stage.finish)
                for source, _ in placeholders(message.template)
            )
            expanded = expanded_stage_messages(self, stage.id, allow_unresolved=True)
            expanded_bytes += _validate_followups(self, stage, pending_blocks)
            expanded_bytes += sum(
                len(message.template.encode("utf-8")) for message in expanded
            )
            if expanded_bytes > MAX_PROMPT_BYTES:
                raise ValueError("expanded prompt set exceeds 128 KiB")
            bound_markers = _validate_message_markers(
                self, stage, expanded, used_materials
            )
            if (
                stage.parser != "verify_abox"
                and not pending_blocks
                and bound_markers != set(stage.inputs)
            ):
                raise ValueError(f"stage {stage.id} has an unused typed input")
            previous.add(stage.id)
        if not self.block_sources and used_materials != set(self.materials):
            raise ValueError("prompt has an unused material reference")
        if used_external != set(self.external_inputs):
            raise ValueError("prompt has an unused external input alias")
        return self


def _validate_prompt_blocks(recipe: PromptSet) -> None:
    if len(recipe.block_sources) > 20 or any(
        _COMPONENT_ID.fullmatch(alias) is None for alias in recipe.block_sources
    ):
        raise ValueError("shared prompt blocks need at most 20 named exact references")
    if set(recipe.blocks) & set(recipe.block_sources) or set(
        recipe.block_sources
    ) & set(recipe.resolved_block_sources):
        raise ValueError("inline and referenced prompt block aliases must not conflict")
    if any(_COMPONENT_ID.fullmatch(alias) is None for alias in recipe.external_inputs):
        raise ValueError("external inputs need bounded named aliases")
    if any(
        _COMPONENT_ID.fullmatch(name) is None or not body.strip()
        for name, body in recipe.blocks.items()
    ):
        raise ValueError("prompt blocks need named nonempty text")
    if len(recipe.materials) > 20 or any(
        _COMPONENT_ID.fullmatch(alias) is None for alias in recipe.materials
    ):
        raise ValueError("prompt materials need at most 20 named exact references")
    for name, body in recipe.blocks.items():
        for source, count in placeholders(body):
            if source.startswith("block."):
                raise ValueError(f"prompt block {name} cannot include another block")
            if not (
                source in _SOURCES
                or source == "issues"
                or _typed_example_marker(source)
                or (source.startswith("input.") and source.count(".") == 1)
                or (
                    source.startswith("material.")
                    and source.partition(".")[2] in recipe.materials
                )
            ):
                raise ValueError(f"unknown source in prompt block {name}: {source}")
            _check_marker_count(source, count)


def _validate_stage_structure(
    recipe: PromptSet, stage: PromptStage, previous: set[str]
) -> None:
    if stage.parser == "verify_abox":
        if stage.messages or stage.tools or stage.feedback or stage.finish:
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
        raise ValueError(f"stage {stage.id} depends on a later or unknown stage")
    if stage.depends_on:
        raise ValueError("version 2 derives dependencies from typed inputs")
    if any(
        producer not in previous
        and prepared_input_kind(stage.parser, port, producer) is None
        and not (
            producer.startswith("external.") and producer[9:] in recipe.external_inputs
        )
        for port, producer in stage.inputs.items()
    ):
        raise ValueError(f"stage {stage.id} has a later or unknown input producer")


def _validate_followups(
    recipe: PromptSet, stage: PromptStage, pending_blocks: bool
) -> int:
    expanded_bytes = 0
    for kind in ("feedback", "finish"):
        followups = expanded_stage_messages(
            recipe, stage.id, kind=kind, allow_unresolved=True
        )
        expanded_bytes += sum(
            len(message.template.encode("utf-8")) for message in followups
        )
        for message in followups:
            markers = placeholders(message.template)
            if any(
                not (source.startswith("block.") and source[6:] in recipe.block_sources)
                and (source != "issues" or count is not None or kind != "feedback")
                for source, count in markers
            ):
                raise ValueError(
                    "followup messages allow only the feedback issues marker"
                )
        if (
            kind == "feedback"
            and followups
            and not pending_blocks
            and not any(
                ("issues", None) in placeholders(message.template)
                for message in followups
            )
        ):
            raise ValueError("feedback messages must include the issues marker")
    return expanded_bytes


def _validate_message_markers(
    recipe: PromptSet,
    stage: PromptStage,
    expanded: tuple[PromptMessage, ...],
    used_materials: set[str],
) -> set[str]:
    bound_markers: set[str] = set()
    for message in expanded:
        for source, count in placeholders(message.template):
            if source.startswith("block.") and source[6:] in recipe.block_sources:
                continue
            if source.startswith("stage."):
                raise ValueError("version 2 uses typed input markers")
            elif source.startswith("input."):
                if source.count(".") != 1:
                    raise ValueError(f"unknown prompt source: {source}")
                port = source.partition(".")[2]
                if port not in stage.inputs:
                    raise ValueError(f"unbound stage input: {port}")
                bound_markers.add(port)
            elif source.startswith("material."):
                alias = source.partition(".")[2]
                if alias not in recipe.materials:
                    raise ValueError(f"unknown prompt material: {source}")
                used_materials.add(alias)
            elif source not in _SOURCES and not _typed_example_marker(source):
                raise ValueError(f"unknown prompt source: {source}")
            _check_marker_count(source, count)
    return bound_markers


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


def expanded_stage_messages(
    prompt_set: PromptDefinition,
    stage_id: str,
    *,
    kind: Literal["messages", "feedback", "finish"] = "messages",
    allow_unresolved: bool = False,
) -> tuple[PromptMessage, ...]:
    """Insert named text once; the existing marker renderer handles its values."""
    stage = next((item for item in prompt_set.stages if item.id == stage_id), None)
    if stage is None:
        raise InvalidRequest(
            f"unknown prompt stage: {stage_id}", code="prompt.stage_unknown"
        )

    originals = getattr(stage, kind)
    expanded_bytes = sum(len(message.template.encode("utf-8")) for message in originals)
    block_sizes = {
        name: len(body.encode("utf-8")) for name, body in prompt_set.blocks.items()
    }

    def expand(source: str, count: int | None, original: str) -> str:
        nonlocal expanded_bytes
        if not source.startswith("block."):
            return original
        if count is not None:
            raise ValueError("prompt block references cannot take a count")
        name = source.partition(".")[2]
        if name in prompt_set.block_sources:
            if allow_unresolved:
                return original
            raise InvalidRequest(
                "Resolve the pinned shared prompt blocks before preparing this recipe.",
                code="prompt.blocks_resolution_required",
            )
        try:
            body = prompt_set.blocks[name]
        except KeyError as error:
            raise ValueError(f"unknown prompt block: {name}") from error
        expanded_bytes += block_sizes[name] - len(original.encode("utf-8"))
        if expanded_bytes > MAX_PROMPT_BYTES:
            raise ValueError("expanded prompt stage exceeds 128 KiB")
        return body

    messages = tuple(
        message.model_copy(
            update={"template": replace_markers(message.template, expand)}
        )
        for message in originals
    )
    if expanded_bytes > MAX_PROMPT_BYTES:
        raise ValueError("expanded prompt stage exceeds 128 KiB")
    return messages


def validate_followup_messages(
    prompt_set: PromptDefinition, *, feedback_limit: int
) -> None:
    """Reject an unupgraded selected recipe before any completion is requested."""
    for stage in prompt_set.stages:
        if stage.parser == "verify_abox":
            continue
        if feedback_limit > 0 and not stage.feedback:
            raise InvalidRequest(
                "This recipe needs validation feedback messages. Edit the recipe and save an upgraded revision before running.",
                code="recipe.feedback_messages_required",
            )
        if stage.tools and not stage.finish:
            raise InvalidRequest(
                "This recipe needs tool-finish messages. Edit the recipe and save an upgraded revision before running.",
                code="recipe.finish_messages_required",
            )


class PromptIssue(Protocol):
    @property
    def location(self) -> str: ...
    @property
    def code(self) -> str: ...
    @property
    def message(self) -> str: ...


def render_followup_messages(
    messages: tuple[PromptMessage, ...],
    issues: tuple[PromptIssue, ...] = (),
) -> tuple[tuple[Literal["system", "developer", "user"], str], ...]:
    """Format issue data once, then render the frozen recipe's correction text."""
    detail = "\n".join(
        f"{issue.location}: {issue.code}: {issue.message}" for issue in issues
    )

    def replace(match: re.Match[str]) -> str:
        source = match.group("source")
        if source is None:
            return "{" if match.group(0) == "{{" else "}"
        if source != "issues" or match.group("count"):
            raise IntegrityViolation("feedback message has an unsupported source")
        return detail

    return tuple(
        (message.role, _PART.sub(replace, message.template).strip())
        for message in messages
    )


def stage_placeholders(
    prompt_set: PromptDefinition, stage_id: str
) -> tuple[tuple[str, int | None], ...]:
    """Expose the effective markers to preparation without a second parser."""
    return tuple(
        marker
        for message in expanded_stage_messages(prompt_set, stage_id)
        for marker in placeholders(message.template)
    )


def example_markers(
    prompt_set: PromptDefinition,
) -> dict[ExampleTask, tuple[int | None, ...]]:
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


class PromptSyntaxError(ValueError):
    """Prompt bytes do not describe a bounded YAML mapping."""


def parse_prompt_set(content: str) -> PromptSet:
    if len(content.encode("utf-8")) > MAX_PROMPT_BYTES:
        raise PromptSyntaxError("prompt set exceeds 128 KiB")
    try:
        payload = yaml.safe_load(content)
    except yaml.YAMLError as error:
        raise PromptSyntaxError("invalid prompt YAML") from error
    if not isinstance(payload, dict):
        raise PromptSyntaxError("prompt set must be a YAML mapping")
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
    return (
        resources.files(__package__)
        .joinpath("prompt_sets/rg_modelling_v1.yaml")
        .read_text(encoding="utf-8")
    )


def bundled_cq_prompt() -> str:
    """Installed prompt text for a composable proposed-question stage."""
    return (
        resources.files(__package__)
        .joinpath("prompt_sets/cq_stage_v1.yaml")
        .read_text(encoding="utf-8")
    )


def bundled_artifact_stages_prompt() -> str:
    """Server-owned starter messages for independent and composed RDF stages."""
    return (
        resources.files(__package__)
        .joinpath("prompt_sets/artifact_stages_v1.yaml")
        .read_text(encoding="utf-8")
    )


def prepare_prompt(
    content: str,
    source: PromptSource,
    *,
    reader: Callable[[PromptSource], str] | None = None,
) -> PromptSet:
    """Validate one installed contract and its personal ownership path."""
    prompt_set = parse_prompt_set(content)
    if source.scope == "personal" and source.path != personal_prompt_path(
        source.owner_id or "", prompt_set.id
    ):
        raise InvalidRequest(
            "selected personal prompt path differs from its set ID",
            code="prompt.personal_path_mismatch",
        )
    return resolve_prompt_blocks(prompt_set, source, reader=reader)


def _resolved_prompt_block(
    reference: PromptBlockReference,
    *,
    reader: Callable[[PromptSource], str] | None,
    frozen: ResolvedPromptBlock | None,
) -> ResolvedPromptBlock:
    """Verify one donor's exact block bytes or its previously frozen origin and text."""
    if frozen is not None:
        with stored_data_errors():
            block = ResolvedPromptBlock.model_validate(frozen.model_dump())
        if (
            PromptBlockReference.model_validate(block.model_dump(exclude={"text"}))
            != reference
        ):
            raise IntegrityViolation(
                "frozen shared block origin differs from the original reference"
            )
        text: str | None = block.text
    else:
        assert reader is not None
        pinned = reference.source
        content = reader(pinned)
        try:
            donor = parse_prompt_set(content)
        except (PromptSyntaxError, ValidationError) as error:
            raise InvalidRequest(
                "The pinned shared prompt block could not be validated. Choose an exact valid block revision.",
                code="prompt.block_revision_invalid",
            ) from error
        if pinned.scope == "personal" and pinned.path != personal_prompt_path(
            pinned.owner_id or "", donor.id
        ):
            raise InvalidRequest(
                "The shared prompt block path does not match its personal owner and recipe.",
                code="prompt.block_personal_path_mismatch",
            )
        text = donor.blocks.get(reference.block_id)
    if text is None:
        raise InvalidRequest(
            "The pinned recipe does not provide that inline shared prompt block.",
            code="prompt.block_missing",
        )
    if utf8_sha256(text) != reference.sha256:
        if frozen is not None:
            raise IntegrityViolation(
                "frozen shared block text differs from its recorded hash"
            )
        raise InvalidRequest(
            "The shared prompt block differs from its selected content hash.",
            code="prompt.block_hash_mismatch",
        )
    return ResolvedPromptBlock(**reference.model_dump(), text=text)


def resolve_prompt_blocks(
    prompt_set: PromptSet,
    source: PromptSource,
    *,
    reader: Callable[[PromptSource], str] | None = None,
    frozen: Mapping[str, ResolvedPromptBlock] | None = None,
) -> PromptSet:
    """Resolve exact shared text in the selected project prompt repository once."""
    if prompt_set.resolved_block_sources:
        raise InvalidRequest(
            "Recipes must declare pinned shared block references; resolved block data is owned by preparation.",
            code="prompt.resolved_blocks_forbidden",
        )
    if frozen is not None and set(frozen) != set(prompt_set.block_sources):
        raise IntegrityViolation(
            "frozen shared block aliases differ from the original recipe"
        )
    if not prompt_set.block_sources:
        return prompt_set
    if reader is None and frozen is None:
        raise InvalidRequest(
            "Shared prompt block references require an explicit pinned prompt reader.",
            code="prompt.block_reader_required",
        )
    blocks = dict(prompt_set.blocks)
    resolved = dict(prompt_set.resolved_block_sources)
    for alias, reference in prompt_set.block_sources.items():
        pinned = reference.source
        if pinned.repository != source.repository:
            raise InvalidRequest(
                "Shared prompt blocks must use this project's configured prompt repository.",
                code="prompt.block_repository_mismatch",
            )
        if pinned.scope == "default" and pinned.path.startswith("prompts/personal/"):
            raise InvalidRequest(
                "Personal prompt blocks require their original personal owner reference.",
                code="prompt.block_personal_owner_required",
            )
        block = _resolved_prompt_block(
            reference,
            reader=reader,
            frozen=frozen[alias] if frozen is not None else None,
        )
        resolved[alias] = block
        blocks[alias] = block.text
    return PromptSet.model_validate(
        {
            **prompt_set.model_dump(),
            "blocks": blocks,
            "block_sources": {},
            "resolved_block_sources": resolved,
        }
    )


def empty_example_text(source: str) -> str:
    """The renderer's data-only absence value, frozen with other static inserts."""
    return (
        "(No annotation examples provided)"
        if source == "examples"
        else f"(No accepted {source[9:]} examples provided)"
    )


def render_messages(
    prompt_set: PromptDefinition,
    stage_id: str,
    values: Mapping[str, str],
    *,
    examples: tuple[str, ...] = (),
    example_groups: Mapping[ExampleTask, tuple[str, ...]] | None = None,
    example_fallbacks: Mapping[str, str] | None = None,
) -> tuple[tuple[Literal["system", "developer", "user"], str], ...]:
    def absent_examples(source: str) -> str:
        return (
            empty_example_text(source)
            if example_fallbacks is None
            else example_fallbacks[source]
        )

    def replace(match: re.Match[str]) -> str:
        source = match.group("source")
        if source is None:
            return "{" if match.group(0) == "{{" else "}"
        if source == "examples":
            count = int(match.group("count")) if match.group("count") else len(examples)
            selected = examples[:count]
            return "\n\n".join(selected) if selected else absent_examples("examples")
        if _typed_example_marker(source):
            count = int(match.group("count"))
            task = source.partition(".")[2]
            selected = (example_groups or {}).get(cast(ExampleTask, task), ())[:count]
            return "\n\n".join(selected) if selected else absent_examples(source)
        try:
            return values[source]
        except KeyError as exc:
            raise IntegrityViolation(f"missing prompt source: {source}") from exc

    return tuple(
        (message.role, _PART.sub(replace, message.template).strip())
        for message in expanded_stage_messages(prompt_set, stage_id)
    )


async def save_personal_prompt(
    *,
    actor_id: str,
    source: PromptSource,
    content: str,
    reader: Callable[[PromptSource], str] | None = None,
    writer: Callable[[PromptSource, str], Awaitable[None]],
) -> PromptSet:
    """Enforce edit ownership before the injected Git/cache writer is invoked."""
    if source.scope != "personal" or source.owner_id != actor_id:
        raise PermissionError("only the personal prompt owner may edit this file")
    prompt_set = parse_prompt_set(content)
    if source.path != personal_prompt_path(actor_id, prompt_set.id):
        raise InvalidRequest(
            "personal prompt path must match its owner and set ID",
            code="prompt.personal_path_mismatch",
        )
    resolve_prompt_blocks(prompt_set, source, reader=reader)
    await writer(source, content)
    return prompt_set
