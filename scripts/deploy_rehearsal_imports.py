"""A deploy rehearsal's move of records imports (scripts/deploy_rehearse.py, docs/deploy.md
D-12; server/src/dmw/content/services/process/import_connections_repin.py). Fictional data
only; standard library only, as the deploy scripts.

On the old stack Ada uploads a document records file into a new corpus with the version of
"Update the corpus from document records" its upload form offers: the corpus's upload source is
pinned to that version, and a Run takes the import. On the new stack, once its start has moved
the connections, the connection pins the version its project offers now.

Where the old stack offered an earlier version (before f021feb61), its Run waits at its first
step, an import in progress: the connection moved, the request still names that Run, which
still opens, and a second records upload runs the new version to a proposed corpus change set,
with no connector online. Where the old stack already offered this version, nothing moves: the
first upload's Run, in whatever state it reached, keeps its request, unfailed, and still opens.
"""

from __future__ import annotations

import io
import json
import tarfile
import time
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final

from sandbox_runner import SandboxError, accounts, seeds

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

IMPORTS_FILE: Final = "imports.json"
RECORDS_WORKFLOW: Final = "01a158ba-bbf0-767c-a4e1-ec33b3e319bf"
"""The DMW library's "Update the corpus from document records"."""
# A start installs the library, applies it to every project, then moves the connections, all
# in the background (deploy_rehearsal_library's bound).
WAIT_SECONDS: Final = 900
POLL_SECONDS: Final = 5
REQUEST_SECONDS: Final = 120
_SEGMENTATION: Final = {
    "format": "dmw-segmentation/1",
    "document_segment_type": "entry",
    "rules": {},
}


def stage(origin: str, seed_files: Path) -> str:
    """The pinned upload source and its Run in progress on the old stack; its check line."""
    token = _ada(origin, seed_files)
    created = accounts.api(origin, "POST", "/projects", {"name": "Fictional records"}, token)
    project = accounts.text_at(created, "id")
    first = _until(
        lambda: _records_workflow(origin, token, project), "the library's records import"
    )
    corpus = accounts.text_at(
        accounts.api(
            origin,
            "POST",
            f"/projects/{project}/corpora",
            {"name": "Fictional register", "segmentation": _SEGMENTATION},
            token,
        ),
        "corpus_id",
    )
    _upload(origin, token, corpus, first, {"register.jsonl": _records(("1/1", "1/2"))})
    connection = _until(lambda: _started(origin, token, corpus), "the old stack's import Run")
    state = {"project": project, "corpus": corpus, "first": first, **connection}
    (seed_files / IMPORTS_FILE).write_text(json.dumps(state) + "\n", encoding="utf-8")  # noqa: TID251
    return f"a records upload pinned to {first}, its import taken by a Run"


def staged(seed_files: Path) -> bool:
    return (seed_files / IMPORTS_FILE).is_file()


def moved(origin: str, seed_files: Path) -> list[str]:
    """On the new stack: the connection pins the offered import, and the first upload's Run
    keeps its request; after a move, a new upload imports too. Check lines, or SandboxError."""
    state = json.loads((seed_files / IMPORTS_FILE).read_text(encoding="utf-8"))
    token = _ada(origin, seed_files)
    project, corpus, first = state["project"], state["corpus"], state["first"]

    # The move is the last step of the start's background install: the library this release
    # ships is loaded (`/dmw-library` names its project), the project pins it, so it offers the
    # library's own records import, and then the connections move. Waiting for the project's
    # offer to equal the library's own version, not just any offer, keeps an upgrade that does
    # change the version from passing on the old pin before the install re-offers.
    shipped = _until(lambda: _shipped_records_workflow(origin, token), "the new stack's library")

    def pinned_now() -> str | None:
        offered = _records_workflow(origin, token, project)
        pin = _upload_source(origin, token, corpus)
        return pin if offered == shipped and pin == shipped else None

    pin = _until(pinned_now, "the connection's move to the offered records import")
    request = _request(origin, token, state["source"], state["connection"], state["commit"])
    if pin == first:
        # An old stack that already offers this release's import ran the first upload with it,
        # needing no connector, so its Run may have gone on to its proposal: it only has to be
        # the same Run, unfailed, and still open. Uploads themselves are the product tests'.
        if request.get("thread") != state["thread"] or request.get("failure") is not None:
            message = f"the first upload's import changed on the new stack: {request}"
            raise SandboxError(message)
        accounts.api(origin, "GET", f"/threads/{state['thread']}", None, token)
        return [
            f"nothing to move: the connection already pins the offered records import {pin}",
            f"the first upload's import Run keeps its request ({request.get('state')}) and "
            "still opens",
        ]
    lines = [f"the connection moved from {first} to {pin}"]
    if request.get("thread") != state["thread"] or request.get("state") != "started":
        message = f"the import in progress changed on the new stack: {request}"
        raise SandboxError(message)
    accounts.api(origin, "GET", f"/threads/{state['thread']}", None, token)
    lines.append("the import Run in progress keeps its request and still opens")
    answer = _upload(origin, token, corpus, None, {"register.jsonl": _records(("2/1",))})
    thread = accounts.text_at(answer, "thread_id")
    _until(lambda: _proposed(origin, token, project, thread), "the new upload's proposal")
    lines.append(f"a new records upload ran {pin} to a proposed corpus change set")
    return lines


def _records(keys: tuple[str, ...]) -> bytes:
    lines = [{"key": key, "text": f"Fictional entry {key}.", "metadata": {}} for key in keys]
    return "".join(json.dumps(line) + "\n" for line in lines).encode("utf-8")  # noqa: TID251


def _records_workflow(origin: str, token: str, project: str) -> str | None:
    """The version of the library's records import the project offers, once it has the library."""
    listed = accounts.api(origin, "GET", f"/projects/{project}/content/workflows", None, token)
    workflows = listed.get("workflows") if isinstance(listed, dict) else None
    for workflow in workflows if isinstance(workflows, list) else []:
        reference = workflow.get("reference") if isinstance(workflow, dict) else None
        if isinstance(reference, str) and reference.startswith(f"{RECORDS_WORKFLOW}@"):
            return reference
    return None


def _shipped_records_workflow(origin: str, token: str) -> str | None:
    """The records import of the library this start installed, once it has: `/dmw-library`
    names no project while this start's library load runs."""
    found = accounts.api(origin, "GET", "/dmw-library", None, token)
    library = found.get("project_id") if isinstance(found, dict) else None
    return _records_workflow(origin, token, library) if isinstance(library, str) else None


def _upload_source(origin: str, token: str, corpus: str) -> str | None:
    found = accounts.api(origin, "GET", f"/corpora/{corpus}/source-imports", None, token)
    return found.get("workflow") if isinstance(found, dict) else None


def _started(origin: str, token: str, corpus: str) -> dict[str, str] | None:
    """The upload source's connection and its one request, once a Run took it. An old stack
    that offers this release's import runs it to its proposal by itself, which can come
    before the first look; a failed request stops the rehearsal at once."""
    found = accounts.api(origin, "GET", f"/corpora/{corpus}/source-imports", None, token)
    if not isinstance(found, dict):
        return None
    source = accounts.text_at(found, "source", "repository_id")
    connection = accounts.text_at(found, "connection_id")
    listed = accounts.api(origin, "GET", f"/sources/{source}/connections", None, token)
    for item in listed if isinstance(listed, list) else []:
        if isinstance(item, dict) and item.get("connection_id") == connection:
            for request in item.get("requests") or []:
                if request.get("state") == "failed":
                    message = f"the old stack's import failed: {request}"
                    raise SandboxError(message)
                if request.get("state") in {"started", "proposed"} and request.get("thread"):
                    return {
                        "source": source,
                        "connection": connection,
                        "commit": str(request["new_commit"]),
                        "thread": str(request["thread"]),
                    }
    return None


def _request(
    origin: str, token: str, source: str, connection: str, commit: str
) -> dict[str, object]:
    listed = accounts.api(origin, "GET", f"/sources/{source}/connections", None, token)
    for item in listed if isinstance(listed, list) else []:
        if isinstance(item, dict) and item.get("connection_id") == connection:
            for request in item.get("requests") or []:
                if request.get("new_commit") == commit:
                    return dict(request)
    message = f"the request for {commit[:12]} is gone from its connection on the new stack"
    raise SandboxError(message)


def _proposed(origin: str, token: str, project: str, thread: str) -> str | None:
    """The corpus change set the Run proposed, once it has (`origin_thread_entries`)."""
    listed = accounts.api(origin, "GET", f"/projects/{project}/corpus-change-sets", None, token)
    for change_set in listed if isinstance(listed, list) else []:
        entries = change_set.get("origin_thread_entries") if isinstance(change_set, dict) else None
        if any(str(entry).startswith(f"{thread}#") for entry in entries or []):
            return str(change_set.get("change_set_id"))
    return None


def _upload(
    origin: str, token: str, corpus: str, workflow: str | None, files: dict[str, bytes]
) -> object:
    """A local upload, as the web app sends it: an uncompressed tar."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    query = "" if workflow is None else f"?workflow={workflow}"
    path = f"/corpora/{corpus}/source-imports{query}"
    request = urllib.request.Request(  # noqa: S310 - the sandbox's own loopback origin
        f"{origin}/api{path}",
        method="POST",
        data=buffer.getvalue(),
        headers={"Content-Type": "application/x-tar", "Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_SECONDS) as response:  # noqa: S310
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        message = f"POST {path}: {error.code} {error.read().decode('utf-8', 'replace')[:600]}"
        raise SandboxError(message) from error
    except OSError as error:
        message = f"POST {path}: {error}"
        raise SandboxError(message) from error


def _until[T](found: Callable[[], T | None], what: str) -> T:
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        value = found()
        if value is not None:
            return value
        if time.monotonic() > deadline:
            message = f"{what} did not come within {WAIT_SECONDS} s"
            raise SandboxError(message)
        time.sleep(POLL_SECONDS)


def _ada(origin: str, seed_files: Path) -> str:
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    ada = people["administrator"]
    return accounts.session_token(
        origin, accounts.Account(ada["email"], ada["name"], ada["password"])
    )
