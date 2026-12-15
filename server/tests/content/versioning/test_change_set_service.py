"""Change sets through the service: the state machine, recorded history, and a record that
lags behind Git being completed instead of left half done."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.versioning import (
    ChangeSetEvent,
    ChangeSetState,
    CommitDescription,
    RepositoryPath,
    WriteFile,
)
from dmw.content.versioning.branch_operations import merge_change_set_branch
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.content.fictional_corpora import FLAT_SEGMENTATION
from tests.content.support import version_store_provider

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.refs import GitObjectId

PROPOSER = UserId.generate()
CURATOR = UserId.generate()
LABELS = RepositoryPath("labels/fictional-labels.json")


async def _change_set_with_one_commit(
    content_module: ContentModule,
) -> tuple[ChangeSetRecord, GitObjectId]:
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional notes",
        segmentation=FLAT_SEGMENTATION,
        actor=PROPOSER,
    )
    change_sets = content_module.change_sets
    record = await change_sets.open_change_set(
        collection_id=corpus.record.collection_id, title="Add labels", actor=PROPOSER
    )
    head = await change_sets.commit_to_change_set(
        record.change_set_id,
        expected_head=record.base_commit,
        changes=[WriteFile(LABELS, b'["fictional-label"]\n')],
        description=CommitDescription(message="Add a label list", author=PROPOSER),
    )
    return record, head


@pytest.mark.asyncio
async def test_a_revision_after_a_send_back_is_in_review_again_by_its_author(
    content_module: ContentModule,
) -> None:
    record, head = await _change_set_with_one_commit(content_module)
    change_sets = content_module.change_sets
    change_set_id = record.change_set_id

    await change_sets.send_back_change_set(
        change_set_id, reviewed_head=head, actor=CURATOR, reason="Name it better"
    )
    reworked_head = await change_sets.commit_to_change_set(
        change_set_id,
        expected_head=head,
        changes=[WriteFile(LABELS, b'["better-fictional-label"]\n')],
        description=CommitDescription(message="Rename the label", author=PROPOSER),
    )
    # No hand-in by a person: the revision resubmitted it, so an explicit resubmit changes nothing.
    await change_sets.resubmit_change_set(change_set_id, actor=CURATOR, reason="Again")
    merged = await change_sets.merge_change_set(
        change_set_id, reviewed_head=reworked_head, actor=CURATOR, reason="Looks right"
    )

    assert merged.state is ChangeSetState.MERGED
    assert merged.merge is not None
    assert merged.merge.change_set_head == reworked_head
    assert [(entry.event, entry.actor, entry.reason) for entry in merged.history] == [
        (ChangeSetEvent.SEND_BACK, CURATOR, "Name it better"),
        (ChangeSetEvent.RESUBMIT, PROPOSER, "Revised after it was sent back."),
        (ChangeSetEvent.MERGE, CURATOR, "Looks right"),
    ]
    assert await change_sets.change_set_head(change_set_id) is None
    versions = await content_module.collection_versions.list_versions(record.collection_id, limit=5)
    assert versions[0].reference.commit == merged.merge.merge_commit


@pytest.mark.asyncio
async def test_a_merged_change_set_is_final(content_module: ContentModule) -> None:
    record, head = await _change_set_with_one_commit(content_module)
    change_sets = content_module.change_sets
    await change_sets.merge_change_set(
        record.change_set_id, reviewed_head=head, actor=CURATOR, reason="Fine"
    )

    with pytest.raises(IllegalStateTransitionError):
        await change_sets.scrap_change_set(record.change_set_id, actor=CURATOR, reason="Late")
    with pytest.raises(DmwError) as raised:
        await change_sets.commit_to_change_set(
            record.change_set_id,
            expected_head=head,
            changes=[WriteFile(LABELS, b"[]\n")],
            description=CommitDescription(message="Late edit", author=PROPOSER),
        )
    assert raised.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    again = await change_sets.merge_change_set(
        record.change_set_id, reviewed_head=head, actor=CURATOR, reason="Twice"
    )
    assert len(again.history) == 1, "repeating a finished merge changes nothing"


@pytest.mark.asyncio
async def test_scrapped_change_set_reopens_with_its_commits(content_module: ContentModule) -> None:
    record, head = await _change_set_with_one_commit(content_module)
    change_sets = content_module.change_sets

    scrapped = await change_sets.scrap_change_set(
        record.change_set_id, actor=CURATOR, reason="Outdated"
    )
    assert scrapped.state is ChangeSetState.SCRAPPED
    assert await change_sets.change_set_head(record.change_set_id) is None
    with pytest.raises(IllegalStateTransitionError):
        await change_sets.merge_change_set(
            record.change_set_id, reviewed_head=head, actor=CURATOR, reason="No"
        )

    reopened = await change_sets.reopen_change_set(
        record.change_set_id, actor=PROPOSER, reason="Still needed"
    )
    assert reopened.state is ChangeSetState.OPEN
    assert await change_sets.change_set_head(record.change_set_id) == head


@pytest.mark.asyncio
async def test_merge_that_git_finished_but_the_record_missed_is_completed(
    content_module: ContentModule, content_settings: ContentSettings
) -> None:
    record, head = await _change_set_with_one_commit(content_module)
    # The server stopped after the Git merge and before the record was written.
    store = version_store_provider(content_settings.repositories_root_directory).open(
        record.collection_id
    )
    main = branch_reference(content_settings.main_branch_name)
    merged_in_git = merge_change_set_branch(
        store,
        change_set_id=record.change_set_id,
        target_branch=main,
        expected_change_set_head=head,
        expected_target_head=store.read_reference(main),
        description=CommitDescription(message="Merge", author=CURATOR),
    )

    completed = await content_module.change_sets.merge_change_set(
        record.change_set_id, reviewed_head=head, actor=CURATOR, reason="Retry after restart"
    )

    assert completed.state is ChangeSetState.MERGED
    assert completed.merge is not None
    assert completed.merge.merge_commit == merged_in_git.merge_commit
    assert store.read_reference(branch_reference(content_settings.main_branch_name)) == (
        merged_in_git.merge_commit
    ), "no second merge commit"
