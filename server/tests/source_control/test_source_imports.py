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
from dmw.content.git_host.source_imports import source_name_of
from dmw.content.public.git_host import (
    CloudImport,
    ConnectionState,
    RefOrigin,
    SourceImports,
    SourceUpload,
    UpdatePolicy,
    UpdateRequestState,
    UploadedFile,
    parse_upload_archive,
    read_upload_archive,
)
from dmw.content.versioning.blob_pack import write_blob_packs
from dmw.content.versioning.ports import RepositoryPath
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from tests.source_control.git_harness import GitHostHarness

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
    def __init__(self, tmp_path: Path) -> None:
        self.harness = GitHostHarness(tmp_path)
        self.connections = self.harness.connections()
        self.imports = SourceImports(self.harness.host, self.connections)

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
        async def authorize() -> None:
            if not allow:
                raise DmwError(ErrorCode.PERMISSION_DENIED, "Fictional curators only.")

        return await self.imports.upload(
            corpus_id=corpus,
            files=files,
            workflow=WORKFLOW,
            actor=ACTOR,
            authorize_creation=authorize,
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


async def test_an_upload_becomes_the_next_commit_of_the_corpus_upload_source(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18, "Local: documents".
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    assert await setup.imports.upload_source(corpus) is None
    first_files = read_upload_archive(
        _tar({"Briefe/Größe 1.txt": b"eins\n", "./Briefe/zwei.md": b"# zwei\n"})
    )

    created = await setup.upload(corpus, first_files)
    unchanged = await setup.upload(corpus, first_files)
    changed = await setup.upload(
        corpus, read_upload_archive(_tar({"Briefe/zwei.md": b"# zwei, neu\n"}))
    )

    assert (created.created_source, unchanged.created_source) == (True, False)
    assert unchanged.commit is None
    first, second, source = created.commit, changed.commit, created.imported
    assert first is not None
    assert second is not None
    store = setup.harness.provider.open(source.source.collection_id)
    entries = sorted(entry.path for entry in store.iter_tree_entries(second))
    assert entries == ["Briefe/zwei.md"]
    assert sorted(entry.path for entry in store.iter_tree_entries(first)) == [
        "Briefe/Größe 1.txt",
        "Briefe/zwei.md",
    ]
    assert store.read_file(second, RepositoryPath("Briefe/zwei.md")) is not None
    events = await setup.harness.host.events_after(source.source.collection_id, 0, 10)
    assert [(event.new, event.origin, event.actor) for event in events] == [
        (first, RefOrigin.API, ACTOR),
        (second, RefOrigin.API, ACTOR),
    ]
    await setup.connections.process_events(source.source.collection_id)
    pending = await setup.connections.pending(source.source.collection_id)
    assert [request.new_commit for _, request in pending] == [first, second]
    found = await setup.imports.upload_source(corpus)
    assert found is not None
    assert found.source.collection_id == source.source.collection_id


@pytest.mark.parametrize(
    ("remote", "name"),
    [
        ("https://example.org/hisqu/rg-data.git", "rg-data"),
        ("https://example.org/hisqu/Letters/", "Letters"),
        ("https://example.org", "Source"),
    ],
)
async def test_a_cloud_source_is_named_after_its_repository(remote: str, name: str) -> None:
    assert source_name_of(remote) == name


async def test_a_cloud_source_of_the_corpus_is_not_its_upload_source(tmp_path: Path) -> None:
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    upstream.commit("main", {"a.txt": b"A\n"})
    await setup.imports.from_cloud(
        project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
    )

    assert await setup.imports.upload_source(corpus) is None


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        (b"not a tar", "archive"),
        (_tar({}), "empty"),
        (_tar({"a.txt": b"A"}, link="b.txt"), "member_kind"),
        (_tar({"a.txt": b"A", "./a.txt": b"B"}), "duplicate_path"),
        (_tar({"../a.txt": b"A"}), "source_path"),
        (_tar({"a\\b.txt": b"A"}), "source_path"),
        (_tar({"big.txt": b"x" * 10}, sparse_size=2 * 1024 * 1024), "member_kind"),
        (_tar({"a.txt": b"A" * 2000})[:1200], "archive"),
    ],
    ids=["not_tar", "empty", "link", "duplicate", "parent", "backslash", "sparse", "truncated"],
)
async def test_an_upload_archive_holds_plain_files_only(body: bytes, rule: str) -> None:
    with pytest.raises(DmwError) as raised:
        read_upload_archive(body)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["rule"] == rule


def _raw_header(name: bytes, *, size_field: bytes, typeflag: bytes = b"0") -> bytes:
    header = bytearray(512)
    header[0 : len(name)] = name
    header[100:108] = b"0000644\x00"
    header[108:116] = b"0000000\x00"
    header[116:124] = b"0000000\x00"
    header[124 : 124 + len(size_field)] = size_field
    header[136:148] = b"00000000000\x00"
    header[148:156] = b"        "
    header[156:157] = typeflag
    header[257:263] = b"ustar\x00"
    header[263:265] = b"00"
    checksum = sum(header)
    header[148:156] = f"{checksum:06o}\x00 ".encode("ascii")
    return bytes(header)


def _tar_without_end_blocks(files: dict[str, bytes]) -> bytes:
    raw = _tar(files)
    # Strip trailing all-zero end-of-archive blocks.
    end = len(raw)
    while end >= 512 and raw[end - 512 : end] == b"\x00" * 512:
        end -= 512
    return raw[:end]


def _tar_with_oversized_pax() -> bytes:
    payload = b"80000 x=" + b"a" * 79991 + b"\n"
    padded_payload = payload + b"\x00" * ((512 - len(payload) % 512) % 512)
    pax_hdr = _raw_header(
        b"PaxHeader/a.txt",
        size_field=f"{len(payload):011o}\x00".encode("ascii"),
        typeflag=b"x",
    )
    file_hdr = _raw_header(b"a.txt", size_field=b"00000000001\x00", typeflag=b"0")
    return pax_hdr + padded_payload + file_hdr + b"x" + b"\x00" * 511 + b"\x00" * 1024


def _tar_with_negative_size() -> bytes:
    negative_base256 = b"\xff" * 12
    return _raw_header(b"a.txt", size_field=negative_base256, typeflag=b"0") + b"\x00" * 1024


def _tar_with_extension_type(typeflag: bytes) -> bytes:
    payload = b"11 x=y\n"
    padded = payload + b"\x00" * (512 - len(payload))
    ext_hdr = _raw_header(
        b"PaxHeader/a.txt",
        size_field=f"{len(payload):011o}\x00".encode("ascii"),
        typeflag=typeflag,
    )
    file_hdr = _raw_header(b"a.txt", size_field=b"00000000001\x00", typeflag=b"0")
    return ext_hdr + padded + file_hdr + b"x" + b"\x00" * 511 + b"\x00" * 1024


def _tar_with_huge_pax_digits() -> bytes:
    digits = b"9" * 5000
    payload = digits + b" size=1\n"
    padded = payload + b"\x00" * ((512 - len(payload) % 512) % 512)
    ext_hdr = _raw_header(
        b"PaxHeader/a.txt",
        size_field=f"{len(payload):011o}\x00".encode("ascii"),
        typeflag=b"x",
    )
    file_hdr = _raw_header(b"a.txt", size_field=b"00000000001\x00", typeflag=b"0")
    return ext_hdr + padded + file_hdr + b"x" + b"\x00" * 511 + b"\x00" * 1024


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        (b"not a tar", "archive"),
        (_tar({}), "empty"),
        (_tar({"a.txt": b"A"}, link="b.txt"), "member_kind"),
        (_tar({"a.txt": b"A", "./a.txt": b"B"}), "duplicate_path"),
        (_tar({"a": b"A", "a/b.txt": b"B"}), "path_conflict"),
        (_tar({"a/b.txt": b"B", "a": b"A"}), "path_conflict"),
        (_tar({"a": b"1", "a-1": b"2", "a.txt": b"3", "a/b.txt": b"4"}), "path_conflict"),
        (_tar({"../a.txt": b"A"}), "source_path"),
        (_tar({"a\\b.txt": b"A"}), "source_path"),
        (_tar({"big.txt": b"x" * 10}, sparse_size=2 * 1024 * 1024), "member_kind"),
        (_tar({"a.txt": b"A" * 2000})[:1200], "archive"),
        (_tar_without_end_blocks({"a.txt": b"A"}), "archive"),
        (_tar_without_end_blocks({"a.txt": b"A"}) + b"X" * 512, "archive"),
        (_tar_with_oversized_pax(), "archive"),
        (_tar_with_huge_pax_digits(), "archive"),
        (_tar_with_negative_size(), "archive"),
        (_tar_with_extension_type(b"X"), "member_kind"),
        (_tar_with_extension_type(b"g"), "member_kind"),
    ],
    ids=[
        "not_tar",
        "empty",
        "link",
        "duplicate",
        "file_then_child",
        "child_then_file",
        "ascii_neighbor_conflict",
        "parent",
        "backslash",
        "sparse",
        "truncated",
        "missing_eof_zeros",
        "trailing_corrupt_header",
        "oversized_pax",
        "huge_pax_digits",
        "negative_size",
        "solaris_pax",
        "global_pax",
    ],
)
async def test_a_streamed_upload_archive_refuses_anything_but_plain_files(
    tmp_path: Path, body: bytes, rule: str
) -> None:
    archive_path = tmp_path / "upload.tar"
    archive_path.write_bytes(body)

    with pytest.raises(DmwError) as raised:
        parse_upload_archive(archive_path)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["rule"] == rule


async def test_a_streamed_upload_archive_commits_blobs_matching_buffered_uploads(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18: streaming a tar on disk writes identical trees and skips
    # unchanged uploads.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    first_tar = tmp_path / "first.tar"
    first_tar.write_bytes(
        _tar({"Berichte/Größe 1.txt": b"eins\n", "./Berichte/zwei.md": b"# zwei\n"})
    )
    second_tar = tmp_path / "second.tar"
    second_tar.write_bytes(_tar({"Berichte/zwei.md": b"# zwei, neu\n"}))

    async def allow() -> None:
        return None

    first_manifest = parse_upload_archive(first_tar)
    assert len(first_manifest.entries) == 2
    created = await setup.imports.upload_archive(
        corpus_id=corpus,
        archive_path=first_tar,
        manifest=first_manifest,
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize_creation=allow,
    )
    unchanged = await setup.imports.upload_archive(
        corpus_id=corpus,
        archive_path=first_tar,
        manifest=first_manifest,
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize_creation=allow,
    )
    changed = await setup.imports.upload_archive(
        corpus_id=corpus,
        archive_path=second_tar,
        manifest=parse_upload_archive(second_tar),
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize_creation=allow,
    )

    assert (created.created_source, unchanged.created_source) == (True, False)
    assert unchanged.commit is None
    assert created.commit is not None
    assert changed.commit is not None
    store = setup.harness.provider.open(created.imported.source.collection_id)
    assert sorted(entry.path for entry in store.iter_tree_entries(created.commit)) == [
        "Berichte/Größe 1.txt",
        "Berichte/zwei.md",
    ]
    stored = store.read_file(changed.commit, RepositoryPath("Berichte/zwei.md"))
    assert stored is not None
    assert store.read_blob(stored.blob) == b"# zwei, neu\n"
    stream = store.open_blob_stream(stored.blob, chunk_size=4)
    assert stream is not None
    assert b"".join(stream) == b"# zwei, neu\n"


async def test_streamed_blob_reads_cap_decompressed_chunks_for_loose_and_packed_blobs(
    tmp_path: Path,
) -> None:
    # Spec: bounded streaming decompression for both loose blobs and non-delta v2 pack blobs.
    setup = _Imports(tmp_path)
    repo_id = await setup.harness.adopt(PROJECT, CollectionKind.SOURCE)
    store = setup.harness.provider.open(repo_id)
    compressible = b"\x00" * 100_000
    loose_blob = store.store_blob_stream(io.BytesIO(compressible), size=len(compressible))
    loose_stream = store.open_blob_stream(loose_blob, chunk_size=1024)
    assert loose_stream is not None
    loose_chunks = list(loose_stream)
    assert loose_chunks
    assert max(len(chunk) for chunk in loose_chunks) <= 1024
    assert b"".join(loose_chunks) == compressible

    packed_payload = b"Z" * 100_000
    repo_dir = setup.harness.host.directory_of(repo_id)
    write_blob_packs(repo_dir, [packed_payload], durable=False)
    packed_blob = store.blob_id_of(packed_payload)
    packed_stream = store.open_blob_stream(packed_blob, chunk_size=1024)
    assert packed_stream is not None
    packed_chunks = list(packed_stream)
    assert packed_chunks
    assert max(len(chunk) for chunk in packed_chunks) <= 1024
    assert b"".join(packed_chunks) == packed_payload


async def test_two_first_uploads_at_once_create_one_upload_source(tmp_path: Path) -> None:
    # Spec: content.md D-18: the corpus's upload source is one source.
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    files = read_upload_archive(_tar({"a.txt": b"A\n"}))

    uploads = await asyncio.gather(setup.upload(corpus, files), setup.upload(corpus, files))

    assert sorted(upload.created_source for upload in uploads) == [False, True]
    assert len(await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE)) == 1


async def test_a_first_upload_without_permission_to_create_creates_nothing(
    tmp_path: Path,
) -> None:
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)

    with pytest.raises(DmwError) as raised:
        await setup.upload(corpus, read_upload_archive(_tar({"a.txt": b"A\n"})), allow=False)

    assert raised.value.code is ErrorCode.PERMISSION_DENIED
    assert await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []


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
