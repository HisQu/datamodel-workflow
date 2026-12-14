"""Rules the fold applies: hosting changes as Thread events, and state machine steps that
turn an illegal transition into a log defect (threads.md T-7)."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.entries import HostingChange, HostingReason
from dmw.threads.domain.lifecycles import (
    STEP_PROGRESS_STATE_MACHINE,
    THREAD_STATE_MACHINE,
    StepProgressEvent,
    StepProgressState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import ToolValueOutput, TurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventPayload
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.threads.domain.entries import HostChangedPayload, HostingChangedPayload, ThreadEntry
    from dmw.threads.domain.host_change_format import CarriesSettings
    from dmw.threads.domain.path_types import OpenHumanStep, OpenTurn, StepProgress
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.domain.turn_entries import StructuredOutput, TurnFinishedPayload
    from dmw.threads.domain.workflow_event_entries import RunValues

HOSTING_EVENTS: Final = {
    (HostingChange.WENT_LIVE, HostingReason.ATTACHED): ThreadEvent.ATTACH,
    (HostingChange.WENT_LIVE, HostingReason.CONNECTOR_RETURNED): ThreadEvent.CONNECTOR_RETURNED,
    (HostingChange.SAVED, HostingReason.DETACHED): ThreadEvent.DETACH,
    (HostingChange.SAVED, HostingReason.CONNECTOR_OFFLINE): ThreadEvent.CONNECTOR_OFFLINE,
    (HostingChange.SAVED, HostingReason.CONNECTOR_REVOKED): ThreadEvent.DETACH,
    (HostingChange.CLOSED, HostingReason.CLOSED_BY_PARTICIPANT): ThreadEvent.CLOSE,
    (HostingChange.REOPENED, HostingReason.REOPENED_BY_HOST): ThreadEvent.REOPEN,
}


def session_was_gone(finished: TurnFinishedPayload) -> bool:
    """The turn failed only because the connector no longer had its agent session (T-5)."""
    return (
        finished.outcome is TurnOutcome.FAILED
        and finished.provider_contact is ProviderContact.NONE
        and finished.problem is not None
        and finished.problem.code == ErrorCode.AGENT_SESSION_UNAVAILABLE.identifier
    )


def superseded_request(payload: object) -> int | None:
    """The human step request a rerun request or a Workflow switch withdraws, if it withdraws
    one (RF-03, F126)."""
    if isinstance(payload, TurnRequestedPayload | ToolTurnRequestedPayload | WorkflowEventPayload):
        return payload.supersedes
    return None


def superseded_requests(path: Sequence[ThreadEntry]) -> frozenset[int]:
    """Every human step request a rerun or a Workflow switch on `path` withdrew: an answer to
    one is history and settles nothing (RF-03)."""
    return frozenset(
        withdrawn for entry in path if (withdrawn := superseded_request(entry.payload)) is not None
    )


def apply_step(state: StepProgressState, event: StepProgressEvent) -> StepProgressState:
    try:
        return STEP_PROGRESS_STATE_MACHINE.apply(state, event)
    except IllegalStateTransitionError as error:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, error.message) from error


def apply_thread(state: ThreadState, event: ThreadEvent) -> ThreadState:
    try:
        return THREAD_STATE_MACHINE.apply(state, event)
    except IllegalStateTransitionError as error:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, error.message) from error


def apply_hosting(header: FoldHeader, payload: HostingChangedPayload) -> bool:
    """Move the header along a hosting change; whether the Thread went live or took new
    settings, either of which unblocks every candidate."""
    event = HOSTING_EVENTS.get((payload.change, payload.reason))
    if event is None:
        raise DmwError(
            ErrorCode.THREAD_LOG_INVALID, "A hosting change names an unknown reason for its change."
        )
    went_live = payload.change is HostingChange.WENT_LIVE
    if went_live:
        header.attached_connector = payload.connector_id
    elif event is ThreadEvent.DETACH:
        header.attached_connector = None
    header.state = apply_thread(header.state, event)
    return _apply_carried_settings(header, payload) or went_live


def apply_hand_off(header: FoldHeader, payload: HostChangedPayload) -> None:
    """The taker hosts the Thread on their connector, with their settings when it carries them."""
    header.host = payload.to_user
    header.attached_connector = payload.connector_id
    header.state = apply_thread(header.state, ThreadEvent.HAND_OFF_ACCEPTED)
    _apply_carried_settings(header, payload)


def _apply_carried_settings(header: FoldHeader, payload: CarriesSettings) -> bool:
    """A host change's own settings (format 2) take effect with it; whether it carried any."""
    if payload.settings is None:
        return False
    header.settings = payload.settings.settings
    header.bindings = payload.settings.bindings
    return True


_RUN_TO_SPENT: Final = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})


@dataclass(slots=True)
class FoldHeader:
    """The mutable header of a path view while folding."""

    thread_id: str
    project_id: str
    title: str
    state: ThreadState
    host: str
    attached_connector: str | None
    settings: ThreadSettings
    bindings: ThreadBindings
    workflow: str | None
    workflow_active: bool
    start_values: Mapping[str, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """The start's values for `workflow`'s step inputs, by destination; none once another
    Workflow is started."""
    last_number: int = 0
    open_turn: OpenTurn | None = None
    open_human_step: OpenHumanStep | None = None
    last_turn_outcome: TurnOutcome | None = None
    run_to: str | None = None
    """The step the host runs the Workflow to (`run_to`), until it settles."""
    run_values: RunValues | None = None
    """The values sent with the run for its current step, until that step is requested."""

    def start_run_to(self, target: str | None, values: RunValues | None) -> None:
        self.run_to, self.run_values = target, values

    def end_run_to(self) -> None:
        self.run_to, self.run_values = None, None

    def spend_run_to(self, steps: Mapping[str, StepProgress]) -> bool:
        """A run to a step ends once that step is done or skipped (F100): a later rerun of an
        earlier step reopens it, but doesn't start the run again. `True` when this ended it.
        It also ends when a step on the way fails, unless the runner tries that step again by
        itself (`retry_fresh`): the host tries it again and runs on (Terra TR-B1b-05). The
        run's values go once their step is requested or skipped."""
        values = steps.get(self.run_values.step_key) if self.run_values is not None else None
        if values is None or values.state is not StepProgressState.DUE:
            self.run_values = None
        if self.run_to is None or self.run_to not in steps:
            return False
        keys = list(steps)
        for key in keys[: keys.index(self.run_to) + 1]:
            if steps[key].state is StepProgressState.FAILED and not steps[key].retry_fresh:
                self.end_run_to()
                return False
        if steps[self.run_to].state not in _RUN_TO_SPENT:
            return False
        self.run_to = None
        return True


def output_value_kind(structured: StructuredOutput) -> ValueKind:
    if isinstance(structured, ToolValueOutput):
        return structured.value_kind
    return ValueKind(structured.output_kind)
