"""A fictional world of Runs that wait, for the sandbox's walks (W-22 landing 3, slices 1 and 2:
what a Run waits for, and who may act). Staged through the app's own API against a sandbox's
started app (`staged-over-api:tests.e2e.run_waits_world`, scripts/sandbox_runner/README.md).

- Ada Curator, the first administrator, hosts every Run; Konrad Quellenfeld is a contributor who
  may write but hosts none; Rita Lesefeld is a reader, who may read the project but not write.
- "waiting": a saved Run whose person step waits for Ada's answer; a later step starts on request.
- "left": a saved Run that left its Workflow while its person step waited.
- "ready": a saved Run whose first step starts on request, ready to run: only Ada may.

Fictional people, project and texts only; passwords are made for one seed and never printed.

The first part stands in for S7's shared `tests/e2e/sandbox_seed.py` (its P-1), by its names and
order, until that lands: then it goes, and the world imports them. It reaches no batch before
(the product lead, 31 Oct).
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.json_forms import compact_json_text, readable_json_text

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

# ---------------------------------------------------------------- stand-in for sandbox_seed (P-1)

REQUEST_SECONDS: Final = 60


@dataclass(frozen=True, slots=True)
class Person:
    email: str
    name: str


ADA: Final = Person("ada.curator@example.invalid", "Ada Curator")
KONRAD: Final = Person("konrad.quellenfeld@example.invalid", "Konrad Quellenfeld")
RITA: Final = Person("rita.lesefeld@example.invalid", "Rita Lesefeld")


@dataclass(frozen=True, slots=True)
class Account:
    person: Person
    password: str
    user_id: str


@dataclass(frozen=True, slots=True)
class Seed:
    accounts: Mapping[str, Account]
    pages: Mapping[str, str]


class SandboxApi:
    """The stack's API, signed out or as one person."""

    def __init__(self, origin: str, token: str | None = None) -> None:
        self._origin = origin
        self._token = token

    def call(self, method: str, path: str, body: object = None) -> dict[str, object]:
        headers = {"Content-Type": "application/json"}
        if self._token is not None:
            headers["Authorization"] = f"Bearer {self._token}"
        request = urllib.request.Request(  # noqa: S310 - the sandbox's own loopback origin
            f"{self._origin}/api{path}",
            method=method,
            data=None if body is None else compact_json_text(body).encode("utf-8"),
            headers=headers,
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_SECONDS) as response:  # noqa: S310
                raw = response.read()
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:600]
            message = f"{method} {path}: {error.code} {detail}"
            raise SystemExit(message) from error
        answer = json.loads(raw) if raw else {}
        if not isinstance(answer, dict):
            message = f"{method} {path}: not an object"
            raise SystemExit(message)
        return answer

    def signed_in(self, account: Account) -> SandboxApi:
        body = {"email": account.person.email, "password": account.password, "transport": "bearer"}
        session = self.call("POST", "/accounts/sessions", body)
        return SandboxApi(self._origin, str(session["session_token"]))

    def first_administrator(self, person: Person, setup_token: str) -> Account:
        password = _password()
        made = self.call(
            "POST",
            "/accounts/first-administrator",
            {
                "setup_token": setup_token,
                "email": person.email,
                "password": password,
                "display_name": person.name,
            },
        )
        user = made.get("user", made)
        return Account(person, password, str(user["id"]) if isinstance(user, dict) else "")

    def approved_member(self, person: Person, *, project: str, role: str) -> Account:
        """Invited into `project` with `role`, accepted, approved; called as an administrator."""
        password = _password()
        invited = self.call(
            "POST",
            "/accounts/invitations",
            {
                "email": person.email,
                "account_role": "member",
                "membership": {"project_id": project, "role": role},
            },
        )
        accepted = SandboxApi(self._origin).call(
            "POST",
            "/accounts/invitations/acceptance",
            {
                "acceptance_token": invited["acceptance_token"],
                "password": password,
                "display_name": person.name,
            },
        )
        user = accepted["user"]
        assert isinstance(user, dict)
        self.call("POST", f"/accounts/users/{user['id']}/approve", {})
        return Account(person, password, str(user["id"]))


def _password() -> str:
    return f"Fictional-{secrets.token_hex(8)}-Walk!"


def main(*, over_api: Callable[[SandboxApi, str], Seed]) -> int:
    if sys.argv[1:] != ["--sandbox-stage"]:
        sys.stderr.write("usage: python -m tests.e2e.run_waits_world --sandbox-stage\n")
        return 2
    out = Path(os.environ["SANDBOX_SEED_OUT"])
    seed = over_api(SandboxApi(os.environ["SANDBOX_ORIGIN"]), os.environ["SANDBOX_SETUP_TOKEN"])
    people = {
        role: {"email": a.person.email, "name": a.person.name, "password": a.password}
        for role, a in seed.accounts.items()
    }
    (out / "accounts.json").write_text(readable_json_text(people), encoding="utf-8")
    (out / "pages.json").write_text(readable_json_text(dict(seed.pages)), encoding="utf-8")
    return 0


# ---------------------------------------------------------------- the world: its Runs

STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Confirm the register entry",
            "description": "A participant confirms the fictional entry before it goes on.",
            "instructions": "Read the fictional entry and say whether it may go on.",
            "inputs": {},
            "response": {"kind": "text"},
        },
    }
)


WAITING: Final = "Confirm a register entry"
READY: Final = "Confirm a register entry on request"


def _workflow(step: str, name: str, first: str) -> WorkflowContent:
    """The step twice: first as `first` starts it, then on request. Started at once, the Run
    waits for its answer; on request, its first step is ready to run."""
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": name,
            "description": "A participant confirms the entry, then notes the outcome.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "derived_from": None,
            "steps": [
                _use("confirm", step, first),
                _use("note", step, "on_request"),
            ],
        }
    )


def _use(key: str, step: str, start: str) -> dict[str, object]:
    return {"key": key, "step": step, "role": "main", "start": start, "input_bindings": {}}


def _stage(api: SandboxApi, setup_token: str) -> Seed:
    ada = api.first_administrator(ADA, setup_token)
    admin = api.signed_in(ada)
    project = str(admin.call("POST", "/projects", {"name": "Fictional register"})["id"])
    konrad = admin.approved_member(KONRAD, project=project, role="contributor")
    rita = admin.approved_member(RITA, project=project, role="reader")
    waiting, ready, content_version = _publish(admin, project)
    pages = {
        "waiting": f"/threads/{_start(admin, project, waiting, content_version, 'waiting')}",
        "left": f"/threads/{_left(admin, project, waiting, content_version)}",
        "ready": f"/threads/{_start(admin, project, ready, content_version, 'ready')}",
    }
    return Seed({"administrator": ada, "contributor": konrad, "reader": rita}, pages)


def _publish(admin: SandboxApi, project: str) -> tuple[str, str, str]:
    """The step and its two Workflows in one change set; a Run pins its head, as API tests do."""
    view = admin.call(
        "POST",
        f"/projects/{project}/content/change-sets",
        {"title": "Add the fictional confirmation Workflow", "edits": [_created(STEP)]},
    )
    change_set = view["change_set"]
    assert isinstance(change_set, dict)
    step = _new(view, "step")
    view = admin.call(
        "POST",
        f"/content/change-sets/{change_set['change_set_id']}/commits",
        {
            "expected_head": view["head"],
            "edits": [
                _created(_workflow(step, WAITING, "automatic")),
                _created(_workflow(step, READY, "on_request")),
            ],
        },
    )
    content = admin.call("GET", f"/projects/{project}/content")
    version = f"{content['collection_id']}@{view['head']}"
    return _new(view, "workflow", WAITING), _new(view, "workflow", READY), version


def _created(item: StepContent | WorkflowContent) -> dict[str, object]:
    return {"operation": "create", "content": item.model_dump(mode="json")}


def _new(view: dict[str, object], kind: str, name: str | None = None) -> str:
    items = view["items"]
    assert isinstance(items, list)
    (reference,) = (
        item["new"]
        for item in items
        if isinstance(item, dict)
        and item["kind"] == kind
        and (name is None or item.get("name") == name)
    )
    return str(reference)


def _start(admin: SandboxApi, project: str, workflow: str, content_version: str, key: str) -> str:
    """A saved Run of the Workflow, hosted by Ada: its first step asks her at once."""
    started = admin.call(
        "POST",
        f"/projects/{project}/threads",
        {
            "title": f"Confirm the fictional entry ({key})",
            "workflow": workflow,
            "bindings": {
                "content_version": content_version,
                "corpus_version": None,
                "subject": None,
            },
            "settings": None,
            "client_request_id": f"run-waits-{key}",
        },
    )
    return str(started["thread_id"])


def _left(admin: SandboxApi, project: str, workflow: str, content_version: str) -> str:
    """A Run that left its Workflow while its first step waited: the request stays open (W22-D2)."""
    thread_id = _start(admin, project, workflow, content_version, "left")
    facts = admin.call("GET", f"/threads/{thread_id}")["facts"]
    assert isinstance(facts, dict)
    projection = facts["projection"]
    assert isinstance(projection, dict)
    admin.call(
        "POST",
        f"/threads/{thread_id}/workflow-actions",
        {"event": "left", "expected_last_entry_number": projection["through_entry"]},
    )
    return thread_id


if __name__ == "__main__":
    sys.exit(main(over_api=_stage))
