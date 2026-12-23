"""Spec (SC-23; issue #281, F6): a mirror whose fetch fails is not fetched again at every
pass of the mirror loop. After `n` failures in a row its interval waits `interval * 2^n`,
at most a day; "Update now" always fetches at once; a success or changed settings start the
count again. The clock is injected, nothing sleeps.
All data is fictional; the upstreams are local repositories."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host import upstream_fetch, upstream_git
from dmw.content.git_host.mirror_jobs import MAXIMUM_BACK_OFF_SECONDS, MirrorJobs
from dmw.content.git_host.model import FetchFailure
from dmw.content.public.git_host import MirrorIn
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.git_harness import GitHostHarness
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content.git_host.upstream_git import FetchLimits
    from dmw.content.public.git_host import UpstreamLease
    from dmw.kernel.data_volume import DataVolume
    from dmw.kernel.ids import CollectionId

pytestmark = pytest.mark.asyncio

INTERVAL = 60


class _Clock:
    def __init__(self) -> None:
        self.at = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.at

    def advance(self, seconds: int) -> None:
        self.at += timedelta(seconds=seconds)


class _Fetches:
    """Counts the fetches that began; each fails with `failure` while it is set."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.count = 0
        self.failure: FetchFailure | None = None
        real = upstream_git.fetch_into

        async def counted(
            quarantine: Path,
            remote: str,
            branches: Sequence[str],
            lease: UpstreamLease | None,
            limits: FetchLimits,
            *,
            volume: DataVolume,
        ) -> None:
            self.count += 1
            if self.failure is not None:
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    "A fictional failed fetch.",
                    details={"reason": self.failure.value},
                )
            await real(quarantine, remote, branches, lease, limits, volume=volume)

        monkeypatch.setattr(upstream_fetch, "fetch_into", counted)


class _Setup:
    def __init__(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        volume: DataVolume = ROOMY_DATA_VOLUME,
    ) -> None:
        self.harness = GitHostHarness(tmp_path, volume=volume)
        self.upstream = self.harness.upstream()
        self.upstream.commit("main", {"letters/1.txt": b"Fictional letter.\n"})
        self.clock = _Clock()

        async def answer(_source: CollectionId, _asked: frozenset[str]) -> None:
            return None

        self.jobs = MirrorJobs(self.harness.host, self.clock, answer)
        self.fetches = _Fetches(monkeypatch)
        self.source: CollectionId

    async def prepare(self) -> None:
        self.source = (
            await self.harness.host.create(
                project_id=ProjectId.generate(),
                kind=CollectionKind.SOURCE,
                name="Letters",
                actor=UserId.generate(),
            )
        ).collection_id
        await self.configure(INTERVAL)

    async def configure(self, interval: int) -> None:
        await self.harness.host.configure_mirror(
            self.source, MirrorIn(self.upstream.remote, ("main",), interval)
        )

    async def fetches_after(self, seconds: int) -> int:
        """Fetches one pass of the loop begins `seconds` after the last pass."""
        self.clock.advance(seconds)
        before = self.fetches.count
        await self.jobs.run_due()
        return self.fetches.count - before


async def test_a_failing_mirror_waits_twice_as_long_after_each_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _Setup(tmp_path, monkeypatch)
    await setup.prepare()
    setup.fetches.failure = FetchFailure.UNREACHABLE

    assert await setup.fetches_after(0) == 1  # never fetched: due at once
    assert setup.jobs.failure(setup.source) is FetchFailure.UNREACHABLE
    assert await setup.fetches_after(2 * INTERVAL - 1) == 0
    assert await setup.fetches_after(1) == 1  # 2 x interval after the first failure
    assert await setup.fetches_after(4 * INTERVAL - 1) == 0
    assert await setup.fetches_after(1) == 1  # 4 x interval after the second


async def test_a_success_starts_the_count_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _Setup(tmp_path, monkeypatch)
    await setup.prepare()
    setup.fetches.failure = FetchFailure.UNREACHABLE
    await setup.fetches_after(0)
    await setup.fetches_after(2 * INTERVAL)
    await setup.fetches_after(4 * INTERVAL)  # three failures in a row: next wait 8 x interval

    setup.fetches.failure = None
    assert await setup.fetches_after(8 * INTERVAL) == 1
    assert setup.jobs.failure(setup.source) is None
    assert await setup.harness.host.branch_head(setup.source, "main") is not None

    setup.fetches.failure = FetchFailure.UNREACHABLE
    assert await setup.fetches_after(INTERVAL) == 1  # fails again: counted from one
    assert await setup.fetches_after(2 * INTERVAL - 1) == 0
    assert await setup.fetches_after(1) == 1


async def test_update_now_fetches_a_backed_off_mirror_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _Setup(tmp_path, monkeypatch)
    await setup.prepare()
    setup.fetches.failure = FetchFailure.UNREACHABLE
    await setup.fetches_after(0)

    await setup.jobs.ask(setup.source)
    assert await setup.fetches_after(0) == 1


@pytest.mark.parametrize("failure", [FetchFailure.NOT_FOUND, FetchFailure.ACCESS_WITHDRAWN])
async def test_a_repository_that_looks_gone_backs_off_and_heals_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: FetchFailure
) -> None:
    # A host's passing 404 or 403 reads as gone: it backs off like any failure, at most a
    # day apart, and is never left alone for good (review P2).
    setup = _Setup(tmp_path, monkeypatch)
    await setup.prepare()
    setup.fetches.failure = failure
    for _ in range(20):  # far past the cap: 60 s * 2^20
        await setup.fetches_after(MAXIMUM_BACK_OFF_SECONDS)

    assert await setup.fetches_after(MAXIMUM_BACK_OFF_SECONDS - 1) == 0
    assert await setup.fetches_after(1) == 1

    await setup.configure(2 * INTERVAL)  # its settings changed: due by its interval again
    assert await setup.fetches_after(0) == 1
