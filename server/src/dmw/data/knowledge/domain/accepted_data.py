"""Accepted instance data as tools read it (K-9): the accepted heads' statements, each its own
unit, so a reader takes them by reference, one bounded body at a time, whatever the size of
a result. The union of the statements is the accepted graph."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AcceptedStatement:
    reference: str
    """Its `StatementRef` (`dmw.kernel.refs`), as text."""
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
