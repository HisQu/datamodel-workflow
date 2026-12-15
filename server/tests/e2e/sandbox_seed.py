"""What every staged world of `just sandbox walk` shares: its people, the files it leaves and the
`--sandbox-stage` entry (scripts/sandbox_runner/README.md, "A world of the app's own").

The sandbox runs a world as `python -m tests.e2e.<world> --sandbox-stage` in the server's
environment at the app's commit, in one of two shapes:

- `staged:`, before the server starts: `staged_in_process(stage)` gives the stage a test client
  on the sandbox's database (`DMW_LOCAL_CONFIGURATION_FILE`), where `build_api_world` makes its
  administrator and fake connector;
- `staged-over-api:`, against the started app: `staged_over_api(stage)` gives the stage the
  seeding API client at `SANDBOX_ORIGIN`, signed out, and the setup token `SANDBOX_SETUP_TOKEN`;
  the stage makes its people with `first_administrator` and `approved_member`.

Either way the stage returns its `Seed`, and its files go into `SANDBOX_SEED_OUT`:
`accounts.json` (`{"<person>": {"email", "name", "password"}}`, whom a walk's segments sign in
as) and `pages.json` (`{"<name>": "<path>"}`, the pages a walk opens). Fictional people only.

A walk's `after` module runs once the walk has ended, as `python -m <module> --sandbox-after`
against the still running app: `after_walk(step)` gives its step one of the seed's people
signed in over HTTP at `SANDBOX_ORIGIN` and the folder of the walk's results it writes into,
`SANDBOX_AFTER_OUT`.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import secrets
import sys
import traceback
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Final

import httpx2
from fastapi.testclient import TestClient
from pydantic import SecretStr

from dmw.accounts import AccountState
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from dmw.api.application import create_app
from dmw.entry_point import build_application
from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, UrllibTransport
from tests.api.project_groups import starter_group_in
from tests.api.threads_setup import EMAIL, PASSWORD, SERVER_ORIGIN
from tests.content.mongo_support import SETUP_TOKEN
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.accounts import ProjectRole
    from tests.api.threads_setup import ApiWorld

STAGE_FLAG: Final = "--sandbox-stage"
AFTER_FLAG: Final = "--sandbox-after"
AFTER_OUT_VARIABLE: Final = "SANDBOX_AFTER_OUT"
AFTER_SECONDS: Final = 120
"""How long one request of an `after` step may take."""
SEED_OUT_VARIABLE: Final = "SANDBOX_SEED_OUT"
ORIGIN_VARIABLE: Final = "SANDBOX_ORIGIN"
SETUP_TOKEN_VARIABLE: Final = "SANDBOX_SETUP_TOKEN"  # noqa: S105 - the variable's name
ACCOUNTS_FILE: Final = "accounts.json"
PAGES_FILE: Final = "pages.json"


@dataclass(frozen=True, slots=True)
class Person:
    """A fictional person a world can make."""

    email: str
    name: str


ADA: Final = Person("ada.curator@example.invalid", "Ada Curator")
"""The first administrator; the sandbox's own `rg-texts` seed makes her and Konrad too."""
KONRAD: Final = Person("konrad.quellenfeld@example.invalid", "Konrad Quellenfeld")
RITA: Final = Person("rita.lesefeld@example.invalid", "Rita Lesefeld")
BRUNO: Final = Person("bruno.beispiel@example.invalid", "Bruno Beispiel")
"""A project administrator, who may release under the shipped defaults (F17)."""
CLARA: Final = Person("clara.muster@example.invalid", "Clara Muster")
"""A reader of the project."""


@dataclass(frozen=True, slots=True)
class Account:
    """A person a world made: the password a walk signs in with, and their user ID."""

    person: Person
    password: str
    user_id: str


@dataclass(frozen=True, slots=True)
class Membership:
    """A project an invited person joins on accepting: its starter group of `role` (GS-5)."""

    project_id: str
    role: ProjectRole


@dataclass(frozen=True, slots=True)
class Seed:
    """What a world leaves its walks: its people, by the name a segment's `as` gives, and its
    pages by name."""

    accounts: Mapping[str, Account]
    pages: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class ApiSession:
    """A person signed in to the sandbox's app over HTTP: a client at its origin, and the
    headers that sign each request in. It reads as a test's `ApiWorld` does."""

    client: httpx2.Client
    headers: dict[str, str]


def first_administrator(api: DmwApiClient, person: Person, setup_token: str) -> Account:
    """`person` set up as the installation's first administrator, with a new password."""
    password = _new_password()
    body: JsonValue = {
        "setup_token": setup_token,
        "email": person.email,
        "password": password,
        "display_name": person.name,
    }
    made = api.json("POST", "/accounts/first-administrator", json_body=body)
    return Account(person, password, text_at(made, "id"))


def approved_member(
    administrator: DmwApiClient, person: Person, member_of: Membership | None = None
) -> Account:
    """`person` invited by a signed-in administrator, accepted and approved: a member who can
    sign in, and in `member_of`'s project the starter group of its role when given (GS-7)."""
    password = _new_password()
    groups: list[JsonValue] = (
        []
        if member_of is None
        else [
            starter_group_in(
                administrator.json("GET", f"/projects/{member_of.project_id}/access"),
                STARTER_GROUP_OF_ROLE[member_of.role],
            )
        ]
    )
    invitation = administrator.json(
        "POST",
        "/accounts/invitations",
        json_body={"email": person.email, "account_role": "member", "groups": groups},
    )
    acceptance: JsonValue = {
        "acceptance_token": text_at(invitation, "acceptance_token"),
        "password": password,
        "display_name": person.name,
    }
    accepted = DmwApiClient(administrator.transport).json(
        "POST", "/accounts/invitations/acceptance", json_body=acceptance
    )
    user_id = text_at(accepted, "user", "id")
    # Where accepting an administrator's invitation activates the account already, it needs no
    # approval; an account still pending does.
    if text_at(accepted, "user", "state") != AccountState.ACTIVE:
        administrator.json("POST", f"/accounts/users/{user_id}/approve", json_body={})
    return Account(person, password, user_id)


def signed_in(api: DmwApiClient, account: Account) -> DmwApiClient:
    """A client of the same stack, signed in as `account`."""
    client = DmwApiClient(api.transport)
    client.log_in(account.person.email, account.password)
    return client


def administrator(world: ApiWorld) -> Account:
    """The administrator `build_api_world` made, as an account a walk signs in as."""
    current = world.client.get("/api/accounts/sessions/current", headers=world.headers)
    assert current.status_code == 200, current.text
    user = at(current.json(), "user")
    return Account(Person(EMAIL, text_at(user, "display_name")), PASSWORD, text_at(user, "id"))


def text_at(value: object, *path: str | int) -> str:
    """The text at `path` in decoded JSON."""
    found = at(value, *path)
    assert isinstance(found, str), f"expected text at {path}"
    return found


def staged_in_process(
    stage: Callable[[TestClient], Seed], *, local_upstreams: bool = False, dmw_library: bool = False
) -> int:
    """`--sandbox-stage` for a `staged:` world: its stage on a test client of the sandbox's
    database, before the sandbox's server starts. The stage's administrator signs up with the
    test token and its fake connector signs in for the test origin; only staging uses them,
    never the sandbox's own server. `local_upstreams` lets the stage read a fictional upstream
    repository it made on disk, as tests do. `dmw_library` builds the app as the launchers do, so
    it installs the DMW library this release ships, for a seed that pins it."""
    if sys.argv[1:] != [STAGE_FLAG]:
        return _usage()
    configuration = Path(os.environ[LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE])
    settings = load_settings(local_configuration_file=configuration)
    accounts = settings.accounts.model_copy(
        update={"first_administrator_setup_token": SecretStr(SETUP_TOKEN)}
    )
    hub = settings.threads.connector_hub.model_copy(update={"public_origin": SERVER_ORIGIN})
    threads = settings.threads.model_copy(update={"connector_hub": hub})
    local = local_upstreams or settings.content.hosting.allow_local_mirrors
    hosting = settings.content.hosting.model_copy(update={"allow_local_mirrors": local})
    content = settings.content.model_copy(update={"hosting": hosting})
    staging = settings.model_copy(
        update={"accounts": accounts, "threads": threads, "content": content}
    )
    application = build_application(staging) if dmw_library else create_app(staging)
    with TestClient(application) as client:
        seed = stage(client)
    _write(seed)
    return 0


def staged_over_api(stage: Callable[[DmwApiClient, str], Seed]) -> int:
    """`--sandbox-stage` for a `staged-over-api:` world: its stage against the started app,
    signed out, with the installation's setup token."""
    if sys.argv[1:] != [STAGE_FLAG]:
        return _usage()
    api = DmwApiClient(UrllibTransport(os.environ[ORIGIN_VARIABLE]))
    _write(stage(api, os.environ[SETUP_TOKEN_VARIABLE]))
    return 0


def after_walk(
    step: Callable[[ApiSession, Path], None],
    *,
    person: str = "administrator",
    transport: httpx2.BaseTransport | None = None,
) -> int:
    """`--sandbox-after` for a walk's `after` module: its step reads the running app as
    `person`, one of the seed's people, signed in by a bearer session, and writes into
    `SANDBOX_AFTER_OUT`. Nothing it leaves there may hold that session's token or the person's
    password: such a file is removed and the run fails. What the step prints, its traceback
    included, reaches the walk's log only with both replaced by REDACTED. `transport` stands
    in for the network in the tool's own test."""
    if sys.argv[1:] != [AFTER_FLAG]:
        return _usage(AFTER_FLAG)
    accounts = json.loads((Path(os.environ[SEED_OUT_VARIABLE]) / ACCOUNTS_FILE).read_bytes())
    account = accounts[person]
    out = Path(os.environ[AFTER_OUT_VARIABLE])
    out.mkdir(parents=True, exist_ok=True)
    origin = os.environ[ORIGIN_VARIABLE]
    with httpx2.Client(base_url=origin, transport=transport, timeout=AFTER_SECONDS) as client:
        body = {"email": account["email"], "password": account["password"], "transport": "bearer"}
        started = client.post("/api/accounts/sessions", json=body)
        if started.status_code != HTTPStatus.CREATED:
            sys.stderr.write(f"{person} could not sign in: {started.status_code}\n")
            return 1
        token = text_at(started.json(), "session_token")
        secrets_given = (token, str(account["password"]))
        credentials = tuple(secret.encode() for secret in secrets_given)
        printed = io.StringIO()
        failed = False
        try:
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
                step(ApiSession(client, {"Authorization": f"Bearer {token}"}), out)
        except Exception:  # noqa: BLE001 - its traceback is printed, redacted, as the failure
            printed.write(traceback.format_exc())
            failed = True
        finally:
            text = printed.getvalue()
            for secret in secrets_given:
                text = text.replace(secret, "REDACTED")
            sys.stdout.write(text)
            leaked = [
                file
                for file in sorted(out.rglob("*"))
                if file.is_file() and any(secret in file.read_bytes() for secret in credentials)
            ]
            for file in leaked:
                file.unlink()
    if leaked:
        names = ", ".join(str(file.relative_to(out)) for file in leaked)
        sys.stderr.write(f"removed what held the session's credentials: {names}\n")
        return 1
    return 1 if failed else 0


def _new_password() -> str:
    return f"Fictional-{secrets.token_hex(8)}-Walk!"


def _write(seed: Seed) -> None:
    out = Path(os.environ[SEED_OUT_VARIABLE])
    out.mkdir(parents=True, exist_ok=True)
    people = {
        name: {
            "email": account.person.email,
            "name": account.person.name,
            "password": account.password,
        }
        for name, account in seed.accounts.items()
    }
    (out / ACCOUNTS_FILE).write_bytes(readable_json_bytes(people))
    (out / PAGES_FILE).write_bytes(readable_json_bytes(dict(seed.pages)))


def _usage(flag: str = STAGE_FLAG) -> int:
    sys.stderr.write(f"usage: python -m tests.e2e.<module> {flag}\n")
    return 2
