"""Lineages of instance-data results (K-9, Q-118 (b)) and the precondition for accepting a
correction (companion-proposals.md CP-6). Pure.

A lineage is the chain of results that revise one first result and keep its individuals'
IRIs: its key is the first result's `ThreadEntryRef` (`InstanceDataFacts.entity_root`, or
the result's own source when it is the first). Its **accepted head** is the result whose
acceptance came last. Accepting a candidate needs:

1. while the lineage has an accepted head, the candidate revises exactly that head
   (`HumanGeneration.reviewed_output`); otherwise its base is stale, because another
   correction was accepted since the editor saw the data;
2. no proposed result of the lineage has a later output entry time than the candidate:
   the curator decides on the newest proposal, which names the base it was made against.

Annotation results have no lineage; nothing here applies to them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.model.curation import CurationState
from dmw.data.knowledge.model.facts import HumanGeneration

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.model.curation import ExtractionRecord
    from dmw.data.knowledge.model.facts import ExtractionFacts


def lineage_of(facts: ExtractionFacts) -> str | None:
    """The lineage key of an instance-data result; `None` for annotations."""
    if facts.instance_data is None:
        return None
    return facts.instance_data.entity_root or str(facts.source)


def accepted_head(records: Sequence[ExtractionRecord]) -> ExtractionRecord | None:
    """The result of the lineage whose acceptance came last, if any was accepted."""
    accepted = [record for record in records if record.acceptance is not None]
    if not accepted:
        return None
    return max(
        accepted,
        key=lambda record: (record.acceptance.at, str(record.facts.source)),  # type: ignore[union-attr]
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
    others = [r for r in lineage if r.facts.source != candidate.facts.source]
    generation = candidate.facts.generation
    base = generation.reviewed_output if isinstance(generation, HumanGeneration) else None
    head = accepted_head(others)
    if head is not None and base != str(head.facts.source):
        return StaleCorrection(
            reason="The result this correction was made against is no longer the accepted "
            "head of its lineage: another correction was accepted since.",
            base=base,
            accepted_head=str(head.facts.source),
            newest_proposal=None,
        )
    newer = [
        r
        for r in others
        if r.state is CurationState.PROPOSED
        and (r.facts.recorded_at, str(r.facts.source))
        > (candidate.facts.recorded_at, str(candidate.facts.source))
    ]
    if newer:
        newest = max(newer, key=lambda r: (r.facts.recorded_at, str(r.facts.source)))
        return StaleCorrection(
            reason="A newer proposal of this lineage exists; decide on it instead.",
            base=base,
            accepted_head=str(head.facts.source) if head is not None else None,
            newest_proposal=str(newest.facts.source),
        )
    return None
