"""Other ways a corpus writes its documents' keys (TR-B5-02, TR-B4-03; v1's
`frontend/src/utils/regestIdFormatter.ts`, carry-over CO-14).

A corpus declares them in its configuration (`SegmentationConfiguration.key_forms`, D-6), so no
code knows one corpus's spelling (FR-CORPUS-1). Each form is two templates over the same named
numbers: how people write it short, and the key it stands for. A register may write entry 58
of volume 3 as `3/58` for the key `10300058`:

    {"short": "{volume}/{entry}", "key": "1{volume:2}{entry:5}"}

In `short`, `{name}` is a number of up to nine digits, and whitespace may stand around every
other character. Two numbers are always parted by a character that is no digit or space, so a
written key splits one way only and matching takes linear time. In `key`, `{name:N}` is the
number padded with zeros to N digits; a larger number makes no key. The templates are data,
never code.
"""

from __future__ import annotations

import re
from itertools import pairwise
from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

if TYPE_CHECKING:
    from collections.abc import Sequence

MAXIMUM_KEY_FORMS: Final = 10
_PLACEHOLDER: Final = re.compile(r"\{([a-z][a-z_]{0,30})(?::([1-9]))?\}")
_MAXIMUM_DIGITS: Final = 9

type KeyTemplate = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class KeyForm(BaseModel):
    """One other way to write a document's key, and the key it stands for."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    short: KeyTemplate = Field(
        description="How people write the key, with `{name}` for each number, such as "
        "`{volume}/{entry}`."
    )
    key: KeyTemplate = Field(
        description="The key it stands for, with `{name:N}` for each number padded to N "
        "digits, such as `1{volume:2}{entry:5}`."
    )

    @model_validator(mode="after")
    def _templates_name_the_same_numbers(self) -> Self:
        short = _placeholders(self.short)
        key = _placeholders(self.key)
        if any(width is not None for _, width in short):
            message = "a short form's numbers have no width: write {name}"
            raise ValueError(message)
        if any(width is None for _, width in key):
            message = "a key's numbers have a width: write {name:N}"
            raise ValueError(message)
        if not _numbers_parted(self.short):
            message = (
                "a short form parts its numbers with a character that is no digit or space, "
                "such as {a}/{b}"
            )
            raise ValueError(message)
        short_names = [name for name, _ in short]
        if not short_names or len(set(short_names)) != len(short_names):
            message = "a short form names each number once, and at least one"
            raise ValueError(message)
        if sorted(short_names) != sorted(name for name, _ in key):
            message = "a short form and its key name the same numbers"
            raise ValueError(message)
        return self

    def key_of(self, written: str) -> str | None:
        """The key `written` stands for, or `None` if it isn't written in this form."""
        match = _short_pattern(self.short).fullmatch(written.strip())
        if match is None:
            return None
        numbers = {name: int(value) for name, value in match.groupdict().items()}
        parts: list[str] = []
        position = 0
        for placeholder in _PLACEHOLDER.finditer(self.key):
            parts.append(self.key[position : placeholder.start()])
            digits = str(numbers[placeholder.group(1)]).zfill(int(placeholder.group(2)))
            if len(digits) > int(placeholder.group(2)):
                return None
            parts.append(digits)
            position = placeholder.end()
        parts.append(self.key[position:])
        return "".join(parts)

    def short_of(self, key: str) -> str | None:
        """How this form writes `key` short (F136: `3/134` for `10300134`), or `None` if the
        key isn't one this form writes. Each number loses its padding; what is written reads
        back as the same key."""
        match = _key_pattern(self.key).fullmatch(key)
        if match is None:
            return None
        numbers = {name: str(int(value)) for name, value in match.groupdict().items()}
        written = _PLACEHOLDER.sub(lambda placeholder: numbers[placeholder.group(1)], self.short)
        return written if self.key_of(written) == key else None


def short_key(key: str, forms: Sequence[KeyForm]) -> str | None:
    """`key` in the first of `forms` that writes it: the short form a corpus shows (F136)."""
    return next((short for form in forms if (short := form.short_of(key)) is not None), None)


def keys_written(written: str, forms: Sequence[KeyForm]) -> tuple[str, ...]:
    """The keys `written` may name: itself, then what each form makes of it."""
    literal = written.strip()
    found = [literal] if literal else []
    for form in forms:
        key = form.key_of(literal)
        if key is not None and key not in found:
            found.append(key)
    return tuple(found)


def _numbers_parted(template: str) -> bool:
    """Whether every two numbers have a character between them that is no digit or space:
    then a written key splits one way only."""
    placeholders = list(_PLACEHOLDER.finditer(template))
    return all(
        any(not (c.isdigit() or c.isspace()) for c in template[before.end() : after.start()])
        for before, after in pairwise(placeholders)
    )


def _placeholders(template: str) -> list[tuple[str, int | None]]:
    return [
        (match.group(1), None if match.group(2) is None else int(match.group(2)))
        for match in _PLACEHOLDER.finditer(template)
    ]


def _short_pattern(template: str) -> re.Pattern[str]:
    """Digits for each number; any other character as itself, with whitespace around it."""
    parts: list[str] = []
    position = 0
    for placeholder in _PLACEHOLDER.finditer(template):
        parts.append(_literal(template[position : placeholder.start()]))
        parts.append(f"(?P<{placeholder.group(1)}>[0-9]{{1,{_MAXIMUM_DIGITS}}})")
        position = placeholder.end()
    parts.append(_literal(template[position:]))
    return re.compile("".join(parts))


def _key_pattern(template: str) -> re.Pattern[str]:
    """Exactly N digits for each `{name:N}`; any other character as itself."""
    parts: list[str] = []
    position = 0
    for placeholder in _PLACEHOLDER.finditer(template):
        parts.append(re.escape(template[position : placeholder.start()]))
        parts.append(f"(?P<{placeholder.group(1)}>[0-9]{{{placeholder.group(2)}}})")
        position = placeholder.end()
    parts.append(re.escape(template[position:]))
    return re.compile("".join(parts))


def _literal(text: str) -> str:
    return "".join(
        rf"\s*{re.escape(character)}\s*" for character in text if not character.isspace()
    )
