"""Spec: RL-2 extends P-21: translated step labels reach item reads and the process graph."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.project.item_files import display_name
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.json_forms import readable_json_bytes
from tests.content.process.graph.process_shape_cases import IRIS, graph_of, new_version
from tests.content.process.test_vocabulary_types import LIMITS

STEPS: Final = Path(__file__).parents[3] / "seed/library/items/steps"
GERMAN: Final = {"name": "Fiktiven Schritt ausführen", "description": "Bearbeitet fiktive Daten."}


@pytest.mark.parametrize(
    "file",
    ["expand-abbreviations", "review-the-change", "assess-the-result", "talk-with-the-agent"],
)
def test_each_step_kind_preserves_translations_and_shows_the_requested_language(file: str) -> None:
    original = json.loads((STEPS / f"{file}.json").read_bytes())
    stored = parse_definition(readable_json_bytes({**original, "translations": {"de": GERMAN}}))
    serialized = serialise_definition(stored.item_id, stored.content, LIMITS)
    assert parse_definition(serialized).content == stored.content
    assert display_name(ProjectItemKind.STEP, serialized, "de-AT") == GERMAN["name"]
    assert display_name(ProjectItemKind.STEP, serialized, "fr") == original["name"]
    version = new_version(stored.content)
    body = ItemVersionBody.of(version, "de")
    assert (body.name, body.description) == (GERMAN["name"], GERMAN["description"])
    assert body.definition == stored.content, "the editor keeps the original source text"
    subject = f"<{IRIS.item_version(version.reference).value}>"
    triples = graph_of([version]).decode()
    assert f'{subject} <https://schema.org/name> "{GERMAN["name"]}"@de' in triples
    assert f'{subject} <https://schema.org/description> "{GERMAN["description"]}"@de' in triples


def test_every_shipped_step_has_german_source_translations() -> None:
    assert list(STEPS.glob("*.json")), "the library ships steps"
    untranslated = [
        path.name
        for path in STEPS.glob("*.json")
        if "de" not in json.loads(path.read_bytes()).get("translations", {})
    ]
    assert untranslated == []


# Spec: T-1b/P-21: person-step instructions use the requested language, with the same
# regional/source fallback as labels; authoring and historical files keep their words.
@pytest.mark.parametrize(
    ("language", "expected"), [("de-AT", "Prüfen Sie den Text."), ("fr", "Check the text.")]
)
@pytest.mark.parametrize("has_instructions", [True, False])
def test_person_step_instructions_are_displayed_without_rewriting_the_source(
    language: str, expected: str, *, has_instructions: bool
) -> None:
    original = json.loads((STEPS / "describe-the-request.json").read_bytes())
    translation = {
        **GERMAN,
        **({"instructions": "Prüfen Sie den Text."} if has_instructions else {}),
    }
    stored = parse_definition(
        readable_json_bytes(
            {
                **original,
                "instructions": "Check the text.",
                "translations": {"de": translation},
            }
        )
    )
    serialized = serialise_definition(stored.item_id, stored.content, LIMITS)
    assert json.loads(serialized)["translations"]["de"] == translation
    body = ItemVersionBody.of(new_version(stored.content), language)
    assert body.instructions == (expected if has_instructions else "Check the text.")
    assert body.definition == stored.content


def test_every_shipped_person_step_has_german_instructions() -> None:
    # Spec: T-1b: all library person-step instructions are available in German.
    missing = [
        path.name
        for path in STEPS.glob("*.json")
        if (step := json.loads(path.read_bytes())).get("kind") == "human"
        and not step.get("translations", {}).get("de", {}).get("instructions")
    ]
    assert missing == []
