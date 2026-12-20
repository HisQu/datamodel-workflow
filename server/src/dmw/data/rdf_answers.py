"""Module D's answer to a SPARQL SELECT or ASK query, as plain values: the knowledge store
(`knowledge/store/ports.py`) and the check engine's run dataset (`checks/dataset/ports.py`)
both give it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SolutionTable:
    """The solutions of a SELECT query, each value in N-Triples form or `None` if unbound;
    or the answer of an ASK query as one row with `ask`."""

    variables: tuple[str, ...]
    rows: tuple[tuple[str | None, ...], ...]
    truncated: bool
    """More solutions existed than the limit allowed."""
