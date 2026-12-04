"""Accepted instance data as tools read it (K-9): the accepted heads' statements, each its own
unit, so a reader takes them by reference, one bounded body at a time, whatever the size of
a result. The union of the statements is the accepted graph."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Self, override

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ResultKey

STATEMENTS: Final = "/statements/"


@dataclass(frozen=True, slots=True)
class StatementRef:
    """One statement of an instance-data result, by its number in the whole result."""

    result: ResultKey
    number: int

    def __post_init__(self) -> None:
        if self.number < 1:
            raise DmwError(ErrorCode.INVALID_VALUE, "A statement counts from 1.")

    @classmethod
    def parse(cls, text: str) -> Self:
        result, separator, number = text.rpartition(STATEMENTS)
        if not separator or not number.isdecimal() or str(int(number)) != number:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A statement reference has the form '<result>/statements/<number>'.",
            )
        return cls(ResultKey.parse(result), int(number))

    @override
    def __str__(self) -> str:
        return f"{self.result}{STATEMENTS}{self.number}"


@dataclass(frozen=True, slots=True)
class AcceptedStatement:
    reference: str
    """Its `StatementRef`, as text."""
    n_triples: str
    """Its annotation, its targets and its triples, reified, as canonical N-Triples."""


@dataclass(frozen=True, slots=True)
class AcceptedInstanceData:
    """Accepted instance data: of a project, or of one document version (a viewer's input)."""

    results: tuple[str, ...]
    """The result keys read: of each lineage its accepted head."""
    statements: tuple[AcceptedStatement, ...]
    """Their statements, by result, then number."""

    @property
    def n_triples(self) -> str:
        """The union of the statements, as canonical N-Triples: the accepted graph. Lines end
        at LF only; a literal may hold another line break, such as U+2028 (Sol F1)."""
        lines = {
            f"{line}\n"
            for statement in self.statements
            for line in statement.n_triples.split("\n")
            if line
        }
        return "".join(sorted(lines))
