"""A Turtle document's top-level statements and directives, by their place in its text. Pure.

What a splice needs to change one statement and keep every other byte, comments included:
each statement's span, whether it is a directive (`@prefix`, `@base`, `PREFIX`, `BASE`) and
whether a comment stands inside it. The text between spans (whitespace and comments) belongs
to no statement. A statement ends at a `.` outside strings, IRIs, comments and brackets unless
a digit follows it or it stands between two characters of a name, so `ex:a.b`, `1.5` and `.5`
never end one and `"x" .ex:b` does. It parses nothing: a span that is not valid Turtle is found
when the caller parses it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

_SPARQL_DIRECTIVE: Final = re.compile(r"(?i:PREFIX|BASE)\s")
_OPENING: Final = frozenset("[(")
_CLOSING: Final = frozenset("])")


@dataclass(frozen=True, slots=True)
class TurtleStatement:
    start: int
    end: int
    """Exclusive: the `.` that ends it is inside, or the `>` of a SPARQL-style directive."""
    directive: bool
    commented: bool = False
    """A comment stands between its start and end."""


class UnsplittableTurtleError(ValueError):
    """The text ends inside a string, an IRI or a bracket, or a bracket closes unopened."""


def turtle_statements(text: str) -> tuple[TurtleStatement, ...]:
    """The statements of `text` in order; `UnsplittableTurtleError` when they cannot be told
    apart."""
    statements: list[TurtleStatement] = []
    position = _skip_trivia(text, 0)
    while position < len(text):
        directive = text.startswith("@", position)
        if _SPARQL_DIRECTIVE.match(text, position):
            end = text.find(">", position)
            if end < 0:
                raise UnsplittableTurtleError
            statements.append(TurtleStatement(position, end + 1, directive=True))
        else:
            end, commented = _statement_end(text, position)
            statements.append(TurtleStatement(position, end, directive, commented))
        position = _skip_trivia(text, statements[-1].end)
    return tuple(statements)


def _skip_trivia(text: str, position: int) -> int:
    while position < len(text):
        if text[position].isspace():
            position += 1
        elif text[position] == "#":
            newline = text.find("\n", position)
            position = len(text) if newline < 0 else newline + 1
        else:
            break
    return position


def _statement_end(text: str, position: int) -> tuple[int, bool]:
    depth, commented = 0, False
    while position < len(text):
        character = text[position]
        if character in "\"'":
            position = _string_end(text, position)
            continue
        if character == "<":
            close = text.find(">", position)
            if close < 0:
                raise UnsplittableTurtleError
            position = close + 1
            continue
        if character == "#":
            commented = True
            position = _skip_trivia(text, position)
            continue
        if character in _OPENING:
            depth += 1
        elif character in _CLOSING:
            depth -= 1
            if depth < 0:
                raise UnsplittableTurtleError
        elif character == "." and depth == 0 and not _inside_a_name(text, position):
            return position + 1, commented
        position += 1
    raise UnsplittableTurtleError


def _inside_a_name(text: str, dot: int) -> bool:
    """Inside a name or number: `ex:a.b`, `1.5`, `.5`."""
    after = text[dot + 1 : dot + 2]
    return after.isdigit() or (
        dot > 0 and _name_character(text[dot - 1]) and _name_character(after)
    )


def _name_character(character: str) -> bool:
    return character.isalnum() or (character != "" and character in "_-:%")


def _string_end(text: str, position: int) -> int:
    quote = text[position]
    long_quote = quote * 3
    if text.startswith(long_quote, position):
        delimiter, position = long_quote, position + 3
    else:
        delimiter, position = quote, position + 1
    while position < len(text):
        if text[position] == "\\":
            position += 2
            continue
        if text.startswith(delimiter, position):
            # A long string may end in more quotes than three: the last three close it.
            end = position + len(delimiter)
            while len(delimiter) == 3 and text.startswith(quote, end):
                end += 1
            return end
        if len(delimiter) == 1 and text[position] == "\n":
            raise UnsplittableTurtleError
        position += 1
    raise UnsplittableTurtleError
