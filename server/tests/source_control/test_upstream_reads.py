"""One read of an upstream at one branch, tag or commit, kept by no source (open work E3):
it hands the commit the ref named and the asked files there to what keeps them, checks the
ref as a mirror's branch, and leaves nothing behind. All data is fictional; the upstream is a
local repository."""

from __future__ import annotations

import asyncio
import random
from typing import TYPE_CHECKING

import pytest

from dmw.content.git_host import upstream_git
from dmw.content.git_host.upstream_reads import (
    READS_DIRECTORY_NAME,
    UpstreamFiles,
    UpstreamReads,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from tests.source_control.git_harness import TEST_FETCH_LIMITS, GitUpstream
from tests.source_control.test_mirror_fetch_bounds import _silent_upstream
from tests.source_control.test_mirror_floor import MIB, _Disk
from tests.support import ROOMY_DATA_VOLUME
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.data_volume import DataVolume

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()


def _reads(root: Path, volume: DataVolume = ROOMY_DATA_VOLUME) -> UpstreamReads:
    return UpstreamReads(
        repositories_root=root,
        limits=TEST_FETCH_LIMITS,
        volume=volume,
        credentials=None,
        maximum_file_bytes=1024,
        allow_local=True,
    )


async def _as_read(files: UpstreamFiles) -> UpstreamFiles:
    return files


async def test_a_branch_reads_its_last_commit_and_a_commit_reads_its_own(tmp_path: Path) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    first = upstream.commit("main", {"src/a.ttl": b"first", "src/b.ttl": b"same"})
    second = upstream.commit("main", {"src/a.ttl": b"second"})
    reads = _reads(tmp_path / "repositories")
    paths = ("src/a.ttl", "src/b.ttl", "src/missing.ttl")

    latest = await reads.read(
        project_id=PROJECT,
        person=None,
        remote=upstream.remote,
        ref="main",
        paths=paths,
        keep=_as_read,
    )
    earlier = await reads.read(
        project_id=PROJECT,
        person=None,
        remote=upstream.remote,
        ref=str(first),
        paths=paths,
        keep=_as_read,
    )

    assert (latest.commit, dict(latest.files)) == (
        str(second),
        {"src/a.ttl": b"second", "src/b.ttl": b"same"},
    ), "a missing path is left out"
    assert (earlier.commit, earlier.files["src/a.ttl"]) == (str(first), b"first")
    left = tmp_path / "repositories" / READS_DIRECTORY_NAME
    assert list(left.iterdir()) == [], "each read deletes its quarantine"


@pytest.mark.parametrize("ref", ["main:refs/heads/x", "-upload-pack=x", "a..b"])
async def test_a_ref_a_refspec_or_an_option_would_read_is_refused(tmp_path: Path, ref: str) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    upstream.commit("main", {"src/a.ttl": b"first"})

    with pytest.raises(DmwError) as refused:
        await _reads(tmp_path / "repositories").read(
            project_id=PROJECT,
            person=None,
            remote=upstream.remote,
            ref=ref,
            paths=("src/a.ttl",),
            keep=_as_read,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_file_over_the_item_limit_is_refused_and_nothing_is_left(tmp_path: Path) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    upstream.commit("main", {"src/a.ttl": b"x" * 2048})
    root = tmp_path / "repositories"

    with pytest.raises(DmwError) as refused:
        await _reads(root).read(
            project_id=PROJECT,
            person=None,
            remote=upstream.remote,
            ref="main",
            paths=("src/a.ttl",),
            keep=_as_read,
        )

    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert list((root / READS_DIRECTORY_NAME).iterdir()) == []


async def test_what_keeps_the_files_fails_and_nothing_is_left(tmp_path: Path) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    upstream.commit("main", {"src/a.ttl": b"first"})
    root = tmp_path / "repositories"
    kept: list[UpstreamFiles] = []

    async def keep(files: UpstreamFiles) -> None:
        kept.append(files)
        raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "The change set was not stored.")

    with pytest.raises(DmwError) as failed:
        await _reads(root).read(
            project_id=PROJECT,
            person=None,
            remote=upstream.remote,
            ref="main",
            paths=("src/a.ttl",),
            keep=keep,
        )

    assert failed.value.code is ErrorCode.CONTENT_STORE_FAILED, "keep's error passes through"
    assert [dict(files.files) for files in kept] == [{"src/a.ttl": b"first"}]
    assert list((root / READS_DIRECTORY_NAME).iterdir()) == []


async def _refusal(reads: UpstreamReads, remote: str) -> ErrorCode | None:
    try:
        await reads.read(
            project_id=PROJECT,
            person=None,
            remote=remote,
            ref="main",
            paths=("src/a.ttl",),
            keep=_as_read,
        )
    except DmwError as error:
        return error.code
    return None


async def test_a_read_keeps_the_floor_and_is_not_begun_again_before_there_is_room(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Spec: accounts.md SU-1; content.md, "Pull mirror": a read of one commit keeps the data
    # volume's floor as a mirror's fetch does. Below it no `git` starts. The commit here is
    # 1 MiB: with half of that free, `git` is done at once and has taken the disk below its
    # floor, so nothing is kept. Deleted, it leaves the disk above the floor again, and that
    # must not start it again; more room does.
    disk = _Disk(tmp_path, monkeypatch)
    upstream = GitUpstream(tmp_path / "upstream")
    upstream.commit("main", {"src/a.ttl": b"small", "scan.bin": random.Random(7).randbytes(MIB)})  # noqa: S311
    root = tmp_path / "hosted"
    reads = _reads(root, disk.volume)
    begun = 0
    run = vars(upstream_git)["run_git"]

    async def counted(*arguments: object, **named: object) -> object:
        nonlocal begun
        begun += 1
        return await run(*arguments, **named)

    monkeypatch.setattr(upstream_git, "run_git", counted)

    disk.leave_above_the_floor(-1)
    assert (await _refusal(reads, upstream.remote), begun) == (ErrorCode.STORAGE_LOW, 0)
    disk.leave_above_the_floor(MIB // 2)
    assert (await _refusal(reads, upstream.remote), begun) == (ErrorCode.STORAGE_LOW, 1)
    assert list((root / READS_DIRECTORY_NAME).iterdir()) == []
    assert [await _refusal(reads, upstream.remote) for _ in range(3)] == [ErrorCode.STORAGE_LOW] * 3
    assert begun == 1, "the same disk: not again"
    disk.leave_above_the_floor(3 * MIB)
    assert (await _refusal(reads, upstream.remote), begun) == (None, 2)


async def test_a_long_read_ends_when_the_disk_reaches_its_floor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(tmp_path, monkeypatch)
    reads = _reads(tmp_path / "hosted", disk.volume)
    with _silent_upstream() as (remote, asked):
        disk.leave_above_the_floor(MIB)
        reading = asyncio.create_task(_refusal(reads, remote))

        async def reached() -> bool | None:
            return True if asked.is_set() else None

        await wait_until(reached, "the read to reach the upstream", within=10)
        disk.leave_above_the_floor(-1)
        # Far sooner than its deadline (120 s) or the stall limit (30 s).
        assert await asyncio.wait_for(reading, timeout=15) is ErrorCode.STORAGE_LOW
    assert list((tmp_path / "hosted" / READS_DIRECTORY_NAME).iterdir()) == []
