"""A Run of a library authoring Workflow, driven over the real API with the fake connector: a
person describes the request, the scripted agent of the proposal step proposes a change set,
the checks run, and the person merges it in the review step (`describe_propose_merge`).
Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.steps import AgentStepDefinition, ChangeSetOutput
from dmw.kernel.checks import CheckStatus
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    call,
    completed,
    finish_agent,
    go_live,
    input_text,
    merge_in_review,
    requested,
    step_outputs,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.library_project import declared_outputs, recorded_kinds, step_definition
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.e2e.acceptance_demo import Demo
    from tests.e2e.library_project import PinnedProject

type ScriptedAgent = Callable[[Demo, dict[str, JsonValue]], str]
"""The proposal step's turn after it is accepted: the agent's tool calls, given the turn's
start; the ID of the change set it proposed."""


@dataclass(frozen=True, slots=True)
class Proposed:
    """A describe-propose-check-review-merge Run's ID, check report and merged items."""

    thread: str
    report: dict[str, JsonValue]
    items: list[dict[str, JsonValue]]


def proposing(edits: list[JsonValue], title: str) -> ScriptedAgent:
    """An agent that proposes `edits` as one change set titled `title`, in one call."""

    def propose(demo: Demo, start: dict[str, JsonValue]) -> str:
        proposed = call(demo, start, "propose_change_set", {"title": title, "edits": edits})
        assert proposed["outcome"] == "proposed", proposed
        return str(proposed["change_set_id"])

    return propose


def describe_propose_merge(
    project: PinnedProject,
    connector: WebSocketTestSession,
    workflow: str,
    request: str,
    *,
    step_key: str,
    agent: ScriptedAgent,
) -> Proposed:
    """A person describes the request, the agent step `step_key` proposes a change set as
    `agent` does, the checks run, and the person merges it in the review step.
    Checked against the step's definition: its input carries the request, it outputs the
    change set, whose items are of the kinds it allows, the checks report on that change set
    and pass, and the merge merges it."""
    demo = project.demo
    thread = project.start(workflow, request[:60])
    go_live(demo, thread)
    answer(demo, thread, "describe", comment=request)
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key
    accept_turn(connector, start)
    change_set = agent(demo, start)
    finish_agent(connector, start, "Proposed the change.")
    report = check_report(demo, thread)
    merge_in_review(demo, thread, change_set, "It does what was asked.")
    done = completed(demo, thread)

    assert request in input_text(requested(demo, thread, "turn_requested", step_key))
    assert at(step_outputs(demo, thread, step_key)["result"], "change_set_id") == change_set
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged"
    items = [as_object(item) for item in each(view, "items")]
    definition = step_definition(workflow, step_key).definition
    assert isinstance(definition, AgentStepDefinition)
    assert isinstance(definition.output, ChangeSetOutput)
    allowed = {kind.value for kind in definition.output.allowed_item_kinds}
    assert {str(at(item, "kind")) for item in items} <= allowed
    assert (at(report, "change_set_id"), at(report, "status")) == (change_set, CheckStatus.PASSED)
    assert recorded_kinds(step_outputs(demo, thread, "merge")) == declared_outputs(
        workflow, "merge"
    )
    assert at(done, "workflow") == project.library_reference(workflow)
    return Proposed(thread, report, items)
