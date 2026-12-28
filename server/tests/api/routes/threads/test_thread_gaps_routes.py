"""The routes that close the web app's Thread and connector gaps (Q-57, Q-60 to Q-65):
incoming host offers respect project permissions, the Thread list carries each status,
the Thread names its agent mention, the connector address is readable, connectors report
when they were last seen, and a project can be followed on the browser socket.
Fictional people, devices and texts only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.api.threads_people import AccountsPeoplePermissions
from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, ThreadId, UserId
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import join_project_group, leave_project_group, project_group_id
from tests.api.threads_setup import (
    PASSWORD,
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    receive_until,
)
from tests.content.conflicts.test_conflict_check import CORE
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.fictional_ontologies import PREFIXES
from tests.support import at, each, facts_of, workflow_of

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

RECIPIENT_EMAIL: Final = "bea.fictional@example.invalid"


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _ok(
    world: ApiWorld,
    method: str,
    path: str,
    headers: dict[str, str],
    *,
    json: dict[str, JsonValue] | None = None,
) -> JsonValue:
    response = world.client.request(method, path, headers=headers, json=json)
    assert response.is_success, response.text
    body: JsonValue = response.json() if response.content else None
    return body


def _recipient(world: ApiWorld) -> tuple[str, dict[str, str]]:
    """A contributor of the project, signed in with a bearer session."""
    invitation = _ok(
        world,
        "POST",
        "/api/accounts/invitations",
        world.headers,
        json={
            "email": RECIPIENT_EMAIL,
            "account_role": "member",
            "groups": [
                project_group_id(
                    world.client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS
                )
            ],
        },
    )
    world.client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": at(invitation, "acceptance_token"),
            "password": PASSWORD,
            "display_name": "Bea Fictional",
        },
    ).raise_for_status()
    verify_and_approve(world.client, RECIPIENT_EMAIL, world.headers)
    session = world.client.post(
        "/api/accounts/sessions",
        json={"email": RECIPIENT_EMAIL, "password": PASSWORD, "transport": "bearer"},
    )
    session.raise_for_status()
    headers = {"Authorization": f"Bearer {session.json()['session_token']}"}
    return _own_id(world, headers), headers


def _own_id(world: ApiWorld, headers: dict[str, str]) -> str:
    return str(at(_ok(world, "GET", "/api/accounts/sessions/current", headers), "user", "id"))


def test_incoming_host_offers_follow_permissions_and_close_when_decided(
    api_world: ApiWorld,
) -> None:
    world = api_world
    recipient, recipient_headers = _recipient(world)
    offer = _ok(
        world,
        "POST",
        f"/api/threads/{world.thread_id}/host-offers",
        world.headers,
        json={"to_user": recipient},
    )
    offer_id = str(at(offer, "offer_id"))

    (incoming,) = each(_ok(world, "GET", "/api/host-offers", recipient_headers))
    assert at(incoming, "offer_id") == offer_id
    assert at(incoming, "thread_title") == "Annotate the fictional entry"
    assert at(incoming, "project_id") == world.project_id
    assert at(incoming, "from_display_name") == "Ada Fictional"
    assert _ok(world, "GET", "/api/host-offers", world.headers) == []
    own = each(_ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", world.headers))
    assert [at(item, "offer_id") for item in own] == [offer_id]
    assert _ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", recipient_headers) == []

    contributors = (world.client, world.headers, world.project_id, SystemGroup.CONTRIBUTORS)
    leave_project_group(*contributors, recipient)
    assert _ok(world, "GET", "/api/host-offers", recipient_headers) == [], "project not readable"
    join_project_group(*contributors, recipient)
    assert len(each(_ok(world, "GET", "/api/host-offers", recipient_headers))) == 1

    _ok(world, "POST", f"/api/host-offers/{offer_id}/decline", recipient_headers)
    assert _ok(world, "GET", "/api/host-offers", recipient_headers) == []
    assert _ok(world, "GET", f"/api/threads/{world.thread_id}/host-offers", world.headers) == []

    # The orchestrator's walk 4 on 07cdaf562: an offer on a Run its host then closed can no
    # longer be accepted, so it leaves the recipient's offers.
    again: dict[str, JsonValue] = {"to_user": recipient}
    _ok(world, "POST", f"/api/threads/{world.thread_id}/host-offers", world.headers, json=again)
    assert len(each(_ok(world, "GET", "/api/host-offers", recipient_headers))) == 1
    _ok(world, "POST", f"/api/threads/{world.thread_id}/close", world.headers)
    assert _ok(world, "GET", "/api/host-offers", recipient_headers) == [], "its Run is closed"


def test_list_thread_connector_address_and_last_seen(api_world: ApiWorld) -> None:
    world = api_world
    (listed,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    thread = _ok(world, "GET", f"/api/threads/{world.thread_id}", world.headers)
    assert at(listed, "last_entry_number") == at(thread, "facts", "projection", "through_entry")
    # The list line says the page's status (W-22); a saved Run's is its progress, no connection.
    assert at(listed, "projection", "display_status") == at(
        thread, "facts", "projection", "display_status"
    )
    assert at(listed, "projection", "display_status") not in {"live", "saved"}
    assert at(thread, "facts", "serves_participants") is False, (
        "a PC's connector runs its host's turns"
    )
    assert at(thread, "facts", "waiting_for_sender") == []
    address = _ok(world, "GET", "/api/connectors/server-address", world.headers)
    assert address == {"origin": SERVER_ORIGIN}

    def status() -> object:
        (connector,) = each(_ok(world, "GET", "/api/connectors", world.headers))
        return at(connector, "status")

    assert at(status(), "last_seen_at") is None, "never connected"
    with connected_connector(world):
        assert at(status(), "online") is True
        assert at(status(), "last_seen_at") is not None
    assert at(status(), "online") is False
    assert at(status(), "last_seen_at") is not None, "kept after the connection ended"


def test_a_readable_project_can_be_followed_on_the_browser_socket(api_world: ApiWorld) -> None:
    world = api_world
    headers = {"origin": "http://testserver", "cookie": world.cookie}
    live_path = f"/api/threads/live?dmw_session={world.session_tag}"
    with world.client.websocket_connect(live_path, headers=headers) as live:
        live.send_json({"type": "subscribe_project", "project_id": world.project_id, "limit": 20})
        listed = receive_until(live, "thread_list")
        assert [at(item, "thread_id") for item in each(listed, "threads")] == [world.thread_id]

        world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": "A fictional note", "client_message_id": "note-listed"},
            headers=world.headers,
        ).raise_for_status()
        changed = receive_until(live, "thread_listed")
        assert at(changed, "thread", "thread_id") == world.thread_id

        unknown = str(ProjectId.generate())
        live.send_json({"type": "subscribe_project", "project_id": unknown, "limit": 20})
        assert each(receive_until(live, "thread_list"), "threads") == [], "nothing to list"
        live.send_json({"type": "subscribe_project", "project_id": "not-an-id", "limit": 20})
        error = receive_until(live, "error")
        assert at(error, "project_id") == "not-an-id"
        assert at(error, "thread_id") is None


def test_the_fork_point_read_names_the_bindings_a_fork_there_inherits(
    api_world: ApiWorld,
) -> None:
    """RF-04: the fork dialog reads the bindings and Workflow at the chosen entry."""
    point = _ok(
        api_world,
        "GET",
        f"/api/threads/{api_world.thread_id}/fork-point?at_entry=1",
        api_world.headers,
    )
    assert point == {
        "at_entry": 1,
        "bindings": facts_of(api_world.thread_body)["bindings"],
        "workflow": workflow_of(api_world.thread_body),
    }
    outside = api_world.client.get(
        f"/api/threads/{api_world.thread_id}/fork-point?at_entry=999", headers=api_world.headers
    )
    assert outside.status_code == 409
    assert outside.json()["code"] == "invalid_fork_point"


def test_the_fork_preview_shows_the_fork_and_writes_nothing(api_world: ApiWorld) -> None:
    """D37: the dialog's preview comes from the fork's own plan, through a route that
    writes nothing."""
    thread = f"/api/threads/{api_world.thread_id}"
    before = _ok(api_world, "GET", thread, api_world.headers)
    preview = _ok(
        api_world, "POST", f"{thread}/fork-preview", api_world.headers, json={"at_entry": 1}
    )
    assert isinstance(preview, dict)
    assert preview["at_entry"] == 1
    assert preview["bindings"] == facts_of(api_world.thread_body)["bindings"]
    assert isinstance(preview["steps"], list)
    assert preview["kept_input_changes"] == []
    after = _ok(api_world, "GET", thread, api_world.headers)
    assert isinstance(before, dict)
    assert isinstance(after, dict)
    through = ("facts", "projection", "through_entry")
    assert at(after, *through) == at(before, *through), "a preview writes nothing"


def test_settling_and_snoozing_place_a_thread_in_the_callers_list_only(
    api_world: ApiWorld,
) -> None:
    """F44: settling and snoozing are the caller's own; another member's list stays as it
    was. Moves outside the placement's state machine and a snooze into the past are refused."""
    world = api_world
    _, recipient_headers = _recipient(world)
    place = f"/api/threads/{world.thread_id}/placement"
    placements = f"/api/projects/{world.project_id}/thread-placements"

    settled = _ok(world, "POST", place, world.headers, json={"event": "settle"})
    assert at(settled, "state") == "settled"
    (listed,) = each(_ok(world, "GET", placements, world.headers))
    assert at(listed, "thread_id") == world.thread_id
    assert _ok(world, "GET", placements, recipient_headers) == []

    snooze_again = world.client.post(
        place,
        headers=world.headers,
        json={"event": "snooze", "snoozed_until": "2099-01-01T09:00:00Z"},
    )
    assert snooze_again.status_code == 409
    assert snooze_again.json()["code"] == "illegal_state_transition"
    _ok(world, "POST", place, world.headers, json={"event": "unsettle"})
    # Back in the active list, its return kept for the list's order (T3 Code's order).
    (returned,) = each(_ok(world, "GET", placements, world.headers))
    assert at(returned, "state") == "active"
    assert at(returned, "returned_at") is not None

    past = world.client.post(
        place,
        headers=world.headers,
        json={"event": "snooze", "snoozed_until": "2001-01-01T09:00:00Z"},
    )
    assert past.status_code == 422
    snoozed = _ok(
        world,
        "POST",
        place,
        recipient_headers,
        json={"event": "snooze", "snoozed_until": "2099-01-01T09:00:00Z"},
    )
    assert at(snoozed, "state") == "snoozed"
    assert at(snoozed, "snoozed_until") == "2099-01-01T09:00:00Z"
    (still_owner,) = each(_ok(world, "GET", placements, world.headers))
    assert at(still_owner, "state") == "active", "another member's snooze leaves this list alone"
    _ok(world, "POST", place, recipient_headers, json={"event": "wake"})
    (woken,) = each(_ok(world, "GET", placements, recipient_headers))
    assert (at(woken, "state"), at(woken, "snoozed_until")) == ("active", None)
    # Johannes, 30 Nov 13:40: other people's Runs are hidden, not settled.
    not_theirs = world.client.post(place, headers=recipient_headers, json={"event": "settle"})
    assert (not_theirs.status_code, not_theirs.json()["code"]) == (403, "permission_denied")
    only_the_log = world.client.post(place, headers=world.headers, json={"event": "thread_woke"})
    assert only_the_log.status_code == 422


def test_one_settle_says_per_run_what_it_did_and_refuses_others_runs(
    api_world: ApiWorld,
) -> None:
    """WEB-1, on Johannes's 30 Nov 13:40 and 15 Dec words: Settle is module C's one command,
    for many Runs at once, past any it refuses; each line says what it did. A person who keeps
    waiting Runs settles without ending; someone else's Run is refused, not settled."""
    world = api_world
    _, recipient_headers = _recipient(world)
    settle = f"/api/projects/{world.project_id}/threads/settle"
    (line,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    shown = (at(line, "projection", "display_status"), at(line, "projection", "waited_on_status"))
    assert shown[1] == ("input" if shown[0] == "ready" else shown[0])
    _ok(
        world,
        "PATCH",
        "/api/accounts/users/me/preferences",
        recipient_headers,
        json={"settle_waiting": "keep_waiting"},
    )
    (refused,) = each(
        _ok(world, "POST", settle, recipient_headers, json={"thread_ids": [world.thread_id]})
    )
    assert (at(refused, "outcome"), at(refused, "problem", "code")) == (
        "refused",
        "permission_denied",
    )

    _ok(
        world,
        "PATCH",
        "/api/accounts/users/me/preferences",
        world.headers,
        json={"settle_waiting": "keep_waiting"},
    )
    unknown = str(ThreadId.generate())
    settled, missing = each(
        _ok(world, "POST", settle, world.headers, json={"thread_ids": [world.thread_id, unknown]})
    )
    assert at(settled, "outcome") == "settled"
    placements = f"/api/projects/{world.project_id}/thread-placements"
    (placed,) = each(_ok(world, "GET", placements, world.headers))
    assert (at(placed, "thread_id"), at(placed, "state")) == (world.thread_id, "settled")
    assert at(settled, "problem") is None
    assert (at(missing, "thread_id"), at(missing, "outcome")) == (unknown, "refused")
    (after,) = each(_ok(world, "GET", f"/api/projects/{world.project_id}/threads", world.headers))
    assert at(after, "state") != "closed", "a kept waiting Run is not ended"
    # The placement route's settle is the same Settle, and its answer says what it did.
    place = f"/api/threads/{world.thread_id}/placement"
    _ok(world, "POST", place, world.headers, json={"event": "unsettle"})
    again = _ok(world, "POST", place, world.headers, json={"event": "settle"})
    assert (at(again, "state"), at(again, "settle_outcome")) == ("settled", "settled")
    assert at(again, "end_problem") is None


def _review_in_the_run(world: ApiWorld, proposer: dict[str, str]) -> None:
    """A change set of whoever `proposer` signs in, for the world's Run to decide."""
    proposed = _ok(
        world,
        "POST",
        f"/api/projects/{world.project_id}/content/change-sets",
        proposer,
        json={
            "title": "Fictional core",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "ontology_module",
                        "name": "Fictional core",
                        "turtle": CORE + PREFIXES + "ex:Priory a owl:Class .\n",
                    },
                }
            ],
        },
    )
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert world.client.portal is not None
    claim = partial(
        resources.content.review_subjects.claim,
        ChangeSetId.parse(str(at(proposed, "change_set", "change_set_id"))),
        thread_id=ThreadId.parse(world.thread_id),
        step_key="review",
    )
    world.client.portal.call(claim)


def _waiting(world: ApiWorld, headers: dict[str, str]) -> tuple[object, object, object]:
    """The Runs that wait for whoever `headers` sign in, and their one review's Run and whether
    it is set aside."""
    inbox = _ok(world, "GET", f"/api/projects/{world.project_id}/reviews/inbox", headers)
    (entry,) = each(inbox, "waiting_for_me")
    return at(inbox, "runs_waiting_for_you"), at(entry, "run"), at(entry, "set_aside")


def test_a_change_set_waits_for_its_curator_in_the_one_run_that_decides_it(
    api_world: ApiWorld,
) -> None:
    """WEB-1 and the orchestrator's rule of 20 Dec: a waiting item waits in the one Run whose
    step decides it, and that Run answers the person's inbox everywhere: the entry's `run`,
    the Runs that wait for them, and what settling that Run sets aside."""
    world = api_world
    _, recipient_headers = _recipient(world)
    _review_in_the_run(world, recipient_headers)
    assert _waiting(world, world.headers) == ([world.thread_id], world.thread_id, False)
    _ok(
        world,
        "PATCH",
        "/api/accounts/users/me/preferences",
        world.headers,
        json={"settle_waiting": "keep_waiting"},
    )
    settle = f"/api/projects/{world.project_id}/threads/settle"
    _ok(world, "POST", settle, world.headers, json={"thread_ids": [world.thread_id]})
    assert _waiting(world, world.headers) == ([world.thread_id], world.thread_id, True)


def test_a_new_pin_order_places_only_threads_still_pinned(api_world: ApiWorld) -> None:
    """F44 with Sol (27 Oct): dragging pins sends the caller's whole new pin order in one
    request; module C gives the places and skips a Thread no longer pinned."""
    world = api_world
    place = f"/api/threads/{world.thread_id}/placement"
    placements = f"/api/projects/{world.project_id}/thread-placements"
    order = f"/api/projects/{world.project_id}/thread-placements/pin-order"
    elsewhere = str(ThreadId.generate())

    _ok(world, "POST", place, world.headers, json={"event": "pin"})
    _ok(world, "PUT", order, world.headers, json={"thread_ids": [elsewhere, world.thread_id]})
    (pinned,) = each(_ok(world, "GET", placements, world.headers))
    assert at(pinned, "pin_rank") == 0, "a Thread not pinned takes no entry"

    _ok(world, "POST", place, world.headers, json={"event": "unpin"})
    _ok(world, "PUT", order, world.headers, json={"thread_ids": [world.thread_id]})
    assert _ok(world, "GET", placements, world.headers) == [], "an unpinned Thread stays unpinned"
    twice = world.client.put(
        order, headers=world.headers, json={"thread_ids": [world.thread_id, world.thread_id]}
    )
    assert twice.status_code == 422


def test_a_review_step_asks_the_curators_of_its_items(api_world: ApiWorld) -> None:
    """F44 (Johannes, 27 Oct): a person step wakes only the people it asks. For a change set
    review those are who curate one of its items, as module A answers it for the review
    routes; a contributor curates nothing. The curating branch, on the real modules."""
    world = api_world
    recipient, _ = _recipient(world)
    administrator = _own_id(world, world.headers)
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    permissions = AccountsPeoplePermissions(resources.accounts, resources.review_authority)
    item = ItemLocation(kind=ProjectItemKind.PROMPT, item_id=ItemId.generate())
    people = [UserId.parse(administrator), UserId.parse(recipient)]
    assert world.client.portal is not None
    asked = world.client.portal.call(
        permissions.curating, ProjectId.parse(world.project_id), people, [item]
    )
    assert asked == frozenset({UserId.parse(administrator)})
    commenters = world.client.portal.call(
        permissions.may_comment, ProjectId.parse(world.project_id), people
    )
    assert commenters == frozenset(people)
