"""Staging a local folder upload's body (content.md D-18): admission by count, bytes and the
disk's free-space floor, a total receive deadline, and the admission given back on every
exit. In process, with fictional bodies; nothing listens on a port."""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from starlette.requests import Request

from dmw.api.request_body import STAGING_FOLDER, bounded_streamed_body, remove_staged_uploads
from dmw.content.public.git_host import DiskHeadroom
from dmw.kernel.errors import DmwError, ErrorCode
from tests.source_control.git_harness import TEST_UPLOAD_LIMITS

if TYPE_CHECKING:
    from collections.abc import Iterable

    from starlette.types import Message

pytestmark = pytest.mark.asyncio

# One upload at a time, with exactly one upload's bytes: a leaked admission refuses the next.
ONE_AT_A_TIME = replace(TEST_UPLOAD_LIMITS, maximum_active=1, staging_bytes=1024 * 1024)
BODY = b"fictional tar body"
GIB = 1024 * 1024 * 1024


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

    headers = [] if declared is None else [(b"content-length", str(declared).encode())]
    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers, "query_string": b""}
    return Request(scope, receive)


def _refuse_removal(self: Path, **_: object) -> None:
    raise PermissionError(self)


def _staged(root: Path) -> list[Path]:
    staging = root / STAGING_FOLDER
    return sorted(staging.iterdir()) if staging.exists() else []


async def _stage_one(root: Path) -> bytes:
    async with bounded_streamed_body(
        _request([BODY]), ONE_AT_A_TIME, DiskHeadroom(root, 0)
    ) as path:
        return path.read_bytes()


async def test_an_upload_beyond_the_active_count_is_refused_and_writes_nothing(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 2): active uploads are capped by count
    # (maximum_active_uploads); a refused upload says so and writes nothing.
    disk = DiskHeadroom(tmp_path, 0)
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
        async with bounded_streamed_body(request, limits, DiskHeadroom(tmp_path, 0)):
            pytest.fail("staged beyond the staging budget")

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert raised.value.details["setting"] == "content.hosting.upload_staging_bytes"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_writes_promised_at_once_cannot_together_cross_the_disks_floor(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): with 1.5 GiB above the floor, two 1 GiB uploads
    # cannot both be admitted; each promise counts the others not yet written (Sol P1).
    disk = DiskHeadroom(tmp_path, shutil.disk_usage(tmp_path).free - GIB - GIB // 2)
    disk.claim(GIB)

    with pytest.raises(DmwError) as raised:
        disk.claim(GIB)
    disk.release(GIB)
    disk.claim(GIB)

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["setting"] == "content.hosting.minimum_free_disk_bytes"


async def test_an_upload_that_would_take_the_disk_below_its_floor_is_not_staged(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): before a request reserves staging, an upload
    # that would leave less than minimum_free_disk_bytes free is refused; it holds nothing.
    full = DiskHeadroom(tmp_path, shutil.disk_usage(tmp_path).free + GIB)

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, full):
            pytest.fail("staged although the disk is below its floor")

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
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
        async with bounded_streamed_body(request, limits, DiskHeadroom(tmp_path, 0)):
            pytest.fail("a body still arriving was handed on")

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert raised.value.details["setting"] == "content.hosting.upload_receive_deadline_seconds"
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
    remove_staged_uploads(DiskHeadroom(tmp_path, 0))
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
    disk = DiskHeadroom(tmp_path, 0)

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", _refuse_removal)
        remove_staged_uploads(disk)
    remove_staged_uploads(disk)
    remove_staged_uploads(DiskHeadroom(tmp_path / "never-made", 0))

    assert not any(path.exists() for path in staged)
    assert all(path.exists() for path in kept)
