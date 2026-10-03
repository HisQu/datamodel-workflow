"""Candidate graph patches preserve source ownership and explicit removals."""

from __future__ import annotations

import hashlib
import json

import pytest
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

from datamodel_workflow.datamodel.design.candidate import candidate_artifacts
from datamodel_workflow.datamodel.design.proposals import ModelProposal, parse_model
from datamodel_workflow.datamodel.validation.models import RdfInput

OWN = "https://example.org/own#"
PREFIXES = """@prefix own: <https://example.org/own#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""
BASE = PREFIXES + 'own:Petition a owl:Class ; rdfs:label "Old" .\n'
OTHER = PREFIXES + "own:Shared a owl:Class .\n"
SHAPE_PREFIXES = PREFIXES + "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
SHAPES = SHAPE_PREFIXES + 'own:PetitionShape a sh:NodeShape ; sh:message "old" .\n'


def _source(path: str, text: str, *, sha: str | None = None) -> RdfInput:
    raw = text.encode()
    return RdfInput(path, raw, sha or hashlib.sha256(raw).hexdigest())


def _model(**updates: object) -> ModelProposal:
    payload: dict[str, object] = {
        "summary": "The petitioner is modelled.",
        "tbox": PREFIXES + "own:Petition a owl:Class .\n",
        "abox": PREFIXES + "own:p1 a own:Petition .\n",
        "shapes": "",
    }
    payload.update(updates)
    parsed, issues = parse_model(json.dumps(payload))
    assert parsed is not None, issues
    return parsed


def _graph(source: RdfInput) -> Graph:
    return Graph().parse(data=source.content, format=source.format)


def _reject_candidate(code: str, model: ModelProposal, **options) -> None:
    frozen_model = model.model_dump_json()
    originals = tuple(
        (item, item.content, item.sha256)
        for item in (
            *options["base_modules"],
            *options.get("shape_modules", ()),
        )
    )
    with pytest.raises(
        IntegrityViolation if code == "integrity_violation" else InvalidRequest
    ) as failure:
        candidate_artifacts(model, **options)
    assert failure.value.code == code
    assert model.model_dump_json() == frozen_model
    assert all(
        (item.content, item.sha256) == (content, sha)
        for item, content, sha in originals
    )


def test_one_target_changes_and_unchanged_sources_keep_exact_bytes() -> None:
    target = _source("own.ttl", BASE)
    other = _source("other.ttl", OTHER)
    model = _model(
        tbox=PREFIXES
        + "own:Petition a owl:Class .\n"
        + "own:NewTerm a owl:Class .\n"
        + "own:Shared a owl:Class .\n"
    )
    result = candidate_artifacts(
        model,
        base_modules=(target, other),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    assert result.modules[1] is other
    candidate = _graph(result.modules[0])
    assert (URIRef(OWN + "NewTerm"), None, None) in candidate
    assert (URIRef(OWN + "Petition"), RDFS.label, None) in candidate
    assert len(result.tbox_patch.all_staged_additions()) == 1
    assert not result.tbox_patch.all_staged_removals()


@pytest.mark.parametrize(
    "declaration", ["owl:Class", "owl:ObjectProperty", "owl:DatatypeProperty"]
)
def test_existing_only_rejects_new_owned_schema_terms(declaration: str) -> None:
    _reject_candidate(
        "candidate.schema_extension_forbidden",
        _model(tbox=PREFIXES + f"own:NewTerm a {declaration} .\n"),
        base_modules=(_source("own.ttl", BASE),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        schema_term_mode="existing_only",
    )


def test_existing_only_keeps_existing_schema_and_new_abox_individuals() -> None:
    model = _model(abox=PREFIXES + "own:newPetition a own:Petition .\n")
    result = candidate_artifacts(
        model,
        base_modules=(_source("own.ttl", BASE),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        schema_term_mode="existing_only",
    )
    assert result.modules[0].content == _source("own.ttl", BASE).content
    assert "own:newPetition" in model.abox


@pytest.mark.parametrize(
    "statement",
    [
        "own:NewClass rdfs:subClassOf own:Petition .",
        "own:newProperty rdfs:subPropertyOf own:parent .",
        "own:NewRestriction a owl:Restriction .",
    ],
)
def test_existing_only_rejects_undeclared_schema_axiom_subject(statement: str) -> None:
    base = BASE + "own:parent a owl:ObjectProperty .\n"
    _reject_candidate(
        "candidate.schema_extension_forbidden",
        _model(tbox=PREFIXES + statement),
        base_modules=(_source("own.ttl", base),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        schema_term_mode="existing_only",
    )


def test_existing_only_allows_annotation_on_an_existing_schema_subject() -> None:
    result = candidate_artifacts(
        _model(tbox=PREFIXES + 'own:Petition rdfs:comment "review note" .'),
        base_modules=(_source("own.ttl", BASE),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        schema_term_mode="existing_only",
    )
    assert (URIRef(OWN + "Petition"), RDFS.comment, None) in _graph(result.modules[0])


def test_changed_existing_value_needs_explicit_owned_removal() -> None:
    target = _source("own.ttl", BASE)
    model = _model(tbox=PREFIXES + 'own:Petition a owl:Class ; rdfs:label "New" .\n')
    without_removal = candidate_artifacts(
        model,
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    graph = _graph(without_removal.modules[0])
    assert (URIRef(OWN + "Petition"), RDFS.label, None) in graph
    assert len(tuple(graph.objects(URIRef(OWN + "Petition"), RDFS.label))) == 2

    removal = '<https://example.org/own#Petition> <http://www.w3.org/2000/01/rdf-schema#label> "Old" .\n'
    changed = candidate_artifacts(
        model.model_copy(update={"tbox_removals_nt": removal}),
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    labels = tuple(
        _graph(changed.modules[0]).objects(URIRef(OWN + "Petition"), RDFS.label)
    )
    assert tuple(map(str, labels)) == ("New",)
    assert len(changed.tbox_patch.all_staged_removals()) == 1


def test_same_namespace_other_module_term_is_read_only() -> None:
    _reject_candidate(
        "candidate.non_target_term_changed",
        _model(tbox=PREFIXES + 'own:Shared rdfs:label "changed" .\n'),
        base_modules=(_source("own.ttl", BASE), _source("other.ttl", OTHER)),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )


def test_imported_term_and_blank_restriction_can_only_be_copied_unchanged() -> None:
    imported = """@prefix ext: <https://example.org/ext#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ext:Person a owl:Class ;
  rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ext:hasName ] .
"""
    identical = PREFIXES + imported + "own:NewTerm a owl:Class .\n"
    target = _source("own.ttl", BASE)
    other = _source("external.ttl", imported)
    composed = candidate_artifacts(
        _model(tbox=identical),
        base_modules=(target, other),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    assert composed.modules[1] is other
    assert (URIRef(OWN + "NewTerm"), None, None) in _graph(composed.modules[0])
    _reject_candidate(
        "candidate.non_target_term_changed",
        _model(tbox=identical.replace("ext:hasName", "ext:hasAlias")),
        base_modules=(target, other),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    _reject_candidate(
        "candidate.non_target_term_changed",
        _model(tbox=identical + 'ext:Person rdfs:label "changed" .\n'),
        base_modules=(target, other),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    _reject_candidate(
        "candidate.term_not_owned",
        _model(tbox=identical + "<https://example.org/owner#Bad> a owl:Class .\n"),
        base_modules=(target, other),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )


def test_replayed_blank_node_patch_has_identical_candidate_hashes() -> None:
    shape_target = _source("own-shapes.ttl", SHAPE_PREFIXES)
    model = _model(
        tbox=PREFIXES + "own:Petition rdfs:subClassOf [ a owl:Restriction ;"
        " owl:onProperty own:petitioner ] .\n",
        shapes=SHAPE_PREFIXES + "own:PetitionShape a sh:NodeShape ;"
        " sh:targetClass own:Petition ;"
        " sh:property [ sh:path own:petitioner ; sh:minCount 1 ] .\n",
    )
    kwargs = dict(
        base_modules=(_source("own.ttl", BASE),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        shape_modules=(shape_target,),
        target_shapes_path="own-shapes.ttl",
    )
    first = candidate_artifacts(model, **kwargs)
    second = candidate_artifacts(model, **kwargs)
    assert first.modules[0].content == second.modules[0].content
    assert first.modules[0].sha256 == second.modules[0].sha256
    assert first.shape_modules[0].content == second.shape_modules[0].content
    assert first.shapes is not None and second.shapes is not None
    assert first.shapes.sha256 == second.shapes.sha256


def test_imports_and_ontology_identity_need_separate_snapshot_review() -> None:
    header = (
        "own:ontology a owl:Ontology ; "
        "owl:imports <https://external.test/ontology> ; "
        "owl:versionIRI <https://example.org/own/v1> .\n"
    )
    target = _source("own.ttl", BASE + header)
    kwargs = dict(
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    unchanged = candidate_artifacts(
        _model(tbox=PREFIXES + header + "own:NewTerm a owl:Class .\n"),
        **kwargs,
    )
    assert len(unchanged.tbox_patch.all_staged_additions()) == 1
    for statement in (
        "own:ontology owl:imports <https://external.test/changed> .\n",
        "own:ontology owl:versionIRI <https://example.org/own/v2> .\n",
        "own:anotherOntology a owl:Ontology .\n",
    ):
        _reject_candidate(
            "candidate.ontology_identity_change",
            _model(tbox=PREFIXES + statement),
            **kwargs,
        )
    for removal in (
        "<https://example.org/own#ontology> <http://www.w3.org/2002/07/owl#imports> <https://external.test/ontology> .\n",
        "<https://example.org/own#ontology> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Ontology> .\n",
        "<https://example.org/own#ontology> <http://www.w3.org/2002/07/owl#versionIRI> <https://example.org/own/v1> .\n",
    ):
        _reject_candidate(
            "candidate.ontology_identity_change",
            _model(
                tbox=PREFIXES + "own:NewTerm a owl:Class .\n", tbox_removals_nt=removal
            ),
            **kwargs,
        )


def test_shape_patch_changes_only_selected_file_and_returns_combined_checker_graph() -> (
    None
):
    shape_target = _source("own-shapes.ttl", SHAPES)
    shape_other = _source(
        "other-shapes.ttl", SHAPE_PREFIXES + "own:OtherShape a sh:NodeShape .\n"
    )
    removal = '<https://example.org/own#PetitionShape> <http://www.w3.org/ns/shacl#message> "old" .\n'
    result = candidate_artifacts(
        _model(
            shapes=SHAPE_PREFIXES
            + 'own:PetitionShape a sh:NodeShape ; sh:message "new" .\n',
            shape_removals_nt=removal,
        ),
        base_modules=(_source("own.ttl", BASE),),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        shape_modules=(shape_target, shape_other),
        target_shapes_path="own-shapes.ttl",
    )
    assert result.shape_modules[1] is shape_other
    assert result.shapes is not None
    assert (URIRef(OWN + "OtherShape"), None, None) in _graph(result.shapes)
    assert {
        str(value)
        for value in _graph(result.shape_modules[0]).objects(
            URIRef(OWN + "PetitionShape"), URIRef("http://www.w3.org/ns/shacl#message")
        )
    } == {"new"}


def test_rejects_unverified_or_forbidden_removal_and_conflict() -> None:
    target = _source("own.ttl", BASE)
    bad_hash = _source("other.ttl", OTHER, sha="0" * 64)
    _reject_candidate(
        "integrity_violation",
        _model(),
        base_modules=(target, bad_hash),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    missing = '<https://example.org/own#Petition> <http://www.w3.org/2000/01/rdf-schema#label> "Missing" .\n'
    _reject_candidate(
        "candidate.removal_not_owned",
        _model(tbox_removals_nt=missing),
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    bnode = '_:x <http://www.w3.org/2000/01/rdf-schema#label> "Old" .\n'
    _reject_candidate(
        "candidate.blank_node_removal",
        _model(tbox_removals_nt=bnode),
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    old = '<https://example.org/own#Petition> <http://www.w3.org/2000/01/rdf-schema#label> "Old" .\n'
    _reject_candidate(
        "candidate.proposed_removal_overlap",
        _model(tbox=BASE, tbox_removals_nt=old),
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
    _reject_candidate(
        "candidate.shape_target_required",
        _model(shapes=SHAPES),
        base_modules=(target,),
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
    )
