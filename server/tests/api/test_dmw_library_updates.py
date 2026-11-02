"""A release's start applies the DMW library it ships (ADR-0037 D2 and D3 as amended on 2 Nov;
F142, F144). Johannes: "OK tht should have been done with the redeployment automatically", and
"updates stay review if the human did them in the app".

- Each project that pins an older version has the latest pinned by one change set of the
  installation, merged at once, which records from which version to which.
- The offers releases before left wait no more: each older one is scrapped as superseded, and
  one for the latest is merged.
- A project whose rules keep system changes for its curators (MA-C1) has one offer waiting, the
  newest; once its rules let the installation merge, the next start merges that offer.
- An offer a person scrapped stays scrapped.
- A project's own copy of a library item stays its own, and the update names it.

Fictional projects, people and libraries only."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from dmw.api.dmw_library import installation_admission
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.domain.project_items import ChangeSetView
from dmw.kernel.ids import ProjectId
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.test_dmw_library import (
    _RULES,
    _TOOL_NAME,
    _bindings,
    _dmw_project,
    _installing,
    _item_file,
    _items,
    _latest,
    _library_change_sets,
    _library_seed,
    _log_in_headers,
    _older_project,
    _open_offers,
    _pins,
    _prompt,
    _reconcile,
    _wait_for,
)
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _assert_problem,
    _project_with_reader,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

_KEY_PREFIX: Final = "dmw-library-update:"
"""How releases before 2 Nov keyed their offers, as stored."""
_CHANGED_RULES: Final[dict[str, JsonValue]] = {"split": "lines"}
_OWN_COPY: Final = "Fictional own rules"


def test_an_older_installation_adopts_its_library_and_applies_its_updates(tmp_path: Path) -> None:
    """The release's start applies the version it ships, in a project that pins an older one
    and as the first pin of one with items that pins none."""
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
            bindings: list[dict[str, JsonValue]] = [
                {"operation": "create", "content": _bindings({library_id: pinned})}
            ]
            _merged(client, administrator, pinning, administrator_id, bindings)
            later = [_prompt("Fictional later")]
            _merged(client, administrator, library_id, administrator_id, later)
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
                assert len(_library_change_sets(client, administrator, pinning, "merged")) == 1
                assert _open_offers(client, administrator, pinning) == []
                # A project with items but no library has its first pin applied alike.
                assert _wait_for(partial(applied, without)) == latest
                assert len(_library_change_sets(client, administrator, without, "merged")) == 1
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


def test_a_start_applies_the_shipped_library_and_clears_the_offers_left_waiting(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(tmp_path)
    loaded = _library_seed(tmp_path / "loaded", with_tool=True)
    shipped = _library_seed(tmp_path / "shipped", rules=_CHANGED_RULES)
    try:
        with TestClient(application.create_app(settings)) as client:
            staged = _before_2_nov(client, loaded)

        # The release's start.
        with _installing(settings, tmp_path, shipped) as client:
            administrator = _log_in_headers(client)
            pinned = partial(_pins_latest, client, administrator, staged.library_id)
            latest = _wait_for(partial(pinned, staged.applied))
            assert latest != staged.first
            for project in staged.kept_for_curators:
                _wait_for(
                    partial(_superseded, client, administrator, project, staged.left[project])
                )
            _reconcile(client, staged.library_id)
            _assert_applied(client, administrator, staged, latest)
            _assert_kept_for_curators(client, administrator, staged, latest)
            waiting = _only_offer(client, administrator, staged.curated)
            scrapped = _only_offer(client, administrator, staged.scrapping)
            edited = _only_offer(client, administrator, staged.edited)

            # A curator scraps one; a person adds an edit of their own to another, as the
            # app's change set picker lets them; each project lets the installation merge
            # from now on.
            _scrap(client, administrator, scrapped)
            _add_an_edit(client, administrator, edited)
            for project in staged.kept_for_curators:
                _installation_merges(client, administrator, project, merges=True)
            before = _installations_in(client, administrator, staged)

        # The next start: the waiting offer is merged as it is; the scrapped one stays as the
        # curator left it; the one a person edited waits for review; nothing is applied twice.
        with _installing(settings, tmp_path, shipped) as client:
            administrator = _log_in_headers(client)
            pinned = partial(_pins_latest, client, administrator, staged.library_id)
            _wait_for(partial(pinned, staged.curated))
            _reconcile(client, staged.library_id)
            after = _installations_in(client, administrator, staged)
            assert {project: set(found) for project, found in after.items()} == {
                project: set(found) for project, found in before.items()
            }
            assert at(after[staged.curated][waiting], "state") == "merged"
            assert _open_offers(client, administrator, staged.curated) == []
            assert at(after[staged.scrapping][scrapped], "state") == "scrapped"
            assert at(after[staged.edited][edited], "state") == "open"
            for project in (staged.scrapping, staged.edited):
                assert _pins(client, administrator, project) == {staged.library_id: staged.first}
    finally:
        release_test_database(settings)


@dataclass(frozen=True, slots=True)
class _Staged:
    """What an installation held before 2 Nov."""

    library_id: str
    first: str
    """The library version each project pins."""
    applied: str
    curated: str
    """Its rules keep system changes for its curators."""
    scrapping: str
    """Its rules keep them too; a curator scraps the newest offer."""
    edited: str
    """Its rules keep them too; a person adds an edit to the newest offer."""
    left: dict[str, list[str]]
    """The offers each project was left, oldest first."""
    installation: str

    @property
    def kept_for_curators(self) -> tuple[str, ...]:
        return (self.curated, self.scrapping, self.edited)


def _before_2_nov(client: TestClient, loaded: Path) -> _Staged:
    """Four projects pin the library's first version, each with its own copy of the library's
    rules; three of them keep system changes for their curators. The library's next version
    changes its rules, the one after adds a prompt; each was offered to each project, as
    releases did then. A release's load keeps the library's items as they are (a seed without
    history, `ExistingItemPolicy.KEEP`), so the latest version holds the changed rules."""
    _, administrator, administrator_id, _ = _project_with_reader(client)
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    library_id = seed_processes(
        api, read_process_seed(loaded), project_name="DMW library", user=user
    ).project_id
    first = _latest(client, administrator, library_id)
    rules = _items(client, administrator, library_id)["Fictional rules"]
    names = ("Fictional applied", "Fictional curated", "Fictional scrapping", "Fictional edited")
    applied, curated, scrapping, edited = (
        _older_project(client, administrator, name) for name in names
    )
    for project in (applied, curated, scrapping, edited):
        edits: list[dict[str, JsonValue]] = [
            {"operation": "create", "content": _bindings({library_id: first})},
            {"operation": "create", "content": _own_copy(rules)},
        ]
        _merged(client, administrator, project, administrator_id, edits)
    for project in (curated, scrapping, edited):
        _installation_merges(client, administrator, project, merges=False)
    left: dict[str, list[str]] = {applied: [], curated: [], scrapping: [], edited: []}
    for edit in (changed_rules(rules), _prompt("Fictional latest")):
        _merged(client, administrator, library_id, administrator_id, [edit])
        for project, offers in left.items():
            offers.append(_offer_as_before(client, project, library_id))
    return _Staged(
        library_id=library_id,
        first=first,
        applied=applied,
        curated=curated,
        scrapping=scrapping,
        edited=edited,
        left=left,
        installation=_installation_id(client),
    )


def _assert_applied(
    client: TestClient, administrator: dict[str, str], staged: _Staged, latest: str
) -> None:
    """One change set of the installation, merged by it, records the update; the project's own
    copy stays its own, and the record names it. The offers left waiting are scrapped by the
    installation, naming what replaced them; none waits."""
    change_sets = _installations(client, administrator, staged.applied, staged.installation)
    update = _only(change_sets, "merged")
    last = at(update, "history", -1)
    assert (at(last, "event"), at(last, "actor")) == ("merge", staged.installation)
    description = str(update["description"])
    assert staged.first in description
    assert latest in description
    assert _OWN_COPY in description
    own = _items(client, administrator, staged.applied)[_OWN_COPY]
    assert _item_file(client, administrator, own)["content"] == _RULES
    for offer in staged.left[staged.applied]:
        _assert_superseded(change_sets[offer], staged.installation, latest)
    assert _open_offers(client, administrator, staged.applied) == []


def _assert_kept_for_curators(
    client: TestClient, administrator: dict[str, str], staged: _Staged, latest: str
) -> None:
    """Where system changes are kept for curators, the newest offer waits, alone; the older
    ones are superseded, and the pin stays."""
    for project in staged.kept_for_curators:
        change_sets = _installations(client, administrator, project, staged.installation)
        for offer in staged.left[project]:
            _assert_superseded(change_sets[offer], staged.installation, latest)
        assert len(_open_offers(client, administrator, project)) == 1
        assert _pins(client, administrator, project) == {staged.library_id: staged.first}


def _installations_in(
    client: TestClient, administrator: dict[str, str], staged: _Staged
) -> dict[str, dict[str, dict[str, JsonValue]]]:
    return {
        project: _installations(client, administrator, project, staged.installation)
        for project in (staged.applied, *staged.kept_for_curators)
    }


def _add_an_edit(client: TestClient, headers: dict[str, str], change_set_id: str) -> None:
    """A person's own edit on the change set's head."""
    change_set = f"/api/content/change-sets/{change_set_id}"
    read = client.get(change_set, headers=headers)
    assert read.status_code == 200, read.text
    commit = {"expected_head": read.json()["head"], "edits": [_prompt("Fictional own edit")]}
    added = client.post(f"{change_set}/commits", headers=headers, json=commit)
    assert added.status_code == 200, added.text


def _only_offer(client: TestClient, headers: dict[str, str], project_id: str) -> str:
    (offer,) = _open_offers(client, headers, project_id)
    return str(offer["change_set_id"])


def _pins_latest(
    client: TestClient, headers: dict[str, str], library_id: str, project_id: str
) -> str | None:
    """The library's latest version, once the project pins it."""
    latest = _latest(client, headers, library_id)
    return latest if _pins(client, headers, project_id) == {library_id: latest} else None


def changed_rules(rules: object) -> dict[str, JsonValue]:
    """The edit that changes the library's rules to the shipped seed's."""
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


def _own_copy(rules: object) -> dict[str, JsonValue]:
    """The project's own artifact made from the library's rules, as a start copies a starter."""
    return {
        "kind": "artifact",
        "name": _OWN_COPY,
        "description": "How this fictional project's letters split.",
        "media_type": "application/json",
        "schema": "fictional-rules/1",
        "derived_from": [str(at(rules, "reference"))],
        "content": dict(_RULES),
    }


def _resources(client: TestClient) -> ApplicationResources:
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    return resources


def _installation_id(client: TestClient) -> str:
    assert client.portal is not None
    principal = client.portal.call(_resources(client).accounts.installation.principal)
    return str(principal.user_id)


def _offer_as_before(client: TestClient, project_id: str, library_id: str) -> str:
    """The offer a release before 2 Nov left at its start: the installation's change set that
    pins the library's latest version, keyed by that version."""
    resources = _resources(client)
    project, library = ProjectId.parse(project_id), ProjectId.parse(library_id)

    async def offer() -> str:
        installation = await resources.accounts.installation.principal()
        content = resources.content
        pinning = await content.project_starts.pin_edit(project, library)
        assert pinning is not None
        latest = await content.project_content.latest_version(library)
        view = await content.project_change_sets.propose(
            project_id=project,
            title="Pin the DMW library",
            edits=[pinning.edit],
            actor=installation.user_id,
            client_key=f"{_KEY_PREFIX}{latest.commit}",
            admit_pins=await installation_admission(resources.accounts, project),
        )
        assert isinstance(view, ChangeSetView)
        return str(view.record.change_set_id)

    assert client.portal is not None
    return client.portal.call(offer)


def _installation_merges(
    client: TestClient, headers: dict[str, str], project_id: str, *, merges: bool
) -> None:
    """The project's rule `installation_merges_system_changes` (MA-C1)."""
    path = f"/api/projects/{project_id}/settings"
    read = client.get(path, headers=headers)
    assert read.status_code == 200, read.text
    rules = {**read.json()["rules"], "installation_merges_system_changes": merges}
    changed = client.put(
        path, headers=headers, json={"rules": rules, "reason": "Fictional: who merges."}
    )
    assert changed.status_code == 200, changed.text


def _installations(
    client: TestClient, headers: dict[str, str], project_id: str, installation: str
) -> dict[str, dict[str, JsonValue]]:
    """The installation's change sets in the project, by ID."""
    listed = client.get(f"/api/projects/{project_id}/content/change-sets", headers=headers)
    assert listed.status_code == 200, listed.text
    return {
        str(entry["change_set_id"]): entry
        for entry in listed.json()
        if entry["opened_by"] == installation
    }


def _superseded(
    client: TestClient, headers: dict[str, str], project_id: str, offers: list[str]
) -> bool | None:
    """Whether each of the offers is scrapped; `None` until then."""
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets",
        params={"state": "scrapped"},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    found = {str(entry["change_set_id"]) for entry in listed.json()}
    return True if set(offers) <= found else None


def _assert_superseded(change_set: dict[str, JsonValue], installation: str, latest: str) -> None:
    assert change_set["state"] == "scrapped"
    last = at(change_set, "history", -1)
    assert (at(last, "event"), at(last, "actor")) == ("scrap", installation)
    assert latest in str(at(last, "reason"))


def _only(change_sets: dict[str, dict[str, JsonValue]], state: str) -> dict[str, JsonValue]:
    found = [entry for entry in change_sets.values() if entry["state"] == state]
    assert len(found) == 1, found
    return found[0]


def _scrap(client: TestClient, headers: dict[str, str], change_set_id: str) -> None:
    change_set = f"/api/content/change-sets/{change_set_id}"
    read = client.get(change_set, headers=headers)
    assert read.status_code == 200, read.text
    scrap = {"kind": "scrap", "reviewed_head": read.json()["head"], "comment": "Fictional: no."}
    decided = client.post(f"{change_set}/decisions", headers=headers, json=scrap)
    assert decided.status_code == 200, decided.text
