"""Spec: an installation that runs the previous release upgrades to this one without anyone's
help (ADR-0037 D1 to D3, docs/deploy.md D-12). The previous release installs the library it
shipped, a fictional project pins it, and that release starts once more; then this release
starts over the same store. Its load ends installed with no seed proposal left waiting, it
publishes this release's library version and moves the project's pin to it (D3 as amended
on 2 Nov: the installation merges the move), and its next start proposes nothing.

The previous release runs as itself (tests/api/previous_release.py). MongoDB; the shipped
library; fictional people and project.

Each project starts this release from an older version of the library (one its history in
`server/seed/library/history` made), set once the previous release's own start has passed it:
the deployed release and this one usually ship the same library, and the move is this
release's to prove."""

from __future__ import annotations

import json
import logging
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.kernel.checks import OPEN_CHECK_STATUSES
from dmw.kernel.ids import ProjectId
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, open_conflicts, review_path
from tests.api.library_extraction import LIBRARY
from tests.api.previous_release import UpgradedStore, upgraded_store
from tests.api.shipped_library import _change_sets, shipped_load_outcome
from tests.api.test_dmw_library import (
    _item_file,
    _latest,
    _log_in_headers,
    _open_offers,
    _pins,
    _wait_for,
)
from tests.content.mongo_support import SETUP_TOKEN
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

_LIBRARY_LOGGER: Final = "dmw.api.dmw_library"
_PIN_UPDATED: Final = "The DMW library's pin in a project"
_PIN_NOT_KEPT: Final = "The DMW library's pin was not kept in a project"
_RECONCILED_WITHIN_SECONDS: Final = 300.0
"""The pin moves after publication, project by project, each move checked."""
_OLDER_COVERAGE_HISTORY: Final = "21-items-982840f85f53.json"
_COVERAGE_STEP_ID: Final = "01a1a085-e143-704d-917c-b1c53d89f30f"
_OLDER_CHECKS_HISTORY: Final = "01-2b8326c0d4ba.json"
_CHECKS_STEP_ID: Final = "01a15806-d722-75c5-a78e-28b99d10f224"


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_an_installation_of_the_previous_release_upgrades_to_this_one(tmp_path: Path) -> None:
    with upgraded_store(tmp_path) as store:
        with store.previous() as client:
            administrator, project = _administrator_with_project(client)
            library = _installed(client, administrator)
            shipped_before = _latest(client, administrator, library)
            _wait_for(partial(_pins, client, administrator, project))
            assert _pins(client, administrator, project) == {library: shipped_before}
        _pinning_an_older_version(store, library, project)

        with store.candidate() as client:
            headers = _log_in_headers(client)
            # The installation's own library is at the version this release ships: its load
            # ended installed, left nothing open, and a second start keeps it (below).
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            assert _change_sets(client, headers, library, "open") == []
            _wait_for(partial(_pinned_at, client, headers, project, {library: shipped}))
            assert _open_offers(client, headers, project) == []
            for moved in (library, project):  # to the process ontology it ships (V21)
                assert _process_ontology(client, moved) in {None, UpgradeState.CURRENT}
            merged = _merged(client, headers, (library, project))

        with store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            assert _latest(client, headers, library) == shipped
            assert _merged(client, headers, (library, project)) == merged
            for project_id in merged:
                assert _change_sets(client, headers, project_id, "open") == []


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_a_project_pinning_an_older_library_tool_step_upgrades_with_the_library(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A project created on the previous release holds a Workflow pinning real older versions
    of library tool steps from `server/seed/library/history` (one with explicit declarations
    and an older tool pin, one with derived declarations). After restarting on this release,
    the pin moves automatically and the checks route answers 200 with no failing process check.
    Its library pin starts from an older version, as the deployed release and this one usually
    ship the same library."""
    older_coverage = _historical_step_ref(_OLDER_COVERAGE_HISTORY, _COVERAGE_STEP_ID)
    older_checks = _historical_step_ref(_OLDER_CHECKS_HISTORY, _CHECKS_STEP_ID)
    with upgraded_store(tmp_path) as store:
        with store.previous() as client:
            administrator, project = _administrator_with_project(client)
            library = _installed(client, administrator)
            shipped_before = _latest(client, administrator, library)
            _wait_for(partial(_pins, client, administrator, project))
            assert _pins(client, administrator, project) == {library: shipped_before}
            workflow = _older_tool_step_workflow(older_coverage, older_checks)
            created: dict[str, JsonValue] = {"operation": "create", "content": workflow}
            _merge(client, administrator, project, "Fictional older tool-step Workflow", created)
            before_checks = client.get(
                f"/api/projects/{project}/content/ontology/checks", headers=administrator
            )
            assert before_checks.status_code == 200, before_checks.text
        _pinning_an_older_version(store, library, project)

        with caplog.at_level(logging.INFO, logger=_LIBRARY_LOGGER), store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            _wait_for(
                partial(
                    _pin_moved,
                    client,
                    headers,
                    project,
                    {library: shipped},
                    "Fictional letters",
                    caplog=caplog,
                ),
                within=_RECONCILED_WITHIN_SECONDS,
                failure=(
                    f"Fictional letters did not pin {shipped} within {_RECONCILED_WITHIN_SECONDS}s."
                ),
            )
            assert _open_offers(client, headers, project) == []
            assert _process_ontology(client, project) in {None, UpgradeState.CURRENT}
            after_checks = client.get(
                f"/api/projects/{project}/content/ontology/checks", headers=headers
            )
            assert after_checks.status_code == 200, after_checks.text
            process_results = after_checks.json()["process"]["results"]
            failing = [r for r in process_results if r["status"] in OPEN_CHECK_STATUSES]
            assert failing == [], failing
            # The older tool-step pins stayed untouched after the library pin moved.
            items = client.get(f"/api/projects/{project}/content/items", headers=headers)
            assert items.status_code == 200, items.text
            (workflow_entry,) = [
                entry
                for entry in items.json()["items"]
                if entry["name"] == "Fictional older tool-step pins"
            ]
            workflow_file = client.get(
                f"/api/content/items/{workflow_entry['reference']}/file", headers=headers
            )
            assert workflow_file.status_code == 200, workflow_file.text
            pinned_steps = [step["step"] for step in json.loads(workflow_file.content)["steps"]]
            assert pinned_steps == [older_coverage, older_checks]


def _pinning_an_older_version(store: UpgradedStore, library: str, project: str) -> str:
    """The previous release started again on its `library`, its own reconciliation past
    `project` (its log says so), and the project then pinned to the library version before the
    latest: a version the library's history made, which only this release's start may move.
    That version."""
    log_from = store.log.stat().st_size
    with store.previous() as client:
        headers = _log_in_headers(client)
        assert _installed(client, headers) == library
        _wait_for(
            partial(_kept_by_the_previous_release, store.log, log_from, project),
            within=_RECONCILED_WITHIN_SECONDS,
            failure=(
                f"The previous release's start logged no '{_PIN_UPDATED}' line for {project} "
                f"within {_RECONCILED_WITHIN_SECONDS}s, so its own reconciliation may still move "
                f"the pin; see {store.log}."
            ),
        )
        older = _version_before(client, headers, library)
        _pin(client, headers, project, {library: older})
        assert _pins(client, headers, project) == {library: older}
    return older


def _kept_by_the_previous_release(log: Path, log_from: int, project: str) -> bool | None:
    """True once the previous release's log, from `log_from` on, has its pin line for
    `project`: its reconciliation visits each project once per start."""
    with log.open("rb") as written:
        written.seek(log_from)
        lines = written.read().decode("utf-8", errors="replace").splitlines()
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or not isinstance(fields := record.get("fields"), dict):
            continue
        pinned = record.get("message") in {_PIN_UPDATED, _PIN_NOT_KEPT}
        if pinned and fields.get("project") == project:
            return True
    return None


def _version_before(client: httpx2.Client, headers: dict[str, str], library: str) -> str:
    """The library version its newest merge but one made, from its history."""
    listed = client.get(
        f"/api/projects/{library}/content/change-sets",
        params={"state": "merged"},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    latest = _latest(client, headers, library)
    collection = latest.split("@", 1)[0]
    versions = [f"{collection}@{entry['merge']['merge_commit']}" for entry in listed.json()]
    older = [version for version in versions if version != latest]
    assert older, f"The library {library} has no version before {latest}."
    return older[0]


def _pin(
    client: httpx2.Client, headers: dict[str, str], project: str, libraries: dict[str, str]
) -> None:
    """The project's bindings changed to pin `libraries`, merged by its administrator."""
    listing = client.get(f"/api/projects/{project}/content/items", headers=headers)
    assert listing.status_code == 200, listing.text
    (bindings,) = [item for item in listing.json()["items"] if item["name"] == "Project bindings"]
    item_id, blob = str(bindings["reference"]).split("@", 1)
    # The stored file, as an edit's definition (as test_dmw_library's unpin builds it).
    stored = _item_file(client, headers, bindings)
    kept = stored["content"]
    assert isinstance(kept, dict)
    pins: dict[str, JsonValue] = dict(libraries)
    definition = {**stored, "kind": "artifact", "content": {**kept, "libraries": pins}}
    definition.pop("format")
    definition.pop("item_id")
    edit: dict[str, JsonValue] = {
        "operation": "replace",
        "item_id": item_id,
        "based_on": blob,
        "content": definition,
    }
    _merge(client, headers, project, "Fictional older library pin", edit, replay=True)


def _historical_step_ref(history_file: str, item_id: str) -> str:
    """A real older library step's `item_id@blob` from `server/seed/library/history`."""
    data = json.loads((LIBRARY / "history" / history_file).read_text(encoding="utf-8"))
    for change_set in data["change_sets"]:
        for item in change_set["items"]:
            if item.get("item_id") == item_id and item.get("kind") == "step":
                blob = git_blob_id(str(item["file"]).encode("utf-8"))
                return f"{item_id}@{blob}"
    pytest.fail(f"Step {item_id} not found in {history_file}")


def _older_tool_step_workflow(older_coverage: str, older_checks: str) -> dict[str, JsonValue]:
    return {
        "kind": "workflow",
        "name": "Fictional older tool-step pins",
        "description": "Pins older versions of library tool steps from library history.",
        "derived_from": None,
        "declared_inputs": [
            {
                "name": "candidates",
                "label": "Proposed change",
                "description": "The change set whose questions are checked.",
                "destination": "coverage.candidates",
                "accepts": [{"type": "https://w3id.org/hisqu/dmw/process#ChangeSet"}],
                "required": True,
                "default": None,
            }
        ],
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "coverage",
                "role": "main",
                "start": "automatic",
                "step": older_coverage,
                "input_bindings": {},
            },
            {
                "key": "check",
                "role": "main",
                "start": "automatic",
                "step": older_checks,
                "input_bindings": {
                    "change_set": {"from_step": "coverage", "part": "consolidated"},
                },
            },
        ],
        "exports": {
            "report": {"from_step": "check", "part": "report"},
            "matches": {"from_step": "coverage", "part": "matches"},
            "coverage_report": {"from_step": "coverage", "part": "report"},
        },
        "outcome_conditions": [
            {"kind": "check_passes", "step": "check", "part": "report"},
        ],
    }


def _merge(
    client: httpx2.Client,
    headers: dict[str, str],
    project: str,
    title: str,
    edit: dict[str, JsonValue],
    *,
    replay: bool = False,
) -> None:
    """One edit in the project, proposed and merged by its administrator. With `replay`, the
    merge replays a state the library's history recorded, as a seed's replay does
    (seeding/change_set_replay.py, ADR-0027): an older library version's items are checked on
    today's process graph, which they were never checked on, so their shapes may fail there."""
    proposed = client.post(
        f"/api/projects/{project}/content/change-sets",
        json={"title": title, "edits": [edit]},
        headers=headers,
    )
    assert proposed.status_code == 201, proposed.text
    view = proposed.json()
    change_set = view["change_set"]["change_set_id"]
    body: dict[str, JsonValue] = {"reviewed_head": view["head"], "reason": "Fictional."}
    if replay:
        review = client.get(
            f"/api{review_path(change_set)}", params=WITHOUT_BLOCKS, headers=headers
        )
        assert review.status_code == 200, review.text
        body["acknowledgement"] = {
            "check_run_id": nested_value(review.json(), "review", "checks", "check_run_id"),
            "conflict_check_id": nested_value(review.json(), "conflict_check", "conflict_check_id"),
            "note": "Fictional: the older pin as it was merged while its version was the latest.",
            "replays_recorded_history": True,
        }
    merged = client.post(f"/api/content/change-sets/{change_set}/merge", json=body, headers=headers)
    assert merged.status_code == 200, merged.text


def _pin_moved(
    client: httpx2.Client,
    headers: dict[str, str],
    project: str,
    pins: dict[str, str],
    name: str,
    *,
    caplog: pytest.LogCaptureFixture,
    bindings: str = "Project bindings",
) -> bool | None:
    """True once the project pins `pins`; fails fast when the library owner's log records a
    refusal or error for `project`, instead of waiting out the timeout."""
    if _pins(client, headers, project, bindings) == pins:
        return True
    for record in list(caplog.records):
        if record.name != _LIBRARY_LOGGER:
            continue
        message = record.getMessage()
        if record.levelno >= logging.ERROR:
            pytest.fail(
                f"The DMW library background task failed while moving {name}'s pin: {message}"
            )
        fields: object = getattr(record, "dmw_fields", None)
        if not isinstance(fields, dict) or fields.get("project") != project:
            continue
        if message == _PIN_UPDATED and fields.get("update") in {"applied", "current"}:
            actual = _pins(client, headers, project, bindings)
            if actual == pins:
                return True
            pytest.fail(
                f"{name}'s pin log recorded {fields}, but its bindings hold {actual} "
                f"instead of {pins}."
            )
        if message in {_PIN_UPDATED, _PIN_NOT_KEPT}:
            offers = _open_offers(client, headers, project)
            pytest.fail(
                f"The installation did not move {name}'s pin: {message} ({fields}); "
                f"open offers: {offers}"
            )
    return None


def _merged(
    client: httpx2.Client, headers: dict[str, str], projects: tuple[str, ...]
) -> dict[str, list[str]]:
    return {project: _change_sets(client, headers, project, "merged") for project in projects}


def _administrator_with_project(client: httpx2.Client) -> tuple[dict[str, str], str]:
    """The first administrator, signed in, and a project they made, which starts with the
    DMW library as a new project does."""
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    headers = _log_in_headers(client)
    project = client.post("/api/projects", json={"name": "Fictional letters"}, headers=headers)
    assert project.status_code == 201, project.text
    return headers, str(project.json()["id"])


def _installed(client: httpx2.Client, headers: dict[str, str]) -> str:
    """The library this start installed, once its load has ended; a failed load names its
    reason and each seed proposal it left open, with that proposal's conflicts."""
    outcome = shipped_load_outcome(client, headers)
    if outcome["state"] != "installed":
        library = next(
            str(project["id"])
            for project in client.get("/api/projects", headers=headers).json()
            if project["installation_owned"]
        )
        left = {
            change_set: _conflicts(client, headers, change_set)
            for change_set in _change_sets(client, headers, library, "open")
        }
        pytest.fail(f"The DMW library failed: {outcome['reason']}\nOpen, with conflicts: {left}")
    return str(outcome["project_id"])


def _conflicts(client: httpx2.Client, headers: dict[str, str], change_set: str) -> object:
    review = client.get(f"/api{review_path(change_set)}", params=WITHOUT_BLOCKS, headers=headers)
    assert review.status_code == 200, review.text
    body: JsonValue = review.json()
    found = open_conflicts(body)
    return None if found is None else sorted(found)


def _pinned_at(
    client: httpx2.Client, headers: dict[str, str], project: str, pins: dict[str, str]
) -> bool | None:
    """True once the project pins `pins`: the reconciliation runs after publication."""
    return True if _pins(client, headers, project) == pins else None


def _process_ontology(client: TestClient, project_id: str) -> UpgradeState | None:
    """Where the project stands towards the DMW process ontology this release ships."""
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    found = client.portal.call(
        resources.content.process_ontology.preflight, ProjectId.parse(project_id)
    )
    return None if found is None else found.state
