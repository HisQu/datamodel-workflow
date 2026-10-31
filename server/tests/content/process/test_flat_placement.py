"""Where module B's flattened plan places each step (W-13): the Workflow version that places
it itself and its key there, which a run's provenance names as its workflow step."""

from __future__ import annotations

from dmw.content.process.flattening import flatten_workflow
from tests.content.process.item_checks import support


def test_each_step_is_placed_by_the_workflow_version_around_it_under_its_own_key() -> None:
    repository = support.Repository()
    _prepare, main = support.pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert [flat.placement(step) for step in flat.steps] == [
        (support.reference(21), "expand"),
        (main, "again"),
    ]
