"""Spec: Q1 option A (Johannes, 3 Nov, 09:06, via the orchestrator; IM-THREAD, "changeable per Run
like any input", 29 Oct): every part a step's prompt fills from one project item (its guideline,
label list, corpus description) is a step input that defaults to what the step reads, by the
project's role or the item it names, so a Run can give another version of it. Pure: module B's
declarations and plans, over fictional definitions."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.declarations.input_sources import WiringFacts, step_plans
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.steps import AgentStepDefinition
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.threads.fictional_threads import annotation_step

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.input_sources import PlannedInput, StepPlan

TYPES: Final = core_types()
LABELS_ITEM: Final = str(ItemId.generate())
PICKED_GUIDELINE: Final = f"{ItemId.generate()}@{'d' * 40}"


def _step() -> AgentStepDefinition:
    """The fictional annotation step: the entry, a label list it names by item, and a
    guideline it reads through the project's role."""
    step = annotation_step(f"{ItemId.generate()}@{'b' * 40}", LABELS_ITEM, required=False)
    definition = step.definition
    assert isinstance(definition, AgentStepDefinition)
    guideline = {
        "source": "selector",
        "selector": {"kind": "item", "version": 1, "item": {"role": "annotation_guideline"}},
    }
    placeholders = {**definition.model_dump(mode="json")["placeholders"], "guideline": guideline}
    return AgentStepDefinition.model_validate(
        {**definition.model_dump(mode="json"), "placeholders": placeholders}
    )


def _plan(
    values: dict[str, JsonValue] | None = None,
    defaults: dict[str, JsonValue] | None = None,
    bound_roles: frozenset[str] | None = None,
) -> StepPlan:
    definition = _step()
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    flat = FlatWorkflow(
        workflow=reference,
        steps=(
            FlatStep(
                key="annotate",
                step=reference,
                definition=definition,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            ),
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        outcome_conditions=None,
    )
    facts = WiringFacts(
        values=MappingProxyType({f"annotate.{k}": v for k, v in (values or {}).items()}),
        bound_roles=bound_roles,
    )
    declarations = {"annotate": step_declarations(definition, None)}
    defaults_by_destination = {f"annotate.{k}": v for k, v in (defaults or {}).items()}
    (plan,) = step_plans(flat, declarations, defaults_by_destination, facts, types=TYPES)
    return plan


def _input(plan: StepPlan, name: str) -> PlannedInput:
    (found,) = [item for item in plan.inputs if item.declaration.name == name]
    return found


def test_each_part_read_from_one_project_item_is_an_optional_input_of_that_kind() -> None:
    inputs = {item.name: item for item in step_declarations(_step(), None).inputs}

    guideline, labels = inputs["guideline"], inputs["labels"]
    assert (guideline.required, labels.required) == (False, False)
    assert guideline.default == {"role": "annotation_guideline"}
    assert labels.default == {"item": LABELS_ITEM}
    assert [accepted.type for accepted in labels.accepts] == [
        item_class(ProjectItemKind.LABEL_LIST)
    ]
    assert "document" not in inputs, "the entry is the Thread's subject, not an item read"


def test_the_step_reads_its_own_item_until_a_run_gives_another() -> None:
    unchanged = _input(_plan(), "guideline")
    assert (unchanged.source, unchanged.value) == (
        ValueSource.PROJECT_ITEM,
        {"role": "annotation_guideline"},
    )
    assert unchanged.takes_item
    assert not unchanged.asks_person
    assert not [reason for reason in _plan().reasons if reason.input in {"guideline", "labels"}]

    picked = _input(_plan(values={"guideline": PICKED_GUIDELINE}), "guideline")
    assert (picked.source, picked.value) == (ValueSource.RUN_VALUE, PICKED_GUIDELINE)


# Spec: Johannes, 3 Nov, 09:40: "Defaults don't overrule project settings. Defaults can be that
# it is a project setting". For a part read through a role: the Run's value, then the project's
# setting, then a fixed default only where the project assigns nothing to the role. A part the
# step names by item keeps D4's order.
def test_the_projects_setting_comes_before_a_fixed_default_and_a_run_value_before_both() -> None:
    fixed = f"{ItemId.generate()}@{'e' * 40}"
    bound = _input(
        _plan(defaults={"guideline": fixed}, bound_roles=frozenset({"annotation_guideline"})),
        "guideline",
    )
    assert (bound.source, bound.value) == (
        ValueSource.PROJECT_ITEM,
        {"role": "annotation_guideline"},
    )

    unbound = _input(_plan(defaults={"guideline": fixed}, bound_roles=frozenset()), "guideline")
    assert (unbound.source, unbound.value) == (ValueSource.WORKFLOW_DEFAULT, fixed)

    given = _input(
        _plan(
            values={"guideline": PICKED_GUIDELINE},
            defaults={"guideline": fixed},
            bound_roles=frozenset({"annotation_guideline"}),
        ),
        "guideline",
    )
    assert (given.source, given.value) == (ValueSource.RUN_VALUE, PICKED_GUIDELINE)

    named = f"{ItemId.generate()}@{'f' * 40}"
    by_item = _input(_plan(defaults={"labels": named}, bound_roles=frozenset()), "labels")
    assert (by_item.source, by_item.value) == (ValueSource.WORKFLOW_DEFAULT, named)
