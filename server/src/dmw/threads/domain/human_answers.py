"""The parts a person's answer to a human step gives (W-11): its comment, its choice and its
structured result, each as the step's output part. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import OutputPartName, ValueKind
from dmw.threads.domain.path_rules import output_value_kind
from dmw.threads.domain.path_types import PartOutput

if TYPE_CHECKING:
    from dmw.threads.domain.entries import HumanInputPayload


def answer_outputs(number: int, payload: HumanInputPayload) -> dict[str, PartOutput]:
    """Each part the answer at entry `number` fills, by part name."""
    outputs: dict[str, PartOutput] = {}
    if payload.comment is not None:
        outputs[OutputPartName.COMMENT] = PartOutput(
            entry=number, kind=ValueKind.TEXT, text=payload.comment, structured=None
        )
    if payload.chosen is not None:
        outputs[OutputPartName.CHOICE] = PartOutput(
            entry=number, kind=ValueKind.CHOICE, text=payload.chosen, structured=None
        )
    if payload.result is not None:
        outputs[OutputPartName.RESULT] = PartOutput(
            entry=number,
            kind=output_value_kind(payload.result),
            text=None,
            structured=payload.result,
        )
    return outputs
