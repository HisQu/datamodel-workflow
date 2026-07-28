import pytest

from src.datamodel_workflow.annotation_guidelines import generate_annotation_guidelines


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
    with pytest.raises(ValueError, match="class list is empty"):
        generate_annotation_guidelines(
            "@prefix : <http://example/> .", "\n# only comment\n"
        )


def test_generate_annotation_guidelines_rejects_missing_label_classes():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

:Person a owl:Class .
"""

    with pytest.raises(ValueError, match="None of the configured"):
        generate_annotation_guidelines(ttl_content, "Place\n")


def test_generate_annotation_guidelines_rejects_unmarked_ontology_without_class_list():
    ttl_content = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

:Person a owl:Class .
"""

    with pytest.raises(ValueError, match="no label headings"):
        generate_annotation_guidelines(ttl_content)
