"""Proposal retry keys survive races and interrupted Git/record writes. Fictional only."""

from __future__ import annotations

import asyncio
import threading
from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest

from dmw.content.domain.change_sets import ChangeSetOrigin, KeyedCommit
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import PromptContent
from dmw.content.public.project import CreateItem, NothingToChange
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets import proposal_retries
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.change_sets.proposal_retries import scrap_unchanged
from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.pygit2_store import Pygit2VersionStore
from dmw.content.versioning.repository_layout import (
    change_set_branch_reference,
    repository_directory,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.content.corpus.test_corpus_segment_changes import ACTOR, PROVENANCE
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content import ContentModule
    from dmw.kernel.config import ContentSettings
    from dmw.kernel.refs import GitObjectId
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
    changes = content_module.project_change_sets
    retry = await changes.propose_change_set(
        project_id=project,
        actor=actor,
        title="Concurrent proposal",
        client_key="capture",
        edits=[CreateItem(PromptContent(kind="prompt", name="Only once", text="Fictional"))],
        admit_pins=admit_any_pins,
    )

    assert retry.diff.head == first_call[0].new
    assert retry.record.proposal_ready
    assert retry.check_run is not None
    assert len(await changes.list_change_sets(project, state=None, limit=50)) == 1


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


@pytest.mark.parametrize("stop", ["before its first commit", "in its checks"])
async def test_a_proposal_not_ready_takes_no_one_else_s_commit(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    stop: str,
) -> None:
    """Spec: D-11 and the final re-review of the seed format (the key keeps the proposal's
    own head), with quality lead S4's fix-1 decision (1 Nov, provisional): a change set whose
    proposal isn't ready takes no commit but the proposal's own first write. A proposal
    stops before its first commit (its item locations come first, D-3) or in its checks;
    someone's commit on it is refused, and the retry finishes it with its own edits and key."""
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
    target, name = (
        (content_records.item_locations, "register")
        if stop == "before its first commit"
        else (type(changes), "run_checks")
    )
    with monkeypatch.context() as patch:
        patch.setattr(target, name, interrupted)
        with pytest.raises(RuntimeError, match="Fictional interruption"):
            await propose()
    (pending,) = await changes.list_change_sets(project, state=None, limit=50)
    with pytest.raises(DmwError) as refused:
        await changes.commit_item_edits(
            pending.change_set_id,
            expected_head=(await changes.change_set_view(pending.change_set_id)).diff.head,
            edits=[CreateItem(PromptContent(kind="prompt", name="Someone's", text="Fictional"))],
            actor=UserId.generate(),
            client_key="someone",
            admit_pins=admit_any_pins,
        )
    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert refused.value.details["proposal_ready"] is False

    own = (await propose()).diff.head
    later = await changes.commit_item_edits(
        pending.change_set_id,
        expected_head=own,
        edits=[CreateItem(PromptContent(kind="prompt", name="Later", text="Fictional"))],
        actor=UserId.generate(),
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    completed = await propose()

    assert completed.record.proposal_ready
    assert completed.diff.head == later.diff.head != own
    assert completed.record.last_keyed_commit == KeyedCommit("capture", own)
    assert len(completed.diff.items) == 2


async def _keyed_proposal(
    content_module: ContentModule, caller: str
) -> Callable[[], Awaitable[object]]:
    """The same keyed proposal, each call: a prompt in project content, or a corpus import."""
    if caller == "project":
        return partial(
            content_module.project_change_sets.propose_change_set,
            project_id=ProjectId.generate(),
            actor=ACTOR,
            title="Keyed",
            client_key="capture",
            edits=[CreateItem(PromptContent(kind="prompt", name="Own", text="Fictional"))],
            admit_pins=admit_any_pins,
        )
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Invented register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    return partial(
        content_module.corpus_change_sets.propose_import,
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(REGISTER_RECORDS, ImportMode.REPLACE_ALL, None),
        title="Invented import",
        actor=ACTOR,
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
        client_key="capture",
    )


@pytest.mark.parametrize("window", ["done", "in Git only"])
@pytest.mark.parametrize("close", ["scrap", "merge"])
@pytest.mark.parametrize("caller", ["project", "corpus"])
async def test_a_retry_never_makes_again_a_branch_closed_while_it_paused(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    *,
    caller: str,
    close: str,
    window: str,
) -> None:
    """Spec: D-5 and D-11: a retry never makes the branch again once scrap or merge closed
    it, and a closed change set takes no commits. A proposal stops after its reservation.
    Retry R1 reads it and pauses just before it makes the branch. Retry R2 makes it (for a
    merge, also its first commit and checks) and stops before readiness. A curator scraps or
    merges it, in Git only or fully. R1 goes on: it makes no branch, commits nothing and keys
    no commit but the one the close archived (round 6 of the proposal lock race review)."""
    propose = await _keyed_proposal(content_module, caller)
    stop = Mock(side_effect=OSError("stop"))
    with monkeypatch.context() as patch:
        patch.setattr(proposal_retries, "ensure_proposal_branch", stop)
        with pytest.raises(OSError, match="stop"):
            await propose()
    (pending,) = content_records.change_sets.records.values()
    branch = change_set_branch_reference(pending.change_set_id)
    loop, r1_paused = asyncio.get_running_loop(), threading.Event()
    closed: list[GitObjectId] = []

    async def made_and_closed() -> GitObjectId:
        with monkeypatch.context() as patch:
            if close == "merge":  # R2 stops before readiness, else before its first commit.
                patch.setattr(proposal_retries, "first_commit_after", stop)
            else:
                patch.setattr(content_records.item_locations, "register", stop)
            with pytest.raises(OSError, match="stop"):
                await propose()
        head = await content_module.change_sets.change_set_head(pending.change_set_id)
        assert head is not None
        with monkeypatch.context() as patch:
            if window == "in Git only":
                patch.setattr(ChangeSetService, "_record", AsyncMock())
            await (
                content_module.change_sets.scrap_change_set(
                    pending.change_set_id, actor=ACTOR, reason="Fictional curator"
                )
                if close == "scrap"
                else content_module.change_sets.merge_change_set(
                    pending.change_set_id, reviewed_head=head, actor=ACTOR, reason="Fictional"
                )
            )
        return head

    update_references = Pygit2VersionStore.update_references

    def paused_before_the_branch(
        store: Pygit2VersionStore, updates: Sequence[ReferenceUpdate]
    ) -> None:
        if ReferenceUpdate(branch, None, pending.base_commit) in updates and not r1_paused.is_set():
            r1_paused.set()  # R2 makes the branch past this point.
            meanwhile = asyncio.run_coroutine_threadsafe(made_and_closed(), loop)
            closed.append(meanwhile.result(timeout=60))
        update_references(store, updates)

    monkeypatch.setattr(Pygit2VersionStore, "update_references", paused_before_the_branch)
    await propose()

    (closed_head,) = closed
    assert await content_module.change_sets.change_set_head(pending.change_set_id) is None
    keyed = (await content_module.change_sets.change_set(pending.change_set_id)).last_keyed_commit
    assert keyed in (None, KeyedCommit("capture", closed_head))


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
