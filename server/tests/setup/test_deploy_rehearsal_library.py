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
    monkeypatch: pytest.MonkeyPatch, latest: str, held: dict[str, list[dict[str, object]]]
) -> None:
    """A stack whose DMW library's latest version is `latest`, which each staged project pins,
    holding the library change sets `held` gives it."""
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
