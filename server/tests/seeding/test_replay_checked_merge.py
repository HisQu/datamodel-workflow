"""Spec: a replay merges only a head whose checks ran: a stop between a write and its checks
leaves them to the resume, and no merge acknowledges checks that never ran. Inherited P2 of
the 7 Dec Sol review of gate-speed-server. Fictional data only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CheckStart, ProcessChecks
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
from tests.seeding.test_replay_resume import _two_revision_history

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

    from dmw.content.public.project import CheckRun
    from dmw.kernel.ids import ChangeSetId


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
            self: ProjectChangeSetService,
            change_set_id: ChangeSetId,
            start: CheckStart = CheckStart.AFTER_WRITE,
            *,
            process_checks: ProcessChecks = ProcessChecks.AS_TOUCHED,
        ) -> CheckRun | None:
            checks.append(change_set_id)
            if len(checks) == 2:  # the proposal's checks ran; the later commit's do not
                message = "Seeding stopped before the commit's checks."
                raise SeedingFailedError(message)
            return await original(self, change_set_id, start, process_checks=process_checks)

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
