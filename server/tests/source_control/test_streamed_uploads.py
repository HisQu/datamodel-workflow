"""Streamed source upload archive parsing, disk-to-blob commits, and bounded blob reads."""

from __future__ import annotations

import io
import shutil
import tarfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.public.git_host import SourceImports, parse_upload_archive
from dmw.content.versioning.blob_pack import write_blob_packs
from dmw.content.versioning.ports import RepositoryPath
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import TEST_UPLOAD_LIMITS, GitHostHarness

if TYPE_CHECKING:
    from pathlib import Path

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
        # A folder copied from a Git checkout (live, 30 Nov): Git refuses a tree entry `.git`.
        (_tar({"Briefe/brief.md": b"A", "Briefe/.git/HEAD": b"ref"}), "git_folder"),
        (_tar({"Briefe/.GIT. /config": b"A"}), "git_folder"),
        (_tar({"Briefe/GIT~1/config": b"A"}), "git_folder"),
        # On a native macOS install (protectHFS), libgit2 reads `.git` past what HFS+ ignores.
        (_tar({"Briefe/.g\u200cit/config": b"A"}), "git_folder"),
        (_tar({"\ufeff.GIT\u200e/HEAD": b"A"}), "git_folder"),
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
        "git_folder",
        "git_folder_variant",
        "git_folder_short_name",
        "git_folder_hfs_joiner",
        "git_folder_hfs_marks",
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
        parse_upload_archive(archive_path, TEST_UPLOAD_LIMITS)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["rule"] == rule


async def test_a_streamed_upload_archive_commits_blobs_matching_buffered_uploads(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18: streaming a tar on disk writes identical trees and skips
    # unchanged uploads.
    harness = GitHostHarness(tmp_path)
    imports = SourceImports(harness.host, harness.connections(), upload_limits=TEST_UPLOAD_LIMITS)
    corpus = await harness.adopt(PROJECT, CollectionKind.CORPUS)
    first_tar = tmp_path / "first.tar"
    first_tar.write_bytes(
        _tar({"Berichte/Größe 1.txt": b"eins\n", "./Berichte/zwei.md": b"# zwei\n"})
    )
    second_tar = tmp_path / "second.tar"
    second_tar.write_bytes(_tar({"Berichte/zwei.md": b"# zwei, neu\n"}))

    async def allow(_source: object) -> None:
        return None

    first_manifest = parse_upload_archive(first_tar, TEST_UPLOAD_LIMITS)
    assert len(first_manifest.entries) == 2
    created = await imports.upload_archive(
        corpus_id=corpus,
        archive_path=first_tar,
        manifest=first_manifest,
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize=allow,
    )
    unchanged = await imports.upload_archive(
        corpus_id=corpus,
        archive_path=first_tar,
        manifest=first_manifest,
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize=allow,
    )
    changed = await imports.upload_archive(
        corpus_id=corpus,
        archive_path=second_tar,
        manifest=parse_upload_archive(second_tar, TEST_UPLOAD_LIMITS),
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize=allow,
    )

    assert (created.created_source, unchanged.created_source) == (True, False)
    assert unchanged.commit is None
    assert created.commit is not None
    assert changed.commit is not None
    store = harness.provider.open(created.imported.source.collection_id)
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


async def test_a_git_checkouts_own_files_are_documents_like_any_other(tmp_path: Path) -> None:
    # Spec: content.md D-18: only Git's own folder is refused; the files a checkout keeps
    # beside it are a source's files, and Git stores them.
    harness = GitHostHarness(tmp_path)
    imports = SourceImports(harness.host, harness.connections(), upload_limits=TEST_UPLOAD_LIMITS)
    corpus = await harness.adopt(PROJECT, CollectionKind.CORPUS)
    archive_path = tmp_path / "upload.tar"
    archive_path.write_bytes(
        _tar({".gitignore": b"*.tmp\n", ".github/notes.md": b"n\n", "a.git/b.md": b"b\n"})
    )

    async def allow(_source: object) -> None:
        return None

    upload = await imports.upload_archive(
        corpus_id=corpus,
        archive_path=archive_path,
        manifest=parse_upload_archive(archive_path, TEST_UPLOAD_LIMITS),
        workflow=WORKFLOW,
        actor=ACTOR,
        authorize=allow,
    )

    assert upload.commit is not None
    store = harness.provider.open(upload.imported.source.collection_id)
    assert sorted(entry.path for entry in store.iter_tree_entries(upload.commit)) == [
        ".github/notes.md",
        ".gitignore",
        "a.git/b.md",
    ]


@pytest.mark.parametrize(
    ("files", "bound", "count"),
    [
        # Three files in five folders: a, a/b, a/b/c, a/b/d and a/e.
        ({"a/b/c/1.txt": b"1", "a/b/d/2.txt": b"2", "a/e/3.txt": b"3"}, "maximum_folders", 5),
        # One file of one byte, 30 path components.
        ({"/".join(["deep"] * 29) + "/x.txt": b"x"}, "maximum_path_segments", 30),
    ],
    ids=["folder_count", "path_segments"],
)
async def test_an_upload_archive_whose_shape_passes_its_bounds_is_refused_before_any_write(
    tmp_path: Path, files: dict[str, bytes], bound: str, count: int
) -> None:
    # Spec: the package contract (point 3): a small archive cannot demand unbounded tree
    # writes; its folders and path components are bounded by settings in the manifest pass,
    # which runs before any blob is written. `count` is the archive's own.
    archive_path = tmp_path / "upload.tar"
    archive_path.write_bytes(_tar(files))

    with pytest.raises(DmwError) as raised:
        parse_upload_archive(archive_path, replace(TEST_UPLOAD_LIMITS, **{bound: count - 1}))

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["limit"] == count - 1
    assert parse_upload_archive(archive_path, replace(TEST_UPLOAD_LIMITS, **{bound: count})).entries


async def test_an_upload_that_would_take_the_repositories_disk_below_its_floor_writes_nothing(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): before repository writes begin, an upload that
    # would leave less than minimum_free_disk_bytes free is refused; even a first upload
    # creates no source.
    harness = GitHostHarness(tmp_path)
    floor = shutil.disk_usage(tmp_path).free + 1024 * 1024 * 1024
    imports = SourceImports(
        harness.host,
        harness.connections(),
        upload_limits=replace(TEST_UPLOAD_LIMITS, minimum_free_disk_bytes=floor),
    )
    corpus = await harness.adopt(PROJECT, CollectionKind.CORPUS)
    archive_path = tmp_path / "upload.tar"
    archive_path.write_bytes(_tar({"a.txt": b"A" * 4096}))

    async def allow(_source: object) -> None:
        return None

    with pytest.raises(DmwError) as raised:
        await imports.upload_archive(
            corpus_id=corpus,
            archive_path=archive_path,
            manifest=parse_upload_archive(archive_path, TEST_UPLOAD_LIMITS),
            workflow=WORKFLOW,
            actor=ACTOR,
            authorize=allow,
        )

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["setting"] == "content.hosting.minimum_free_disk_bytes"
    assert await harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []


async def test_streamed_blob_reads_cap_decompressed_chunks_for_loose_and_packed_blobs(
    tmp_path: Path,
) -> None:
    # Spec: bounded streaming decompression for both loose blobs and non-delta v2 pack blobs.
    harness = GitHostHarness(tmp_path)
    repo_id = await harness.adopt(PROJECT, CollectionKind.SOURCE)
    store = harness.provider.open(repo_id)
    compressible = b"\x00" * 100_000
    loose_blob = store.store_blob_stream(io.BytesIO(compressible), size=len(compressible))
    loose_stream = store.open_blob_stream(loose_blob, chunk_size=1024)
    assert loose_stream is not None
    loose_chunks = list(loose_stream)
    assert loose_chunks
    assert max(len(chunk) for chunk in loose_chunks) <= 1024
    assert b"".join(loose_chunks) == compressible

    packed_payload = b"Z" * 100_000
    repo_dir = harness.host.directory_of(repo_id)
    write_blob_packs(repo_dir, [packed_payload], durable=False)
    packed_blob = store.blob_id_of(packed_payload)
    packed_stream = store.open_blob_stream(packed_blob, chunk_size=1024)
    assert packed_stream is not None
    packed_chunks = list(packed_stream)
    assert packed_chunks
    assert max(len(chunk) for chunk in packed_chunks) <= 1024
    assert b"".join(packed_chunks) == packed_payload
