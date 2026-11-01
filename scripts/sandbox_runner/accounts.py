"""The sandbox's two fictional people, made through the app's own API: Ada Curator, the first
administrator, and Konrad Quellenfeld, an approved historian. Their passwords are made for one
seed, kept with its snapshot and never printed. Moved from wf-sandbox's sandbox.py."""

from __future__ import annotations

import json
import secrets
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Final

from . import SandboxError

REQUEST_SECONDS: Final = 60
ADMINISTRATOR: Final = ("ada.curator@example.invalid", "Ada Curator")
HISTORIAN: Final = ("konrad.quellenfeld@example.invalid", "Konrad Quellenfeld")


@dataclass(frozen=True, slots=True)
class Account:
    email: str
    name: str
    password: str


@dataclass(frozen=True, slots=True)
class Accounts:
    """Both people; the file form is the one the walk helpers read (role: email, name, password)."""

    administrator: Account
    historian: Account
    historian_id: str

    def to_json(self) -> str:
        people = {
            "administrator": _person(self.administrator),
            "historian": {**_person(self.historian), "id": self.historian_id},
        }
        return json.dumps(people, indent=2)  # noqa: TID251 - the job runs on bare Python


def _person(account: Account) -> dict[str, str]:
    return {"email": account.email, "name": account.name, "password": account.password}


def _new(person: tuple[str, str]) -> Account:
    email, name = person
    return Account(email=email, name=name, password=f"Fictional-{secrets.token_hex(8)}-Walk!")


def create(origin: str, setup_token: str) -> Accounts:
    """Ada as the first administrator; Konrad invited by her, accepted and approved."""
    administrator, historian = _new(ADMINISTRATOR), _new(HISTORIAN)
    api(
        origin,
        "POST",
        "/accounts/first-administrator",
        {
            "setup_token": setup_token,
            "email": administrator.email,
            "password": administrator.password,
            "display_name": administrator.name,
        },
    )
    token = session_token(origin, administrator)
    invitation = api(
        origin,
        "POST",
        "/accounts/invitations",
        {"email": historian.email, "account_role": "member"},
        token,
    )
    accepted = api(
        origin,
        "POST",
        "/accounts/invitations/acceptance",
        {
            "acceptance_token": text_at(invitation, "acceptance_token"),
            "password": historian.password,
            "display_name": historian.name,
        },
    )
    historian_id = text_at(accepted, "user", "id")
    # An administrator's invitation needs no approval (F133, PP-D1): only others wait here.
    if text_at(accepted, "user", "state") != "active":
        api(origin, "POST", f"/accounts/users/{historian_id}/approve", {}, token)
    return Accounts(administrator=administrator, historian=historian, historian_id=historian_id)


def add_member(origin: str, accounts: Accounts, project_name: str, system_group: str) -> None:
    """Konrad joins the project's own group of that `system` value (permissions revision 3: a
    project's roles became its starter groups, and a person joins a group, not a role)."""
    token = session_token(origin, accounts.administrator)
    projects = api(origin, "GET", "/projects", None, token)
    found = [
        project
        for project in (projects if isinstance(projects, list) else [])
        if isinstance(project, dict) and project.get("name") == project_name
    ]
    if len(found) != 1:
        message = f"the seed made no single project named {project_name}"
        raise SandboxError(message)
    project_id = text_at(found[0], "id")
    access = api(origin, "GET", f"/projects/{project_id}/access", None, token)
    listed = access.get("groups", []) if isinstance(access, dict) else []
    groups = [
        group
        for group in listed
        if isinstance(group, dict)
        and group.get("system") == system_group
        and group.get("project_id") == project_id
    ]
    if len(groups) != 1:
        message = f"{project_name} has no single own group {system_group}"
        raise SandboxError(message)
    group_id = text_at(groups[0], "group_id")
    member = {"user_id": accounts.historian_id}
    api(origin, "POST", f"/accounts/groups/{group_id}/members", member, token)


def session_token(origin: str, account: Account) -> str:
    body = {"email": account.email, "password": account.password, "transport": "bearer"}
    return text_at(api(origin, "POST", "/accounts/sessions", body), "session_token")


def api(
    origin: str, method: str, path: str, body: object = None, token: str | None = None
) -> object:
    """One request to the sandbox's own API; SandboxError with the answer's start on a failure."""
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(  # noqa: S310 - the sandbox's own loopback origin
        f"{origin}/api{path}",
        method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),  # noqa: TID251
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_SECONDS) as response:  # noqa: S310
            raw = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:600]
        message = f"{method} {path}: {error.code} {detail}"
        raise SandboxError(message) from error
    except OSError as error:
        message = f"{method} {path}: {error}"
        raise SandboxError(message) from error
    return json.loads(raw) if raw else None


def text_at(value: object, *keys: str) -> str:
    """The text at `keys` in an API answer, or SandboxError naming the path."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, str):
        message = f"the API's answer has no text at {'.'.join(keys)}"
        raise SandboxError(message)
    return value
