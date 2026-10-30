"""Spec: W-22 T-1b (the product lead's brief, 30 Oct): a person step's request records what it
shows in the pinned definition's other languages, so the web app reads no item per entry; a
definition without translations records none, and the request keeps the bytes it had. Pure;
fictional texts."""

from __future__ import annotations

from dmw.content.public.process import HumanStepDefinition, StepContent
from dmw.threads.domain.entries import RequestTranslation
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.turn_inputs import human_step_request
from tests.threads.log_builder import OUTLINE, LogBuilder

_STEP = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Decide on the marks",
            "description": "A participant decides on the fictional marks.",
            "instructions": "Decide whether the marks hold.",
            "translations": {
                "de": {
                    "name": "Über die Markierungen entscheiden",
                    "description": "Eine Person entscheidet über die erfundenen Markierungen.",
                    "instructions": "Entscheiden Sie, ob die Markierungen stimmen.",
                    "choice_labels": {"hold": "Stimmen"},
                },
                "fr": {"name": "Décider", "description": "Une personne décide."},
            },
            "inputs": {},
            "response": {"kind": "choice", "options": [{"key": "hold", "label": "Hold"}]},
        },
    }
)


def test_the_request_records_the_definitions_translations_of_what_it_shows() -> None:
    definition = _STEP.definition
    assert isinstance(definition, HumanStepDefinition)
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    step = OUTLINE.steps[1]

    request = human_step_request(definition, step, view, {})
    plain = human_step_request(definition.model_copy(update={"translations": None}), step, view, {})

    assert request.translations == {
        "de": RequestTranslation(
            instructions="Entscheiden Sie, ob die Markierungen stimmen.",
            choice_labels={"hold": "Stimmen"},
        )
    }, "a language that translates neither instructions nor choices adds nothing"
    assert request.instructions == "Decide whether the marks hold.", "the source stays as it was"
    assert plain.translations is None
    assert "translations" not in plain.model_dump(mode="json"), "earlier requests keep their bytes"
