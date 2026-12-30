"""What a check stores once its change set closed (#329, content.md D-13): a check run and a
conflict check are stored only while their change set is open. A request is refused, a
write's or a resume's check returns no run, and nothing is stored, whoever started the check.
Fictional content only."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.mcp.tools.outputs import RunChecks, RunChecksInput
from dmw.content.public.process import ValueKind
from dmw.content.public.project import CheckStart
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets import check_runs
from dmw.content.services.change_sets.head_checks import (
    ChangeSetClosedError,
    HeadCheckFlights,
    store_while_open,
)
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.threads.preparation.step_catalogue.catalogue import CHECKED_CHANGE_SET_INPUT
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.check_tool import check_outputs
from tests.content.reviews.test_reviews import PROPOSER, _error_code
from tests.content.reviews.test_unchecked_head_merge import (
    _close,
    _recorded_joins,
    _refusal,
    _unchecked_change_set,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content import ContentModule
    from dmw.content.public.project import CheckRun
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from tests.content.in_memory_records import InMemoryContentRecords


class _Stopped(BaseException):
    """The server stopped between two writes."""


async def _stop(*_args: object, **_kwargs: object) -> None:
    raise _Stopped


@pytest.mark.asyncio
@pytest.mark.parametrize("merged", [False, True], ids=["scrap", "merge"])
@pytest.mark.parametrize("start", list(CheckStart))
async def test_a_check_that_ends_after_its_change_set_closed_stores_nothing(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
    start: CheckStart,
    *,
    merged: bool,
) -> None:
    """#329: each start read the change set open, then a scrap or merge lands before the check
    stores: a request is refused, a write's or a resume's check returns no run, nothing is
    stored. Stand-ins: the close runs as the check starts (`_recorded_joins`), for a long check;
    a stop before the conflict check leaves the head a merge needs half checked."""
    changes = content_module.project_change_sets
    unchecked, module = await _unchecked_change_set(content_module)
    change_set, head = unchecked.record.change_set_id, unchecked.diff.head
    if merged:
        with monkeypatch.context() as stopped:
            stopped.setattr(ProjectChangeSetService, "_run_conflict_check", _stop)
            with pytest.raises(_Stopped):
                await changes.run_checks(change_set)
    before = await content_records.check_runs.latest_for(change_set, head)
    _recorded_joins(
        monkeypatch, meanwhile=lambda _: _close(content_module, unchecked, module, before)
    )

    checking = changes.run_checks(change_set, start)

    if start is CheckStart.REQUESTED or (start is CheckStart.REVIEW_OPEN and not merged):
        assert await _error_code(checking) is ErrorCode.CONTENT_VERSION_CONFLICT
    elif start is CheckStart.REVIEW_OPEN:  # the page's start takes the head's stored run
        assert await checking == before
    else:
        assert await checking is None
    assert await content_records.check_runs.latest_for(change_set, head) == before
    assert await content_records.conflict_checks.latest_for(change_set, head) is None
    closed = (await changes.change_set_view(change_set)).record.state
    assert closed is (ChangeSetState.MERGED if merged else ChangeSetState.SCRAPPED)


@pytest.mark.asyncio
@pytest.mark.parametrize("closed", [False, True], ids=["open", "closed"])
async def test_a_writes_check_that_ends_in_another_version_conflict_still_fails(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch, *, closed: bool
) -> None:
    """#329: only the store's refusal (`ChangeSetClosedError`) makes a write's check return no run;
    another version conflict fails, also once the change set closed. A double raises it in the
    conflict check, as the term candidates' refresh does when another curator moved one."""
    unchecked, module = await _unchecked_change_set(content_module)

    async def conflicting(*_args: object, **_kwargs: object) -> None:
        if closed:
            await _close(content_module, unchecked, module, None)
        raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "A fictional conflict.")

    monkeypatch.setattr(ProjectChangeSetService, "_run_conflict_check", conflicting)
    checking = content_module.project_change_sets.run_checks(unchecked.record.change_set_id)
    assert await _error_code(checking) is ErrorCode.CONTENT_VERSION_CONFLICT


@pytest.mark.asyncio
@pytest.mark.parametrize("mcp", [False, True], ids=["builtin-run-checks", "mcp-run-checks"])
async def test_an_agents_check_of_a_scrapped_change_set_is_refused_and_stores_nothing(
    content_module: ContentModule, *, mcp: bool
) -> None:
    """An agent's check is a request (`CheckStart.REQUESTED`), refused once its change set is
    closed, through `builtin:run_checks@1` and the MCP tool alike (#329). Real path; the turn's
    request and the tool's context are plain stand-ins that carry only what each tool reads."""
    unchecked, module = await _unchecked_change_set(content_module)
    change_set = unchecked.record.change_set_id
    await _close(content_module, unchecked, module, None)
    named: dict[str, JsonValue] = {"change_set_id": str(change_set)}
    checking: Awaitable[object]
    if mcp:
        thread = SimpleNamespace(thread=SimpleNamespace(project_id=unchecked.project_id))
        context = SimpleNamespace(content=content_module, loaded=thread)
        checking = RunChecks().run(
            cast("ToolContext", context), RunChecksInput(change_set_id=str(change_set))
        )
    else:
        value = ToolValue(kind=ValueKind.CHANGE_SET, value=named, digest=tool_value_digest(named))
        request = SimpleNamespace(run=SimpleNamespace(inputs={CHECKED_CHANGE_SET_INPUT: value}))
        checking = check_outputs(
            content_module,
            cast("ToolTurnRequestedPayload", request),
            project_id=unchecked.project_id,
        )

    assert await _error_code(checking) is ErrorCode.CONTENT_VERSION_CONFLICT
    assert (await content_module.project_change_sets.change_set_view(change_set)).check_run is None


@pytest.mark.asyncio
async def test_a_check_that_ends_after_an_erasure_stores_no_orphan_run(
    content_records: InMemoryContentRecords,
) -> None:
    """A run proposal's erasure deletes a scrapped change set's record last, so a check that
    ends after it finds none: refused as closed. Stand-in: a change set ID with no record."""
    stored: list[bool] = []

    async def store() -> None:
        stored.append(True)

    context = cast("ContentContext", SimpleNamespace(records=content_records))
    refused = store_while_open(context, ChangeSetId.generate(), store)
    assert await _error_code(refused) is ErrorCode.CONTENT_VERSION_CONFLICT
    assert stored == []


@pytest.mark.asyncio
async def test_a_request_that_joined_a_writes_check_is_refused_as_before_when_a_scrap_lands(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#329: a scrap lands while a write's check runs and a request joined it; a reopen
    follows the store's refusal. The write's check returns no run, the request is refused as
    a person is told today, nothing is stored. Stand-in: the check held at its store."""
    changes = content_module.project_change_sets
    unchecked, module = await _unchecked_change_set(content_module)
    change_set, head = unchecked.record.change_set_id, unchecked.diff.head
    held, joined, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
    join = HeadCheckFlights.join

    async def held_store(
        context: ContentContext, change_set_id: ChangeSetId, store: Callable[[], Awaitable[None]]
    ) -> None:
        held.set()
        await release.wait()
        try:
            await store_while_open(context, change_set_id, store)
        except ChangeSetClosedError:
            await content_module.change_sets.reopen_change_set(
                change_set, actor=PROPOSER, reason="Needed after all."
            )
            raise

    async def joining(
        flights: HeadCheckFlights,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        run: Callable[[], Awaitable[CheckRun]],
        stored: Callable[[], Awaitable[CheckRun | None]] | None,
    ) -> CheckRun:
        if held.is_set():  # the request joins the write's flight
            joined.set()
        return await join(flights, change_set_id, head, run, stored)

    monkeypatch.setattr(check_runs, "store_while_open", held_store)
    monkeypatch.setattr(HeadCheckFlights, "join", joining)
    written = asyncio.create_task(changes.run_checks(change_set))
    await held.wait()
    requested = asyncio.create_task(changes.run_checks(change_set, CheckStart.REQUESTED))
    await joined.wait()
    await _close(content_module, unchecked, module, None)
    release.set()

    assert await written is None
    refusal = await _refusal(requested)
    assert refusal.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert refusal.message == "A merged or scrapped change set is not checked again."
    assert await content_records.check_runs.latest_for(change_set, head) is None
    assert (await changes.change_set_view(change_set)).record.state is ChangeSetState.OPEN
