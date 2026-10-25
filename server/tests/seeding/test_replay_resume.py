"""Spec: seed-format retry safety: an unfinished replay resumes its recorded files
and terminal state before importing historical reviews. Fictional data only.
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
def test_an_open_incomplete_replay_resumes_recorded_content_before_merging(
    client: TestClient,
    tmp_path: Path,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    project = api.create_project("Fictional source").id
    item = read_item_file(
        (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
    )
    proposed = api.propose_change_set(
        project,
        "Completed reviewed fixture",
        [
            {
                "operation": "create",
                "item_id": str(item.item_id),
                "content": item.content.model_dump(mode="json"),
            }
        ],
    )
    source_id = proposed.change_set.change_set_id
    api.merge(source_id, proposed.head, "The final recorded content was checked.")
    recorded = recorded_change_set(api, source_id)
    history = ChangeSetHistory(
        format="dmw-change-set-history/1",
        change_sets=(recorded,),
        exported_from=HistorySource(
            project="Fictional source", model_version=api.project_content(project).latest_version
        ),
    )
    directory = tmp_path / "target"
    directory.mkdir()
    with running_application(directory) as target:
        other = DmwApiClient(TestClientTransport(target))
        other.log_in(CURATOR_EMAIL, PASSWORD)
        target_project = other.create_project("Fictional resumed target").id
        unfinished = item.content.model_copy(update={"name": "Unfinished fixture"})
        pending = other.propose_change_set(
            target_project,
            recorded.replay_title,
            [
                {
                    "operation": "create",
                    "item_id": str(item.item_id),
                    "content": unfinished.model_dump(mode="json"),
                }
            ],
        )
        replay_history(other, target_project, history)
        (merged,) = other.change_sets(target_project, state="merged")
        assert merged.change_set_id == pending.change_set.change_set_id
        reference = other.item_reference(target_project, str(item.item_id))
        assert reference is not None
        assert other.item_file(reference).decode() == recorded.items[0].file
        version = other.project_content(target_project).latest_version
        assert replay_history(other, target_project, history).change_sets_replayed == 0
        assert other.project_content(target_project).latest_version == version
