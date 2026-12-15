"""Spec: the product lead, 31 Oct (PK-4+5 1a taste round, I1): a translation's input label shows
in its language for every input, derived or authored, and the authored label stays the source
text, on a start plan as on a listing (`test_display_translations.py`). Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.content.project_content.declaration_bodies import (
    AskedInputBody,
    StepPlanBody,
)
from dmw.api.routes.content.project_content.process_contracts import (
    PreparedInputBody,
    PreparedWorkflowBody,
)
from dmw.api.routes.content.project_content.process_listing_bodies import WorkflowListingEntryBody
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import (
    PreparedInput,
    Readiness,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.input_sources import AskedInput, PlannedInput, StepPlan
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.content.process.flattening.plan import FlatStep, FlatWorkflow
from dmw.content.process.translations import Translation
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.content.services.process.process_listing import WorkflowListingEntry
from dmw.content.services.process.workflow_preparation import PreparedWorkflow
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import annotation_step, proposal_step
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Mapping

RESULT_TYPE = {"type": "https://w3id.org/hisqu/dmw/process#ResultReference"}
DECLARED = {
    "name": "result",
    "accepts": [RESULT_TYPE],
    "required": True,
    "label": "Proposed result",
    "description": "The result to decide.",
}
TRANSLATIONS = {
    "de": Translation(
        name="Fiktive Annahme", description="", input_labels={"result": "Vorgeschlagenes Ergebnis"}
    )
}


def _start_form_label(translations: Mapping[str, Translation] | None, language: str) -> str:
    declaration = WorkflowInputDeclaration.model_validate(
        {**DECLARED, "destination": "accept.result"}
    )
    prepared = PreparedInput(declaration, ValueSource.MISSING, None, None)
    return PreparedInputBody.of_prepared(prepared, translations, language).label


def _step_plan_labels(translations: Mapping[str, Translation] | None, language: str) -> set[str]:
    planned = PlannedInput(
        InputDeclaration.model_validate(DECLARED),
        ValueSource.MISSING,
        None,
        None,
        None,
        takes_value=True,
        translations=translations,
    )
    plan = StepPlan("accept", "Fictional acceptance", "human", (planned,), (), ())
    body = StepPlanBody.of(plan, language)
    asked = AskedInputBody.of_asked(AskedInput(step_key="accept", input=planned), language)
    return {body.inputs[0].label, asked.label}


@pytest.mark.parametrize(
    ("translations", "language", "label"),
    [
        pytest.param(TRANSLATIONS, "de", "Vorgeschlagenes Ergebnis", id="German, translated"),
        pytest.param(TRANSLATIONS, "de-AT", "Vorgeschlagenes Ergebnis", id="primary language"),
        pytest.param(TRANSLATIONS, "en", "Proposed result", id="English: the source text"),
        pytest.param(None, "de", "Proposed result", id="no translation: the source text"),
    ],
)
def test_an_authored_input_label_shows_in_the_readers_language_on_a_start_plan(
    translations: Mapping[str, Translation] | None, language: str, label: str
) -> None:
    assert _start_form_label(translations, language) == label
    assert _step_plan_labels(translations, language) == {label}


@pytest.mark.parametrize(
    ("language", "label"), [("de", "Vorgeschlagenes Ergebnis"), ("en", "Proposed result")]
)
def test_the_start_forms_schema_titles_its_inputs_by_the_same_labels(
    language: str, label: str
) -> None:
    """Sol r10, R1: the form's JSON Schema titles say what the input bodies say."""
    declaration = WorkflowInputDeclaration.model_validate(
        {**DECLARED, "destination": "accept.result"}
    )
    prepared = PreparedInput(declaration, ValueSource.MISSING, None, None)
    planned = PlannedInput(
        InputDeclaration.model_validate({**DECLARED, "name": "note"}),
        ValueSource.MISSING,
        None,
        None,
        None,
        takes_value=True,
        translations={
            "de": Translation(name="Schritt", description="", input_labels={"note": "Notiz"})
        },
    )
    asked = AskedInput(step_key="accept", input=planned)
    entry = WorkflowListingEntry(
        reference=VersionRef.parse(f"{ItemId.generate()}@{'a' * 40}"),
        name="Fictional acceptance",
        description="",
        step_count=1,
        declarations=WorkflowDeclarations(
            inputs=(declaration,), outputs=(), inputs_derived=False, resolved=True
        ),
        step_declarations={},
        flat=None,
        workflow_defaults={},
        kind_class="https://w3id.org/hisqu/dmw/process#Workflow",
        translations=TRANSLATIONS,
    )
    workflow = PreparedWorkflow(
        entry=entry,
        readiness=Readiness(inputs=(prepared,), reasons=()),
        steps=(),
        asked=(asked,),
        form_schema=form_schema((prepared,), core_types(), (asked,)),
    )

    body = PreparedWorkflowBody.of(workflow, language)
    titles = {
        key: at(body.form_schema, "properties", key, "title") for key in ("result", "accept.note")
    }

    assert titles == {
        "result": label,
        "accept.note": "Notiz" if language == "de" else "Proposed result",
    }
    assert body.inputs[0].label == label


@pytest.mark.parametrize(
    ("workflow_label", "workflow_translations", "language", "label"),
    [
        pytest.param(
            "Proposed result",
            {},
            "de",
            "Ergebnis zur Entscheidung",
            id="no Workflow translation: the step's",
        ),
        pytest.param(
            "Proposed result",
            {"de": Translation(name="Fiktive Annahme", description="")},
            "de",
            "Ergebnis zur Entscheidung",
            id="a Workflow translation without the input: the step's",
        ),
        pytest.param(
            "Proposed result",
            TRANSLATIONS,
            "de",
            "Vorgeschlagenes Ergebnis",
            id="the Workflow's own wins",
        ),
        pytest.param("Proposed result", {}, "en", "Proposed result", id="English: the source"),
        pytest.param(
            "Customer name",
            {},
            "de",
            "Customer name",
            id="an authored label of its own keeps its words (Sol review)",
        ),
    ],
)
def test_a_workflow_input_reads_the_label_of_the_step_input_it_fills_where_it_has_none(
    workflow_label: str,
    workflow_translations: Mapping[str, Translation],
    language: str,
    label: str,
) -> None:
    """The orchestrator's item 2 of 3 Nov ("Nimmt Subject." on a German page): a Workflow input
    the Workflow does not translate shows the translated label of the step input it fills, its
    destination, on the listing and on the start form, where its label is that step input's
    own; a label the Workflow authored differently is not the step's, so it stays."""
    step = proposal_step(f"{ItemId.generate()}@{'b' * 40}").definition.model_copy(
        update={
            "declared_inputs": (InputDeclaration.model_validate(DECLARED),),
            "translations": {
                "de": Translation(
                    name="Fiktiver Schritt",
                    description="",
                    input_labels={"result": "Ergebnis zur Entscheidung"},
                )
            },
        }
    )
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    flat = FlatWorkflow(
        workflow=reference,
        steps=(
            FlatStep(
                key="accept",
                step=reference,
                definition=step,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            ),
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        resolved_outcomes=None,
    )
    declaration = WorkflowInputDeclaration.model_validate(
        {**DECLARED, "label": workflow_label, "destination": "accept.result"}
    )
    entry = WorkflowListingEntry(
        reference=reference,
        name="Fictional acceptance",
        description="",
        step_count=1,
        declarations=WorkflowDeclarations(
            inputs=(declaration,), outputs=(), inputs_derived=False, resolved=True
        ),
        step_declarations={"accept": step_declarations(step, None)},
        flat=flat,
        workflow_defaults={},
        kind_class="https://w3id.org/hisqu/dmw/process#Workflow",
        translations=workflow_translations,
    )
    prepared = PreparedInput(declaration, ValueSource.MISSING, None, None)
    workflow = PreparedWorkflow(
        entry=entry,
        readiness=Readiness(inputs=(prepared,), reasons=()),
        steps=(),
        asked=(),
        form_schema=form_schema((prepared,), core_types(), ()),
    )

    assert WorkflowListingEntryBody.of(entry, None, language).inputs[0].label == label
    assert PreparedWorkflowBody.of(workflow, language).inputs[0].label == label


def test_a_listed_input_names_the_thread_binding_it_fills() -> None:
    """The hand-over of 14 Dec, item C ("Nimmt Subject und Frage." on a German page): a
    hand-made step has no translations, so the listing says which input is the document the
    Run works on, and the web names it in the reader's language; an input a value fills
    names none."""
    step = annotation_step(f"{ItemId.generate()}@{'d' * 40}", str(ItemId.generate())).definition
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    flat = FlatWorkflow(
        workflow=reference,
        steps=(
            FlatStep(
                key="annotate",
                step=reference,
                definition=step,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            ),
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        resolved_outcomes=None,
    )
    declared = step_declarations(step, None)
    inputs = tuple(
        WorkflowInputDeclaration.model_validate(
            {**item.model_dump(mode="json"), "destination": f"annotate.{item.name}"}
        )
        for item in declared.inputs
    )
    entry = WorkflowListingEntry(
        reference=reference,
        name="Fictional annotation",
        description="",
        step_count=1,
        declarations=WorkflowDeclarations(
            inputs=inputs, outputs=(), inputs_derived=True, resolved=True
        ),
        step_declarations={"annotate": declared},
        flat=flat,
        workflow_defaults={},
        kind_class="https://w3id.org/hisqu/dmw/process#Workflow",
    )

    listed = WorkflowListingEntryBody.of(entry, None, "de").inputs
    assert {item.name: item.binding for item in listed} == {"subject": "subject", "labels": None}
