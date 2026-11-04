"""Fictional change sets that Runs proposed, for the tests of their erasure (module B,
`run_proposal_erasure.py`): content records in memory, repositories in a temporary directory."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.content.public.reviews import Comment, CommentId, DiscussionSubject, SubjectKind
from dmw.content.public.versioning import (
    ChangeSetErasure,
    ChangeSetOrigin,
    CommitDescription,
    RepositoryPath,
    WriteFile,
)
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import ThreadEntryRef
from tests.content.fictional_corpora import FLAT_SEGMENTATION
from tests.content.support import version_store_provider

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.ids import ChangeSetId, CollectionId, ThreadId
    from tests.content.in_memory_records import InMemoryContentRecords

PROPOSER: Final = UserId.generate()
CURATOR: Final = UserId.generate()
ADMINISTRATOR: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
LABELS: Final = RepositoryPath("labels/fictional-labels.json")


async def corpus(content_module: ContentModule) -> CollectionId:
    created = await content_module.corpora.create_corpus(
        project_id=PROJECT, name="Fictional notes", segmentation=FLAT_SEGMENTATION, actor=PROPOSER
    )
    return created.record.collection_id


async def proposal(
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


def comment(change_set_id: ChangeSetId, *, about_it: bool = False) -> Comment:
    """A comment written in the change set's review on an item, or one about the change set
    itself, written outside any review (Sol r1 S2)."""
    return Comment(
        comment_id=CommentId.generate(),
        project_id=PROJECT,
        subject=DiscussionSubject(kind=SubjectKind.CHANGE_SET, value=str(change_set_id))
        if about_it
        else DiscussionSubject(kind=SubjectKind.ITEM, value=str(ItemId.generate())),
        issue_id=None,
        at_version=None,
        change_set_id=None if about_it else change_set_id,
        author=CURATOR,
        at=datetime.now(UTC),
        body="A fictional remark.",
    )


async def marked_as_a_stopped_erasure_left_it(
    records: InMemoryContentRecords, record: ChangeSetRecord
) -> ChangeSetRecord:
    """The record with an erasure's marker, as a call that stopped after writing it left it."""
    marked = replace(
        record,
        erasing=ChangeSetErasure(by=ADMINISTRATOR, at=datetime.now(UTC)),
        revision=record.revision + 1,
    )
    await records.change_sets.replace(marked)
    return marked


def store_of(content_settings: ContentSettings, collection_id: CollectionId) -> VersionStore:
    return version_store_provider(content_settings.repositories_root_directory).open(collection_id)


def refs_of(store: VersionStore, change_set_id: ChangeSetId) -> set[str]:
    return {str(name) for name in store.list_references("refs/") if str(change_set_id) in str(name)}
