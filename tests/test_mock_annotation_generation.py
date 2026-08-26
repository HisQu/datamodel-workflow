from src.datamodel_workflow.mock_annotation_generation import (
    MOCK_ANNOTATION_REGEST_ID,
    MOCK_ANNOTATION_SUBENTRY_TEXT,
    build_mock_annotation_processed_data,
)


def test_build_mock_annotation_processed_data_returns_fixture_for_10100001():
    result = build_mock_annotation_processed_data([MOCK_ANNOTATION_REGEST_ID])
    fixture = result[MOCK_ANNOTATION_REGEST_ID]

    assert fixture["header"]["entities"] == [
        {"type": "Person", "value": "Abardus Alamannus"}
    ]
    assert fixture["subentries"]["subentry_0"]["text"] == MOCK_ANNOTATION_SUBENTRY_TEXT
    assert fixture["subentries"]["subentry_0"]["entities"][-1] == {
        "type": "Quelle",
        "value": "I 366 108v.",
    }


def test_build_mock_annotation_processed_data_handles_other_regests():
    result = build_mock_annotation_processed_data(["10200000"])

    assert result["10200000"] == {
        "header": {"entities": []},
        "subentries": {},
    }
