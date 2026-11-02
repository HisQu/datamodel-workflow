"""Assemble a vita's instance data from its parts (workflows.md W-14, "Assemble the vita"):
the deterministic union of the parts' final, checked outputs, with no entity matching and no
model call (Q-118).

- Statements with the same triples are one statement; it keeps **all** the evidence of the
  statements it merges, records which parts it came from, and claims the strongest of their
  claims (R6): interpretive over unresolved over explicit, so assembling never makes an
  interpretive claim look explicit.
- Individuals are the same only when a part named them the same, which is what the plan
  asks for: the later parts get the earlier parts' individuals as context and reuse their
  names. Nothing infers that differently named individuals are identical.
- A vita stays **partial** until every required part has an output.
- Intermediate drafts and replaced outputs are not inputs: only each part's final output.

Pure: the same parts give the same statements and the same digest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.checks import ClaimKind
from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.turn_entries import InstanceEvidence, InstanceStatement

if TYPE_CHECKING:
    from collections.abc import Sequence

_CLAIM_STRENGTH: dict[ClaimKind, int] = {
    ClaimKind.EXPLICIT: 0,
    ClaimKind.UNRESOLVED: 1,
    ClaimKind.INTERPRETIVE: 2,
}
"""Which claim a merged statement keeps: the strongest of its statements' (R6)."""


@dataclass(frozen=True, slots=True)
class PartOutput:
    """One part's final instance data, and where it came from."""

    unit: str
    output: str
    """The Thread entry of the part's output, `<thread>#<n>`."""
    statements: tuple[InstanceStatement, ...]


@dataclass(frozen=True, slots=True)
class AssembledVita:
    vita: str
    statements: tuple[InstanceStatement, ...]
    membership: tuple[tuple[str, ...], ...]
    """For each statement, the outputs it came from, sorted."""
    complete: bool
    missing_units: tuple[str, ...]
    parts: tuple[str, ...]
    """The outputs assembled, in the plan's order."""
    digest: str


def assemble_vita(
    vita: str, required_units: Sequence[str], parts: Sequence[PartOutput]
) -> AssembledVita:
    """The vita's statements from `parts` (in plan order); partial while a unit of
    `required_units` has no part."""
    by_triples: dict[tuple[str, ...], list[tuple[PartOutput, InstanceStatement]]] = {}
    for part in parts:
        for statement in part.statements:
            by_triples.setdefault(tuple(sorted(statement.triples)), []).append((part, statement))
    statements: list[InstanceStatement] = []
    membership: list[tuple[str, ...]] = []
    for triples, sources in by_triples.items():
        evidence: dict[tuple[str, int, int], InstanceEvidence] = {}
        for _, statement in sources:
            for span in statement.evidence:
                evidence.setdefault((span.segment, span.start, span.end), span)
        notes = list(dict.fromkeys(s.note for _, s in sources if s.note))
        statements.append(
            InstanceStatement(
                triples=triples,
                evidence=tuple(evidence[key] for key in sorted(evidence)),
                note=" / ".join(notes),
                claim=max((s.claim for _, s in sources), key=_CLAIM_STRENGTH.__getitem__),
            )
        )
        membership.append(tuple(sorted({part.output for part, _ in sources})))
    have = {part.unit for part in parts}
    missing = tuple(unit for unit in required_units if unit not in have)
    # Stored with the assembled vita (`sha256-jcs:`, Q-133).
    digest = jcs_digest(
        [
            [
                list(s.triples),
                [[e.segment, e.start, e.end] for e in s.evidence],
                list(m),
                # A claim other than explicit is part of what is accepted (R6); explicit
                # statements keep the digests they had.
                *([] if s.claim is ClaimKind.EXPLICIT else [s.claim.value]),
            ]
            for s, m in zip(statements, membership, strict=True)
        ]
    )
    return AssembledVita(
        vita=vita,
        statements=tuple(statements),
        membership=tuple(membership),
        complete=not missing,
        missing_units=missing,
        parts=tuple(part.output for part in parts),
        digest=digest,
    )
