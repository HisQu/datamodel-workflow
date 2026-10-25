"""Mapping and refusal use an invented export, without accessing CQ Manager data."""

from datetime import date
from pathlib import Path

import pytest

from dmw.content.project.competency_question_files import (
    parse_competency_question,
    serialise_competency_question,
)
from dmw.content.project.question_imports import parse_question_export
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

FIXTURE = Path(__file__).parents[1] / "fixtures" / "cq-manager-fictional.csv"
EXPORT_DATE = date(2026, 10, 20)


def test_maps_native_csv_and_versions_provenance() -> None:
    first, second = parse_question_export(FIXTURE.read_text(encoding="utf-8"), EXPORT_DATE)
    assert first.question == "Which dragons live in Cloudvale?"
    assert first.tags == ("dragons", "places")
    assert first.example_answer == "The invented dragon Ember."
    assert first.sparql is None
    assert first.provenance is not None
    assert first.provenance.original_id == "00000000-0000-4000-8000-000000000001"
    assert first.provenance.export_date == EXPORT_DATE
    assert first.provenance.source_system == "CQ Manager"
    assert first.provenance.source_fields["Reference"] == "https://example.invalid/cloudvale"
    assert second.question == 'Which library holds the book "Moon Atlas"?'
    stored = serialise_competency_question(ItemId.generate(), first)
    assert parse_competency_question(stored).content == first


def test_optional_sparql_and_german_labels() -> None:
    (question,) = parse_question_export(
        "Frage,ID,Beispielantwort,Schlagwörter,SPARQL\n"
        "Gibt es Drachen?,fictional-de,Ja,Drachen,ASK { ?s ?p ?o }\n",
        EXPORT_DATE,
    )
    assert question.sparql == "ASK { ?s ?p ?o }"
    assert question.example_answer == "Ja"
    assert question.tags == ("Drachen",)


def test_existing_question_file_does_not_gain_empty_provenance() -> None:
    (question,) = parse_question_export("Question,ID\nWhich dragons?,fictional-1\n", EXPORT_DATE)
    handmade = question.model_copy(update={"provenance": None})
    stored = serialise_competency_question(ItemId.generate(), handmade)
    assert b'"provenance"' not in stored
    assert parse_competency_question(stored).content == handmade


@pytest.mark.parametrize(
    "content",
    [
        "",
        "Question\nNo original ID\n",
        "Question,ID\n",
        "Question,ID\n,one\n",
        "Question,ID\nText,\n",
        "Question,ID\nText,one,extra\n",
        'Question,ID\n"unterminated,one\n',
        "Question,ID,ID\nText,one,two\n",
        "Question,ID\nText,one\nOther,one\n",
        "Question,ID\nGood,one\n,second\n",
    ],
)
def test_refuses_malformed_export(content: str) -> None:
    with pytest.raises(DmwError, match="Malformed CQ Manager"):
        parse_question_export(content, EXPORT_DATE)
