"""Spec (threads.md T-3b): a step turn whose output is instance data names its draft file,
and the draft continues exactly when the step's last turn on the path ended without
recording its output; a turn that writes a draft goes only to a connector that keeps one.
Pure: entries are built without the log."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, Protocol, cast

from pydantic import BaseModel

from dmw.kernel.errors import ErrorCode
from dmw.threads.connector_hub.input_features import unagreed_needs
from dmw.threads.domain.turn_entries import (
    ExpectedOutput,
    OutputKind,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.step_drafts import step_draft
from dmw.threads.protocol.draft_messages import STEP_DRAFTS_FEATURE, StepDraft, StepDraftOutput
from dmw.threads.protocol.turns import TurnTools

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry


class _Construct[Model: BaseModel](Protocol):
    def __call__(self, **fields: object) -> Model: ...


def _built[Model: BaseModel](model: type[Model], **fields: object) -> Model:
    """A payload with only the fields the rule reads, unvalidated."""
    construct = cast("_Construct[Model]", model.model_construct)
    return construct(**fields)


INSTANCE_DATA: Final = _built(ExpectedOutput, kind=OutputKind.INSTANCE_DATA)


def _path(*payloads: object) -> Sequence[ThreadEntry]:
    return [SimpleNamespace(payload=payload) for payload in payloads]  # type: ignore[misc]


def _requested(turn: str, step_key: str = "extract") -> TurnRequestedPayload:
    return _built(TurnRequestedPayload, kind="turn_requested", turn_id=turn, step_key=step_key)


def _finished(turn: str) -> TurnFinishedPayload:
    return _built(TurnFinishedPayload, kind="turn_finished", turn_id=turn)


def _output(turn: str) -> StepOutputPayload:
    return _built(StepOutputPayload, kind="step_output", turn_id=turn)


def _continues(path: Sequence[ThreadEntry]) -> bool:
    draft = step_draft(path, "extract", INSTANCE_DATA)
    assert draft is not None
    return draft.continues


def test_the_first_turn_of_a_step_starts_an_empty_draft() -> None:
    assert _continues(_path()) is False


def test_a_turn_that_ended_without_its_output_leaves_its_draft_to_the_next() -> None:
    assert _continues(_path(_requested("t1"), _finished("t1"))) is True


def test_a_turn_that_recorded_its_output_leaves_nothing_to_continue() -> None:
    assert _continues(_path(_requested("t1"), _output("t1"), _finished("t1"))) is False


def test_only_the_steps_own_last_turn_decides() -> None:
    other = _requested("t2", step_key="check")
    path = _path(_requested("t1"), _finished("t1"), other, _finished("t2"))
    assert _continues(path) is True
    rerun_recorded = _path(
        _requested("t1"), _finished("t1"), _requested("t3"), _output("t3"), _finished("t3")
    )
    assert _continues(rerun_recorded) is False


def test_other_outputs_and_turns_without_a_step_write_no_draft() -> None:
    annotations = _built(ExpectedOutput, kind=OutputKind.ANNOTATIONS)
    assert step_draft(_path(), "extract", annotations) is None
    assert step_draft(_path(), None, INSTANCE_DATA) is None


def test_a_draft_turn_goes_only_to_a_connector_that_keeps_drafts() -> None:
    request = _built(
        TurnRequestedPayload,
        tools=TurnTools(dmw=["submit_instance_data"], skill_servers=[], agent_skills=[]),
        input=(),
        draft=StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=False),
    )

    refused = unagreed_needs(request, frozenset())

    assert refused is not None
    assert refused.code is ErrorCode.CAPABILITY_MISMATCH
    assert unagreed_needs(request, frozenset({STEP_DRAFTS_FEATURE})) is None
