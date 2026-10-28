"""BA14-02: a person's last host is read at the entry that chose it, not from the Thread as it
is when the entry is noticed. Observations may arrive after later entries (another request's
detach or hand-off); the record still names the host, connector, route and profile of that
entry's own place in the log. Pure, over a fictional log and fakes of its storage."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.ids import ConnectorId, HostOfferId, ProjectId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.entries import (
    HostChangedPayload,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
)
from dmw.threads.domain.path_view import fold_path
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.persistence.last_hosts import LastHost
from dmw.threads.protocol.capabilities import CapabilityReport
from dmw.threads.services.thread_actions.last_hosts import LastHostRecorder
from tests.threads.fictional_threads import capability_report
from tests.threads.log_builder import CONNECTOR, HOST, OTHER, LogBuilder, settings

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import UserId
    from dmw.threads.services.dependencies import ServiceContext

TAKERS_PC = ConnectorId.generate()


def _detached(log: LogBuilder) -> int:
    payload = HostingChangedPayload(
        kind="hosting_changed",
        change=HostingChange.SAVED,
        connector_id=None,
        reason=HostingReason.DETACHED,
    )
    return log.appended(payload)


def _handed_to_other(log: LogBuilder) -> int:
    payload = HostChangedPayload(
        kind="host_changed",
        from_user=str(HOST),
        to_user=str(OTHER),
        connector_id=str(TAKERS_PC),
        offer_id=str(HostOfferId.generate()),
    )
    return log.appended(payload)


async def _recorded(
    log: LogBuilder,
    number: int,
    pcs: list[tuple[UserId, ConnectorId]] | None = None,
    without_llms: ConnectorId | None = None,
) -> list[tuple[UserId, LastHost, ThreadEntryRef | None]]:
    """What the recorder writes as the last LLM when entry `number` is noticed, with the whole
    log written; the last PCs it writes go to `pcs`. Every PC reports the fictional agent,
    but `without_llms` none."""
    saved: list[tuple[UserId, LastHost, ThreadEntryRef | None]] = []

    async def find_entry(thread_id: object, entry_number: int) -> object:
        del thread_id
        entry = log.entries[entry_number - 1]
        return SimpleNamespace(entry=lambda: entry, at=entry.at)

    async def find_thread(thread_id: object) -> object:
        del thread_id
        return SimpleNamespace(first_own_number=1)

    async def read_path(thread: object, *, limit: int) -> list[object]:
        del thread
        return list(log.entries[:limit])

    async def path_outline(entries: object) -> None:
        del entries

    async def load(thread_id: object) -> object:
        """The Thread as it is now, with every later entry: not what the record may use."""
        del thread_id
        return SimpleNamespace(view=fold_path(log.entries, None, first_own_number=1))

    async def save(
        user_id: UserId, last: LastHost, *, at: datetime, entry: ThreadEntryRef | None = None
    ) -> None:
        del at
        saved.append((user_id, last, entry))

    async def save_pc(
        user_id: UserId, connector_id: ConnectorId, *, at: datetime, entry: ThreadEntryRef
    ) -> None:
        del at, entry
        if pcs is not None:
            pcs.append((user_id, connector_id))

    async def find_report(connector_id: ConnectorId) -> object:
        report = capability_report()
        if connector_id == without_llms:
            report = {**report, "agents": [], "api_routes": []}
        return SimpleNamespace(capability_report=lambda: CapabilityReport.model_validate(report))

    context = SimpleNamespace(
        storage=SimpleNamespace(
            reports=SimpleNamespace(find=find_report),
            entries=SimpleNamespace(find=find_entry),
            threads=SimpleNamespace(find=find_thread),
            last_hosts=SimpleNamespace(save=save, save_pc=save_pc),
        ),
        log=SimpleNamespace(read_path=read_path),
        outlines=SimpleNamespace(path_outline=path_outline),
        runner=SimpleNamespace(load=load),
    )
    recorder = LastHostRecorder(cast("ServiceContext", context))
    await recorder.on_entry_appended(
        ThreadEntryAppended(thread_id=log.thread_id, project_id=ProjectId.generate(), number=number)
    )
    return saved


def _hosts(log: LogBuilder, number: int, host: UserId, connector: ConnectorId) -> list[object]:
    route = settings().route
    assert route is not None
    entry = ThreadEntryRef(thread_id=log.thread_id, entry_number=number)
    last = LastHost(connector_id=connector, route=route, permission_profile="dmw_tools_only")
    return [(host, last, entry)]


@pytest.mark.asyncio
async def test_a_going_live_noticed_after_a_later_detach_is_still_the_last_host() -> None:
    log = LogBuilder().started(workflow=False).attached()
    attached = len(log.entries)
    _detached(log)

    assert await _recorded(log, attached) == _hosts(log, attached, HOST, CONNECTOR)


@pytest.mark.asyncio
async def test_a_settings_change_noticed_after_a_hand_off_is_the_old_hosts_choice() -> None:
    log = LogBuilder().started(workflow=False).attached()
    changed = log.settings_changed()
    handed = _handed_to_other(log)

    assert await _recorded(log, changed) == _hosts(log, changed, HOST, CONNECTOR)
    assert await _recorded(log, handed) == _hosts(log, handed, OTHER, TAKERS_PC)


@pytest.mark.asyncio
async def test_a_saved_thread_or_a_connector_that_came_back_records_nothing() -> None:
    log = LogBuilder().started(workflow=False)
    changed_while_saved = log.settings_changed()
    returned = log.appended(
        HostingChangedPayload(
            kind="hosting_changed",
            change=HostingChange.WENT_LIVE,
            connector_id=str(CONNECTOR),
            reason=HostingReason.CONNECTOR_RETURNED,
        ),
        by_system=True,
    )

    assert await _recorded(log, changed_while_saved) == []
    assert await _recorded(log, returned) == []


@pytest.mark.asyncio
async def test_a_run_without_an_llm_is_the_last_pc_and_leaves_the_last_llm() -> None:
    """Sol R3 S3: the PC on every go-live; the LLM only with a route, so a run without one
    erases none the person ran before."""
    with_route = LogBuilder().started(workflow=False).attached()
    without_route = LogBuilder().started(
        workflow=False, thread_settings=settings().model_copy(update={"route": None})
    )
    without_route.attached()
    pcs: list[tuple[UserId, ConnectorId]] = []

    recorded = await _recorded(with_route, len(with_route.entries), pcs)
    assert recorded == _hosts(with_route, len(with_route.entries), HOST, CONNECTOR)
    assert await _recorded(without_route, len(without_route.entries), pcs) == []
    assert pcs == [(HOST, CONNECTOR), (HOST, CONNECTOR)]


@pytest.mark.asyncio
async def test_a_pc_without_the_threads_kept_route_is_the_last_pc_but_not_the_last_llm() -> None:
    """Sol narrow S10: a Thread whose agent steps are done keeps its route as its setting and
    goes live on a PC without that LLM; that PC is the last PC, and the last LLM stays the
    one the person ran."""
    log = LogBuilder().started(workflow=False).attached()
    pcs: list[tuple[UserId, ConnectorId]] = []

    assert await _recorded(log, len(log.entries), pcs, without_llms=CONNECTOR) == []
    assert pcs == [(HOST, CONNECTOR)]
