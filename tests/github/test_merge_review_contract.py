"""Contract tests for ontology matching review and decision serialization."""

import json
import ntpath
from pathlib import Path, PureWindowsPath

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS
from rdflib.plugins.parsers.notation3 import BadSyntax

from ontology_merging.decision_io import load_decisions
from ontology_merging.model import EntityType
from ontology_merging.ontology_io import extract_entities

from datamodel_workflow.ontology_refs import ttl_sha256
from datamodel_workflow import ontology_merge_review
from datamodel_workflow.ontology_merge_review import (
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
@prefix : <http://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def test_artifact_paths_across_windows_drives(monkeypatch):
    monkeypatch.setattr(ontology_merge_review, "getcwd", lambda: r"D:\checkout")
    monkeypatch.setattr(
        ontology_merge_review,
        "relpath",
        lambda path: ntpath.relpath(str(path), r"D:\checkout"),
    )

    assert ontology_merge_review._artifact_path(
        PureWindowsPath(r"D:\checkout\debug_output\decisions.json")
    ) == r"debug_output\decisions.json"
    assert ontology_merge_review._artifact_path(
        PureWindowsPath(r"C:\temp\decisions.json")
    ) == r"C:\temp\decisions.json"

    failure = ValueError("unrelated path error")

    def invalid_relpath(path):
        raise failure

    monkeypatch.setattr(ontology_merge_review, "relpath", invalid_relpath)
    with pytest.raises(ValueError) as rejected:
        ontology_merge_review._artifact_path(
            PureWindowsPath(r"D:\checkout\debug_output\decisions.json")
        )
    assert rejected.value is failure


def _target_context(ttl: str, version: str = "1.0.0") -> TargetOntologyContext:
    graph = Graph().parse(data=PREFIXES + ttl, format="turtle")
    return TargetOntologyContext(
        version=version,
        graph=graph,
        entities=extract_entities(graph),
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
    assert operations["http://example.org/Existing"] == "merge"
    assert operations["http://example.org/MergeSource"] == "merge"
    assert operations["http://example.org/ReviewSource"] == "review"
    assert operations["http://example.org/NewSource"] == "add"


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
        "http://example.org/Labeled": "add",
    }
    assert "http://example.org/ReferenceOnly" not in operations
    assert "http://example.org/ExistingUnlabeled" not in operations
    assert "http://example.org/NewUnlabeled" not in operations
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
        target_context=_target_context(':Target a owl:Class ; rdfs:label "Target"@en .'),
        branch="feature_foo",
    )

    row_iris = {row["source"]["iri"] for row in review["rows"]}
    assert row_iris == {"http://example.org/DecisionClass"}

    viewer_model = review["snippet_viewer_model"]
    assert viewer_model["source"] == {
        "branch": "feature_foo",
        "version": "review:10300057:1.0.0",
        "ttlSha256": ttl_sha256(snippet),
        "classification": "explicit_normalized",
        "warnings": [],
    }

    classes = {
        entity["iri"]: entity
        for entity in viewer_model["entitiesByType"]["classes"]
    }
    object_properties = {
        entity["iri"]: entity
        for entity in viewer_model["entitiesByType"]["objectProperties"]
    }
    assert "http://example.org/DecisionClass" in classes
    assert "http://example.org/UnlabeledChild" in classes
    assert "http://example.org/UnlabeledParent" in classes
    assert object_properties["http://example.org/relatedTo"]["domain"] == [
        "http://example.org/DecisionClass"
    ]
    assert object_properties["http://example.org/relatedTo"]["range"] == [
        "http://example.org/UnlabeledParent"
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
        rows_by_iri["http://example.org/InferredParent"]["source"]["entity_type"]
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
    assert candidate["entity"]["iri"] == "http://example.org/Hospital"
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
    assert candidate_iris == {"http://example.org/ClassTarget"}


def test_malformed_turtle_is_rejected():
    with pytest.raises(MergeReviewError) as rejected:
        build_merge_review(
            regest_id="x",
            version="1",
            target_ontology_version="1.0.0",
            generated_data={"tbox": "@prefix : <http://example.org/> . :Bad a ."},
            target_context=_target_context(":Target a owl:Class ."),
        )
    assert isinstance(rejected.value.__cause__, BadSyntax)


def test_generated_tbox_validation_accepts_valid_turtle_and_rejects_invalid():
    validate_generated_tbox(PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .')

    with pytest.raises(MergeReviewError) as rejected:
        validate_generated_tbox("@prefix : <http://example.org/> . :Source a .")
    assert isinstance(rejected.value.__cause__, BadSyntax)


def test_generated_abox_validation_accepts_valid_turtle_and_rejects_invalid():
    validate_generated_abox(PREFIXES + ":instance a :Source .")

    with pytest.raises(MergeReviewError) as rejected:
        validate_generated_abox("@prefix : <http://example.org/> . :instance a .")
    assert isinstance(rejected.value.__cause__, BadSyntax)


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
        {"operation": "add", "source_iri": "http://example.org/AddClass"},
        {
            "operation": "merge",
            "source_iri": "http://example.org/MergeClass",
            "target_iri": "http://example.org/TargetClass",
            "fields": {
                "http://www.w3.org/2004/02/skos/core#definition": "replace",
                "http://www.w3.org/2000/01/rdf-schema#subClassOf": "reject",
            },
        },
        {
            "operation": "reject",
            "source_iri": "http://example.org/RejectProperty",
        },
    ]

    path, normalized = validate_and_write_debug_decisions(
        regest_id="10/3",
        version="1.0.0",
        decisions=decisions,
        generated_tbox=snippet,
        target_context=target,
        output_dir=tmp_path,
    )

    output_path = tmp_path / Path(path).name
    assert json.loads(output_path.read_text(encoding="utf-8")) == normalized
    loaded = load_decisions(output_path)
    assert len(loaded) == 3
    merge_operation = next(
        decision.operation
        for decision in loaded
        if getattr(decision.operation, "source_iri", "")
        == "http://example.org/MergeClass"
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


def test_merge_validation_rejects_non_source_predicates(tmp_path):
    source = Graph().parse(data=PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .', format="turtle")
    assert not any(source.triples((URIRef("http://example.org/Source"), URIRef("http://www.w3.org/2004/02/skos/core#definition"), None)))
    with pytest.raises(MergeReviewError):
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=[
                {
                    "operation": "merge",
                    "source_iri": "http://example.org/Source",
                    "target_iri": "http://example.org/Target",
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
            output_dir=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []

def test_merge_validation_requires_reject_for_identical_fields(tmp_path):
    source = Graph().parse(data=PREFIXES + ':Source a owl:Class ; rdfs:label "Shared"@en .', format="turtle")
    target = _target_context(':Target a owl:Class ; rdfs:label "Shared"@en .')
    assert set(source.objects(URIRef("http://example.org/Source"), RDFS.label)) == set(target.graph.objects(URIRef("http://example.org/Target"), RDFS.label))
    before_target = set(target.graph)
    with pytest.raises(MergeReviewError):
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=[
                {
                    "operation": "merge",
                    "source_iri": "http://example.org/Source",
                    "target_iri": "http://example.org/Target",
                    "fields": {
                        "http://www.w3.org/2000/01/rdf-schema#label": "replace",
                    },
                }
            ],
            generated_tbox=(
                PREFIXES + ':Source a owl:Class ; rdfs:label "Shared"@en .'
            ),
            target_context=target,
            output_dir=tmp_path,
        )

    assert set(target.graph) == before_target
    assert list(tmp_path.iterdir()) == []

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
                "source_iri": "http://example.org/RejectedParent",
            },
            {
                "operation": "add",
                "source_iri": "http://example.org/Child",
            },
        ],
        generated_tbox=snippet,
        generated_abox=PREFIXES + ":instance a :Child .",
        target_context=_target_context(
            ':Existing a owl:Class ; rdfs:label "Existing"@en .'
        ),
        output_dir=tmp_path,
    )

    assert result.edited_snippet_turtle is None
    assert result.response["status"] == "conflicts"
    assert result.response["can_apply"] is False
    assert result.response["conflicts"][0]["unresolved_iri"] == (
        "http://example.org/RejectedParent"
    )
    assert result.response["conflicts"][0]["affected_triples"][0] == {
        "subject": "http://example.org/Child",
        "predicate": "http://www.w3.org/2000/01/rdf-schema#subClassOf",
        "object": "http://example.org/RejectedParent",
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
            {"operation": "add", "source_iri": "http://example.org/Parent"},
            {"operation": "add", "source_iri": "http://example.org/Child"},
        ],
        generated_tbox=snippet,
        generated_abox=PREFIXES + ":instance a :Child .",
        target_context=_target_context(
            ':Existing a owl:Class ; rdfs:label "Existing"@en .'
        ),
        output_dir=tmp_path,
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
                "source_iri": "http://example.org/Source",
                "target_iri": "http://example.org/Target",
            },
            {"operation": "reject", "source_iri": "http://example.org/Rejected"},
        ],
        generated_tbox=snippet,
        generated_abox=abox,
        target_context=_target_context(
            ':Target a owl:Class ; rdfs:label "Source"@en .'
        ),
        output_dir=tmp_path,
    )

    assert result.response["status"] == "applied"
    assert result.response["abox_dropped_triples"] == 3
    assert result.response["abox_dropped_subjects"] == ["http://example.org/dropped"]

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
    ("decisions", "case"),
    [
        (
            [
                {"operation": "add", "source_iri": "http://example.org/Source"},
                {"operation": "reject", "source_iri": "http://example.org/Source"},
            ],
            "duplicate_source",
        ),
        ([], "missing_source"),
        (
            [
                {
                    "operation": "merge",
                    "source_iri": "http://example.org/Source",
                    "target_iri": "http://example.org/PropertyTarget",
                    "fields": {
                        "http://www.w3.org/2000/01/rdf-schema#label": "add",
                    },
                }
            ],
            "incompatible_types",
        ),
    ],
)
def test_debug_decision_validation_errors(decisions, case, tmp_path):
    before = json.dumps(decisions, sort_keys=True)
    target = _target_context(':PropertyTarget a owl:ObjectProperty ; rdfs:label "Property"@en .')
    before_target = set(target.graph)
    if case == "duplicate_source":
        assert len(decisions) == 2 and decisions[0]["source_iri"] == decisions[1]["source_iri"]
    elif case == "missing_source":
        assert decisions == []
    else:
        assert case == "incompatible_types"
        assert decisions[0]["operation"] == "merge"
        assert next(iter(target.entities.entities)).entity_type is EntityType.OBJECT_PROPERTY
    with pytest.raises(MergeReviewError):
        validate_and_write_debug_decisions(
            regest_id="x",
            version="1",
            decisions=decisions,
            generated_tbox=(
                PREFIXES + ':Source a owl:Class ; rdfs:label "Source"@en .'
            ),
            target_context=target,
            output_dir=tmp_path,
        )

    assert json.dumps(decisions, sort_keys=True) == before
    assert set(target.graph) == before_target
    assert list(tmp_path.iterdir()) == []

def test_extracted_source_type_remains_a_class():
    review = _review(
        ':Source a owl:Class ; rdfs:label "Source"@en .',
        ':Target a owl:Class ; rdfs:label "Target"@en .',
    )
    assert review["rows"][0]["source"]["entity_type"] == EntityType.CLASS.value
