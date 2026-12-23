"""Spec (accounts.md SU-1; content.md, "Pull mirror"): a mirror fetch keeps the data volume's
floor. Without room it doesn't begin; at the floor it ends as at its deadline and nothing is
kept; and it isn't tried again until the room it lacked is free, which isn't counted as a
failure of the upstream. The disk is a stand-in: its free space is a fixed size less what the
fetches really wrote. All data is fictional; the upstreams are local."""

from __future__ import annotations

import asyncio
import random
import shutil
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.content.git_host import upstream_fetch
from dmw.content.git_host.model import FetchFailure
from dmw.content.git_host.quarantine import quarantine_bytes
from dmw.kernel.data_volume import DataVolume
from tests.source_control.git_harness import GitHostHarness
from tests.source_control.test_mirror_back_off import INTERVAL, _Setup
from tests.source_control.test_mirror_fetch_bounds import _silent_upstream, _source
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import CollectionId

pytestmark = pytest.mark.asyncio

MIB = 1024 * 1024
FLOOR = 10 * MIB


class _Disk:
    """What `shutil.disk_usage` reports: `size` less the bytes of the hosted repositories."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self._root = tmp_path / "hosted"
        self.size = 0
        self.volume = DataVolume(self._root, FLOOR)
        monkeypatch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=self._free()))

    def _free(self) -> int:
        return self.size - sum(f.stat().st_size for f in self._root.rglob("*") if f.is_file())

    def leave_above_the_floor(self, room: int) -> None:
        self.size += FLOOR + room - self._free()


def _quarantines(harness: GitHostHarness, source: CollectionId) -> list[Path]:
    return list((harness.host.root_directory / f"{source}.git").glob("dmw-quarantine-*"))


async def test_a_fetch_that_reaches_the_floor_while_it_runs_ends_and_keeps_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(tmp_path, monkeypatch)
    harness = GitHostHarness(tmp_path, volume=disk.volume)
    harness.connections()
    with _silent_upstream() as (remote, asked):
        source = await _source(harness, remote)
        disk.leave_above_the_floor(MIB)
        await harness.jobs.ask(source)
        fetching = asyncio.create_task(harness.jobs.run_due())

        async def reached() -> bool | None:
            return True if asked.is_set() else None

        await wait_until(reached, "the fetch to reach the upstream", within=10)
        disk.leave_above_the_floor(-1)
        # Far sooner than its deadline (120 s) or the stall limit (30 s).
        await asyncio.wait_for(fetching, timeout=15)

    assert harness.jobs.failure(source) is FetchFailure.STORAGE_LOW
    assert _quarantines(harness, source) == []


async def test_a_fetch_without_room_waits_for_it_and_never_fetches_to_delete_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The upstream brings 1 MiB, which a fetch holds twice for a moment: in its quarantine and
    # in the source. With 1.5 MiB above the floor it is fetched once and not kept; then
    # neither its interval nor "Update now" fetches it again before 2 MiB are free.
    disk = _Disk(tmp_path, monkeypatch)
    setup = _Setup(tmp_path, monkeypatch, disk.volume)
    setup.upstream.commit("main", {"letters/scan.bin": random.Random(7).randbytes(MIB)})  # noqa: S311
    await setup.prepare()

    disk.leave_above_the_floor(-1)
    assert await setup.fetches_after(0) == 0, "below the floor no fetch begins"
    assert setup.jobs.failure(setup.source) is FetchFailure.STORAGE_LOW

    disk.leave_above_the_floor(3 * MIB // 2)
    assert await setup.fetches_after(INTERVAL) == 1
    assert setup.jobs.failure(setup.source) is FetchFailure.STORAGE_LOW
    assert await setup.harness.host.branch_head(setup.source, "main") is None
    assert _quarantines(setup.harness, setup.source) == []

    assert [await setup.fetches_after(INTERVAL) for _ in range(3)] == [0, 0, 0]
    await setup.jobs.ask(setup.source)
    assert await setup.fetches_after(0) == 0, "Update now waits for the room too"

    disk.leave_above_the_floor(3 * MIB)
    assert await setup.fetches_after(INTERVAL) == 1, "its next interval, not a longer one"
    assert setup.jobs.failure(setup.source) is None
    assert await setup.harness.host.branch_head(setup.source, "main") is not None


async def test_an_unchanged_disk_never_fetches_the_same_thing_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # At the edge: exactly twice what the fetch measures. If it doesn't fit after all, the disk
    # stands as before once its quarantine is gone, and that must not start it again.
    disk = _Disk(tmp_path, monkeypatch)
    setup = _Setup(tmp_path, monkeypatch, disk.volume)
    setup.upstream.commit("main", {"letters/scan.bin": random.Random(7).randbytes(MIB)})  # noqa: S311
    await setup.prepare()
    measured: list[int] = []

    def recorded(quarantine: Path) -> int:
        measured.append(quarantine_bytes(quarantine))
        return measured[-1]

    monkeypatch.setattr(upstream_fetch, "quarantine_bytes", recorded)
    disk.leave_above_the_floor(3 * MIB // 2)
    await setup.fetches_after(0)
    await setup.configure(2 * INTERVAL)  # other settings: the job starts afresh

    disk.leave_above_the_floor(2 * measured[0])
    assert await setup.fetches_after(2 * INTERVAL) == 1
    fits = setup.jobs.failure(setup.source) is None
    again = [await setup.fetches_after(2 * INTERVAL) for _ in range(3)]

    assert fits or again == [0, 0, 0]


async def test_a_fetch_that_lost_its_room_to_a_passing_upload_runs_once_that_is_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The fetch needs 2 MiB of the 4 MiB there are. An upload is promised 2.5 MiB while it runs
    # and then gives them back: the fetch must not wait for more than it needs.
    disk = _Disk(tmp_path, monkeypatch)
    setup = _Setup(tmp_path, monkeypatch, disk.volume)
    setup.upstream.commit("main", {"letters/scan.bin": random.Random(7).randbytes(MIB)})  # noqa: S311
    await setup.prepare()
    disk.leave_above_the_floor(4 * MIB)
    upload = 5 * MIB // 2
    counted = vars(upstream_fetch)["fetch_into"]

    async def beside_an_upload(*arguments: object, **named: object) -> None:
        await counted(*arguments, **named)
        disk.volume.claim(upload)

    with monkeypatch.context() as meanwhile:
        meanwhile.setattr(upstream_fetch, "fetch_into", beside_an_upload)
        assert await setup.fetches_after(0) == 1
    assert setup.jobs.failure(setup.source) is FetchFailure.STORAGE_LOW

    disk.volume.release(upload)
    assert await setup.fetches_after(INTERVAL) == 1
    assert setup.jobs.failure(setup.source) is None


async def test_what_a_killed_fetch_left_is_deleted_before_room_is_asked_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(tmp_path, monkeypatch)
    setup = _Setup(tmp_path, monkeypatch, disk.volume)
    await setup.prepare()
    disk.leave_above_the_floor(MIB)
    left = setup.harness.host.root_directory / f"{setup.source}.git" / "dmw-quarantine-killed"
    left.mkdir()
    (left / "tmp_pack").write_bytes(bytes(2 * MIB))
    assert disk.volume.read().low, "the leftover holds the disk below its floor"

    assert await setup.fetches_after(0) == 1
    assert setup.jobs.failure(setup.source) is None
    assert not left.exists()


async def test_a_fetch_without_room_leaves_the_upstreams_count_of_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    disk = _Disk(tmp_path, monkeypatch)
    setup = _Setup(tmp_path, monkeypatch, disk.volume)
    await setup.prepare()
    disk.leave_above_the_floor(100 * MIB)
    setup.fetches.failure = FetchFailure.UNREACHABLE
    await setup.fetches_after(0)
    await setup.fetches_after(2 * INTERVAL)  # two failures in a row: next wait 4 x interval

    disk.leave_above_the_floor(-1)
    assert await setup.fetches_after(4 * INTERVAL) == 0
    disk.leave_above_the_floor(100 * MIB)

    assert await setup.fetches_after(4 * INTERVAL - 1) == 0
    assert await setup.fetches_after(1) == 1, "still 4 x interval, neither 1 nor 8"
