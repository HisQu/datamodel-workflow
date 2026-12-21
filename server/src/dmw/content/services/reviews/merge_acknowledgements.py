"""What a merge must acknowledge on its head (reviews.md R-3): failing, missing or
unrunnable checks, conflicts and open candidate proposals; and what no acknowledgement
merges: an inconsistent model, and shapes violations the change introduces.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.item_usage import stating_items
from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.project.item_kinds import ItemLocation
from dmw.content.reviews.model import NO_MERGE_BLOCKS, MergeAcknowledgement
from dmw.content.reviews.rules import (
    contradicted_nodes,
    contradicting_items,
    merge_blocks,
    open_findings,
)
from dmw.content.reviews.shape_violations import compares_with_base
from dmw.content.services.change_sets.change_set_reads import diff_base
from dmw.content.services.change_sets.check_runs import compared_base_check_run
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.ontology import read_model_graph
from dmw.content.services.project.term_alignments import pin_brought_terms
from dmw.content.services.project.upstream_pins import bound_upstream_modules
from dmw.content.versioning.branch_operations import find_completed_merge
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.conflicts.item_usage import ItemUsage
    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.project_items import ChangeSetView, CheckRun
    from dmw.content.reviews.model import (
        AcknowledgementRequest,
        ContradictingItem,
        MergeBlocks,
        OpenFindings,
        ReviewDecision,
    )
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.head_checks import HeadCheckFailure
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId

_LISTED_IN_REFUSAL: Final = 20
"""Introduced violations a refusal names; the review page lists them all."""
_DECIDING_STATES: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})
"""A sent-back change set shows what blocked it, so its author sees what to revise."""


async def open_candidate_count(context: ContentContext, change_set_id: ChangeSetId) -> int:
    """Open candidate proposals at or above the review threshold (CU-6): open findings."""
    threshold = context.candidates.review_threshold
    return sum(
        1
        for candidate in await context.records.term_candidates.list_for(change_set_id)
        if candidate.needs_resolution(threshold)
    )


async def head_findings(
    context: ContentContext,
    view: ChangeSetView,
    conflict_check: ConflictCheckRun | None,
    *,
    with_merge_blocks: bool,
) -> tuple[OpenFindings, MergeBlocks | None]:
    """What is open at the head the review shows, and what blocks its merge; the second
    `None` without `with_merge_blocks`, for a reader that will not show it (R-3)."""
    findings = open_findings(
        view.check_run,
        conflict_check,
        open_candidate_count=await open_candidate_count(context, view.record.change_set_id),
        touched=[ItemLocation(kind=item.kind, item_id=item.item_id) for item in view.diff.items],
    )
    if not with_merge_blocks:
        return findings, None
    blocks = await merge_blocks_at(context, view.record, view.check_run)
    if not blocks.inconsistency_check_ids or view.check_run is None:
        return findings, blocks
    return findings, replace(
        blocks, contradicting_items=await _contradicting_items(context, view, view.check_run)
    )


async def _contradicting_items(
    context: ContentContext, view: ChangeSetView, check_run: CheckRun
) -> tuple[ContradictingItem, ...]:
    """The items the change set leaves as they are that state what the head's failing
    consistency checks are about (R-3): what the review names as the block's cause."""
    nodes = contradicted_nodes(check_run)
    if not nodes:
        return ()
    store = context.open_store(view.record.collection_id)

    def read() -> tuple[list[ItemUsage], frozenset[str]]:
        bound = bound_upstream_modules(context, check_run.version)
        pins = frozenset() if bound is None else frozenset(pin.module for pin in bound[2].modules)
        subjects = frozenset(nodes)
        commit = check_run.version.commit
        return stating_items(store, commit, codec=context.item_files, subjects=subjects), pins

    stating, pinned = await in_worker_thread(read)
    touched = {item.item_id for item in view.diff.items}
    return contradicting_items(stating, nodes, touched=touched, pinned=pinned)


async def merge_blocks_at(
    context: ContentContext, record: ChangeSetRecord, check_run: CheckRun | None
) -> MergeBlocks:
    """What blocks a merge of the head `check_run` checked; nothing for a change set that
    no longer takes decisions. The base is checked only for a head with shapes findings or
    failing test data, once per change set."""
    if record.state not in _DECIDING_STATES:
        return NO_MERGE_BLOCKS
    if check_run is None or not compares_with_base(check_run.results):
        return merge_blocks(check_run, None, same_item=context.instance_iris.without_versions)
    collection = await context.collection(record.collection_id, CollectionKind.PROJECT_CONTENT)
    base = await in_worker_thread(
        lambda: diff_base(
            context.open_store(record.collection_id),
            record,
            check_run.version.commit,
            context.main_branch,
        )
    )
    base_version = CollectionVersionRef(collection_id=record.collection_id, commit=base)
    base_run = await compared_base_check_run(
        context, head_run=check_run, base=base_version, project_id=collection.project_id
    )
    head = check_run.version
    upstream = await in_worker_thread(
        lambda: pin_brought_terms(context, base_version, head, read_model_graph(context, head))
    )
    return merge_blocks(
        check_run,
        base_run,
        same_item=context.instance_iris.without_versions,
        upstream_terms=upstream,
    )


async def require_mergeable(
    context: ContentContext,
    record: ChangeSetRecord,
    head: GitObjectId,
    acknowledgement: AcknowledgementRequest | None,
) -> None:
    """Refuse what blocks the merge. A replay of a recorded merge is held to the
    inconsistency rule only (`AcknowledgementRequest.replays_recorded_history`), so its base
    is never checked; a head no check run covers is refused for it too. Such a head's check
    starts with the refusal, so the person is told it runs and merges once it ended (R-3)."""
    check_run = await context.records.check_runs.latest_for(record.change_set_id, head)
    replay = acknowledgement is not None and acknowledgement.replays_recorded_history
    blocks = (
        merge_blocks(check_run, None, same_item=context.instance_iris.without_versions)
        if replay
        else await merge_blocks_at(context, record, check_run)
    )
    if blocks.unchecked:
        failure = context.head_checks.start_unawaited(record.change_set_id, head)
        raise _unchecked(record, failure)
    if blocks.inconsistency_check_ids:
        raise DmwError(
            ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY,
            "The data model at this head is logically inconsistent; an acknowledgement cannot "
            "merge it. Fix the change set first.",
            details={"failing_check_ids": list(blocks.inconsistency_check_ids)},
        )
    violations = blocks.shape_violations
    if violations.blocks and not replay:
        raise DmwError(
            ErrorCode.MERGE_BLOCKED_BY_SHAPE_VIOLATIONS,
            "The change adds shapes violations its base does not have, or breaks test data "
            "that held there; an acknowledgement cannot merge it. Revise the change set: its "
            "data model, its shapes or its test data.",
            details={
                "introduced_count": len(violations.introduced) + violations.unlisted_introduced,
                "pre_existing_count": len(violations.pre_existing),
                "violations": [
                    {
                        "check_id": violation.check_id,
                        "focus": violation.finding.focus,
                        "rule": violation.finding.rule,
                        "message": violation.finding.message,
                    }
                    for violation in violations.introduced[:_LISTED_IN_REFUSAL]
                ],
            },
        )


def _unchecked(record: ChangeSetRecord, failure: HeadCheckFailure | None) -> DmwError:
    """The refusal of a merge of a head no check ran on, whose check has just started:
    `checks_running`, or `checks_failed` with why the last one could not run."""
    details: dict[str, JsonValue] = {"change_set_id": str(record.change_set_id)}
    if failure is None:
        return DmwError(
            ErrorCode.MERGE_BLOCKED_UNCHECKED,
            "No check had run on this head, so it cannot show it is consistent. Its checks are "
            "running now; merge again once they finish.",
            details={**details, "reason": "checks_running"},
        )
    reason = failure.message.rstrip()
    reason += "" if reason.endswith((".", "!", "?")) else "."
    return DmwError(
        ErrorCode.MERGE_BLOCKED_UNCHECKED,
        f"The last check of this head could not run: {reason} It is running again now; merge "
        "again once it finishes. If it keeps failing, the check service may be down: tell your "
        "installation's administrator.",
        details={**details, "reason": "checks_failed", "check_failure": failure.code},
    )


async def checked_merge_intent(
    context: ContentContext,
    change_sets: ChangeSetService,
    record: ChangeSetRecord,
    head: GitObjectId,
    acknowledgement: AcknowledgementRequest | None,
) -> ReviewDecision | None:
    """The merge decision recorded on `head`, whose merge is retried with its original audit
    (`ChangeSetService.merge_intent`). One Git has not published yet is held to what blocks
    a merge now (R-3), as the retry acknowledges it: an earlier release recorded merges of
    heads no check run covered. One Git already merged completes as recorded."""
    intent = await change_sets.merge_intent(record, head)
    if intent is None:
        return None
    if not await merged_in_git(context, record):
        await require_mergeable(context, record, head, acknowledgement)
    return intent


async def merged_in_git(context: ContentContext, record: ChangeSetRecord) -> bool:
    """Whether Git holds the change set's merge, though its record may not say so yet."""
    store = context.open_store(record.collection_id)
    target = branch_reference(record.target_branch_name)
    return await in_worker_thread(
        lambda: (
            find_completed_merge(store, change_set_id=record.change_set_id, target_branch=target)
            is not None
        )
    )


async def checked_acknowledgement(
    context: ContentContext,
    change_set_id: ChangeSetId,
    head: GitObjectId,
    acknowledgement: AcknowledgementRequest | None,
    *,
    touched: Sequence[ItemLocation],
) -> MergeAcknowledgement | None:
    """The acknowledgement to record, after checking it names the latest runs. `touched`:
    the items the change set changes."""
    records = context.records
    check_run = await records.check_runs.latest_for(change_set_id, head)
    conflict_check = await records.conflict_checks.latest_for(change_set_id, head)
    findings = open_findings(
        check_run,
        conflict_check,
        open_candidate_count=await open_candidate_count(context, change_set_id),
        touched=touched,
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
        "Checks fail, did not run or found conflicts, questions the change brings check "
        "nothing, or possible duplicates are open on this head; acknowledge them to merge.",
        details={
            "check_run_missing": findings.check_run_missing,
            "failing_check_ids": list(findings.failing_check_ids),
            "not_runnable_check_ids": list(findings.not_runnable_check_ids),
            "unchecked_question_ids": list(findings.unchecked_question_ids),
            "conflict_check_missing": findings.conflict_check_missing,
            "conflict_finding_count": findings.conflict_finding_count,
            "open_candidate_count": findings.open_candidate_count,
        },
    )
