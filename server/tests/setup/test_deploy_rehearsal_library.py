"""Spec: a deploy rehearsal proves that the start of the release it rehearses applies the DMW
library version that release ships, once, in each staged project (docs/deploy.md D-12; ADR-0037
Amendment 3: "The DMW library version a release ships is applied with that release's start").
An old stack that already carries Amendment 3 applies its own version at its restart; that update
is the old release's, so it neither counts for the new one nor stands in for it. Bare Python on
`scripts/`, the stack's answers fictional."""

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
PROJECT: Final = "01a00000-0000-7000-8000-000000000002"
INSTALLATION: Final = "01a00000-0000-7000-8000-000000000003"
OLD_VERSION: Final = f"{LIBRARY}@{'a' * 40}"
NEW_VERSION: Final = f"{LIBRARY}@{'b' * 40}"
OLD_OFFER: Final = "01a00000-0000-7000-8000-00000000000a"
NEW_UPDATE: Final = "01a00000-0000-7000-8000-00000000000b"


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


def _new_stack(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, change_sets: list[dict[str, object]]
) -> Path:
    """The new stack's answers: the first-pin project pins the latest version and holds
    `change_sets`; the old stack's restart was seen with its offer open. The seed folder."""
    answers: dict[tuple[str, str], object] = {
        ("GET", "/dmw-library"): {"project_id": LIBRARY},
        ("GET", f"/projects/{LIBRARY}/content"): {"latest_version": NEW_VERSION},
        ("GET", f"/projects/{PROJECT}/content/items"): {
            "items": [{"name": "Project bindings", "reference": "bindings@1"}]
        },
        ("GET", "/content/items/bindings@1/file"): {
            "content": {"libraries": {LIBRARY: NEW_VERSION}}
        },
        ("GET", f"/projects/{PROJECT}/content/change-sets"): change_sets,
    }

    def answer(_origin: str, method: str, path: str, *_rest: object) -> object:
        return answers[(method, path)]

    monkeypatch.setattr(accounts, "api", answer)
    monkeypatch.setattr(accounts, "session_token", lambda _origin, _account: "fictional-session")
    people: JsonValue = {
        "administrator": {"email": "ada@example.invalid", "name": "Ada", "password": "x"}
    }
    (tmp_path / "accounts.json").write_text(compact_json_text(people), encoding="utf-8")
    staged: JsonValue = {
        "library": LIBRARY,
        "older": OLD_VERSION,
        "projects": {library.FIRST_PIN: PROJECT},
        "offers": {library.FIRST_PIN: [OLD_OFFER]},
    }
    (tmp_path / library.LIBRARY_FILE).write_text(compact_json_text(staged), encoding="utf-8")
    return tmp_path


def test_the_old_stacks_own_update_does_not_count_for_the_new_release(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The old stack merged its own first pin seconds after the rehearsal saw it open; the new
    release ships another version and merges one update for it."""
    seed = _new_stack(
        monkeypatch, tmp_path, [_update(OLD_OFFER, OLD_VERSION), _update(NEW_UPDATE, NEW_VERSION)]
    )

    (line,) = library.applied(ORIGIN, seed)

    assert f"change set {NEW_UPDATE} merged by the installation" in line
    assert NEW_VERSION in line


def test_a_release_whose_start_applied_no_update_of_its_own_fails_the_rehearsal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Only the old stack's update was merged: nothing names the version this release ships."""
    seed = _new_stack(monkeypatch, tmp_path, [_update(OLD_OFFER, OLD_VERSION)])

    with pytest.raises(sandbox.SandboxError, match="naming the version this release ships"):
        library.applied(ORIGIN, seed)
