"""Staging helpers for `test_dmw_process_ontology_update.py`: build the exact live state of
"DMW process ontology" on a disposable MongoDB store (loaded on 1f40f1428, upgraded to
503443dc5 and updated by 178a31f7b with draft pins recorded). Fictional people only.

`stage_live_state` is the recipe of the stored stage (tests/api/process_ontology_stage.py), whose
record holds this file's hash: a change here asks for that stage's rebuild."""

from __future__ import annotations

import io
import json
import logging
import os
import re
import subprocess
import sys
import tarfile
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.api.old_release import (
    REPOSITORY_VARIABLE,
    _administrator_with_project,
    git_in,
    load_seed,
    running,
)
from tests.api.previous_release import UpgradedStore, _installed
from tests.api.test_dmw_library import _latest, _log_in_headers, _wait_for
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.support import unused_local_port

if TYPE_CHECKING:
    import httpx2
    from fastapi.testclient import TestClient

    HttpClient = httpx2.Client | TestClient

EARLIER_RELEASE: Final = "1f40f14289f7baf32e60211dc9578a8034f72550"
RELEASE_OF_10_DEC: Final = "503443dc57cff13320896e3625b75d0bb0d469ae"
"""The release live ran on 10 Dec 2026, whose project the update test reproduces. A fixed past
state, not the previous release: it never moves with a deploy."""
STEP_178A31F7B: Final = "178a31f7b8ff5eda717fef12992f8ab1185677f5"
PROCESS_ONTOLOGY_PROJECT: Final = "DMW process ontology"
BINDINGS_ID: Final = "01a18133-0fa7-74d5-8adb-33191a40d0a9"
LIBRARY_LOGGER: Final = "dmw.api.dmw_library"
RECONCILED_WITHIN_SECONDS: Final = 300.0
CHANGE_SET_ID_RE: Final = re.compile(
    r"The seed's change set ([0-9a-f-]{36}) needs a curator's look"
)
_THIS_CHECKOUT: Final = Path(__file__).resolve().parents[3]
_SUBPROCESS_TIMEOUT_SECONDS: Final = 300.0


def extract_server(directory: Path, commit: str) -> Path:
    repository = os.environ.get(REPOSITORY_VARIABLE) or _THIS_CHECKOUT
    archive = git_in(repository, "archive", "--format=tar", commit, "server")
    assert archive.returncode == 0, archive.stderr.decode(errors="replace")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(directory, filter="data")
    return directory / "server"


def _earlier_configuration(store: UpgradedStore, server: Path, port: int, target: Path) -> Path:
    original = (store.folder / "local.toml").read_text(encoding="utf-8")
    old_library = f'"{(store.server / "seed" / "library").as_posix()}"'
    new_library = f'"{(server / "seed" / "library").as_posix()}"'
    updated = original.replace(f"port = {store.port}", f"port = {port}").replace(
        old_library, new_library
    )
    assert updated != original
    assert new_library in updated
    target.write_text(updated, encoding="utf-8")
    return target


def _run_subprocess_step(server: Path, port: int, project_id: str) -> tuple[int, str, str]:
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("DMW_") or name.upper().startswith("DMW_TEST_")
    }
    environment["PYTHONPATH"] = str(server / "src")
    completed = subprocess.run(  # noqa: S603 - archived loader from 178a31f7b
        [
            sys.executable,
            "-c",
            "import sys; from dmw.seeding.command import main; sys.exit(main())",
            *("--project-id", project_id, "--email", ADMINISTRATOR_EMAIL),
            *("--server", f"http://127.0.0.1:{port}"),
            *("--seed-directory", "seed/dmw-process-ontology"),
            "--replace-seeded",
            "--password-stdin",
        ],
        cwd=server,
        env=environment,
        input=f"{PASSWORD}\n",
        capture_output=True,
        text=True,
        timeout=_SUBPROCESS_TIMEOUT_SECONDS,
        check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def project_named(client: HttpClient, headers: dict[str, str], name: str) -> str:
    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200, listed.text
    (project_id,) = [str(p["id"]) for p in listed.json() if p["name"] == name]
    return project_id


def bindings_pins(
    client: HttpClient, headers: dict[str, str], project_id: str
) -> dict[str, str] | None:
    found = client.get(
        f"/api/projects/{project_id}/content/items/by-id/{BINDINGS_ID}", headers=headers
    )
    if found.status_code != 200:
        return None
    reference = str(found.json()["reference"])
    file_response = client.get(f"/api/content/items/{reference}/file", headers=headers)
    assert file_response.status_code == 200, file_response.text
    libraries = json.loads(file_response.content)["content"]["libraries"]
    return {str(k): str(v) for k, v in libraries.items()}


def items_by_id(client: HttpClient, headers: dict[str, str], project_id: str) -> dict[str, str]:
    content = client.get(f"/api/projects/{project_id}/content", headers=headers)
    assert content.status_code == 200, content.text
    commit = str(content.json()["latest_version"]).split("@")[1]
    listing = client.get(
        f"/api/projects/{project_id}/content/items",
        params={"version": commit, "limit": "100"},
        headers=headers,
    )
    assert listing.status_code == 200, listing.text
    return {str(item["item_id"]): str(item["reference"]) for item in listing.json()["items"]}


def pin_moved(
    client: HttpClient,
    headers: dict[str, str],
    project_id: str,
    expected: dict[str, str],
    caplog: pytest.LogCaptureFixture | None,
) -> bool | None:
    if bindings_pins(client, headers, project_id) == expected:
        return True
    if caplog is not None:
        for record in list(caplog.records):
            if record.name == LIBRARY_LOGGER and record.levelno >= logging.ERROR:
                pytest.fail(f"DMW library upgrade failed: {record.getMessage()}")
    return None


def merge_with_acknowledgement(
    client: HttpClient, headers: dict[str, str], cs_id: str, review_body: dict[str, object]
) -> None:
    review = review_body["review"]
    conflict_check = review_body["conflict_check"]
    assert isinstance(review, dict)
    assert isinstance(conflict_check, dict)
    checks = review["checks"]
    assert isinstance(checks, dict)
    merged = client.post(
        f"/api/content/change-sets/{cs_id}/merge",
        headers=headers,
        json={
            "reviewed_head": review["head"],
            "reason": "Curator reviewed and accepted release ontology update.",
            "acknowledgement": {
                "check_run_id": checks["check_run_id"],
                "conflict_check_id": conflict_check["conflict_check_id"],
                "note": "Expected term_used conflicts from release ontology changes.",
            },
        },
    )
    assert merged.status_code == 200, merged.text
    assert merged.json()["review"]["change_set"]["state"] == "merged"


def stage_live_state(tmp_path: Path, store: UpgradedStore) -> tuple[str, str]:
    """Reproduce live's exact state: loaded on 1f40f1428, upgraded to 503443dc5, updated by
    178a31f7b (curator merge + 2 draft pins recorded)."""
    earlier_server = extract_server(tmp_path / "earlier", EARLIER_RELEASE)
    earlier_port = unused_local_port()
    earlier_toml = _earlier_configuration(
        store, earlier_server, earlier_port, tmp_path / "earlier.toml"
    )
    with running(earlier_server, earlier_toml, earlier_port, tmp_path / "earlier.log") as earlier:
        administrator, _ = _administrator_with_project(earlier)
        library = _installed(earlier, administrator)
        load_seed(
            earlier_server,
            earlier_port,
            "dmw-process-ontology",
            project=PROCESS_ONTOLOGY_PROJECT,
            email=ADMINISTRATOR_EMAIL,
            password=PASSWORD,
        )
        project_id = project_named(earlier, administrator, PROCESS_ONTOLOGY_PROJECT)
        assert len(items_by_id(earlier, administrator, project_id)) == 21

    step_server = extract_server(tmp_path / "step-178a31f7b", STEP_178A31F7B)
    with store.previous() as live:
        headers = _log_in_headers(live)
        assert _installed(live, headers) == library
        live_shipped = _latest(live, headers, library)
        _wait_for(
            partial(pin_moved, live, headers, project_id, {library: live_shipped}, None),
            within=RECONCILED_WITHIN_SECONDS,
            failure=f"503443dc5 did not pin {live_shipped}.",
        )
        code1, out1, err1 = _run_subprocess_step(step_server, store.port, project_id)
        assert code1 == 1, f"expected 178a31f7b conflict stop:\nout={out1}\nerr={err1}"
        match = CHANGE_SET_ID_RE.search(err1)
        assert match is not None, err1
        assert "23 conflicts" in err1, err1
        cs_id = match.group(1)
        review = live.get(f"/api/content/change-sets/{cs_id}/review", headers=headers)
        assert review.status_code == 200, review.text
        merge_with_acknowledgement(live, headers, cs_id, review.json())
        code2, out2, err2 = _run_subprocess_step(step_server, store.port, project_id)
        assert code2 == 0, f"expected 178a31f7b pin_drafts completion:\nout={out2}\nerr={err2}"
        assert "Draft pins: 2 drafts recorded\n" in out2
        assert len(items_by_id(live, headers, project_id)) == 32
    return library, project_id
