"""Spec (E4; Sol r2 N1): a step that reads the Run's selection as a scope declares the
Run's subject as an input that takes several corpus entries, so the start form keeps the
entries a person chose, however deep in the scope the selection sits. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.public.process import BaseType, StepContent
from dmw.threads.preparation.step_catalogue.batch_catalogue import BATCH_TOOLS, PLAN_BATCHES

if TYPE_CHECKING:
    from pydantic import JsonValue


def _planner(scope: JsonValue) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Plan the fictional batches",
                "description": "",
                "tool": str(PLAN_BATCHES),
                "inputs": {
                    "units": {
                        "source": "selector",
                        "selector": {"kind": "source_scope", "version": 1, "scope": scope},
                    }
                },
                "input_slots": {},
                "parameters": {},
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    )


def _accepts(scope: JsonValue) -> dict[str, set[tuple[str, bool]]]:
    declared = step_declarations(_planner(scope).definition, BATCH_TOOLS[PLAN_BATCHES])
    return {
        declaration.name: {(kind.type, kind.many) for kind in declaration.accepts}
        for declaration in declared.inputs
    }


@pytest.mark.parametrize(
    ("scope", "asks_for_a_subject"),
    [
        ({"selection": "bound"}, True),
        ({"union": [{"documents": ["fictional-key"]}, {"selection": "bound"}]}, True),
        ({"segments": {"type": "regest", "within": {"selection": "bound"}}}, True),
        ({"without_records": {"kind": "corpus-vectors/1", "within": {"selection": "bound"}}}, True),
        ({"corpus": "bound"}, False),
    ],
)
def test_a_scope_that_reads_the_selection_asks_for_the_runs_entries(
    scope: JsonValue, *, asks_for_a_subject: bool
) -> None:
    inputs = _accepts(scope)
    if asks_for_a_subject:
        assert (BaseType.CORPUS_ENTRY.value, True) in inputs["subject"]
        assert "corpus" in inputs
    else:
        assert "subject" not in inputs
