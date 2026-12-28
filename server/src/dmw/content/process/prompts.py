"""Prompts: Markdown templates with `{placeholders}` and a fixed header (workflows.md W-2).

    <!-- dmw-prompt/1 -->
    <!-- item_id: 0192f0c1-… -->
    <!-- name: Annotate entities -->

    You annotate one document of a fictional corpus. …

The body after the empty line is stored byte for byte. A placeholder is `{name}` with
`name` matching `[a-z][a-z0-9_]{0,62}`; any other brace is literal text. `{{` writes a
literal `{` where a placeholder would otherwise be read, so `{{labels}}` is the text
`{labels}`. No logic: everything that varies
comes from typed selectors and inputs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, Self

from pydantic import field_validator

from dmw.content.process.definition_values import DefinitionModel, ItemName, OptionalOneLineText
from dmw.content.process.lifecycle import (
    LIFECYCLE_HEADER_KEYS,
    OptionalLifecycle,
    lifecycle_from_header,
)
from dmw.content.process.vocabulary_types import KIND_OF_FIELD, KindOf
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Sequence

PROMPT_FORMAT: Final = "dmw-prompt/1"
PROMPT_FILE_START: Final = f"<!-- {PROMPT_FORMAT} -->\n".encode()
PLACEHOLDER_NAME_PATTERN: Final = r"[a-z][a-z0-9_]{0,62}"
_PLACEHOLDER: Final = re.compile(r"\{(" + PLACEHOLDER_NAME_PATTERN + r")\}")
_ESCAPED_PLACEHOLDER: Final = re.compile(r"\{\{(" + PLACEHOLDER_NAME_PATTERN + r")\}\}")
_ESCAPED_OPENING_BRACE: Final = "{{"
_BRACE_TO_ESCAPE: Final = re.compile(r"\{(?:" + PLACEHOLDER_NAME_PATTERN + r"\})?")
"""A placeholder-shaped `{name}`, else a lone `{`: what `literal_body` escapes."""
_HEADER_LINE: Final = re.compile(r"<!-- (?P<key>[a-z_]+): (?P<value>.*) -->")
_REQUIRED_HEADER_KEYS: Final = ("item_id", "name")
_OPTIONAL_HEADER_KEYS: Final = ("description", *LIFECYCLE_HEADER_KEYS, KIND_OF_FIELD)
"""After the required lines, in this order; files written before them keep their bytes."""
_COMMENT_END: Final = "-->"


class PromptContent(DefinitionModel):
    kind: Literal["prompt"]
    name: ItemName
    text: str
    """The Markdown body, stored byte for byte."""
    description: OptionalOneLineText = None
    """What the prompt is for, in one sentence (PS-1)."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (processes.md P-19); `None` for none."""

    @field_validator("name", "description", mode="after")
    @classmethod
    def _header_value_fits_in_a_comment(cls, value: str | None) -> str | None:
        if value is not None and _COMMENT_END in value:
            message = f"a prompt's name or description may not contain '{_COMMENT_END}'"
            raise ValueError(message)
        return value

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.PROMPT

    def template(self) -> PromptTemplate:
        return PromptTemplate.parse(self.text)


@dataclass(frozen=True, slots=True)
class LiteralText:
    text: str


@dataclass(frozen=True, slots=True)
class Placeholder:
    name: str


type TemplatePart = LiteralText | Placeholder


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    """A prompt body split into literal text and placeholders, in order."""

    parts: tuple[TemplatePart, ...]

    @classmethod
    def parse(cls, text: str) -> Self:
        parts: list[TemplatePart] = []
        literal: list[str] = []
        position = 0
        while position < len(text):
            escaped = _ESCAPED_PLACEHOLDER.match(text, position)
            if escaped is not None:
                literal.append("{" + escaped.group(1) + "}")
                position = escaped.end()
                continue
            if text.startswith(_ESCAPED_OPENING_BRACE, position):
                literal.append("{")
                position += len(_ESCAPED_OPENING_BRACE)
                continue
            match = _PLACEHOLDER.match(text, position)
            if match is None:
                literal.append(text[position])
                position += 1
                continue
            if literal:
                parts.append(LiteralText("".join(literal)))
                literal = []
            parts.append(Placeholder(match.group(1)))
            position = match.end()
        if literal:
            parts.append(LiteralText("".join(literal)))
        return cls(tuple(parts))

    @staticmethod
    def literal_body(text: str) -> str:
        """The body that `parse` reads as exactly `text`, with no placeholder: `{name}` is
        written `{{name}}` and every other `{` as `{{`, the two escapes `parse` reads."""
        return _BRACE_TO_ESCAPE.sub(
            lambda brace: "{{" if brace.group(0) == "{" else "{" + brace.group(0) + "}", text
        )

    @property
    def placeholder_names(self) -> frozenset[str]:
        return frozenset(part.name for part in self.parts if isinstance(part, Placeholder))

    def render(self, values: dict[str, str]) -> str:
        """The text with every placeholder replaced; `KeyError` for a missing value."""
        return "".join(
            part.text if isinstance(part, LiteralText) else values[part.name] for part in self.parts
        )


@dataclass(frozen=True, slots=True)
class StoredPrompt:
    item_id: ItemId
    content: PromptContent


def serialise_prompt(item_id: ItemId, content: PromptContent) -> bytes:
    optional = [
        *(() if content.description is None else (("description", content.description),)),
        *(content.lifecycle.header_lines() if content.lifecycle is not None else ()),
        *(() if content.kind_of is None else ((KIND_OF_FIELD, content.kind_of),)),
    ]
    lines = [
        f"<!-- {PROMPT_FORMAT} -->",
        f"<!-- item_id: {item_id} -->",
        f"<!-- name: {content.name} -->",
        *(f"<!-- {key}: {value} -->" for key, value in optional),
    ]
    return ("\n".join(lines) + "\n\n").encode() + content.text.encode()


def parse_prompt(content: bytes) -> StoredPrompt:
    """A stored prompt file; `STORED_CONTENT_INVALID` if it is not one."""
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise _stored_invalid(cause=error) from error
    header_text, separator, body = text.partition("\n\n")
    lines: Sequence[str] = header_text.split("\n")
    if not separator or lines[0] != f"<!-- {PROMPT_FORMAT} -->":
        raise _stored_invalid()
    fields: dict[str, str] = {}
    keys: list[str] = []
    for line in lines[1:]:
        match = _HEADER_LINE.fullmatch(line)
        if match is None:
            raise _stored_invalid()
        keys.append(match.group("key"))
        fields[match.group("key")] = match.group("value")
    if not _in_header_order(keys):
        raise _stored_invalid()
    try:
        item_id = ItemId.parse(fields["item_id"])
        prompt = PromptContent.model_validate(
            {
                "kind": "prompt",
                "name": fields["name"],
                "text": body,
                "description": fields.get("description"),
                "lifecycle": lifecycle_from_header(fields),
                KIND_OF_FIELD: fields.get(KIND_OF_FIELD),
            }
        )
    except (KeyError, ValueError, DmwError) as error:
        raise _stored_invalid(cause=error) from error
    return StoredPrompt(item_id=item_id, content=prompt)


def _in_header_order(keys: Sequence[str]) -> bool:
    """The required keys first, then optional ones, each at most once and in order."""
    required = len(_REQUIRED_HEADER_KEYS)
    if tuple(keys[:required]) != _REQUIRED_HEADER_KEYS:
        return False
    optional = keys[required:]
    positions = [
        _OPTIONAL_HEADER_KEYS.index(key) for key in optional if key in _OPTIONAL_HEADER_KEYS
    ]
    return len(positions) == len(optional) and positions == sorted(set(positions))


def _stored_invalid(*, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {PROMPT_FORMAT}.",
        details={"format": PROMPT_FORMAT},
        cause=cause,
    )
