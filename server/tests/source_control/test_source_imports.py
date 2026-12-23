"""F4 (content.md D-18): imports into a corpus through a hosted source, all or none, and the
workspace that comes with the project."""

from __future__ import annotations

import asyncio
import io
import tarfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.public.git_host import (
    CloudImport,
    ConnectionState,
    SourceImports,
    SourceUpload,
    UpdatePolicy,
    UpdateRequestState,
    UploadedFile,
    read_upload_archive,
)
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from tests.source_control.git_harness import TEST_UPLOAD_LIMITS, GitHostHarness
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.public.git_host import ConnectionView
pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40
ACTOR = UserId.generate()


def _tar(
    files: dict[str, bytes], *, link: str | None = None, sparse_size: int | None = None
) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            if sparse_size is not None:
                # A sparse member declares more bytes than the archive carries.
                member.pax_headers = {
                    "GNU.sparse.map": f"0,{len(content)}",
                    "GNU.sparse.size": str(sparse_size),
                }
            archive.addfile(member, io.BytesIO(content))
        if link is not None:
            member = tarfile.TarInfo(link)
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
            archive.addfile(member)
    return buffer.getvalue()


class _Imports:
    def __init__(self, tmp_path: Path, volume: DataVolume = ROOMY_DATA_VOLUME) -> None:
        self.harness = GitHostHarness(tmp_path)
        self.connections = self.harness.connections()
        self.imports = SourceImports(
            self.harness.host, self.connections, upload_limits=TEST_UPLOAD_LIMITS, volume=volume
        )

    async def update_now(self, source: CollectionId, connection: str) -> ConnectionView:
        """A person's "Update now" to its end: asked, then fetched and answered by the
        source's job."""
        await self.connections.request_update(source, connection)
        await self.harness.jobs.run_due()
        return next(
            view
            for view in await self.connections.views(source)
            if view.connection.connection_id == connection
        )

    def cloud(self, remote: str, corpus: CollectionId) -> CloudImport:
        return CloudImport(
            remote=remote,
            corpus_id=corpus,
            policy=UpdatePolicy.AUTOMATIC,
            branch="main",
            interval_seconds=None,
            workflow=WORKFLOW,
        )

    async def upload(
        self, corpus: CollectionId, files: tuple[UploadedFile, ...], *, allow: bool = True
    ) -> SourceUpload:
        async def authorize(_source: object) -> None:
            if not allow:
                raise DmwError(ErrorCode.PERMISSION_DENIED, "Fictional curators only.")

        return await self.imports.upload(
            corpus_id=corpus,
            files=files,
            workflow=WORKFLOW,
            actor=ACTOR,
            authorize=authorize,
        )

    def repositories(self) -> list[str]:
        root = self.harness.host.root_directory
        return sorted(path.name for path in root.glob("*.git")) if root.exists() else []


async def test_a_cloud_import_creates_the_source_its_mirror_and_its_connection(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18, "Cloud: one operation, all or none".
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    head = upstream.commit("main", {"letters/one.txt": b"A\n"})

    imported = await setup.imports.from_cloud(
        project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
    )
    await setup.harness.host.fetch_mirror(imported.source.collection_id)
    await setup.connections.process_events(imported.source.collection_id)

    mirror = await setup.harness.host.mirror_of(imported.source.collection_id)
    assert mirror is not None
    assert mirror.remote == upstream.remote
    assert imported.connection.host == ACTOR
    pending = await setup.connections.pending(imported.source.collection_id)
    assert [(c.corpus_id, r.new_commit, r.state) for c, r in pending] == [
        (corpus, head, UpdateRequestState.PENDING)
    ]


@pytest.mark.parametrize("case", ["other_project", "unreachable_scheme", "bad_workflow"])
async def test_a_refused_cloud_import_leaves_nothing_behind(tmp_path: Path, case: str) -> None:
    # Spec: content.md D-18, "A failure before it removes the repository, so nothing is left".
    setup = _Imports(tmp_path)
    project = ProjectId.generate() if case == "other_project" else PROJECT
    corpus = await setup.harness.adopt(project, CollectionKind.CORPUS)
    before = setup.repositories()
    request = setup.cloud(
        "ftp://example.invalid/data.git" if case == "unreachable_scheme" else "file:///x.git",
        corpus,
    )
    if case == "bad_workflow":
        request = replace(request, workflow="not a version")

    with pytest.raises(DmwError) as raised:
        await setup.imports.from_cloud(project_id=PROJECT, request=request, actor=ACTOR)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []
    assert setup.repositories() == before


async def test_below_the_floor_a_cloud_import_is_refused_and_creates_no_source(
    tmp_path: Path,
) -> None:
    # Spec: accounts.md SU-1: below the data volume's floor a Cloud import, which mirrors a
    # whole repository, is refused with `storage_low` for everyone, as an upload is.
    setup = _Imports(tmp_path, DataVolume(tmp_path, 1 << 62))
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    upstream.commit("main", {"letters/one.txt": b"A\n"})

    with pytest.raises(DmwError) as raised:
        await setup.imports.from_cloud(
            project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
        )

    assert raised.value.code is ErrorCode.STORAGE_LOW
    assert await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []


async def test_a_cloud_source_of_the_corpus_is_not_its_upload_source(tmp_path: Path) -> None:
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    upstream.commit("main", {"a.txt": b"A\n"})
    await setup.imports.from_cloud(
        project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
    )

    assert await setup.imports.upload_source(corpus) is None


async def test_two_first_uploads_at_once_create_one_upload_source(tmp_path: Path) -> None:
    # Spec: content.md D-18: the corpus's upload source is one source.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    files = read_upload_archive(_tar({"a.txt": b"A\n"}), TEST_UPLOAD_LIMITS)

    uploads = await asyncio.gather(setup.upload(corpus, files), setup.upload(corpus, files))

    assert sorted(upload.created_source for upload in uploads) == [False, True]
    assert len(await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE)) == 1


async def test_a_first_upload_without_permission_to_create_creates_nothing(
    tmp_path: Path,
) -> None:
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)

    with pytest.raises(DmwError) as raised:
        await setup.upload(
            corpus, read_upload_archive(_tar({"a.txt": b"A\n"}), TEST_UPLOAD_LIMITS), allow=False
        )

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    assert await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []


async def test_an_upload_whose_access_ended_while_it_was_staged_writes_nothing(
    tmp_path: Path,
) -> None:
    # The source exists by now (another upload made it); access is decided again under the
    # corpus's lock just before publication, so a revocation during staging refuses it.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    created = await setup.upload(
        corpus, read_upload_archive(_tar({"a.txt": b"A\n"}), TEST_UPLOAD_LIMITS)
    )

    with pytest.raises(DmwError) as raised:
        await setup.upload(
            corpus, read_upload_archive(_tar({"b.txt": b"B\n"}), TEST_UPLOAD_LIMITS), allow=False
        )

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    events = await setup.harness.host.events_after(created.imported.source.collection_id, 0, 10)
    assert [event.new for event in events] == [created.commit]


async def test_a_source_whose_creation_stopped_before_its_record_is_not_swept(
    tmp_path: Path,
) -> None:
    # A crash between writing the connection and the record leaves a directory only.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    orphan = CollectionId.generate()
    setup.harness.provider.create(orphan)
    await setup.connections.connect_new_source(
        source_id=orphan,
        project_id=PROJECT,
        corpus_id=corpus,
        branch="main",
        policy=UpdatePolicy.AUTOMATIC,
        workflow=WORKFLOW,
        host=ACTOR,
    )

    assert await setup.connections.process_all() == 0
    assert await setup.connections.all_pending() == []


async def test_update_now_fetches_a_followed_upstream_and_skips_what_is_imported(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18: "Jetzt aktualisieren" stays the one action needed often. It asks
    # for a fetch and answers at once; the fetch's job asks for the import of what it brought.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    first = upstream.commit("main", {"a.txt": b"A\n"})
    imported = await setup.imports.from_cloud(
        project_id=PROJECT,
        request=replace(setup.cloud(upstream.remote, corpus), policy=UpdatePolicy.ON_DEMAND),
        actor=ACTOR,
    )
    source, connection = imported.source.collection_id, imported.connection.connection_id
    await setup.harness.host.fetch_mirror(source)
    await setup.connections.imported(source, connection, first)

    unchanged = await setup.update_now(source, connection)
    second = upstream.commit("main", {"a.txt": b"B\n"})
    asked = await setup.connections.request_update(source, connection)
    assert (asked.state, asked.upstream) == (ConnectionState.FETCHING, first), "answered at once"
    await setup.harness.jobs.run_due()
    (fetched,) = await setup.connections.views(source)

    assert (unchanged.upstream, unchanged.connection.requests) == (first, ())
    assert fetched.upstream == second
    assert [request.new_commit for request in fetched.connection.requests] == [second]


async def test_the_workspace_is_created_once_and_found_after(tmp_path: Path) -> None:
    # Spec: content.md D-18, "The workspace comes with the project (SC-2)".
    host = GitHostHarness(tmp_path).host

    first, created = await host.ensure_workspace(PROJECT, ACTOR)
    again, created_again = await host.ensure_workspace(PROJECT, UserId.generate())

    assert (created, created_again) == (True, False)
    assert first.kind is CollectionKind.WORKSPACE
    assert again.collection_id == first.collection_id
    assert len(await host.list_repositories(PROJECT, CollectionKind.WORKSPACE)) == 1
