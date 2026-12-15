"""Spec: a label list's texts in the app's languages (processes.md P-21; the owner, 15 Dec: "I18n
all stuff you add to ui anyways ... no patchwork system, no split brain, differentiation of
concerns and single sources of truth"). The list's own words are the source text; a translation
gives the list's name and description and each label's name, description and guidelines in one
more language. A reader reads them in their language, field by field falling back to the source
text; keys, examples and ontology terms have no language. A list stored before translations reads
and writes unchanged. Fictional texts only."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pytest
from pydantic import ValidationError

from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.process.label_lists import LabelListContent
from dmw.content.project.item_files import display_name
from dmw.content.project.item_kinds import ProjectItemKind
from tests.content.process.graph.process_shape_cases import graph_of, new_version
from tests.content.process.test_vocabulary_types import LIMITS

STORED: Final = (
    Path(__file__).parents[3] / "seed/annual-reports/items/label-lists/intangibles-labels.json"
)
GERMAN: Final[dict[str, object]] = {
    "name": "Immaterielles",
    "description": "Eine vorläufige Liste.",
    "label_names": {"intangible": "Immateriell"},
    "label_guidelines": {"intangible": "Den ganzen Satz markieren."},
}


def _translated(translation: dict[str, object]) -> tuple[LabelListContent, bytes]:
    stored = parse_definition(STORED.read_bytes())
    assert isinstance(stored.content, LabelListContent)
    content = LabelListContent.model_validate(
        stored.content.model_dump() | {"translations": {"de": translation}}
    )
    return content, serialise_definition(stored.item_id, content, LIMITS)


def test_a_list_stored_before_translations_reads_and_writes_unchanged() -> None:
    original = STORED.read_bytes()
    stored = parse_definition(original)
    assert serialise_definition(stored.item_id, stored.content, LIMITS) == original
    texts = ItemVersionBody.of(new_version(stored.content), "de").label_texts
    assert texts is not None
    (label,) = stored.content.labels  # type: ignore[union-attr]
    assert texts["intangible"].model_dump() == {
        "name": label.name,
        "description": label.description,
        "guidelines": label.guidelines,
    }, "without a translation, the source text"


def test_a_german_reader_reads_the_labels_in_german_falling_back_field_by_field() -> None:
    content, file = _translated(GERMAN)
    assert parse_definition(file).content == content, "the file keeps the translation"
    (label,) = content.labels

    def shown(language: str) -> tuple[str, dict[str, object]]:
        body = ItemVersionBody.of(new_version(content), language)
        assert body.label_texts is not None
        return body.name, body.label_texts["intangible"].model_dump()

    assert shown("de-AT") == (
        "Immaterielles",
        {
            "name": "Immateriell",
            "description": label.description,  # not translated: the source text
            "guidelines": "Den ganzen Satz markieren.",
        },
    )
    assert shown("en") == (
        content.name,
        {"name": label.name, "description": label.description, "guidelines": label.guidelines},
    )
    assert display_name(ProjectItemKind.LABEL_LIST, file, "de") == "Immaterielles", "as listed"
    assert '"Immaterielles"@de' in graph_of([new_version(content)]).decode()


def test_a_translation_names_only_labels_the_list_has() -> None:
    with pytest.raises(ValidationError, match="no label named elsewhere"):
        _translated(GERMAN | {"label_descriptions": {"elsewhere": "Anderswo"}})
