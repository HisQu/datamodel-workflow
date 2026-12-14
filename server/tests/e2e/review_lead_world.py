"""The world of the review-lead walk (14 Dec) for `just sandbox walk`: two modelling Runs of the
seeded project, each waiting on the review of a change set its scripted agent proposed, with no
LLM, as the review-path walk's do.

- `notes`: scope notes in English and German on ten classes and two properties, nothing else,
  as the 14 Dec live review had: what the review shows first, and that nothing that uses the
  terms is told of a change of meaning.
- `mixed`: scope notes on three terms and one real change of meaning beside them (a class
  moved under another superclass), which leads the review.

    python -m tests.e2e.review_lead_world --sandbox-stage

Fictional people, terms and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import seed_demo
from tests.e2e.review_path_world import review_in
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

NOTES: Final = {
    "Person": (
        "Not a group or an office: one human being.",
        "Keine Gruppe und kein Amt: ein einzelner Mensch.",
    ),
    "Institution": (
        "Not a building: the body that acts.",
        "Kein Gebäude: die Körperschaft, die handelt.",
    ),
    "Church": (
        "The church as an institution, not its building.",
        "Die Kirche als Einrichtung, nicht ihr Gebäude.",
    ),
    "Monastery": (
        "A community under a rule, not its site.",
        "Eine Gemeinschaft unter einer Regel, nicht ihr Ort.",
    ),
    "Diocese": (
        "The bishop's district, not the see's city.",
        "Der Sprengel des Bischofs, nicht die Bischofsstadt.",
    ),
    "Office": (
        "The position held, not the person holding it.",
        "Die Stellung, nicht die Person, die sie innehat.",
    ),
    "Petition": (
        "The request as sent, not its outcome.",
        "Die Bitte, wie sie eingereicht wurde, nicht ihr Ergebnis.",
    ),
    "Grant": (
        "What was granted, not the request for it.",
        "Das Gewährte, nicht die Bitte darum.",
    ),
    "Provision": (
        "Appointment to a benefice, not its income.",
        "Die Verleihung einer Pfründe, nicht ihr Ertrag.",
    ),
    "Benefice": (
        "The office with its income, not the church building.",
        "Das Amt mit seinem Ertrag, nicht das Kirchengebäude.",
    ),
    "petitioner": (
        "Who asks, not on whose behalf.",
        "Wer bittet, nicht für wen.",
    ),
    "requests": (
        "What is asked for, not what is granted.",
        "Was erbeten wird, nicht was gewährt wird.",
    ),
}
"""Fictional scope notes: what each term does not cover, in English and German."""
DESCRIPTION: Final = (
    "Adds an English and German skos:scopeNote to twelve terms of the petitions module. None of "
    "them had a scope note before. Each note says what the term does not cover or how it differs "
    "from its nearest neighbour, so that annotators tell them apart."
)


def _notes(names: tuple[str, ...]) -> str:
    return "".join(
        f'pet:{name} skos:scopeNote "{NOTES[name][0]}"@en , "{NOTES[name][1]}"@de .\n'
        for name in names
    )


MIXED: Final = (
    _notes(("Person", "Petition", "requests"))
    + "pet:Provision rdfs:subClassOf pet:Confirmation .\n"
)
"""Three noted terms and one class moved under a second superclass: a change of meaning."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    demo = seed_demo(world)
    notes_run, notes = review_in(
        demo,
        turtle=_notes(tuple(NOTES)),
        title="Scope notes for twelve terms",
        description=DESCRIPTION,
    )
    mixed_run, mixed = review_in(
        demo, turtle=MIXED, title="Scope notes and a provision that confirms", description=""
    )
    pages = {
        "notes": f"/reviews/{notes}",
        "notes-run": f"/threads/{notes_run}",
        "mixed": f"/reviews/{mixed}",
        "mixed-run": f"/threads/{mixed_run}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs and their reviews
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
