"""The blocked-review walk's fictional world (tests/e2e/blocked_review_step_world.py) stages what
its docstring says: the Run's review waits with a merge block and offers its talk, the review no
Run owns is blocked the same way, and the acceptance its checks refuse offers its talk (#336,
#303). Real path: the staged world over the API, read as its host reads it. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.companion_captures_setup import capture_database
from tests.e2e.acceptance_demo import as_object, person_request, waiting_step
from tests.e2e.blocked_review_step_world import stage
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration


def _offers_its_talk(demo: Demo, thread: str, step_key: str) -> None:
    """The Run waits in `step_key`, whose request names a talk, and its host may start it."""
    request = person_request(demo, thread, step_key)
    assert isinstance(as_object(request["response"]).get("talk"), str), request
    actions = {
        at(action, "action"): action
        for action in each(demo.get(f"/threads/{thread}"), "viewer", "actions")
    }
    assert at(actions["request_reply"], "refusal") is None, actions["request_reply"]


def _blocked_by_new_violations(demo: Demo, change_set: str) -> dict[str, JsonValue]:
    """The review of `change_set`: its merge is blocked by violations the change brings, which
    Send back and Check this version move on (R-3, #336)."""
    review = demo.get(f"/content/change-sets/{change_set}/review")
    blocks = as_object(review["merge_blocks"])
    assert blocks["blocked"] is True, blocks
    assert each(blocks, "shape_violations", "introduced"), blocks
    assert at(blocks, "remedies", "shape_violations") == ["request_changes", "rerun_conflict_check"]
    return review


def test_the_world_stages_a_blocked_review_in_a_run_beside_one_no_run_owns_and_a_refused_acceptance(
    tmp_path: Path,
) -> None:
    """Spec: the world's docstring. In `run`, the review step waits with a merge block and offers
    the talk to its host; the same proposal outside any Run is blocked alike and answered on its
    review page; in `refused-acceptance`, the acceptance step waits and offers the talk, and the
    checks refuse Merge for the interpretive statement while the step goes on waiting."""
    with capture_database(tmp_path) as settings, TestClient(create_app(settings)) as client:
        world = stage(client)
        demo = world.project.demo

        _offers_its_talk(demo, world.run, "review")
        in_run = _blocked_by_new_violations(demo, world.run_change_set)
        assert at(in_run, "review_subject") == {"thread_id": world.run, "step_key": "review"}
        # Its host may take both ways on; the agent, not she, proposed it, so she may send it back.
        offered = {
            at(action, "action"): at(action, "refusal") for action in each(in_run, "actions")
        }
        assert (offered["request_changes"], offered["rerun_conflict_check"]) == (None, None)
        assert at(in_run, "review", "change_set", "origin_thread_entries"), in_run
        standalone = _blocked_by_new_violations(demo, world.standalone_change_set)
        assert standalone.get("review_subject") is None, standalone

        _offers_its_talk(demo, world.refused_acceptance, "accept")
        step = waiting_step(demo, world.refused_acceptance)
        refused = client.post(
            f"/api/threads/{world.refused_acceptance}/human-inputs",
            json={
                "answers_entry": step["request_entry"],
                "choice": "accept",
                "comment": None,
                "result": None,
                "client_request_id": "accept-the-interpretive-reading",
            },
            headers=demo.world.headers,
        )
        assert (refused.status_code, at(refused.json(), "code")) == (
            409,
            "acceptance_blocked_by_checks",
        ), refused.text
        # The checks ran and name the one statement, so the walk lists it with the talk below.
        details = at(refused.json(), "details")
        (problem,) = each(details, "problems")
        assert (at(details, "status"), at(problem, "index")) == ("fail", 0), details
        assert "interpretive" in str(at(problem, "reason")), problem
        assert waiting_step(demo, world.refused_acceptance) == step
        assert world.seed.pages == {
            "run": f"/threads/{world.run}",
            "review": f"/reviews/{world.standalone_change_set}",
            "refused-acceptance": f"/threads/{world.refused_acceptance}",
        }
