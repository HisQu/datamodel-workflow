"""The background check of pinned upstream modules (design: Daniel's ontology loop, gap 4;
the Sol re-check of 89f69b369): what fails for one project stops only it, no log carries an
address's credentials, and a stopping server cancels a running check. Fakes stand for
modules A and B; fictional projects and addresses only."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.upstream_follows import follow_upstream_modules, run_upstream_follows_in_background
from dmw.content.term_alignment.upstream_imports import RequestedVersion
from dmw.kernel.data_volume import StorageLowError
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio

MARKER = "fictional-marker"
BROKEN = f"https://fictional-user:{MARKER}@example.invalid:notaport/a.git"
SOUND = "https://example.invalid/team/ontology"

type Proposal = Callable[[RequestedVersion, asyncio.Event | None], Awaitable[object]]


def _modules(
    projects: dict[ProjectId, tuple[RequestedVersion, Proposal]],
) -> tuple[AccountsModule, ContentModule]:
    """Module A listing `projects`, and module B whose pins follow each project's version and
    whose proposal does what its project says."""

    async def principal() -> object:
        return SimpleNamespace(user_id=UserId.generate())

    async def list_visible(_principal: object) -> list[object]:
        return [SimpleNamespace(id=project) for project in projects]

    async def find_project_content(_project: ProjectId) -> object:
        return object()

    async def latest_version(project: ProjectId) -> ProjectId:
        return project

    async def followed(project: ProjectId) -> tuple[RequestedVersion, ...]:
        return (projects[project][0],)

    async def proposed_update(
        project: ProjectId,
        _version: object,
        version: RequestedVersion,
        *,
        actor: UserId,
        stop: asyncio.Event | None = None,
    ) -> object:
        del actor
        return await projects[project][1](version, stop)

    accounts = SimpleNamespace(
        installation=SimpleNamespace(principal=principal),
        projects=SimpleNamespace(list_visible=list_visible),
    )
    content = SimpleNamespace(
        project_content=SimpleNamespace(
            find_project_content=find_project_content, latest_version=latest_version
        ),
        upstream_imports=SimpleNamespace(followed=followed, proposed_update=proposed_update),
    )
    return cast("AccountsModule", accounts), cast("ContentModule", content)


async def test_a_failing_project_stops_only_itself_and_no_log_names_a_credential(
    caplog: pytest.LogCaptureFixture,
) -> None:
    proposal = SimpleNamespace(record=SimpleNamespace(change_set_id="fictional-change-set"))

    async def parser_refuses(version: RequestedVersion, _stop: asyncio.Event | None) -> object:
        message = f"Port could not be cast to integer value in {version.repository}"
        raise ValueError(message)

    async def proposes(_version: RequestedVersion, _stop: asyncio.Event | None) -> object:
        return proposal

    accounts, content = _modules(
        {
            ProjectId.generate(): (RequestedVersion(BROKEN, "main"), parser_refuses),
            ProjectId.generate(): (RequestedVersion(SOUND, "main"), proposes),
        }
    )

    with caplog.at_level(logging.INFO, logger="dmw.api.upstream_follows"):
        proposed = await follow_upstream_modules(accounts, content)

    assert [cast("object", view) for view in proposed] == [proposal], (
        "the next project is still checked"
    )
    assert any(record.levelno == logging.WARNING for record in caplog.records)
    logged = " ".join(f"{record.getMessage()} {vars(record)}" for record in caplog.records)
    assert MARKER not in logged, "no credential, message or traceback of the address"


async def test_repositories_without_room_are_told_in_one_line_for_the_whole_check(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Spec: accounts.md SU-1: while the disk stays low each check says so once, not once for
    # each repository, and a repository that fails for another reason still has its own line.
    async def no_room(_version: RequestedVersion, _stop: asyncio.Event | None) -> object:
        raise StorageLowError(-1)

    async def gone(_version: RequestedVersion, _stop: asyncio.Event | None) -> object:
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional.", details={"reason": "not_found"}
        )

    accounts, content = _modules(
        {
            ProjectId.generate(): (RequestedVersion(SOUND, "main"), proposal)
            for proposal in (no_room, gone, no_room, no_room)
        }
    )

    with caplog.at_level(logging.INFO, logger="dmw.api.upstream_follows"):
        for _ in range(2):
            assert await follow_upstream_modules(accounts, content) == ()

    assert {record.levelno for record in caplog.records} == {logging.WARNING}
    lines = [vars(record)["dmw_fields"] for record in caplog.records]
    assert [(line["error_code"], line.get("repositories")) for line in lines] == [
        ("dependency_unavailable", None),
        ("storage_low", 3),
    ] * 2


async def test_a_stopping_server_cancels_a_running_check() -> None:
    reading = asyncio.Event()
    cancelled = asyncio.Event()

    given: list[asyncio.Event | None] = []

    async def reads_until_cancelled(
        _version: RequestedVersion, stop: asyncio.Event | None
    ) -> object:
        given.append(stop)
        reading.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise
        return None

    accounts, content = _modules(
        {ProjectId.generate(): (RequestedVersion(SOUND, "main"), reads_until_cancelled)}
    )
    stop = asyncio.Event()
    loop = asyncio.create_task(
        run_upstream_follows_in_background(accounts, content, stop, interval_seconds=1)
    )

    await asyncio.wait_for(reading.wait(), timeout=10)
    stop.set()
    await asyncio.wait_for(loop, timeout=10)

    assert cancelled.is_set(), "the read was cancelled, not waited out"
    assert given == [stop], "the read is given the server's stop, so it starts no `git` after it"
