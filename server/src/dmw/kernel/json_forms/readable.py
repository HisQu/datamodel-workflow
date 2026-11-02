"""The readable JSON layout (Q-133 (b)): how DMW writes JSON that people read.

- Two-space indent.
- Keys sorted wherever the JSON is stored (`sort_keys`, on by default).
- A container that holds only scalars goes on one line when that line, with its indent,
  key and comma, fits in `READABLE_JSON_WIDTH` columns; otherwise one member per line.
- An empty container is `[]` or `{}`.
- Text as it is (no `\\u` escapes for non-ASCII), and no NaN or infinity.
- A file ends in one newline (`readable_json_bytes`).

Equal values give equal text. Columns are Unicode code points, as in the TypeScript twins
(`connector/src/json/readableJson.ts`, `frontend/src/shared/formatting/readableJson.ts`).
`schema/readable-json/golden.json` holds the cases all three must write alike. Numbers are
written with ECMAScript Number spelling (RFC 8785 section 3.2.2.3).
"""

from __future__ import annotations

import json
from typing import Final

from dmw.kernel.json_forms.ecmascript_numbers import ecmascript_number_text

READABLE_JSON_WIDTH: Final = 100
_INDENT: Final = "  "


def readable_json_text(value: object, *, sort_keys: bool = True) -> str:
    """The readable text of `value`, without a trailing newline. `value` is what `json.dumps`
    takes; anything JSON has no form for raises `TypeError`."""
    return _text(value, sort_keys=sort_keys, depth=0, taken=0)


def readable_json_bytes(value: object) -> bytes:
    """A stored JSON file: the readable text with sorted keys and one newline, as UTF-8."""
    return f"{readable_json_text(value)}\n".encode()


def _text(value: object, *, sort_keys: bool, depth: int, taken: int) -> str:
    """`taken`: the columns the value's first and last lines share with its indent, key and
    comma."""
    if isinstance(value, dict):
        keys = sorted(value) if sort_keys else list(value)
        return _container(
            ("{", "}"),
            [(f"{_scalar(key)}: ", value[key]) for key in keys],
            sort_keys=sort_keys,
            depth=depth,
            taken=taken,
        )
    if isinstance(value, list | tuple):
        return _container(
            ("[", "]"),
            [("", item) for item in value],
            sort_keys=sort_keys,
            depth=depth,
            taken=taken,
        )
    return _scalar(value)


def _container(
    brackets: tuple[str, str],
    members: list[tuple[str, object]],
    *,
    sort_keys: bool,
    depth: int,
    taken: int,
) -> str:
    opening, closing = brackets
    if not members:
        return opening + closing
    if all(_is_scalar(member) for _, member in members):
        line = opening + ", ".join(head + _scalar(member) for head, member in members) + closing
        if taken + len(line) <= READABLE_JSON_WIDTH:
            return line
    indent = _INDENT * (depth + 1)
    last = len(members) - 1
    lines: list[str] = []
    for index, (head, member) in enumerate(members):
        comma = "," if index < last else ""
        text = _text(member, sort_keys=sort_keys, depth=depth + 1, taken=len(indent + head + comma))
        lines.append(indent + head + text + comma)
    body = "\n".join(lines)
    return f"{opening}\n{body}\n{_INDENT * depth}{closing}"


def _is_scalar(value: object) -> bool:
    return not isinstance(value, dict | list | tuple)


def _scalar(value: object) -> str:
    if isinstance(value, float):
        return ecmascript_number_text(value)
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 2**53:
        try:
            number = float(value)
        except OverflowError as error:
            message = "Integer is outside the ECMAScript Number domain"
            raise ValueError(message) from error
        if number != value:
            message = "Integer cannot be represented exactly as an ECMAScript Number"
            raise ValueError(message)
        return ecmascript_number_text(number)
    return json.dumps(value, ensure_ascii=False, allow_nan=False)
