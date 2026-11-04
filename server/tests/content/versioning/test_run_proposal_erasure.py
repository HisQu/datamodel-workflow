"""Spec (the orchestrator's brief of 4 Nov, after Johannes's go of 07:55 to 08:08 to purge four
test Runs in RG, and the design note of 4 Nov 08:42): module B erases a scrapped change set
that only the erased Runs proposed, with its review records and its Git refs. Anything else
that holds one keeps it, named by kind: a state other than scrapped, a proposal or review of
another Thread, a comment or issue written in its review, notices not yet delivered, and
being only reviewed by the Runs. A change set reopened or discussed since it was listed is
kept, and erases nothing of it. A change set being erased takes no transition, and an erasure
cut short is finished by the next call.

Content records in memory, repositories in a temporary directory; fictional data only.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.reviews import Comment, CommentId, DiscussionSubject, SubjectKind
from dmw.content.public.versioning import (
    ChangeSetErasure,
    ChangeSetKeep,
    ChangeSetOrigin,
    ChangeSetState,
    CommitDescription,
    RepositoryPath,
    WriteFile,
)
from dmw.content.versioning.branch_operations import remove_change_set_references
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef
from tests.content.fictional_corpora import FLAT_SEGMENTATION
from tests.content.support import version_store_provider

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.ids import ChangeSetId, CollectionId
    from tests.content.in_memory_records import InMemoryContentRecords

PROPOSER: Final = UserId.generate()
CURATOR: Final = UserId.generate()
ADMINISTRATOR: Final = UserId.generate()
LABELS: Final = RepositoryPath("labels/fictional-labels.json")
PROJECT: Final = ProjectId.generate()


async def _corpus(content_module: ContentModule) -> CollectionId:
    corpus = await content_module.corpora.create_corpus(
        project_id=PROJECT, name="Fictional notes", segmentation=FLAT_SEGMENTATION, actor=PROPOSER
    )
    return corpus.record.collection_id


async def _proposal(
    content_module: ContentModule,
    collection_id: CollectionId,
    *runs: ThreadId,
    scrapped: bool = True,
    notices_delivered: bool = True,
) -> ChangeSetRecord:
    """A change set saved from entry 11 of each of `runs`, with one commit, scrapped unless
    said otherwise, its outcome notice delivered to its Runs unless said otherwise."""
    change_sets = content_module.change_sets
    record = await change_sets.open_change_set(
        collection_id=collection_id,
        title="Annotations of a fictional document",
        actor=PROPOSER,
        origin=ChangeSetOrigin(thread_entries=tuple(ThreadEntryRef(run, 11) for run in runs)),
    )
    await change_sets.commit_to_change_set(
        record.change_set_id,
        expected_head=record.base_commit,
        changes=[WriteFile(LABELS, b'["fictional-label"]\n')],
        description=CommitDescription(message="Add a label", author=PROPOSER),
    )
    if scrapped:
        record = await change_sets.scrap_change_set(
            record.change_set_id, actor=CURATOR, reason="A try-out"
        )
        if notices_delivered:
            await change_sets.confirm_delivered(
                record.change_set_id, outcomes=record.undelivered_outcomes
            )
    return await change_sets.change_set(record.change_set_id)


def _comment(change_set_id: ChangeSetId) -> Comment:
    return Comment(
        comment_id=CommentId.generate(),
        project_id=PROJECT,
        subject=DiscussionSubject(kind=SubjectKind.ITEM, value=str(ItemId.generate())),
        issue_id=None,
        at_version=None,
        change_set_id=change_set_id,
        author=CURATOR,
        at=datetime.now(UTC),
        body="A fictional remark.",
    )


def _store(content_settings: ContentSettings, collection_id: CollectionId) -> VersionStore:
    return version_store_provider(content_settings.repositories_root_directory).open(collection_id)


def _refs_of(store: VersionStore, change_set_id: ChangeSetId) -> set[str]:
    return {str(name) for name in store.list_references("refs/") if str(change_set_id) in str(name)}


@pytest.mark.asyncio
async def test_only_a_scrapped_proposal_of_the_runs_alone_goes_and_each_keeper_is_named(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run, other = ThreadId.generate(), ThreadId.generate()
    collection_id = await _corpus(content_module)
    erasable = await _proposal(content_module, collection_id, run)
    still_open = await _proposal(content_module, collection_id, run, scrapped=False)
    shared = await _proposal(content_module, collection_id, run, other)
    discussed = await _proposal(content_module, collection_id, run)
    await content_records.comments.insert(_comment(discussed.change_set_id))
    claimed = await _proposal(content_module, collection_id, run)
    await content_module.review_subjects.claim(
        claimed.change_set_id, thread_id=other, step_key="review"
    )
    reviewed = await _proposal(content_module, collection_id, other)
    await content_module.review_subjects.claim(
        reviewed.change_set_id, thread_id=run, step_key="review"
    )
    pending = await _proposal(content_module, collection_id, run, notices_delivered=False)

    listed = await content_module.run_proposal_erasure.change_sets_of_runs([run])

    assert {found.change_set_id: (found.via, found.keeps) for found in listed} == {
        str(erasable.change_set_id): ("proposed", ()),
        str(still_open.change_set_id): ("proposed", (ChangeSetKeep.STATE,)),
        str(shared.change_set_id): ("proposed", (ChangeSetKeep.PROPOSED_WITH_OTHERS,)),
        str(discussed.change_set_id): ("proposed", (ChangeSetKeep.DISCUSSED,)),
        str(claimed.change_set_id): ("proposed", (ChangeSetKeep.REVIEWED_ELSEWHERE,)),
        str(reviewed.change_set_id): ("reviewed", (ChangeSetKeep.REVIEWED_ONLY,)),
        str(pending.change_set_id): ("proposed", (ChangeSetKeep.NOTICES_PENDING,)),
    }


@pytest.mark.asyncio
async def test_erasing_takes_the_change_set_its_review_records_and_its_refs_and_nothing_else(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await _corpus(content_module)
    change_sets = content_module.change_sets
    opened = await _proposal(content_module, collection_id, run, scrapped=False)
    kept = await _proposal(content_module, collection_id, run, scrapped=False)
    for record in (opened, kept):
        await content_module.review_requests.request(
            record.change_set_id, asked=CURATOR, unit_keys=(), note="Look at it", actor=PROPOSER
        )
        await content_module.review_subjects.claim(
            record.change_set_id, thread_id=run, step_key="review"
        )
    scrapped = await change_sets.scrap_change_set(
        opened.change_set_id, actor=CURATOR, reason="A try-out"
    )
    await change_sets.confirm_delivered(
        scrapped.change_set_id, outcomes=scrapped.undelivered_outcomes
    )
    store = _store(content_settings, collection_id)
    erased_id = scrapped.change_set_id

    await content_module.run_proposal_erasure.erase([erased_id], of_runs=[run], actor=ADMINISTRATOR)

    with pytest.raises(DmwError) as raised:
        await change_sets.change_set(erased_id)
    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await content_module.review_requests.list_for(erased_id) == []
    assert await content_module.review_subjects.find(erased_id) is None
    assert _refs_of(store, erased_id) == set()
    listed = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert [found.change_set_id for found in listed] == [str(kept.change_set_id)]
    assert len(await content_module.review_requests.list_for(kept.change_set_id)) == 1
    assert await content_module.review_subjects.find(kept.change_set_id) is not None
    assert await change_sets.change_set_head(kept.change_set_id) is not None


@pytest.mark.asyncio
async def test_a_change_set_reopened_since_it_was_listed_is_kept_whole(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await _corpus(content_module)
    record = await _proposal(content_module, collection_id, run)
    [listed] = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert listed.keeps == ()
    await content_module.change_sets.reopen_change_set(
        record.change_set_id, actor=PROPOSER, reason="Still needed"
    )
    store = _store(content_settings, collection_id)
    refs_before = _refs_of(store, record.change_set_id)

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert (raised.value.details or {}).get("keeps") == [ChangeSetKeep.STATE.value]
    reopened = await content_module.change_sets.change_set(record.change_set_id)
    assert reopened.state is ChangeSetState.OPEN
    assert reopened.erasing is None
    assert _refs_of(store, record.change_set_id) == refs_before


@pytest.mark.asyncio
async def test_a_comment_written_since_it_was_listed_keeps_it_and_it_can_still_reopen(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run = ThreadId.generate()
    collection_id = await _corpus(content_module)
    record = await _proposal(content_module, collection_id, run)
    [listed] = await content_module.run_proposal_erasure.change_sets_of_runs([run])
    assert listed.keeps == ()
    await content_records.comments.insert(_comment(record.change_set_id))

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert (raised.value.details or {}).get("keeps") == [ChangeSetKeep.DISCUSSED.value]
    reopened = await content_module.change_sets.reopen_change_set(
        record.change_set_id, actor=PROPOSER, reason="Still needed"
    )
    assert reopened.state is ChangeSetState.OPEN


@pytest.mark.asyncio
async def test_a_merged_change_set_is_never_erased(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    run = ThreadId.generate()
    collection_id = await _corpus(content_module)
    record = await _proposal(content_module, collection_id, run, scrapped=False)
    head = await content_module.change_sets.change_set_head(record.change_set_id)
    assert head is not None
    await content_module.change_sets.merge_change_set(
        record.change_set_id, reviewed_head=head, actor=CURATOR, reason="Fine"
    )
    store = _store(content_settings, collection_id)

    with pytest.raises(DmwError) as raised:
        await content_module.run_proposal_erasure.erase(
            [record.change_set_id], of_runs=[run], actor=ADMINISTRATOR
        )

    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    merged = await content_module.change_sets.change_set(record.change_set_id)
    assert merged.state is ChangeSetState.MERGED
    assert merged.erasing is None
    assert (
        store.read_reference(
            change_set_archive_reference(record.change_set_id, ChangeSetArchiveOutcome.MERGED)
        )
        == head
    )


@pytest.mark.asyncio
async def test_a_change_set_being_erased_takes_no_transition_and_the_next_call_finishes_it(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    content_settings: ContentSettings,
) -> None:
    """A stop after the marker and the refs, before the record went (design note, A2, A9)."""
    run = ThreadId.generate()
    collection_id = await _corpus(content_module)
    record = await _proposal(content_module, collection_id, run)
    store = _store(content_settings, collection_id)
    marked = replace(
        record,
        erasing=ChangeSetErasure(by=ADMINISTRATOR, at=datetime.now(UTC)),
        revision=record.revision + 1,
    )
    await content_records.change_sets.replace(marked)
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
    assert _refs_of(store, record.change_set_id) == set()
