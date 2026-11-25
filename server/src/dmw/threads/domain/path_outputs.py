"""What a path's steps made, split out of the fold (`path_view.fold_path`; threads.md T-4
step 2, W-11, F126).

- **Latest:** each step part's latest output, of the Workflow the Thread follows now: what a
  wired input reads, and a fork point's result under `@fork_point`.
- **Made by:** each output names the step version its request ran.
- **Results by entry:** each structured result by its output entry and, for an agent turn,
  by the turn's result entry too: what a fork at that entry binds as `@fork_point`.
- **Earlier and carried** (F126; ADR-0040, built provisionally, awaiting acceptance): a
  switch to another Workflow moves the left one's outputs aside (`workflow_switch`), and
  the outputs it names fill the new one's inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import FORK_POINT_STEP, OutputPartName, ValueKind
from dmw.threads.domain.human_answers import answer_outputs
from dmw.threads.domain.path_rules import output_value_kind
from dmw.threads.domain.path_types import PartOutput, StepRequest
from dmw.threads.domain.workflow_switch import carried_outputs, step_outputs_of
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.threads.domain.entries import ForkOriginPayload, HumanInputPayload
    from dmw.threads.domain.path_types import EarlierOutput
    from dmw.threads.domain.turn_entries import StructuredOutput, TurnFinishedPayload
    from dmw.threads.domain.workflow_event_entries import CarriedOutput

_FORK_POINT_RESULT = (FORK_POINT_STEP, OutputPartName.RESULT.value)


@dataclass(slots=True)
class PathOutputs:
    latest: dict[tuple[str, str], PartOutput] = field(default_factory=dict)
    """(step key, part) → its latest output."""
    submitted: dict[str, dict[str, tuple[int, StructuredOutput]]] = field(default_factory=dict)
    """Turn ID → part → its latest `step_output` (entry number, output)."""
    results_by_entry: dict[int, PartOutput] = field(default_factory=dict)
    made_by: dict[str | int, str | None] = field(default_factory=dict)
    """The step version each open request runs, by turn ID or human request entry."""
    earlier: list[EarlierOutput] = field(default_factory=list)
    """What the Workflows the Thread followed before made, oldest first."""
    carried: dict[str, EarlierOutput] = field(default_factory=dict)
    """Destination → the output the latest switch carried into it."""
    step_requests: dict[str, StepRequest] = field(default_factory=dict)
    """Step key → its latest request entry: its current attempt's start (W-22)."""

    def requested(
        self,
        request: str | int,
        step: str | None,
        *,
        key: str | None,
        entry: int,
        values: Mapping[str, JsonValue] | None = None,
    ) -> None:
        """A turn (by ID) or a human step (by request entry) runs the step version `step`, at
        entry `entry`, for the step `key` if it runs one, with the turn's `values`."""
        self.made_by[request] = step
        if key is not None:
            self.step_requests[key] = StepRequest(entry, MappingProxyType(dict(values or {})))

    def output_submitted(
        self, turn_id: str, part: str, number: int, output: StructuredOutput
    ) -> None:
        self.submitted.setdefault(turn_id, {})[part] = (number, output)

    def agent_finished(self, key: str | None, number: int, payload: TurnFinishedPayload) -> None:
        """An agent turn finished: a completed step turn's answer and submitted result are
        its step's latest."""
        step = self.made_by.pop(payload.turn_id, None)
        if key is None or payload.outcome is not TurnOutcome.COMPLETED:
            return
        if payload.agent_messages:
            self.latest[(key, OutputPartName.ANSWER)] = PartOutput(
                entry=number,
                kind=ValueKind.TEXT,
                text=payload.agent_messages[-1],
                structured=None,
                step=step,
            )
        submitted = self.submitted.get(payload.turn_id, {}).get(OutputPartName.RESULT)
        if submitted is not None:
            output_number, structured = submitted
            result = PartOutput(
                entry=output_number,
                kind=output_value_kind(structured),
                text=None,
                structured=structured,
                step=step,
            )
            self.latest[(key, OutputPartName.RESULT)] = result
            self.results_by_entry[output_number] = result
            self.results_by_entry[number] = result

    def tool_finished(self, key: str | None, turn_id: str, *, completed: bool) -> None:
        """A tool turn finished: a completed step turn's parts are its step's latest."""
        step = self.made_by.pop(turn_id, None)
        if key is None or not completed:
            return
        for part, (number, structured) in self.submitted.get(turn_id, {}).items():
            self.latest[(key, part)] = PartOutput(
                entry=number,
                kind=output_value_kind(structured),
                text=None,
                structured=structured,
                step=step,
            )

    def answered(
        self, key: str, number: int, payload: HumanInputPayload, request_entry: int
    ) -> None:
        """A person answered the human step `key`'s request: its parts are its latest."""
        step = self.made_by.pop(request_entry, None)
        for part, output in answer_outputs(number, payload).items():
            made = replace(output, step=step)
            self.latest[(key, part)] = made
            if part == OutputPartName.RESULT:
                self.results_by_entry[number] = made

    def forked_at(self, parent_entry: int, correction: PartOutput | None) -> None:
        """A branch at `parent_entry`: the result there, or the review base a correction
        names, is its `@fork_point`."""
        fork_point = correction or self.results_by_entry.get(parent_entry)
        if fork_point is not None:
            self.latest[_FORK_POINT_RESULT] = fork_point
        else:
            self.latest.pop(_FORK_POINT_RESULT, None)

    def forked(self, payload: ForkOriginPayload, *, same_workflow: bool) -> None:
        """A branch keeps the attempts of the steps whose progress it keeps
        (`PathProgress.forked`): with its recorded continuation, the kept steps'; on another
        Workflow, none; on the same one without a continuation, all. Another step's attempt is
        the parent's history, never the branch's current attempt (WD-4); its outputs stay what
        wired inputs read."""
        if payload.retained_steps is None and same_workflow:
            return
        kept = {step.step_key for step in payload.retained_steps or ()}
        self.step_requests = {
            key: request for key, request in self.step_requests.items() if key in kept
        }

    def switched(self, left: str | None, carried: tuple[CarriedOutput, ...]) -> None:
        """The Thread left the Workflow `left` (none on a free Thread) for another: what its
        steps made moves aside, and the outputs named are carried into the new one."""
        if left is not None:
            moved = step_outputs_of(self.latest, left)
            self.earlier.extend(moved)
            for made in moved:
                del self.latest[(made.step_key, made.part)]
        self.carried = carried_outputs(carried, self.earlier)
        self.step_requests.clear()  # the new Workflow's steps have not run
