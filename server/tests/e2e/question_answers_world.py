"""A world for `just sandbox walk` where a Run's check step asks the data model's competency
questions of its extraction (K-9; Johannes, 30 Nov: which questions are answered on real
extractions): the seeded library's "Extraction: extract a unit's instance data" on a project
that pins it, run with the fake connector and no LLM, up to the unit review. Its data model
holds two questions: one the extraction answers, one it doesn't. Each expects what the project's
example gives, so its review merges them without an acknowledgement; a question with no query
yet would ask for one, and the spec tests show it instead.

- `checked`: the Run, its check step's report showing each question's answer.
- `question`: the first question's page, imported from a fictional export.
- `labels`: the project's label list, translated into German (P-21): one label in every text,
  one by its name alone.

    python -m tests.e2e.question_answers_world --sandbox-stage

Ada Fictional administers the project and hosts the Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from datetime import date
from typing import TYPE_CHECKING, Final

from dmw.content.process.translations import LabelListTranslation
from dmw.content.project.question_provenance import QuestionProvenance
from dmw.content.public.project import CompetencyQuestionContent, SolutionsExpectedResult
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import merge_reviewed, seed_library
from tests.api.routes.data.test_instance_data_routes import EX, MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.chat_correction_world import _waiting_review
from tests.e2e.library_project import PinnedProject, current_connector, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.threads.fictional_threads import LABELS

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

QUESTIONS: Final = (
    (
        "Which persons are named, and how?",
        f"SELECT ?person ?name WHERE {{ ?person <{EX}name> ?name }}",
        ("person", "name"),
        (("<http://dmw.example.invalid/id/ortwin>", '"Ortwin Fabelmann"'),),
    ),
    (
        "Which monasteries are there?",
        f"SELECT ?house WHERE {{ ?house a <{EX}Monastery> }}",
        ("house",),
        (),
    ),
)
"""Each with its variables and the rows the project's example gives (`EXAMPLE`); Ortwin's
extraction names him, as its own individual, and states no monastery."""


QUESTION_IDS: Final = tuple(f"019a0000-0000-7000-8000-00000000020{number}" for number in (1, 2))
GERMAN_LABELS: Final = LABELS.model_copy(
    update={
        "translations": {
            "de": LabelListTranslation(
                name="Fiktive Registerlabels",
                description="Personen und Orte des erfundenen Registers.",
                label_names={"person": "Person", "place": "Ort"},
                label_descriptions={"person": "Eine erfundene Person."},
                label_guidelines={"person": "Nur Namen markieren."},
            )
        }
    }
)


def _translate_labels(project: PinnedProject) -> None:
    replace: JsonValue = {
        "operation": "replace",
        "item_id": project.roles["label_list"],
        "content": GERMAN_LABELS.model_dump(mode="json"),
        "based_on": project.own("label_list").split("@", 1)[1],
    }
    merge_reviewed(project.demo.world, "The register's labels in German", [replace])


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    questions: list[JsonValue] = [
        {
            "operation": "create",
            "item_id": item_id,
            "content": CompetencyQuestionContent(
                kind="competency_question",
                question=question,
                provenance=QuestionProvenance(
                    export_date=date(2026, 10, 20),
                    original_id=f"fictional-{item_id[-1]}",
                    source_fields={"Author": "Ada Fictional"},
                ),
                sparql=sparql,
                example_answer=None,
                expected_result=SolutionsExpectedResult(
                    kind="solutions", variables=variables, rows=rows
                ),
                tags=("people",),
            ).model_dump(mode="json"),
        }
        for item_id, (question, sparql, variables, rows) in zip(
            QUESTION_IDS, QUESTIONS, strict=True
        )
    ]
    merge_reviewed(world, "The register's questions", questions)
    _translate_labels(project)
    with current_connector(world) as connector:
        checked, _ = _waiting_review(project, connector, "Extract Ortwin, his questions asked")
    project.demo.post(f"/threads/{checked}/detach", None, status=200)
    labels = project.own("label_list")
    pages = {
        "checked": f"/threads/{checked}",
        "labels": f"/items/{labels}",
        "question": f"/items/{project.demo.reference(QUESTION_IDS[0])}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
