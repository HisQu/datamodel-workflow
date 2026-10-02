import pytest

from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.annotation.guideline_generation import (
    generate_annotation_guidelines,
)


def test_generate_annotation_guidelines_marks_class_list_labels():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

:Person a owl:Class ;
    rdfs:label "Person"@de ;
    skos:definition "Eine Person."@de ;
    :stringInRG "Johannes" .
"""

    guidelines = generate_annotation_guidelines(ttl_content, "Person\n")

    assert "Keine AnnotationLabels gefunden" not in guidelines
    assert "#### Label: Person" in guidelines


def test_generate_annotation_guidelines_rejects_empty_class_list():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
:Person a owl:Class .
"""
    with pytest.raises(InvalidRequest) as failure:
        generate_annotation_guidelines(ttl_content, "\n# only comment\n")
    assert failure.value.code == "annotation.labels.empty_selection"
    assert "#### Label: Person" in generate_annotation_guidelines(ttl_content, "Person")


def test_generate_annotation_guidelines_rejects_missing_label_classes():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

:Person a owl:Class .
"""

    with pytest.raises(InvalidRequest) as failure:
        generate_annotation_guidelines(ttl_content, "Place\n")
    assert failure.value.code == "annotation.labels.unknown_identifier"
    assert "#### Label: Person" in generate_annotation_guidelines(ttl_content, "Person")


def test_core_iri_selection_uses_supplied_framing_without_legacy_label_rules():
    ttl_content = """
@prefix core: <https://example.org/core#> .
@prefix rg: <https://example.org/rg/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

core:Agent a owl:Class ; rdfs:label "Agent"@en .
rg:Document a owl:Class ; rdfs:label "Document"@en .
"""
    guidelines = generate_annotation_guidelines(
        ttl_content,
        "<https://example.org/core#Agent> https://example.org/rg/Document",
        intro="Core annotation scope",
        outro="Core-specific decisions",
    )
    assert "#### Label: Agent" in guidelines
    assert "#### Label: Document" in guidelines
    assert "Class IRI:** `https://example.org/core#Agent`" in guidelines
    assert "Class IRI:** `https://example.org/rg/Document`" in guidelines
    assert "Core annotation scope" in guidelines
    assert "Core-specific decisions" in guidelines
    assert "Fundstelle" not in guidelines
    assert "Standard Examples" not in guidelines


def test_core_definition_predicate_is_caller_selected():
    ttl_content = """
@prefix core: <https://example.org/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

core:Agent a owl:Class ; rdfs:label "Agent"@en ;
    skos:definition "Legacy description."@en ;
    <http://purl.obolibrary.org/obo/IAO_0000115> "Core description."@en .
"""
    guidelines = generate_annotation_guidelines(
        ttl_content,
        "https://example.org/core#Agent",
        intro="Core",
        outro="End",
        definition_predicates=(
            "http://purl.obolibrary.org/obo/IAO_0000115",
            "http://www.w3.org/2004/02/skos/core#definition",
        ),
    )
    assert "Core description." in guidelines
    assert "Legacy description." not in guidelines


def test_generate_annotation_guidelines_rejects_unmarked_ontology_without_class_list():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

:Person a owl:Class .
"""

    with pytest.raises(InvalidRequest) as failure:
        generate_annotation_guidelines(ttl_content)
    assert failure.value.code == "annotation.guidelines.labels_required"
    assert "#### Label: Person" in generate_annotation_guidelines(ttl_content, "Person")


@pytest.mark.parametrize(
    "options",
    [
        {"intro": "Selected labels"},
        {"outro": "Review uncertain spans"},
        {"definition_predicates": ("https://example.org/definition",)},
    ],
)
def test_custom_options_are_not_silently_ignored_without_selection(options):
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
:Person a owl:Class ; :AnnotationLabel true .
"""
    with pytest.raises(InvalidRequest) as failure:
        generate_annotation_guidelines(ttl_content, **options)
    assert failure.value.code == "annotation.guidelines.class_list_required"
    assert "#### Label: Person" in generate_annotation_guidelines(ttl_content)
    assert "#### Label: Person" in generate_annotation_guidelines(
        ttl_content, "Person", **options
    )


def test_generate_annotation_guidelines_preserves_legacy_marked_labels():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:Person a owl:Class ; rdfs:label "Person"@de ; :AnnotationLabel true .
"""
    guidelines = generate_annotation_guidelines(ttl_content)
    assert "#### Label: Person" in guidelines
    assert "Class IRI:" not in guidelines


@pytest.mark.parametrize("as_mapping", [True, False])
def test_multifile_guidelines_preserve_selected_iri_and_authored_options(as_mapping):
    prefix = "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    contents = {
        "core": prefix + "@prefix : <https://example.org/core#> .\n"
        ':Agent a owl:Class ; <https://example.org/definition> "Core agent."@en .',
        "domain": prefix + "@prefix : <https://example.org/domain/> .\n"
        ":Agent a owl:Class . :Document a owl:Class .",
    }
    guidelines = generate_annotation_guidelines(
        contents if as_mapping else list(contents.values()),
        "https://example.org/core#Agent https://example.org/domain/Document",
        intro="Authored multi-file scope",
        outro="Authored decisions",
        definition_predicates=("https://example.org/definition",),
    )
    assert "Class IRI:** `https://example.org/core#Agent`" in guidelines
    assert "Class IRI:** `https://example.org/domain/Document`" in guidelines
    assert "https://example.org/domain/Agent" not in guidelines
    assert "Core agent." in guidelines
    assert "Authored multi-file scope" in guidelines
    assert "Authored decisions" in guidelines


def test_multifile_default_selection_uses_only_explicit_annotation_markings():
    contents = [
        "@prefix : <http://hisqu.de/rg_ontology/ontology/> . "
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        ":Person a owl:Class ; :AnnotationLabel true .",
        "@prefix : <http://hisqu.de/rg_ontology/ontology/> . "
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        ":Place a owl:Class .",
    ]
    guidelines = generate_annotation_guidelines(contents)
    assert "#### Label: Person" in guidelines
    assert "#### Label: Place" not in guidelines
