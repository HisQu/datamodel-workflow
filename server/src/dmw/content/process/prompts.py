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

from dmw.content.process.definition_values import DefinitionModel, ItemName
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
_HEADER_LINE: Final = re.compile(r"<!-- (?:(?P<key>item_id|name): (?P<value>.*)|dmw-prompt/1) -->")
_HEADER_LINE_COUNT: Final = 3
_COMMENT_END: Final = "-->"


class PromptContent(DefinitionModel):
    kind: Literal["prompt"]
    name: ItemName
    text: str
    """The Markdown body, stored byte for byte."""

    @field_validator("name", mode="after")
    @classmethod
    def _name_fits_in_a_comment(cls, name: str) -> str:
        if _COMMENT_END in name:
            message = f"a prompt's name may not contain '{_COMMENT_END}'"
            raise ValueError(message)
        return name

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
    header = (
        f"<!-- {PROMPT_FORMAT} -->\n<!-- item_id: {item_id} -->\n<!-- name: {content.name} -->\n\n"
    )
    return header.encode() + content.text.encode()


def parse_prompt(content: bytes) -> StoredPrompt:
    """A stored prompt file; `STORED_CONTENT_INVALID` if it is not one."""
    try:
        text = content.decode()
    except UnicodeDecodeError as error:
        raise _stored_invalid(cause=error) from error
    lines: Sequence[str] = text.split("\n", _HEADER_LINE_COUNT + 1)
    if len(lines) != _HEADER_LINE_COUNT + 2 or lines[_HEADER_LINE_COUNT] != "":
        raise _stored_invalid()
    fields: dict[str, str] = {}
    for index, line in enumerate(lines[:_HEADER_LINE_COUNT]):
        match = _HEADER_LINE.fullmatch(line)
        if match is None or (index == 0) != (match.group("key") is None):
            raise _stored_invalid()
        if match.group("key") is not None:
            fields[match.group("key")] = match.group("value")
    try:
        item_id = ItemId.parse(fields["item_id"])
        prompt = PromptContent(kind="prompt", name=fields["name"], text=lines[-1])
    except (KeyError, ValueError, DmwError) as error:
        raise _stored_invalid(cause=error) from error
    return StoredPrompt(item_id=item_id, content=prompt)


def _stored_invalid(*, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {PROMPT_FORMAT}.",
        details={"format": PROMPT_FORMAT},
        cause=cause,
    )
