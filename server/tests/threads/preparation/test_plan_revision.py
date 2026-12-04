"""Spec: M4 P3 (the orchestrator's design, 3 Dec; design note §1, "live traffic carries only
references and small facts"). A Run's plan revision names what its step plans are made of: an
entry that changes none of it leaves it, so the Run page reads the plans again only when it
moves; a new output or a retry's values move it. Pure, over a synthetic log; fictional texts."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

from dmw.kernel.ids import TurnId
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.wiring_facts import plan_revision
from tests.threads.log_builder import OUTLINE, LogBuilder


def _revision(log: LogBuilder) -> str:
    return plan_revision(fold_path(log.entries, OUTLINE, first_own_number=1), NOTHING_RETRIED)


def test_a_message_leaves_the_plan_revision_and_a_step_output_moves_it() -> None:
    log = LogBuilder().started(workflow=True)
    started = _revision(log)

    log.message("A fictional remark.")
    after_message = _revision(log)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    after_output = _revision(log)

    assert after_message == started
    assert after_output != started


def test_a_retrys_values_move_the_plan_revision() -> None:
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    retried = MappingProxyType({"annotate": MappingProxyType({"text": "A fictional retry."})})

    assert plan_revision(view, retried) != plan_revision(view, NOTHING_RETRIED)


def test_a_setting_the_plans_do_not_read_leaves_the_plan_revision() -> None:
    """The plans read each step's route only (`ThreadReads.step_plans`): stopping before agent
    steps changes no plan (Sol r1 P2-3)."""
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    other = view.settings.model_copy(update={"stop_before_agent_steps": True})

    assert plan_revision(replace(view, settings=other), NOTHING_RETRIED) == plan_revision(
        view, NOTHING_RETRIED
    )
