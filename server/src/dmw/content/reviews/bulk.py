"""Bulk decisions, only where safe (curation-ui.md CU-9). Pure.

"Mark OK" in bulk is for term and item units with no finding above `info`, no open
candidate proposal and no failing check of their items. Everything else is decided one
unit at a time, so a conflict is never waved through with a batch.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from dmw.content.conflicts.model import ConflictLevel
from dmw.content.reviews.units import UnitKind
from dmw.kernel.action_decisions import DecisionRefusal, RefusalConcern
from dmw.kernel.checks import OPEN_CHECK_STATUSES

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from dmw.content.conflicts.model import ConflictFinding
    from dmw.content.reviews.units import ReviewUnit
    from dmw.kernel.checks import CheckResult


class BulkRefusal(DecisionRefusal):
    """Why a unit is not marked in bulk."""

    NOT_A_CHANGE = "not_a_change"
    """The conversation, an affected item or a check: each is looked at on its own."""
    FINDING = "finding"
    """A `conflict` or `check` finding is about the unit."""
    OPEN_CANDIDATE = "open_candidate"
    FAILING_CHECK = "failing_check"

    @property
    @override
    def concern(self) -> RefusalConcern:
        """Each sends the unit to be decided on its own: it isn't offered in bulk."""
        return RefusalConcern.STATE


def bulk_mark_refusals(
    units: Sequence[ReviewUnit],
    *,
    findings: Sequence[ConflictFinding],
    check_results: Sequence[CheckResult],
    open_candidate_terms: AbstractSet[str],
) -> Mapping[str, BulkRefusal]:
    """The units that may not be marked OK in bulk, by key, with the reason."""
    serious = [finding for finding in findings if finding.level is not ConflictLevel.INFO]
    failing_items = {
        result.check_id.split("@", 1)[0]
        for result in check_results
        if result.status in OPEN_CHECK_STATUSES
    }
    refusals: dict[str, BulkRefusal] = {}
    for unit in units:
        refusal = _refusal(unit, serious, failing_items, open_candidate_terms)
        if refusal is not None:
            refusals[unit.key] = refusal
    return refusals


def _refusal(
    unit: ReviewUnit,
    serious: Sequence[ConflictFinding],
    failing_items: AbstractSet[str],
    open_candidate_terms: AbstractSet[str],
) -> BulkRefusal | None:
    if unit.kind not in {UnitKind.TERM, UnitKind.ITEM}:
        return BulkRefusal.NOT_A_CHANGE
    item_ids = {str(item.item_id) for item in unit.items}
    if unit.kind is UnitKind.TERM:
        about = any(finding.term == unit.term for finding in serious)
    else:
        about = any(
            finding.item is not None and str(finding.item.item_id) in item_ids
            for finding in serious
        )
    if about:
        return BulkRefusal.FINDING
    if unit.term is not None and unit.term in open_candidate_terms:
        return BulkRefusal.OPEN_CANDIDATE
    if item_ids & failing_items:
        return BulkRefusal.FAILING_CHECK
    return None
