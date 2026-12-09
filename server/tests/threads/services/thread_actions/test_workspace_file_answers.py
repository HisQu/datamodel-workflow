"""Spec: processes.md, File metadata: a person who names a workspace file may give key-value
facts about it; the answer records them with the path, and a fact that is not a string pair
is refused before anything is recorded. Pure: the answer's check against the frozen request."""

from __future__ import annotations

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.services.thread_actions.human_responses import (
    workspace_file_answer,
    workspace_file_result,
)
from tests.threads.services.turns.test_fork_point_binding import STEP

REQUEST = HumanStepRequestedPayload(
    kind="human_step_requested",
    step_key="pick_scan",
    step=STEP,
    instructions="Name the fictional scan.",
    inputs=(),
    response={"kind": "workspace_file", "suffixes": [".img"]},
)


def test_the_answer_records_the_facts_given_with_the_file() -> None:
    output = workspace_file_result(REQUEST, "scans/anatomy1.img", None, {"center": "UChicago"})
    assert output.value == {"path": "scans/anatomy1.img", "metadata": {"center": "UChicago"}}


def test_an_answer_with_an_empty_key_is_refused() -> None:
    with pytest.raises(DmwError) as raised:
        workspace_file_result(REQUEST, "scans/anatomy1.img", None, {"": "UChicago"})
    assert raised.value.code is ErrorCode.OUTPUT_INVALID


def test_facts_about_a_file_given_to_a_step_that_asks_for_none_are_refused() -> None:
    """threads.md W-11: an answer holds only what its step's response asks for."""
    choice_step = REQUEST.model_copy(update={"response": {"kind": "choice", "options": []}})
    assert workspace_file_answer(choice_step, None, None, None) is None
    with pytest.raises(DmwError) as raised:
        workspace_file_answer(choice_step, None, {"center": "UChicago"}, None)
    assert raised.value.code is ErrorCode.OUTPUT_INVALID
