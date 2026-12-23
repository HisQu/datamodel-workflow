"""The runner's parts and ports, and the loaded Thread its rounds work on (threads.md T-7)."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Protocol

from dmw.content.public.process import NOTHING_NEEDED, at_step
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import decide
from dmw.threads.domain.thread_status import folded_status, folded_steps
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED, RetriedValues, retried_values
from dmw.threads.preparation.wiring_facts import needed_by_later_steps, planned_waits

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import NeededSteps
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, TurnId
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import (
        OutlineStep,
        PathView,
        PersonInputs,
        WorkflowOutline,
    )
    from dmw.threads.domain.runner import Decision
    from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import ParticipantDirectory, RemovedProjects
    from dmw.threads.preparation.tool_turns import ToolTurnBuilder
    from dmw.threads.preparation.turn_builder import TurnBuilder
    from dmw.threads.services.thread_log.log import ThreadLog
    from dmw.threads.services.turns.outlines import OutlineReader, PlannedOutline
    from dmw.threads.services.turns.sessions import SessionPolicy


class ServerToolRunner(Protocol):
    """Runs built-in tool turns on the server (processes.md P-3)."""

    async def run_queued(self, thread_id: ThreadId) -> bool:
        """Run the Thread's queued built-in tool turn, if any; whether one ran."""
        ...

    async def queued(self, thread_id: ThreadId) -> bool:
        """Whether the Thread has a built-in tool turn waiting to run."""
        ...

    async def expired(self) -> list[TurnRecord]:
        """Built-in turns whose lease ran out."""
        ...

    async def take_over(self, turn: TurnRecord) -> bool:
        """Claim `turn` with a newer token and finish it from its recovery; False if
        another process took it first."""
        ...


class TurnDispatcher(Protocol):
    """The connector hub, as the runner sees it."""

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        """Send the Thread's queued turn if its host's connector is online."""
        ...

    async def send_cancel(self, connector_id: ConnectorId, turn_id: TurnId) -> None:
        """Send `turn.cancel` to the connector a turn was sent to."""
        ...


@dataclass(frozen=True, slots=True)
class LoadedThread:
    thread: ThreadRecord
    path: tuple[ThreadEntry, ...]
    outline: WorkflowOutline | None
    view: PathView
    person_inputs: PersonInputs
    """What a person still gives each step first, planned once for this path: its status and
    the runner's decision read the same."""
    handed_on: frozenset[str]
    """The agent and tool steps only a passed-over review's hand-on fills: each waits to be
    run, as its runner and its batch read the same (`planned_waits`)."""
    needed_steps: NeededSteps
    """The later inputs only each step's output fills, planned once for this path: what its
    skip refuses and offers, and what a run to a step runs on the way, read the same."""
    retried: RetriedValues
    """Each failed step's values its Try again runs with (`retried_values`), read once for
    this path: its plan and its run read the same."""

    @classmethod
    def of(
        cls, thread: ThreadRecord, path: tuple[ThreadEntry, ...], planned: PlannedOutline | None
    ) -> LoadedThread:
        """The path folded with the outline of the Workflow it follows, and planned."""
        outline = None if planned is None else planned.outline
        view = fold_path(path, outline, first_own_number=thread.first_own_number)
        retried = (
            NOTHING_RETRIED if planned is None else retried_values(planned.planner, view, path)
        )
        asks, handed_on = (
            (NO_PERSON_INPUTS, frozenset())
            if planned is None
            else planned_waits(planned.planner, view, retried)
        )
        return cls(
            thread=thread,
            path=path,
            outline=outline,
            view=view,
            person_inputs=asks,
            handed_on=handed_on,
            needed_steps=(
                NOTHING_NEEDED
                if planned is None
                else needed_by_later_steps(planned.planner, view, retried)
            ),
            retried=retried,
        )

    def run_values(
        self,
        step_key: str | None,
        *,
        ad_hoc: bool,
        given: Mapping[str, JsonValue] | None,
        entries: Mapping[str, int] | None,
    ) -> Mapping[str, JsonValue]:
        """The values a run of the step takes, which module B fits with the rest: those given
        now, else those a run to it sent; under them, the start's, then a failed attempt's
        (`retried`), but for a slot given an entry now, which takes the entry (#230/#231
        review R2-04). A step version run ad hoc takes only those given now."""
        now = given or self.view.run_values_for(step_key)
        if ad_hoc or step_key is None:
            return MappingProxyType(dict(now))
        earlier = {**at_step(self.view.start_values, step_key), **self.retried.get(step_key, {})}
        return MappingProxyType(
            {**{k: v for k, v in earlier.items() if k not in (entries or {})}, **now}
        )

    def outline_step(self, step_key: str | None) -> OutlineStep | None:
        """The step of the Workflow followed with this key; `None` without one."""
        return None if self.outline is None or step_key is None else self.outline.step(step_key)

    @property
    def steps(self) -> tuple[FoldedStep, ...]:
        """The Workflow's steps with their folded progress (W-22)."""
        return folded_steps(self.view, self.outline, self.person_inputs)

    def decision(self, *, serves_participants: bool) -> Decision:
        """What the runner does next on this path, by its plan (`runner.decide`)."""
        return decide(
            self.view,
            self.outline,
            self.person_inputs,
            serves_participants=serves_participants,
            needed_steps=self.needed_steps,
            handed_on=self.handed_on,
        )

    @property
    def status(self) -> FoldedStatus:
        """What the folded path says of the status (W-22)."""
        return folded_status(self.view, self.steps, self.outline)


@dataclass(frozen=True, slots=True, kw_only=True)
class RunnerParts:
    storage: ThreadsStorage
    log: ThreadLog
    outlines: OutlineReader
    builder: TurnBuilder
    tool_builder: ToolTurnBuilder
    content: ContentModule
    capabilities: CapabilityChecker
    participants: ParticipantDirectory
    session_policy: SessionPolicy
    events: EventBus
    now: Callable[[], datetime]
    maximum_skill_folder_bytes: int
    """What a connector may fetch of a turn's skills (`threads.mcp_endpoint`)."""
    removed_projects: RemovedProjects | None = None
    """Module A's deleted projects (F121): their Threads decide, run and send nothing."""

    async def project_removed(self, project_id: ProjectId) -> bool:
        removed = self.removed_projects
        return removed is not None and await removed.is_removed(project_id)

    async def thread_held(self, thread_id: ThreadId) -> bool:
        """Whether the Thread's project is deleted, so the runner decides and runs nothing
        more for it; asked again before each decision and each built-in start (F121)."""
        if self.removed_projects is None:
            return False
        thread = await self.storage.threads.find(thread_id)
        return thread is not None and await self.project_removed(thread.project_id)
