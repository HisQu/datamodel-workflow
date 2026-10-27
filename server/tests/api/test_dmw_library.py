"""The DMW library is part of DMW (ADR-0037): every start installs it as the installation, in
its project "DMW", which people only read; every project pins it and none can unpin it; an
older installation adopts the library a person loaded, and each project with items is
offered the latest for review, whether it pins an older version or none. A tiny fictional
library seed stands in for the shipped one. Fictional projects and people only."""

from __future__ import annotations

import json
import re
import shutil
import time
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from dmw.entry_point import InProcessDmwLibrary
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.dmw_library import ShippedDmwLibrary
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import (
    SIGNUP_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _assert_problem,
    _project_with_reader,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings

pytestmark = pytest.mark.mongo_integration

_BINDINGS_ID: Final = "019a0000-0000-7000-8000-0000000000b1"
_RULES_ID: Final = "019a0000-0000-7000-8000-0000000000b2"
_INSTALLED_WITHIN_SECONDS: Final = 60.0
_RULES: Final[dict[str, JsonValue]] = {"split": "paragraphs"}
_TOOL: Final = Path(__file__).resolve().parents[2] / "seed/library/items/tools/merge-rankings.py"
_TOOL_ID: Final = re.findall(r'^# item_id = "([^"]+)"$', _TOOL.read_text(), re.MULTILINE)[0]
_TOOL_NAME: Final = re.findall(r'^# name = "([^"]+)"$', _TOOL.read_text(), re.MULTILINE)[0]


def test_every_start_installs_it_and_every_new_project_pins_it(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        with _installing(settings, tmp_path) as client:
            first, administrator, _, member = _project_with_reader(client)
            # Published once loaded: a project made meanwhile gets it in the reconciliation.
            _wait_for(partial(_pins, client, administrator, first))
            library = _dmw_project(client, administrator)
            assert library is not None
            assert library["name"] == "DMW"

            # A member who cannot read the DMW project creates a project: it pins it anyway.
            project_id = client.post(
                "/api/projects", json={"name": "Fictional letters"}, headers=member
            ).json()["id"]
            items = _items(client, member, project_id)
            assert set(items) == {"Project bindings", "Fictional rules"}
            assert _item_file(client, member, items["Fictional rules"])["content"] == _RULES
            bindings = _item_file(client, member, items["Project bindings"])
            latest = _latest(client, administrator, str(library["id"]))
            assert at(bindings, "content", "libraries") == {library["id"]: latest}

            # No edit unpins it; a Workflow is replaced by the project's own instead.
            stored = bindings["content"]
            assert isinstance(stored, dict)
            unpinned = {**bindings, "content": {**stored, "libraries": {}}}
            unpinned.pop("format")
            unpinned.pop("item_id")
            unpinned["kind"] = "artifact"
            refused = client.post(
                f"/api/projects/{project_id}/content/change-sets",
                headers=member,
                json={
                    "title": "Fictional unpin",
                    "edits": [
                        {
                            "operation": "replace",
                            "item_id": at(items["Project bindings"], "item_id"),
                            "content": unpinned,
                        }
                    ],
                },
            )
            _assert_problem(refused, 422, "definition_invalid")
            assert at(refused.json(), "details", "rule") == "required_library"
    finally:
        drop_test_database(settings)


def test_an_older_installation_adopts_its_library_and_offers_updates(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    loaded = _library_seed(tmp_path / "loaded", with_tool=True)
    shipped = _library_seed(tmp_path / "shipped")
    try:
        # Before ADR-0037: a person loads the library, with a tool; a project pins it; it
        # moves on. The release ships it without the tool, which it retires.
        with TestClient(application.create_app(settings)) as client:
            _, administrator, administrator_id, _ = _project_with_reader(client)
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            library_id = seed_processes(
                api, read_process_seed(loaded), project_name="DMW library", user=user
            ).project_id
            pinning = _project(client, administrator, "Fictional pinning")
            pinned = _latest(client, administrator, library_id)
            _merged(
                client,
                administrator,
                pinning,
                administrator_id,
                [{"operation": "create", "content": _bindings({library_id: pinned})}],
            )
            _merged(
                client, administrator, library_id, administrator_id, [_prompt("Fictional later")]
            )
            without = _project(client, administrator, "Fictional notes")
            _merged(client, administrator, without, administrator_id, [_prompt("Fictional note")])

        for _ in range(2):  # a second start offers nothing twice
            with _installing(settings, tmp_path, shipped) as client:
                administrator = _log_in_headers(client)
                offers = _wait_for(partial(_open_offers, client, administrator, pinning))
                assert len(offers) == 1
                library = _dmw_project(client, administrator)
                assert library is not None
                assert (library["id"], library["name"]) == (library_id, "DMW")
                members = client.get(f"/api/projects/{library_id}/members", headers=administrator)
                assert {str(at(member, "user", "display_name")) for member in members.json()} == {
                    "Ada Fictional",
                    "DMW",
                }
                # Its own load merges the retired tool's removal, though two members now
                # hold the project (four eyes are for people).
                assert _TOOL_NAME not in _items(client, administrator, library_id)
                # The offer is reviewed: until it is merged the project keeps its pin.
                kept = _items(client, administrator, pinning)["Project bindings"]
                assert at(_item_file(client, administrator, kept), "content", "libraries") == {
                    library_id: pinned
                }
                # A project with items but no library is offered its first pin alike.
                assert len(_wait_for(partial(_open_offers, client, administrator, without))) == 1
                assert "Project bindings" not in _items(client, administrator, without)
                # The person who loaded it may now only read it: only releases change it.
                refused = client.post(
                    f"/api/projects/{library_id}/content/change-sets",
                    headers=administrator,
                    json={"title": "Fictional change", "edits": [_prompt("Fictional own")]},
                )
                _assert_problem(refused, 403, "permission_denied")
    finally:
        drop_test_database(settings)


def test_a_project_seed_loads_into_a_fresh_installation(tmp_path: Path) -> None:
    """From an empty database: the server installs the DMW library while a project seed with
    its own bindings, which pin no library yet, loads into a project it made meanwhile; the
    seed then pins the DMW library itself (the RG seed's path, `just seed-rg-full`)."""
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        with _installing(settings, tmp_path) as client:
            first, administrator, _, _ = _project_with_reader(client)
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            # Made while the library loads, as a seed makes it: empty, its bindings to come.
            seeded = api.create_project("Fictional seeded").id
            library = _wait_for(partial(_dmw_project, client, administrator))
            # The reconciliation after the load has started the project that asked for it.
            _wait_for(partial(_pins, client, administrator, first))

            report = seed_processes(
                api,
                read_process_seed(_project_seed(tmp_path)),
                project_name="Fictional seeded",
                user=user,
            )

            assert report.project_id == seeded
            items = _items(client, administrator, seeded)
            assert "Project bindings" not in items
            bindings = _item_file(client, administrator, items["Fictional project bindings"])
            assert at(bindings, "content", "libraries") == {
                library["id"]: _latest(client, administrator, str(library["id"]))
            }
    finally:
        drop_test_database(settings)


def test_a_project_starts_as_its_creator_asked_after_a_restart(tmp_path: Path) -> None:
    """A start that ends before the library has loaded forgets nothing: at the next start, a
    project whose creator asked for the library starts with it on their behalf; one made
    empty stays empty (ADR-0037 D2)."""
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        # A start that never publishes a library, as one stopped during the load.
        with TestClient(application.create_app(settings)) as client:
            _, administrator, _, _ = _project_with_reader(client)
            created = client.post(
                "/api/projects", json={"name": "Fictional asked"}, headers=administrator
            )
            assert created.status_code == 201, created.text
            asked = str(created.json()["id"])
            made_empty = _project(client, administrator, "Fictional made empty")

        with _installing(settings, tmp_path) as client:
            administrator = _log_in_headers(client)
            library = _wait_for(partial(_dmw_project, client, administrator))
            assert _wait_for(partial(_pins, client, administrator, asked)) == {
                library["id"]: _latest(client, administrator, str(library["id"]))
            }
            assert _pins(client, administrator, made_empty) is None
    finally:
        drop_test_database(settings)


def _project_seed(directory: Path) -> Path:
    """A fictional project seed whose bindings pin no library and name the DMW library to
    pin, as RG's do."""
    seed = directory / "fictional-project"
    artifacts = seed / "items" / "artifacts"
    artifacts.mkdir(parents=True)
    manifest = {"format": "dmw-seed/2", "libraries": [{"project": "DMW library"}]}
    (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
    bindings = {
        "content": {"libraries": {}, "module": "project", "roles": {}},
        "derived_from": [],
        "description": "The fictional project's libraries.",
        "format": "dmw-artifact/1",
        "item_id": "019a0000-0000-7000-8000-0000000000c1",
        "media_type": "application/json",
        "name": "Fictional project bindings",
        "schema": "dmw-bindings/1",
    }
    (artifacts / "project-bindings.json").write_bytes(readable_json_bytes(bindings))
    return seed


def _installing(settings: DmwSettings, directory: Path, seed: Path | None = None) -> TestClient:
    library = ShippedDmwLibrary.read(seed or _library_seed(directory))
    return TestClient(application.create_app(settings, dmw_library=InProcessDmwLibrary(library)))


def _library_seed(directory: Path, *, with_tool: bool = False) -> Path:
    """A fictional library: its bindings declare it, with one starter; with a tool from
    the shipped library, or retiring that tool."""
    seed = directory / "fictional-library"
    artifacts = seed / "items" / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    if with_tool:
        (seed / "items" / "tools").mkdir()
        shutil.copyfile(_TOOL, seed / "items" / "tools" / _TOOL.name)
    else:
        retired = {"format": "dmw-seed/2", "retired": [{"kind": "tool", "item_id": _TOOL_ID}]}
        (seed / "seed.json").write_bytes(readable_json_bytes(retired))
    files = {
        "library-bindings.json": {
            "content": {
                "libraries": {},
                "module": "library",
                "roles": {},
                "starters": {"fictional_rules": _RULES_ID},
            },
            "derived_from": [],
            "description": "Declares the fictional library.",
            "format": "dmw-artifact/1",
            "item_id": _BINDINGS_ID,
            "media_type": "application/json",
            "name": "Fictional library bindings",
            "schema": "dmw-bindings/1",
        },
        "fictional-rules.json": {
            "content": _RULES,
            "derived_from": [],
            "description": "How fictional letters split.",
            "format": "dmw-artifact/1",
            "item_id": _RULES_ID,
            "media_type": "application/json",
            "name": "Fictional rules",
            "schema": "fictional-rules/1",
        },
    }
    for name, content in files.items():
        (artifacts / name).write_bytes(readable_json_bytes(content))
    return seed


def _wait_for[T](found: Callable[[], T | None]) -> T:
    """What the installation, running in the background, has done once `found` sees it."""
    deadline = time.monotonic() + _INSTALLED_WITHIN_SECONDS
    while (result := found()) is None or result == []:
        assert time.monotonic() < deadline, "The DMW library was not installed in time."
        time.sleep(0.2)
    return result


def _dmw_project(client: TestClient, headers: dict[str, str]) -> dict[str, JsonValue] | None:
    """The installation's project, once it holds the library."""
    for project in client.get("/api/projects", headers=headers).json():
        if project["installation_owned"]:
            content = client.get(f"/api/projects/{project['id']}/content", headers=headers)
            return project if content.status_code == 200 else None
    return None


def _pins(client: TestClient, headers: dict[str, str], project_id: str) -> object | None:
    """The libraries the project's bindings pin, once it has bindings."""
    listing = client.get(f"/api/projects/{project_id}/content/items", headers=headers)
    if listing.status_code != 200:
        return None
    items = {str(at(item, "name")): item for item in each(listing.json(), "items")}
    if "Project bindings" not in items:
        return None
    return at(_item_file(client, headers, items["Project bindings"]), "content", "libraries")


def _open_offers(
    client: TestClient, headers: dict[str, str], project_id: str
) -> list[dict[str, JsonValue]]:
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets",
        params={"state": "open"},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    return [entry for entry in listed.json() if entry["title"] == "Pin the DMW library"]


def _log_in_headers(client: TestClient) -> dict[str, str]:
    started = client.post(
        "/api/accounts/sessions",
        json={"email": ADMINISTRATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    )
    assert started.status_code == 201, started.text
    return {"Authorization": f"Bearer {started.json()['session_token']}"}


def _project(client: TestClient, headers: dict[str, str], name: str) -> str:
    created = client.post(
        "/api/projects", json={"name": name, "start_with_dmw_library": False}, headers=headers
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _latest(client: TestClient, headers: dict[str, str], project_id: str) -> str:
    content = client.get(f"/api/projects/{project_id}/content", headers=headers)
    assert content.status_code == 200, content.text
    return str(content.json()["latest_version"])


def _items(client: TestClient, headers: dict[str, str], project_id: str) -> dict[str, object]:
    listing = client.get(f"/api/projects/{project_id}/content/items", headers=headers)
    assert listing.status_code == 200, listing.text
    return {str(at(item, "name")): item for item in each(listing.json(), "items")}


def _item_file(client: TestClient, headers: dict[str, str], item: object) -> dict[str, JsonValue]:
    read = client.get(f"/api/content/items/{at(item, 'reference')}/file", headers=headers)
    assert read.status_code == 200, read.text
    content: dict[str, JsonValue] = json.loads(read.content)
    return content


def _bindings(libraries: dict[str, str]) -> dict[str, JsonValue]:
    return {
        "kind": "artifact",
        "name": "Project bindings",
        "description": "The fictional project's libraries.",
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": {"libraries": dict(libraries)},
    }


def _prompt(name: str) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {"kind": "prompt", "name": name, "text": name, "description": name},
    }
