"""Offline checks of source ownership, bounded ranking and rendered budgets."""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS
import pytest
from pydantic import ValidationError
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.knowledge import (
    KnowledgeConfig,
    ModuleOwnership,
    build_index,
    describe_term,
    rank_terms,
    select_context,
)

EX = Namespace("https://example.test/model#")
OTHER = Namespace("https://external.test/vocab#")
SHA = "a" * 64


def _config(**overrides: object) -> KnowledgeConfig:
    return KnowledgeConfig.model_validate(
        {
            "modules": [
                {
                    "module_id": "core",
                    "ontology_iri": str(EX),
                    "repository": "owner/model",
                    "path": "core.ttl",
                    "owned_namespaces": [str(EX)],
                }
            ],
            "annotation_class_iris": [str(EX.Annotation)],
            "max_seed_terms": 2,
            "max_neighbors_per_term": 2,
            "max_expanded_terms": 3,
            **overrides,
        }
    )


def _graph() -> Graph:
    graph = Graph()
    for term, label, definition in (
        (EX.Annotation, "Annotation", "A reviewed text label"),
        (EX.Review, "Review", "Reviews a label"),
        (EX.Note, "Note", "A short note"),
        (OTHER.External, "External", "Imported term"),
    ):
        graph.add((term, RDF.type, OWL.Class))
        graph.add((term, RDFS.label, Literal(label)))
        graph.add((term, SKOS.definition, Literal(definition)))
    graph.add((EX.Annotation, RDFS.subClassOf, EX.Review))
    graph.add((EX.Review, RDFS.subClassOf, EX.Annotation))
    graph.add((EX.Annotation, RDFS.subClassOf, OTHER.External))
    graph.add((EX.uses, RDFS.domain, EX.Annotation))
    graph.add((EX.Annotation, EX.uses, EX.Note))
    return graph


def _count(text: str) -> int:
    return len(text.split())


def test_source_ownership_and_configured_roles() -> None:
    graph = _graph()
    index = build_index({"core": graph}, config=_config(), closure_sha256=SHA)
    assert index.terms[str(EX.Annotation)].module_id == "core"
    assert index.terms[str(EX.Annotation)].source_path == "core.ttl"
    assert index.terms[str(OTHER.External)].module_id is None
    assert index.terms[str(EX.uses)].kind == "property"
    assert index.terms[str(EX.Annotation)].definition == "A reviewed text label"
    assert tuple(
        item.term.iri
        for item in rank_terms(
            index,
            "reviewed annotation",
            annotation_only=True,
        )
    ) == (str(EX.Annotation),)

    changed_config = _config(definition_predicates=[str(RDFS.comment)])
    changed = build_index({"core": graph}, config=changed_config, closure_sha256=SHA)
    assert changed.terms[str(EX.Annotation)].definition is None
    assert changed.identity_sha256 != index.identity_sha256


def test_cycles_dense_imports_and_ties_are_bounded_and_deterministic() -> None:
    graph = _graph()
    for number in range(50):
        imported = URIRef(f"{OTHER}Neighbor{number:02d}")
        graph.add((imported, RDFS.label, Literal("Annotation neighbor")))
        graph.add((EX.Annotation, RDFS.subClassOf, imported))
    index = build_index({"core": graph}, config=_config(), closure_sha256=SHA)
    first = rank_terms(index, "annotation")
    second = rank_terms(index, "annotation")
    assert first == second
    assert len(first) <= 3
    assert len({item.term.iri for item in first}) == len(first)


def test_small_model_full_and_ranked_budget_count_both_tiers() -> None:
    index = build_index({"core": _graph()}, config=_config(), closure_sha256=SHA)
    full = select_context(index, "unknown", token_budget=1000, token_counter=_count)
    assert full.mode == "full"
    assert {term.term.iri for term in full.terms} == {
        str(EX.Annotation),
        str(EX.Review),
        str(EX.Note),
        str(EX.uses),
    }
    assert all(term.tier == "full" for term in full.terms)
    assert "subClassOf: Review" in full.text
    ranked = select_context(
        index,
        "reviewed annotation",
        token_budget=20,
        token_counter=_count,
        mode="ranked",
        full_detail_limit=1,
    )
    assert ranked.mode == "ranked"
    assert ranked.token_count <= 20
    assert _count(ranked.text) == ranked.token_count
    assert all(term.reason for term in ranked.terms)
    assert all(term.term.iri in index.terms for term in ranked.terms)


def test_description_key_changes_with_related_label_and_config() -> None:
    graph = _graph()
    before = build_index({"core": graph}, config=_config(), closure_sha256=SHA)
    description = describe_term(before, str(EX.Annotation))
    assert "Review" in description.text
    graph.set((EX.Review, RDFS.label, Literal("Assessment")))
    after = build_index({"core": graph}, config=_config(), closure_sha256=SHA)
    updated = describe_term(after, str(EX.Annotation))
    assert updated.cache_key != description.cache_key
    assert "Assessment" in updated.text
    assert (
        describe_term(before, str(EX.Annotation), max_neighbors=0).cache_key
        != description.cache_key
    )


def test_shared_namespace_uses_declaring_source_and_rejects_conflicts() -> None:
    config = KnowledgeConfig(
        modules=(
            ModuleOwnership(
                module_id="core",
                ontology_iri=str(EX),
                repository="owner/model",
                path="core.ttl",
                owned_namespaces=(str(EX),),
            ),
            ModuleOwnership(
                module_id="events",
                ontology_iri=str(EX) + "events",
                repository="owner/model",
                path="events.ttl",
                owned_namespaces=(str(EX),),
            ),
        )
    )
    core, events = Graph(), Graph()
    core.add((EX.Annotation, RDFS.label, Literal("Annotation")))
    events.add((EX.Event, RDFS.label, Literal("Event")))
    index = build_index(
        {"core": core, "events": events}, config=config, closure_sha256=SHA
    )
    assert index.terms[str(EX.Annotation)].source_path == "core.ttl"
    assert index.terms[str(EX.Event)].source_path == "events.ttl"
    events.add((EX.Annotation, RDFS.label, Literal("Other annotation")))
    before_terms = dict(index.terms)
    before_graphs = (set(core), set(events))
    assert (EX.Annotation, RDFS.label, None) in core and (
        EX.Annotation,
        RDFS.label,
        None,
    ) in events
    with pytest.raises(IntegrityViolation) as rejected:
        build_index({"core": core, "events": events}, config=config, closure_sha256=SHA)
    assert rejected.value.code == "integrity_violation"
    assert dict(index.terms) == before_terms
    assert (set(core), set(events)) == before_graphs


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("token_budget", 0, "knowledge.context.budget_not_positive"),
        ("full_detail_limit", -1, "knowledge.context.detail_limit_negative"),
    ],
)
def test_context_limits_reject_only_the_changed_choice(field, value, code):
    index = build_index({"core": _graph()}, config=_config(), closure_sha256=SHA)
    limits = {"token_budget": 1000, "full_detail_limit": 0}
    accepted = select_context(index, "annotation", token_counter=_count, **limits)
    with pytest.raises(InvalidRequest) as rejected:
        select_context(
            index, "annotation", token_counter=_count, **{**limits, field: value}
        )
    assert rejected.value.code == code
    assert (
        select_context(index, "annotation", token_counter=_count, **limits) == accepted
    )


@pytest.mark.parametrize(
    "damage", ["closure_hash", "missing_graph", "annotation_classes"]
)
def test_invalid_frozen_index_contract_is_an_integrity_failure(damage):
    graph, config = _graph(), _config()
    accepted = build_index({"core": graph}, config=config, closure_sha256=SHA)
    with pytest.raises(IntegrityViolation) as rejected:
        if damage == "closure_hash":
            build_index({"core": graph}, config=config, closure_sha256="invalid")
        elif damage == "missing_graph":
            build_index({}, config=config, closure_sha256=SHA)
        else:
            missing = build_index(
                {"core": graph},
                config=config.model_copy(update={"annotation_class_iris": ()}),
                closure_sha256=SHA,
            )
            rank_terms(missing, "annotation", annotation_only=True)
    assert rejected.value.code == "integrity_violation"
    assert (
        build_index({"core": graph}, config=config, closure_sha256=SHA).identity_sha256
        == accepted.identity_sha256
    )


def test_import_graph_contributes_labels_without_own_authority() -> None:
    own = Graph()
    imported = Graph()
    own.add((EX.Annotation, RDFS.label, Literal("Annotation")))
    own.add((EX.Annotation, RDFS.subClassOf, OTHER.External))
    imported.add((OTHER.External, RDFS.label, Literal("Imported parent")))
    index = build_index(
        {"core": own, "imported": imported}, config=_config(), closure_sha256=SHA
    )
    assert index.terms[str(OTHER.External)].label == "Imported parent"
    assert index.terms[str(OTHER.External)].module_id is None
    assert index.terms[str(EX.Annotation)].module_id == "core"


def test_knowledge_source_paths_are_explicit_and_relative() -> None:
    with pytest.raises(ValidationError) as rejected:
        ModuleOwnership(
            module_id="core",
            ontology_iri=str(EX),
            repository="owner/model",
            path="../core.ttl",
            owned_namespaces=(str(EX),),
        )
    assert [(error["type"], error["loc"]) for error in rejected.value.errors()] == [
        ("value_error", ())
    ]
