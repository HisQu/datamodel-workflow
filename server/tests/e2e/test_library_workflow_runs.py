"""Every Workflow the DMW library ships has an end-to-end run in `test_library_*_runs.py`, one
test each, but those `EXCLUDED` with their reason (Johannes, 2 Nov 2026: "Ok but only if the
processes that are up now already proofed to work")."""

from __future__ import annotations

from tests.e2e import (
    test_library_authoring_runs,
    test_library_corpus_and_memory_runs,
    test_library_knowledge_runs,
    test_library_modelling_runs,
)
from tests.e2e.library_project import EXCLUDED, library_workflows

RUN_MODULES = (
    test_library_modelling_runs,
    test_library_authoring_runs,
    test_library_knowledge_runs,
    test_library_corpus_and_memory_runs,
)


def test_every_library_workflow_has_a_run() -> None:
    """A Workflow added to the library without a run of its own fails this test."""
    shipped = library_workflows()
    runs = [workflow for module in RUN_MODULES for workflow in module.RUNS]
    assert len(runs) == len(set(runs)), "one run per Workflow"
    assert set(EXCLUDED) <= set(shipped), "an exclusion names a shipped Workflow"
    missing = sorted(name for item, name in shipped.items() if item not in {*runs, *EXCLUDED})
    assert not missing, f"library Workflows without a run: {missing}"
    assert set(runs) <= set(shipped) - set(EXCLUDED), "a run names a shipped Workflow"
