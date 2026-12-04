"""One read of an upstream at one branch, tag or commit, kept by no source (open work E3):
it hands the commit the ref named and the asked files there to what keeps them, checks the
ref as a mirror's branch, and leaves nothing behind. All data is fictional; the upstream is a
local repository."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.git_host.upstream_reads import (
    READS_DIRECTORY_NAME,
    UpstreamFiles,
    UpstreamReads,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
from tests.source_control.git_harness import TEST_FETCH_LIMITS, GitUpstream

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()


def _reads(root: Path) -> UpstreamReads:
    return UpstreamReads(
        repositories_root=root,
        limits=TEST_FETCH_LIMITS,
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
