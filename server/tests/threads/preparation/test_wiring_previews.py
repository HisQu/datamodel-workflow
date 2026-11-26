"""Spec: WD-4 L-1b (the product lead's decision, 31 Oct; Sol design review r1-F2). The plans a
person reads show an earlier step's output as C's summary, the run graph's: how a text
begins or how many a set holds, never a rendering of the whole output with its internal
references. A step run asks for none. Pure, over a synthetic log; fictional texts."""

from __future__ import annotations

from dmw.content.public.process import OutputPartName
from dmw.kernel.ids import TurnId
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.wiring_facts import wiring_facts
from tests.threads.log_builder import OUTLINE, LogBuilder


def test_a_plan_shows_an_earlier_output_as_its_summary_and_a_run_asks_for_none() -> None:
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    finished = log.finished(turn, log.requested(turn, step_key="annotate"))
    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    shown = wiring_facts(view, NOTHING_RETRIED, previews=True).outputs[
        ("annotate", OutputPartName.ANSWER)
    ]

    assert isinstance(shown, dict)
    assert (shown["name"], shown["kind"], shown["entry"], shown["text"]) == (
        OutputPartName.ANSWER,
        "text",
        finished,
        "A fictional answer.",
    )
    assert wiring_facts(view, NOTHING_RETRIED).outputs == {}
