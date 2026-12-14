"""A contributor imports documents without asking (permission usability audit E4; Johannes,
24 Nov 2026: "lift the permission blockers for actual users wanting to create processes"): the
first local upload into a corpus, with an import Workflow DMW ships (the installed DMW
library's "Ingest text documents" or "Update the corpus from document records"), creates the
corpus's upload source with only `propose_change`, whether or not the project's bindings name
that Workflow (the orchestrator, 14 Dec, "Frictionless by default"). Binding any other
Workflow, even one reading a source version from another library the project runs, or
connecting a Cloud source, still needs `manage_curators`; a reader stays refused. The
contributor's answer "merge" merges their import in the Run where the project's rules count
it as their own work; under a stricter rule the Run says it waits for a curator and its goal
stays unmet. Fictional people and texts only."""

from __future__ import annotations

import io
import tarfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from tests.api.account_signup import signed_in_invitee
from tests.api.project_groups import project_group_id
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP
from tests.api.test_dmw_library import _log_in_headers, _wait_for
from tests.api.threads_setup import SEGMENTATION
from tests.e2e.library_project import pinned_project
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from httpx2 import Response

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.shipped_library import ShippedLibraryWorld
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

INGEST: Final = "01a17af9-081d-72ed-bd7f-bcf87be71537"
"""The library's "Ingest text documents": an import Workflow, reading the bound source."""
RECORDS: Final = "01a158ba-bbf0-767c-a4e1-ec33b3e319bf"
"""The library's "Update the corpus from document records", which a new project's bindings do
not name: the library's bindings give it only "Ingest text documents"."""
TAR: Final = {"content-type": "application/x-tar"}


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


LETTER: Final = _tar({"letters/ortwin-1.txt": b"Ortwin Fabelmann, cleric, asks.\n"})


def _member(
    client: TestClient, admin: dict[str, str], project: str, person: str, system: SystemGroup
) -> dict[str, str]:
    group = project_group_id(client, admin, project, system)
    email = f"{person.lower()}.{project[-8:]}@example.invalid"
    headers, _ = signed_in_invitee(client, admin, email, f"{person} Fictional", (group,))
    return headers


def _corpus(client: TestClient, headers: dict[str, str], project: str) -> str:
    created = client.post(
        f"/api/projects/{project}/corpora",
        json={"name": "Fictional letters", "segmentation": SEGMENTATION},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    return str(created.json()["corpus_id"])


def _upload(
    client: TestClient, headers: dict[str, str], corpus: str, files: bytes, workflow: str | None
) -> Response:
    params = {} if workflow is None else {"workflow": workflow}
    path = f"/api/corpora/{corpus}/source-imports"
    return client.post(path, params=params, headers={**headers, **TAR}, content=files)


def _sources(client: TestClient, headers: dict[str, str], project: str) -> list[object]:
    listed = client.get(f"/api/projects/{project}/sources", headers=headers)
    assert listed.status_code == 200, listed.text
    return list(listed.json())


def _projection(client: TestClient, headers: dict[str, str], thread: str) -> object:
    read = client.get(f"/api/threads/{thread}", headers=headers)
    assert read.status_code == 200, read.text
    return at(read.json(), "facts", "projection")


def _merge_answered(client: TestClient, headers: dict[str, str], thread: str) -> object:
    """The person answers the Run's findings step "merge"; the Run's Workflow line once its
    merge step has run."""
    step = _wait_for(
        lambda: at(_projection(client, headers, thread), "open_human_step"),
        within=30,
        failure="The Run did not ask for the findings in time.",
    )
    assert at(step, "step_key") == "check_import", step
    answered = client.post(
        f"/api/threads/{thread}/human-inputs",
        headers=headers,
        json={
            "answers_entry": at(step, "request_entry"),
            "choice": "merge",
            "comment": "As uploaded.",
            "client_request_id": f"merge-{thread}",
        },
    )
    assert answered.status_code == 201, answered.text
    return _wait_for(
        lambda: (
            line
            if at(line := at(_projection(client, headers, thread), "workflow"), "completed")
            else None
        ),
        within=30,
        failure="The Run did not complete in time.",
    )


def _corpus_rule_never(client: TestClient, admin: dict[str, str], project: str) -> None:
    """A stricter project: a contributor's own work counts for no corpus or process merge."""
    path = f"/api/projects/{project}/settings"
    rules = client.get(path, headers=admin).json()["rules"]
    never = {"contributor": "never", "project_administrator": "never"}
    merge_rules = {**rules["merge_rules"], "corpus": never, "process": never}
    changed = client.put(
        path,
        headers=admin,
        json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional."},
    )
    assert changed.status_code == 200, changed.text


def _shipped_import(
    client: TestClient, headers: dict[str, str], project: str, item: str = INGEST
) -> str | None:
    """The reference of the DMW library's import Workflow `item` the project offers."""
    listed = client.get(f"/api/projects/{project}/content/workflows", headers=headers)
    if listed.status_code != 200:
        return None
    return next(
        (
            str(workflow["reference"])
            for workflow in listed.json()["workflows"]
            if str(workflow["reference"]).startswith(f"{item}@") and workflow["from_basis"]
        ),
        None,
    )


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_a_contributor_uploads_first_and_later_with_the_import_workflow_dmw_ships(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    client = shipped_library_world.client
    admin = _log_in_headers(client)
    created = client.post("/api/projects", json={"name": "Fictional uploads"}, headers=admin)
    assert created.status_code == 201, created.text
    project = str(created.json()["id"])
    ingest = _wait_for(partial(_shipped_import, client, admin, project))
    contributor = _member(client, admin, project, "Cy", SystemGroup.CONTRIBUTORS)
    reader = _member(client, admin, project, "Bo", SystemGroup.READERS)
    corpus = _corpus(client, contributor, project)

    refused = _upload(client, reader, corpus, LETTER, ingest)
    assert (refused.status_code, at(refused.json(), "details", "action")) == (
        403,
        "propose_change",
    )
    assert _sources(client, admin, project) == []

    # Two first uploads at once: the corpus gets one upload source, which both commit to.
    second = _tar({"letters/ortwin-2.txt": b"Ortwin Fabelmann, again.\n"})
    with ThreadPoolExecutor(max_workers=2) as pool:
        both = list(
            pool.map(
                lambda files: _upload(client, contributor, corpus, files, ingest), (LETTER, second)
            )
        )
    assert [response.status_code for response in both] == [200, 200], [r.text for r in both]
    assert sorted(response.json()["created_source"] for response in both) == [False, True]
    assert len(_sources(client, admin, project)) == 1
    pinned = client.get(f"/api/corpora/{corpus}/source-imports", headers=contributor)
    assert pinned.json()["workflow"] == ingest

    later = _upload(
        client, contributor, corpus, _tar({"letters/ortwin-3.txt": b"A third time.\n"}), None
    )
    assert later.status_code == 200, later.text
    assert (later.json()["created_source"], later.json()["commit"] is not None) == (False, True)
    assert len(_sources(client, admin, project)) == 1

    # A records upload into another corpus, with the shipped Workflow the bindings don't name.
    records = _shipped_import(client, admin, project, RECORDS)
    assert records is not None
    register = _corpus(client, contributor, project)
    lines = b'{"key": "1/1", "text": "Hiltrud Erdacht, nun.", "metadata": {}}\n'
    first_records = _upload(client, contributor, register, _tar({"register.jsonl": lines}), records)
    assert first_records.status_code == 200, first_records.text
    assert first_records.json()["created_source"] is True
    merged = _merge_answered(client, contributor, str(first_records.json()["thread_id"]))
    assert at(merged, "outcome", "state") == "satisfied", merged

    # A stricter project: their answer leaves the import for a curator, and the goal unmet.
    _corpus_rule_never(client, admin, project)
    letters = _corpus(client, admin, project)
    second_records = _upload(client, contributor, letters, _tar({"register.jsonl": lines}), records)
    assert second_records.status_code == 200, second_records.text
    waiting = _merge_answered(client, contributor, str(second_records.json()["thread_id"]))
    assert at(waiting, "outcome", "state") != "satisfied", waiting


def test_another_import_workflow_or_a_cloud_source_still_needs_manage_curators(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    # The project runs "Ingest text documents" from a library of its own choosing, which reads
    # a source version but is not the DMW library the server installs: a custom binding.
    project = pinned_project(library_world, seeded_library.library_project_id)
    client, admin, project_id = (
        library_world.client,
        library_world.headers,
        library_world.project_id,
    )
    contributor = _member(client, admin, project_id, "Cy", SystemGroup.CONTRIBUTORS)
    corpus = _corpus(client, contributor, project_id)

    custom = _upload(client, contributor, corpus, LETTER, project.library_reference(INGEST))
    assert (custom.status_code, at(custom.json(), "details", "action")) == (
        403,
        "manage_curators",
    )
    cloud = client.post(
        f"/api/projects/{project_id}/source-imports",
        headers=contributor,
        json={
            "remote": "https://example.invalid/fictional/letters.git",
            "corpus_id": corpus,
            "workflow": project.library_reference(INGEST),
        },
    )
    assert (cloud.status_code, at(cloud.json(), "details", "action")) == (403, "manage_curators")
    assert _sources(client, admin, project_id) == []
