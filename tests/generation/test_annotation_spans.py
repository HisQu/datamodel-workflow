from src.datamodel_workflow.annotation_spans import (
    has_valid_annotation_span,
    infer_annotation_spans,
    infer_regest_annotation_spans,
)


def test_infer_annotation_spans_repeated_values_left_to_right():
    result = infer_annotation_spans(
        "Nicolaus met Nicolaus and Nicolaus.",
        [
            {"type": "Person", "value": "Nicolaus"},
            {"type": "Person", "value": "Nicolaus"},
        ],
    )

    assert result.omitted == []
    assert [(entity["start"], entity["end"]) for entity in result.spanned] == [
        (0, 8),
        (13, 21),
    ]


def test_infer_annotation_spans_omits_missing_values():
    missing = {"type": "Datum", "value": "1445-03-15"}

    result = infer_annotation_spans("Datum 15. Maerz 1445.", [missing])

    assert result.spanned == []
    assert result.omitted == [missing]


def test_infer_annotation_spans_allows_nested_spans():
    result = infer_annotation_spans(
        "ecclesia B. Marie Virginis",
        [
            {"type": "Institution", "value": "ecclesia B. Marie Virginis"},
            {"type": "Patrozinium", "value": "B. Marie Virginis"},
        ],
    )

    assert result.omitted == []
    assert [(entity["start"], entity["end"]) for entity in result.spanned] == [
        (0, 26),
        (9, 26),
    ]


def test_infer_annotation_spans_preserves_existing_valid_spans():
    entity = {"type": "Person", "value": "Abardus", "start": 0, "end": 7}

    assert has_valid_annotation_span("Abardus Alamannus", entity) is True
    assert infer_annotation_spans("Abardus Alamannus", [entity]).spanned[0] == entity


def test_infer_regest_annotation_spans_groups_subentries_by_zero_based_index():
    header_entities, subentry_entities, omitted = infer_regest_annotation_spans(
        header_text="Abardus Alamannus",
        subentry_texts=["Rom", "presb. in Maguntia"],
        header_entities=[{"type": "Person", "value": "Abardus"}],
        subentry_entities=[
            {"type": "Ort", "value": "Rom", "subentry_index": 0},
            {"type": "Bischof", "value": "presb.", "subentry_index": 1},
        ],
    )

    assert omitted == []
    assert header_entities == [
        {"type": "Person", "value": "Abardus", "start": 0, "end": 7}
    ]
    assert subentry_entities == [
        {"type": "Ort", "value": "Rom", "subentry_index": 0, "start": 0, "end": 3},
        {
            "type": "Bischof",
            "value": "presb.",
            "subentry_index": 1,
            "start": 0,
            "end": 6,
        },
    ]
