"""A head no check ran on never merges (reviews.md R-3, content.md D-13): a merge asked on it
starts its checks and says they run, and it is then judged on what they find. Fictional content
only."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.mcp.tools.outputs import RunChecks, RunChecksInput
from dmw.content.public.process import ValueKind
from dmw.content.public.project import (
    CheckStart,
    ItemLocation,
    ProjectItemKind,
    ReplaceItem,
    requested_run,
)
from dmw.content.public.reviews import (
    AcknowledgementRequest,
    ReviewDecisionKind,
    review_actions,
)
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
from tests.content.conflicts.test_conflict_check import CORE, _core, _merged_base
from tests.content.reviews.test_reviews import MODEL_CURATOR, PROPOSER, _error_code
from tests.support import admit_any_pins, in_a_strict_team

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, CheckRun
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from tests.content.in_memory_records import InMemoryContentRecords


@pytest.mark.asyncio
async def test_a_merge_on_an_unchecked_head_starts_its_checks_and_never_merges_it_unread(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-3 and D-13: a head no check ran on cannot show it is consistent, so no
    acknowledgement merges it. The merge and a Thread's merge admission each start its checks
    and say they run (rule.dmw-product-defaults: a person who may merge is never stuck on a
    bare refusal); once they ran, the merge is judged on what they find. Fictional: a monk who
    is also a monastery, committed where the write's checks did not run."""
    reviews, changes = content_module.reviews, content_module.project_change_sets
    project, core = await _merged_base(content_module)
    disjoint = CORE + "ex:Monk owl:disjointWith ex:Monastery .\n"
    view = await changes.propose_change_set(
        project_id=project,
        title="Monks are no monasteries",
        edits=[ReplaceItem(item_id=core, content=_core(disjoint))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    change_set = view.record.change_set_id
    unchecked = await changes.commit_item_edits(
        change_set,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(
                item_id=core, content=_core(disjoint + "ex:gerold a ex:Monk , ex:Monastery .\n")
            )
        ],
        actor=PROPOSER,
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    assert unchecked.check_run is None
    module = ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core)

    def merging(acknowledgement: AcknowledgementRequest, *, admission: bool = False) -> object:
        decide = reviews.merge_admission if admission else reviews.merge
        return decide(
            change_set,
            reviewed_head=unchecked.diff.head,
            covered_items=frozenset({module}),
            acknowledgement=acknowledgement,
            reason="Approved.",
            actor=MODEL_CURATOR,
            second_reviewer_required=in_a_strict_team,
        )

    unseen = AcknowledgementRequest(
        check_run_id=None, conflict_check_id=None, note="No checks ran; merging anyway."
    )
    started: list[tuple[ChangeSetId, GitObjectId]] = []
    start = HeadCheckFlights.start_unawaited

    def recorded(
        flights: HeadCheckFlights, change_set_id: ChangeSetId, head: GitObjectId
    ) -> object:
        started.append((change_set_id, head))
        return start(flights, change_set_id, head)

    monkeypatch.setattr(HeadCheckFlights, "start_unawaited", recorded)
    refused = await _refusal(merging(unseen))
    admitted = await _refusal(merging(unseen, admission=True))

    for refusal in (refused, admitted):
        assert refusal.code is ErrorCode.MERGE_BLOCKED_UNCHECKED
        assert refusal.details["reason"] == "checks_running"
    assert started == [(change_set, unchecked.diff.head)] * 2
    # Joined or run anew, the head is checked before the merge is judged again.
    ran = requested_run(await changes.run_checks(change_set, CheckStart.REQUESTED))
    checked = await reviews.review_view(
        change_set,
        caller_covered=frozenset({module}),
        second_reviewer_required=in_a_strict_team,
    )
    assert checked.change_set.check_run is not None
    assert checked.change_set.check_run.check_run_id == ran.check_run_id
    assert checked.change_set.record.state is ChangeSetState.OPEN
    acknowledged = AcknowledgementRequest(
        check_run_id=checked.change_set.check_run.check_run_id,
        conflict_check_id=(
            checked.conflict_check.conflict_check_id if checked.conflict_check else None
        ),
        note="Merging anyway.",
    )
    blocked = await _error_code(merging(acknowledged))
    assert blocked is ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY


async def _refusal(work: object) -> DmwError:
    with pytest.raises(DmwError) as raised:
        await work  # type: ignore[misc]
    return raised.value


async def _unchecked_change_set(
    content_module: ContentModule,
) -> tuple[ChangeSetView, ItemLocation]:
    """A change set whose newest head no check ran on, and its module."""
    changes = content_module.project_change_sets
    project, core = await _merged_base(content_module)
    view = await changes.propose_change_set(
        project_id=project,
        title="Granges of a fictional abbey",
        edits=[ReplaceItem(item_id=core, content=_core(CORE + "ex:Grange a owl:Class .\n"))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    unchecked = await changes.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[ReplaceItem(item_id=core, content=_core(CORE + "ex:Barn a owl:Class .\n"))],
        actor=PROPOSER,
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    assert unchecked.check_run is None
    return unchecked, ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core)


@pytest.mark.asyncio
async def test_the_review_pages_own_check_runs_a_head_once(content_module: ContentModule) -> None:
    """The orchestrator's decision of 8 Dec: the review page starts the check of an unchecked
    head by itself, so two people opening it at once, and anyone opening it later, share one
    run; a person's "Check this version" still runs again."""
    changes = content_module.project_change_sets
    unchecked, _ = await _unchecked_change_set(content_module)
    change_set = unchecked.record.change_set_id

    first, second = map(
        requested_run,
        await asyncio.gather(
            changes.run_checks(change_set, CheckStart.REVIEW_OPEN),
            changes.run_checks(change_set, CheckStart.REVIEW_OPEN),
        ),
    )
    later = requested_run(await changes.run_checks(change_set, CheckStart.REVIEW_OPEN))
    asked = requested_run(await changes.run_checks(change_set, CheckStart.REQUESTED))

    assert first.check_run_id == second.check_run_id == later.check_run_id
    assert asked.check_run_id != first.check_run_id


def _recorded_joins(
    monkeypatch: pytest.MonkeyPatch,
    meanwhile: Callable[[GitObjectId], Awaitable[None]] | None = None,
) -> list[GitObjectId]:
    """The heads every check joins its flight for, from now on; `meanwhile` runs before the
    first one's check, as a commit landing while it starts."""
    joined: list[GitObjectId] = []
    join = HeadCheckFlights.join

    async def recorded(
        flights: HeadCheckFlights,
        change_set_id: ChangeSetId,
        head: GitObjectId,
        run: Callable[[], Awaitable[CheckRun]],
        stored: Callable[[], Awaitable[CheckRun | None]] | None,
    ) -> CheckRun:
        joined.append(head)
        if meanwhile is not None and len(joined) == 1:
            await meanwhile(head)
        return await join(flights, change_set_id, head, run, stored)

    monkeypatch.setattr(HeadCheckFlights, "join", recorded)
    return joined


@pytest.mark.asyncio
async def test_a_writes_own_check_joins_the_flight_of_the_head_it_left(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r1: a commit's own check goes through the head's one flight, so the review page's
    start on that head joins it instead of running a second."""
    unchecked, module = await _unchecked_change_set(content_module)
    joined = _recorded_joins(monkeypatch)

    view = await content_module.project_change_sets.commit_item_edits(
        unchecked.record.change_set_id,
        expected_head=unchecked.diff.head,
        edits=[
            ReplaceItem(item_id=module.item_id, content=_core(CORE + "ex:Byre a owl:Class .\n"))
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    assert joined == [view.diff.head]
    assert view.check_run is not None
    assert view.check_run.version.commit == view.diff.head


@pytest.mark.asyncio
async def test_a_check_runs_on_the_head_it_started_for_while_a_commit_lands(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r1: the head is resolved once, so a commit landing while the page's check starts
    never makes it store a run of the newer head as the one it was started for."""
    changes = content_module.project_change_sets
    unchecked, module = await _unchecked_change_set(content_module)
    change_set = unchecked.record.change_set_id

    async def commit_on(head: GitObjectId) -> None:
        edit = ReplaceItem(item_id=module.item_id, content=_core(CORE + "ex:Byre a owl:Class .\n"))
        await changes.commit_item_edits(
            change_set,
            expected_head=head,
            edits=[edit],
            actor=PROPOSER,
            run_checks=False,
            admit_pins=admit_any_pins,
        )

    joined = _recorded_joins(monkeypatch, meanwhile=commit_on)
    run = requested_run(await changes.run_checks(change_set, CheckStart.REVIEW_OPEN))
    moved = await changes.change_set_view(change_set)

    assert joined == [unchecked.diff.head]
    assert moved.diff.head != unchecked.diff.head
    assert run.version.commit == unchecked.diff.head


@pytest.mark.asyncio
async def test_a_scrapped_change_set_is_not_checked_again_on_request(
    content_module: ContentModule,
) -> None:
    """Its findings stay as they were when it closed: module B offers no re-check, and a
    request is refused, the page's own start and the conflict check included. A write's own
    check, which a scrap can overtake between the write and its check, stores nothing and
    returns no run (#329); the write stands and its command does not fail after it."""
    changes = content_module.project_change_sets
    unchecked, module = await _unchecked_change_set(content_module)
    change_set = unchecked.record.change_set_id
    await _close(content_module, unchecked, module, None)
    review = await content_module.reviews.review_view(
        change_set,
        caller_covered=frozenset({module}),
        caller=MODEL_CURATOR,
        second_reviewer_required=in_a_strict_team,
    )
    actions = review_actions(review, may_propose=True, may_comment=True, answering=None)
    offered = next(action for action in actions if action.action == "rerun_conflict_check")

    assert offered.refusal == "change_set_state"
    for start in (CheckStart.REVIEW_OPEN, CheckStart.REQUESTED):
        refused = changes.run_checks(change_set, start)
        assert await _error_code(refused) is ErrorCode.CONTENT_VERSION_CONFLICT
    assert await _error_code(changes.run_conflict_check(change_set)) is (
        ErrorCode.CONTENT_VERSION_CONFLICT
    )
    assert await changes.run_checks(change_set) is None
    assert (await changes.change_set_view(change_set)).check_run is None


async def _close(
    content: ContentModule, view: ChangeSetView, module: ItemLocation, merge_on: CheckRun | None
) -> None:
    """Scrap the change set, or merge it on the run `merge_on`, acknowledging its findings."""
    change_set, head, covered = view.record.change_set_id, view.diff.head, frozenset({module})
    if merge_on is None:
        await content.reviews.decide(
            change_set,
            kind=ReviewDecisionKind.SCRAP,
            reviewed_head=head,
            covered_items=covered,
            comment="Not needed.",
            actor=MODEL_CURATOR,
            second_reviewer_required=in_a_strict_team,
        )
        return
    await content.reviews.merge(
        change_set,
        reviewed_head=head,
        covered_items=covered,
        acknowledgement=AcknowledgementRequest(
            check_run_id=merge_on.check_run_id, conflict_check_id=None, note="Merging anyway."
        ),
        reason="Approved.",
        actor=MODEL_CURATOR,
        second_reviewer_required=in_a_strict_team,
    )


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
        checking = check_outputs(content_module, cast("ToolTurnRequestedPayload", request))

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
