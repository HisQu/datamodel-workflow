"""Spec: a resumed replay rests on what the server holds, never on a retry key alone: how far
it got is the run of its recorded revisions its head holds. And a replay merges only a head
whose checks ran: a stop between a write and its checks leaves them to the resume. Inherited
P2s of the 7 Dec Sol reviews of gate-speed-server. Fictional data only.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Literal

import pytest

from dmw.content.public.project import ReplaceItem
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient, change_set_replay
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, review_path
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


@pytest.mark.mongo_integration
@pytest.mark.parametrize("write", ["changing nothing", "their own content"])
def test_a_retry_key_someone_else_gave_never_stands_for_the_replays_write(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    write: Literal["changing nothing", "their own content"],
) -> None:
    """Someone else writes to an interrupted replay under its last revision's retry key.
    Their own content: the head holds none of the recorded revisions, so the resumed replay
    leaves the change set open at their head and reports it, never merging it as the
    recorded one. An edit that changes nothing: the server keeps the key on the replay's
    head, which holds only the first revision; the resumed replay writes the last one and
    merges what its record ends with, never the earlier revision under the later key."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    last_key = change_set_replay._revision_keys(recorded)[-1]  # noqa: SLF001 - the key under test
    (tmp_path / "target").mkdir()
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional keyed target").id
        pending_id = _interrupted_replay(other, project, history, monkeypatch)
        head = other.review(pending_id).review.head
        resources: ApplicationResources = target.app_state["application_resources"]
        name = "First" if write == "changing nothing" else "Someone's name"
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
                actor=UserId.generate(),
                client_key=last_key,
                admit_pins=admit_any_pins,
            )
        )
        their_head = str(written.diff.head)
        assert (their_head == head) is (write == "changing nothing")
        (pending,) = other.change_sets(project, state="open")
        assert pending.last_keyed_commit is not None
        assert pending.last_keyed_commit.client_key == last_key
        assert pending.last_keyed_commit.head == their_head

        report = replay_history(other, project, history)

        if write == "their own content":
            assert report.edited_replays_left == (recorded.replay_title,)
            assert other.change_sets(project, state="merged") == []
            assert other.review(pending_id).review.head == their_head
            return
        assert report.edited_replays_left == ()
        (merged,) = other.change_sets(project, state="merged")
        assert merged.change_set_id == pending_id
        reference = other.item_reference(project, str(_ITEM.item_id))
        assert reference is not None
        assert other.item_file(reference).decode() == recorded.revisions[-1].items[0].file


@pytest.mark.mongo_integration
def test_a_replay_stopped_before_a_commits_checks_merges_only_once_they_ran(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seeding stops after the replay's later commit kept its retry key, before the server
    checked that commit. The resumed replay merges that head only once its checks ran there:
    the merged head has a check run, and nothing acknowledged a missing one."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    (tmp_path / "target").mkdir()
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional unchecked target").id
        checks: list[ChangeSetId] = []
        original = ProjectChangeSetService.run_checks

        async def stopped_at_the_commits_checks(
            self: ProjectChangeSetService, change_set_id: ChangeSetId
        ) -> CheckRun:
            checks.append(change_set_id)
            if len(checks) == 2:  # the proposal's checks ran; the later commit's do not
                message = "Seeding stopped before the commit's checks."
                raise SeedingFailedError(message)
            return await original(self, change_set_id)

        with monkeypatch.context() as patched:
            patched.setattr(ProjectChangeSetService, "run_checks", stopped_at_the_commits_checks)
            with pytest.raises(SeedingFailedError):
                replay_history(other, project, history)
        last_key = change_set_replay._revision_keys(recorded)[-1]  # noqa: SLF001 - the key it kept
        (pending,) = other.change_sets(project, state="open")
        assert pending.last_keyed_commit is not None
        assert pending.last_keyed_commit.client_key == last_key

        replay_history(other, project, history)

        (merged,) = other.change_sets(project, state="merged")
        assert merged.change_set_id == pending.change_set_id
        review = other.json("GET", review_path(merged.change_set_id), query=WITHOUT_BLOCKS)
        assert nested_value(review, "review", "checks", "check_run_id") is not None
        assert nested_value(review, "open_findings", "check_run_missing") is False
