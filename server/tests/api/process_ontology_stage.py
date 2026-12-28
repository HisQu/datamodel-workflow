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
import shutil
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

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
from tests.api.test_dmw_library import _latest, _log_in_headers
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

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
_MOST_LISTED: Final = 500


@dataclass(frozen=True, slots=True)
class Stage:
    state: StoredState
    library: str
    project: str


@dataclass(frozen=True, slots=True)
class Record:
    """What stands beside the file: what it was built from, by name, its hash, and the ids its
    build gave the library's project and the project it is about."""

    about: str
    built_from: dict[str, str]
    archive_sha256: str
    library: str
    project: str


_RECORD: Final = TypeAdapter(Record)


def stored_stage(directory: Path, states: Path = STATES) -> Stage:
    """The stored stage, unpacked into `directory`; fails, naming the rebuild, unless its record
    is there and names this file and what a rebuild would use now."""
    record = checked_record(states, built_from())
    return _unpacked(record, states, directory)


def checked_record(states: Path, now: Mapping[str, str]) -> Record:
    """The record in `states`, once it agrees with the file beside it and with `now`."""
    try:
        record = _read_record(states)
    except ValueError as unreadable:
        raise AssertionError(_rebuild(str(unreadable))) from unreadable
    found = {**now, ARCHIVE: _sha256(states / ARCHIVE)}
    held = {**record.built_from, ARCHIVE: record.archive_sha256}
    differing = [
        f"{name}: recorded {held.get(name)}, now {found.get(name)}"
        for name in sorted(held.keys() | found.keys())
        if held.get(name) != found.get(name)
    ]
    assert not differing, _rebuild("\n  ".join(differing))
    return record


def _read_record(states: Path) -> Record:
    """The record in `states`, whatever it says; ValueError, with the reason, when it or its file
    is missing or it doesn't hold each field."""
    missing = [name for name in (RECORD, ARCHIVE) if not (states / name).is_file()]
    if missing:
        message = f"{', '.join(missing)} is not in {states}"
        raise ValueError(message)
    try:
        return _RECORD.validate_json((states / RECORD).read_bytes())
    except ValidationError as invalid:
        wrong = "; ".join(
            f"{'.'.join(map(str, error['loc'])) or 'the file'}: {error['msg']}"
            for error in invalid.errors()
        )
        message = f"{RECORD} is not a record: {wrong}"
        raise ValueError(message) from invalid


def _unpacked(record: Record, states: Path, directory: Path) -> Stage:
    return Stage(StoredState.unpack(states / ARCHIVE, directory), record.library, record.project)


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
        "who signs in": hashlib.sha256(f"{ADMINISTRATOR_EMAIL}\n{PASSWORD}".encode()).hexdigest(),
        "collections emptied": ", ".join(EMPTIED),
        "files left out": ", ".join(LEFT_OUT),
        **{name: _sha256(REPOSITORY / name) for name in ("server/uv.lock", *RECIPE)},
    }


def write_record(states: Path, stage: Stage, archive: Path) -> None:
    """The record of `archive`, which holds `stage`, as built from what a build uses now."""
    record = Record(
        about="What the file of this name was built from, checked by "
        "server/tests/api/process_ontology_stage.py. The file is data from that module's recipe.",
        built_from=built_from(),
        archive_sha256=_sha256(archive),
        library=stage.library,
        project=stage.project,
    )
    (states / RECORD).write_bytes(readable_json_bytes(asdict(record)))


def settle(
    built: Stage,
    archive: Path,
    results: Path,
    answers: Callable[[Stage], JsonValue],
    states: Path = STATES,
) -> None:
    """Ends a rebuild that made `built`, packed as `archive`: leaves in `results` what to copy over
    `states`. That is the record alone where `answers` says the same of both stages; else the new
    file and its record, and it fails, saying why. They lie there before anything stored is read,
    so a stored stage that can't be read loses no build."""
    shutil.copyfile(archive, results / ARCHIVE)
    write_record(results, built, results / ARCHIVE)
    with tempfile.TemporaryDirectory(prefix="dmw-stage-") as folder:
        stored = _unpacked(_read_record(states), states, Path(folder) / "stored")
        held, made = answers(stored), answers(built)
    assert held == made, (
        "The releases made another stage than the stored one; look at the differences before you "
        f"commit the new file:\n{_differences(held, made)}"
    )
    (results / ARCHIVE).unlink()
    write_record(results, stored, states / ARCHIVE)


def _differences(held: object, made: object, where: str = "") -> str:
    """Where two answers differ, one a line, for a person to read; `settle` decides."""
    if held == made:
        return ""
    if isinstance(held, dict) and isinstance(made, dict):
        parts = (
            _differences(held.get(key, "nothing"), made.get(key, "nothing"), f"{where}/{key}")
            for key in sorted(held.keys() | made.keys())
        )
        return "\n".join(part for part in parts if part)
    if isinstance(held, list) and isinstance(made, list):
        only = [f"only stored: {entry}" for entry in held if entry not in made]
        only += [f"only made: {entry}" for entry in made if entry not in held]
        return "\n".join(f"  {where}: {entry}" for entry in only or ["another order or count"])
    return f"  {where or 'all of it'}: stored {str(held)[:300]}, made {str(made)[:300]}"


def built_stage(directory: Path) -> Stage:
    """The stage, made anew by the releases themselves; its state in `directory`/store."""
    with upgraded_store(directory, RELEASE_OF_10_DEC) as store:
        library, project = stage_live_state(directory, store)
        return Stage(StoredState.read(store.settings, store.folder), library, project)


def content(stage: Stage, directory: Path) -> dict[str, JsonValue]:
    """What the release of 10 Dec answers of the stage's library and project, on a copy: their
    items with their content's hashes, the project's pin, their versions and their change sets, both
    in their order. Without what each build makes new: the ids of projects and change sets, commits,
    times. Nor does it read the checks and reviews stored with a change set."""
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
                "versions": [
                    label["version"]
                    for label in listed(
                        client, headers, f"/api/projects/{project}/version-labels/history"
                    )
                ],
                "change sets": [
                    f"{state}: {change_set['title']}"
                    for state in ("open", "merged", "scrapped")
                    for change_set in listed(
                        client, headers, f"/api/projects/{project}/content/change-sets", state=state
                    )
                ],
            }
        return found


def listed(
    client: httpx2.Client, headers: dict[str, str], path: str, **asked: str
) -> list[dict[str, JsonValue]]:
    """All the release of 10 Dec lists at `path`; fails where it may hold back more. Its lists give
    50 entries unless asked for more, never more than `_MOST_LISTED`, and don't say how many."""
    answer = client.get(path, params={**asked, "limit": str(_MOST_LISTED)}, headers=headers)
    assert answer.status_code == 200, answer.text
    entries: list[dict[str, JsonValue]] = answer.json()
    assert len(entries) < _MOST_LISTED, f"{path} may list more than its {len(entries)} entries"
    return entries


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rebuild(reason: str) -> str:
    return (
        f"The update test's stored stage is not what a build would make it from now:\n  {reason}\n"
        f"Rebuild it with `{REBUILD}` (a fleet job of about 20 minutes) and copy what its results "
        "hold in check-out/ over server/tests/api/stored_states/."
    )
