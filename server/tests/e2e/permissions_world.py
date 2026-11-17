"""A fictional installation for the permissions pages (groups as permission sets, accounts.md
GS-1 to GS-7; the redesign's screens R3-3), staged through the real HTTP API of a running DMW
stack, for `just sandbox walk` (S7) and the critique rounds' screenshots.

    python -m tests.e2e.permissions_world --sandbox-stage

reads `SANDBOX_ORIGIN` (the web origin; the API is at `<origin>/api`), `SANDBOX_SETUP_TOKEN`
and `SANDBOX_SEED_OUT`, and writes `accounts.json` (the personas a walk signs in as) and
`pages.json` (the pages by name, ids and invitation tokens filled in) there. It reads no mail
and needs nothing in the server's process: where the server sends no mail, an administrator's
invitation is active at once (PP-D2), and a sign-up waits for an administrator. Fictional
people, groups and projects only.

Join links into the register's Readers (#192.2), made by its lead: `join-link` admits two
people, for the walk's two joiners to use up; `join-link-used-up` was used up by a third;
`join-link-revoked` was revoked. An expired link cannot be staged: a link holds an hour at
least, and the server's clock is the system's.

The group new members join (Johannes, 17 Nov 09:07): the register chose its Reviewers, with a
reason, so `project-settings` starts Add people and a new join link there; Letters of Sonstwo
never chose, so `other-project-settings` starts them at its Readers; `project-group`'s own new
join link starts at Contributors, the group it is made from.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Final

from dmw.kernel.json_forms.readable import readable_json_text
from dmw.kernel.json_forms.wire import compact_json_text
from tests.support import at, each

PASSWORD: Final = "fictional-password-1234"  # noqa: S105 - fictional, a disposable stack's
"""Every persona's password: fictional, for a disposable stack only."""
TIMEOUT_SECONDS: Final = 60
ADMINISTRATOR: Final = ("ada.admin@example.org", "Ada Fiktiva")
LEAD: Final = ("bruno.beispiel@example.org", "Bruno Beispiel")
READER: Final = ("clara.muster@example.org", "Clara Muster")
CONTRIBUTOR: Final = ("dora.fiktiv@example.org", "Dora Fiktiv")
BY_GROUP: Final = ("emil.erfunden@example.org", "Emil Erfunden")
INNER_GROUP: Final = ("hanna.hypothese@example.org", "Hanna Hypothese")
SIGNED_UP: Final = ("frieda.neu@example.org", "Frieda Neu")
"""A sign-up waiting for an administrator; signed in by form, never as a persona."""
INVITED_BY_LEAD: Final = ("pia.projekt@example.org", "Pia Projekt")
"""Accepted a project administrator's invitation; waits for an administrator."""
FIRST_JOINER: Final = ("kai.kommend@example.org", "Kai Kommend")
SECOND_JOINER: Final = ("lena.lernend@example.org", "Lena Lernend")
"""In no project: the walk's two people who join through `join-link`."""
USED_UP_BY: Final = ("max.mitglied@example.org", "Max Mitglied")
"""Joined the register's Readers through `join-link-used-up`, its one use."""


def _text(value: object) -> str:
    assert isinstance(value, str), value
    return value


class _Api:
    """The stack's API as one fictional person after another, with a deadline per call."""

    def __init__(self, origin: str) -> None:
        self._origin = origin.rstrip("/")

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        *,
        status: int = 200,
        token: str | None = None,
    ) -> object:
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(  # noqa: S310 - the sandbox's own stack
            f"{self._origin}/api{path}",
            data=None if body is None else compact_json_text(body).encode("utf-8"),
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
                answered, content = response.status, response.read()
        except urllib.error.HTTPError as refused:
            answered, content = refused.code, refused.read()
        assert answered == status, f"{method} {path}: {answered} {content.decode('utf-8')}"
        return json.loads(content) if content else None

    def sign_in(self, email: str) -> str:
        session = self.call(
            "POST",
            "/accounts/sessions",
            {"email": email, "password": PASSWORD, "transport": "bearer"},
            status=201,
        )
        return _text(at(session, "session_token"))

    def invite(
        self,
        token: str,
        email: str,
        *,
        groups: tuple[str, ...] = (),
        account_role: str = "member",
    ) -> str:
        """An invitation carrying `groups` (GS-7); a project's group carries its project."""
        body = {"email": email, "account_role": account_role, "groups": list(groups)}
        issued = self.call("POST", "/accounts/invitations", body, status=201, token=token)
        return _text(at(issued, "acceptance_token"))

    def accept(self, acceptance_token: str, name: str) -> object:
        body = {"acceptance_token": acceptance_token, "password": PASSWORD, "display_name": name}
        return self.call("POST", "/accounts/invitations/acceptance", body, status=201)


def _grants(
    *permissions: str, curating: list[str] | tuple[str, ...] = ()
) -> list[dict[str, str | None]]:
    grants: list[dict[str, str | None]] = [
        {"permission": permission, "item_kind": None} for permission in permissions
    ]
    grants += [{"permission": "curate", "item_kind": kind} for kind in curating]
    return grants


def _rule_change(api: _Api, admin: str, register: str) -> list[str]:
    """One rule changed with a reason, beside the ones still at the installation's defaults,
    for the Rules tab; the kinds Curate can name."""
    settings_path = f"/projects/{register}/settings"
    project_settings = api.call("GET", settings_path, token=admin)
    rules = at(project_settings, "rules")
    assert isinstance(rules, dict)
    # The opposite of what the installation's defaults gave it, so it is a change either way.
    flipped = not rules["personal_skills_in_shared_threads"]
    changed = {**rules, "personal_skills_in_shared_threads": flipped}
    reason = (
        "Hosts may bring their own skills here." if flipped else "Shared Threads use shared skills."
    )
    rule_change = {"rules": changed, "reason": reason}
    api.call("PUT", settings_path, rule_change, token=admin)
    return [_text(kind) for kind in each(project_settings, "curatable_item_kinds")]


def _groups(api: _Api, admin: str, register: str) -> dict[str, str]:
    """The groups the redesign's screens show (R3-3; accounts.md GS-1 to GS-5), by name:
    Historians (View, Propose and the server's keys, with a reason) with Student assistants
    inside, included in the register with Curate switched on there for two kinds; the
    register's Reviewers (View, Curate one kind); Contributors with Releases; the register's
    list as the screens order it; and the starter groups by their system name."""
    kinds = _rule_change(api, admin, register)

    def group(name: str, parent: str | None = None) -> str:
        body = {"name": name, "parent_id": parent}
        created = api.call("POST", "/accounts/groups", body, status=201, token=admin)
        return _text(at(created, "group_id"))

    historians = group("Historians")
    assistants = group("Student assistants", historians)
    # The server's keys spend money, so they are switched on with a reason (GS-4, Q-SK-1).
    keys = {
        "grants": _grants("view", "propose", "server_keys"),
        "reason": "Historians run the regest extraction on the server's keys.",
    }
    api.call("PUT", f"/accounts/groups/{historians}/grants", keys, status=204, token=admin)
    made = api.call(
        "POST",
        f"/projects/{register}/groups",
        {"name": "Reviewers", "grants": _grants("view", curating=kinds[2:3])},
        status=201,
        token=admin,
    )
    reviewers = _text(at(made, "group_id"))
    curate_here = [{**grant, "override": "on"} for grant in _grants(curating=kinds[:2])]
    api.call(
        "PUT",
        f"/projects/{register}/access/included/{historians}",
        # Including Historians brings their server's keys here, which needs a reason too.
        {"overrides": curate_here, "reason": "Historians run agents here on the server's keys."},
        status=204,
        token=admin,
    )
    access = api.call("GET", f"/projects/{register}/access", token=admin)
    starter = {
        _text(at(listed, "system")): _text(at(listed, "group_id"))
        for listed in each(access, "groups")
        if at(listed, "system") is not None
    }
    releasing = {"grants": _grants("view", "propose", "release"), "reason": None}
    contributors = starter["contributors"]
    api.call("PUT", f"/accounts/groups/{contributors}/grants", releasing, status=204, token=admin)
    order = [
        starter["project_administrators"],
        starter["curators"],
        reviewers,
        contributors,
        historians,
        starter["readers"],
    ]
    reorder = {"group_ids": order, "revision": at(access, "revision")}
    api.call("PUT", f"/projects/{register}/access/order", reorder, token=admin)
    return {**starter, "historians": historians, "assistants": assistants, "reviewers": reviewers}


def _new_member_group(api: _Api, admin: str, register: str, group: str) -> None:
    """The register's new members join `group`, chosen with a reason (accounts.md ST-1)."""
    settings_path = f"/projects/{register}/settings"
    rules = at(api.call("GET", settings_path, token=admin), "rules")
    assert isinstance(rules, dict)
    assert rules["new_member_group"] is None, rules
    choice = {
        "rules": {**rules, "new_member_group": group},
        "reason": "Newcomers review first and move on once they know the register.",
    }
    api.call("PUT", settings_path, choice, token=admin)


def _join_links(api: _Api, lead: str, admin: str, project: str, group: str) -> dict[str, str]:
    """The join links the walks open, by page name: one that admits two people, one used up
    and one revoked, each into `group` (a join page's address carries the secret in its
    fragment, as the app's own addresses do)."""

    def make(maximum_uses: int) -> tuple[str, str]:
        body = {
            "project_id": project,
            "group_id": group,
            "lifetime_hours": 7 * 24,
            "maximum_uses": maximum_uses,
        }
        issued = api.call("POST", "/accounts/join-links", body, status=201, token=lead)
        return _text(at(issued, "link", "id")), _text(at(issued, "secret"))

    def address(secret: str) -> str:
        return f"/join#{urllib.parse.urlencode({'secret': secret})}"

    _, open_secret = make(2)
    _, used_up_secret = make(1)
    used_up_by = api.accept(api.invite(admin, USED_UP_BY[0]), USED_UP_BY[1])
    assert at(used_up_by, "user", "state") == "active", used_up_by
    joining = {"secret": used_up_secret}
    api.call("POST", "/accounts/join-links/join", joining, token=api.sign_in(USED_UP_BY[0]))
    revoked_id, revoked_secret = make(5)
    api.call("POST", f"/accounts/join-links/{revoked_id}/revoke", token=lead)
    return {
        "join-link": address(open_secret),
        "join-link-used-up": address(used_up_secret),
        "join-link-revoked": address(revoked_secret),
    }


def stage(api: _Api, setup_token: str) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """The installation, then the personas and pages a walk uses."""
    administrator = {
        "setup_token": setup_token,
        "email": ADMINISTRATOR[0],
        "password": PASSWORD,
        "display_name": ADMINISTRATOR[1],
    }
    api.call("POST", "/accounts/first-administrator", administrator, status=201)
    admin = api.sign_in(ADMINISTRATOR[0])
    register = _text(
        at(
            api.call("POST", "/projects", {"name": "Fictional register"}, status=201, token=admin),
            "id",
        )
    )
    other = api.call("POST", "/projects", {"name": "Letters of Sonstwo"}, status=201, token=admin)
    groups = _groups(api, admin, register)
    _new_member_group(api, admin, register, groups["reviewers"])

    # People invited into no project, then put into groups through the group routes.
    users: dict[str, str] = {}
    for email, name in (
        LEAD,
        READER,
        CONTRIBUTOR,
        BY_GROUP,
        INNER_GROUP,
        FIRST_JOINER,
        SECOND_JOINER,
    ):
        accepted = api.accept(api.invite(admin, email), name)
        assert at(accepted, "user", "state") == "active", accepted
        users[email] = _text(at(accepted, "user", "id"))
    for group_name, email in (
        ("project_administrators", LEAD[0]),
        ("readers", READER[0]),
        ("contributors", CONTRIBUTOR[0]),
        ("reviewers", CONTRIBUTOR[0]),
        ("historians", BY_GROUP[0]),
        ("assistants", INNER_GROUP[0]),
    ):
        api.call(
            "POST",
            f"/accounts/groups/{groups[group_name]}/members",
            {"user_id": users[email]},
            status=204,
            token=admin,
        )

    sign_up = {
        "email": SIGNED_UP[0],
        "password": PASSWORD,
        "display_name": SIGNED_UP[1],
        "locale": "en",
    }
    api.call("POST", "/accounts/registrations", sign_up, status=202)
    lead = api.sign_in(LEAD[0])
    api.accept(
        api.invite(
            lead,
            INVITED_BY_LEAD[0],
            groups=(groups["contributors"], groups["reviewers"]),
        ),
        INVITED_BY_LEAD[1],
    )
    historians = groups["historians"]
    # Into the register's Readers, with Historians, which the register includes.
    carried = (groups["readers"], historians)
    preview = api.invite(admin, "gustav.gast@example.org", groups=carried)
    api.invite(admin, "olga.oberhaupt@example.org", account_role="administrator")
    to_accept = {
        language: api.invite(admin, f"ida.{language}@example.org", groups=carried)
        for language in ("en", "de")
    }

    # The reader asks to propose changes, so the register's Access has a request to decide (GS-8).
    api.call(
        "POST",
        "/accounts/access-requests",
        {"project_id": register, "needs": "propose", "reason": "To correct the transcriptions"},
        status=201,
        token=api.sign_in(READER[0]),
    )

    def persona(person: tuple[str, str]) -> dict[str, str]:
        return {"email": person[0], "name": person[1], "password": PASSWORD}

    accounts = {
        "admin": persona(ADMINISTRATOR),
        "lead": persona(LEAD),
        "reader": persona(READER),
        "first-joiner": persona(FIRST_JOINER),
        "second-joiner": persona(SECOND_JOINER),
    }
    access = f"/projects/{register}/settings/access"
    pages = {
        "accounts": "/administration/accounts",
        "groups": "/administration/groups",
        "group": f"/administration/groups/{historians}",
        "installation": "/administration/installation",
        "project-settings": access,
        "other-project-settings": f"/projects/{_text(at(other, 'id'))}/settings/access",
        "project-group": f"{access}/groups/{groups['contributors']}",
        "included-group": f"{access}/groups/{historians}",
        "access-panel": f"{access}?person={users[BY_GROUP[0]]}",
        "project-rules": f"/projects/{register}/settings/rules",
        "runs": "/threads",
        "invitation": f"/invitation#token={preview}",
        **{
            f"accept-{language}": f"/invitation#token={token}"
            for language, token in to_accept.items()
        },
        "sign-in": "/login",
        **_join_links(api, lead, admin, register, groups["readers"]),
    }
    return accounts, pages


def main() -> int:
    if sys.argv[1:] != ["--sandbox-stage"]:
        sys.stderr.write(__doc__ or "")
        return 2
    out = Path(os.environ["SANDBOX_SEED_OUT"])
    accounts, pages = stage(_Api(os.environ["SANDBOX_ORIGIN"]), os.environ["SANDBOX_SETUP_TOKEN"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "accounts.json").write_bytes(readable_json_text(accounts).encode("utf-8"))
    (out / "pages.json").write_bytes(readable_json_text(pages).encode("utf-8"))
    sys.stdout.write(
        f"Staged the permissions world: {len(accounts)} personas, {len(pages)} pages.\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
