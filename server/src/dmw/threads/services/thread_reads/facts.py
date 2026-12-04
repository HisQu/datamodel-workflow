"""What a Thread's overview and its live state both say of it now (`ThreadFacts`, W-22),
built once from the overview read, for the HTTP body and the live state alike."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.run_needs import run_needs_of
from dmw.threads.domain.status_projection import (
    Departure,
    OpenRun,
    ProjectedTurn,
    ThreadDetail,
    ThreadFacts,
    WaitingTool,
    projected_groups,
    step_details,
    thread_projection,
)
from dmw.threads.domain.thread_status import (
    StepDisplayState,
    turn_display_state,
    turn_wait_kinds,
)
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.preparation.wiring_facts import plan_revision

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.thread_status import TurnWait
    from dmw.threads.services.thread_reads.reads import ThreadOverview


def thread_facts(overview: ThreadOverview) -> ThreadFacts:
    loaded = overview.loaded
    view = loaded.view
    folded = loaded.status
    record = overview.open_turn
    state = record.state if record is not None else None
    waits = tuple(wait for turn in overview.waiting if (wait := turn.wait) is not None)
    open_turn = view.open_turn
    turn_states = {turn_id: found.state for turn_id, found in overview.open_records.items()}
    # From the open turn's request, also before its record is written (Sol r2).
    on_server = open_turn is not None and open_turn.runs_on_server
    steps = step_details(
        loaded.steps,
        folded,
        view,
        turn_states=turn_states,
        waits=waits,
        open_turn_on_server=on_server,
    )
    host_offline = folded.state is ThreadState.SAVED
    # The open turn waits for its own tool runs' approval too (C1-01).
    asked = frozenset() if open_turn is None else view.open_calls_of(open_turn.request_entry)

    def shown(turn_id: str) -> StepDisplayState:
        """An open turn's display state by C's one rule (D2-6), from its record and waits."""
        found = overview.open_records.get(turn_id)
        is_open = open_turn is not None and turn_id == open_turn.turn_id
        here = on_server if is_open else found is not None and found.runs_on_server
        return turn_display_state(
            found.state if found is not None else None,
            turn_wait_kinds(turn_id, waits, asked if is_open else ()),
            host_offline=host_offline and not here,
        )

    return ThreadFacts(
        state=view.state,
        host=view.host,
        attached_connector=view.attached_connector,
        connector_online=overview.connector_online,
        route_unavailable_because=overview.route_unavailable_because,
        title=view.title,
        settings=view.settings,
        bindings=view.bindings,
        departures=[
            Departure(workflow=item.workflow, after_step=item.after_step)
            for item in view.departures
        ],
        serves_participants=overview.serves_participants,
        needs=run_needs_of(view, loaded.outline),
        waiting_for_sender=list(overview.waiting_for_sender),
        kept_input_changes=list(view.kept_input_changes),
        latest_outcome=view.latest_outcome,
        projection=thread_projection(
            folded,
            revision=loaded.thread.revision,
            open_turn_state=state,
            waits=waits,
            open_turn_on_server=on_server,
            tools=_waiting_tools(loaded.path, waits),
        ),
        detail=ThreadDetail(
            open_turn=(
                ProjectedTurn(
                    turn_id=open_turn.turn_id,
                    turn_kind=open_turn.turn_kind,
                    executor=open_turn.executor,
                    runs_on_server=on_server,
                    step_key=open_turn.step_key,
                    request_entry=open_turn.request_entry,
                    requested_at=open_turn.requested_at,
                    state=state,
                    display_state=shown(open_turn.turn_id),
                )
                if open_turn is not None
                else None
            ),
            open_runs=[
                OpenRun(
                    turn_id=turn_id, request_entry=run.request_entry, display_state=shown(turn_id)
                )
                for turn_id, run in view.open_called_runs.items()
            ],
            steps=steps,
            groups=projected_groups(steps),
            run_to=view.run_to,
            run_skips={key: list(skips) for key, skips in overview.run_skips.items()},
            superseded_requests=sorted(view.superseded_requests),
            plan_revision=None if view.workflow is None else plan_revision(view, loaded.retried),
        ),
    )


def _waiting_tools(
    path: Sequence[ThreadEntry], waits: Sequence[TurnWait]
) -> dict[int, WaitingTool]:
    """The tool each waiting tool turn runs, from its request entry on the path."""
    wanted = {wait.request_entry for wait in waits}
    return {
        entry.number: WaitingTool(reference=payload.run.tool, name=payload.run.tool_name)
        for entry in path
        if entry.number in wanted and isinstance(payload := entry.payload, ToolTurnRequestedPayload)
    }
