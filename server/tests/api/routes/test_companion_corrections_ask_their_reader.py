"""CP-2: a companion app's correction forks the Run of the result it corrects, so it is delivered
only for a person who reads that Run (`RunVisibility`). Otherwise the submission stands, kept as a
failed delivery, and no Run is made. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from dmw.data import AdmissionState
from tests.api.library_extraction import extractions
from tests.api.routes import test_companion_captures as captures
from tests.api.routes.test_companion_captures import _answer
from tests.api.run_members import switch_off

if TYPE_CHECKING:
    from tests.api.companion_captures_setup import CaptureWorld

pytestmark = [pytest.mark.mongo_integration, pytest.mark.xdist_group("companion_captures")]
world = captures.world  # the fixture, for this file alone


def test_a_correction_of_an_unreadable_run_is_kept_and_not_delivered(world: CaptureWorld) -> None:
    """One Workflow throughout: it is delivered before the permission goes and once it is back."""
    before, after = world.edit("Before"), world.edit("After")
    assert world.post(before)["state"] == "delivered"
    _answer(world, before)
    counts, results = world.delivery_counts(), len(extractions(world.api))

    switch_off(world.api, SystemGroup.CONTRIBUTORS, "view", "propose")
    stopped = world.edit("Stopped")
    receipt = world.post(stopped)
    assert (receipt["state"], receipt["delivered"]) == ("delivery_failed", False)
    kept = world.admission(stopped)
    assert kept.state is AdmissionState.DELIVERY_FAILED
    assert (kept.delivery_failure, kept.answer_ref) == ("resource_not_found", None)
    assert world.post(stopped) == receipt, "the receipt stands"
    assert (world.delivery_counts(), len(extractions(world.api))) == (counts, results)

    switch_off(world.api, SystemGroup.CONTRIBUTORS, "view", "propose", "see_others_runs")
    assert world.post(after)["state"] == "delivered"
    _answer(world, after)
