"""A preparation failure is a `problem` entry in the Run's log (threads.md, "Blocked
candidates"; usability audit A3-12): the runner's own, which blocks its candidate, and a
person's run, which blocks nothing and still refuses the person."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemConcern, ProblemPayload
from dmw.threads.domain.turn_entries import RecordedProblem
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.turn_access import ProjectHeldError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from pydantic import JsonValue

    from dmw.kernel.refs import VersionRef
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.runner_parts import LoadedThread


async def prepared_or_problem(
    preparing: Awaitable[EntryDraft], candidate: str, step_key: str | None
) -> EntryDraft:
    """The prepared entry, or a `problem` entry naming the candidate when preparing failed,
    whatever failed: the Run's log says what failed, the candidate waits for Run or Try
    again, and nothing is tried again on its own. A project deleted meanwhile holds the
    candidate as it is, for a restore."""
    try:
        return await preparing
    except ProjectHeldError:
        raise
    except DmwError as error:
        return _problem(error, candidate, step_key)


async def recorded_if_failed[T](
    record: Callable[[EntryDraft], Awaitable[object]],
    preparing: Awaitable[T],
    step_key: str | None,
) -> T:
    """A person's run whose preparation failed: the `problem` entry is recorded, blocking no
    candidate, and the person still gets the error (Sol r1 R1-04). A deleted project's is not."""
    try:
        return await preparing
    except ProjectHeldError:
        raise
    except DmwError as error:
        await record(_problem(error, None, step_key))
        raise


async def person_turn_draft(  # noqa: PLR0913 - one person's run, by keyword
    runner: Runner,
    loaded: LoadedThread,
    plan: TurnPlan,
    *,
    human: bool = False,
    tool: VersionRef | None = None,
    parameters: Mapping[str, JsonValue] | None = None,
) -> EntryDraft:
    """A person's run of a turn, a tool or (`human`) a human step, prepared by the runner;
    a preparation failure is recorded (`recorded_if_failed`) and raised."""
    preparing = (
        runner.human_step_draft(loaded, plan)
        if human
        else runner.turn_draft(loaded, plan)
        if tool is None
        else runner.tool_run_draft(
            loaded, plan, tool=tool, parameters=parameters or {}, called_in=None
        )
    )
    return await recorded_if_failed(partial(runner.record, loaded), preparing, plan.step_key)


def _problem(error: DmwError, candidate: str | None, step_key: str | None) -> EntryDraft:
    return EntryDraft(
        author=SYSTEM_AUTHOR,
        payload=ProblemPayload(
            kind="problem",
            problem=RecordedProblem.of(error),
            concerns=ProblemConcern(candidate=candidate, step_key=step_key, thread_id=None),
        ),
    )
