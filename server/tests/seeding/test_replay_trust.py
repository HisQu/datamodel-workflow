"""Spec: a resumed replay rests on what the server holds, never on a retry key alone. A key
someone else gave a write does not make that write the replay's: the replay decides (merges,
scraps or sends back) only a head that holds what its record names. And it merges only a head
whose checks ran: a stop between a write and its checks leaves them to the resume. Inherited
P2s of the 7 Dec Sol reviews of gate-speed-server. Fictional data only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import pytest

from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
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

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.content.public.project import CheckRun
    from dmw.kernel.ids import ChangeSetId


@pytest.mark.mongo_integration
@pytest.mark.parametrize("write", ["changing nothing", "their own content"])
def test_a_retry_key_someone_else_gave_never_stands_for_the_replays_write(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    write: Literal["changing nothing", "their own content"],
) -> None:
    """Someone writes to an interrupted replay under its last revision's retry key: an edit
    that changes nothing (the server keeps the key with the head it was given), or their own
    content. The resumed replay finds its head does not hold the recorded revision, leaves the
    change set open as it is and reports it; it never merges it as the recorded one."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    history = _two_revision_history(api)
    (recorded,) = history.change_sets
    last_key = change_set_replay._revision_keys(recorded)[-1]  # noqa: SLF001 - the key under test
    with running_application(tmp_path / "target") as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        project = other.create_project("Fictional keyed target").id
        pending_id = _interrupted_replay(other, project, history, monkeypatch)
        head = other.review(pending_id).review.head
        (entry,) = [e for e in other.items(project, head) if e.item_id == str(_ITEM.item_id)]
        name = "First" if write == "changing nothing" else "Someone's name"
        edit: JsonValue = {
            "operation": "replace",
            "item_id": str(_ITEM.item_id),
            "content": _ITEM.content.model_copy(update={"name": name}).model_dump(mode="json"),
            "based_on": entry.reference.split("@", 1)[1],
        }
        written = other.commit_item_edits(pending_id, head, [edit], client_key=last_key)
        keyed = written.change_set.last_keyed_commit
        assert keyed is not None
        assert keyed.client_key == last_key
        assert keyed.head == written.head

        report = replay_history(other, project, history)

        assert report.edited_replays_left == (recorded.replay_title,)
        assert other.change_sets(project, state="merged") == []
        (still_open,) = other.change_sets(project, state="open")
        assert still_open.change_set_id == pending_id
        assert other.review(pending_id).review.head == written.head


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
