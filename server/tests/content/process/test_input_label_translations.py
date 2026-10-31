"""Spec: the product lead, 31 Oct (PK-4+5 1a taste round, I1): a translation's input label shows
in its language for every input, derived or authored, and the authored label stays the source
text, on a start plan as on a listing (`test_display_translations.py`). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.content.project_content.declaration_bodies import (
    AskedInputBody,
    StepPlanBody,
)
from dmw.api.routes.content.project_content.process_contracts import PreparedInputBody
from dmw.content.process.declarations.fitting import PreparedInput, ValueSource
from dmw.content.process.declarations.input_sources import AskedInput, PlannedInput, StepPlan
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.translations import Translation

if TYPE_CHECKING:
    from collections.abc import Mapping

RESULT_TYPE = {"type": "https://w3id.org/hisqu/dmw/process#RecordedResult"}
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
