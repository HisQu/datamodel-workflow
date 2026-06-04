from src.datamodel_workflow.mock_ontology_generation import (
    build_mock_ontology_generated_data,
)


def test_mock_ontology_generation_fixture_matches_generated_data_contract():
    payload = build_mock_ontology_generated_data(
        regest_id="10100014.1",
        version="1.2.3",
    )

    assert "10100014.1" in payload.explanation
    assert ":Treueeid_Leistung" in payload.tbox
    assert ":i_10100014_1_regest_main" in payload.abox
    assert payload.prompts.system
    assert payload.model_dump()["prompts"]["user"]
