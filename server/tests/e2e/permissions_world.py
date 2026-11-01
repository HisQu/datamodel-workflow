"""A fictional installation for the permissions pages (F133; groups as permission sets,
permissions revision 3), staged through the real HTTP API of a running DMW stack, for
`just sandbox walk` (S7) and the critique rounds' screenshots.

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


def _grants(*permissions: str, curating: list[str] | tuple[str, ...] = ()) -> list[object]:
    return [
        *({"permission": permission} for permission in permissions),
        *({"permission": "curate", "item_kind": kind} for kind in curating),
    ]


def _rules_and_groups(api: _Api, admin: str, register: str) -> tuple[str, str, str]:
    """One rule changed with a reason; Historians (and Student assistants inside it), included
    in the register; the register's Reviewers; Contributors who release; Newcomers, whom new
    accounts join. Historians, Student assistants and Reviewers, by ID."""
    settings_path = f"/projects/{register}/settings"
    project_settings = api.call("GET", settings_path, token=admin)
    kinds = [_text(kind) for kind in each(project_settings, "curatable_item_kinds")]
    # One rule changed with a reason, beside the ones still at the installation's defaults.
    rules = at(project_settings, "rules")
    assert isinstance(rules, dict)
    merge_rules = at(rules, "merge_rules")
    assert isinstance(merge_rules, dict)
    stricter = {"contributor": "never", "project_administrator": "never"}
    reviewed = {**rules, "merge_rules": {**merge_rules, "executable": stricter}}
    rule_change = {"rules": reviewed, "reason": "Every tool gets a second look."}
    api.call("PUT", settings_path, rule_change, token=admin)

    def group(name: str, parent: str | None = None, given: list[object] | None = None) -> str:
        body = {"name": name, "parent_id": parent, "grants": given or []}
        created = api.call("POST", "/accounts/groups", body, status=201, token=admin)
        return _text(at(created, "group_id"))

    historians = group("Historians", given=_grants("view", "propose", curating=kinds[:2]))
    assistants = group("Student assistants", historians)
    newcomers = group("Newcomers")
    made = api.call(
        "POST",
        f"/projects/{register}/groups",
        {"name": "Reviewers", "grants": _grants(curating=kinds[2:3])},
        status=201,
        token=admin,
    )
    reviewers = _text(at(made, "group_id"))
    # The register includes Historians: its grants apply there, and reach Student assistants.
    api.call(
        "PUT",
        f"/projects/{register}/access/included/{historians}",
        {"overrides": [], "reason": None},
        status=204,
        token=admin,
    )
    # Contributors release too: their starter group gets Releases.
    access = api.call("GET", f"/projects/{register}/access", token=admin)
    (contributors,) = (
        _text(at(listed, "group_id"))
        for listed in each(access, "groups")
        if at(listed, "system") == "contributors"
    )
    api.call(
        "PUT",
        f"/accounts/groups/{contributors}/grants",
        {"grants": _grants("view", "propose", "release"), "reason": None},
        status=204,
        token=admin,
    )
    # New accounts join "Newcomers" from now on (GP-3), with a reason as every change.
    records = each(api.call("GET", "/accounts/installation-settings", token=admin))
    settings = at(records[-1], "settings")
    assert isinstance(settings, dict)
    change = {
        "settings": {**settings, "new_account_groups": [newcomers]},
        "reason": "New accounts start in Newcomers.",
    }
    api.call("PUT", "/accounts/installation-settings", change, token=admin)
    return historians, assistants, reviewers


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
    historians, assistants, reviewers = _rules_and_groups(api, admin, register)

    roles = {LEAD: "project_administrator", READER: "reader", CONTRIBUTOR: "contributor"}
    users: dict[str, str] = {}
    for email, name in (LEAD, READER, CONTRIBUTOR, BY_GROUP, INNER_GROUP):
        role = roles.get((email, name))
        accepted = api.accept(
            api.invite(admin, email, project=register if role else None, role=role or "reader"),
            name,
        )
        assert at(accepted, "user", "state") == "active", accepted
        users[email] = _text(at(accepted, "user", "id"))
    for group_id, email in (
        (historians, BY_GROUP[0]),
        (assistants, INNER_GROUP[0]),
        (reviewers, CONTRIBUTOR[0]),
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
        "installation": "/administration/installation",
        "project-settings": f"/projects/{register}/settings",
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
