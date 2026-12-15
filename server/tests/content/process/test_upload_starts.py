"""Which Workflows an upload starts: one that reads the bound source version and declares no
required input, since an upload brings nothing but its files (the orchestrator, 14 Dec,
option 1). The upload form, the upload route and the repin of import connections read this
one rule through the Workflow listing."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.kernel.refs import VersionRef
from tests.seed.annual_reports_files import definitions_of, loaded_items

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition

LIBRARY_LAYER: Final = Path(__file__).resolve().parents[3] / "seed" / "library" / "items"
INGEST_TEXT_DOCUMENTS = "Ingest text documents"
RECORDS_IMPORT = "Update the corpus from document records"
IMPROVE_THE_SEGMENTATION = "Improve the segmentation"


def _flat(
    workflow: WorkflowContent, every: dict[VersionRef, ProcessContent]
) -> Iterator[StepDefinition]:
    """Its steps' definitions, a nested Workflow's included, as a run flattens them."""
    for use in workflow.steps:
        if not isinstance(use, StepUse):
            continue
        placed = every[VersionRef.parse(use.step)]
        if isinstance(placed, StepContent):
            yield placed.definition
        elif isinstance(placed, WorkflowContent):
            yield from _flat(placed, every)


def _library_workflows() -> tuple[dict[str, WorkflowContent], dict[VersionRef, ProcessContent]]:
    every = definitions_of(loaded_items(LIBRARY_LAYER))
    named = {
        content.name: content for content in every.values() if isinstance(content, WorkflowContent)
    }
    return named, every


def test_an_upload_starts_both_shipped_imports_and_nothing_else_of_the_library() -> None:
    named, every = _library_workflows()
    started = {
        name
        for name, workflow in named.items()
        if workflow.starts_from_an_upload(_flat(workflow, every))
    }
    assert started == {INGEST_TEXT_DOCUMENTS, RECORDS_IMPORT}


def test_a_workflow_that_needs_more_than_the_upload_is_not_started_by_one() -> None:
    named, every = _library_workflows()
    improve = named[IMPROVE_THE_SEGMENTATION]
    assert any(declared.required for declared in improve.declared_inputs or ())
    assert not improve.starts_from_an_upload(_flat(improve, every))
    undeclared = improve.model_copy(update={"declared_inputs": None})
    assert undeclared.starts_from_an_upload(_flat(undeclared, every))
