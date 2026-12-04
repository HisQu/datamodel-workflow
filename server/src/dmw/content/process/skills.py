"""Skills: versioned instruction files in the Agent Skills format (processes.md P-8,
ADR-0016).

    <!-- dmw-skill/1 -->
    <!-- item_id: 0192f0e1-… -->
    <!-- name: ontology-lookup -->
    <!-- description: Find the ontology terms a text needs by looking them up step by step. -->
    <!-- file: references/conventions.md = artifact 0192f0e2-… -->

    # Ontology lookup
    …

Header lines: the format, the item ID, `name` (Agent Skills rules), `description` (one
sentence), then zero or more `file:` lines. A file line maps a relative path under
`scripts/`, `references/` or `assets/` to `tool <VersionRef>` (pinned: tools are
definitions) or `artifact <item id>` / `artifact <item id>@<blob id>` (floating or pinned:
artifacts are data). Then one empty line and the body, stored byte for byte.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Annotated, Final, Literal, Self

from pydantic import Field, StringConstraints, ValidationError, field_validator, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    ItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
    VersionRefText,
)
from dmw.content.process.lifecycle import (
    LIFECYCLE_HEADER_KEYS,
    OptionalLifecycle,
    lifecycle_from_header,
)
from dmw.content.process.vocabulary_types import KIND_OF_FIELD, KindOf
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

SKILL_FORMAT: Final = "dmw-skill/1"
SKILL_FILE_START: Final = f"<!-- {SKILL_FORMAT} -->\n".encode()
MAXIMUM_SKILL_FILES: Final = 50
AGENT_SKILLS_DESCRIPTION_LIMIT: Final = 1024
"""The Agent Skills specification's limit; `content.maximum_skill_description_characters`
is the configured, lower one."""
_COMMENT_END: Final = "-->"
_HEADER_LINE: Final = re.compile(r"<!-- (?P<key>[a-z_]+): (?P<value>.*) -->")
ROLE_REFERENCE_PREFIX: Final = "role:"
"""A bundled artifact named by role in a file line: `references/x.md = artifact role:<name>`."""
_FILE_LINE_VALUE: Final = re.compile(r"(?P<path>\S+) = (?P<kind>tool|artifact) (?P<reference>\S+)")

SkillName = Annotated[
    str, StringConstraints(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
]
"""Agent Skills: lowercase letters, digits and single hyphens, no hyphen at either end."""

SkillDescription = Annotated[
    str,
    StringConstraints(
        min_length=1, max_length=AGENT_SKILLS_DESCRIPTION_LIMIT, pattern=r"^[^\n\r]*$"
    ),
]

SkillFilePath = Annotated[
    str,
    StringConstraints(
        pattern=r"^(scripts|references|assets)(/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}){1,4}$"
    ),
]
"""A relative path under `scripts/`, `references/` or `assets/`; no `..`, no empty part."""


class BundledTool(DefinitionModel):
    path: SkillFilePath
    tool: VersionRefText
    """Pinned: tools are definitions (W-5). Run only through DMW's `run_tool`."""


class BundledArtifact(DefinitionModel):
    path: SkillFilePath
    artifact: ItemSelector
    """Floating or pinned: artifacts are data, resolved against the Thread's bindings."""


type BundledFile = BundledTool | BundledArtifact
"""Told apart by `tool` or `artifact`."""


class SkillContent(DefinitionModel):
    kind: Literal["skill"]
    name: SkillName
    description: SkillDescription
    """One sentence, as an MCP tool's description."""
    files: tuple[BundledFile, ...] = Field(max_length=MAXIMUM_SKILL_FILES)
    body: str
    """The Markdown instructions, stored byte for byte."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (processes.md P-19); `None` for none."""

    @field_validator("description", mode="after")
    @classmethod
    def _description_fits_in_a_comment(cls, description: str) -> str:
        if _COMMENT_END in description:
            message = f"a skill's description may not contain '{_COMMENT_END}'"
            raise ValueError(message)
        return description

    @model_validator(mode="after")
    def _paths_are_unique(self) -> Self:
        paths = [bundled.path for bundled in self.files]
        if len(set(paths)) != len(paths):
            message = "a bundled file path is used twice"
            raise ValueError(message)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.SKILL

    @property
    def title(self) -> str:
        """The skill as people read its name: its instructions' first level-one heading
        (`# Ontology lookup`), else its `name`, which is a key an agent calls it by."""
        for line in self.body.splitlines():
            if line.startswith("# ") and line[2:].strip():
                return line[2:].strip()
        return self.name


@dataclass(frozen=True, slots=True)
class StoredSkill:
    item_id: ItemId
    content: SkillContent


def is_skill_file(content: bytes) -> bool:
    return content.startswith(SKILL_FILE_START)


def serialise_skill(item_id: ItemId, skill: SkillContent) -> bytes:
    lines = [
        f"<!-- {SKILL_FORMAT} -->",
        f"<!-- item_id: {item_id} -->",
        f"<!-- name: {skill.name} -->",
        f"<!-- description: {skill.description} -->",
        *(f"<!-- file: {_file_line_value(bundled)} -->" for bundled in skill.files),
        *(
            f"<!-- {key}: {value} -->"
            for key, value in (skill.lifecycle.header_lines() if skill.lifecycle else ())
        ),
        *(() if skill.kind_of is None else (f"<!-- {KIND_OF_FIELD}: {skill.kind_of} -->",)),
    ]
    return ("\n".join(lines) + "\n\n").encode() + skill.body.encode()


def parse_skill(content: bytes) -> StoredSkill:
    """A stored skill file; `STORED_CONTENT_INVALID` with every problem if it is not one."""
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise _stored_invalid(["The file is not UTF-8."], cause=error) from error
    header_text, separator, body = text.partition("\n\n")
    lines = header_text.split("\n")
    if not separator or lines[0] != f"<!-- {SKILL_FORMAT} -->":
        raise _stored_invalid(["The file has no dmw-skill/1 header and empty line."])
    fields: dict[str, str] = {}
    files: list[dict[str, object]] = []
    problems: list[str] = []
    for number, line in enumerate(lines[1:], start=2):
        match = _HEADER_LINE.fullmatch(line)
        if match is None:
            problems.append(f"Header line {number} is not '<!-- key: value -->'.")
            continue
        key, value = match.group("key"), match.group("value")
        if key == "file":
            bundled = _parse_file_line(value)
            if bundled is None:
                problems.append(f"Header line {number} is not a valid file line.")
            else:
                files.append(bundled)
        elif (
            key in {"item_id", "name", "description", *LIFECYCLE_HEADER_KEYS, KIND_OF_FIELD}
            and key not in fields
        ):
            fields[key] = value
        else:
            problems.append(f"Header line {number} has an unknown or repeated key '{key}'.")
    item_id: ItemId | None = None
    try:
        item_id = ItemId.parse(fields.get("item_id", ""))
    except DmwError:
        problems.append("The header's item_id is not an item ID.")
    skill: SkillContent | None = None
    try:
        skill = SkillContent.model_validate(
            {
                "kind": "skill",
                "name": fields.get("name"),
                "description": fields.get("description"),
                "files": files,
                "body": body,
                "lifecycle": lifecycle_from_header(fields),
                KIND_OF_FIELD: fields.get(KIND_OF_FIELD),
            }
        )
    except ValidationError as error:
        problems.extend(
            f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
            for problem in error.errors(include_url=False, include_input=False)
        )
    if problems or skill is None or item_id is None:
        raise _stored_invalid(problems)
    return StoredSkill(item_id=item_id, content=skill)


def _file_line_value(bundled: BundledFile) -> str:
    if isinstance(bundled, BundledTool):
        return f"{bundled.path} = tool {bundled.tool}"
    artifact = bundled.artifact
    match artifact:
        case PinnedItemSelector():
            reference = artifact.version
        case RoleItemSelector():
            reference = f"{ROLE_REFERENCE_PREFIX}{artifact.role}"
        case _:
            reference = artifact.item
    return f"{bundled.path} = artifact {reference}"


def _parse_file_line(value: str) -> dict[str, object] | None:
    match = _FILE_LINE_VALUE.fullmatch(value)
    if match is None:
        return None
    path, reference = match.group("path"), match.group("reference")
    if match.group("kind") == "tool":
        return {"path": path, "tool": reference}
    selector = (
        {"role": reference.removeprefix(ROLE_REFERENCE_PREFIX)}
        if reference.startswith(ROLE_REFERENCE_PREFIX)
        else {"version": reference}
        if "@" in reference
        else {"item": reference}
    )
    return {"path": path, "artifact": selector}


def _stored_invalid(problems: list[str], *, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {SKILL_FORMAT}.",
        details={"format": SKILL_FORMAT, "problems": list(problems)},
        cause=cause,
    )
