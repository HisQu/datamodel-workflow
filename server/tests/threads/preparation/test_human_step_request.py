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


_LABELLED: dict[str, object] = {
    "kind": "step",
    "definition": {
        "kind": "human",
        "name": "Check the marks",
        "description": "A participant checks the fictional marks.",
        "instructions": "Check what the check found.",
        "translations": {
            "de": {
                "name": "Die Markierungen prüfen",
                "description": "Eine Person prüft die erfundenen Markierungen.",
                "input_labels": {"annotation_check": "Prüfung der Annotationen"},
            }
        },
        "inputs": {"annotation_check": {"accepts": ["text"], "required": True}},
        "declared_inputs": [
            {
                "name": "annotation_check",
                "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
                "required": True,
                "label": "Check of the annotations",
                "description": "What the fictional check found.",
            }
        ],
        "response": {"kind": "text"},
    },
}


def test_the_request_names_each_input_by_its_declared_label_in_each_language() -> None:
    """The orchestrator, 4 Nov 14:10: on German pages the Run view named a person step's
    inputs by their slot keys ("Annotation check"), not by the step's declared labels
    ("Prüfung der Annotationen"), which the Workflow graph shows. The request records the
    authored label and its translations, as it records the instructions (W-22 T-1b), so the
    web app shows the reader's without reading the item; a step that authored no label for
    an input records none, and its words are the web app's (P-F)."""
    labelled = StepContent.model_validate(_LABELLED).definition
    assert isinstance(labelled, HumanStepDefinition)
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    step = OUTLINE.steps[1]

    request = human_step_request(labelled, step, view, {})
    derived = human_step_request(
        labelled.model_copy(update={"declared_inputs": None, "translations": None}), step, view, {}
    )

    (shown,) = request.inputs
    assert (shown.slot, shown.label) == ("annotation_check", "Check of the annotations")
    assert request.translations == {
        "de": RequestTranslation(input_labels={"annotation_check": "Prüfung der Annotationen"})
    }
    (plain,) = derived.inputs
    assert plain.label is None
    assert "label" not in plain.model_dump(mode="json"), "earlier requests keep their bytes"
