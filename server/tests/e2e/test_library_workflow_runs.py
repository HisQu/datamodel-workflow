"""Every Workflow the DMW library ships has an end-to-end run in `test_library_*_runs.py`, one
test each (Johannes, 2 Nov 2026: "Ok but only if the processes that are up now already proofed
to work"). A Workflow the library no longer runs is retired through `seed.json`, which takes it
out of `items/`. Each module's `RUNS` maps a Workflow to the test function that runs it, so a
test removed from its module breaks that module's import."""

from __future__ import annotations

from tests.e2e import (
    test_library_authoring_runs,
    test_library_corpus_and_memory_runs,
    test_library_knowledge_runs,
    test_library_modelling_runs,
    test_library_redesign_knowledge_runs,
    test_library_redesign_modelling_runs,
    test_library_redesign_question_runs,
    test_library_segmentation_runs,
    test_library_upstream_proposal_runs,
)
from tests.e2e.library_project import library_workflows

RUN_MODULES = (
    test_library_modelling_runs,
    test_library_redesign_question_runs,
    test_library_authoring_runs,
    test_library_knowledge_runs,
    test_library_corpus_and_memory_runs,
    test_library_redesign_knowledge_runs,
    test_library_redesign_modelling_runs,
    test_library_upstream_proposal_runs,
    test_library_segmentation_runs,
)


def test_every_library_workflow_has_a_run() -> None:
    """A Workflow added to the library without a test of its own fails this test."""
    shipped = library_workflows()
    runs = [
        (workflow, module, test) for module in RUN_MODULES for workflow, test in module.RUNS.items()
    ]
    for workflow, module, test in runs:
        assert test.__name__.startswith("test_"), f"{shipped.get(workflow)}: {test.__name__}"
        assert getattr(module, test.__name__) is test, f"{test.__name__} is collected there"
    workflows = [workflow for workflow, _, _ in runs]
    assert len(workflows) == len(set(workflows)), "one Workflow per test"
    assert len({test for _, _, test in runs}) == len(runs), "one test per Workflow"
    missing = sorted(name for item, name in shipped.items() if item not in workflows)
    assert not missing, f"library Workflows without a run: {missing}"
    assert set(workflows) <= set(shipped), "a run names a shipped Workflow"
