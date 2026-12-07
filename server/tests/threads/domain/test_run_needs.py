"""Spec: what a Run needs comes from the process schema it follows, from module C, never from each
widget's guess (package run-needs-honest, 16 Nov; Johannes's IM-THREAD: "without an agent, a
connect button, not a message", and "people are reached through person steps, with no free
chat"). A step needs a DMW Connector when an agent works on it or its tool is not built in
(processes.md P-3); it needs an LLM when its kind says so (`KIND_AXES`). A Run that follows no
process schema, or left it, is a chat with its agent and needs both."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.run_needs import RunNeeds, run_needs_of
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import OutlineStep, WorkflowOutline

_PERSON, _AGENT, _LATER_AGENT = OUTLINE.steps[1], OUTLINE.steps[0], OUTLINE.steps[2]


def _tool(key: str, *, runs_on_server: bool) -> OutlineStep:
    return replace(_PERSON, key=key, kind="tool", runs_on_server=runs_on_server)


def _needs(outline: WorkflowOutline, log: LogBuilder | None = None) -> RunNeeds:
    log = log if log is not None else LogBuilder().started(workflow=True)
    return run_needs_of(fold_path(log.entries, outline, first_own_number=1), outline)


@pytest.mark.parametrize(
    ("steps", "needs"),
    [
        # "Release the knowledge data": person steps, then built-in tools the server runs.
        (
            (
                _PERSON,
                _tool("release", runs_on_server=True),
                _tool("publish", runs_on_server=True),
            ),
            RunNeeds(connector=False, llm=False),
        ),
        (
            (_PERSON, _tool("convert", runs_on_server=False)),
            RunNeeds(connector=True, llm=False),
        ),
        # "Extraction: extract instance data": person and built-in tool steps only, but
        # `run_plan_units` runs each unit as a sub-Run on the Run's connector with its LLM.
        (
            (_PERSON, replace(_tool("run_units", runs_on_server=True), starts_sub_runs=True)),
            RunNeeds(connector=True, llm=True),
        ),
    ],
    ids=["person steps and server tools", "a connector's tool", "a server tool's sub-Runs"],
)
def test_person_steps_and_server_tools_need_no_connector_and_no_llm(
    steps: tuple[OutlineStep, ...], needs: RunNeeds
) -> None:
    assert _needs(replace(OUTLINE, steps=steps)) == needs


def test_an_agent_step_after_person_steps_is_needed_from_the_start() -> None:
    # The mixed case: while the first person step waits, the later agent step can already be run
    # to (F100) and its LLM chosen for the Run (F106), so the Run says what it will need.
    outline = replace(OUTLINE, steps=(_PERSON, _LATER_AGENT))
    log = LogBuilder().started(workflow=True)
    log.human_step("review")

    assert _needs(outline, log) == RunNeeds(connector=True, llm=True)


def test_a_finished_agent_run_still_needs_them_as_it_can_run_again() -> None:
    outline = replace(OUTLINE, steps=(_AGENT,))
    log = LogBuilder().started(workflow=True)
    log.completed()

    assert _needs(outline, log) == RunNeeds(connector=True, llm=True)


def test_a_run_without_a_process_schema_is_a_chat_with_its_agent() -> None:
    log = LogBuilder().started(workflow=False)

    assert run_needs_of(fold_path(log.entries, None, first_own_number=1), None) == RunNeeds(
        connector=True, llm=True
    )


def test_a_run_that_left_its_person_only_process_schema_chats_with_its_agent() -> None:
    outline = replace(OUTLINE, steps=(_PERSON,))
    log = LogBuilder().started(workflow=True)
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.LEFT, step_key=None, workflow=None
        )
    )

    assert _needs(outline, log) == RunNeeds(connector=True, llm=True)
