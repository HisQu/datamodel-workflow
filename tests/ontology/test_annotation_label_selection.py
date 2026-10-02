"""Label options and authored selections are separate ontology contracts."""

import pytest

from datamodel_workflow.annotation.label_selection import (
    extract_annotation_label_options,
    resolve_annotation_label_selection,
)
from datamodel_workflow.core.errors import InvalidRequest


def _documents():
    prefix = (
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    )
    return {
        "one": prefix + "@prefix : <https://example.org/one#> . "
        ':Person a owl:Class ; rdfs:label "Personne"@fr, "Person"@en-GB . '
        ":Shared a owl:Class . :Fallback a owl:Class .",
        "two": prefix + "@prefix : <https://example.org/two/> . "
        ':Document a owl:Class ; rdfs:label "Document"@en . :Shared a owl:Class .',
    }


def test_options_preserve_every_class_iri_including_identical_local_names():
    assert extract_annotation_label_options(_documents()) == [
        {
            "id": "https://example.org/two/Document",
            "label": "Document",
            "iri": "https://example.org/two/Document",
        },
        {
            "id": "https://example.org/one#Fallback",
            "label": "Fallback",
            "iri": "https://example.org/one#Fallback",
        },
        {
            "id": "https://example.org/one#Person",
            "label": "Person",
            "iri": "https://example.org/one#Person",
        },
        {
            "id": "https://example.org/one#Shared",
            "label": "Shared",
            "iri": "https://example.org/one#Shared",
        },
        {
            "id": "https://example.org/two/Shared",
            "label": "Shared",
            "iri": "https://example.org/two/Shared",
        },
    ]
    assert extract_annotation_label_options(
        list(_documents().values())
    ) == extract_annotation_label_options(_documents())


def test_authored_selection_preserves_order_and_deduplicates_without_selecting_all():
    assert resolve_annotation_label_selection(
        _documents(), ["Person", "Document", "Person"]
    ) == (
        ["https://example.org/one#Person", "https://example.org/two/Document"],
        "https://example.org/one#Person\nhttps://example.org/two/Document\n",
    )


def test_carry_forward_retains_only_authored_resolving_labels():
    assert resolve_annotation_label_selection(
        _documents(),
        None,
        existing_content="Person Shared Missing Document Person",
    ) == (
        ["https://example.org/one#Person", "https://example.org/two/Document"],
        "https://example.org/one#Person\nhttps://example.org/two/Document\n",
    )


@pytest.mark.parametrize(
    "selection,code",
    [
        ([], "annotation.labels.empty_selection"),
        (["Missing"], "annotation.labels.unknown_identifier"),
        (["https://example.org/Missing"], "annotation.labels.unknown_identifier"),
        (["Shared"], "annotation.labels.ambiguous_identifier"),
        ([" Person"], "annotation.labels.invalid_identifier"),
        ([""], "annotation.labels.invalid_identifier"),
        ("Person", "annotation.labels.list_required"),
    ],
)
def test_invalid_selection_is_intentional_rejection_with_positive_control(
    selection, code
):
    with pytest.raises(InvalidRequest) as failure:
        resolve_annotation_label_selection(_documents(), selection)
    assert failure.value.code == code
    assert resolve_annotation_label_selection(_documents(), ["Person"])[0] == [
        "https://example.org/one#Person"
    ]


@pytest.mark.parametrize(
    "existing,code",
    [
        (None, "annotation.labels.selection_required"),
        ("Missing Shared", "annotation.labels.empty_selection"),
    ],
)
def test_absent_or_obsolete_policy_never_selects_all_options(existing, code):
    with pytest.raises(InvalidRequest) as failure:
        resolve_annotation_label_selection(
            _documents(), None, existing_content=existing
        )
    assert failure.value.code == code
    assert resolve_annotation_label_selection(
        _documents(), None, existing_content="Person"
    )[0] == ["https://example.org/one#Person"]


def test_exact_iri_selection_and_carry_preserve_same_named_classes_without_guessing():
    documents = _documents()
    documents["two"] += " <https://example.org/two/Person> a owl:Class ."
    iris = ["https://example.org/one#Person", "https://example.org/two/Person"]
    options = extract_annotation_label_options(documents)
    assert all(iri in {option["id"] for option in options} for iri in iris)
    assert resolve_annotation_label_selection(documents, [*iris, iris[0]]) == (
        iris,
        "\n".join(iris) + "\n",
    )
    assert (
        resolve_annotation_label_selection(
            documents, None, existing_content="\n".join(iris)
        )[0]
        == iris
    )
    assert resolve_annotation_label_selection(
        documents, None, existing_content="Person Document"
    )[0] == ["https://example.org/two/Document"]
    with pytest.raises(InvalidRequest) as failure:
        resolve_annotation_label_selection(documents, ["Person"])
    assert failure.value.code == "annotation.labels.ambiguous_identifier"
