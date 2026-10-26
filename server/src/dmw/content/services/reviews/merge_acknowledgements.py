"""What a merge must acknowledge on its head (reviews.md R-3): failing, missing or
unrunnable checks, conflicts and open candidate proposals, and the inconsistency no
acknowledgement can merge.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.candidates.model import CandidateState
from dmw.content.reviews.model import MergeAcknowledgement
from dmw.content.reviews.rules import inconsistency_check_ids, open_findings
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.reviews.model import AcknowledgementRequest, OpenFindings
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId


async def open_candidate_count(context: ContentContext, change_set_id: ChangeSetId) -> int:
    """Open candidate proposals at or above the review threshold (CU-6): open findings."""
    threshold = context.candidates.review_threshold
    return sum(
        1
        for candidate in await context.records.term_candidates.list_for(change_set_id)
        if candidate.state is CandidateState.OPEN and candidate.scores.total >= threshold
    )


async def require_consistent(
    context: ContentContext, change_set_id: ChangeSetId, head: GitObjectId
) -> None:
    check_run = await context.records.check_runs.latest_for(change_set_id, head)
    inconsistent = inconsistency_check_ids(check_run)
    if inconsistent:
        raise DmwError(
            ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY,
            "The data model at this head is logically inconsistent; an acknowledgement cannot "
            "merge it. Fix the change set first.",
            details={"failing_check_ids": list(inconsistent)},
        )


async def checked_acknowledgement(
    context: ContentContext,
    change_set_id: ChangeSetId,
    head: GitObjectId,
    acknowledgement: AcknowledgementRequest | None,
) -> MergeAcknowledgement | None:
    """The acknowledgement to record, after checking it names the latest runs."""
    records = context.records
    check_run = await records.check_runs.latest_for(change_set_id, head)
    conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
    findings = open_findings(
        check_run,
        conflict_check,
        open_candidate_count=await open_candidate_count(context, change_set_id),
    )
    if acknowledgement is None:
        if findings.any:
            raise _acknowledgement_required(findings)
        return None
    latest_check_run = check_run.check_run_id if check_run is not None else None
    latest_conflict_check = conflict_check.conflict_check_id if conflict_check is not None else None
    if (
        acknowledgement.check_run_id != latest_check_run
        or acknowledgement.conflict_check_id != latest_conflict_check
    ):
        raise DmwError(
            ErrorCode.REVIEW_DECISION_STALE,
            "The acknowledgement names other check runs than the latest on this head.",
            details={
                "check_run_id": str(latest_check_run) if latest_check_run else None,
                "conflict_check_id": (
                    str(latest_conflict_check) if latest_conflict_check else None
                ),
            },
        )
    if not acknowledgement.note.strip():
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "An acknowledgement needs a note.",
            details={"field": "acknowledgement.note"},
        )
    return MergeAcknowledgement(
        check_run_id=latest_check_run,
        conflict_check_id=latest_conflict_check,
        note=acknowledgement.note,
        open_findings=findings,
    )


def _acknowledgement_required(findings: OpenFindings) -> DmwError:
    return DmwError(
        ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED,
        "Checks fail, did not run or found conflicts, or possible duplicates are open on this "
        "head; acknowledge them to merge.",
        details={
            "check_run_missing": findings.check_run_missing,
            "failing_check_ids": list(findings.failing_check_ids),
            "not_runnable_check_ids": list(findings.not_runnable_check_ids),
            "conflict_check_missing": findings.conflict_check_missing,
            "conflict_finding_count": findings.conflict_finding_count,
            "open_candidate_count": findings.open_candidate_count,
        },
    )
