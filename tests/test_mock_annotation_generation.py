from rdflib import Graph, URIRef

from src.datamodel_workflow.mock_annotation_generation import (
    MOCK_ANNOTATION_REGEST_ID,
    MOCK_ANNOTATION_SUBENTRY_TEXT,
    build_mock_annotation_processed_data,
)
from src.datamodel_workflow.mock_ontology_generation import (
    MOCK_TBOX,
    build_mock_ontology_generated_data,
)


def test_build_mock_annotation_processed_data_returns_fixture_for_10100001():
    result = build_mock_annotation_processed_data([MOCK_ANNOTATION_REGEST_ID])
    fixture = result[MOCK_ANNOTATION_REGEST_ID]

    assert fixture["header"]["entities"] == [
        {"type": "Person", "value": "Abardus Alamannus"}
    ]
    assert fixture["subentries"]["subentry_0"]["text"] == MOCK_ANNOTATION_SUBENTRY_TEXT
    assert fixture["subentries"]["subentry_0"]["entities"][-1] == {
        "type": "Kuriale Überlieferungseinheit",
        "value": "I 366 108v.",
    }


def test_build_mock_annotation_processed_data_handles_other_regests():
    result = build_mock_annotation_processed_data(["10200000"])

    assert result["10200000"] == {
        "header": {"entities": []},
        "subentries": {},
    }


def test_mock_ontology_generation_uses_rgo_review_fixture():
    generated = build_mock_ontology_generated_data(regest_id="1010/0001", version="1")
    graph = Graph().parse(data=generated.tbox, format="turtle")

    assert generated.tbox == MOCK_TBOX
    assert (
        URIRef("https://hisqu.de/rgo#Benefice_Generated"),
        None,
        None,
    ) in graph
    assert (
        URIRef("https://hisqu.de/rgo#MandateFactoid"),
        URIRef("http://www.w3.org/2000/01/rdf-schema#subClassOf"),
        URIRef("https://hisqu.de/fco#Factoid"),
    ) in graph
    assert "rgo:i_1010_0001_benefice_generated_main" in generated.abox
