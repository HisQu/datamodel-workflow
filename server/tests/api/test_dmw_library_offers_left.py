"""An offer an earlier release left for the version this release still ships (ADR-0037
Amendment 3; F142, F144): where the project keeps system changes for its curators (MA-C1), it
waits, and says what it pins in place of which version and which of the project's own copies
the library holds in another version, as an update proposed now does. Fictional projects,
people and libraries only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.test_dmw_library import (
    _bindings,
    _installing,
    _items,
    _latest,
    _library_seed,
    _log_in_headers,
    _older_project,
    _open_offers,
    _reconcile,
    _wait_for,
)
from tests.api.test_dmw_library_updates import (
    _CHANGED_RULES,
    _OWN_COPY,
    _installation_merges,
    _offer_as_before,
    _own_copy,
)
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _project_with_reader,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def test_an_offer_left_for_the_shipped_version_says_what_it_pins_and_keeps(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(tmp_path)
    loaded = _library_seed(tmp_path / "loaded", with_tool=True)
    shipped = _library_seed(tmp_path / "shipped", with_tool=True, rules=_CHANGED_RULES)
    try:
        with TestClient(application.create_app(settings)) as client:
            _, administrator, administrator_id, _ = _project_with_reader(client)
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            library_id = seed_processes(
                api, read_process_seed(loaded), project_name="DMW library", user=user
            ).project_id
            first = _latest(client, administrator, library_id)
            rules = _items(client, administrator, library_id)["Fictional rules"]
            project = _older_project(client, administrator, "Fictional curated")
            edits: list[dict[str, JsonValue]] = [
                {"operation": "create", "content": _bindings({library_id: first})},
                {"operation": "create", "content": _own_copy(rules)},
            ]
            _merged(client, administrator, project, administrator_id, edits)
            _installation_merges(client, administrator, project, merges=False)
            # The library moves to the version the release ships; it was offered then.
            changed = [_changed_rules(rules)]
            _merged(client, administrator, library_id, administrator_id, changed)
            offer = _offer_as_before(client, project, library_id)

        with _installing(settings, tmp_path, shipped) as client:
            administrator = _log_in_headers(client)
            _wait_for(partial(_published, client, administrator))
            latest = _latest(client, administrator, library_id)
            _reconcile(client, library_id)

            (waiting,) = _open_offers(client, administrator, project)
            assert waiting["change_set_id"] == offer
            description = str(waiting["description"])
            assert first in description
            assert latest in description
            assert _OWN_COPY in description
    finally:
        release_test_database(settings)


def _changed_rules(rules: object) -> dict[str, JsonValue]:
    """The library's rules as the shipped seed holds them."""
    item_id, blob = str(at(rules, "reference")).split("@", 1)
    return {
        "operation": "replace",
        "item_id": item_id,
        "based_on": blob,
        "content": {
            "kind": "artifact",
            "name": "Fictional rules",
            "description": "How fictional letters split.",
            "media_type": "application/json",
            "schema": "fictional-rules/1",
            "derived_from": [],
            "content": dict(_CHANGED_RULES),
        },
    }


def _published(client: TestClient, headers: dict[str, str]) -> bool | None:
    """Whether this start has installed the library; `None` until it has."""
    installed = client.get("/api/dmw-library", headers=headers).json()
    return True if installed["state"] == "installed" else None
