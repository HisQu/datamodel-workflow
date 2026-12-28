"""The state live's project "DMW process ontology" had on 10 Dec 2026, stored in the repository as
one file: what three releases of the past made of a fictional installation. The update test
(test_dmw_process_ontology_update.py) starts from a copy instead of running them again, for
minutes, in every gate.

A review can't read the file, and needn't: it is data, not code, and reading it runs nothing
(StoredState.unpack). What stands in for reading it is its recipe
(process_ontology_upgrade_support.stage_live_state), its record, and the rebuild, which makes it
anew and compares what the release of 10 Dec answers on both.

The record beside it names what it was built from. Where that differs from now, `stored_stage`
and test_process_ontology_stage.py fail and name the rebuild. Fictional people only."""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import readable_json_bytes
from tests.api.previous_release import upgraded_store
from tests.api.process_ontology_upgrade_support import (
    BINDINGS_ID,
    EARLIER_RELEASE,
    RELEASE_OF_10_DEC,
    STEP_178A31F7B,
    stage_live_state,
)
from tests.api.shipped_library import _items
from tests.api.test_dmw_library import _content_versions, _latest, _log_in_headers
from tests.stored_state import StoredState
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Mapping

    import httpx2
    from pydantic import JsonValue

REPOSITORY: Final = Path(__file__).resolve().parents[3]
STATES: Final = Path(__file__).parent / "stored_states"
ARCHIVE: Final = "process-ontology-2026-12-10.tar.xz"
RECORD: Final = "process-ontology-2026-12-10.json"
REBUILD: Final = "just gate --tests tests/api/test_process_ontology_stage_rebuild.py"
RECIPE: Final = (
    "server/tests/api/process_ontology_upgrade_support.py",
    "server/tests/api/old_release.py",
    "server/tests/content/mongo_support.py",
)
"""What decides the stage beside the releases: its steps, how an old release is started and first
set up, and the settings it starts with."""
EMPTIED: Final = ("accounts_sessions", "threads_claim_tokens")
"""Who was signed in while it was built, and a counter of turns. The update test signs in anew."""
LEFT_OUT: Final = ("local.toml", "knowledge-store/LOG*")
"""The throwaway settings, and the knowledge store's text logs, which name the host's folders."""


@dataclass(frozen=True, slots=True)
class Stage:
    state: StoredState
    library: str
    project: str


def stored_stage(directory: Path, states: Path = STATES) -> Stage:
    """The stored stage, unpacked into `directory`; fails, naming the rebuild, unless its record
    is there and names this file and what a rebuild would use now."""
    record = checked_record(states, built_from())
    directory.mkdir()
    state = StoredState.unpack(states / ARCHIVE, directory)
    return Stage(state, str(record["library"]), str(record["project"]))


def checked_record(states: Path, now: Mapping[str, str]) -> dict[str, JsonValue]:
    """The record in `states`, once it agrees with the file beside it and with `now`."""
    missing = [name for name in (RECORD, ARCHIVE) if not (states / name).is_file()]
    assert not missing, _rebuild(f"{', '.join(missing)} is not in {states}")
    record: dict[str, JsonValue] = json.loads((states / RECORD).read_bytes())
    recorded = record["built_from"]
    assert isinstance(recorded, dict)
    found = {**now, ARCHIVE: _sha256(states / ARCHIVE)}
    held = {**recorded, ARCHIVE: record["archive_sha256"]}
    differing = [
        f"{name}: recorded {held.get(name)}, now {found.get(name)}"
        for name in sorted(held.keys() | found.keys())
        if held.get(name) != found.get(name)
    ]
    assert not differing, _rebuild("\n  ".join(differing))
    return record


def built_from() -> dict[str, str]:
    """What a build of the stage would use now, by name."""
    versions = tomllib.loads((REPOSITORY / "versions.toml").read_text(encoding="utf-8"))
    (mongo,) = (image["digest"] for image in versions["image"] if image["name"] == "mongo")
    return {
        "commit that loads the project": EARLIER_RELEASE,
        "commit that upgrades it": RELEASE_OF_10_DEC,
        "commit whose seed updates it": STEP_178A31F7B,
        "MongoDB image": mongo,
        "Python": versions["python"],
        **{name: _sha256(REPOSITORY / name) for name in ("server/uv.lock", *RECIPE)},
    }


def write_record(states: Path, stage: Stage, archive: Path) -> None:
    """The record of `archive`, which holds `stage`, as built from what a build uses now."""
    record: dict[str, JsonValue] = {
        "about": "What the file of this name was built from, checked by "
        "server/tests/api/process_ontology_stage.py. The file is data from that module's recipe.",
        "built_from": dict(built_from()),
        "archive_sha256": _sha256(archive),
        "library": stage.library,
        "project": stage.project,
    }
    (states / RECORD).write_bytes(readable_json_bytes(record))


def built_stage(directory: Path) -> Stage:
    """The stage, made anew by the releases themselves; its state in `directory`/store."""
    with upgraded_store(directory, RELEASE_OF_10_DEC) as store:
        library, project = stage_live_state(directory, store)
        return Stage(StoredState.read(store.settings, store.folder), library, project)


def content(stage: Stage, directory: Path) -> dict[str, JsonValue]:
    """What the release of 10 Dec answers of the stage's library and project, on a copy: their
    items with their content's hashes, their versions, their change sets, the project's pin.
    Without what each build makes new: the ids of projects and change sets, commits, times."""
    directory.mkdir()
    with (
        upgraded_store(directory, RELEASE_OF_10_DEC, installed=stage.state) as store,
        store.previous() as client,
    ):
        headers = _log_in_headers(client)
        pinned = _latest(client, headers, stage.library)
        found: dict[str, JsonValue] = {}
        for name, project in (("library", stage.library), ("project", stage.project)):
            items: dict[str, JsonValue] = dict(_items(client, headers, project))
            if name == "project":  # the one item that names what the build made
                file = client.get(f"/api/content/items/{items[BINDINGS_ID]}/file", headers=headers)
                assert file.status_code == 200, file.text
                items[BINDINGS_ID] = json.loads(
                    file.text.replace(pinned, "its latest").replace(stage.library, "the library")
                )
            found[name] = {
                "items": items,
                "versions": list(_content_versions(client, headers, project)),
                "change sets": _change_sets_by_title(client, headers, project),
            }
        return found


def _change_sets_by_title(
    client: httpx2.Client, headers: dict[str, str], project: str
) -> list[JsonValue]:
    listed: list[str] = []
    for state in ("open", "merged", "scrapped"):
        answer = client.get(
            f"/api/projects/{project}/content/change-sets",
            params={"state": state},
            headers=headers,
        )
        assert answer.status_code == 200, answer.text
        listed += [
            f"{state}: {at(entry, 'title')}" for entry in each({"all": answer.json()}, "all")
        ]
    return [*sorted(listed)]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rebuild(reason: str) -> str:
    return (
        f"The update test's stored stage is not what a build would make it from now:\n  {reason}\n"
        f"Rebuild it with `{REBUILD}` (a fleet job of about 20 minutes) and copy what its results "
        "hold in check-out/ over server/tests/api/stored_states/."
    )
