"""Contract tests for ontology matching review and decision serialization."""

import json
import ntpath
from pathlib import Path, PureWindowsPath
from unittest.mock import Mock

import pytest
from rdflib import Graph

from ontology_merging.decision_io import load_decisions
from ontology_merging.model import EntityType, OntologyDocument
from ontology_merging.ontology_io import extract_document_entities

from datamodel_workflow.runtime import merge_debug
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.runtime.merge_debug import FileMergeDebugWriter
from datamodel_workflow.datamodel.merge.models import MergeDebugPaths, MergeDebugWriter
from datamodel_workflow.datamodel.merge.review import (
    MergeReviewError,
    TargetOntologyContext,
    build_merge_review,
    evaluate_and_apply_merge,
    get_target_ontology_context,
    validate_generated_abox,
    validate_generated_tbox,
    validate_and_write_debug_decisions,
)


PREFIXES = """
@prefix : <https://hisqu.de/rgo#> .
@prefix rgo: <https://hisqu.de/rgo#> .
@prefix fco: <https://hisqu.de/fco#> .
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def _target_context(ttl: str, version: str = "1.0.0") -> TargetOntologyContext:
    document = OntologyDocument.from_turtle_contents({"rgo_core": PREFIXES + ttl})
    return TargetOntologyContext(
        version=version,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(document),
        default_document_id="rgo_core",
    )


def _multi_file_target_context(
    documents: dict[str, str],
    version: str = "1.0.0",
) -> TargetOntologyContext:
    document = OntologyDocument.from_turtle_contents(
        {document_id: PREFIXES + ttl for document_id, ttl in documents.items()}
    )
    return TargetOntologyContext(
        version=version,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(document),
        default_document_id=document.document_ids()[0],
    )


def _review(snippet: str, target: str) -> dict:
    return build_merge_review(
        regest_id="10300057",
        version="1.0.0",
        target_ontology_version="1.0.0",
        generated_data={
            "explanation": "Generated",
            "tbox": PREFIXES + snippet,
            "abox": PREFIXES + ":instance a :Source .",
            "prompts": {"system": "sys", "user": "usr"},
        },
        target_context=_target_context(target),
    )


def test_build_merge_review_returns_add_merge_and_review_suggestions():
    review = _review(
        """
        :Existing a owl:Class ; rdfs:label "Existing"@en .
        :MergeSource a owl:Class ; rdfs:label "Hospital"@en .
        :ReviewSource a owl:Class ; rdfs:label "Cleric"@en .
        :NewSource a owl:Class ; rdfs:label "Completely unrelated"@en .
        """,
        """
        :Existing a owl:Class ; rdfs:label "Existing"@en .
        :Hospital a owl:Class ; rdfs:label "Hospital"@en .
        :ClericA a owl:Class ; rdfs:label "Cleric"@en .
        :ClericB a owl:Class ; rdfs:label "Cleric"@en .
        """,
    )

    operations = {
        row["source"]["iri"]: row["suggestion"]["operation"] for row in review["rows"]
    }
    assert review["target_documents"] == [
        {"id": "rgo_core", "label": "RGO Core", "filename": "rgo_core.ttl"}
    ]
    assert operations["https://hisqu.de/rgo#Existing"] == "reject"
    assert operations["https://hisqu.de/rgo#MergeSource"] == "merge"
    assert operations["https://hisqu.de/rgo#ReviewSource"] == "review"
    assert operations["https://hisqu.de/rgo#NewSource"] == "add"


def test_unlabeled_entities_and_object_only_references_are_not_rows():
    review = _review(
        """
        :ExistingUnlabeled a owl:Class .
        :NewUnlabeled a owl:Class ; rdfs:subClassOf :ReferenceOnly .
        :Labeled a owl:Class ; rdfs:label "Labeled"@en .
        """,
        ":ExistingUnlabeled a owl:Class .",
    )

    operations = {
        row["source"]["iri"]: row["suggestion"]["operation"] for row in review["rows"]
    }
    assert operations == {
        "https://hisqu.de/rgo#Labeled": "add",
    }
    assert "https://hisqu.de/rgo#ReferenceOnly" not in operations
    assert "https://hisqu.de/rgo#ExistingUnlabeled" not in operations
    assert "https://hisqu.de/rgo#NewUnlabeled" not in operations
    assert review["broad_snippet_entity_count"] == 4


def test_build_merge_review_includes_snippet_viewer_model_for_broad_tbox():
    snippet = (
        PREFIXES
        + """
        :DecisionClass a owl:Class ;
            rdfs:label "Decision class"@en .
        :UnlabeledChild a owl:Class ;
            rdfs:subClassOf :UnlabeledParent .
        :relatedTo a owl:ObjectProperty ;
            rdfs:domain :DecisionClass ;
            rdfs:range :UnlabeledParent .
        """
    )

    review = build_merge_review(
        regest_id="10300057",
        version="1.0.0",
        target_ontology_version="1.0.0",
        generated_data={"tbox": snippet},
        target_context=_target_context(
            ':Target a owl:Class ; rdfs:label "Target"@en .'
        ),
        branch="feature_foo",
    )

    row_iris = {row["source"]["iri"] for row in review["rows"]}
    assert row_iris == {"https://hisqu.de/rgo#DecisionClass"}

    viewer_model = review["snippet_viewer_model"]
    assert viewer_model["source"] == {
        "branch": "feature_foo",
        "version": "review:10300057:1.0.0",
        "ttlSha256": utf8_sha256(snippet),
        "classification": "explicit_normalized",
        "warnings": [],
    }

    classes = {
        entity["iri"]: entity for entity in viewer_model["entitiesByType"]["classes"]
    }
    object_properties = {
        entity["iri"]: entity
        for entity in viewer_model["entitiesByType"]["objectProperties"]
    }
    assert "https://hisqu.de/rgo#DecisionClass" in classes
    assert "https://hisqu.de/rgo#UnlabeledChild" in classes
    assert "https://hisqu.de/rgo#UnlabeledParent" in classes
    assert object_properties["https://hisqu.de/rgo#relatedTo"]["domain"] == [
        "https://hisqu.de/rgo#DecisionClass"
    ]
    assert object_properties["https://hisqu.de/rgo#relatedTo"]["range"] == [
        "https://hisqu.de/rgo#UnlabeledParent"
    ]


def test_labeled_subject_uses_entity_type_inferred_by_merging_package():
    review = _review(
        """
        :Child a owl:Class ;
            rdfs:subClassOf :InferredParent ;
            rdfs:label "Child"@en .
        :InferredParent rdfs:label "Inferred parent"@en .
        """,
        ':Target a owl:Class ; rdfs:label "Target"@en .',
    )

    rows_by_iri = {row["source"]["iri"]: row for row in review["rows"]}
    assert (
        rows_by_iri["https://hisqu.de/rgo#InferredParent"]["source"]["entity_type"]
        == "class"
    )


def test_review_preserves_literal_language_and_datatype_metadata():
    review = _review(
        """
        :Source a owl:Class ;
            rdfs:label "Quelle"@de ;
            skos:definition "42"^^xsd:integer .
        """,
        ':Target a owl:Class ; rdfs:label "Target"@en .',
    )

    object_terms = [
        triple["object"]
        for triple in review["rows"][0]["source"]["triples"]
        if triple["object"]["kind"] == "literal"
    ]
    assert {
        (term["value"], term["language"], term["datatype_iri"]) for term in object_terms
    } == {
        ("Quelle", "de", None),
        ("42", None, "http://www.w3.org/2001/XMLSchema#integer"),
    }


def test_dynamic_merge_fields_include_all_source_predicates_except_rdf_type():
    review = _review(
        """
        :sourceProperty a owl:ObjectProperty ;
            rdfs:subPropertyOf :parentProperty ;
            rdfs:domain :SomeDomain ;
            rdfs:label "Property"@en .
        """,
        ':targetProperty a owl:ObjectProperty ; rdfs:label "Property"@en .',
    )

    source = review["rows"][0]["source"]
    fields_by_iri = {field["predicate_iri"]: field for field in source["merge_fields"]}
    assert (
        fields_by_iri["http://www.w3.org/2000/01/rdf-schema#subPropertyOf"]["action"]
        == "add"
    )
    assert (
        fields_by_iri["http://www.w3.org/2000/01/rdf-schema#domain"][
            "source_value_count"
        ]
        == 1
    )
    assert (
        fields_by_iri["http://www.w3.org/2000/01/rdf-schema#label"]["predicate_label"]
        == "label"
    )
    assert "http://www.w3.org/1999/02/22-rdf-syntax-ns#type" not in fields_by_iri

    candidate = review["rows"][0]["candidates"][0]
    assert candidate["same_fields"] == ["http://www.w3.org/2000/01/rdf-schema#label"]
    assert candidate["different_fields"] == [
        "http://www.w3.org/2000/01/rdf-schema#domain",
        "http://www.w3.org/2000/01/rdf-schema#subPropertyOf",
    ]


def test_candidate_field_comparison_uses_separate_graphs_for_identical_iris():
    review = _review(
        """
        :Hospital a owl:Class ;
            rdfs:label "Hospital"@de ;
            skos:altLabel "Spital"@de ;
            skos:definition "Source definition"@de .
        """,
        """
        :Hospital a owl:Class ;
            rdfs:label "Hospital"@de ;
            skos:altLabel "Spital"@de ;
            skos:definition "Target definition"@de .
        """,
    )

    candidate = review["rows"][0]["candidates"][0]
    assert candidate["entity"]["iri"] == "https://hisqu.de/rgo#Hospital"
    assert candidate["same_fields"] == [
        "http://www.w3.org/2000/01/rdf-schema#label",
        "http://www.w3.org/2004/02/skos/core#altLabel",
    ]
    assert candidate["different_fields"] == [
        "http://www.w3.org/2004/02/skos/core#definition"
    ]


def test_matching_filters_incompatible_entity_types():
    context = _target_context(
        """
        :ClassTarget a owl:Class ; rdfs:label "Shared"@en .
        :PropertyTarget a owl:ObjectProperty ; rdfs:label "Shared"@en .
        """
    )
    snippet = PREFIXES + ':Source a owl:Class ; rdfs:label "Shared"@en .'
    review = build_merge_review(
        regest_id="x",
        version="1",
        target_ontology_version="1.0.0",
        generated_data={"tbox": snippet},
        target_context=context,
    )

    candidate_iris = {
        candidate["entity"]["iri"] for candidate in review["rows"][0]["candidates"]
    }
    assert candidate_iris == {"https://hisqu.de/rgo#ClassTarget"}


def test_malformed_turtle_is_rejected():
    with pytest.raises(MergeReviewError) as failure:
        build_merge_review(
            regest_id="x",
            version="1",
            target_ontology_version="1.0.0",
            generated_data={"tbox": "@prefix : <https://hisqu.de/rgo#> . :Bad a"},
            target_context=_target_context(":Target a owl:Class ."),
        )
    assert failure.value.code == "ontology.merge.turtle.syntax"


def test_generated_tbox_validation_accepts_valid_turtle_and_rejects_invalid():
    validate_generated_tbox(PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .')

    with pytest.raises(MergeReviewError) as failure:
        validate_generated_tbox("@prefix : <https://hisqu.de/rgo#> . :Source a")
    assert failure.value.code == "ontology.merge.turtle.syntax"


def test_generated_abox_validation_accepts_valid_turtle_and_rejects_invalid():
    validate_generated_abox(PREFIXES + ":instance a :Source .")

    with pytest.raises(MergeReviewError) as failure:
        validate_generated_abox(
            "@prefix : <https://hisqu.de/rgo#> . :instance a :Source"
        )
    assert failure.value.code == "ontology.merge.turtle.syntax"


def test_target_context_has_caller_owned_graphs_and_loader_errors_propagate():
    calls = []

    def loader(version: str) -> str:
        calls.append(version)
        return PREFIXES + ":Target a owl:Class ."

    first = get_target_ontology_context("v2.0.0", content_loader=loader)
    second = get_target_ontology_context("2.0.0", content_loader=loader)
    assert first is not second
    assert first.graph is not second.graph
    assert calls == ["2.0.0", "2.0.0"]

    def failing_loader(_version: str) -> str:
        raise RuntimeError("fetch failed")

    with pytest.raises(RuntimeError):
        get_target_ontology_context("3.0.0", content_loader=failing_loader)


def test_debug_decisions_are_complete_validated_and_package_loadable(tmp_path):
    target = _target_context(
        """
        :TargetClass a owl:Class ; rdfs:label "Target"@en .
        :TargetProperty a owl:ObjectProperty ; rdfs:label "Property"@en .
        """
    )
    snippet = (
        PREFIXES
        + """
        :AddClass a owl:Class ; rdfs:label "New"@en .
        :MergeClass a owl:Class ;
            rdfs:subClassOf :AddClass ;
            rdfs:label "Target"@en ;
            skos:definition "Definition"@en .
        :RejectProperty a owl:ObjectProperty ; rdfs:label "Property"@en .
        """
    )
    decisions = [
        {"operation": "add", "source_iri": "https://hisqu.de/rgo#AddClass"},
        {
            "operation": "merge",
            "source_iri": "https://hisqu.de/rgo#MergeClass",
            "target_iri": "https://hisqu.de/rgo#TargetClass",
            "fields": {
                "http://www.w3.org/2004/02/skos/core#definition": "replace",
                "http://www.w3.org/2000/01/rdf-schema#subClassOf": "reject",
            },
        },
        {
            "operation": "reject",
            "source_iri": "https://hisqu.de/rgo#RejectProperty",
        },
    ]

    path, normalized = validate_and_write_debug_decisions(
        regest_id="10/3",
        version="1.0.0",
        decisions=decisions,
        generated_tbox=snippet,
        target_context=target,
        debug_writer=FileMergeDebugWriter(tmp_path),
    )

    output_path = tmp_path / Path(path).name
    assert json.loads(output_path.read_text(encoding="utf-8")) == normalized
    loaded = load_decisions(output_path)
    assert len(loaded) == 3
    merge_operation = next(
        decision.operation
        for decision in loaded
        if getattr(decision.operation, "source_iri", "")
        == "https://hisqu.de/rgo#MergeClass"
    )
    assert [field.predicate_iri for field in merge_operation.field_actions] == [
        "http://www.w3.org/2000/01/rdf-schema#label",
        "http://www.w3.org/2000/01/rdf-schema#subClassOf",
        "http://www.w3.org/2004/02/skos/core#definition",
    ]
    assert {
        field.predicate_iri: field.action.value
        for field in merge_operation.field_actions
    }["http://www.w3.org/2000/01/rdf-schema#label"] == "reject"


def test_debug_decisions_accept_compact_iris_and_document_aliases(tmp_path):
    target = _multi_file_target_context(
        {
            "rgo_core": """
                rgo:CoreAnchor a owl:Class ; rdfs:label "Core anchor"@en .
            """,
            "rgo_events": """
                rgo:Benefice a owl:Class ;
                    rdfs:label "Pfründe"@de , "benefice"@en .
            """,
        }
    )
    snippet = (
        PREFIXES
        + """
        rgo:Benefice_Generated a owl:Class ;
            rdfs:subClassOf fco:ActorRole ;
            rdfs:label "Pfründe"@de , "benefice"@en ;
            skos:definition "Generated Definition."@en .
        rgo:MandateFactoid a owl:Class ;
            rdfs:subClassOf fco:Factoid ;
            rdfs:label "Mandate factoid"@en .
        """
    )

    _, normalized = validate_and_write_debug_decisions(
        regest_id="x",
        version="1",
        decisions=[
            {
                "operation": "merge",
                "source_iri": "rgo:Benefice_Generated",
                "target_iri": "rgo:Benefice",
                "fields": {
                    "rdfs:label": "reject",
                    "skos:definition": "add",
                },
            },
            {
                "operation": "add",
                "source_iri": "rgo:MandateFactoid",
                "target_document": "data/rgo_core.ttl",
            },
        ],
        generated_tbox=snippet,
        target_context=target,
        debug_writer=FileMergeDebugWriter(tmp_path),
    )

    normalized_by_source = {item["source_iri"]: item for item in normalized}
    assert (
        normalized_by_source["https://hisqu.de/rgo#MandateFactoid"]["target_document"]
        == "rgo_core"
    )
    merge = normalized_by_source["https://hisqu.de/rgo#Benefice_Generated"]
    assert merge["target_iri"] == "https://hisqu.de/rgo#Benefice"
    assert merge["fields"] == {
        "http://www.w3.org/2000/01/rdf-schema#label": "reject",
        "http://www.w3.org/2004/02/skos/core#definition": "add",
    }


def test_merge_validation_rejects_non_source_predicates(tmp_path):
    with pytest.raises(MergeReviewError) as failure:
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=[
                {
                    "operation": "merge",
                    "source_iri": "https://hisqu.de/rgo#Source",
                    "target_iri": "https://hisqu.de/rgo#Target",
                    "fields": {
                        "http://www.w3.org/2004/02/skos/core#definition": "replace",
                    },
                }
            ],
            generated_tbox=(
                PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .'
            ),
            target_context=_target_context(
                """
                :Target a owl:Class ;
                    rdfs:label "Target"@en ;
                    skos:definition "Target-only value"@en .
                """
            ),
            debug_writer=FileMergeDebugWriter(tmp_path),
        )
    assert failure.value.code == "ontology.merge.field.predicate_unknown"


def test_merge_validation_requires_reject_for_identical_fields(tmp_path):
    with pytest.raises(MergeReviewError) as failure:
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=[
                {
                    "operation": "merge",
                    "source_iri": "https://hisqu.de/rgo#Source",
                    "target_iri": "https://hisqu.de/rgo#Target",
                    "fields": {
                        "http://www.w3.org/2000/01/rdf-schema#label": "replace",
                    },
                }
            ],
            generated_tbox=(
                PREFIXES + ':Source a owl:Class ; rdfs:label "Shared"@en .'
            ),
            target_context=_target_context(
                ':Target a owl:Class ; rdfs:label "Shared"@en .'
            ),
            debug_writer=FileMergeDebugWriter(tmp_path),
        )
    assert failure.value.code == "ontology.merge.field.identical_action_invalid"


def test_merge_apply_returns_conflicts_without_writing_artifacts(tmp_path):
    snippet = (
        PREFIXES
        + """
        :RejectedParent a owl:Class ; rdfs:label "Rejected parent"@en .
        :Child a owl:Class ;
            rdfs:subClassOf :RejectedParent ;
            rdfs:label "Child"@en .
        """
    )
    result = evaluate_and_apply_merge(
        regest_id="x",
        version="1",
        decisions=[
            {
                "operation": "reject",
                "source_iri": "https://hisqu.de/rgo#RejectedParent",
            },
            {
                "operation": "add",
                "source_iri": "https://hisqu.de/rgo#Child",
            },
        ],
        generated_tbox=snippet,
        generated_abox=PREFIXES + ":instance a :Child .",
        target_context=_target_context(
            ':Existing a owl:Class ; rdfs:label "Existing"@en .'
        ),
        debug_writer=FileMergeDebugWriter(tmp_path),
    )

    assert result.edited_snippet_turtle is None
    assert result.response["status"] == "conflicts"
    assert result.response["can_apply"] is False
    assert result.response["conflicts"][0]["unresolved_iri"] == (
        "https://hisqu.de/rgo#RejectedParent"
    )
    assert result.response["conflicts"][0]["affected_triples"][0] == {
        "subject": "https://hisqu.de/rgo#Child",
        "predicate": "http://www.w3.org/2000/01/rdf-schema#subClassOf",
        "object": "https://hisqu.de/rgo#RejectedParent",
    }
    assert list(tmp_path.iterdir()) == []


def test_merge_apply_writes_decisions_and_merged_target(tmp_path):
    snippet = (
        PREFIXES
        + """
        :Parent a owl:Class ; rdfs:label "Parent"@en .
        :Child a owl:Class ;
            rdfs:subClassOf :Parent ;
            rdfs:label "Child"@en .
        """
    )
    result = evaluate_and_apply_merge(
        regest_id="x",
        version="1",
        decisions=[
            {"operation": "add", "source_iri": "https://hisqu.de/rgo#Parent"},
            {"operation": "add", "source_iri": "https://hisqu.de/rgo#Child"},
        ],
        generated_tbox=snippet,
        generated_abox=PREFIXES + ":instance a :Child .",
        target_context=_target_context(
            ':Existing a owl:Class ; rdfs:label "Existing"@en .'
        ),
        debug_writer=FileMergeDebugWriter(tmp_path),
    )

    assert result.response["status"] == "applied"
    assert result.response["can_apply"] is True
    assert result.response["additions_applied"] == 5
    decisions_path = tmp_path / Path(result.response["decisions_path"]).name
    merged_path = tmp_path / Path(result.response["merged_ontology_path"]).name
    assert decisions_path.exists()
    assert merged_path.exists()

    merged_graph = Graph().parse(merged_path, format="turtle")
    response_merged_graph = Graph().parse(
        data=result.response["merged_ontology_ttl"],
        format="turtle",
    )
    assert set(response_merged_graph) == set(merged_graph)
    assert len(merged_graph) == 7
    edited_source_graph = Graph().parse(
        data=result.edited_snippet_turtle,
        format="turtle",
    )
    assert set(edited_source_graph) == set(Graph().parse(data=snippet, format="turtle"))


def test_merge_apply_transforms_abox_from_patch_plan(tmp_path):
    snippet = (
        PREFIXES
        + """
        :Source a owl:Class ; rdfs:label "Source"@en .
        :Rejected a owl:Class ; rdfs:label "Rejected"@en .
        """
    )
    abox = (
        PREFIXES
        + """
        :kept a :Source ;
            :referencesRejected :Rejected ;
            :referencesUnknown :Unknown .
        :dropped a :Rejected ;
            :note "removed with rejected type" .
        """
    )

    result = evaluate_and_apply_merge(
        regest_id="x",
        version="1",
        decisions=[
            {
                "operation": "merge",
                "source_iri": "https://hisqu.de/rgo#Source",
                "target_iri": "https://hisqu.de/rgo#Target",
            },
            {"operation": "reject", "source_iri": "https://hisqu.de/rgo#Rejected"},
        ],
        generated_tbox=snippet,
        generated_abox=abox,
        target_context=_target_context(
            ':Target a owl:Class ; rdfs:label "Source"@en .'
        ),
        debug_writer=FileMergeDebugWriter(tmp_path),
    )

    assert result.response["status"] == "applied"
    assert result.response["abox_dropped_triples"] == 3
    assert result.response["abox_dropped_subjects"] == ["https://hisqu.de/rgo#dropped"]

    transformed_abox = Graph().parse(data=result.edited_abox_turtle, format="turtle")
    assert set(transformed_abox) == set(
        Graph().parse(
            data=(
                PREFIXES
                + """
                :kept a :Target ;
                    :referencesUnknown :Unknown .
                """
            ),
            format="turtle",
        )
    )


@pytest.mark.parametrize(
    ("decisions", "code"),
    [
        (
            [
                {"operation": "add", "source_iri": "https://hisqu.de/rgo#Source"},
                {"operation": "reject", "source_iri": "https://hisqu.de/rgo#Source"},
            ],
            "ontology.merge.source.duplicate_decision",
        ),
        ([], "ontology.merge.source.decision_required"),
        (
            [
                {
                    "operation": "merge",
                    "source_iri": "https://hisqu.de/rgo#Source",
                    "target_iri": "https://hisqu.de/rgo#PropertyTarget",
                    "fields": {
                        "http://www.w3.org/2000/01/rdf-schema#label": "add",
                    },
                }
            ],
            "ontology.merge.target.incompatible_type",
        ),
    ],
)
def test_debug_decision_validation_errors(decisions, code, tmp_path):
    with pytest.raises(MergeReviewError) as failure:
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=decisions,
            generated_tbox=(
                PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .'
            ),
            target_context=_target_context(
                ':PropertyTarget a owl:ObjectProperty ; rdfs:label "Property"@en .'
            ),
            debug_writer=FileMergeDebugWriter(tmp_path),
        )
    assert failure.value.code == code


def test_extracted_source_type_remains_a_class():
    review = _review(
        ':Source a owl:Class ; rdfs:label "Source"@en .',
        ':Target a owl:Class ; rdfs:label "Target"@en .',
    )
    assert review["rows"][0]["source"]["entity_type"] == EntityType.CLASS.value


def test_artifact_paths_across_windows_drives(monkeypatch):
    monkeypatch.setattr(merge_debug, "getcwd", lambda: r"D:\checkout")
    monkeypatch.setattr(
        merge_debug,
        "relpath",
        lambda path: ntpath.relpath(str(path), r"D:\checkout"),
    )

    assert (
        merge_debug._artifact_path(
            PureWindowsPath(r"D:\checkout\debug_output\decisions.json")
        )
        == r"debug_output\decisions.json"
    )
    assert (
        merge_debug._artifact_path(PureWindowsPath(r"C:\temp\decisions.json"))
        == r"C:\temp\decisions.json"
    )

    failure = ValueError("unrelated path error")

    def invalid_relpath(path):
        raise failure

    monkeypatch.setattr(merge_debug, "relpath", invalid_relpath)
    with pytest.raises(ValueError) as rejected:
        merge_debug._artifact_path(
            PureWindowsPath(r"D:\checkout\debug_output\decisions.json")
        )
    assert rejected.value is failure


def test_merge_checks_supply_exact_debug_bytes_without_touching_filesystem(monkeypatch):
    def deny_write(*args, **kwargs):
        raise AssertionError("The merge capability must use its supplied artifact port")

    monkeypatch.setattr(Path, "mkdir", deny_write)
    monkeypatch.setattr(Path, "write_bytes", deny_write)
    monkeypatch.setattr(Path, "write_text", deny_write)
    writer = Mock(spec=MergeDebugWriter)
    writer.write_merge.return_value = MergeDebugPaths("decisions.json", "merged.ttl")
    result = evaluate_and_apply_merge(
        regest_id="record",
        version="1",
        decisions=[{"operation": "add", "source_iri": "https://hisqu.de/rgo#Added"}],
        generated_tbox=PREFIXES + ':Added a owl:Class ; rdfs:label "Added"@en .',
        generated_abox="",
        target_context=_target_context(":Existing a owl:Class ."),
        debug_writer=writer,
    )
    assert result.response["status"] == "applied"
    assert result.response["decisions_path"] == "decisions.json"
    assert result.response["merged_ontology_path"] == "merged.ttl"
    writer.write_decisions.assert_not_called()
    writer.write_merge.assert_called_once()
    record, version, target_version, decisions, merged = (
        writer.write_merge.call_args.args
    )
    assert (record, version, target_version) == ("record", "1", "1.0.0")
    assert json.loads(decisions)[0]["source_iri"] == "https://hisqu.de/rgo#Added"
    assert set(Graph().parse(data=merged, format="turtle")) == set(
        Graph().parse(data=result.response["merged_ontology_ttl"], format="turtle")
    )


def test_target_context_uses_selected_source_and_owns_its_graph():
    calls = []

    def loader(version: str) -> str:
        calls.append(version)
        return PREFIXES + ":Target a owl:Class ."

    first = get_target_ontology_context("v2.0.0", content_loader=loader)
    second = get_target_ontology_context("2.0.0", content_loader=loader)
    assert first is not second
    assert set(first.graph) == set(second.graph)
    first.graph.remove((None, None, None))
    assert len(second.graph) > 0
    assert calls == ["2.0.0", "2.0.0"]

    other_branch = get_target_ontology_context(
        "2.0.0", content_loader=lambda _: PREFIXES + ":OtherBranch a owl:Class ."
    )
    assert set(other_branch.graph) != set(second.graph)


def test_target_context_loader_errors_propagate():
    failure = RuntimeError("fetch failed")
    calls = []

    def failing_loader(version: str) -> str:
        calls.append(version)
        raise failure

    with pytest.raises(RuntimeError) as rejected:
        get_target_ontology_context("3.0.0", content_loader=failing_loader)
    assert rejected.value is failure
    assert calls == ["3.0.0"]


def test_owned_fco_module_is_a_valid_add_destination(tmp_path):
    target = get_target_ontology_context(
        "1.0.0",
        content_loader=lambda _: {
            "rgo_core": PREFIXES + ':Target a owl:Class ; rdfs:label "Target" .',
            "fco": PREFIXES + 'fco:Existing a owl:Class ; rdfs:label "Existing" .',
        },
    )
    result = evaluate_and_apply_merge(
        regest_id="owned",
        version="1",
        target_context=target,
        generated_tbox=PREFIXES + 'fco:New a owl:Class ; rdfs:label "New" .',
        generated_abox="",
        decisions=[
            {"operation": "add", "source_iri": "fco:New", "target_document": "fco.ttl"}
        ],
        debug_writer=FileMergeDebugWriter(tmp_path),
    )
    assert result.response["can_apply"] is True
    files = result.response["merged_ontology_files"]
    assert "https://hisqu.de/fco#New" in {
        str(subject)
        for subject in Graph().parse(data=files["fco"], format="turtle").subjects()
    }
    assert "https://hisqu.de/fco#New" not in {
        str(subject)
        for subject in Graph().parse(data=files["rgo_core"], format="turtle").subjects()
    }


@pytest.mark.parametrize("operation", ["add", "merge"])
def test_readonly_import_is_context_without_write_authority(tmp_path, operation):
    target = get_target_ontology_context(
        "1.0.0",
        owned_document_ids=("rgo_core",),
        content_loader=lambda _: {
            "rgo_core": PREFIXES + ':Target a owl:Class ; rdfs:label "Target" .',
            "external": PREFIXES + 'fco:Imported a owl:Class ; rdfs:label "Imported" .',
        },
    )
    imported_before = set(target.document.part_by_id()["external"].graph)
    review = build_merge_review(
        regest_id="readonly",
        version="1",
        target_ontology_version="1.0.0",
        generated_data={
            "tbox": PREFIXES + ':Source a owl:Class ; rdfs:label "Source" .'
        },
        target_context=target,
    )
    assert [document["id"] for document in review["target_documents"]] == ["rgo_core"]
    assert all(
        candidate["entity"]["iri"] != "https://hisqu.de/fco#Imported"
        for row in review["rows"]
        for candidate in row["candidates"]
    )
    decision = {
        "operation": operation,
        "source_iri": "rgo:Source",
        "target_document": "external",
        "target_iri": "fco:Imported",
        "fields": {},
    }
    with pytest.raises(MergeReviewError) as failure:
        evaluate_and_apply_merge(
            regest_id="readonly",
            version="1",
            target_context=target,
            generated_tbox=PREFIXES + ':Source a owl:Class ; rdfs:label "Source" .',
            generated_abox="",
            decisions=[decision],
            debug_writer=FileMergeDebugWriter(tmp_path),
        )
    assert failure.value.code == (
        "ontology.merge.add.target_document_unknown"
        if operation == "add"
        else "ontology.merge.target.unknown"
    )
    assert set(target.document.part_by_id()["external"].graph) == imported_before
    assert list(tmp_path.iterdir()) == []


def test_same_version_different_branch_bytes_do_not_share_mutable_graphs():
    first = get_target_ontology_context(
        "1.0.0",
        cache_key="first:1.0.0",
        content_loader=lambda _: PREFIXES + ":First a owl:Class .",
    )
    second = get_target_ontology_context(
        "1.0.0",
        cache_key="second:1.0.0",
        content_loader=lambda _: PREFIXES + ":Second a owl:Class .",
    )
    assert {entity.iri for entity in first.entities.entities} != {
        entity.iri for entity in second.entities.entities
    }
    first.graph.remove((None, None, None))
    assert len(second.graph) > 0


def test_add_cannot_redefine_imported_entity_in_owned_destination(tmp_path):
    target = get_target_ontology_context(
        "1",
        owned_document_ids=("owned",),
        content_loader=lambda _: {
            "owned": PREFIXES + ':Owned a owl:Class ; rdfs:label "Owned" .',
            "imported": PREFIXES + 'fco:Imported a owl:Class ; rdfs:label "Imported" .',
        },
    )
    with pytest.raises(MergeReviewError) as failure:
        evaluate_and_apply_merge(
            regest_id="readonly",
            version="1",
            target_context=target,
            generated_tbox=PREFIXES
            + 'fco:Imported a owl:Class ; rdfs:label "Changed" .',
            generated_abox="",
            decisions=[
                {
                    "operation": "add",
                    "source_iri": "fco:Imported",
                    "target_document": "owned",
                }
            ],
            debug_writer=FileMergeDebugWriter(tmp_path),
        )
    assert failure.value.code == "ontology.merge.add.readonly_definition"
    assert list(tmp_path.iterdir()) == []
