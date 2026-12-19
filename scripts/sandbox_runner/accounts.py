"""The sandbox's two fictional people, made through the app's own API: Ada Curator, the first
administrator, and Konrad Quellenfeld, an approved historian, from the one cast and password maker
(server/tests/e2e/sandbox_cast.py). Their passwords are kept with the seed's snapshot and never
printed. Moved from wf-sandbox's sandbox.py."""

from __future__ import annotations

import importlib.util
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from gate_runner.common import ROOT

from . import SandboxError

if TYPE_CHECKING:
    from types import ModuleType

# PROVISIONAL (orchestrator, 19 Dec 2026), was 60. A change set's proposal and merge each check
# the whole version, the pinned library's content too, so on a stack whose library holds its full
# history a call took 58.6 s and a merge ran past 60 s (deploy rehearsal dmw-rehearse-4145d180-ca9b
# on khaleesi-wsl, its end-server.log; on live, idle, one merge took 14.7 s). About twice the
# slowest call that ended, since the one that failed has no measured end; inside the rehearsal's
# 75 min set-up deadline. Exit: back to 60 s when package proposal-cost lands (its done-criterion:
# the rehearsal passes with this at 60 s).
REQUEST_SECONDS: Final = 120


def _cast() -> ModuleType:
    """server/tests/e2e/sandbox_cast.py, loaded by its path: this tool runs on bare Python."""
    spec = importlib.util.spec_from_file_location(
        "sandbox_cast", ROOT / "server" / "tests" / "e2e" / "sandbox_cast.py"
    )
    if spec is None or spec.loader is None:
        message = "server/tests/e2e/sandbox_cast.py can't be loaded"
        raise SandboxError(message)
    module = importlib.util.module_from_spec(spec)
    sys.modules["sandbox_cast"] = module  # its dataclass looks its module up there
    spec.loader.exec_module(module)
    return module


CAST: Final = _cast()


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


def _new(person: str, *, held: bool) -> Account:
    cast = getattr(CAST, person)
    return Account(email=cast.email, name=cast.name, password=CAST.new_password(held=held))


def create(origin: str, setup_token: str, *, held: bool = False) -> Accounts:
    """Ada as the first administrator; Konrad invited by her, accepted and approved. A held
    stack's people get the cast's held password, every other seed's new ones."""
    administrator, historian = _new("ADA", held=held), _new("KONRAD", held=held)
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
