"""The DMW library is part of DMW (ADR-0037): every start installs it as the installation, in
its project "DMW", which people only read; every project pins it and none can unpin it; an
older installation adopts the library a person loaded, and each project with items has the
latest applied with the release, whether it pins an older version or none (D2 and D3 as
amended on 2 Nov; the offers it clears are test_dmw_library_updates.py's). A tiny fictional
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
from dmw.api.dmw_library import keep_every_project_pinning
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.entry_point import build_application
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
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
_OWN_RULES_ID: Final = "019a0000-0000-7000-8000-0000000000c2"
_INSTALLED_WITHIN_SECONDS: Final = 60.0
_RULES: Final[dict[str, JsonValue]] = {"split": "paragraphs"}
_TOOL: Final = Path(__file__).resolve().parents[2] / "seed/library/items/tools/merge-rankings.py"
_TOOL_ID: Final = re.findall(r'^# item_id = "([^"]+)"$', _TOOL.read_text(), re.MULTILINE)[0]
_TOOL_NAME: Final = re.findall(r'^# name = "([^"]+)"$', _TOOL.read_text(), re.MULTILINE)[0]


def test_every_start_installs_it_and_every_new_project_pins_it(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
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
        release_test_database(settings)


def test_an_older_installation_adopts_its_library_and_applies_its_updates(tmp_path: Path) -> None:
    """The release's start applies the version it ships, in a project that pins an older one
    and as the first pin of one with items that pins none (ADR-0037 D2 and D3 as amended on
    2 Nov, F144: "OK tht should have been done with the redeployment automatically")."""
    settings = mongo_test_settings(tmp_path)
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
            pinning = _older_project(client, administrator, "Fictional pinning")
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
            without = _older_project(client, administrator, "Fictional notes")
            _merged(client, administrator, without, administrator_id, [_prompt("Fictional note")])

        for _ in range(2):  # a second start applies nothing twice
            with _installing(settings, tmp_path, shipped) as client:
                administrator = _log_in_headers(client)
                applied = partial(_pins_latest, client, administrator, library_id)
                latest = _wait_for(partial(applied, pinning))
                library = _dmw_project(client, administrator)
                assert library is not None
                assert (library["id"], library["name"]) == (library_id, "DMW")
                access = client.get(f"/api/projects/{library_id}/access", headers=administrator)
                assert {
                    str(at(person, "display_name"))
                    for person in each(access.json(), "named_people")
                } == {"Ada Fictional", "DMW"}
                # Its own load merges the retired tool's removal, though two members now
                # hold the project (four eyes are for people).
                assert _TOOL_NAME not in _items(client, administrator, library_id)
                # Applied as it shipped: one change set of the installation, merged, and no
                # offer waits for anyone.
                assert latest != pinned
                assert len(_merged_updates(client, administrator, pinning)) == 1
                assert _open_offers(client, administrator, pinning) == []
                # A project with items but no library has its first pin applied alike.
                assert _wait_for(partial(applied, without)) == latest
                assert len(_merged_updates(client, administrator, without)) == 1
                assert _open_offers(client, administrator, without) == []
                # The person who loaded it may now only read it: only releases change it.
                refused = client.post(
                    f"/api/projects/{library_id}/content/change-sets",
                    headers=administrator,
                    json={"title": "Fictional change", "edits": [_prompt("Fictional own")]},
                )
                _assert_problem(refused, 403, "permission_denied")
    finally:
        release_test_database(settings)


def test_a_project_seed_loads_into_a_fresh_installation(tmp_path: Path) -> None:
    """From an empty database: the server installs the DMW library while a project seed with
    its own bindings, which pin no library yet, loads into a project it made meanwhile; the
    seed then pins the DMW library itself (the RG seed's path, `just seed-rg-full`). Until the
    seed has loaded it, the project is offered nothing; then it starts, at 1.0.0 whatever its
    load counted (I-7). Its prepared layer, binding another role, keeps the pin and the
    start."""
    settings = mongo_test_settings(tmp_path)
    seed = _project_seed(tmp_path)
    try:
        with _installing(settings, tmp_path) as client:
            first, administrator, administrator_id, _ = _project_with_reader(client)
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            # Made while the library loads, as a seed makes it: empty, its bindings to come.
            seeded = api.create_project("Fictional seeded").id
            library = _wait_for(partial(_dmw_project, client, administrator))
            # The reconciliation after the load has started the project that asked for it.
            _wait_for(partial(_pins, client, administrator, first))
            # The server started the project that asked for the library; it answers that start,
            # as a seed loaded into it asks.
            started = client.post(f"/api/projects/{first}/start", headers=administrator)
            assert started.status_code == 200, started.text
            assert started.json()["started_at"] == _latest(client, administrator, first)
            installed = client.get("/api/dmw-library", headers=administrator)
            expected = {"project_id": library["id"], "state": "installed", "reason": None}
            assert installed.json() == expected
            # A seed halfway: items, no pin yet. The reconciliation leaves it to its creator.
            _merged(client, administrator, seeded, administrator_id, [_prompt("Fictional half")])
            reconcile = partial(_reconcile, client, str(library["id"]))
            reconcile()
            assert _open_offers(client, administrator, seeded) == []

            report = seed_processes(
                api, read_process_seed(seed), project_name="Fictional seeded", user=user
            )

            assert report.project_id == seeded
            assert report.started_at == _latest(client, administrator, seeded)
            items = _items(client, administrator, seeded)
            assert "Project bindings" not in items
            pinned = {library["id"]: _latest(client, administrator, str(library["id"]))}
            bindings = _item_file(client, administrator, items["Fictional project bindings"])
            assert at(bindings, "content", "libraries") == pinned
            assert _content_versions(client, administrator, seeded) == ["1.0.0"]
            merged = client.get(
                f"/api/projects/{seeded}/content/change-sets",
                params={"state": "merged"},
                headers=administrator,
            )
            assert all("@" not in entry["title"] for entry in merged.json())
            reconcile()  # it pins the latest version already
            assert _open_offers(client, administrator, seeded) == []

            # A layer that replaces the bindings, whose file pins nothing, keeps the pin (D-01).
            _prepare_another_role(seed)
            again = seed_processes(
                api,
                read_process_seed(seed, with_prepared=True),
                project_name="Fictional seeded",
                user=user,
            )

            assert again.started_at == report.started_at
            items = _items(client, administrator, seeded)
            bindings = _item_file(client, administrator, items["Fictional project bindings"])
            assert at(bindings, "content", "libraries") == pinned
            assert at(bindings, "content", "roles") == {"fictional_rules": _OWN_RULES_ID}
            versions = _content_versions(client, administrator, seeded)
            assert len(versions) == 2
            assert versions[-1] == "1.0.0"
    finally:
        release_test_database(settings)


def test_a_project_starts_as_its_creator_asked_after_a_restart(tmp_path: Path) -> None:
    """A start that ends before the library has loaded forgets nothing: at the next start, a
    project whose creator asked for the library starts with it on their behalf; one made
    empty stays empty (ADR-0037 D2)."""
    settings = mongo_test_settings(tmp_path)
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
            # No library installed: a seed waits; the server starts what asked for it later.
            installed = client.get("/api/dmw-library", headers=administrator)
            assert installed.json() == {"project_id": None, "state": "loading", "reason": None}
            refused = client.post(f"/api/projects/{asked}/start", headers=administrator)
            _assert_problem(refused, 409, "illegal_state_transition")

        with _installing(settings, tmp_path) as client:
            administrator = _log_in_headers(client)
            library = _wait_for(partial(_dmw_project, client, administrator))
            assert _wait_for(partial(_pins, client, administrator, asked)) == {
                library["id"]: _latest(client, administrator, str(library["id"]))
            }
            assert _pins(client, administrator, made_empty) is None
    finally:
        release_test_database(settings)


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


def _prepare_another_role(seed: Path) -> None:
    """The seed's `prepared/` layer: a rules artifact of its own, bound to a role in its
    bindings, whose file pins no library, as the seed's do."""
    artifacts = seed / "prepared" / "artifacts"
    artifacts.mkdir(parents=True)
    rules = {
        "content": _RULES,
        "derived_from": [],
        "description": "How the fictional project's letters split.",
        "format": "dmw-artifact/1",
        "item_id": _OWN_RULES_ID,
        "media_type": "application/json",
        "name": "Fictional own rules",
        "schema": "fictional-rules/1",
    }
    (artifacts / "own-rules.json").write_bytes(readable_json_bytes(rules))
    bindings = json.loads((seed / "items" / "artifacts" / "project-bindings.json").read_bytes())
    bindings["content"]["roles"] = {"fictional_rules": _OWN_RULES_ID}
    (artifacts / "project-bindings.json").write_bytes(readable_json_bytes(bindings))


def _reconcile(client: TestClient, library: str) -> None:
    """The reconciliation every start runs after the load, run once more and awaited."""
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(
        keep_every_project_pinning,
        resources.accounts,
        resources.content,
        ProjectId.parse(library),
    )


def _content_versions(client: TestClient, headers: dict[str, str], project_id: str) -> list[str]:
    """The project content's version labels, newest first."""
    listed = client.get(f"/api/projects/{project_id}/version-labels/history", headers=headers)
    assert listed.status_code == 200, listed.text
    return [str(label["version"]) for label in listed.json()]


def _installing(settings: DmwSettings, directory: Path, seed: Path | None = None) -> TestClient:
    """The application as the server's launchers build it, on a fictional library seed."""
    server = settings.server.model_copy(
        update={"dmw_library_seed_directory": seed or _library_seed(directory)}
    )
    return TestClient(build_application(settings.model_copy(update={"server": server})))


def _library_seed(
    directory: Path, *, with_tool: bool = False, rules: dict[str, JsonValue] = _RULES
) -> Path:
    """A fictional library: its bindings declare it, with one starter, its `rules`; with a
    tool from the shipped library, or retiring that tool."""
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
            "content": rules,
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


def _wait_for[T](found: Callable[[], T | None], *, within: float = _INSTALLED_WITHIN_SECONDS) -> T:
    """What the installation, running in the background, has done once `found` sees it,
    within `within` seconds: the shipped library, with its history, takes longer than the
    fictional one."""
    deadline = time.monotonic() + within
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


def _pins_latest(
    client: TestClient, headers: dict[str, str], library_id: str, project_id: str
) -> str | None:
    """The library's latest version, once the project pins it."""
    latest = _latest(client, headers, library_id)
    return latest if _pins(client, headers, project_id) == {library_id: latest} else None


def _open_offers(
    client: TestClient, headers: dict[str, str], project_id: str
) -> list[dict[str, JsonValue]]:
    return _library_change_sets(client, headers, project_id, "open")


def _merged_updates(
    client: TestClient, headers: dict[str, str], project_id: str
) -> list[dict[str, JsonValue]]:
    return _library_change_sets(client, headers, project_id, "merged")


def _library_change_sets(
    client: TestClient, headers: dict[str, str], project_id: str, state: str
) -> list[dict[str, JsonValue]]:
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets",
        params={"state": state},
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


def _older_project(client: TestClient, headers: dict[str, str], name: str) -> str:
    """A project as an installation before ADR-0037 made it: stored records default to
    `starts_with_dmw_library`; with no library to start from, it starts empty."""
    created = client.post("/api/projects", json={"name": name}, headers=headers)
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
