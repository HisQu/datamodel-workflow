import src.datamodel_workflow.routes.ontology as ontology_module


def _index_by(entries: list[dict], key: str) -> dict[str, dict]:
    return {entry[key]: entry for entry in entries}


def test_adapt_ont_diff_payload_preserves_frontend_contract_shape():
    raw_diff = {
        "common_labels": {
            "Person": {
                "new_subj": "http://example.org/Person",
                "old_subj": "http://example.org/Person",
                "diff_preds": {
                    "http://example.org/hasTitle": {
                        "new_obj": "http://example.org/Title",
                        "old_obj": None,
                    },
                    "http://example.org/hasRole": {
                        "new_obj": "http://example.org/Role",
                        "old_obj": "http://example.org/Rank",
                    },
                },
            },
            "City": {
                "new_subj": "http://example.org/City",
                "old_subj": "http://example.org/City",
                "diff_preds": {},
            },
        },
        "diff_labels": {
            "Cleric": {
                "new_subj": "http://example.org/Cleric",
            }
        },
    }

    adapted = ontology_module._adapt_ont_diff_payload(raw_diff)

    assert set(adapted.keys()) == {"classes", "summary"}

    classes_by_iri = _index_by(adapted["classes"], "class_iri")
    assert set(classes_by_iri.keys()) == {
        "http://example.org/Person",
        "http://example.org/City",
        "http://example.org/Cleric",
    }

    assert classes_by_iri["http://example.org/Person"]["status"] == "changed"
    assert classes_by_iri["http://example.org/City"]["status"] == "existing"
    assert classes_by_iri["http://example.org/Cleric"]["status"] == "new"

    person_props = _index_by(
        classes_by_iri["http://example.org/Person"]["properties"], "property_iri"
    )
    assert person_props["http://example.org/hasTitle"]["status"] == "new"
    assert person_props["http://example.org/hasRole"]["status"] == "existing"

    summary = adapted["summary"]
    assert summary == {
        "new_classes": 1,
        "existing_classes": 1,
        "changed_classes": 1,
        "new_properties": 1,
        "existing_properties": 1,
    }


def test_adapt_ont_diff_payload_tolerates_non_dict_sections():
    adapted = ontology_module._adapt_ont_diff_payload(
        {"common_labels": None, "diff_labels": None}
    )

    assert adapted["classes"] == []
    assert adapted["summary"] == {
        "new_classes": 0,
        "existing_classes": 0,
        "changed_classes": 0,
        "new_properties": 0,
        "existing_properties": 0,
    }


def test_to_local_name_extracts_fragment_and_path_tail():
    assert ontology_module._to_local_name("http://example.org/foo#Bar") == "Bar"
    assert ontology_module._to_local_name("http://example.org/Foo") == "Foo"
    assert ontology_module._to_local_name("BareName") == "BareName"
