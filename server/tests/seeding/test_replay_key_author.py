"""Spec: a resumed replay takes a keyed write as its own only when its own account wrote it.
The change set keeps who gave its last retry key; a key someone else gave, or one kept before
the record said who gave it, leaves the replay as it is and reported, never merged under the
key (Johannes, 8 Dec 17:24, in docs/sources/johannes-intent-2026-10-26.md). Replay defect 1
of 7 Dec, and the inherited P2 of its round-1 Sol review: a write's response is the replay's
only with its author too. Fictional data only.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Literal

import pytest

from dmw.content.public.project import CheckStart, ProcessChecks, ReplaceItem
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient, change_set_replay
from dmw.seeding.saved_run_seeding import replay_history
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)
from tests.seeding.test_replay_resume import _ITEM, _interrupted_replay, _two_revision_history
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

    from dmw.api.resources import ApplicationResources
    from dmw.content.public.project import CheckRun
    from dmw.seeding.change_set_answers import ChangeSetSummary


@pytest.mark.mongo_integration
@pytest.mark.parametrize("write", ["changing nothing", "their own content"])
def test_a_retry_key_someone_else_gave_never_stands_for_the_replays_write(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    write: Literal["changing nothing", "their own content"],
) -> None:
    """Someone else writes to an interrupted replay under its last revision's retry key,
    with their own content or with an edit that changes nothing. Either way the key is
    theirs now, so the resumed replay leaves the change set open at the head it has and
    reports it, never merging it as the recorded one."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    last_key = change_set_replay._revision_keys(recorded)[-1]  # noqa: SLF001 - the key under test
    (tmp_path / "target").mkdir()
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        own = other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional keyed target").id
        pending_id = _interrupted_replay(other, project, history, monkeypatch)
        (interrupted,) = other.change_sets(project, state="open")
        assert interrupted.last_keyed_commit is not None
        assert interrupted.last_keyed_commit.author == own.id
        head = other.review(pending_id).review.head
        resources: ApplicationResources = target.app_state["application_resources"]
        name = "First" if write == "changing nothing" else "Someone's name"
        someone = UserId.generate()
        assert target.portal is not None
        written = target.portal.call(
            partial(
                resources.content.project_change_sets.commit_item_edits,
                ChangeSetId.parse(pending_id),
                expected_head=GitObjectId.parse(head),
                edits=[
                    ReplaceItem(
                        item_id=_ITEM.item_id,
                        content=_ITEM.content.model_copy(update={"name": name}),
                    )
                ],
                actor=someone,
                client_key=last_key,
                admit_pins=admit_any_pins,
            )
        )
        their_head = str(written.diff.head)
        assert (their_head == head) is (write == "changing nothing")
        (pending,) = other.change_sets(project, state="open")
        assert pending.last_keyed_commit is not None
        assert pending.last_keyed_commit.client_key == last_key
        assert pending.last_keyed_commit.author == str(someone)

        report = replay_history(other, project, history)

        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(project, state="merged") == []
        assert other.review(pending_id).review.head == their_head


@pytest.mark.mongo_integration
def test_a_keyed_write_kept_before_authors_were_recorded_is_never_taken_as_the_replays(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A change set stored before the record said who gave its retry key reads without an
    author. A resumed replay cannot tell that write from anyone else's, so it leaves the
    change set as it is and reports it."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    (tmp_path / "target").mkdir()
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional unattributed target").id
        pending_id = _interrupted_replay(other, project, history, monkeypatch)
        head = other.review(pending_id).review.head
        listed = DmwApiClient.change_sets

        def as_stored_before_authors(
            self: DmwApiClient, project_id: str, *, state: str
        ) -> list[ChangeSetSummary]:
            return [
                summary
                if summary.last_keyed_commit is None
                else summary.model_copy(
                    update={
                        "last_keyed_commit": summary.last_keyed_commit.model_copy(
                            update={"author": None}
                        )
                    }
                )
                for summary in listed(self, project_id, state=state)
            ]

        with monkeypatch.context() as patched:
            patched.setattr(DmwApiClient, "change_sets", as_stored_before_authors)
            report = replay_history(other, project, history)

        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(project, state="merged") == []
        assert other.review(pending_id).review.head == head


@pytest.mark.mongo_integration
def test_a_keyed_write_someone_else_makes_during_the_replays_checks_is_never_its_own(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While the server checks the replay's later commit, someone else commits under the
    same retry key. The response shows their head under that key; the replay leaves the
    change set open at their head and reports it, never merging their write as its own."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    last_key = change_set_replay._revision_keys(recorded)[-1]  # noqa: SLF001 - the key under test
    (tmp_path / "target").mkdir()
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional checked keyed target").id
        resources: ApplicationResources = target.app_state["application_resources"]
        changes = resources.content.project_change_sets
        checks: list[ChangeSetId] = []
        theirs: list[str] = []
        original = ProjectChangeSetService.run_checks

        async def someone_keys_a_commit_meanwhile(
            self: ProjectChangeSetService,
            change_set_id: ChangeSetId,
            start: CheckStart = CheckStart.AFTER_WRITE,
            *,
            process_checks: ProcessChecks = ProcessChecks.AS_TOUCHED,
        ) -> CheckRun | None:
            checks.append(change_set_id)
            if len(checks) == 2:  # the replay's later commit, not its proposal
                view = await changes.change_set_view(change_set_id)
                content = _ITEM.content.model_copy(update={"name": "Someone's name"})
                written = await changes.commit_item_edits(
                    change_set_id,
                    expected_head=view.diff.head,
                    edits=[ReplaceItem(item_id=_ITEM.item_id, content=content)],
                    actor=UserId.generate(),
                    run_checks=False,
                    client_key=last_key,
                    admit_pins=admit_any_pins,
                )
                theirs.append(str(written.diff.head))
            return await original(self, change_set_id, start, process_checks=process_checks)

        with monkeypatch.context() as patched:
            patched.setattr(ProjectChangeSetService, "run_checks", someone_keys_a_commit_meanwhile)
            report = replay_history(other, project, history)

        (their_head,) = theirs
        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(project, state="merged") == []
        (still_open,) = other.change_sets(project, state="open")
        assert other.review(still_open.change_set_id).review.head == their_head
