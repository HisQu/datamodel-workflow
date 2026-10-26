"""Review-bearing recordings retain their state and can resume an interrupted replay.
Fictional data only; each regression names the owner-approved seed-format contract.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import read_item_file
from dmw.seeding import DmwApiClient
from dmw.seeding.change_set_history import ChangeSetHistory, HistorySource
from dmw.seeding.saved_run_seeding import replay_history
from dmw.seeding.saved_runs import recorded_change_set
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient


@pytest.mark.mongo_integration
def test_sent_back_review_history_restores_the_state_and_reloads_idempotently(
    client: TestClient,
    tmp_path: Path,
) -> None:
    """Spec: seed-format reviews: a recorded request for changes stays sent back."""
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional source review").id
    item = read_item_file(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    proposed = api.propose_change_set(
        project,
        "Please revise the fixture",
        [
            {
                "operation": "create",
                "item_id": str(item.item_id),
                "content": item.content.model_dump(mode="json"),
            }
        ],
    )
    source_id = proposed.change_set.change_set_id
    api.json(
        "POST",
        f"/content/change-sets/{source_id}/decisions",
        json_body={
            "kind": "request_changes",
            "reviewed_head": proposed.head,
            "comment": "Please check this fixture.",
        },
    )
    recorded = recorded_change_set(api, source_id)
    history = ChangeSetHistory(
        format="dmw-change-set-history/1",
        exported_from=HistorySource(
            project="Fictional source review",
            model_version=api.project_content(project).latest_version,
        ),
        change_sets=(recorded,),
    )
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional restored review").id
        replay_history(other, target_project, history)
        (replayed,) = other.change_sets(target_project, state="sent_back")
        assert (
            recorded_change_set(other, replayed.change_set_id).review_history
            == recorded.review_history
        )
        head = other.review(replayed.change_set_id).review.head
        assert replay_history(other, target_project, history).change_sets_replayed == 0
        assert other.review(replayed.change_set_id).review.head == head
