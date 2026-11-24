"""A contributor imports documents without asking anyone (permission usability audit E4;
Johannes, 24 Nov 2026: "lift the permission blockers for actual users wanting to create
processes"): the first local upload into a corpus, with the import Workflow the project runs
(the DMW library's "Ingest text documents"), creates the corpus's upload source with only
`propose_change`. Binding another Workflow, or connecting a Cloud source, still needs
`manage_curators`; a reader stays refused. Fictional people and texts only."""

from __future__ import annotations

import io
import tarfile
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from tests.api.account_signup import signed_in_invitee
from tests.api.project_groups import project_group_id
from tests.api.threads_setup import SEGMENTATION
from tests.e2e.library_project import pinned_project
from tests.support import at

if TYPE_CHECKING:
    from httpx2 import Response

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

INGEST: Final = "01a17af9-081d-72ed-bd7f-bcf87be71537"
"""The DMW library's "Ingest text documents": an import Workflow the pinned project runs."""
KEEP: Final = "01a17d13-e68d-74dd-9105-661253d469cb"
"""The library's "Keep a memory": a Workflow that imports nothing."""
TAR: Final = {"content-type": "application/x-tar"}


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def _member(world: ApiWorld, email: str, name: str, system: SystemGroup) -> dict[str, str]:
    group = project_group_id(world.client, world.headers, world.project_id, system)
    headers, _ = signed_in_invitee(world.client, world.headers, email, name, (group,))
    return headers


def _corpus(world: ApiWorld, headers: dict[str, str], name: str) -> str:
    created = world.client.post(
        f"/api/projects/{world.project_id}/corpora",
        json={"name": name, "segmentation": SEGMENTATION},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    return str(created.json()["corpus_id"])


def _upload(
    world: ApiWorld, headers: dict[str, str], corpus: str, files: bytes, workflow: str | None
) -> Response:
    params = {} if workflow is None else {"workflow": workflow}
    return world.client.post(
        f"/api/corpora/{corpus}/source-imports",
        params=params,
        headers={**headers, **TAR},
        content=files,
    )


def _sources(world: ApiWorld) -> list[object]:
    listed = world.client.get(f"/api/projects/{world.project_id}/sources", headers=world.headers)
    assert listed.status_code == 200, listed.text
    return list(listed.json())


def test_a_contributor_uploads_first_and_later_with_the_projects_import_workflow(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    ingest = project.library_reference(INGEST)
    contributor = _member(
        library_world, "cy.fictional@example.invalid", "Cy Fictional", SystemGroup.CONTRIBUTORS
    )
    reader = _member(
        library_world, "bo.fictional@example.invalid", "Bo Fictional", SystemGroup.READERS
    )
    corpus = _corpus(library_world, contributor, "Fictional letters")
    letters = _tar({"letters/ortwin-1.txt": b"Ortwin Fabelmann, cleric, asks.\n"})

    refused = _upload(library_world, reader, corpus, letters, ingest)
    assert (refused.status_code, refused.json()["details"]["refusal"]) == (
        403,
        "missing_permission",
    )
    assert _sources(library_world) == []

    # Two first uploads at once: the corpus gets one upload source, which both commit to.
    with ThreadPoolExecutor(max_workers=2) as pool:
        both = list(
            pool.map(
                lambda files: _upload(library_world, contributor, corpus, files, ingest),
                (letters, _tar({"letters/ortwin-2.txt": b"Ortwin Fabelmann, again.\n"})),
            )
        )
    assert [response.status_code for response in both] == [200, 200], [r.text for r in both]
    assert sorted(response.json()["created_source"] for response in both) == [False, True]
    assert len(_sources(library_world)) == 1
    pinned = library_world.client.get(f"/api/corpora/{corpus}/source-imports", headers=contributor)
    assert pinned.json()["workflow"] == ingest

    later = _upload(
        library_world,
        contributor,
        corpus,
        _tar({"letters/ortwin-3.txt": b"Ortwin Fabelmann, a third time.\n"}),
        None,
    )
    assert later.status_code == 200, later.text
    assert (later.json()["created_source"], later.json()["commit"] is not None) == (False, True)
    assert len(_sources(library_world)) == 1


def test_binding_another_workflow_or_a_cloud_source_still_needs_manage_curators(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    contributor = _member(
        library_world, "cy.fictional@example.invalid", "Cy Fictional", SystemGroup.CONTRIBUTORS
    )
    corpus = _corpus(library_world, contributor, "Fictional letters")
    letters = _tar({"letters/ortwin-1.txt": b"Ortwin Fabelmann, cleric, asks.\n"})

    custom = _upload(library_world, contributor, corpus, letters, project.library_reference(KEEP))
    assert custom.status_code == 403, custom.text
    assert at(custom.json(), "details", "action") == "manage_curators"
    cloud = library_world.client.post(
        f"/api/projects/{library_world.project_id}/source-imports",
        headers=contributor,
        json={
            "remote": "https://example.invalid/fictional/letters.git",
            "corpus_id": corpus,
            "workflow": project.library_reference(INGEST),
        },
    )
    assert (cloud.status_code, at(cloud.json(), "details", "action")) == (403, "manage_curators")
    assert _sources(library_world) == []
