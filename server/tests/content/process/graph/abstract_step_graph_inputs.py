"""Fictional process items with abstract steps for the process graph tests (ADR-0043 D8): a
skeleton with an abstract step, and a Workflow that binds it to a seed step with a wire of its
own, so the graph writes every term of abstract steps."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.vocabulary_types import STEP_CLASS
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue


def abstract_step_versions(seed: list[ProcessItemVersion]) -> list[ProcessItemVersion]:
    """A skeleton with an abstract step, and a Workflow that binds it to a seed step with a
    wire of its own (ADR-0043 D8): the graph writes every term of abstract steps."""
    step = next(version for version in seed if version.kind is ProjectItemKind.STEP)
    abstract: JsonValue = {
        "key": "produce",
        "accepts": [STEP_CLASS],
        "required": True,
        "role": "main",
        "start": "automatic",
        "input_bindings": {},
        "label": "Produce",
        "description": "",
    }
    skeleton = ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40)),
        content=WorkflowContent.model_validate(
            {
                "kind": "workflow",
                "name": "Develop a fictional result",
                "description": "",
                "structure": {"kind": "sequence"},
                "steps": [abstract],
                "exports": {"result": {"from_step": "produce", "part": "result"}},
                "derived_from": None,
            }
        ),
    )
    binding = {
        "definition": str(step.reference),
        "input_bindings": {"subject": {"from_step": "ask", "part": "result"}},
    }
    binder = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Bind a fictional result",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "ask",
                    "step": str(step.reference),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                },
                {
                    "key": "develop",
                    "workflow": str(skeleton.reference),
                    "role": "main",
                    "definitions": {"produce": binding},
                },
            ],
            "exports": {},
            "derived_from": None,
        }
    )
    reference = VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40))
    return [skeleton, ProcessItemVersion(reference=reference, content=binder)]
