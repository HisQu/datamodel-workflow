"""A deploy rehearsal's DMW library updates (scripts/deploy_rehearse.py, docs/deploy.md D-12;
ADR-0037 Amendment 3, F142, F144). Fictional data only; standard library only, as the deploy
scripts.

On the old stack Ada stages two projects with items of their own: one pins the version of the
DMW library before its latest, one pins none. The old stack's next start does what its release
does: it offers each the latest version as a change set ("Pin the DMW library"), unless the
move to the process ontology 1.0.0 moves an older pin itself; a release that carries Amendment
3 then merges it at once, so the offer seen open may be merged before the old stack stops. On
the new stack each project pins the latest version, no offer waits, every offer the old stack
left is closed, and, where this release ships another version or an offer was left, exactly one
merged change set records this release's update: the installation opened and merged it, and its
merge reason names the version this release ships.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final

from sandbox_runner import SandboxError, accounts, seeds

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

LIBRARY_FILE: Final = "library.json"
UPDATE_TITLE: Final = "Pin the DMW library"
MIGRATION_TITLE: Final = "Process ontology 1.0.0"
_MIGRATION_PREFIX: Final = "Process ontology "
# A start installs the library and reconciles every project in the background; the shipped
# library's first load replays its history (the server tests allow it 300 s). On a host that
# also ran five sandboxes the 91 merges took more than 900 s, at a steady four a minute
# (14 Dec, dmw-rehearse-38712405-11df); the bound is the seeding client's own library wait.
WAIT_SECONDS: Final = 1800
POLL_SECONDS: Final = 5
OLDER_PIN: Final = "older pin"
FIRST_PIN: Final = "first pin"
_NAMES: Final = {
    OLDER_PIN: "Fictional older library pin",
    FIRST_PIN: "Fictional first library pin",
}


@dataclass(frozen=True, slots=True)
class Session:
    """Ada's session on a stack's API."""

    origin: str
    token: str

    def call(self, method: str, path: str, body: object = None) -> object:
        return accounts.api(self.origin, method, path, body, self.token)


@dataclass(frozen=True, slots=True)
class _Staged:
    """What library.json holds: the library, the staged projects by case, the offers the old
    stack's next start was seen to leave in each, and the version it shipped."""

    library: str
    older: str
    projects: dict[str, str]
    offers: dict[str, list[str]]
    shipped: str | None = None
    """The old stack's latest library version after its restart; `None` before it."""

    def to_json(self) -> str:
        state = {
            "library": self.library,
            "older": self.older,
            "projects": self.projects,
            "offers": self.offers,
            "shipped": self.shipped,
        }
        return json.dumps(state, indent=2) + "\n"  # noqa: TID251 - bare Python


# ---------------------------------------------------------------- the old stack


def stage(origin: str, seed_files: Path) -> None:
    """The two projects, started, in library.json with the library and the older version."""
    session = ada_session(origin, seed_files)
    library = _until(lambda: _installed(session), "the old stack installed no DMW library")
    older = _older_version(session, library, _latest(session, library))
    projects: dict[str, str] = {}
    for case, name in _NAMES.items():
        created = session.call("POST", "/projects", {"name": name, "start_with_dmw_library": False})
        project = accounts.text_at(created, "id")
        edits: list[object] = [_prompt(name)]
        if case == OLDER_PIN:
            edits.append({"operation": "create", "content": _bindings(library, older)})
        body = {"title": f"{name}: its own items", "edits": edits}
        view = session.call("POST", f"/projects/{project}/content/change-sets", body)
        change_set = accounts.text_at(view, "change_set", "change_set_id")
        merge: dict[str, object] = {
            "reviewed_head": accounts.text_at(view, "head"),
            "reason": "Fictional.",
        }
        if case == OLDER_PIN:
            merge["acknowledgement"] = _replayed(session, change_set)
        session.call("POST", f"/content/change-sets/{change_set}/merge", merge)
        session.call("POST", f"/projects/{project}/start")
        projects[case] = project
    _write(seed_files, _Staged(library=library, older=older, projects=projects, offers={}))


def offered(origin: str, seed_files: Path) -> list[str]:
    """After the old stack's next start: what it did to each staged project, as check lines;
    the offers seen open and the version it shipped join library.json. The project that pins
    none is offered its first pin, or has it applied at once by a release that carries
    Amendment 3."""
    state = _read(seed_files)
    session = ada_session(origin, seed_files)
    latest = _latest(session, state.library)
    lines: list[str] = []
    offers: dict[str, list[str]] = {}
    for case, project in state.projects.items():
        found = _until(
            partial(_offered_or_moved, session, project, state.library, latest),
            f"the old stack neither offered nor moved the DMW library in {_NAMES[case]}",
        )
        offers[case] = found
        if found:
            lines.append(f"{case}: {len(found)} '{UPDATE_TITLE}' offer(s) wait in {project}")
        elif case == FIRST_PIN:
            lines.append(f"{case}: the old stack applied {latest} in {project}")
        else:
            lines.append(f"{case}: the process ontology's move pinned {latest} in {project}")
    _write(
        seed_files,
        _Staged(
            library=state.library,
            older=state.older,
            projects=state.projects,
            offers=offers,
            shipped=latest,
        ),
    )
    return lines


def staged(seed_files: Path) -> bool:
    return (seed_files / LIBRARY_FILE).is_file()


# ---------------------------------------------------------------- the new stack


def applied(origin: str, seed_files: Path) -> list[str]:
    """On the new stack: each staged project pins the library's latest version, no offer
    waits, each offer the old stack left is closed, and the installation's merged change set
    records what it pinned: wherever this release ships another version than the old stack,
    and wherever an offer was left. Check lines; SandboxError on the first that fails."""
    state = _read(seed_files)
    session = ada_session(origin, seed_files)
    library = _until(lambda: _installed(session), "the new stack installed no DMW library")
    lines: list[str] = []
    for case, project in state.projects.items():
        latest = _until(
            partial(_pinning_latest, session, project, library),
            f"{_NAMES[case]} does not pin the DMW library's latest version",
        )
        all_change_sets = _project_change_sets(session, project)
        listed = [entry for entry in all_change_sets if entry.get("title") == UPDATE_TITLE]
        waiting = [entry for entry in listed if entry.get("state") in {"open", "sent_back"}]
        if waiting:
            message = f"{len(waiting)} '{UPDATE_TITLE}' offer(s) still wait in {project}"
            raise SandboxError(message)
        left = state.offers.get(case, [])
        closed = {
            accounts.text_at(entry, "change_set_id")
            for entry in listed
            if entry.get("state") in {"merged", "scrapped"}
        }
        if not set(left) <= closed:
            message = f"an offer the old stack left in {project} is neither merged nor scrapped"
            raise SandboxError(message)
        if not left and latest == state.shipped:
            lines.append(f"{case}: {project} pins {latest}, as the old stack did")
            continue
        # This release's update pins the version it ships: an offer left for that version is
        # merged; one for an older version is scrapped, and a new change set pins it. Where
        # this release's process-ontology migration moves a stale library pin itself, that
        # installation-merged migration proves the update by the bindings it wrote. An old
        # stack that carries Amendment 3 applies its own update, whether or not the rehearsal saw
        # it open: that update is the old release's, so only one proving this version counts.
        merged = [
            entry
            for entry in all_change_sets
            if _proves_shipped_pin(session, entry, library, latest)
        ]
        if len(merged) != 1:
            message = (
                f"{len(merged)} merged installation change sets in {project} proving "
                f"(pinning or naming the version this release ships, {latest}), not one"
            )
            raise SandboxError(message)
        lines.append(f"{case}: {project} pins {latest}; {_record(merged[0], latest)}")
    return lines


def _proves_shipped_pin(
    session: Session, change_set: dict[str, object], library: str, latest: str
) -> bool:
    """Whether `change_set` is a merged library update naming `latest`, or an installation-
    merged ontology migration whose diff changed the project's bindings to pin `latest`."""
    if change_set.get("state") != "merged":
        return False
    title = change_set.get("title")
    if title == UPDATE_TITLE:
        return latest in _merge_reason(change_set)
    if isinstance(title, str) and title.startswith(_MIGRATION_PREFIX):
        return _is_installation_merge(change_set) and _migration_pins_version(
            session, change_set, library, latest
        )
    return False


def _is_installation_merge(change_set: dict[str, object]) -> bool:
    """Whether the same actor that opened the change set merged it."""
    last = _last_event(change_set)
    return (
        last is not None
        and last.get("event") == "merge"
        and last.get("actor") == change_set.get("opened_by")
    )


def _migration_pins_version(
    session: Session, change_set: dict[str, object], library: str, latest: str
) -> bool:
    """Whether this merged migration changed `Project bindings` to pin `{library: latest}`."""
    identifier = accounts.text_at(change_set, "change_set_id")
    view = session.call("GET", f"/content/change-sets/{identifier}")
    items = view.get("items") if isinstance(view, dict) else None
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("name") != "Project bindings":
            continue
        if _pins_of_file(session, item.get("new")) != {library: latest}:
            return False
        old = item.get("old")
        return old is None or _pins_of_file(session, old) != {library: latest}
    return False


def _record(change_set: dict[str, object], latest: str) -> str:
    """The update's record: the installation, which opened the change set, merged it, with a
    reason naming the version it pins (for an ordinary library update) or bindings pinning it."""
    identifier = change_set.get("change_set_id")
    last = _last_event(change_set)
    if last is None or last.get("event") != "merge":
        message = f"change set {identifier} records no merge"
        raise SandboxError(message)
    reason = _merge_reason(change_set)
    needs_reason = change_set.get("title") == UPDATE_TITLE
    if last.get("actor") != change_set.get("opened_by") or (needs_reason and latest not in reason):
        message = f"change set {identifier} records no update: {reason}"
        raise SandboxError(message)
    return f"change set {identifier} merged by the installation at {last.get('at')}: {reason}"


def _last_event(change_set: dict[str, object]) -> dict[str, object] | None:
    history = change_set.get("history")
    last = history[-1] if isinstance(history, list) and history else None
    return last if isinstance(last, dict) else None


def _merge_reason(change_set: dict[str, object]) -> str:
    """The reason its merge records, which names the version an update pins; "" if none."""
    last = _last_event(change_set)
    return str(last.get("reason")) if last is not None and last.get("event") == "merge" else ""


# ---------------------------------------------------------------- reads


def pages_answer(origin: str, seed_files: Path) -> list[str]:
    """On either stack, reading only: each staged project's content and its items answer. The
    way back's read (deploy_rehearsal_way_back): an older release offers no newer library, so
    what its pins say is not asked."""
    session = ada_session(origin, seed_files)
    for project in _read(seed_files).projects.values():
        session.call("GET", f"/projects/{project}/content")
        session.call("GET", f"/projects/{project}/content/items")
    return sorted(_read(seed_files).projects)


def ada_session(origin: str, seed_files: Path) -> Session:
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    ada = people["administrator"]
    account = accounts.Account(ada["email"], ada["name"], ada["password"])
    return Session(origin, accounts.session_token(origin, account))


def _installed(session: Session) -> str | None:
    found = session.call("GET", "/dmw-library")
    project = found.get("project_id") if isinstance(found, dict) else None
    return project if isinstance(project, str) else None


def _latest(session: Session, project: str) -> str:
    return accounts.text_at(session.call("GET", f"/projects/{project}/content"), "latest_version")


def _older_version(session: Session, library: str, latest: str) -> str:
    """The library version before its latest: the newest merge but the one that made it."""
    listed = session.call("GET", f"/projects/{library}/content/change-sets?state=merged")
    collection = latest.split("@", 1)[0]
    older = [
        f"{collection}@{accounts.text_at(entry, 'merge', 'merge_commit')}"
        for entry in (listed if isinstance(listed, list) else [])
        if isinstance(entry, dict)
    ]
    older = [version for version in older if version != latest]
    if not older:
        message = "the DMW library on the old stack has no version before its latest"
        raise SandboxError(message)
    return older[0]


def _pins(session: Session, project: str) -> object | None:
    """The libraries the project's bindings pin, once it has bindings."""
    listing = session.call("GET", f"/projects/{project}/content/items")
    items = listing.get("items") if isinstance(listing, dict) else None
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and item.get("name") == "Project bindings":
            return _pins_of_file(session, item.get("reference"))
    return None


def _pins_of_file(session: Session, reference: object) -> object | None:
    """The libraries a bindings item version file pins, or `None`."""
    if not isinstance(reference, str):
        return None
    read = session.call("GET", f"/content/items/{reference}/file")
    content = read.get("content") if isinstance(read, dict) else None
    return content.get("libraries") if isinstance(content, dict) else None


def _pinning_latest(session: Session, project: str, library: str) -> str | None:
    latest = _latest(session, library)
    return latest if _pins(session, project) == {library: latest} else None


def _project_change_sets(session: Session, project: str) -> list[dict[str, object]]:
    listed = session.call("GET", f"/projects/{project}/content/change-sets")
    return [
        entry for entry in (listed if isinstance(listed, list) else []) if isinstance(entry, dict)
    ]


def _library_change_sets(session: Session, project: str) -> list[dict[str, object]]:
    return [
        entry
        for entry in _project_change_sets(session, project)
        if entry.get("title") == UPDATE_TITLE
    ]


def _offered_or_moved(
    session: Session, project: str, library: str, latest: str
) -> list[str] | None:
    """The offers waiting in the project; `[]` if it pins the latest version without one;
    `None` until either."""
    waiting = [
        accounts.text_at(entry, "change_set_id")
        for entry in _library_change_sets(session, project)
        if entry.get("state") == "open"
    ]
    if waiting:
        return waiting
    return [] if _pins(session, project) == {library: latest} else None


def _until[T](found: Callable[[], T | None], failure: str) -> T:
    """What `found` reads once it reads something, within WAIT_SECONDS; SandboxError after."""
    deadline = time.monotonic() + WAIT_SECONDS
    while (result := found()) is None:
        if time.monotonic() > deadline:
            message = f"{failure} within {WAIT_SECONDS} s"
            raise SandboxError(message)
        time.sleep(POLL_SECONDS)
    return result


def _replayed(session: Session, change_set: str) -> dict[str, object]:
    """The older pin stands for a project that pinned that library version while it was the
    latest. Its items are now checked on the old stack's own process graph, which that version
    was never checked on, so its process shapes may fail there. The merge replays that recorded
    state, as the seed loader replays a recorded merge (seeding/change_set_replay.py, ADR-0027);
    Ada is the installation's administrator, who may."""
    review = session.call("GET", f"/content/change-sets/{change_set}/review")
    return {
        "check_run_id": _text_or_none(review, "review", "checks", "check_run_id"),
        "conflict_check_id": _text_or_none(review, "conflict_check", "conflict_check_id"),
        "note": "Fictional: the older pin as it was merged while its version was the latest.",
        "replays_recorded_history": True,
    }


def _text_or_none(value: object, *keys: str) -> str | None:
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, str) else None


def _prompt(name: str) -> dict[str, object]:
    text = f"{name}: a fictional prompt of the project's own."
    return {
        "operation": "create",
        "content": {"kind": "prompt", "name": name, "text": text, "description": text},
    }


def _bindings(library: str, version: str) -> dict[str, object]:
    return {
        "kind": "artifact",
        "name": "Project bindings",
        "description": "The fictional project's libraries.",
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": {"libraries": {library: version}},
    }


def _read(seed_files: Path) -> _Staged:
    state = json.loads((seed_files / LIBRARY_FILE).read_text(encoding="utf-8"))
    return _Staged(
        library=state["library"],
        older=state["older"],
        projects=dict(state["projects"]),
        offers={case: list(found) for case, found in state.get("offers", {}).items()},
        shipped=state.get("shipped"),
    )


def _write(seed_files: Path, state: _Staged) -> None:
    (seed_files / LIBRARY_FILE).write_text(state.to_json(), encoding="utf-8")
