"""The library Workflow "Data modelling, proposed upstream" runs end to end in a project that
pins the library (M6; Johannes, 3 Dec: "Draft PR now"): Modelling mode as its part `model`,
then the proposal, on the fake connector over the real API. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.e2e.acceptance_demo import (
    completed,
    step_outputs,
)
from tests.e2e.library_modelling_steps import model_through_the_review
from tests.e2e.library_project import (
    current_connector,
    pinned_project,
)
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

UPSTREAM_PROPOSAL: Final = "01a23b3a-1ac8-747d-82cf-d9d0f97b986f"
"""Data modelling, proposed upstream: Modelling mode as its part `model`, then the proposal."""


def test_data_modelling_proposed_upstream_acts_on_the_review_its_part_exports(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """M6 (Johannes, 3 Dec: "Draft PR now"; the orchestrator's option 1): Modelling mode runs
    unchanged as the part `model`, whose export `reviewed` carries the curator's merge answer to
    `propose_upstream`, which acts on it as that curator. This project pins no upstream module,
    so the step proposes nothing and the Run ends; a refused answer or permission would fail it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(UPSTREAM_PROPOSAL, "Model Ortwin's entry for upstream")
        drafted = model_through_the_review(demo, connector, thread, tmp_path, prefix="model.")
        done = completed(demo, thread)

    proposed = step_outputs(demo, thread, "propose_upstream")["pull_request"]
    assert str(at(proposed, "value")).startswith("Nothing to propose upstream"), proposed
    view = demo.get(f"/content/change-sets/{drafted.change_set}")
    assert at(view, "change_set", "state") == "merged", "Modelling mode merged it first"
    assert at(done, "workflow") == project.library_reference(UPSTREAM_PROPOSAL)


RUNS: Final = {
    UPSTREAM_PROPOSAL: test_data_modelling_proposed_upstream_acts_on_the_review_its_part_exports,
}
"""The library Workflow the test here runs, with the test that runs it."""
