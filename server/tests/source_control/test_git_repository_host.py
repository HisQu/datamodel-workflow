"""The Git adapter of the `RepositoryHost` port passes the shared conformance checks, and a
few checks that are about Git only."""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import RefOrigin
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.content.versioning.repository_layout import repository_directory
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.contract import CONTRACT_CHECKS
from tests.source_control.git_harness import GitHostHarness, commit_files

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.domain.collections import CollectionRecord
    from dmw.kernel.refs import GitObjectId

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize("check_name", sorted(CONTRACT_CHECKS))
async def test_conformance(check_name: str, tmp_path: Path) -> None:
    await CONTRACT_CHECKS[check_name](GitHostHarness(tmp_path))


async def _source(harness: GitHostHarness) -> CollectionRecord:
    return await harness.host.create(
        project_id=ProjectId.generate(),
        kind=CollectionKind.SOURCE,
        name="Register",
        actor=UserId.generate(),
    )


def _move_main_silently(tmp_path: Path, source: CollectionRecord) -> GitObjectId:
    """A store without the observer moves `main`, as if the server stopped before the event."""
    from tests.content.support import version_store_provider  # noqa: PLC0415

    silent = version_store_provider(tmp_path / "hosted").open(source.collection_id)
    commit = commit_files(silent, None, {"a.txt": b"1\n"})
    silent.update_references([ReferenceUpdate(ReferenceName("refs/heads/main"), None, commit)])
    return commit


async def test_a_movement_the_server_lost_is_recorded_from_the_refs(tmp_path: Path) -> None:
    """SC-29: stopping between a ref moving and its event leaves no lost movement."""
    harness = GitHostHarness(tmp_path)
    source = await _source(harness)
    commit = _move_main_silently(tmp_path, source)

    events = await harness.host.events_after(source.collection_id, 0, 100)

    assert [(e.ref, e.old, e.new, e.origin) for e in events] == [
        ("refs/heads/main", None, commit, RefOrigin.RECONCILE)
    ]
    assert await harness.host.events_after(source.collection_id, 0, 100) == events


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="Only libgit2 on Windows cannot read a ref whose path passes MAX_PATH.",
)
async def test_an_unreadable_ref_records_no_deletion_and_keeps_events_deliverable(
    tmp_path: Path,
) -> None:
    harness = GitHostHarness(tmp_path)
    source = await _source(harness)
    commit = _move_main_silently(tmp_path, source)
    events = await harness.host.events_after(source.collection_id, 0, 100)
    # Sorted before `main`: libgit2's listing stops at it and leaves `main` out.
    _write_with_git(
        repository_directory(tmp_path / "hosted", source.collection_id),
        "refs/heads/long/" + "/".join(["x" * 40] * 6),
        commit,
    )

    assert await harness.host.events_after(source.collection_id, 0, 100) == events


def _write_with_git(directory: Path, reference: str, commit: GitObjectId) -> None:
    """Write a ref as Git for Windows does with `core.longpaths`, past libgit2's limit."""
    git = shutil.which("git")
    assert git is not None, "Git for Windows writes the long ref"
    subprocess.run(  # noqa: S603 - fixed arguments, fictional data
        [git, "-c", "core.longpaths=true", "update-ref", reference, str(commit)],
        cwd=directory,
        check=True,
    )
