"""A fictional world of Runs that wait, for the sandbox's walks (W-22 landing 3, slices 1 and 2:
what a Run waits for, and who may act). Staged through the app's own API against a sandbox's
started app:

    python -m tests.e2e.run_waits_world --sandbox-stage

with `SANDBOX_ORIGIN`, `SANDBOX_SETUP_TOKEN` and `SANDBOX_SEED_OUT` set (`staged-over-api:` in
scripts/sandbox_runner/README.md). It writes `accounts.json` (the people a walk signs in as) and
`pages.json` (the Runs a walk opens) into `SANDBOX_SEED_OUT`.

- Ada Curator, the first administrator, hosts every Run; Konrad Quellenfeld is a contributor who
  may write but hosts none; Rita Lesefeld is a reader, who may read the project but not write.
- "waiting": a saved Run whose person step waits for Ada's answer; a later step starts on request.
- "left": a saved Run that left its Workflow while its person step waited.

Fictional people, project and texts only; passwords are made for one seed and never printed.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.json_forms import compact_json_text, readable_json_text

REQUEST_SECONDS: Final = 60
PEOPLE: Final = {
    "administrator": ("ada.curator@example.invalid", "Ada Curator"),
    "contributor": ("konrad.quellenfeld@example.invalid", "Konrad Quellenfeld"),
    "reader": ("rita.lesefeld@example.invalid", "Rita Lesefeld"),
}
"""The walk's people by role: the file form scripts/sandbox_runner/accounts.py reads."""
ROLES: Final = {"contributor": "contributor", "reader": "reader"}
"""Each invited person's project role."""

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


def _workflow(step: str) -> WorkflowContent:
    """The step twice: once at the start, once later on request, so a later step can be run to."""
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Confirm a register entry",
            "description": "A participant confirms the entry, then notes the outcome.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "derived_from": None,
            "steps": [
                _use("confirm", step, "automatic"),
                _use("note", step, "on_request"),
            ],
        }
    )


def _use(key: str, step: str, start: str) -> dict[str, object]:
    return {"key": key, "step": step, "role": "main", "start": start, "input_bindings": {}}


class Api:
    """The sandbox's own API, as one person or signed out."""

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

    def signed_in(self, email: str, password: str) -> Api:
        body = {"email": email, "password": password, "transport": "bearer"}
        session = self.call("POST", "/accounts/sessions", body)
        return Api(self._origin, str(session["session_token"]))


def _password() -> str:
    return f"Fictional-{secrets.token_hex(8)}-Walk!"


def stage(origin: str, setup_token: str) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """The people and the pages of the world, made through the API."""
    accounts = {
        role: {"email": email, "name": name, "password": _password()}
        for role, (email, name) in PEOPLE.items()
    }
    ada = accounts["administrator"]
    signed_out = Api(origin)
    signed_out.call(
        "POST",
        "/accounts/first-administrator",
        {
            "setup_token": setup_token,
            "email": ada["email"],
            "password": ada["password"],
            "display_name": ada["name"],
        },
    )
    admin = signed_out.signed_in(ada["email"], ada["password"])
    project_id = str(admin.call("POST", "/projects", {"name": "Fictional register"})["id"])
    for role, project_role in ROLES.items():
        person = accounts[role]
        invited = admin.call(
            "POST",
            "/accounts/invitations",
            {
                "email": person["email"],
                "account_role": "member",
                "membership": {"project_id": project_id, "role": project_role},
            },
        )
        accepted = signed_out.call(
            "POST",
            "/accounts/invitations/acceptance",
            {
                "acceptance_token": invited["acceptance_token"],
                "password": person["password"],
                "display_name": person["name"],
            },
        )
        user = accepted["user"]
        assert isinstance(user, dict)
        admin.call("POST", f"/accounts/users/{user['id']}/approve", {})
    workflow, content_version = _publish(admin, project_id)
    pages = {
        "waiting": f"/threads/{_start(admin, project_id, workflow, content_version, 'waiting')}",
        "left": f"/threads/{_left(admin, project_id, workflow, content_version)}",
    }
    return accounts, pages


def _publish(admin: Api, project_id: str) -> tuple[str, str]:
    """The step and its Workflow in one change set; a Run pins its head, as the API tests do."""
    view = admin.call(
        "POST",
        f"/projects/{project_id}/content/change-sets",
        {"title": "Add the fictional confirmation Workflow", "edits": [_created(STEP)]},
    )
    change_set = view["change_set"]
    assert isinstance(change_set, dict)
    step = _new(view, "step")
    view = admin.call(
        "POST",
        f"/content/change-sets/{change_set['change_set_id']}/commits",
        {"expected_head": view["head"], "edits": [_created(_workflow(step))]},
    )
    content = admin.call("GET", f"/projects/{project_id}/content")
    return _new(view, "workflow"), f"{content['collection_id']}@{view['head']}"


def _created(item: StepContent | WorkflowContent) -> dict[str, object]:
    return {"operation": "create", "content": item.model_dump(mode="json")}


def _new(view: dict[str, object], kind: str) -> str:
    items = view["items"]
    assert isinstance(items, list)
    (reference,) = (
        item["new"] for item in items if isinstance(item, dict) and item["kind"] == kind
    )
    return str(reference)


def _start(admin: Api, project_id: str, workflow: str, content_version: str, key: str) -> str:
    """A saved Run of the Workflow, hosted by Ada: its first step asks her at once."""
    started = admin.call(
        "POST",
        f"/projects/{project_id}/threads",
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


def _left(admin: Api, project_id: str, workflow: str, content_version: str) -> str:
    """A Run that left its Workflow while its first step waited: the request stays open (W22-D2)."""
    thread_id = _start(admin, project_id, workflow, content_version, "left")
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


def main() -> int:
    if sys.argv[1:] != ["--sandbox-stage"]:
        sys.stderr.write("usage: python -m tests.e2e.run_waits_world --sandbox-stage\n")
        return 2
    out = Path(os.environ["SANDBOX_SEED_OUT"])
    accounts, pages = stage(os.environ["SANDBOX_ORIGIN"], os.environ["SANDBOX_SETUP_TOKEN"])
    (out / "accounts.json").write_text(readable_json_text(accounts), encoding="utf-8")
    (out / "pages.json").write_text(readable_json_text(pages), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
