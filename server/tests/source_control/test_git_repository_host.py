"""The Git adapter of the `RepositoryHost` port passes the shared conformance checks, and a
few checks that are about Git only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import RefOrigin
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.contract import CONTRACT_CHECKS
from tests.source_control.git_harness import GitHostHarness, commit_files

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize("check_name", sorted(CONTRACT_CHECKS))
async def test_conformance(check_name: str, tmp_path: Path) -> None:
    await CONTRACT_CHECKS[check_name](GitHostHarness(tmp_path))


async def test_a_movement_the_server_lost_is_recorded_from_the_refs(tmp_path: Path) -> None:
    """SC-29: stopping between a ref moving and its event leaves no lost movement."""
    harness = GitHostHarness(tmp_path)
    source = await harness.host.create(
        project_id=ProjectId.generate(),
        kind=CollectionKind.SOURCE,
        name="Register",
        actor=UserId.generate(),
    )
    # A store without the observer moves a ref, as if the server stopped before the event.
    from tests.content.support import version_store_provider  # noqa: PLC0415

    silent = version_store_provider(tmp_path / "hosted").open(source.collection_id)
    commit = commit_files(silent, None, {"a.txt": b"1\n"})
    silent.update_references([ReferenceUpdate(ReferenceName("refs/heads/main"), None, commit)])

    events = await harness.host.events_after(source.collection_id, 0, 100)

    assert [(e.ref, e.old, e.new, e.origin) for e in events] == [
        ("refs/heads/main", None, commit, RefOrigin.RECONCILE)
    ]
    assert await harness.host.events_after(source.collection_id, 0, 100) == events
