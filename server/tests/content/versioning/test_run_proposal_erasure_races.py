"""Spec (the design note of 4 Nov 08:42, I1 to I3 and its attack list; Sol r1 S3 to S5): the
erasure of a Run's scrapped proposal against what writes to it meanwhile. A change set reopened
or discussed since it was listed is kept whole, and can still reopen. One being erased takes no
transition and no decision written alone, and an erasure cut short is finished by the next
call. Another Thread's review claim made meanwhile stays. Of two calls erasing one change set,
the one that marked it cannot let it go once the other is deleting.

Content records in memory, repositories in a temporary directory; fictional data only.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.reviews import ReviewDecision, ReviewDecisionId, ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetKeep, ChangeSetState
from dmw.content.versioning.branch_operations import remove_change_set_references
from dmw.content.versioning.repository_layout import change_set_branch_reference
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ThreadId
from tests.content.versioning.proposal_erasure_support import (
    ADMINISTRATOR,
    CURATOR,
    PROPOSER,
    comment,
    corpus,
    marked_as_a_stopped_erasure_left_it,
    proposal,
    refs_of,
    store_of,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.ids import ChangeSetId
    from tests.content.in_memory_records import InMemoryContentRecords


@pytest.mark.asyncio
async def test_a_change_set_reopened_since_it_was_listed_is_kept_whole(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    record = await proposal(content_module, collection_id, run)
    [listed] = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert listed.keeps == ()
    await content_module.change_sets.reopen_change_set(
        record.change_set_id, actor=PROPOSER, reason="Still needed"
    )
    store = store_of(content_settings, collection_id)
    refs_before = refs_of(store, record.change_set_id)

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert raised.value.details.get("keeps") == [ChangeSetKeep.STATE.value]
    reopened = await content_module.change_sets.change_set(record.change_set_id)
    assert reopened.state is ChangeSetState.OPEN
    assert reopened.erasing is None
    assert refs_of(store, record.change_set_id) == refs_before


@pytest.mark.asyncio
async def test_a_comment_written_since_it_was_listed_keeps_it_and_it_can_still_reopen(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run = ThreadId.generate()
    record = await proposal(content_module, await corpus(content_module), run)
    [listed] = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert listed.keeps == ()
    await content_records.comments.insert(comment(record.change_set_id))

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert raised.value.details.get("keeps") == [ChangeSetKeep.DISCUSSED.value]
    reopened = await content_module.change_sets.reopen_change_set(
        record.change_set_id, actor=PROPOSER, reason="Still needed"
    )
    assert reopened.state is ChangeSetState.OPEN


@pytest.mark.asyncio
async def test_a_change_set_being_erased_takes_no_transition_and_the_next_call_finishes_it(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    content_settings: ContentSettings,
) -> None:
    """A stop after the marker and the refs, before the record went (design note, A2, A9)."""
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    record = await proposal(content_module, collection_id, run)
    store = store_of(content_settings, collection_id)
    await marked_as_a_stopped_erasure_left_it(content_records, record)
    remove_change_set_references(store, change_set_id=record.change_set_id)

    with pytest.raises(DmwError) as refused:
        await content_module.change_sets.reopen_change_set(
            record.change_set_id, actor=PROPOSER, reason="Still needed"
        )
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert store.read_reference(change_set_branch_reference(record.change_set_id)) is None

    await content_module.run_proposal_erasure.erase(
        [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
    )
    await content_module.run_proposal_erasure.erase(
        [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
    )

    assert await content_records.change_sets.find(record.change_set_id) is None
    assert refs_of(store, record.change_set_id) == set()


@pytest.mark.asyncio
async def test_a_decision_written_alone_is_refused_while_the_change_set_is_erased(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    """A delayed decision would put an outbox into a change set whose erasure already checked
    it (Sol r1 S4)."""
    run = ThreadId.generate()
    record = await proposal(content_module, await corpus(content_module), run)
    await marked_as_a_stopped_erasure_left_it(content_records, record)
    decision = ReviewDecision(
        decision_id=ReviewDecisionId.generate(),
        change_set_id=record.change_set_id,
        reviewed_head=record.base_commit,
        reviewer=CURATOR,
        kind=ReviewDecisionKind.APPROVE,
        covered_items=frozenset(),
        comment="A late approval.",
        acknowledgement=None,
        at=datetime.now(UTC),
        thread_answer=None,
    )

    with pytest.raises(DmwError) as refused:
        await content_module.change_sets.record_decision(decision)

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    stored = await content_records.change_sets.find(record.change_set_id)
    assert stored is not None
    assert stored.pending_decisions == ()


@pytest.mark.asyncio
async def test_a_review_claim_another_thread_makes_during_the_erasure_stays(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another Thread's claim, made after the erasure read the subject, is that Thread's: it
    is never erased with the change set (Sol r1 S3; I3)."""
    run, other = ThreadId.generate(), ThreadId.generate()
    record = await proposal(content_module, await corpus(content_module), run)
    change_set_id = record.change_set_id
    discussion_in = content_records.discussion_in
    reads = 0

    async def claimed_meanwhile(read_id: ChangeSetId) -> tuple[str, ...]:
        nonlocal reads
        reads += 1
        if reads == 2:  # under the marker, right after the subject was read
            await content_module.review_subjects.claim(
                change_set_id, thread_id=other, step_key="review"
            )
        return await discussion_in(read_id)

    monkeypatch.setattr(content_records, "discussion_in", claimed_meanwhile)

    await content_module.run_proposal_erasure.erase(
        [change_set_id], of_runs=[run], actor=ADMINISTRATOR
    )

    assert await content_records.change_sets.find(change_set_id) is None
    subject = await content_module.review_subjects.find(change_set_id)
    assert subject is not None
    assert subject.thread_id == other


@pytest.mark.asyncio
async def test_the_call_that_marked_it_cannot_let_it_go_once_another_is_erasing_it(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    content_settings: ContentSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two erasures of one change set: the first marks it, the second goes on and is deleting
    when a comment makes the first want to let it go. The first conflicts; the change set
    takes no reopen meanwhile, and the second finishes (Sol r1 S5)."""
    run = ThreadId.generate()
    collection_id = await corpus(content_module)
    record = await proposal(content_module, collection_id, run)
    change_set_id = record.change_set_id
    erasure = content_module.run_proposal_erasure
    discussion_in = content_records.discussion_in
    remove_review_records = content_records.remove_review_records
    deleting, finish = asyncio.Event(), asyncio.Event()
    second: list[asyncio.Task[None]] = []
    reads = 0

    async def commented_once_the_second_deletes(read_id: ChangeSetId) -> tuple[str, ...]:
        nonlocal reads
        reads += 1
        if reads == 2:  # the first call's check under its own marker
            second.append(
                asyncio.create_task(erasure.erase([change_set_id], of_runs=[run], actor=CURATOR))
            )
            await asyncio.wait_for(deleting.wait(), timeout=10)
            return ("fictional-comment",)
        return await discussion_in(read_id)

    async def held_while_deleting(read_id: ChangeSetId, *, claimed_by: Sequence[ThreadId]) -> None:
        deleting.set()
        await finish.wait()
        await remove_review_records(read_id, claimed_by=claimed_by)

    monkeypatch.setattr(content_records, "discussion_in", commented_once_the_second_deletes)
    monkeypatch.setattr(content_records, "remove_review_records", held_while_deleting)

    with pytest.raises(DmwError) as first:
        await erasure.erase([change_set_id], of_runs=[run], actor=ADMINISTRATOR)
    assert first.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    with pytest.raises(DmwError) as reopening:
        await content_module.change_sets.reopen_change_set(
            change_set_id, actor=PROPOSER, reason="Still needed"
        )
    assert reopening.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION

    finish.set()
    await asyncio.wait_for(second[0], timeout=10)

    assert await content_records.change_sets.find(change_set_id) is None
    assert refs_of(store_of(content_settings, collection_id), change_set_id) == set()
