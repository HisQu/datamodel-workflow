"""A project's members in route tests of who reads which Run: a fictional member with their own
sign-in, a Run they start, and a group whose permissions are switched."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import join_project_group, project_group_id
from tests.api.threads_setup import PASSWORD
from tests.support import at, facts_of

if TYPE_CHECKING:
    from dmw.accounts import SystemGroup
    from tests.api.threads_setup import ApiWorld


class Member:
    """A fictional member's bearer headers, and a cookie session for the live socket."""

    def __init__(self, world: ApiWorld, name: str, *groups: SystemGroup) -> None:
        email = f"{name.lower()}.fictional@example.invalid"
        client = world.client
        invitation = client.post(
            "/api/accounts/invitations",
            headers=world.headers,
            json={"email": email, "account_role": "member"},
        )
        assert invitation.status_code == 201, invitation.text
        accepted = client.post(
            "/api/accounts/invitations/acceptance",
            json={
                "acceptance_token": invitation.json()["acceptance_token"],
                "password": PASSWORD,
                "display_name": f"{name} Fictional",
            },
        )
        assert accepted.status_code == 201, accepted.text
        verify_and_approve(client, email, world.headers)
        self.user_id = str(accepted.json()["user"]["id"])
        for group in groups:
            join_project_group(client, world.headers, world.project_id, group, self.user_id)
        bearer = client.post(
            "/api/accounts/sessions",
            json={"email": email, "password": PASSWORD, "transport": "bearer"},
        )
        assert bearer.status_code == 201, bearer.text
        self.headers = {"Authorization": f"Bearer {bearer.json()['session_token']}"}
        cookie = client.post(
            "/api/accounts/sessions",
            json={"email": email, "password": PASSWORD, "transport": "cookie"},
        )
        assert cookie.status_code == 201, cookie.text
        self.cookie = f"dmw_session={cookie.cookies['dmw_session']}"
        self.session_tag = str(cookie.json()["session"]["session_tag"])
        client.cookies.clear()


def start_run(world: ApiWorld, headers: dict[str, str], title: str, workflow: str | None) -> str:
    facts = facts_of(world.thread_body)
    started = world.client.post(
        f"/api/projects/{world.project_id}/threads",
        json={
            "title": title,
            "workflow": workflow,
            "bindings": facts["bindings"],
            "settings": facts["settings"],
            "client_request_id": title.lower().replace(" ", "-"),
        },
        headers=headers,
    )
    assert started.status_code == 201, started.text
    return str(at(started.json(), "thread_id"))


def switch_off(world: ApiWorld, group: SystemGroup, *keep: str) -> None:
    group_id = project_group_id(world.client, world.headers, world.project_id, group)
    switched = world.client.put(
        f"/api/accounts/groups/{group_id}/grants",
        json={"grants": [{"permission": permission} for permission in keep]},
        headers=world.headers,
    )
    assert switched.status_code == 204, switched.text
