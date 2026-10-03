"""RDF and merge-result presentation shared by review and apply."""

from __future__ import annotations
from typing import Any
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.term import Node
from ontology_merging.model import EntityRecord, MergeSuggestion, SimilarityScore
from ontology_merging.operations import MergeFieldAction
from ontology_merging.patch import MergeFieldComparison, PatchPlanner


def merge_entity_payload(entity: EntityRecord, graph: Graph) -> dict[str, Any]:
    subject = URIRef(entity.iri)
    direct_triples = sorted(
        graph.triples((subject, None, None)),
        key=lambda triple: tuple(str(part) for part in triple),
    )
    merge_fields = [
        {
            "predicate_iri": predicate_iri,
            "predicate_label": _to_local_name(predicate_iri),
            "action": MergeFieldAction.ADD.value,
            "configured": False,
            "source_value_count": len(
                list(graph.objects(subject, URIRef(predicate_iri)))
            ),
        }
        for predicate_iri in PatchPlanner.available_merge_field_predicates(
            graph,
            entity.iri,
        )
    ]
    return {
        "iri": entity.iri,
        "label": entity.display_name(),
        "entity_type": entity.entity_type.value,
        "labels": list(entity.labels),
        "alt_labels": list(entity.alt_labels),
        "definitions": list(entity.definitions),
        "superclasses": list(entity.superclasses),
        "subproperties": list(entity.subproperties),
        "domains": list(entity.domains),
        "ranges": list(entity.ranges),
        "merge_fields": merge_fields,
        "triples": [_triple_to_json(triple) for triple in direct_triples],
        "turtle": _serialize_entity(graph, direct_triples),
    }


def _serialize_entity(graph: Graph, triples: list[tuple[Node, Node, Node]]) -> str:
    entity_graph = Graph()
    for prefix, namespace in graph.namespaces():
        entity_graph.bind(prefix, namespace)
    for triple in triples:
        entity_graph.add(triple)
    return serialize_ontology_graph(entity_graph)


def serialize_ontology_graph(graph: Graph) -> str:
    return str(graph.serialize(format="turtle")).strip()


def _triple_to_json(triple: tuple[Node, Node, Node]) -> dict[str, Any]:
    subject, predicate, obj = triple
    return {
        "subject": _term_to_json(subject),
        "predicate": _term_to_json(predicate),
        "object": _term_to_json(obj),
    }


def _plain_triple_to_json(triple: tuple[Node, Node, Node]) -> dict[str, str]:
    subject, predicate, obj = triple
    return {
        "subject": str(subject),
        "predicate": str(predicate),
        "object": str(obj),
    }


def merge_patch_payload(patch_plan: Any) -> dict[str, Any]:
    """
    Convenience function to generate a json-summary including changes,
    decisions and mappings for debugging
    """
    staged_additions = patch_plan.all_staged_additions()
    staged_removals = patch_plan.all_staged_removals()
    return {
        "applied_decision_count": patch_plan.applied_decision_count,
        "entity_mappings": dict(sorted(patch_plan.entity_mappings.items())),
        "added_entities": sorted(patch_plan.added_entities),
        "rejected_entities": sorted(patch_plan.rejected_entities),
        "staged_additions_count": len(staged_additions),
        "staged_removals_count": len(staged_removals),
        "staged_additions": [
            _plain_triple_to_json(triple)
            for triple in sorted(
                staged_additions,
                key=lambda item: tuple(str(part) for part in item),
            )
        ],
        "staged_removals": [
            _plain_triple_to_json(triple)
            for triple in sorted(
                staged_removals,
                key=lambda item: tuple(str(part) for part in item),
            )
        ],
        "staged_additions_by_document": {
            document_id: [
                _plain_triple_to_json(triple)
                for triple in sorted(
                    triples,
                    key=lambda item: tuple(str(part) for part in item),
                )
            ]
            for document_id, triples in sorted(
                patch_plan.staged_additions_by_document.items()
            )
        },
        "staged_removals_by_document": {
            document_id: [
                _plain_triple_to_json(triple)
                for triple in sorted(
                    triples,
                    key=lambda item: tuple(str(part) for part in item),
                )
            ]
            for document_id, triples in sorted(
                patch_plan.staged_removals_by_document.items()
            )
        },
    }


def merge_conflict_payload(conflict: Any) -> dict[str, Any]:
    """Convenience function to generate a json-summary of a conflict for debugging."""
    return {
        "conflict_id": conflict.conflict_id,
        "kind": conflict.kind.value,
        "blocking": conflict.blocking,
        "message": conflict.message,
        "unresolved_iri": conflict.unresolved_iri,
        "affected_triples": [
            _plain_triple_to_json(triple) for triple in conflict.affected_triples
        ],
        "resolution_options": list(conflict.resolution_options),
    }


def _term_to_json(term: Node) -> dict[str, Any]:
    if isinstance(term, Literal):
        return {
            "kind": "literal",
            "value": str(term),
            "language": term.language,
            "datatype_iri": str(term.datatype) if term.datatype else None,
        }
    if isinstance(term, URIRef):
        return {"kind": "iri", "value": str(term)}
    if isinstance(term, BNode):
        return {"kind": "blank_node", "value": str(term)}
    return {"kind": "unknown", "value": str(term)}


def merge_similarity_payload(score: SimilarityScore) -> dict[str, Any]:
    return {
        "total": score.total,
        "lexical": score.lexical,
        "synonym": score.synonym,
        "structural": score.structural,
        "explanation": score.explanation,
    }


def merge_field_comparison_payload(
    comparison: MergeFieldComparison,
) -> dict[str, list[str]]:
    """Return a summary of merge predicates with identical values (same_fields) and different values (different_fields) for debugging."""
    return {
        "same_fields": list(comparison.same_fields),
        "different_fields": list(comparison.different_fields),
    }


def merge_suggestion_payload(suggestion: MergeSuggestion) -> dict[str, Any]:
    return {
        "operation": suggestion.operation.value,
        "target_iri": (
            suggestion.target_entity.iri
            if suggestion.target_entity is not None
            else None
        ),
        "confidence": merge_similarity_payload(suggestion.confidence),
        "rationale": suggestion.rationale,
    }


def _to_local_name(iri: str) -> str:
    if "#" in iri:
        return iri.rsplit("#", maxsplit=1)[-1]
    if "/" in iri:
        return iri.rsplit("/", maxsplit=1)[-1]
    return iri
