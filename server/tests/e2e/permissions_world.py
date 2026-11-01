"""A fictional installation for the permissions pages (groups as permission sets, accounts.md
GS-1 to GS-6; the redesign's screens R3-3), staged through the real HTTP API of a running DMW
stack, for `just sandbox walk` (S7) and the critique rounds' screenshots.

    python -m tests.e2e.permissions_world --sandbox-stage

reads `SANDBOX_ORIGIN` (the web origin; the API is at `<origin>/api`), `SANDBOX_SETUP_TOKEN`
and `SANDBOX_SEED_OUT`, and writes `accounts.json` (the personas a walk signs in as) and
`pages.json` (the pages by name, ids and invitation tokens filled in) there. It reads no mail
and needs nothing in the server's process: where the server sends no mail, an administrator's
invitation is active at once (PP-D2), and a sign-up waits for an administrator. Fictional
people, groups and projects only.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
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
        project: str | None,
        role: str = "reader",
        groups: tuple[str, ...] = (),
        account_role: str = "member",
    ) -> str:
        membership = None if project is None else {"project_id": project, "role": role}
        body = {
            "email": email,
            "account_role": account_role,
            "membership": membership,
            "groups": list(groups),
        }
        issued = self.call("POST", "/accounts/invitations", body, status=201, token=token)
        return _text(at(issued, "acceptance_token"))

    def accept(self, acceptance_token: str, name: str) -> object:
        body = {"acceptance_token": acceptance_token, "password": PASSWORD, "display_name": name}
        return self.call("POST", "/accounts/invitations/acceptance", body, status=201)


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
    api.call("POST", "/projects", {"name": "Letters of Sonstwo"}, status=201, token=admin)
    settings_path = f"/projects/{register}/settings"
    project_settings = api.call("GET", settings_path, token=admin)
    kinds = [_text(kind) for kind in each(project_settings, "curatable_item_kinds")]
    # One rule changed with a reason, beside the ones still at the installation's defaults.
    rules = at(project_settings, "rules")
    assert isinstance(rules, dict)
    hosted = {**rules, "personal_skills_in_shared_threads": True}
    rule_change = {"rules": hosted, "reason": "Hosts may bring their own skills here."}
    api.call("PUT", settings_path, rule_change, token=admin)

    def grants(*permissions: str, curate: list[str] | None = None) -> list[dict[str, str | None]]:
        plain = [{"permission": permission, "item_kind": None} for permission in permissions]
        return plain + [{"permission": "curate", "item_kind": kind} for kind in curate or []]

    def group(name: str, parent: str | None = None) -> str:
        created = api.call(
            "POST", "/accounts/groups", {"name": name, "parent_id": parent}, status=201, token=admin
        )
        return _text(at(created, "group_id"))

    # Groups as permission sets (accounts.md GS-1 to GS-5), as the redesign's screens show them.
    historians = group("Historians")
    assistants = group("Student assistants", historians)
    keys_reason = "Historians run the regest extraction on the server's keys."
    historians_set = {"grants": grants("view", "propose", "server_keys"), "reason": keys_reason}
    historians_grants = f"/accounts/groups/{historians}/grants"
    api.call("PUT", historians_grants, historians_set, status=204, token=admin)
    reviewers = _text(
        at(
            api.call(
                "POST",
                f"/projects/{register}/groups",
                {"name": "Reviewers", "grants": grants("view", curate=kinds[2:3])},
                status=201,
                token=admin,
            ),
            "group_id",
        )
    )
    included = {"overrides": [{**grant, "override": "on"} for grant in grants(curate=kinds[:2])]}
    inclusion = f"/projects/{register}/access/included/{historians}"
    api.call("PUT", inclusion, included, status=204, token=admin)
    access = api.call("GET", f"/projects/{register}/access", token=admin)
    starter = {
        _text(at(listed, "system")): _text(at(listed, "group_id"))
        for listed in each(access, "groups")
        if at(listed, "system") is not None
    }
    contributors_set = {"grants": grants("view", "propose", "release")}
    api.call(
        "PUT",
        f"/accounts/groups/{starter['contributors']}/grants",
        contributors_set,
        status=204,
        token=admin,
    )
    order = [
        starter["project_administrators"],
        starter["curators"],
        reviewers,
        starter["contributors"],
        historians,
        starter["readers"],
    ]
    reorder = {"group_ids": order, "revision": at(access, "revision")}
    api.call("PUT", f"/projects/{register}/access/order", reorder, token=admin)

    users: dict[str, str] = {}
    for email, name in (LEAD, READER, CONTRIBUTOR, BY_GROUP, INNER_GROUP):
        accepted = api.accept(api.invite(admin, email, project=None), name)
        assert at(accepted, "user", "state") == "active", accepted
        users[email] = _text(at(accepted, "user", "id"))
    for group_id, email in (
        (starter["project_administrators"], LEAD[0]),
        (starter["readers"], READER[0]),
        (starter["contributors"], CONTRIBUTOR[0]),
        (reviewers, CONTRIBUTOR[0]),
        (historians, BY_GROUP[0]),
        (assistants, INNER_GROUP[0]),
    ):
        api.call(
            "POST",
            f"/accounts/groups/{group_id}/members",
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
            lead, INVITED_BY_LEAD[0], project=register, role="contributor", groups=(reviewers,)
        ),
        INVITED_BY_LEAD[1],
    )
    preview = api.invite(admin, "gustav.gast@example.org", project=register, groups=(historians,))
    api.invite(admin, "olga.oberhaupt@example.org", project=None, account_role="administrator")
    to_accept = {
        language: api.invite(
            admin, f"ida.{language}@example.org", project=register, groups=(historians,)
        )
        for language in ("en", "de")
    }

    def persona(person: tuple[str, str]) -> dict[str, str]:
        return {"email": person[0], "name": person[1], "password": PASSWORD}

    accounts = {"admin": persona(ADMINISTRATOR), "lead": persona(LEAD), "reader": persona(READER)}
    pages = {
        "accounts": "/administration/accounts",
        "groups": "/administration/groups",
        "group": f"/administration/groups/{historians}",
        "installation": "/administration/installation",
        "project-settings": f"/projects/{register}/settings/access",
        "project-group": f"/projects/{register}/settings/access/groups/{starter['contributors']}",
        "included-group": f"/projects/{register}/settings/access/groups/{historians}",
        "access-panel": f"/projects/{register}/settings/access?person={users[BY_GROUP[0]]}",
        "project-rules": f"/projects/{register}/settings/rules",
        "invitation": f"/invitation#token={preview}",
        **{
            f"accept-{language}": f"/invitation#token={token}"
            for language, token in to_accept.items()
        },
        "sign-in": "/login",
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
