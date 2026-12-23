"""Permission groups over HTTP (permissions revision 3, GS-1): a project includes an
installation group, its grants reach the groups inside it, a person may do whatever any of
their groups allows, and every change is in the permission history. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api import application
from tests.api.account_signup import signed_in_invitee, verify_and_approve
from tests.api.project_groups import project_group_id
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
VIEW_AND_PROPOSE: Final = [{"permission": "view"}, {"permission": "propose"}]
NO_OVERRIDES: Final[dict[str, object]] = {"overrides": [], "reason": None}


def test_a_project_includes_groups_and_their_grants_reach_the_groups_inside(
    tmp_path: Path,
) -> None:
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
                client.post(
                    "/api/accounts/groups",
                    headers=administrator,
                    json={
                        "name": "Editors",
                        "grants": [
                            *VIEW_AND_PROPOSE,
                            {"permission": "curate", "item_kind": "tool"},
                        ],
                    },
                )
            )
            included = client.put(
                f"/api/projects/{project_id}/access/included/{editors}",
                headers=administrator,
                json=NO_OVERRIDES,
            )
            assert included.status_code == 204, included.text
            _invitation_preview(client, administrator, project_id, editors)
    finally:
        release_test_database(settings)


def test_every_signed_in_person_reads_what_new_projects_start_with(tmp_path: Path) -> None:
    """GS-5: every project starts with Administrators (View, Propose, Releases, Manage people
    and groups, Change rules, Delete), Curators (Curate every kind, See others' Runs, View),
    Contributors (View, Propose) and Readers (View), in that order; the same for everyone
    signed in. Curators show View since #334, as every project group gives it (PRV-173); the
    summary had left it out although a person in Curators only could then open the project."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, _, _, reader = _project_with_reader(client)
            kinds = each(
                _ok(client.get(f"/api/projects/{project_id}/settings", headers=reader)),
                "curatable_item_kinds",
            )

            starter = each(_ok(client.get("/api/accounts/starter-groups", headers=reader)))
            anonymous = client.get("/api/accounts/starter-groups")

            assert [(at(group, "system"), at(group, "name")) for group in starter] == [
                ("project_administrators", "Administrators"),
                ("curators", "Curators"),
                ("contributors", "Contributors"),
                ("readers", "Readers"),
            ]
            plain = {
                at(group, "system"): {
                    at(grant, "permission")
                    for grant in each(group, "grants")
                    if at(grant, "item_kind") is None
                }
                for group in starter
            }
            assert plain == {
                "project_administrators": {
                    "view",
                    "see_others_runs",
                    "propose",
                    "release",
                    "manage_people",
                    "change_rules",
                    "delete_project",
                },
                "curators": {"view", "see_others_runs"},
                "contributors": {"view", "see_others_runs", "propose"},
                "readers": {"view", "see_others_runs"},
            }
            (curators,) = (group for group in starter if at(group, "system") == "curators")
            curated = {at(grant, "item_kind") for grant in each(curators, "grants")} - {None}
            assert curated == set(kinds), "Curate for every kind"
            assert anonymous.status_code == 401, anonymous.text
    finally:
        release_test_database(settings)


def test_a_persons_panel_names_the_active_people_who_may_change_their_access(
    tmp_path: Path,
) -> None:
    """C12 (21923ae51): the panel names the active people in the groups that rank above the
    person and give Manage people and groups, the person aside."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, _, _ = _project_with_reader(client)
            _, reader_id = _log_in(client, READER_EMAIL)
            administrators = project_group_id(
                client, administrator, project_id, SystemGroup.PROJECT_ADMINISTRATORS
            )
            lea, _ = signed_in_invitee(
                client, administrator, "lea.lead@example.invalid", "Lea Lead", [administrators]
            )
            _, gone_id = signed_in_invitee(
                client, administrator, "max.gone@example.invalid", "Max Gone", [administrators]
            )
            disabled = client.post(f"/api/accounts/users/{gone_id}/disable", headers=administrator)
            assert disabled.status_code == 200, disabled.text

            panel = _ok(
                client.get(f"/api/projects/{project_id}/access/people/{reader_id}", headers=lea)
            )

            assert [at(manager, "display_name") for manager in each(panel, "managers")] == [
                "Ada Fictional",
                "Lea Lead",
            ], "the Administrators' active people; a disabled account isn't named"
    finally:
        release_test_database(settings)


def _groups(client: TestClient) -> None:
    project_id, administrator, _, reader = _project_with_reader(client)
    outsider, outsider_id = _account_without_project(client, administrator)
    _, reader_id = _log_in(client, READER_EMAIL)
    project = f"/api/projects/{project_id}"

    editors = _group_id(
        client.post(
            "/api/accounts/groups",
            headers=administrator,
            json={"name": "Editors", "grants": VIEW_AND_PROPOSE},
        )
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
    # An installation group gives project permissions only where a project includes it.
    _problem(client.get(project, headers=outsider), "permission_denied")

    # Grants of the outer group reach the inner group's members once the project includes it.
    included = f"{project}/access/included/{editors}"
    _problem(client.put(included, headers=reader, json=NO_OVERRIDES), "permission_denied")
    given = client.put(included, headers=administrator, json=NO_OVERRIDES)
    assert given.status_code == 204, given.text
    assert "propose_change" in each(_ok(client.get(project, headers=outsider)), "permitted_actions")
    listed = each(_ok(client.get("/api/projects", headers=outsider)))
    assert project_id in {at(item, "id") for item in listed}
    # The reader may do whatever any of their groups allows: Readers' View, Editors' Propose.
    assert "propose_change" in each(_ok(client.get(project, headers=reader)), "permitted_actions")
    access = _ok(client.get(f"{project}/access", headers=reader))
    (listed_editors,) = (g for g in each(access, "groups") if at(g, "group_id") == editors)
    assert set(each(listed_editors, "people_ids")) == {outsider_id, reader_id}

    # A project's own group serves that project only.
    own = _group_id(
        client.post(f"{project}/groups", headers=administrator, json={"name": "Reviewers"})
    )
    other = at(
        _ok(client.post("/api/projects", headers=administrator, json={"name": "Other"}), 201), "id"
    )
    elsewhere = client.put(
        f"/api/projects/{other}/access/included/{own}", headers=administrator, json=NO_OVERRIDES
    )
    _problem(elsewhere, "invalid_value")

    # Removing the inner group takes the grants from its members; the history keeps each change.
    _problem(
        client.delete(f"/api/accounts/groups/{editors}", headers=administrator), "invalid_value"
    )
    removed = client.delete(f"/api/accounts/groups/{juniors}", headers=administrator)
    assert removed.status_code == 204, removed.text
    _problem(client.get(project, headers=outsider), "permission_denied")
    excluded = client.delete(included, headers=administrator)
    assert excluded.status_code == 204, excluded.text
    history = each(_ok(client.get(f"{project}/permission-history", headers=administrator)))
    group_lines = [
        (at(line, "change"), at(line, "group", "name"))
        for line in history
        if at(line, "change") in {"group_included", "group_excluded"}
    ]
    assert group_lines == [("group_included", "Editors"), ("group_excluded", "Editors")]


def _invitation_preview(
    client: TestClient, administrator: dict[str, str], project_id: object, editors: object
) -> None:
    """F133: an invitation's link says what its holder will hold, with the ontology's words for
    the kinds they will curate and no others; once withdrawn, only that."""
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={
            "email": "dee.fictional@example.invalid",
            "account_role": "member",
            "groups": [
                project_group_id(client, administrator, str(project_id), SystemGroup.READERS),
                editors,
            ],
        },
    )
    link = {"acceptance_token": at(_ok(invitation, 201), "acceptance_token")}

    preview = at(_ok(client.post("/api/accounts/invitations/preview", json=link)), "preview")
    # Invited as a reader, Editors add proposing and curating tools.
    assert {
        (at(grant, "permission"), at(grant, "item_kind"))
        for grant in each(preview, "holding", "grants")
    } == {("view", None), ("see_others_runs", None), ("propose", None), ("curate", "tool")}
    assert at(preview, "holding", "groups") == ["Readers", "Editors"]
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
            json={"email": OUTSIDER_EMAIL, "account_role": "member"},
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
