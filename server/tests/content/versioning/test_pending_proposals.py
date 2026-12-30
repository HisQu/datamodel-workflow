"""Spec: content.md D-3 and D-11. A keyed proposal that isn't ready yet belongs to its retry:
another writer's commit is refused before it leaves anything behind, an edit that changes
nothing marks nothing on it, and the change-set lists leave it out until its retry finishes it.
Fictional data only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from dmw.content.domain.change_sets import KeyedCommit
from dmw.content.public.process import PromptContent
from dmw.content.public.project import ChangeSetView, CheckStart, CreateItem, ProcessChecks
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets import project_change_sets, proposal_retries
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.content.corpus.test_keyed_corpus_import import keyed_corpus_import
from tests.content.process.test_library_update_offers import CURATOR_NOTE
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content import ContentModule
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.refs import GitObjectId
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio

EDITOR = UserId.generate()


async def _stopped_in_its_checks(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    project: ProjectId,
) -> tuple[Callable[[], Awaitable[ChangeSetView]], ChangeSetRecord, GitObjectId]:
    """A keyed proposal that made its first commit and stopped before its checks: its retry,
    its pending record and the head its own commit left."""
    actor = UserId.generate()
    await content_module.project_content.open_project_content(project, actor)
    changes = content_module.project_change_sets
    propose = partial(
        changes.propose_change_set,
        project_id=project,
        actor=actor,
        title="Keyed",
        client_key="capture",
        edits=[CreateItem(PromptContent(kind="prompt", name="Own", text="Fictional"))],
        admit_pins=admit_any_pins,
    )
    with monkeypatch.context() as patch:
        patch.setattr(type(changes), "run_checks", Mock(side_effect=OSError("stop")))
        with pytest.raises(OSError, match="stop"):
            await propose()
    (pending,) = [
        record
        for record in content_records.change_sets.records.values()
        if not record.proposal_ready
    ]
    head = await content_module.change_sets.change_set_head(pending.change_set_id)
    assert head is not None
    assert head != pending.base_commit
    return propose, pending, head


async def test_a_refused_commit_on_a_pending_proposal_registers_no_item_location(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-3 writes an item's location before the commit that introduces it; D-11 refuses
    another writer's commit on a proposal not ready yet. The refusal comes first, so the
    location index stays as it was."""
    _, pending, head = await _stopped_in_its_checks(
        content_module, content_records, monkeypatch, ProjectId.generate()
    )
    before = dict(content_records.item_locations.locations)

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            pending.change_set_id,
            expected_head=head,
            edits=[CreateItem(PromptContent(kind="prompt", name="Someone's", text="Fictional"))],
            actor=UserId.generate(),
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert refused.value.details["proposal_ready"] is False
    assert content_records.item_locations.locations == before


async def test_an_edit_that_changes_nothing_marks_no_pending_proposal(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`last_keyed_commit` is set by a keyed proposal once it is ready, and by each keyed
    commit after it. An edit that changes nothing passes D-11's rule but is neither, so it
    marks nothing on a proposal not ready yet; the retry then keys its own commit."""
    propose, pending, head = await _stopped_in_its_checks(
        content_module, content_records, monkeypatch, ProjectId.generate()
    )

    unchanged = await content_module.project_change_sets.commit_item_edits(
        pending.change_set_id,
        expected_head=head,
        edits=[],
        actor=UserId.generate(),
        client_key="someone",
        admit_pins=admit_any_pins,
    )
    completed = await propose()

    assert unchanged.diff.head == head
    assert unchanged.record.last_keyed_commit is None
    assert completed.record.proposal_ready
    assert completed.record.last_keyed_commit == KeyedCommit(
        "capture", head, author=pending.opened_by
    )


async def test_the_change_set_list_leaves_out_a_proposal_until_it_is_ready(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A proposal not ready yet takes no review and no commit but its own (D-11), so no list
    offers it; the limit counts the change sets listed. Once its retry finishes it, it is
    listed like any other."""
    project = ProjectId.generate()
    changes = content_module.project_change_sets
    earlier = await changes.propose_change_set(
        project_id=project,
        actor=UserId.generate(),
        title="Earlier",
        edits=[CreateItem(PromptContent(kind="prompt", name="Earlier", text="Fictional"))],
        admit_pins=admit_any_pins,
    )
    propose, pending, _ = await _stopped_in_its_checks(
        content_module, content_records, monkeypatch, project
    )
    listed = partial(changes.list_change_sets, project)

    for state in (None, ChangeSetState.OPEN):
        assert [record.change_set_id for record in await listed(state=state, limit=1)] == [
            earlier.record.change_set_id
        ]
    await propose()
    assert [record.change_set_id for record in await listed(state=None, limit=50)] == [
        pending.change_set_id,
        earlier.record.change_set_id,
    ]


async def test_the_corpus_change_set_list_leaves_out_an_import_until_it_is_ready(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same for a corpus: a keyed import that stopped before its commit is not listed
    until its retry commits it."""
    propose = await keyed_corpus_import(content_module)
    with monkeypatch.context() as patch:
        patch.setattr(proposal_retries, "commit_on_branch", Mock(side_effect=OSError("stop")))
        with pytest.raises(OSError, match="stop"):
            await propose()
    (pending,) = content_records.change_sets.records.values()
    corpus = content_records.collections.records[pending.collection_id]
    listed = partial(
        content_module.corpus_change_sets.list_for_project, corpus.project_id, limit=50
    )

    assert await listed(state=None) == []
    assert await listed(state=ChangeSetState.OPEN) == []
    await propose()
    assert [record.change_set_id for record in await listed(state=None)] == [pending.change_set_id]


@pytest.mark.parametrize("stop", ["run_checks", "_run_conflict_check", "complete_proposal"])
async def test_a_retry_checks_as_it_asks_only_a_head_not_checked_in_full(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    stop: str,
) -> None:
    """D-13 with ADR-0037, amendment 4: a domain change proposed with every process check, then
    retried without: checked anew as the retry asks, or, holding both checks, kept. Asked for
    again, in any project, its head is checked no less than its latest run was."""
    changes = content_module.project_change_sets
    project = ProjectId.generate()
    await content_module.project_content.open_project_content(project, EDITOR)
    propose = partial(
        changes.propose,
        project_id=project,
        actor=EDITOR,
        title="Keyed",
        client_key="load",
        edits=[CreateItem(CURATOR_NOTE)],
        admit_pins=admit_any_pins,
    )
    owner = project_change_sets if stop == "complete_proposal" else type(changes)
    with monkeypatch.context() as patch:
        patch.setattr(owner, stop, Mock(side_effect=OSError("stop")))
        with pytest.raises(OSError, match="stop"):
            await propose(process_checks=ProcessChecks.ALWAYS)
    before = [*content_records.check_runs.runs, *content_records.conflict_checks.runs]
    kept = stop == "complete_proposal"

    answered = await propose(process_checks=ProcessChecks.OMITTED)

    assert isinstance(answered, ChangeSetView)
    run = answered.check_run
    assert run is not None
    assert (run.process_report is not None) is kept
    conflicts = content_records.conflict_checks
    conflict_check = await conflicts.latest_for(run.change_set_id, run.version.commit)
    assert conflict_check is not None
    assert [run in before, conflict_check in before] == [kept, kept]
    again = await changes.run_checks(run.change_set_id, CheckStart.REQUESTED)
    assert again is not None
    assert (again.process_report is not None) is kept
