"""Staging a local folder upload's body (content.md D-18): admission by count, bytes and the
disk's free-space floor, a total receive deadline, and the admission given back on every
exit. In process, with fictional bodies; nothing listens on a port."""

from __future__ import annotations

import asyncio
import shutil
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from starlette.requests import Request

from dmw.api.request_body import bounded_streamed_body, remove_staged_uploads
from dmw.kernel.errors import DmwError, ErrorCode
from tests.source_control.git_harness import TEST_UPLOAD_LIMITS

if TYPE_CHECKING:
    from collections.abc import Iterable

    from starlette.types import Message

pytestmark = pytest.mark.asyncio

# One upload at a time, with exactly one upload's bytes: a leaked admission refuses the next.
ONE_AT_A_TIME = replace(TEST_UPLOAD_LIMITS, maximum_active=1, staging_bytes=1024 * 1024)
BODY = b"fictional tar body"


def _request(chunks: Iterable[bytes], *, stall: bool = False) -> Request:
    """A POST whose body arrives as `chunks`; with `stall`, nothing comes after them."""
    pending = list(chunks)

    async def receive() -> Message:
        if pending:
            return {"type": "http.request", "body": pending.pop(0), "more_body": True}
        if stall:
            await asyncio.Event().wait()
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {"type": "http", "method": "POST", "path": "/", "headers": [], "query_string": b""}
    return Request(scope, receive)


def _staged(directory: Path) -> list[Path]:
    return sorted(directory.iterdir())


async def _stage_one(directory: Path) -> bytes:
    async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, directory) as path:
        return path.read_bytes()


async def test_an_upload_beyond_the_active_count_is_refused_and_writes_nothing(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 2): active uploads are capped by count
    # (maximum_active_uploads); a refused upload says so and writes nothing.
    async with bounded_streamed_body(_request([BODY]), ONE_AT_A_TIME, tmp_path) as first:
        with pytest.raises(DmwError) as raised:
            await _stage_one(tmp_path)
        assert _staged(tmp_path) == [first]

    assert raised.value.code is ErrorCode.RATE_LIMITED
    assert raised.value.details["setting"] == "content.hosting.maximum_active_uploads"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_an_upload_that_would_take_the_staging_disk_below_its_floor_is_not_staged(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 1): before a request reserves staging, an upload
    # that would leave less than minimum_free_disk_bytes free is refused.
    floor = shutil.disk_usage(tmp_path).free + 1024 * 1024 * 1024
    limits = replace(ONE_AT_A_TIME, minimum_free_disk_bytes=floor)

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(_request([BODY]), limits, tmp_path):
            pytest.fail("staged although the disk is below its floor")

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["setting"] == "content.hosting.minimum_free_disk_bytes"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_an_upload_that_does_not_arrive_within_the_deadline_is_refused_and_removed(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (point 4): a total receive deadline per upload, not only the
    # proxy's inactivity timeout; on expiry the reservation is released and the file removed.
    limits = replace(ONE_AT_A_TIME, receive_deadline_seconds=1)

    with pytest.raises(DmwError) as raised:
        async with bounded_streamed_body(_request([BODY], stall=True), limits, tmp_path):
            pytest.fail("a stalled body was handed on")

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert raised.value.details["setting"] == "content.hosting.upload_receive_deadline_seconds"
    assert _staged(tmp_path) == []
    assert await _stage_one(tmp_path) == BODY


async def test_the_admission_is_given_back_when_the_staged_file_cannot_be_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: the package contract (point 5): a reservation is released on every exit path,
    # also when removing the staged file fails; the next start removes the file.
    def refuse(self: Path, **_: object) -> None:
        raise PermissionError(self)

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", refuse)
        assert await _stage_one(tmp_path) == BODY
    (left,) = _staged(tmp_path)

    assert await _stage_one(tmp_path) == BODY
    remove_staged_uploads(tmp_path)
    assert not left.exists()


async def test_the_start_up_sweep_removes_only_staged_upload_files(tmp_path: Path) -> None:
    # Spec: the package contract (point 5): staged files a dead process left are removed at
    # start-up, only inside the staging folder and only files this code names.
    staged = tmp_path / "dmw-upload-0a1b2c.tar"
    kept = [tmp_path / "notes.tar", tmp_path / "dmw-upload-0a1b2c.part", tmp_path / "x.git"]
    for path in (staged, *kept):
        path.write_bytes(b"fictional")
    (tmp_path / "dmw-upload-folder.tar").mkdir()

    remove_staged_uploads(tmp_path)
    remove_staged_uploads(tmp_path / "never-made")

    assert not staged.exists()
    assert all(path.exists() for path in kept)
    assert (tmp_path / "dmw-upload-folder.tar").is_dir()
