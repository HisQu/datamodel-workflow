"""Where module B's flattened plan places each step (W-13): the Workflow version that places
it itself and its key there, which a run's provenance names as its workflow step."""

from __future__ import annotations

from dmw.content.process.flattening import flatten_workflow
from tests.content.process.test_process_item_checks import _pipeline, _reference, _Repository


def test_each_step_is_placed_by_the_workflow_version_around_it_under_its_own_key() -> None:
    repository = _Repository()
    _prepare, main = _pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert [flat.placement(step) for step in flat.steps] == [
        (_reference(21), "expand"),
        (main, "again"),
    ]
