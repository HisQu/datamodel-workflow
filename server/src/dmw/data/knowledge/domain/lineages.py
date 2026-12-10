"""Lineages of instance-data results (K-9, Q-118 (b)) and the precondition for accepting a
correction (companion-proposals.md CP-6). Pure.

A lineage groups revisions of one result. An accepted head requires candidates to
follow their proposed base chain back to that head. A curator may merge any proposal.

Annotation results acquire a lineage when carried across a source update.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.curation import CurationState
from dmw.data.knowledge.domain.facts import CarriedForwardGeneration, HumanGeneration

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.domain.facts import ExtractionFacts


def lineage_of(facts: ExtractionFacts) -> str | None:
    """The lineage root; original annotations need no indexed lineage."""
    if facts.instance_data is None:
        if isinstance(facts.generation, CarriedForwardGeneration):
            return str(facts.source)
        return None
    return facts.instance_data.entity_root or str(facts.key)


def accepted_head(records: Sequence[ExtractionRecord]) -> ExtractionRecord | None:
    """The result of the lineage whose acceptance came last, if any was accepted."""
    accepted = [record for record in records if record.acceptance is not None]
    if not accepted:
        return None
    return max(
        accepted,
        key=lambda record: (record.acceptance.at, str(record.facts.key)),  # type: ignore[union-attr]
    )


def accepted_heads(records: Sequence[ExtractionRecord]) -> list[ExtractionRecord]:
    """Of each lineage among `records`, its accepted head, ordered by result key."""
    lineages: dict[str, list[ExtractionRecord]] = {}
    for record in records:
        lineages.setdefault(lineage_of(record.facts) or str(record.facts.source), []).append(record)
    heads = [accepted_head(members) for members in lineages.values()]
    return sorted(
        (head for head in heads if head is not None), key=lambda head: str(head.facts.key)
    )


@dataclass(frozen=True, slots=True)
class StaleCorrection:
    """Why a candidate cannot be accepted now, with the results a curator needs to see."""

    reason: str
    base: str | None
    accepted_head: str | None
    newest_proposal: str | None


def stale_correction(
    candidate: ExtractionRecord, lineage: Sequence[ExtractionRecord]
) -> StaleCorrection | None:
    """`None` if `candidate` may be accepted; `lineage` holds every result of its lineage."""
    others = [r for r in lineage if r.facts.key != candidate.facts.key]
    head = accepted_head(others)
    if head is None:
        return None
    chain = proposed_bases(candidate, lineage)
    base = _base(chain[-1] if chain else candidate)
    if base == str(head.facts.key):
        return None
    return StaleCorrection(
        reason="The result this correction was made against is no longer the accepted "
        "head of its lineage: another correction was accepted since.",
        base=base,
        accepted_head=str(head.facts.key),
        newest_proposal=None,
    )


def _base(record: ExtractionRecord) -> str | None:
    return revision_base(record.facts)


def revision_base(facts: ExtractionFacts) -> str | None:
    """The result `facts` records as revised: a reviewed output or a carried-forward result.
    It may be a proposal that was never accepted."""
    generation = facts.generation
    if isinstance(generation, CarriedForwardGeneration):
        return generation.revises
    return generation.reviewed_output if isinstance(generation, HumanGeneration) else None


def proposed_bases(
    candidate: ExtractionRecord, lineage: Sequence[ExtractionRecord]
) -> list[ExtractionRecord]:
    """Follow proposed bases only, stopping at a missing, decided or repeated source."""
    by_source = {str(record.facts.key): record for record in lineage}
    seen = {str(candidate.facts.key)}
    chain: list[ExtractionRecord] = []
    base = _base(candidate)
    while base is not None and base not in seen:
        seen.add(base)
        record = by_source.get(base)
        if record is None or record.state is not CurationState.PROPOSED:
            break
        chain.append(record)
        base = _base(record)
    return chain


@dataclass(frozen=True, slots=True)
class SupersededProposal:
    record: ExtractionRecord
    reason: str


def proposals_to_supersede(
    candidate: ExtractionRecord, lineage: Sequence[ExtractionRecord]
) -> list[SupersededProposal]:
    """Proposals closed by merging X; base-chain reasons take precedence."""
    source = str(candidate.facts.key)
    bases = {str(record.facts.key) for record in proposed_bases(candidate, lineage)}
    return [
        SupersededProposal(
            record,
            f"Included in {source}, which was merged"
            if str(record.facts.key) in bases
            else f"An earlier proposal, {source}, was merged instead",
        )
        for record in lineage
        if record.state is CurationState.PROPOSED
        and record.facts.key != candidate.facts.key
        and (
            str(record.facts.key) in bases or record.facts.recorded_at > candidate.facts.recorded_at
        )
    ]
