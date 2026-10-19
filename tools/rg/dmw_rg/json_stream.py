"""Read the members of one large top-level JSON object one at a time.

An RG volume file is one JSON object, RG ID → entry, of up to 22 MB. `json.load` would hold
the whole volume as Python objects. This reader holds one member and a small read buffer.
Objects decode as `JsonObject`, which keeps every member in source order, so a duplicate
name stays visible instead of the last one silently winning.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

MAXIMUM_VALUE_CHARACTERS: Final = 16 * 1024 * 1024
"""One member's value may not be longer; a malformed file fails instead of filling memory."""

_WHITESPACE: Final = " \t\n\r"


@dataclass(frozen=True, slots=True)
class JsonObject:
    """A decoded JSON object: its members in source order, duplicates included."""

    members: tuple[tuple[str, object], ...]

    @classmethod
    def of(cls, pairs: list[tuple[str, object]]) -> JsonObject:
        return cls(members=tuple(pairs))

    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.members)

    def duplicate_names(self) -> tuple[str, ...]:
        """Names that occur more than once, each once, in the order they repeat."""
        seen: set[str] = set()
        duplicates: list[str] = []
        for name, _ in self.members:
            if name in seen and name not in duplicates:
                duplicates.append(name)
            seen.add(name)
        return tuple(duplicates)

    def get(self, name: str) -> object | None:
        """The first member of that name; `None` if absent or JSON null."""
        for member_name, value in self.members:
            if member_name == name:
                return value
        return None


class JsonStreamError(ValueError):
    """The input is not one JSON object. The message names the character offset."""


def iterate_object_members(text_chunks: Iterator[str]) -> Iterator[tuple[str, object]]:
    """The members of the one JSON object the chunks spell, in source order.

    Nested objects are `JsonObject`s. Raise `JsonStreamError` on anything that is not a
    single JSON object, also after members were already yielded.
    """
    buffer = _ChunkBuffer(text_chunks)
    decoder = json.JSONDecoder(object_pairs_hook=JsonObject.of)
    buffer.take("{")
    if buffer.peek() == "}":
        buffer.take("}")
    else:
        while True:
            name = buffer.decode_value(decoder)
            if not isinstance(name, str):
                message = "a member name must be a string"
                raise buffer.error(message)
            buffer.take(":")
            yield name, buffer.decode_value(decoder)
            if buffer.peek() == ",":
                buffer.take(",")
                continue
            buffer.take("}")
            break
    if buffer.peek() is not None:
        message = "text follows the object"
        raise buffer.error(message)


class _ChunkBuffer:
    """The unread part of the input, refilled chunk by chunk."""

    def __init__(self, chunks: Iterator[str]) -> None:
        self._chunks = chunks
        self._text = ""
        self._position = 0
        self._consumed_characters = 0

    def peek(self) -> str | None:
        """The next character that is not whitespace, or `None` at the end."""
        while True:
            while self._position < len(self._text) and self._text[self._position] in _WHITESPACE:
                self._position += 1
            if self._position < len(self._text):
                return self._text[self._position]
            if not self._read_more():
                return None

    def take(self, expected: str) -> None:
        if self.peek() != expected:
            message = f"expected '{expected}'"
            raise self.error(message)
        self._position += 1

    def decode_value(self, decoder: json.JSONDecoder) -> object:
        self.peek()
        while True:
            try:
                value, end = decoder.raw_decode(self._text, self._position)
            except json.JSONDecodeError as error:
                if self._read_more():
                    continue
                message = f"invalid JSON value ({error.msg})"
                raise self.error(message) from error
            # A number that ends with the buffer may go on in the next chunk.
            if end == len(self._text) and self._read_more():
                continue
            self._position = end
            return value

    def error(self, problem: str) -> JsonStreamError:
        offset = self._consumed_characters + self._position
        return JsonStreamError(f"{problem} at character {offset}")

    def _read_more(self) -> bool:
        chunk = next(self._chunks, None)
        if chunk is None:
            return False
        self._consumed_characters += self._position
        self._text = self._text[self._position :] + chunk
        self._position = 0
        if len(self._text) > MAXIMUM_VALUE_CHARACTERS + len(chunk):
            message = f"a value is longer than {MAXIMUM_VALUE_CHARACTERS} characters"
            raise self.error(message)
        return True
