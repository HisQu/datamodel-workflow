"""A step that reads the ontology may also read which modules and releases its version holds
(`list_ontology_modules`, Daniel's D-4, issue #247): the versions come from the modules and
their pins, not from a guideline's text, for every shipped step without a new step version.
Pure; the library's own extraction step."""

from __future__ import annotations

from pathlib import Path

from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.project.item_files import read_item_file
from dmw.threads.preparation.step_catalogue.catalogue import step_dmw_tools

LIBRARY_STEPS = Path(__file__).resolve().parents[3] / "seed" / "library" / "items" / "steps"


def _definition(file_name: str) -> AgentStepDefinition:
    content = read_item_file((LIBRARY_STEPS / file_name).read_bytes()).content
    assert isinstance(content, StepContent)
    assert isinstance(content.definition, AgentStepDefinition)
    return content.definition


def test_a_step_that_reads_the_ontology_may_list_its_modules_and_their_releases() -> None:
    step = _definition("extract-instance-data-from-the-entry.json")
    assert "list_ontology_modules" not in step.tools.dmw

    assert "list_ontology_modules" in step_dmw_tools(step)


def test_a_step_that_reads_no_ontology_gets_no_ontology_read() -> None:
    step = _definition("extract-instance-data-from-the-entry.json")
    without = step.model_copy(
        update={"tools": step.tools.model_copy(update={"dmw": ("read_source_text",)})}
    )

    assert "list_ontology_modules" not in step_dmw_tools(without)
