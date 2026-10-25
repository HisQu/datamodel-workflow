"""Spec: seed-format retry safety: an unfinished replay resumes its recorded files
and terminal state before importing historical reviews; an open replay someone edited
after seeding is left as it is and reported. Fictional data only.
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
    from pydantic import JsonValue

    from dmw.content.public.project import ItemFile

_ITEM = read_item_file(
    (SEED_DIRECTORY / "items/artifacts/register-abbreviations.json").read_bytes()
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


def _two_revision_history(api: DmwApiClient) -> ChangeSetHistory:
    """A merged change set whose Thread saw a first head before the final one."""
    project = api.create_project("Fictional source").id
    proposed = api.propose_change_set(
        project, "Completed reviewed fixture", [_create(_ITEM, "First")]
    )
    source_id = proposed.change_set.change_set_id
    final = _rename(api, project, source_id, proposed.head, "Final")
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


@pytest.mark.mongo_integration
def test_an_interrupted_replay_resumes_recorded_revisions_before_merging(
    client: TestClient,
    tmp_path: Path,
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
        # Interrupted after the first recorded revision: proposed, not yet at the final head.
        pending = other.propose_change_set(
            target_project, recorded.replay_title, [_create(_ITEM, "First")]
        )
        report = replay_history(other, target_project, history)
        assert report.edited_replays_left == ()
        (merged,) = other.change_sets(target_project, state="merged")
        assert merged.change_set_id == pending.change_set.change_set_id
        reference = other.item_reference(target_project, str(_ITEM.item_id))
        assert reference is not None
        assert other.item_file(reference).decode() == recorded.revisions[-1].items[0].file
        version = other.project_content(target_project).latest_version
        assert replay_history(other, target_project, history).change_sets_replayed == 0
        assert other.project_content(target_project).latest_version == version


@pytest.mark.mongo_integration
def test_an_open_replay_edited_after_seeding_is_left_as_it_is_and_reported(
    client: TestClient,
    tmp_path: Path,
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
        pending = other.propose_change_set(
            target_project, recorded.replay_title, [_create(_ITEM, "First")]
        )
        pending_id = pending.change_set.change_set_id
        edited = _rename(other, target_project, pending_id, pending.head, "A curator's name")
        report = replay_history(other, target_project, history)
        assert report.edited_replays_left == (recorded.replay_title,)
        assert report.change_sets_replayed == 0
        (still_open,) = other.change_sets(target_project, state="open")
        assert still_open.change_set_id == pending_id
        assert other.review(pending_id).review.head == edited
        assert other.change_sets(target_project, state="merged") == []
