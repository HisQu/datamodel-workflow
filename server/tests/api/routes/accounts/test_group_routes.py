"""Permission groups over HTTP (F18, built provisionally): a project gives a group a role,
the role reaches the groups inside it, a person holds the strongest role they are given,
and every grant is in the permission history. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.account_signup import verify_and_approve
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import (
    PASSWORD,
    READER_EMAIL,
    _log_in,
    _project_with_reader,
)
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration

OUTSIDER_EMAIL = "cy.fictional@example.invalid"


def test_a_project_gives_groups_roles(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _groups(client)
    finally:
        release_test_database(settings)


def test_an_invitation_link_says_what_it_gives(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, _, _ = _project_with_reader(client)
            editors = _group_id(
                client.post("/api/accounts/groups", headers=administrator, json={"name": "Editors"})
            )
            given = client.put(
                f"/api/projects/{project_id}/groups/{editors}/role",
                headers=administrator,
                json={"role": "contributor"},
            )
            assert given.status_code == 204, given.text
            _invitation_preview(client, administrator, project_id, editors)
    finally:
        release_test_database(settings)


def _groups(client: TestClient) -> None:
    project_id, administrator, _, reader = _project_with_reader(client)
    outsider, outsider_id = _account_without_project(client, administrator)
    _, reader_id = _log_in(client, READER_EMAIL)
    project = f"/api/projects/{project_id}"

    editors = _group_id(
        client.post("/api/accounts/groups", headers=administrator, json={"name": "Editors"})
    )
    juniors = _group_id(
        client.post(
            "/api/accounts/groups",
            headers=administrator,
            json={"name": "Junior editors", "parent_id": editors},
        )
    )
    mine = client.post("/api/accounts/groups", headers=reader, json={"name": "Mine"})
    _problem(mine, "permission_denied")
    cycle = client.put(
        f"/api/accounts/groups/{editors}",
        headers=administrator,
        json={"name": "Editors", "parent_id": juniors},
    )
    _problem(cycle, "invalid_value")
    for user_id in (outsider_id, reader_id):
        added = client.post(
            f"/api/accounts/groups/{juniors}/members",
            headers=administrator,
            json={"user_id": user_id},
        )
        assert added.status_code == 204, added.text
    _problem(client.get(project, headers=outsider), "permission_denied")

    # A role given to the outer group reaches the inner group's members.
    role = f"{project}/groups/{editors}/role"
    _problem(client.put(role, headers=reader, json={"role": "contributor"}), "permission_denied")
    given = client.put(role, headers=administrator, json={"role": "contributor"})
    assert given.status_code == 204, given.text
    assert "propose_change" in each(_ok(client.get(project, headers=outsider)), "permitted_actions")
    listed = each(_ok(client.get("/api/projects", headers=outsider)))
    assert project_id in {at(item, "id") for item in listed}
    # The reader holds the strongest role given: their own reader role, or the group's.
    assert "propose_change" in each(_ok(client.get(project, headers=reader)), "permitted_actions")
    groups = each(_ok(client.get(f"{project}/groups", headers=reader)))
    assert [(at(item, "name"), at(item, "role")) for item in groups] == [("Editors", "contributor")]
    reached = {at(person, "user_id") for person in each(groups[0], "people_reached")}
    assert reached == {outsider_id, reader_id}

    # A project's own group is given roles in that project only.
    own = _group_id(
        client.post(f"{project}/groups", headers=administrator, json={"name": "Reviewers"})
    )
    other = at(
        _ok(client.post("/api/projects", headers=administrator, json={"name": "Other"}), 201), "id"
    )
    elsewhere = client.put(
        f"/api/projects/{other}/groups/{own}/role", headers=administrator, json={"role": "reader"}
    )
    _problem(elsewhere, "invalid_value")

    # Removing the inner group takes the role from its members; the history keeps the grant.
    _problem(
        client.delete(f"/api/accounts/groups/{editors}", headers=administrator), "invalid_value"
    )
    removed = client.delete(f"/api/accounts/groups/{juniors}", headers=administrator)
    assert removed.status_code == 204, removed.text
    _problem(client.get(project, headers=outsider), "permission_denied")
    taken = client.delete(role, headers=administrator)
    assert taken.status_code == 204, taken.text
    history = each(_ok(client.get(f"{project}/permission-history", headers=administrator)))
    group_lines = [
        (at(line, "change"), at(line, "group", "name"), at(line, "role"))
        for line in history
        if at(line, "group") is not None
    ]
    assert group_lines == [
        ("group_role_granted", "Editors", "contributor"),
        ("group_role_revoked", "Editors", None),
    ]


def _invitation_preview(
    client: TestClient, administrator: dict[str, str], project_id: object, editors: object
) -> None:
    """F133: an invitation's link says what its holder will hold, with the ontology's words for
    the kinds they will curate and no others; once withdrawn, only that."""
    curation = client.put(
        f"/api/projects/{project_id}/groups/{editors}/curation",
        headers=administrator,
        json={"kinds": ["tool"]},
    )
    assert curation.status_code == 204, curation.text
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={
            "email": "dee.fictional@example.invalid",
            "account_role": "member",
            "membership": {"project_id": project_id, "role": "reader"},
            "groups": [editors],
        },
    )
    link = {"acceptance_token": at(_ok(invitation, 201), "acceptance_token")}

    preview = at(_ok(client.post("/api/accounts/invitations/preview", json=link)), "preview")
    assert at(preview, "holding", "role") == "contributor"
    words = at(preview, "kind_words")
    tool = at(words, "item_kinds", "tool")
    assert at(words, "item_kinds") == {"tool": tool}
    (term,) = each(words, "terms")
    assert at(term, "iri") == tool
    assert "de" in {at(label, "language") for label in each(term, "labels")}
    assert (at(words, "step_kinds"), at(words, "step_kind_axes")) == ({}, {})
    # An invitation whose holder curates nothing carries no words at all.
    nothing = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={
            "email": "eli.fictional@example.invalid",
            "account_role": "member",
            "membership": None,
        },
    )
    bare = {"acceptance_token": at(_ok(nothing, 201), "acceptance_token")}
    bare_words = at(_ok(client.post("/api/accounts/invitations/preview", json=bare)), "preview")
    assert {
        field: at(bare_words, "kind_words", field)
        for field in ("terms", "item_kinds", "step_kinds", "step_kind_axes")
    } == {"terms": [], "item_kinds": {}, "step_kinds": {}, "step_kind_axes": {}}

    revoked = client.post(
        f"/api/accounts/invitations/{at(_ok(invitation, 201), 'invitation', 'id')}/revoke",
        headers=administrator,
    )
    assert revoked.status_code == 200, revoked.text
    finished = _ok(client.post("/api/accounts/invitations/preview", json=link))
    assert finished == {"state": "revoked", "preview": None}


def _account_without_project(
    client: TestClient, administrator: dict[str, str]
) -> tuple[dict[str, str], str]:
    invitation = _ok(
        client.post(
            "/api/accounts/invitations",
            headers=administrator,
            json={"email": OUTSIDER_EMAIL, "account_role": "member", "membership": None},
        ),
        201,
    )
    _ok(
        client.post(
            "/api/accounts/invitations/acceptance",
            json={
                "acceptance_token": at(invitation, "acceptance_token"),
                "password": PASSWORD,
                "display_name": "Cy Fictional",
            },
        ),
        201,
    )
    verify_and_approve(client, OUTSIDER_EMAIL, administrator)
    return _log_in(client, OUTSIDER_EMAIL)


def _group_id(response: httpx.Response) -> object:
    return at(_ok(response, 201), "group_id")


def _ok(response: httpx.Response, status: int = 200) -> object:
    assert response.status_code == status, response.text
    body: object = response.json()
    return body


def _problem(response: httpx.Response, code: str) -> None:
    assert at(response.json(), "code") == code, response.text
