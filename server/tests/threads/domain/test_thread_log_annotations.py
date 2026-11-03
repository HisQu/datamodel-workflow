"""Spec: G2 (workflow-design-proposal.md 0.4, Annotation mode; the orchestrator, 3 Nov): an
agent step whose annotations go to the Thread log (`destination: thread_log`) keeps them there
for a later step, such as `builtin:save_annotations@1`, to save. It raises no background
proposal of project content, and neither its output nor a review of it is knowledge data for
module D (knowledge-data.md K-1). Pure tests of the rules over a built Thread log. Fictional
entries only."""

from __future__ import annotations

import pytest

from dmw.content.public.process import AnnotationDestination
from dmw.kernel.ids import TurnId
from dmw.threads.domain.content_annotations import all_due, due_at
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.turn_entries import StepOutputPayload
from dmw.threads.knowledge_recording.facts import data_output_at
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import (
    AGENT,
    CHAINED,
    EDITED,
    REVIEWED,
)


def _reviewed_twice(destination: AnnotationDestination) -> tuple[LogBuilder, tuple[int, ...]]:
    """An `annotate` turn whose annotations go to `destination`, a review of its result and
    a review of that answer; the log and the entries that could be data: the output, the
    turn's end and both answers."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True, destination=destination)
    output = log.step_output(turn, AGENT)
    finished = log.finished(turn, request, output_entry=output)
    shown = next(entry.payload for entry in log.entries if entry.number == output)
    assert isinstance(shown, StepOutputPayload)
    first = log.answered(log.human_step("review", reviews=shown), EDITED)
    answered = next(entry.payload for entry in log.entries if entry.number == first)
    assert isinstance(answered, HumanInputPayload)
    second = log.answered(log.human_step("second_review", reviews=answered), AGENT)
    return log, (output, finished, first, second)


def test_a_thread_log_set_raises_no_background_proposal() -> None:
    """Without a review, with one, and with a chain of them: nothing is due for project
    content at any entry; the save step saves the set."""
    log, _ = _reviewed_twice(AnnotationDestination.THREAD_LOG)
    path = tuple(log.entries)
    for outline in (OUTLINE, REVIEWED, CHAINED):
        assert all_due(path, outline) == []
        assert [due_at(path, outline, entry.number) for entry in path] == [None] * len(path)


@pytest.mark.parametrize(
    ("destination", "is_data"),
    [(AnnotationDestination.THREAD_LOG, False), (AnnotationDestination.KNOWLEDGE_DATA, True)],
)
def test_a_thread_log_set_and_its_reviews_are_no_knowledge_data(
    destination: AnnotationDestination, *, is_data: bool
) -> None:
    """The same log with `knowledge_data` hands each of them to module D."""
    log, candidates = _reviewed_twice(destination)
    path = tuple(log.entries)
    assert [(data_output_at(path, number) is not None) for number in candidates] == [
        is_data
    ] * len(candidates)
