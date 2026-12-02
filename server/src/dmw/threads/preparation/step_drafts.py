"""Which turns write their output as a draft file, and whether a turn continues an earlier
one's (threads.md T-3b): a step's turns and a talk with its agent (F105), whose output is
instance data."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.domain.turn_entries import (
    OutputKind,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.draft_messages import StepDraft, StepDraftOutput

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_entries import ExpectedOutput


def step_draft(
    path: Sequence[ThreadEntry], step_key: str | None, expected: ExpectedOutput
) -> StepDraft | None:
    """The draft of a step turn whose output is instance data; `None` for any other turn.
    It continues when the step's last turn on the path finished without recording its
    output: a timeout, a failure or a cancel keeps the file for the next turn."""
    if step_key is None or expected.kind is not OutputKind.INSTANCE_DATA:
        return None
    continues = _ended_without_output(path, step_key) is not None
    return StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=continues)


def talk_draft(
    path: Sequence[ThreadEntry],
    step_key: str | None,
    expected: ExpectedOutput,
    start: str | None,
    attached: str | None,
) -> StepDraft | None:
    """The draft of a talk on a step whose output is instance data (F105): the step's own
    file, started with `start`, the result the talk is about as draft lines, so the agent
    corrects it there and submits it again. It always continues the file, so a connector that
    cannot write the start keeps the step's last draft instead. Only where the step's last
    turn ended without its output on `attached`, the connector that runs this talk (a talk
    tried again after its time limit), is no start sent: that PC's file holds the turn's
    unfinished corrections. `None` for any other talk."""
    if step_key is None or expected.kind is not OutputKind.INSTANCE_DATA:
        return None
    unfinished = _ended_without_output(path, step_key)
    kept_on = unfinished.connector_id if unfinished is not None else None
    text = None if kept_on is not None and kept_on == attached else start
    return StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=True, text=text)


def _ended_without_output(path: Sequence[ThreadEntry], step_key: str) -> TurnFinishedPayload | None:
    """How the step's last turn on the path ended, when it ended without recording the step's
    output; `None` when it recorded it, has not ended, or none ran."""
    last_turn: str | None = None
    for entry in reversed(path):
        payload = entry.payload
        if isinstance(payload, TurnRequestedPayload) and payload.step_key == step_key:
            last_turn = payload.turn_id
            break
    if last_turn is None:
        return None
    finished: TurnFinishedPayload | None = None
    recorded = False
    for entry in path:
        payload = entry.payload
        if isinstance(payload, StepOutputPayload) and payload.turn_id == last_turn:
            recorded = True
        elif isinstance(payload, TurnFinishedPayload) and payload.turn_id == last_turn:
            finished = payload
    return None if recorded else finished
