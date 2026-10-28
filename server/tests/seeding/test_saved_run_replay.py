"""A saved run's change sets replay in the state they were recorded in: a proposal a curator
turned down is scrapped again, with its reason, and is not left open in the new project (RG
campaign: the modelling runs carry their scrapped first proposals). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.change_set_replay import replay_change_set
from dmw.seeding.saved_runs import recorded_change_set, recorded_heads
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

PROJECT_NAME: Final = "Fictional replay"
REASON: Final = "Proposed on an outdated base; proposed again on the new main."


@pytest.mark.mongo_integration
def test_a_scrapped_proposal_is_recorded_and_replayed_as_scrapped(client: TestClient) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = seed_processes(
        api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT_NAME, user=user
    ).project_id
    prompt = PromptContent(kind="prompt", name="A turned-down prompt", text="Say {nothing}.")
    edit: JsonValue = {"operation": "create", "content": prompt.model_dump(mode="json")}
    proposed = api.propose_change_set(project_id, "A proposal to turn down", [edit])
    recorded_id = proposed.change_set.change_set_id
    api.json(
        "POST",
        f"/content/change-sets/{recorded_id}/decisions",
        json_body={"kind": "scrap", "reviewed_head": proposed.head, "comment": REASON},
    )

    recorded = recorded_change_set(api, recorded_id)
    assert (recorded.merged, recorded.scrapped, recorded.scrap_reason) == (False, True, REASON)

    replayed = replay_change_set(api, project_id, recorded)
    assert replayed.made == 1
    replay_id = replayed.change_set_id
    replay = api.json("GET", f"/content/change-sets/{replay_id}")
    assert isinstance(replay, dict)
    change_set = replay["change_set"]
    assert isinstance(change_set, dict)
    history = change_set["history"]
    assert isinstance(history, list)
    last = history[-1]
    assert isinstance(last, dict)
    assert (change_set["state"], last["reason"]) == ("scrapped", REASON)
    assert replay_change_set(api, project_id, recorded).made == 0, "a second load finds it"


def test_a_reply_turns_proposal_is_one_of_the_change_sets_a_saved_run_names() -> None:
    """A free Thread has no step: its change set comes from a `propose_change_set` call."""
    entries: list[dict[str, JsonValue]] = [
        {
            "payload": {
                "kind": "step_output",
                "output": {"output_kind": "change_set", "change_set_id": "cs-step", "head": "h1"},
            }
        },
        {
            "payload": {
                "kind": "tool_call",
                "tool": "propose_change_set",
                "outcome": "ok",
                "result_summary": {"change_set_id": "cs-reply", "head": "h2", "items": 2},
            }
        },
        {
            "payload": {
                "kind": "tool_call",
                "tool": "propose_change_set",
                "outcome": "invalid_version_reference",
                "result_summary": {},
            }
        },
        {
            "payload": {
                "kind": "tool_call",
                "tool": "propose_change_set",
                "outcome": "ok",
                "result_summary": {"change_set_id": "cs-reply", "head": "h3", "items": 2},
            }
        },
    ]

    assert recorded_heads(entries) == {"cs-step": ("h1",), "cs-reply": ("h2", "h3")}
