"""A step that reads derived records, or the documents still without them, reads the Thread's
bound corpus version, so it declares that binding (workflow design 0.4, "Embed the corpus";
the E4 lead's finding, 2 Nov). Fictional definitions only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.steps import StepContent

if TYPE_CHECKING:
    from pydantic import JsonValue

TOOL: Final = "01a19dc1-0000-7000-8000-000000000001@" + "a" * 40


def _tool_step(inputs: dict[str, JsonValue], slots: dict[str, JsonValue]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Read records",
                "description": "",
                "tool": TOOL,
                "input_slots": slots,
                "inputs": inputs,
                "parameters": {},
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    )


def _declared(step: StepContent) -> set[str]:
    return {declared.name for declared in step_declarations(step.definition, None).inputs}


def test_documents_without_records_read_the_bound_corpus() -> None:
    """Spec: a `without_records` scope names documents of the bound corpus version."""
    step = _tool_step(
        {
            "units": {
                "source": "selector",
                "selector": {
                    "kind": "source_scope",
                    "version": 1,
                    "scope": {
                        "without_records": {
                            "kind": "corpus-vectors/1",
                            "within": {"corpus": "bound"},
                        }
                    },
                },
            }
        },
        {},
    )

    assert "corpus" in _declared(step)


def test_derived_records_read_the_bound_corpus() -> None:
    """Spec: `derived_records@1` freezes the complete set of the bound corpus version."""
    step = _tool_step(
        {
            "candidates": {"source": "input", "input": "candidates"},
            "records": {
                "source": "selector",
                "selector": {
                    "kind": "derived_records",
                    "version": 1,
                    "record_kind": "corpus-vectors/1",
                    "documents_of": "candidates",
                },
            },
        },
        {"candidates": {"accepts": ["item_refs"], "required": True}},
    )

    assert "corpus" in _declared(step)
