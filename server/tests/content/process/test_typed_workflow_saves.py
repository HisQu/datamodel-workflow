"""A Workflow's `types` are checked against the project's model when it is saved
(processes.md P-18): the model at the change set's head, with the ontology modules the same
commit writes, and `validate_definition` reads the same rule. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, WorkflowContent
from dmw.content.public.project import CreateItem, OntologyModuleContent, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

pytestmark = pytest.mark.asyncio

AUTHOR: Final = UserId.generate()
EX: Final = "https://example.invalid/fictional#"
PREFIXES: Final = f"""@prefix ex: <{EX}> .
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""
TYPES: Final = PREFIXES + "ex:ReviewWorkflow a owl:Class ; rdfs:subClassOf dmwp:Workflow .\n"
MORE_TYPES: Final = TYPES + "ex:AuditWorkflow a owl:Class ; rdfs:subClassOf ex:ReviewWorkflow .\n"
REVIEW_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Review the persons",
            "description": "",
            "instructions": "Say whether the persons are complete.",
            "inputs": {},
            "response": {"kind": "text"},
        },
    }
)


def _workflow(step: str, *types: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Review persons",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "review",
                    "step": step,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
            "types": list(types),
        }
    )


def _new(view: ChangeSetView, kind: str) -> str:
    (reference,) = (str(item.new) for item in view.diff.items if item.kind.value == kind)
    return reference


async def test_types_are_checked_against_the_model_the_commit_leaves(
    content_module: ContentModule,
) -> None:
    project_id = ProjectId.generate()
    changes = content_module.project_change_sets
    module = OntologyModuleContent(kind="ontology_module", name="Process terms", turtle=TYPES)
    view = await changes.propose_change_set(
        project_id=project_id,
        title="Process terms and a step",
        edits=[CreateItem(module), CreateItem(REVIEW_STEP)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    step = _new(view, "step")
    module_ref = _new(view, "ontology_module")

    with pytest.raises(DmwError) as refused:
        await changes.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[CreateItem(_workflow(step, f"{EX}AuditWorkflow"))],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert "No class of the project's model" in str(refused.value.details)

    module_id = ItemId.parse(module_ref.split("@", 1)[0])
    typed = await changes.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(module_id, module.model_copy(update={"turtle": MORE_TYPES})),
            CreateItem(_workflow(step, f"{EX}AuditWorkflow", f"{EX}ReviewWorkflow")),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    assert _new(typed, "workflow"), "a class the same commit adds types the Workflow"

    problems = await content_module.process_items.validate_definition(
        project_id,
        ItemId.generate(),
        _workflow(step, f"{EX}AuditWorkflow").model_dump(mode="json", by_alias=True),
        at_commit=typed.diff.head,
    )
    assert problems == []
    loose = await content_module.process_items.validate_definition(
        project_id,
        ItemId.generate(),
        _workflow(step, f"{EX}Unicorn").model_dump(mode="json", by_alias=True),
        at_commit=typed.diff.head,
    )
    assert [problem.path for problem in loose] == ["content.types.0"]


STEP_TYPES: Final = (
    PREFIXES + "ex:ReviewStep a owl:Class ; rdfs:subClassOf dmwp:HumanStepDefinition .\n"
)


def _skeleton(*accepts: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Review a fictional result",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "review",
                    "accepts": list(accepts),
                    "required": True,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {},
                    "label": "Review",
                    "description": "",
                }
            ],
            "exports": {},
            "derived_from": None,
        }
    )


async def test_an_abstract_steps_classes_are_read_in_the_projects_model(
    content_module: ContentModule,
) -> None:
    """ADR-0043 D1, D6: an abstract step may accept a class of the project's vocabulary that
    the same commit, or the version it is saved on, declares; the save and `validate_definition`
    read the same type model (Sol r1 S1)."""
    project_id = ProjectId.generate()
    changes = content_module.project_change_sets
    module = OntologyModuleContent(kind="ontology_module", name="Step terms", turtle=STEP_TYPES)

    view = await changes.propose_change_set(
        project_id=project_id,
        title="Step terms and a skeleton",
        edits=[CreateItem(module), CreateItem(_skeleton(f"{EX}ReviewStep"))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert _new(view, "workflow"), "a class the same commit adds types the abstract step"
    problems = await content_module.process_items.validate_definition(
        project_id,
        ItemId.generate(),
        _skeleton(f"{EX}ReviewStep").model_dump(mode="json", by_alias=True),
        at_commit=view.diff.head,
    )
    assert problems == []
    unknown = await content_module.process_items.validate_definition(
        project_id,
        ItemId.generate(),
        _skeleton(f"{EX}Unicorn").model_dump(mode="json", by_alias=True),
        at_commit=view.diff.head,
    )
    assert [problem.path for problem in unknown] == ["content.steps.0.accepts.0"]
