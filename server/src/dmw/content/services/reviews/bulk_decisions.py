"""Bulk decisions (curation-ui.md CU-9).

Two bulk actions exist: "Mark OK" on units with nothing open about them, or on any change
once the person confirmed what is open (`content/reviews/bulk.py`), and "Keep new" on
candidate proposals scored below `[content.candidates] bulk_keep_threshold`. A selection
with any other unit or proposal is refused as a whole, with the list of what is not safe,
so nothing runs halfway. Each unit gets its own mark, and each proposal its own
resolution, so the record stays per unit. Merging into a term is never done in bulk: it
rewrites uses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.candidates.model import CandidateState, ResolutionKind, ResolutionRequest
from dmw.content.reviews.units import units_by_key
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.candidates.model import CandidateId, TermCandidate
    from dmw.content.reviews.marks import ReviewMark
    from dmw.content.services.context import ContentContext
    from dmw.content.services.reviews.candidates import CandidateService
    from dmw.content.services.reviews.review_marks import ReviewMarkService, ReviewUnitsState
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId


@final
class BulkDecisionService:
    __slots__ = ("_candidates", "_context", "_review_marks")

    def __init__(
        self,
        context: ContentContext,
        *,
        candidates: CandidateService,
        review_marks: ReviewMarkService,
    ) -> None:
        self._context = context
        self._candidates = candidates
        self._review_marks = review_marks

    async def mark_ok(  # noqa: PLR0913 - one bulk mark, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        state: ReviewUnitsState,
        head: GitObjectId,
        unit_keys: Sequence[str],
        actor: UserId,
        with_findings: bool = False,
    ) -> tuple[ReviewMark, ...]:
        """Mark the units OK at `head`, if each may be marked in bulk: with nothing open
        about it, or, `with_findings`, once the person confirmed what is (CU-9). `state` is
        the change set's units as the caller read them (to check permissions)."""
        if state.head != head:
            raise DmwError(
                ErrorCode.REVIEW_DECISION_STALE,
                "The change set has another head than the one reviewed; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(state.head)},
            )
        by_key = units_by_key(state.units)
        unknown: list[JsonValue] = [key for key in unit_keys if key not in by_key]
        if unknown or not unit_keys:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Name one or more review units of this head.",
                details={"field": "unit_keys", "unknown_unit_keys": unknown},
            )
        units = [by_key[key] for key in dict.fromkeys(unit_keys)]
        refusals = {
            key: refusal
            for key, refusal in (
                await self._review_marks.bulk_refusals(change_set_id, state, units)
            ).items()
            if not (with_findings and refusal.confirmable)
        }
        if refusals:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Some units are no change, or have findings, open proposals or failing checks "
                "you did not confirm; leave the first out and confirm the others.",
                details={
                    "field": "unit_keys",
                    "refused": {key: reason.value for key, reason in refusals.items()},
                },
            )
        return await self._review_marks.mark_units_ok(
            change_set_id, state=state, units=units, actor=actor
        )

    async def keep_new(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        candidate_ids: Sequence[CandidateId],
        reason: str,
        actor: UserId,
    ) -> tuple[TermCandidate, ...]:
        """Resolve each proposal as "keep new" (no edit), if each is open and scored below
        the bulk threshold."""
        threshold = self._context.candidates.bulk_keep_threshold
        # The listing reads the head once: a proposal whose term or target is gone there
        # would fail its resolution, so it is refused before anything is written.
        listing = await self._candidates.list_candidates(change_set_id)
        if listing.head != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(listing.head)},
            )
        views = {view.candidate.candidate_id: view for view in listing.candidates}
        chosen = list(dict.fromkeys(candidate_ids))
        refused: list[JsonValue] = [
            str(candidate_id)
            for candidate_id in chosen
            if (view := views.get(candidate_id)) is None
            or view.candidate.state is not CandidateState.OPEN
            or view.candidate.scores.total >= threshold
            or view.term is None
            or view.target is None
        ]
        if refused or not chosen:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"Only open proposals of this change set scored below {threshold}, whose "
                "terms exist at the head, can be kept in bulk; resolve the others one by one.",
                details={"field": "candidate_ids", "refused_candidate_ids": refused},
            )
        request = ResolutionRequest(kind=ResolutionKind.KEEP_NEW, reason=reason)
        resolved = []
        for candidate_id in chosen:
            candidate, _ = await self._candidates.resolve(
                candidate_id, expected_head=expected_head, request=request, actor=actor
            )
            resolved.append(candidate)
        return tuple(resolved)
