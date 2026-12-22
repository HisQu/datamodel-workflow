"""Asking for access over HTTP (accounts.md GS-8, "As built (slice 3, server)"): a refusal says
what is missing and who decides, the project's and the session's decisions say why an action
is closed, and `/api/accounts/access-requests` asks, lists, grants, declines and withdraws.
Fictional people only; a disposable database."""

from __future__ import annotations

import os
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api import application
from dmw.api.resources import ApplicationResources
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import readable_json_text
from tests.api.account_signup import signed_in_invitee
from tests.api.project_groups import project_group_id
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    READER_EMAIL,
    _log_in,
    _project_with_reader,
)
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration

REQUESTS = "/api/accounts/access-requests"
TIMED_READS = 20


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


@dataclass(frozen=True, slots=True)
class _World:
    """A project; its creator Ada, an administrator of the installation; Lea, one of the
    project's Administrators; Bo, one of its Readers; Olaf, in no project."""

    project_id: str
    admin: dict[str, str]
    lea: dict[str, str]
    bo: dict[str, str]
    bo_id: str
    olaf: dict[str, str]


def _world(client: TestClient) -> _World:
    project_id, admin, _, bo = _project_with_reader(client)
    _, bo_id = _log_in(client, READER_EMAIL)
    administrators = project_group_id(client, admin, project_id, SystemGroup.PROJECT_ADMINISTRATORS)
    lea, _ = signed_in_invitee(
        client, admin, "lea.lead@example.invalid", "Lea Lead", [administrators]
    )
    olaf, _ = signed_in_invitee(client, admin, "olaf.outside@example.invalid", "Olaf Outside")
    return _World(project_id, admin, lea, bo, bo_id, olaf)


def _refused(response: httpx.Response) -> object:
    assert response.status_code == 403, response.text
    assert at(response.json(), "code") == "permission_denied"
    return at(response.json(), "details")


def _decision(body: object, action: str) -> object:
    (found,) = (
        decision for decision in each(body, "decisions") if at(decision, "action") == action
    )
    return found


def _allowed_actions(body: object) -> list[str]:
    return sorted(
        str(at(decision, "action"))
        for decision in each(body, "decisions")
        if at(decision, "allowed")
    )


def test_a_refusal_says_what_is_missing_and_names_people_only_to_readers(
    client: TestClient,
) -> None:
    """GS-8: a refused `require` carries `{action, resource_kind, refusal, concern, remedy}`;
    the project's own people are named before the installation's administrators; names go only
    to someone who reads the project; an installation permission names nobody."""
    world = _world(client)
    project = f"/api/projects/{world.project_id}"
    rules = at(client.get(f"{project}/settings", headers=world.bo).json(), "rules")
    assert isinstance(rules, dict)
    stricter = {**rules, "personal_skills_in_shared_threads": True}

    by_reader = _refused(
        client.put(
            f"{project}/settings",
            headers=world.bo,
            json={"rules": stricter, "reason": "Fictional: hosts bring skills."},
        )
    )
    by_outsider = _refused(client.get(project, headers=world.olaf))
    at_installation = _refused(client.get("/api/accounts/groups", headers=world.bo))

    assert by_reader == {
        "action": "manage_project_settings",
        "resource_kind": "project",
        "refusal": "missing_permission",
        "concern": "viewer",
        "remedy": {
            "needs": "change_rules",
            "holders": ["Administrators"],
            "holder_groups": [{"name": "Administrators", "system": "project_administrators"}],
            "deciders": ["Lea Lead"],
            "can_request": True,
        },
    }
    assert at(by_outsider, "remedy") == {
        "needs": "view",
        "holders": [],
        "holder_groups": [],
        "deciders": [],
        "can_request": True,
    }, "someone who can't read the project hears no names"
    assert (at(at_installation, "resource_kind"), at(at_installation, "remedy")) == (
        "installation",
        {
            "needs": "manage_accounts",
            "holders": [],
            "holder_groups": [],
            "deciders": [],
            "can_request": False,
        },
    )


def test_the_project_and_the_session_say_why_each_action_is_closed(client: TestClient) -> None:
    """GS-8 and SOT-02: the overview and the session carry `decisions` beside
    `permitted_actions`: a block is A's own code with concern `state`; a missing grant is
    `missing_permission`, concern `viewer`, with its remedy."""
    world = _world(client)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    core = client.portal.call(resources.accounts.installation.own_dmw_project, None)

    as_reader = client.get(f"/api/projects/{world.project_id}", headers=world.bo).json()
    in_the_core = client.get(f"/api/projects/{core}", headers=world.admin).json()
    session = client.get("/api/accounts/sessions/current", headers=world.bo).json()

    propose = _decision(as_reader, "propose_change")
    assert (at(propose, "allowed"), at(propose, "refusal"), at(propose, "concern")) == (
        False,
        "missing_permission",
        "viewer",
    )
    assert at(propose, "remedy") == {
        "needs": "propose",
        "holders": ["Administrators", "Contributors"],
        "holder_groups": [
            {"name": "Administrators", "system": "project_administrators"},
            {"name": "Contributors", "system": "contributors"},
        ],
        "deciders": ["Lea Lead"],
        "can_request": True,
    }
    assert at(_decision(as_reader, "read_project"), "allowed") is True
    assert at(as_reader, "permitted_actions") == _allowed_actions(as_reader)
    for action, block in (("propose_change", "dmw_core"), ("delete_project", "not_deletable")):
        decision = _decision(in_the_core, action)
        assert (at(decision, "refusal"), at(decision, "concern"), at(decision, "remedy")) == (
            block,
            "state",
            None,
        ), action
    assert at(_decision(in_the_core, "read_project"), "allowed") is True
    assert at(in_the_core, "permitted_actions") == _allowed_actions(in_the_core)
    manage = _decision(session, "manage_accounts")
    assert (at(manage, "refusal"), at(manage, "remedy", "deciders")) == ("missing_permission", [])
    assert at(_decision(session, "create_project"), "allowed") is True
    assert at(session, "permitted_actions") == _allowed_actions(session)


def _ask(
    client: TestClient, headers: dict[str, str], project_id: str | None, needs: str
) -> httpx.Response:
    return client.post(
        REQUESTS,
        headers=headers,
        json={"project_id": project_id, "needs": needs, "reason": "Fictional: for the register."},
    )


def _rule(response: httpx.Response) -> object:
    assert response.status_code == 422, response.text
    return at(response.json(), "details", "rule")


def test_asking_is_only_for_what_one_lacks_and_someone_could_grant(client: TestClient) -> None:
    """GS-8: only what one lacks (`held`), a project permission in a project (`scope`), only
    View in a project one can't read (`view_first`), only what someone could grant
    (`nobody_decides`); one waiting request each."""
    world = _world(client)
    project = world.project_id

    asked = _ask(client, world.bo, project, "propose")
    again = _ask(client, world.bo, project, "propose")

    assert asked.status_code == 201, asked.text
    assert (at(asked.json(), "state"), at(asked.json(), "needs")) == ("pending", "propose")
    assert again.status_code == 409, again.text
    assert at(again.json(), "code") == "resource_already_exists"
    assert _rule(_ask(client, world.bo, project, "view")) == "held"
    assert _rule(_ask(client, world.bo, None, "propose")) == "scope"
    assert _rule(_ask(client, world.olaf, project, "propose")) == "view_first"
    assert _rule(_ask(client, world.bo, None, "manage_accounts")) == "nobody_decides"
    assert _ask(client, world.olaf, project, "view").status_code == 201
    mine = client.get(f"{REQUESTS}/mine", headers=world.bo).json()
    assert [(at(item, "needs"), at(item, "state")) for item in each(mine)] == [
        ("propose", "pending")
    ]


def test_whoever_may_grant_a_request_puts_the_person_into_a_group_it_offers(
    client: TestClient,
) -> None:
    """GS-8: the ones one may grant, with the groups each could go through, the one adding
    least first; granting goes through adding a member, so the history records it; a group
    not offered is refused; declining and withdrawing one's own work; another's is no one's to
    withdraw."""
    world = _world(client)
    project = world.project_id
    propose = at(_ask(client, world.bo, project, "propose").json(), "id")
    view = at(_ask(client, world.olaf, project, "view").json(), "id")
    readers = project_group_id(client, world.admin, project, SystemGroup.READERS)
    contributors = project_group_id(client, world.admin, project, SystemGroup.CONTRIBUTORS)

    to_decide = client.get(
        f"{REQUESTS}/to-decide", headers=world.lea, params={"project_id": project}
    ).json()
    by_asker = client.get(
        f"{REQUESTS}/to-decide", headers=world.bo, params={"project_id": project}
    ).json()

    offers = {at(item, "request", "id"): each(item, "offers") for item in each(to_decide)}
    assert set(offers) == {propose, view}
    assert at(offers[propose][0], "name") == "Contributors", "the one adding least first"
    assert at(offers[view][0], "name") == "Readers"
    assert at(offers[propose][0], "adds") == [{"project_id": project, "needs": "propose"}]
    assert by_asker == [], "only whoever may grant one sees it"

    through_readers = client.post(
        f"{REQUESTS}/{propose}/grant", headers=world.lea, json={"group_id": readers}
    )
    assert at(_refused(through_readers), "reason") == "not_offered"
    granted = client.post(
        f"{REQUESTS}/{propose}/grant", headers=world.lea, json={"group_id": contributors}
    )
    assert granted.status_code == 200, granted.text
    assert at(granted.json(), "state") == "granted"
    access = client.get(f"/api/projects/{project}/access", headers=world.lea).json()
    (listed,) = (g for g in each(access, "groups") if at(g, "group_id") == contributors)
    assert world.bo_id in each(listed, "member_ids")
    history = each(
        client.get(f"/api/projects/{project}/permission-history", headers=world.lea).json()
    )
    assert (at(history[-1], "change"), at(history[-1], "user", "user_id")) == (
        "group_member_added",
        world.bo_id,
    )

    declined = client.post(f"{REQUESTS}/{view}/decline", headers=world.lea)
    assert (declined.status_code, at(declined.json(), "state")) == (200, "declined")
    again = at(_ask(client, world.olaf, project, "view").json(), "id")
    by_another = client.post(f"{REQUESTS}/{again}/withdraw", headers=world.bo)
    assert (by_another.status_code, at(by_another.json(), "code")) == (404, "resource_not_found")
    withdrawn = client.post(f"{REQUESTS}/{again}/withdraw", headers=world.olaf)
    assert (withdrawn.status_code, at(withdrawn.json(), "state")) == (200, "withdrawn")


def test_switched_off_nobody_may_ask_and_waiting_requests_are_still_decided(
    client: TestClient,
) -> None:
    """GS-8's switch, the installation setting `access_requests`: off, asking is refused
    (`access_requests_off`), and a request already waiting can still be decided."""
    world = _world(client)
    waiting = at(_ask(client, world.olaf, world.project_id, "view").json(), "id")
    path = "/api/accounts/installation-settings"
    current = at(each(client.get(path, headers=world.admin).json())[-1], "settings")
    assert isinstance(current, dict)
    assert current["access_requests"] is True, "on by default"

    switched = client.put(
        path,
        headers=world.admin,
        json={"settings": {**current, "access_requests": False}, "reason": "Fictional: off."},
    )
    refused = _ask(client, world.bo, world.project_id, "propose")
    declined = client.post(f"{REQUESTS}/{waiting}/decline", headers=world.lea)

    assert switched.status_code == 200, switched.text
    assert at(_refused(refused), "reason") == "access_requests_off"
    outsider = _refused(client.get(f"/api/projects/{world.project_id}", headers=world.olaf))
    assert at(outsider, "remedy", "can_request") is False, "the refused project offers no Ask"
    assert (declined.status_code, at(declined.json(), "state")) == (200, "declined")
    without = {key: value for key, value in current.items() if key != "access_requests"}
    missing = client.put(
        path, headers=world.admin, json={"settings": without, "reason": "Fictional: no field."}
    )
    assert missing.status_code == 422, "the settings body names the switch"


def test_an_outsider_asks_to_join_where_the_project_refuses_them_and_opens_it_once_granted(
    client: TestClient,
) -> None:
    """FR-ACCESS-5 with GS-8, as the refused project's page uses them: someone in no group of the
    project, refused its read for lacking View, asks for View there; one of its managers grants
    it through Readers; the project then opens and is listed. An address that names no project
    is refused alike, names nobody and offers no Ask, and asking there finds no project."""
    world = _world(client)
    project = world.project_id
    refusal = _refused(client.get(f"/api/projects/{project}", headers=world.olaf))
    asked = _ask(client, world.olaf, project, str(at(refusal, "remedy", "needs")))
    assert asked.status_code == 201, asked.text
    (waiting,) = each(
        client.get(
            f"{REQUESTS}/to-decide", headers=world.lea, params={"project_id": project}
        ).json()
    )
    readers = at(each(waiting, "offers")[0], "group_id")
    granted = client.post(
        f"{REQUESTS}/{at(asked.json(), 'id')}/grant", headers=world.lea, json={"group_id": readers}
    )
    opened = client.get(f"/api/projects/{project}", headers=world.olaf)
    listed = client.get("/api/projects", headers=world.olaf).json()

    assert at(waiting, "requester_name") == "Olaf Outside"
    assert readers == project_group_id(client, world.admin, project, SystemGroup.READERS)
    assert granted.status_code == 200, granted.text
    assert opened.status_code == 200, opened.text
    assert project in [at(item, "id") for item in each(listed)]

    nowhere = str(ProjectId.generate())
    unknown = _refused(client.get(f"/api/projects/{nowhere}", headers=world.olaf))
    assert at(unknown, "remedy") == {
        "needs": "view",
        "holders": [],
        "holder_groups": [],
        "deciders": [],
        "can_request": False,
    }
    asked_nowhere = _ask(client, world.olaf, nowhere, "view")
    assert (asked_nowhere.status_code, at(asked_nowhere.json(), "code")) == (
        404,
        "resource_not_found",
    )


def _read_milliseconds(client: TestClient, headers: dict[str, str]) -> float:
    """The median time of `/waiting` over a few reads, in milliseconds."""
    took = []
    for _ in range(TIMED_READS):
        started = time.perf_counter()
        assert client.get(f"{REQUESTS}/waiting", headers=headers).status_code == 200
        took.append((time.perf_counter() - started) * 1000)
    return round(statistics.median(took), 1)


def test_where_requests_wait_is_served_for_whoever_may_grant_them(client: TestClient) -> None:
    """PRV-180: `/waiting` serves the scopes `waiting_scopes` finds, with the project's name and
    as many requests as `/to-decide` lists there; the asker is told of none. Every signed-in
    window reads it every two minutes, deciders or not, so the gate's lane keeps what one read
    takes with none waiting and with one (`$FLEET_OUT`, the orchestrator's measure of 22 Dec)."""
    world = _world(client)
    project = world.project_id
    none_waits = {
        "lead": _read_milliseconds(client, world.lea),
        "reader": _read_milliseconds(client, world.bo),
    }
    _ask(client, world.olaf, project, "view")
    one_waits = {
        "lead": _read_milliseconds(client, world.lea),
        "reader": _read_milliseconds(client, world.bo),
    }
    if out := os.environ.get("FLEET_OUT"):
        timings = {"none_waits_ms": none_waits, "one_waits_ms": one_waits, "reads": TIMED_READS}
        (Path(out) / "waiting-read-milliseconds.json").write_text(
            readable_json_text(timings), encoding="utf-8"
        )
    listed = client.get("/api/projects", headers=world.lea).json()
    (name,) = (at(item, "name") for item in each(listed) if at(item, "id") == project)

    waiting = client.get(f"{REQUESTS}/waiting", headers=world.lea)
    to_decide = client.get(
        f"{REQUESTS}/to-decide", headers=world.lea, params={"project_id": project}
    ).json()

    assert waiting.status_code == 200, waiting.text
    assert waiting.json() == [
        {"project_id": project, "project_name": name, "waiting": len(each(to_decide))}
    ]
    assert client.get(f"{REQUESTS}/waiting", headers=world.olaf).json() == []
