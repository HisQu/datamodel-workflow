"""Staging a local folder upload's body (content.md D-18): admission by count, bytes and the
disk's free-space floor, a total receive deadline, and the admission given back on every
exit. In process, with fictional bodies; nothing listens on a port."""

from __future__ import annotations

import asyncio
import io
import shutil
import tarfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from starlette.requests import ClientDisconnect, Request

from dmw.api.request_body import STAGING_FOLDER, bounded_streamed_body, remove_staged_uploads
from dmw.content.domain.collections import CollectionKind
from dmw.content.public.git_host import (
    DiskHeadroom,
    SourceImports,
    SourceUpload,
    parse_upload_archive,
)
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import TEST_UPLOAD_LIMITS, GitHostHarness

if TYPE_CHECKING:
    from collections.abc import Iterable

    from starlette.types import Message, Receive

pytestmark = pytest.mark.asyncio

# One upload at a time, with exactly one upload's bytes: a leaked admission refuses the next.
ONE_AT_A_TIME = replace(TEST_UPLOAD_LIMITS, maximum_active=1, staging_bytes=1024 * 1024)
BODY = b"fictional tar body"
MIB = 1024 * 1024
GIB = 1024 * MIB
FREE = 100 * GIB
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40


def _request(
    chunks: Iterable[bytes], *, declared: int | None = None, trickle: bool = False
) -> Request:
    """A POST whose body arrives as `chunks`; with `trickle`, one byte at each read after
    them, without end: never idle, never done."""
    pending = list(chunks)

    async def receive() -> Message:
        if pending:
            return {"type": "http.request", "body": pending.pop(0), "more_body": True}
        if trickle:
            return {"type": "http.request", "body": b"x", "more_body": True}
        return {"type": "http.request", "body": b"", "more_body": False}

    return _http(receive, declared=declared)


def _http(receive: Receive, *, declared: int | None = None) -> Request:
    headers = [] if declared is None else [(b"content-length", str(declared).encode())]
    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers, "query_string": b""}
    return Request(scope, receive)


def _tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


async def _allow(_source: object) -> None:
    return None


def _refuse_removal(self: Path, **_: object) -> None:
    raise PermissionError(self)


def _staged(root: Path) -> list[Path]:
    staging = root / STAGING_FOLDER
    return sorted(staging.iterdir()) if staging.exists() else []


async def _stage_one(root: Path) -> bytes:
    async with bounded_streamed_body(
        _request([BODY]), ONE_AT_A_TIME, DiskHeadroom(DataVolume(root, 0))
    ) as path:
        return path.read_bytes()


async def test_an_upload_beyond_the_active_count_is_refused_and_writes_nothing(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 2): active uploads are capped by count
    # (maximum_active_uploads); a refused upload says so and writes nothing.
    disk = DiskHeadroom(DataVolume(tmp_path, 0))
    async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, disk) as first:
        with pytest.raises(DmwError) as raised:
            await _stage_one(tmp_path)
        assert _staged(tmp_path) == [first]

    assert raised.value.code is ErrorCode.RATE_LIMITED
    assert raised.value.details["setting"] == "content.hosting.maximum_active_uploads"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_an_upload_beyond_the_staging_bytes_is_refused_and_writes_nothing(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): the staging budget is a setting
    # (upload_staging_bytes); a declared body beyond it is refused before staging.
    limits = replace(ONE_AT_A_TIME, staging_bytes=len(BODY) - 1)
    request = _request([BODY], declared=len(BODY))

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(request, limits, DiskHeadroom(DataVolume(tmp_path, 0))):
            pytest.fail("staged beyond the staging budget")

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert raised.value.details["setting"] == "content.hosting.upload_staging_bytes"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


def _fixed_free_space(monkeypatch: pytest.MonkeyPatch) -> int:
    """The disk reports the same free space all test long, so the floor's sums are exact."""
    monkeypatch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=FREE))
    return FREE


async def test_a_body_being_staged_and_a_publication_share_one_count_of_the_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the package contract (point 1): staging and publication claim from one count of
    # the repositories' disk. Each fits alone; while a 1 GiB body is staged, a publication
    # that would cross the floor with it is refused (Sol P1, both rounds).
    harness = GitHostHarness(tmp_path)
    floor = _fixed_free_space(monkeypatch) - GIB - 2 * MIB
    limits = replace(TEST_UPLOAD_LIMITS, maximum_bytes=GIB, staging_bytes=GIB)
    imports = SourceImports(
        harness.host,
        harness.connections(),
        upload_limits=limits,
        volume=DataVolume(harness.host.root_directory, floor),
    )
    corpus = await harness.adopt(ProjectId.generate(), CollectionKind.CORPUS)
    archive = tmp_path / "upload.tar"
    archive.write_bytes(_tar({"Briefe/eins.txt": b"eins\n"}))

    async def publish() -> SourceUpload:
        return await imports.upload_archive(
            corpus_id=corpus,
            archive_path=archive,
            manifest=parse_upload_archive(archive, limits),
            workflow=WORKFLOW,
            actor=UserId.generate(),
            authorize=_allow,
        )

    async with bounded_streamed_body(_request([BODY]), limits, imports.disk):
        with pytest.raises(DmwError) as raised:
            await publish()

    assert raised.value.code is ErrorCode.STORAGE_LOW
    assert (await publish()).commit is not None


async def test_the_disk_count_recovers_after_a_cancelled_or_disconnected_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the package contract (point 5): an upload cancelled while it is received, or
    # whose client goes away, gives its whole claim back. The floor leaves room for exactly
    # one upload's claim, so anything kept refuses the last upload.
    disk = DiskHeadroom(DataVolume(tmp_path, _fixed_free_space(monkeypatch) - 2 * MIB))
    admitted = asyncio.Event()

    async def hang() -> Message:
        admitted.set()
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}

    async def go_away() -> Message:
        return {"type": "http.disconnect"}

    async def stage(receive: Receive) -> None:
        async with bounded_streamed_body(_http(receive), ONE_AT_A_TIME, disk):
            pytest.fail("a body that never came was handed on")

    cancelled = asyncio.create_task(stage(hang))
    await admitted.wait()
    cancelled.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled
    with pytest.raises(ClientDisconnect):
        await stage(go_away)

    async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, disk) as path:
        assert path.read_bytes() == BODY


async def test_an_upload_that_would_take_the_disk_below_its_floor_is_not_staged(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): before a request reserves staging, an upload
    # that would leave less than minimum_free_disk_bytes free is refused; it holds nothing.
    full = DiskHeadroom(DataVolume(tmp_path, shutil.disk_usage(tmp_path).free + GIB))

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, full):
            pytest.fail("staged although the disk is below its floor")

    assert raised.value.code is ErrorCode.STORAGE_LOW
    assert not (tmp_path / STAGING_FOLDER).exists()
    assert await _stage_one(tmp_path) == BODY


async def test_an_upload_still_arriving_at_its_deadline_is_refused_and_removed(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 4): a total receive deadline per upload, not only the
    # proxy's inactivity timeout: a body that keeps trickling in is cut off as well. On
    # expiry the reservation is released and the file removed.
    # Room for whatever arrives in that second, so only the deadline can end it.
    room = 64 * 1024 * 1024
    limits = replace(
        ONE_AT_A_TIME, receive_deadline_seconds=1, maximum_bytes=room, staging_bytes=room
    )
    request = _request([BODY], trickle=True)

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(request, limits, DiskHeadroom(DataVolume(tmp_path, 0))):
            pytest.fail("a body still arriving was handed on")

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert raised.value.details["setting"] == "content.hosting.upload_receive_deadline_seconds"
    assert raised.value.details["rule"] == "receive_deadline"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_the_admission_is_given_back_when_the_staged_file_cannot_be_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the package contract (point 5): a reservation is released on every exit path,
    # also when removing the staged file fails; the next start removes the file.
    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", _refuse_removal)
        assert await _stage_one(tmp_path) == BODY
    (left,) = _staged(tmp_path)

    assert await _stage_one(tmp_path) == BODY
    remove_staged_uploads(DiskHeadroom(DataVolume(tmp_path, 0)))
    assert not left.exists()


async def test_the_start_up_sweep_removes_only_staged_upload_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the package contract (point 5): staged files a dead process left are removed at
    # start-up, only inside the staging folder and only files this code names; one that
    # cannot be removed does not stop the start (Sol P2).
    staging = tmp_path / STAGING_FOLDER
    staging.mkdir()
    staged = [staging / "dmw-upload-0a1b2c3d.tar", staging / "dmw-upload-_x9y8z7w.tar"]
    kept = [
        staging / "dmw-upload-notes.tar",
        staging / "dmw-upload-0a1b2c3d.part",
        staging / "notes.tar",
        tmp_path / "dmw-upload-0a1b2c3d.tar",
    ]
    for path in (*staged, *kept):
        path.write_bytes(b"fictional")
    disk = DiskHeadroom(DataVolume(tmp_path, 0))

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", _refuse_removal)
        remove_staged_uploads(disk)
    remove_staged_uploads(disk)
    remove_staged_uploads(DiskHeadroom(DataVolume(tmp_path / "never-made", 0)))

    assert not any(path.exists() for path in staged)
    assert all(path.exists() for path in kept)


async def test_the_start_up_sweep_never_removes_through_a_link(tmp_path: Path) -> None:
    # Spec: the package contract (point 5): a linked staging folder is left alone, and a
    # link with a staged body's name is not followed (Sol round 2).
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    precious = elsewhere / "dmw-upload-0a1b2c3d.tar"
    precious.write_bytes(b"fictional")
    linked_root = tmp_path / "linked"
    linked_root.mkdir()
    real_root = tmp_path / "real"
    (real_root / STAGING_FOLDER).mkdir(parents=True)
    try:
        (linked_root / STAGING_FOLDER).symlink_to(elsewhere, target_is_directory=True)
        (real_root / STAGING_FOLDER / "dmw-upload-9z8y7x6w.tar").symlink_to(precious)
    except OSError:
        pytest.skip("this host refuses to make links")

    remove_staged_uploads(DiskHeadroom(DataVolume(linked_root, 0)))
    remove_staged_uploads(DiskHeadroom(DataVolume(real_root, 0)))

    assert precious.read_bytes() == b"fictional"
    assert (real_root / STAGING_FOLDER / "dmw-upload-9z8y7x6w.tar").is_symlink()
