"""The library Workflow "Data modelling, proposed upstream" runs end to end in a project that
pins the library (M6; Johannes, 3 Dec: "Draft PR now"): Modelling mode as its part `model`,
then the proposal, on the fake connector over the real API. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.api.library_extraction import finish_tool
from tests.e2e.acceptance_demo import (
    answer,
    completed,
    go_live,
    merge_in_review,
    step_outputs,
)
from tests.e2e.acceptance_script import mark
from tests.e2e.library_modelling_steps import (
    CANDIDATES,
    INTENT,
    MARKS,
    after_examples,
    consolidate,
    draft_questions,
    propose_into,
)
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
        go_live(demo, thread)
        answer(demo, thread, "model.annotation.intent", comment=INTENT)
        annotate = after_examples(demo, connector, "model.annotation.examples.")
        mark(demo, connector, annotate, "model.annotation.annotate", MARKS)
        drafted = draft_questions(demo, connector, thread, tmp_path, prefix="model.")
        candidates = demo.next_start(connector)
        assert at(candidates, "step_key") == "model.term_candidates"
        finish_tool(connector, candidates, {"candidates": CANDIDATES})
        propose = after_examples(demo, connector, "model.equivalent_terms.", "model.examples.")
        propose_into(demo, connector, propose, drafted, prefix="model.")
        consolidate(demo, connector, "model.coverage", tmp_path)
        merge_in_review(
            demo,
            thread,
            drafted.change_set,
            "The model answers the question.",
            "model.review",
            unchecked_questions=True,
        )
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
