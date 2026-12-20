"""A deploy rehearsal's default world, and what it reads back after the upgrade
(scripts/deploy_rehearse.py, docs/deploy.md D-12). Moved from W-22 landing 3's upgrade proof of
31 Oct (its scratch `seed_live_runs.py`, `count_shapes.py` and `check_tip_runs.py`), so every
rehearsal with `--from` proves the Runs list on the data the deployed commit wrote.

On the old stack: Ada and Konrad (sandbox_runner.accounts), and Ada's project of fictional Runs,
one of each kind the Runs list shows: a saved Run with notes, a closed one, a Workflow Run that
waits on its person step, one whose Workflow completed, and one whose step is the server's
built-in check, a tool turn the server runs on no connector, so a turn record is stored. On
the new stack: each Run's list line equals its overview. On either: the stored Thread and turn
records by shape, counted inside the stack's own server container with its own settings, and
on the new one what its `recover` wrote (its log). Fictional data only; standard library only,
as the deploy scripts.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from docker_command import run_docker
from sandbox_runner import SandboxError, accounts, seeds

if TYPE_CHECKING:
    from pathlib import Path

RUNS_FILE: Final = "runs.json"
JOURNEY_FILE: Final = "runs-journey.json"
"""The Runs the commit's stack staged itself, for the way back (deploy_rehearsal_way_back)."""
WAIT_SECONDS: Final = 120
POLL_SECONDS: Final = 2
# The Runs start on no agent: they hold notes and a person step only.
RUN_SETTINGS: Final[dict[str, object]] = {
    "route": {"kind": "agent", "agent_id": "fake", "model_id": None},
    "step_routes": {},
    "permission_profile": "dmw_tools_only",
    "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
    "reply_item_kinds": [],
    "agent_instructions": None,
    "history_preamble": "full_history@1",
}
PERSON_STEP: Final = {
    "kind": "step",
    "definition": {
        "kind": "human",
        "name": "Look at the marks",
        "description": "A participant looks at the fictional marks.",
        "instructions": "Say whether the marks look right.",
        "inputs": {},
        "response": {"kind": "text"},
    },
}
CHECK_STEP: Final = {
    "kind": "step",
    "definition": {
        "kind": "tool",
        "name": "Check the fictional model",
        "description": "The server's own checks of the bound model version.",
        "tool": "builtin:run_checks@1",
        "inputs": {},
        "input_slots": {},
        "parameters": {},
        "propose": None,
        "requirements": [],
        "limits": None,
    },
}
# Run inside the server's container: one collection's records by stored shape, its arguments
# the collection, the shape's field and the shape of a record from before the field. Prints
# counts only, never a setting's value.
_STORED_SHAPES: Final = """
import json, os, sys
from pathlib import Path
from pymongo import MongoClient
from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
collection, field, unversioned = sys.argv[1:4]
configured = os.environ.get(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE)
mongo = load_settings(local_configuration_file=Path(configured) if configured else None).mongo
client = MongoClient(mongo.connection_url.get_secret_value(), serverSelectionTimeoutMS=10000)
records = client[mongo.database_name][collection]
shapes = {}
for group in records.aggregate([{"$group": {"_id": "$" + field, "n": {"$sum": 1}}}]):
    shape = str(group["_id"] or unversioned)
    shapes[shape] = shapes.get(shape, 0) + group["n"]
print(json.dumps(shapes))
"""


@dataclass(frozen=True, slots=True)
class StoredKind:
    """Stored records a deploy writes in their current shape at startup: `recover` logs
    "N <label> written in shape K" (dmw.threads.module.facade)."""

    label: str
    collection: str
    field: str
    unversioned: int
    """The shape of a record stored before the field."""


THREADS: Final = StoredKind("Threads", "threads_threads", "projection_version", 0)
"""dmw.threads.persistence.thread_projection"""
TURNS: Final = StoredKind("turn records", "threads_turns", "turn_record_version", 1)
"""dmw.threads.persistence.turns"""
STORED_KINDS: Final = (THREADS, TURNS)


@dataclass(frozen=True, slots=True)
class Recovered:
    """What the server's `recover` wrote at its start: how many records, in which shape."""

    written: int
    shape: int


@dataclass(frozen=True, slots=True)
class _Session:
    """Ada's session on a stack's API."""

    origin: str
    token: str

    def call(self, method: str, path: str, body: object = None) -> object:
        return accounts.api(self.origin, method, path, body, self.token)


# ---------------------------------------------------------------- the old stack


def stage(origin: str, setup_token: str, seed_files: Path) -> None:
    """Ada and Konrad, and Ada's fictional Runs: their people in accounts.json, the Runs in
    runs.json (`{"project", "runs": {name: thread id}}`)."""
    people = accounts.create(origin, setup_token)
    (seed_files / seeds.ACCOUNTS_FILE).write_text(people.to_json(), encoding="utf-8")
    session = _Session(origin, accounts.session_token(origin, people.administrator))
    _write_runs(seed_files / RUNS_FILE, _staged_runs(session, "rehearsal"))


def journey(origin: str, seed_files: Path) -> list[str]:
    """On the commit's stack: Ada stages the same kinds of Run again, in a project of their own,
    so that stack writes its own shapes; in runs-journey.json. Their names."""
    staged = _staged_runs(_ada(origin, seed_files), "journey")
    _write_runs(seed_files / JOURNEY_FILE, staged)
    runs = staged["runs"]
    return sorted(runs) if isinstance(runs, dict) else []


def _write_runs(file: Path, staged: dict[str, object]) -> None:
    runs = json.dumps(staged, indent=2)  # noqa: TID251 - bare Python
    file.write_text(runs + "\n", encoding="utf-8")


def _staged_runs(session: _Session, key: str) -> dict[str, object]:
    """The project of Runs; `key` names it and keys its requests, so a second staging on one
    installation makes Runs of its own."""
    created = session.call("POST", "/projects", {"name": f"Fictional {key} Runs"})
    project = accounts.text_at(created, "id")
    step = {"operation": "create", "content": PERSON_STEP}
    body = {"title": "A fictional person step", "edits": [step]}
    view = session.call("POST", f"/projects/{project}/content/change-sets", body)
    content = session.call("GET", f"/projects/{project}/content")
    latest = accounts.text_at(content, "latest_version")
    saved = _start(session, project, f"{key}-saved", None, latest)
    for number in range(3):
        note = {
            "text": f"A fictional note {number}.",
            "mentions": [],
            "client_message_id": f"{key}-note-{number}",
        }
        session.call("POST", f"/threads/{saved}/messages", note)
    closed = _start(session, project, f"{key}-closed", None, latest)
    session.call("POST", f"/threads/{closed}/close")
    workflow = {
        "kind": "workflow",
        "name": "Look at fictional marks",
        "description": "One person step.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "look",
                "step": _new_item(view, "step"),
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            }
        ],
    }
    change_set = accounts.text_at(view, "change_set", "change_set_id")
    commit = {
        "expected_head": accounts.text_at(view, "head"),
        "edits": [{"operation": "create", "content": workflow}],
    }
    view = session.call("POST", f"/content/change-sets/{change_set}/commits", commit)
    pinned = _new_item(view, "workflow")
    version = f"{accounts.text_at(content, 'collection_id')}@{accounts.text_at(view, 'head')}"
    waiting = _start(session, project, f"{key}-waiting", pinned, version)
    _person_step_request(session, waiting)
    completed = _start(session, project, f"{key}-completed", pinned, version)
    answer = {
        "answers_entry": _person_step_request(session, completed),
        "client_request_id": f"{key}-answer",
        "comment": "The marks look right.",
    }
    session.call("POST", f"/threads/{completed}/human-inputs", answer)
    _until_completed(session, completed)
    collection = accounts.text_at(content, "collection_id")
    checked = _checked_run(session, project, collection, f"{key}-checked")
    runs = {
        "saved": saved,
        "closed": closed,
        "waiting": waiting,
        "completed": completed,
        "checked": checked,
    }
    return {"project": project, "runs": runs}


def _checked_run(session: _Session, project: str, collection: str, name: str) -> str:
    """A Run whose one step is the server's built-in check of the bound model version: the
    server runs its tool turn itself, on no connector, so the old stack stores a turn record.
    Its checks may pass or fail; the turn ends either way."""
    body = {
        "title": "A fictional check step",
        "edits": [{"operation": "create", "content": CHECK_STEP}],
    }
    view = session.call("POST", f"/projects/{project}/content/change-sets", body)
    workflow = {
        "kind": "workflow",
        "name": "Check the fictional model",
        "description": "One built-in step.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "check",
                "step": _new_item(view, "step"),
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            }
        ],
    }
    change_set = accounts.text_at(view, "change_set", "change_set_id")
    commit = {
        "expected_head": accounts.text_at(view, "head"),
        "edits": [{"operation": "create", "content": workflow}],
    }
    view = session.call("POST", f"/content/change-sets/{change_set}/commits", commit)
    version = f"{collection}@{accounts.text_at(view, 'head')}"
    checked = _start(session, project, name, _new_item(view, "workflow"), version)
    _entry(session, checked, "tool_turn_finished")
    return checked


def _start(session: _Session, project: str, key: str, workflow: str | None, version: str) -> str:
    """A Run; `key` ("rehearsal-saved") keys its request, its last word names it."""
    body = {
        "title": f"Fictional {key.rsplit('-', 1)[1]} Run",
        "workflow": workflow,
        "bindings": {"content_version": version, "corpus_version": None, "subject": None},
        "settings": RUN_SETTINGS,
        "client_request_id": key,
    }
    return accounts.text_at(session.call("POST", f"/projects/{project}/threads", body), "thread_id")


def _new_item(view: object, kind: str) -> str:
    """The one new item of `kind` in a change set's view."""
    items = _at(view, "items")
    found = [
        item["new"]
        for item in (items if isinstance(items, list) else [])
        if isinstance(item, dict) and item.get("kind") == kind
    ]
    if len(found) != 1 or not isinstance(found[0], str):
        message = f"the change set holds {len(found)} new items of kind {kind}, not one"
        raise SandboxError(message)
    return found[0]


def _person_step_request(session: _Session, thread_id: str) -> int:
    """The entry of the Run's person step request, once its runner wrote it."""
    return _entry(session, thread_id, "human_step_requested")


def _entry(session: _Session, thread_id: str, kind: str) -> int:
    """The number of the Run's newest entry of `kind`, once it is written."""
    until = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < until:
        page = session.call("GET", f"/threads/{thread_id}/entries?after=0&limit=50")
        entries = _at(page, "entries")
        found = [
            entry["number"]
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and _at(entry, "payload", "kind") == kind
        ]
        if found and isinstance(found[-1], int):
            return found[-1]
        time.sleep(POLL_SECONDS)
    message = f"Run {thread_id} wrote no {kind} entry within {WAIT_SECONDS} s"
    raise SandboxError(message)


def _until_completed(session: _Session, thread_id: str) -> None:
    until = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < until:
        overview = session.call("GET", f"/threads/{thread_id}")
        if _at(overview, "facts", "projection", "workflow", "completed") is True:
            return
        time.sleep(POLL_SECONDS)
    message = f"Run {thread_id}'s Workflow didn't complete within {WAIT_SECONDS} s"
    raise SandboxError(message)


# ---------------------------------------------------------------- the new stack


def read_back(origin: str, seed_files: Path, runs_file: str = RUNS_FILE) -> list[str]:
    """Each Run staged in `runs_file`: its line in its project's Runs list equals its overview;
    their names. It reads only, so it serves the commit's stack and, on the way back, OLD's."""
    staged = json.loads((seed_files / runs_file).read_text(encoding="utf-8"))
    session = _ada(origin, seed_files)
    listed = session.call("GET", f"/projects/{staged['project']}/threads")
    lines = {
        line.get("thread_id"): line.get("projection")
        for line in (listed if isinstance(listed, list) else [])
        if isinstance(line, dict)
    }
    differing = [
        name
        for name, thread_id in staged["runs"].items()
        if lines.get(thread_id) != _overview(session, thread_id)
    ]
    if differing:
        message = f"Runs whose list line isn't their overview: {', '.join(sorted(differing))}"
        raise SandboxError(message)
    return sorted(staged["runs"])


def _ada(origin: str, seed_files: Path) -> _Session:
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    ada = people["administrator"]
    account = accounts.Account(ada["email"], ada["name"], ada["password"])
    return _Session(origin, accounts.session_token(origin, account))


def _overview(session: _Session, thread_id: str) -> object:
    """What the Run's overview shows of its status, as its list line does."""
    return _at(session.call("GET", f"/threads/{thread_id}"), "facts", "projection")


def recovered(compose: list[str], kind: StoredKind) -> Recovered:
    """What the stack's server logged its `recover` wrote of `kind`; the server may log it
    after the stack is healthy, so this waits for it."""
    pattern = re.compile(rf"(\d+) {re.escape(kind.label)} written in shape (\d+)")
    match = logged(compose, pattern, f"`N {kind.label} written in shape K`")[0]
    return Recovered(written=int(match[1]), shape=int(match[2]))


def logged(
    compose: list[str], pattern: re.Pattern[str], what: str, *, wait: bool = True
) -> list[re.Match[str]]:
    """Every message the stack's server logged that `pattern` matches in full. With `wait`, it
    waits until there is one, as the server may log after the stack is healthy."""
    until = time.monotonic() + WAIT_SECONDS
    logs_command = [*compose, "logs", "--no-color", "--no-log-prefix", "server"]
    while True:
        lines = run_docker(logs_command).stdout.splitlines()
        found = [match for line in lines if (match := pattern.fullmatch(_message(line)))]
        if found or not wait:
            return found
        if time.monotonic() > until:
            message = f"the server logged no {what} within {WAIT_SECONDS} s"
            raise SandboxError(message)
        time.sleep(POLL_SECONDS)


def _message(line: str) -> str:
    """A JSON log line's message, else the empty text."""
    try:
        logged = json.loads(line)
    except ValueError:
        return ""
    message = logged.get("message") if isinstance(logged, dict) else None
    return message if isinstance(message, str) else ""


def stored_shapes(compose: list[str], kind: StoredKind) -> dict[int, int]:
    """The stack's stored records of `kind`, by shape."""
    count = [kind.collection, kind.field, str(kind.unversioned)]
    counted = run_docker([*compose, "exec", "-T", "server", "python", "-c", _STORED_SHAPES, *count])
    if counted.returncode != 0:
        message = f"the server couldn't count its {kind.label}: {counted.stderr.strip()[-600:]}"
        raise SandboxError(message)
    shapes = json.loads(counted.stdout.strip().splitlines()[-1])
    return dict(sorted((int(shape), int(records)) for shape, records in shapes.items()))


def _at(value: object, *keys: str) -> object:
    """The value at `keys` in an API answer; None where a key is missing."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value
