"""Spec (package follow-path; ADR-0037 Amendment 3: what a person changes is reviewed): a newer
library release withdraws the offers older releases left waiting, but never one a person has
committed to, also when the commit lands while the installation withdraws it
(`SystemChanges.withdraw` reads the head before its authors and scraps that head only), and
never one Git merged before a stop (`merged_in_git`); one a stop cut right after its
reservation, before its branch, gets the branch at its base and is withdrawn. The DMW
library's updates and the upstream follow share this withdrawal. A stopped offer's checks
are finished while it is open, never once it closed (#329). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import CheckedGraph, CreateItem, OntologyModuleContent
from dmw.content.public.versioning import ChangeSetEvent, ChangeSetState
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.services.process.library_updates import LibraryUpdate
from dmw.kernel.ids import UserId
from tests.content.fictional_definitions import LABELS
from tests.content.process.test_library_update_basis import (
    INSTALLATION,
    TERMS,
    _keep_current,
    _pinning,
)
from tests.content.process.test_project_libraries import fictional_library, merged
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.kernel.ids import ChangeSetId, ProjectId
    from tests.content.in_memory_records import InMemoryContentRecords

pytestmark = pytest.mark.asyncio

PERSON: Final = UserId.generate()
CURATOR_NOTE: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional curator's note",
    turtle=(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "<https://example.invalid/fictional/notes#Ledger> a owl:Class .\n"
    ),
    graph=CheckedGraph.MODEL,
)


async def _waiting_offer(content: ContentModule) -> tuple[ProjectId, ProjectId, ChangeSetId]:
    """A project whose library offer waits for its curators."""
    library, _first, _step, _flow = await fictional_library(content)
    project = await _pinning(content, library)
    await merged(content, library, [CreateItem(TERMS), CreateItem(LABELS)])
    assert await _keep_current(content, project, library) is LibraryUpdate.WAITING
    offer = await content.library_updates.waiting_update(project, library)
    assert offer is not None
    return project, library, offer


async def _a_person_commits(content: ContentModule, offer: ChangeSetId) -> None:
    view = await content.project_change_sets.change_set_view(offer)
    await content.project_change_sets.commit_item_edits(
        offer,
        expected_head=view.diff.head,
        edits=[CreateItem(CURATOR_NOTE)],
        actor=PERSON,
        admit_pins=admit_any_pins,
    )


async def test_an_offer_a_person_committed_to_is_not_withdrawn_by_a_newer_release(
    content_module: ContentModule,
) -> None:
    project, library, offer = await _waiting_offer(content_module)
    await _a_person_commits(content_module, offer)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])

    await _keep_current(content_module, project, library)

    assert (await content_module.change_sets.change_set(offer)).open_for_commits


async def test_a_commit_while_the_installation_withdraws_keeps_the_offer(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, library, offer = await _waiting_offer(content_module)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])
    authors = ProjectChangeSetService.authors

    async def a_commit_lands_after(
        self: ProjectChangeSetService, change_set_id: ChangeSetId
    ) -> frozenset[UserId]:
        found = await authors(self, change_set_id)
        if change_set_id == offer and found == {INSTALLATION}:
            await _a_person_commits(content_module, offer)
        return found

    monkeypatch.setattr(ProjectChangeSetService, "authors", a_commit_lands_after)

    await _keep_current(content_module, project, library)

    assert (await content_module.change_sets.change_set(offer)).open_for_commits


async def test_a_commit_just_before_the_scraps_git_step_keeps_the_offer_and_the_pass(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The review accepted the head the installation read; a person's commit lands before
    Git closes the branch, which refuses: the offer stays theirs and the update goes on."""
    project, library, offer = await _waiting_offer(content_module)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])
    scrap = ChangeSetService.scrap_change_set

    async def a_commit_lands_first(
        self: ChangeSetService, change_set_id: ChangeSetId, **kwargs: object
    ) -> object:
        if change_set_id == offer:
            await _a_person_commits(content_module, offer)
        return await scrap(self, change_set_id, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(ChangeSetService, "scrap_change_set", a_commit_lands_first)

    await _keep_current(content_module, project, library)

    assert (await content_module.change_sets.change_set(offer)).open_for_commits


class _Stopped(BaseException):
    """The server stopped between two writes."""


async def test_an_offer_a_stop_cut_before_its_branch_is_withdrawn_by_a_newer_release(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    library, _first, _step, _flow = await fictional_library(content_module)
    project = await _pinning(content_module, library)
    await merged(content_module, library, [CreateItem(TERMS), CreateItem(LABELS)])
    insert = content_records.change_sets.insert

    async def reserved_then_stopped(record: ChangeSetRecord) -> None:
        await insert(record)
        raise _Stopped

    with monkeypatch.context() as stopped:  # the offer's record stands; its branch does not
        stopped.setattr(content_records.change_sets, "insert", reserved_then_stopped)
        with pytest.raises(_Stopped):
            await _keep_current(content_module, project, library)
    (older,) = await content_module.project_change_sets.list_change_sets(
        project, state=ChangeSetState.OPEN, limit=50, with_pending_proposals=True
    )
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])
    await _keep_current(content_module, project, library)
    record = await content_module.change_sets.change_set(older.change_set_id)
    assert record.state is ChangeSetState.SCRAPPED, "a newer release withdraws it"


async def test_an_older_offer_git_merged_before_a_stop_is_not_scrapped(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    library, _first, _step, _flow = await fictional_library(content_module)
    project = await _pinning(content_module, library)
    await merged(content_module, library, [CreateItem(TERMS)])  # the basis alone: it merges
    with monkeypatch.context() as stopped:  # Git merged it; its record was not written
        stopped.setattr(ChangeSetService, "_record", _stop_after_git)
        with pytest.raises(_Stopped):
            await _keep_current(content_module, project, library)
    (older,) = await _open_offers(content_module, project)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])

    await _keep_current(content_module, project, library)

    record = await content_module.change_sets.change_set(older)
    assert record.state is not ChangeSetState.SCRAPPED, "a merge Git made is never a scrap"


async def _stop_after_git(self: ChangeSetService, *args: object, **kwargs: object) -> object:
    if args and args[1] is ChangeSetEvent.MERGE:
        raise _Stopped
    return await _RECORD(self, *args, **kwargs)  # type: ignore[arg-type]


_RECORD: Final = ChangeSetService._record  # noqa: SLF001 - the write a stop cuts before


async def _open_offers(content: ContentModule, project: ProjectId) -> list[ChangeSetId]:
    listed = await content.project_change_sets.list_change_sets(
        project, state=ChangeSetState.OPEN, limit=50
    )
    return [record.change_set_id for record in listed if record.opened_by == INSTALLATION]


async def _stop_once(*_args: object, **_kwargs: object) -> None:
    raise _Stopped


async def _stopped_offer(
    content: ContentModule, monkeypatch: pytest.MonkeyPatch, at: str
) -> tuple[ProjectId, ProjectId, ChangeSetRecord]:
    """A keyed offer of a library update that a stop cut at `at`: before its checks, or
    between its check run and its conflict check."""
    library, _first, _step, _flow = await fictional_library(content)
    project = await _pinning(content, library)
    await merged(content, library, [CreateItem(TERMS), CreateItem(LABELS)])
    with monkeypatch.context() as stopped:
        stopped.setattr(ProjectChangeSetService, at, _stop_once)
        with pytest.raises(_Stopped):
            await _keep_current(content, project, library)
    (offer,) = await content.project_change_sets.list_change_sets(
        project, state=ChangeSetState.OPEN, limit=50, with_pending_proposals=True
    )
    return project, library, offer


@pytest.mark.parametrize("scrapped", [False, True], ids=["open", "scrapped"])
@pytest.mark.parametrize("at", ["run_checks", "_run_conflict_check"], ids=["unchecked", "half"])
async def test_a_stopped_offer_is_checked_in_full_when_its_key_is_asked_again_while_open(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    at: str,
    *,
    scrapped: bool,
) -> None:
    """Module B's resume (`CheckStart.RESUME`, #329): asking the key again checks a head that
    lacks its check run or conflict check while the offer is open; once scrapped, its findings
    stay as they closed. Stand-in: the stop, raised between two writes."""
    project, _library, offer = await _stopped_offer(content_module, monkeypatch, at)
    change_set = offer.change_set_id
    head = (await content_module.project_change_sets.change_set_view(change_set)).diff.head
    closed = await content_records.check_runs.latest_for(change_set, head)
    if scrapped:
        await content_module.change_sets.scrap_change_set(
            change_set, actor=PERSON, reason="Fictional."
        )

    await content_module.project_change_sets.propose(
        project_id=project,
        title="Fictional.",
        edits=[CreateItem(CURATOR_NOTE)],
        actor=INSTALLATION,
        client_key=offer.client_key,
        admit_pins=admit_any_pins,
    )

    conflict_check = await content_records.conflict_checks.latest_for(change_set, head)
    assert (conflict_check is None) is scrapped
    if scrapped:
        assert await content_records.check_runs.latest_for(change_set, head) == closed
