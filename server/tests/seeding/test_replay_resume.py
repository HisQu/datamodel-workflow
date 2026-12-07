"""Spec: seed-format retry safety: an unfinished replay resumes its remaining recorded
revisions and terminal state before importing historical reviews; a replay someone
committed to after its last write is left as it is and reported. Fictional data only.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal, NoReturn

import pytest

from dmw.content.public.project import ReplaceItem, read_item_file
from dmw.content.services.change_sets import project_change_sets
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.services.change_sets.proposal_retries import complete_proposal
from dmw.kernel.json_forms import readable_json_text
from dmw.kernel.refs import VersionRef
from dmw.seeding import DmwApiClient, change_set_replay
from dmw.seeding.change_set_history import ChangeSetHistory, HistorySource
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.saved_run_seeding import replay_history
from dmw.seeding.saved_runs import (
    ReplayedChangeSet,
    ReplayedItem,
    ReplayedRevision,
    recorded_change_set,
)
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)
from tests.support import admit_any_pins, at

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.public.project import CheckRun, ItemFile
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId

_ITEM = read_item_file(
    (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
)


_OWN_ITEM = "01a00000-0000-7000-8000-00000000f0a1"
"""The fixture item's content under an ID of its own, for a project of its own."""


def _named_file(item_id: str, name: str) -> str:
    """The fixture item's file as item `item_id`, named `name`."""
    stored = json.loads(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    content = {**stored["content"], "name": name}
    return readable_json_text({**stored, "item_id": item_id, "content": content})


def _own_change_set(
    number: int, operation: Literal["create", "replace"], name: str
) -> ReplayedChangeSet:
    """A recorded change set that names the item `_OWN_ITEM` `name`."""
    return ReplayedChangeSet(
        recorded_change_set_id=f"01a00000-0000-7000-8000-00000000e00{number}",
        title=f"The fictional item named {name}",
        merged=True,
        merge_reason="A fictional curator merged it.",
        items=(
            ReplayedItem(
                kind="artifact",
                item_id=_OWN_ITEM,
                operation=operation,
                file=_named_file(_OWN_ITEM, name),
            ),
        ),
    )


def _create(item: ItemFile, name: str) -> JsonValue:
    content = item.content.model_copy(update={"name": name})
    return {
        "operation": "create",
        "item_id": str(item.item_id),
        "content": content.model_dump(mode="json"),
    }


def _rename(api: DmwApiClient, project_id: str, change_set_id: str, head: str, name: str) -> str:
    """Commit a new name for the fixture item on the open change set; the new head."""
    (entry,) = [e for e in api.items(project_id, head) if e.item_id == str(_ITEM.item_id)]
    content = _ITEM.content.model_copy(update={"name": name})
    edit: JsonValue = {
        "operation": "replace",
        "item_id": str(_ITEM.item_id),
        "content": content.model_dump(mode="json"),
        "based_on": entry.reference.split("@", 1)[1],
    }
    return api.commit_item_edits(change_set_id, head, [edit]).head


def _two_revision_history(api: DmwApiClient, *, merged: bool = True) -> ChangeSetHistory:
    """A change set whose Thread saw a first head before the final one; merged, or open."""
    project = api.create_project("Fictional source").id
    proposed = api.propose_change_set(
        project, "Completed reviewed fixture", [_create(_ITEM, "First")]
    )
    source_id = proposed.change_set.change_set_id
    final = _rename(api, project, source_id, proposed.head, "Final")
    if merged:
        api.merge(source_id, final, "The final recorded content was checked.")
    recorded = recorded_change_set(api, source_id, (proposed.head,))
    assert len(recorded.revisions) == 2
    return ChangeSetHistory(
        format="dmw-change-set-history/1",
        change_sets=(recorded,),
        exported_from=HistorySource(
            project="Fictional source", model_version=api.project_content(project).latest_version
        ),
    )


def _interrupted_replay(
    api: DmwApiClient, project_id: str, history: ChangeSetHistory, monkeypatch: pytest.MonkeyPatch
) -> str:
    """Replay `history` until its first revision is proposed, as a stopped seeding leaves
    it; the replay's change set ID."""

    def stopped(*_arguments: object, **_keywords: object) -> NoReturn:
        message = "Seeding stopped here."
        raise SeedingFailedError(message)

    with monkeypatch.context() as patched:
        patched.setattr(DmwApiClient, "commit_item_edits", stopped)
        with pytest.raises(SeedingFailedError):
            replay_history(api, project_id, history)
    (pending,) = api.change_sets(project_id, state="open")
    return pending.change_set_id


@pytest.mark.mongo_integration
def test_an_interrupted_replay_resumes_recorded_revisions_before_merging(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional resumed target").id
        pending_id = _interrupted_replay(other, target_project, history, monkeypatch)
        report = replay_history(other, target_project, history)
        assert report.edited_replays_left == ()
        (merged,) = other.change_sets(target_project, state="merged")
        assert merged.change_set_id == pending_id
        reference = other.item_reference(target_project, str(_ITEM.item_id))
        assert reference is not None
        assert other.item_file(reference).decode() == recorded.revisions[-1].items[0].file
        version = other.project_content(target_project).latest_version
        assert replay_history(other, target_project, history).change_sets_replayed == 0
        assert other.project_content(target_project).latest_version == version


@pytest.mark.mongo_integration
def test_an_open_replay_edited_after_seeding_is_left_as_it_is_and_reported(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: review of 60ad91b5: reseeding never commits a curator's edits back to the
    recorded bytes; it leaves the proposal and says so."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional edited target").id
        pending_id = _interrupted_replay(other, target_project, history, monkeypatch)
        head = other.review(pending_id).review.head
        edited = _rename(other, target_project, pending_id, head, "A curator's name")
        report = replay_history(other, target_project, history)
        assert report.edited_replays_left == (recorded.replay_title,)
        assert report.change_sets_replayed == 0
        (still_open,) = other.change_sets(target_project, state="open")
        assert still_open.change_set_id == pending_id
        assert other.review(pending_id).review.head == edited
        assert other.change_sets(target_project, state="merged") == []


@pytest.mark.mongo_integration
@pytest.mark.parametrize("afterwards", ["untouched", "reverted"])
def test_a_completed_open_replay_is_never_replayed_again(
    client: TestClient, tmp_path: Path, *, afterwards: str
) -> None:
    """Spec: second review of the seed format: files cannot tell an interruption from a
    later edit. A completed open replay is left at its head, and one a person reverted to
    an earlier recorded revision is reported, not written forward again."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api, merged=False)
    (recorded,) = history.change_sets
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional completed target").id
        assert replay_history(other, target_project, history).change_sets_replayed == 1
        (replay,) = other.change_sets(target_project, state="open")
        head = other.review(replay.change_set_id).review.head
        if afterwards == "reverted":
            head = _rename(other, target_project, replay.change_set_id, head, "First")
        report = replay_history(other, target_project, history)
        assert report.change_sets_replayed == 0
        assert report.edited_replays_left == (
            (recorded.replay_title,) if afterwards == "reverted" else ()
        )
        assert other.review(replay.change_set_id).review.head == head


@pytest.mark.mongo_integration
@pytest.mark.parametrize("interrupted", [False, True])
def test_a_commit_after_the_replays_last_write_is_never_merged_under_it(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, interrupted: bool
) -> None:
    """Spec: final review of the seed format: someone commits to the replay after its last
    write, before seeding merges it (also when an interrupted replay had no revision left).
    Seeding stops there and reports the replay instead of merging the other edit."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional concurrent target").id
        if interrupted:

            def stopped(*_arguments: object, **_keywords: object) -> NoReturn:
                message = "Seeding stopped before the merge."
                raise SeedingFailedError(message)

            with monkeypatch.context() as patched:
                patched.setattr(DmwApiClient, "merge", stopped)
                with pytest.raises(SeedingFailedError):
                    replay_history(other, target_project, history)
        edits: list[str] = []
        original = change_set_replay._write_revisions  # noqa: SLF001 - the window under test

        def then_someone_commits(
            client_api: DmwApiClient,
            project_id: str,
            change_set_id: str,
            *rest: object,
            **options: bool,
        ) -> object:
            written = original(client_api, project_id, change_set_id, *rest, **options)  # type: ignore[arg-type]
            head = client_api.review(change_set_id).review.head
            edits.append(_rename(client_api, project_id, change_set_id, head, "Someone's name"))
            return written

        with monkeypatch.context() as patched:
            patched.setattr(change_set_replay, "_write_revisions", then_someone_commits)
            report = replay_history(other, target_project, history)

        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(target_project, state="merged") == []
        (still_open,) = other.change_sets(target_project, state="open")
        assert other.review(still_open.change_set_id).review.head == edits[-1]


@pytest.mark.mongo_integration
@pytest.mark.parametrize("during", ["proposal", "commit"])
def test_a_commit_during_the_checks_of_a_replay_write_is_never_taken_as_its_own(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, during: str
) -> None:
    """Spec: final re-review of the seed format: someone commits after the server finished
    the replay's proposal (a proposal takes no other commit before it is ready, quality lead
    S4's fix-1 decision) or while it checks a later keyed commit, before the response is
    read, so the response shows their head. The key keeps the head its own write left, and
    the replay stops there, reported."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional checked target").id
        checks: list[ChangeSetId] = []
        someone: list[str] = []
        original = ProjectChangeSetService.run_checks
        resources: ApplicationResources = target.app_state["application_resources"]
        changes = resources.content.project_change_sets

        async def someone_commits(change_set_id: ChangeSetId) -> None:
            view = await changes.change_set_view(change_set_id)
            content = _ITEM.content.model_copy(update={"name": "Someone's name"})
            edited = await changes.commit_item_edits(
                change_set_id,
                expected_head=view.diff.head,
                edits=[ReplaceItem(item_id=_ITEM.item_id, content=content)],
                actor=view.record.opened_by,
                run_checks=False,
                admit_pins=admit_any_pins,
            )
            someone.append(str(edited.diff.head))

        async def checked(
            self: ProjectChangeSetService, change_set_id: ChangeSetId, **options: GitObjectId | None
        ) -> CheckRun:
            checks.append(change_set_id)
            if during == "commit" and len(checks) == 2:
                await someone_commits(change_set_id)
            return await original(self, change_set_id, **options)

        async def ready(
            context: ContentContext, record: ChangeSetRecord, *, head: GitObjectId
        ) -> None:
            await complete_proposal(context, record, head=head)
            if during == "proposal":
                await someone_commits(record.change_set_id)

        with monkeypatch.context() as patched:
            patched.setattr(ProjectChangeSetService, "run_checks", checked)
            patched.setattr(project_change_sets, "complete_proposal", ready)
            report = replay_history(other, target_project, history)

        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(target_project, state="merged") == []
        (still_open,) = other.change_sets(target_project, state="open")
        (their_head,) = someone
        assert other.review(still_open.change_set_id).review.head == their_head
        assert still_open.last_keyed_commit is not None
        assert still_open.last_keyed_commit.head != their_head
        if during == "commit":
            # Their head is no replay's: its checks are all of them, the process checks too.
            view = other.json("GET", f"/content/change-sets/{still_open.change_set_id}")
            assert at(view, "checks", "process") is not None


@pytest.mark.mongo_integration
def test_a_replay_left_open_merges_only_with_its_process_checks_acknowledged(
    client: TestClient, tmp_path: Path
) -> None:
    """A history's replay is checked by the model's checks alone, at its proposal and at each
    later commit (`replays_recorded_history`): its process checks would read today's process
    graph. One its record leaves open is no replay's to merge: a curator's merge counts the
    process checks as not run and needs them acknowledged (R-3, PG-3)."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api, merged=False)
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional open target").id
        assert replay_history(other, target_project, history).change_sets_replayed == 1
        (replay,) = other.change_sets(target_project, state="open")
        view = other.json("GET", f"/content/change-sets/{replay.change_set_id}")
        state = other.review(replay.change_set_id)

        assert at(view, "checks", "results"), "the model's checks ran on its last commit"
        assert at(view, "checks", "process") is None
        assert state.open_findings.needs_acknowledgement
        with pytest.raises(SeedingFailedError, match="review_acknowledgement_required"):
            other.merge(replay.change_set_id, state.review.head, "A curator merges it.")


@pytest.mark.mongo_integration
def test_a_replay_whose_first_revision_kept_no_item_opens_with_the_next(
    client: TestClient, tmp_path: Path
) -> None:
    # Sol S1: an export that keeps only some items can leave a first revision with none of
    # them; the replay writes nothing for it and opens with the next, as no empty change set.
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    emptied = recorded.model_copy(
        update={"revisions": (ReplayedRevision(items=()), recorded.revisions[-1])}
    )
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional restricted target").id

        report = replay_history(
            other, target_project, history.model_copy(update={"change_sets": (emptied,)})
        )

        assert report.change_sets_replayed == 1
        (merged,) = other.change_sets(target_project, state="merged")
        reference = other.item_reference(target_project, str(_ITEM.item_id))
        assert reference is not None
        assert other.item_file(reference).decode() == recorded.revisions[-1].items[0].file
        assert merged.title == recorded.replay_title


def _file_now(api: DmwApiClient, project_id: str, item_id: str = str(_ITEM.item_id)) -> str:
    reference = api.item_reference(project_id, item_id)
    assert reference is not None
    return api.item_file(reference).decode()


@pytest.mark.mongo_integration
def test_a_history_the_project_is_past_leaves_its_items_at_their_later_version(
    client: TestClient,
) -> None:
    """Spec: a history records change sets a project merged itself (live RG's repins, history
    06 of the RG seed). Loading it into that project again never takes an item back: a
    recorded change set whose items the project holds at a later recorded version is left
    out and named in the report, and one at its own versions writes nothing."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    (project,) = [p.id for p in api.projects() if p.name == "Fictional source"]
    final = _file_now(api, project)
    elsewhere = recorded.model_copy(
        update={
            "recorded_change_set_id": "01a00000-0000-7000-8000-00000000e001",
            "title": "An earlier fictional state, recorded elsewhere",
            "items": recorded.revisions[0].items,
            "revisions": (),
        }
    )
    history = history.model_copy(update={"change_sets": (elsewhere, recorded)})

    report = replay_history(api, project, history)

    assert report.change_sets_replayed == 0
    assert report.replays_past == (elsewhere.replay_title, recorded.replay_title)
    assert _file_now(api, project) == final
    assert '"Final"' in final


@pytest.mark.mongo_integration
def test_a_recorded_change_set_is_never_replayed_over_a_version_made_after_its_base(
    client: TestClient,
) -> None:
    """Spec: a recorded change set is replayed only on the version its history recorded
    before it. When the project made a newer version since it held that base, the change
    set is left out and the report names it; nothing of it is written."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    target = api.create_project("Fictional target").id
    first = _own_change_set(1, "create", "First")
    later = _own_change_set(2, "replace", "Final")
    based_on = ChangeSetHistory(
        format="dmw-change-set-history/1",
        change_sets=(first,),
        exported_from=HistorySource(project="Fictional source", model_version="fictional"),
    )
    replay_history(api, target, based_on)
    reference = api.item_reference(target, _OWN_ITEM)
    assert reference is not None
    content = _ITEM.content.model_copy(update={"name": "A curator's own name"})
    edit: JsonValue = {
        "operation": "replace",
        "item_id": _OWN_ITEM,
        "content": content.model_dump(mode="json"),
        "based_on": str(VersionRef.parse(reference).version),
    }
    own = api.propose_change_set(target, "A curator's rename", [edit])
    api.merge(own.change_set.change_set_id, own.head, "A curator renamed it.")
    newer = _file_now(api, target, _OWN_ITEM)

    report = replay_history(
        api, target, based_on.model_copy(update={"change_sets": (first, later)})
    )

    assert report.replays_past == (later.replay_title,)
    assert api.change_sets(target, state="open") == []
    assert _file_now(api, target, _OWN_ITEM) == newer
