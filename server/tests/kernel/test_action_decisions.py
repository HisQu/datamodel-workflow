"""Spec: SOT-02's decision shape (D-1). A decision's `allowed` and `concern` follow from its
refusal alone, so no module can serve an action as open with a reason, or refused without one."""

from __future__ import annotations

from enum import StrEnum
from typing import override

import pytest

from dmw.kernel.action_decisions import ActionDecision, DecisionRefusal, RefusalConcern


class _Name(StrEnum):
    EDIT = "edit"


class _Refusal(DecisionRefusal):
    NOT_YOURS = "fictional_not_yours"
    LOCKED = "fictional_locked"

    @property
    @override
    def concern(self) -> RefusalConcern:
        return RefusalConcern.VIEWER if self is _Refusal.NOT_YOURS else RefusalConcern.STATE


class _Decision(ActionDecision[_Name, _Refusal]):
    pass


@pytest.mark.parametrize(
    ("refusal", "expected"),
    [
        (None, (True, None)),
        (_Refusal.NOT_YOURS, (False, RefusalConcern.VIEWER)),
        (_Refusal.LOCKED, (False, RefusalConcern.STATE)),
    ],
)
def test_allowed_and_concern_follow_from_the_refusal(
    refusal: _Refusal | None, expected: tuple[bool, RefusalConcern | None]
) -> None:
    built = _Decision(action=_Name.EDIT, refusal=refusal)
    read = _Decision.model_validate(
        {"action": "edit", "refusal": refusal, "allowed": not expected[0], "concern": "viewer"}
    )

    assert (built.allowed, built.concern) == expected
    assert (read.allowed, read.concern) == expected, "set on their own, they're ignored"
