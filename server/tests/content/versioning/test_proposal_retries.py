"""Proposal retry keys survive races and interrupted Git/record writes. Fictional only."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import PromptContent
from dmw.content.public.project import CreateItem, NothingToChange
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets.proposal_retries import scrap_unchanged
from dmw.content.versioning.pygit2_store import Pygit2VersionStore
from dmw.content.versioning.repository_layout import repository_directory
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.versioning.ports import ReferenceUpdate
    from dmw.kernel.config import ContentSettings
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio


async def test_retry_returns_the_original_even_after_closing(
    content_module: ContentModule,
) -> None:
    changes = content_module.project_change_sets
    project, actor = ProjectId.generate(), UserId.generate()
    propose = partial(
        changes.propose_change_set,
        project_id=project,
        title="Fictional proposal",
        actor=actor,
        client_key="capture",
        admit_pins=admit_any_pins,
    )
    edits = [CreateItem(PromptContent(kind="prompt", name="First", text="Fictional"))]
    first = await propose(edits=edits)
    again = await propose(edits=edits)
    assert again == first
    await content_module.change_sets.scrap_change_set(
        first.record.change_set_id, actor=actor, reason="Fictional close"
    )
    closed = await propose(edits=edits)
    assert closed.record.change_set_id == first.record.change_set_id
    assert closed.record.state.value == "scrapped"
    assert len(await changes.list_change_sets(project, state=None, limit=50)) == 1
    other_actor = await changes.propose_change_set(
        project_id=project,
        title="Other caller",
        actor=UserId.generate(),
        client_key="capture",
        edits=edits,
        admit_pins=admit_any_pins,
    )
    other_project = await changes.propose_change_set(
        project_id=ProjectId.generate(),
        title="Other project",
        actor=actor,
        client_key="capture",
        edits=edits,
        admit_pins=admit_any_pins,
    )
    assert (
        len(
            {
                first.record.change_set_id,
                other_actor.record.change_set_id,
                other_project.record.change_set_id,
            }
        )
        == 3
    )


async def test_concurrent_retries_open_one_change_set(content_module: ContentModule) -> None:
    project, actor = ProjectId.generate(), UserId.generate()
    await content_module.project_content.open_project_content(project, actor)

    async def propose() -> str:
        view = await content_module.project_change_sets.propose_change_set(
            project_id=project,
            actor=actor,
            title="Concurrent proposal",
            client_key="capture",
            edits=[CreateItem(PromptContent(kind="prompt", name="Only once", text="Fictional"))],
            admit_pins=admit_any_pins,
        )
        assert len(view.diff.items) == 1
        return str(view.record.change_set_id)

    assert len(set(await asyncio.gather(propose(), propose()))) == 1
    assert (
        len(
            await content_module.project_change_sets.list_change_sets(project, state=None, limit=50)
        )
        == 1
    )


async def test_a_retry_meeting_the_first_call_s_branch_lock_returns_its_commit(
    content_module: ContentModule,
    content_settings: ContentSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec: content.md D-11: concurrent proposals with one client key open one change set,
    and Git admits one initial commit. A retry whose commit meets the branch lock of the
    first call, which commits the same proposal while the head is still the base, returns
    the change set with that call's commit and adds none of its own."""
    project, actor = ProjectId.generate(), UserId.generate()
    collection = await content_module.project_content.open_project_content(project, actor)
    repository = repository_directory(
        content_settings.repositories_root_directory, collection.collection_id
    )
    update_references = Pygit2VersionStore.update_references
    first_call: list[ReferenceUpdate] = []

    def first_call_holds_the_lock(
        store: Pygit2VersionStore, updates: Sequence[ReferenceUpdate]
    ) -> None:
        commit = updates[0]
        lock = repository / f"{commit.name.text}.lock"
        if commit.name.text.startswith("refs/heads/change-sets/") and commit.expected is not None:
            if not first_call:  # It plans the same commit and holds the lock to make it.
                first_call.append(commit)
                lock.touch(exist_ok=False)
            elif lock.exists():  # Its commit lands; it lets go of the lock.
                lock.unlink()
                update_references(store, first_call)
        update_references(store, updates)

    monkeypatch.setattr(Pygit2VersionStore, "update_references", first_call_holds_the_lock)
    retry = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        actor=actor,
        title="Concurrent proposal",
        client_key="capture",
        edits=[CreateItem(PromptContent(kind="prompt", name="Only once", text="Fictional"))],
        admit_pins=admit_any_pins,
    )

    (first_commit,) = first_call
    assert retry.diff.head == first_commit.new
    assert len(retry.diff.items) == 1
    assert retry.record.proposal_ready
    assert retry.check_run is not None
    listed = await content_module.project_change_sets.list_change_sets(
        project, state=None, limit=50
    )
    assert [record.change_set_id for record in listed] == [retry.record.change_set_id]


async def test_retry_recovers_after_record_branch_and_commit_writes(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project, actor = ProjectId.generate(), UserId.generate()
    await content_module.project_content.open_project_content(project, actor)

    # Interrupt immediately after the reservation; no branch exists yet.
    async def interrupted(*_arguments: object) -> None:
        message = "Fictional interruption"
        raise RuntimeError(message)

    changes = content_module.project_change_sets
    propose = partial(
        changes.propose_change_set,
        project_id=project,
        actor=actor,
        title="Recover",
        client_key="capture",
        admit_pins=admit_any_pins,
    )
    edits = [CreateItem(PromptContent(kind="prompt", name="Recovered", text="Fictional"))]
    with monkeypatch.context() as patch:
        patch.setattr(
            "dmw.content.services.change_sets.proposal_retries.ensure_proposal_branch", interrupted
        )
        with pytest.raises(RuntimeError, match="Fictional interruption"):
            await propose(edits=edits)
    (reserved,) = content_records.change_sets.records.values()
    # Interrupt after the initial Git commit, before checks. Repeating must not create
    # another generated item, commit or change set.
    with monkeypatch.context() as patch:
        patch.setattr(type(changes), "run_checks", interrupted)
        with pytest.raises(RuntimeError, match="Fictional interruption"):
            await propose(edits=edits)
    first = await changes.change_set_view(reserved.change_set_id)
    assert first.check_run is None
    recovered = await propose(edits=edits)
    assert recovered.record.change_set_id == reserved.change_set_id
    assert recovered.diff.head == first.diff.head
    assert len(recovered.diff.items) == 1
    assert recovered.check_run is not None


async def test_a_resumed_proposal_keys_its_own_commit_not_a_later_one(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: final re-review of the seed format: a proposal stops after its initial commit;
    someone commits on it; the retry completes it. The key keeps the proposal's own head."""
    project, actor = ProjectId.generate(), UserId.generate()
    await content_module.project_content.open_project_content(project, actor)

    async def interrupted(*_arguments: object) -> None:
        message = "Fictional interruption"
        raise RuntimeError(message)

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
        patch.setattr(type(changes), "run_checks", interrupted)
        with pytest.raises(RuntimeError, match="Fictional interruption"):
            await propose()
    (pending,) = await changes.list_change_sets(project, state=None, limit=50)
    own = await changes.change_set_view(pending.change_set_id)
    later = await changes.commit_item_edits(
        pending.change_set_id,
        expected_head=own.diff.head,
        edits=[CreateItem(PromptContent(kind="prompt", name="Someone's", text="Fictional"))],
        actor=UserId.generate(),
        run_checks=False,
        admit_pins=admit_any_pins,
    )

    completed = await propose()

    assert completed.diff.head == later.diff.head
    keyed = completed.record.last_keyed_commit
    assert keyed is not None
    assert keyed.client_key == "capture"
    assert keyed.head == own.diff.head


async def test_a_proposal_without_changes_opens_nothing_with_a_key_or_without(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    # An empty change set never opens, so no key is reserved for one either: nothing waits
    # for a review with nothing in it.
    changes = content_module.project_change_sets
    project, actor = ProjectId.generate(), UserId.generate()
    propose = partial(
        changes.propose, project_id=project, actor=actor, title="Empty", admit_pins=admit_any_pins
    )

    for key in ("empty", "empty", None):
        assert isinstance(await propose(edits=[], client_key=key), NothingToChange)

    assert content_records.change_sets.records == {}
    with pytest.raises(DmwError) as refused:
        await changes.propose_change_set(
            project_id=project, actor=actor, title="Empty", edits=[], admit_pins=admit_any_pins
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_proposal_main_emptied_is_scrapped_only_while_no_one_committed_to_it(
    content_module: ContentModule,
) -> None:
    # Sol S2: closing an empty proposal must never archive a commit someone made to it since.
    actor = UserId.generate()
    proposed = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Fictional prompt",
        edits=[CreateItem(PromptContent(kind="prompt", name="First", text="Fictional"))],
        actor=actor,
        admit_pins=admit_any_pins,
    )
    committed_to = proposed.record
    assert proposed.diff.head != committed_to.base_commit
    empty = await content_module.change_sets.open_change_set(
        collection_id=committed_to.collection_id, title="Fictional empty", actor=actor
    )

    assert not await scrap_unchanged(content_module.change_sets, committed_to, actor)
    assert await scrap_unchanged(content_module.change_sets, empty, actor)

    kept = await content_module.change_sets.change_set(committed_to.change_set_id)
    scrapped = await content_module.change_sets.change_set(empty.change_set_id)
    assert (kept.state, scrapped.state) == (ChangeSetState.OPEN, ChangeSetState.SCRAPPED)
