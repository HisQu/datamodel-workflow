"""Spec: a deploy rehearsal proves that the start of the release it rehearses applies the DMW
library version that release ships, once, in each staged project (docs/deploy.md D-12; ADR-0037
Amendment 3: "The DMW library version a release ships is applied with that release's start").
An old stack that already carries Amendment 3 applies its own version at its restart, before or
after the rehearsal looks; that update is the old release's, so it neither counts for the new one
nor stands in for it. Bare Python on `scripts/`, the stacks' answers fictional."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

    from pydantic import JsonValue

library: ModuleType = importlib.import_module("deploy_rehearsal_library")
accounts: ModuleType = importlib.import_module("sandbox_runner.accounts")
sandbox: ModuleType = importlib.import_module("sandbox_runner")

ORIGIN: Final = "https://rehearsal.invalid"
LIBRARY: Final = "01a00000-0000-7000-8000-000000000001"
FIRST: Final = "01a00000-0000-7000-8000-000000000002"
OLDER: Final = "01a00000-0000-7000-8000-000000000004"
INSTALLATION: Final = "01a00000-0000-7000-8000-000000000003"
OLD_VERSION: Final = f"{LIBRARY}@{'a' * 40}"
NEW_VERSION: Final = f"{LIBRARY}@{'b' * 40}"
OLD_OFFER: Final = "01a00000-0000-7000-8000-00000000000a"
NEW_UPDATE: Final = "01a00000-0000-7000-8000-00000000000b"
OLDER_UPDATE: Final = "01a00000-0000-7000-8000-00000000000c"
OLD_MIGRATION: Final = "01a00000-0000-7000-8000-00000000000d"
NEW_MIGRATION: Final = "01a00000-0000-7000-8000-00000000000e"
CURATOR: Final = "01a00000-0000-7000-8000-00000000000f"


def _migration(change_set_id: str, *, merged_by: str = INSTALLATION) -> dict[str, object]:
    """A merged 'Process ontology 1.0.0' change set whose reason names no library commit."""
    return {
        "change_set_id": change_set_id,
        "title": library.MIGRATION_TITLE,
        "state": "merged",
        "opened_by": INSTALLATION,
        "history": [
            {"event": "open", "actor": INSTALLATION},
            {
                "event": "merge",
                "actor": merged_by,
                "at": "2026-12-11T00:10:00+01:00",
                "reason": "Process ontology 1.0.0: pins move to the new library version.",
            },
        ],
    }


def _update(change_set_id: str, version: str) -> dict[str, object]:
    """A 'Pin the DMW library' change set the installation opened and merged for `version`."""
    return {
        "change_set_id": change_set_id,
        "title": library.UPDATE_TITLE,
        "state": "merged",
        "opened_by": INSTALLATION,
        "history": [
            {"event": "open", "actor": INSTALLATION},
            {
                "event": "merge",
                "actor": INSTALLATION,
                "at": "2026-11-02T16:00:00+01:00",
                "reason": f"Applied with the release that ships it. Pins {version}.",
            },
        ],
    }


def _stack(
    monkeypatch: pytest.MonkeyPatch,
    latest: str,
    held: dict[str, list[dict[str, object]]],
    *,
    bindings_diffs: dict[str, tuple[str | None, str | None]] | None = None,
) -> None:
    """A stack whose DMW library's latest version is `latest`, which each staged project pins,
    holding the change sets `held` gives it. `bindings_diffs` maps a merged migration's ID to
    `(old_pinned, new_pinned)` for its `Project bindings` diff (`new_pinned=None` means the
    change set did not touch `Project bindings`)."""
    answers: dict[tuple[str, str], object] = {
        ("GET", "/dmw-library"): {"project_id": LIBRARY},
        ("GET", f"/projects/{LIBRARY}/content"): {"latest_version": latest},
    }
    for project, change_sets in held.items():
        bindings = f"{project}-bindings@1"
        answers[("GET", f"/projects/{project}/content/items")] = {
            "items": [{"name": "Project bindings", "reference": bindings}]
        }
        answers[("GET", f"/content/items/{bindings}/file")] = {
            "content": {"libraries": {LIBRARY: latest}}
        }
        answers[("GET", f"/projects/{project}/content/change-sets")] = change_sets
    for change_set_id, (old_pin, new_pin) in (bindings_diffs or {}).items():
        items: list[dict[str, object]] = []
        if new_pin is not None:
            new_ref = f"{change_set_id}-bindings@new"
            answers[("GET", f"/content/items/{new_ref}/file")] = {
                "content": {"libraries": {LIBRARY: new_pin}}
            }
            old_ref: str | None = None
            if old_pin is not None:
                old_ref = f"{change_set_id}-bindings@old"
                answers[("GET", f"/content/items/{old_ref}/file")] = {
                    "content": {"libraries": {LIBRARY: old_pin}}
                }
            items.append({"name": "Project bindings", "old": old_ref, "new": new_ref})
        else:
            items.append({"name": "Fictional prompt", "old": None, "new": f"{change_set_id}-p@1"})
        answers[("GET", f"/content/change-sets/{change_set_id}")] = {"items": items}

    def answer(_origin: str, method: str, path: str, *_rest: object) -> object:
        return answers[(method, path)]

    monkeypatch.setattr(accounts, "api", answer)
    monkeypatch.setattr(accounts, "session_token", lambda _origin, _account: "fictional-session")


def _staged(tmp_path: Path, offers: dict[str, list[str]], shipped: str | None) -> Path:
    """The seed folder after the old stack's restart: Ada, both projects, what the rehearsal
    saw waiting, and the version the old stack shipped (`None`: before it was recorded)."""
    people: JsonValue = {
        "administrator": {"email": "ada@example.invalid", "name": "Ada", "password": "x"}
    }
    (tmp_path / "accounts.json").write_text(compact_json_text(people), encoding="utf-8")
    staged: dict[str, JsonValue] = {
        "library": LIBRARY,
        "older": f"{LIBRARY}@{'9' * 40}",
        "projects": {library.FIRST_PIN: FIRST, library.OLDER_PIN: OLDER},
        "offers": {case: list(found) for case, found in offers.items()},
    }
    if shipped is not None:
        staged["shipped"] = shipped
    (tmp_path / library.LIBRARY_FILE).write_text(compact_json_text(staged), encoding="utf-8")
    return tmp_path


def test_the_old_stacks_own_update_does_not_count_for_the_new_release(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The old stack merged its own first pin seconds after the rehearsal saw it open; the new
    release ships another version and merges one update for it in each project."""
    seed = _staged(tmp_path, {library.FIRST_PIN: [OLD_OFFER], library.OLDER_PIN: []}, OLD_VERSION)
    _stack(
        monkeypatch,
        NEW_VERSION,
        {
            FIRST: [_update(OLD_OFFER, OLD_VERSION), _update(NEW_UPDATE, NEW_VERSION)],
            OLDER: [_update(OLDER_UPDATE, NEW_VERSION)],
        },
    )

    first, older = library.applied(ORIGIN, seed)

    assert f"change set {NEW_UPDATE} merged by the installation" in first
    assert f"change set {OLDER_UPDATE} merged by the installation" in older


def test_an_ontology_migration_pinning_the_shipped_version_proves_the_update(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """When the ontology migration moves a stale library pin itself, no 'Pin the DMW library'
    change set is opened on the new stack: the older migration pinned the old version and the
    new installation-merged migration pinned the shipped version, so `applied()` passes."""
    seed = _staged(tmp_path, {library.FIRST_PIN: [], library.OLDER_PIN: []}, OLD_VERSION)
    _stack(
        monkeypatch,
        NEW_VERSION,
        {
            FIRST: [_update(OLD_OFFER, OLD_VERSION), _migration(NEW_UPDATE)],
            OLDER: [_migration(OLD_MIGRATION), _migration(NEW_MIGRATION)],
        },
        bindings_diffs={
            NEW_UPDATE: (OLD_VERSION, NEW_VERSION),
            OLD_MIGRATION: (f"{LIBRARY}@{'9' * 40}", OLD_VERSION),
            NEW_MIGRATION: (OLD_VERSION, NEW_VERSION),
        },
    )

    first, older = library.applied(ORIGIN, seed)

    assert f"change set {NEW_UPDATE} merged by the installation" in first
    assert f"change set {NEW_MIGRATION} merged by the installation" in older


@pytest.mark.parametrize(
    ("change_sets", "diffs", "expected"),
    [
        # Only the older migration exists: its merged bindings pin the old version, not the new one.
        (
            [_migration(OLD_MIGRATION)],
            {OLD_MIGRATION: (f"{LIBRARY}@{'9' * 40}", OLD_VERSION)},
            "naming the version this release ships",
        ),
        # A migration that did not touch Project bindings does not prove the shipped pin.
        (
            [_migration(NEW_MIGRATION)],
            {NEW_MIGRATION: (None, None)},
            "naming the version this release ships",
        ),
        # A migration merged by a curator rather than the installation does not count.
        (
            [_migration(NEW_MIGRATION, merged_by=CURATOR)],
            {NEW_MIGRATION: (OLD_VERSION, NEW_VERSION)},
            "naming the version this release ships",
        ),
        # An open 'Pin the DMW library' offer still fails even alongside a valid migration.
        (
            [
                _migration(NEW_MIGRATION),
                {"change_set_id": OLD_OFFER, "title": library.UPDATE_TITLE, "state": "open"},
            ],
            {NEW_MIGRATION: (OLD_VERSION, NEW_VERSION)},
            "still wait",
        ),
    ],
    ids=[
        "migration pins old version",
        "migration does not touch bindings",
        "migration merged by curator",
        "open offer still fails",
    ],
)
def test_a_migration_that_does_not_pin_the_shipped_version_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    change_sets: list[dict[str, object]],
    diffs: dict[str, tuple[str | None, str | None]],
    expected: str,
) -> None:
    seed = _staged(tmp_path, {library.FIRST_PIN: [], library.OLDER_PIN: []}, OLD_VERSION)
    _stack(
        monkeypatch,
        NEW_VERSION,
        {FIRST: [_update(NEW_UPDATE, NEW_VERSION)], OLDER: change_sets},
        bindings_diffs=diffs,
    )

    with pytest.raises(sandbox.SandboxError, match=expected):
        library.applied(ORIGIN, seed)


@pytest.mark.parametrize(
    ("offers", "updates", "named"),
    [
        # Only the old stack's update was merged: nothing names the version this release ships.
        (
            {library.FIRST_PIN: [OLD_OFFER], library.OLDER_PIN: []},
            {FIRST: [_update(OLD_OFFER, OLD_VERSION)], OLDER: []},
            "naming the version this release ships",
        ),
        # The older pin was moved by the old stack, which left no offer; this release ships
        # another version, so its own update must be there too, not only the pin.
        (
            {library.FIRST_PIN: [], library.OLDER_PIN: []},
            {FIRST: [_update(NEW_UPDATE, NEW_VERSION)], OLDER: []},
            OLDER,
        ),
    ],
    ids=["only the old stack's update", "a project the old stack left nothing in"],
)
def test_a_release_whose_start_applied_no_update_of_its_own_fails_the_rehearsal(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    offers: dict[str, list[str]],
    updates: dict[str, list[dict[str, object]]],
    named: str,
) -> None:
    seed = _staged(tmp_path, offers, OLD_VERSION)
    _stack(monkeypatch, NEW_VERSION, updates)

    with pytest.raises(sandbox.SandboxError, match=named):
        library.applied(ORIGIN, seed)


def test_an_old_stack_that_applied_the_first_pin_before_the_rehearsal_looked_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Its restart merged the first pin before the first poll: no offer was ever seen open. The
    rehearsal records that, and the version the old stack shipped."""
    seed = _staged(tmp_path, {}, None)
    _stack(monkeypatch, OLD_VERSION, {FIRST: [_update(OLD_OFFER, OLD_VERSION)], OLDER: []})

    lines = library.offered(ORIGIN, seed)

    assert f"{library.FIRST_PIN}: the old stack applied {OLD_VERSION} in {FIRST}" in lines
    assert library.staged(seed)
    assert f'"shipped":"{OLD_VERSION}"' in (seed / library.LIBRARY_FILE).read_text(
        encoding="utf-8"
    ).replace(" ", "").replace("\n", "")
