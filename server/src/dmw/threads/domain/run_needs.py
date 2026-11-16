"""What a Run needs to go on: a DMW Connector, an LLM, or neither (Johannes's IM-THREAD: "without
an agent, a connect button, not a message"; "people are reached through person steps, with no
free chat"). Module C's one answer, served with the Run's facts; the Run view shows where it runs,
its LLM and the message field for an agent only where this says they matter. Pure.

The answer is the process schema's, not the remaining steps': a later step can be run to at any
time (F100), a finished one can run again, and the LLM is chosen once for the Run ahead of its
agent steps (F106). So a process schema with person steps first and an agent step later needs
both from its start, and says so before a person reaches that step (F133)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import KIND_AXES
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import OutlineStep, PathView, WorkflowOutline


class RunNeeds(ThreadsModel):
    """What the Run needs, by the process schema it follows now."""

    connector: bool
    """A step runs on a DMW Connector: an agent works on it, or its tool is not built in
    (processes.md P-3), or it runs units as sub-Runs there; or the Run follows no process schema,
    and its agent answers messages."""
    llm: bool
    """An LLM carries out part of a step (`KIND_AXES`) or of its sub-Runs, or the Run follows no
    process schema: the Run's LLM choice and the message field for an agent."""


CHAT_WITH_AGENT: Final = RunNeeds(connector=True, llm=True)
"""A Run that follows no process schema, or left it: every message is a request to its agent."""


def run_needs_of(view: PathView, outline: WorkflowOutline | None) -> RunNeeds:
    """`outline`: the process schema's flattened steps, `None` when the Run follows none."""
    if outline is None or not view.workflow_active or view.workflow != str(outline.workflow):
        return CHAT_WITH_AGENT
    return RunNeeds(
        connector=any(_runs_on_connector(step) for step in outline.steps),
        llm=any(KIND_AXES[step.kind].uses_llm or step.starts_sub_runs for step in outline.steps),
    )


def _runs_on_connector(step: OutlineStep) -> bool:
    """An agent runs on its host's connector; a tool step there unless the server runs its
    built-in tool and that tool starts no sub-Runs; a person step nowhere."""
    if step.kind == "tool":
        return not step.runs_on_server or step.starts_sub_runs
    return KIND_AXES[step.kind].uses_llm
