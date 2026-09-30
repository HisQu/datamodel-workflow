"""Validate explicit review decisions against source and target entities."""

from __future__ import annotations
from typing import Any, Iterable
from rdflib import Graph, URIRef
from rdflib.namespace import RDF
from ontology_merging.matching import are_compatible_types
from ontology_merging.model import EntityRecord, OntologyEntitySet
from ontology_merging.ontology_io import extract_entities
from ontology_merging.operations import (
    AddEntityOperation,
    MergeEntityOperation,
    MergeFieldAction,
    MergeFieldDecision,
    RejectEntityOperation,
    UserDecision,
)
from ontology_merging.patch import PatchPlanner
from .models import MergeReviewError, TargetOntologyContext

NON_MERGE_FIELD_PREDICATES = {str(RDF.type)}


def parse_and_validate_decisions(
    *,
    decisions: Iterable[dict[str, Any]],
    snippet_graph: Graph,
    target_context: TargetOntologyContext,
) -> tuple[tuple[UserDecision, ...], list[dict[str, Any]]]:
    """
    Parse and validate user decisions for merge review, ensuring each
    decision is well-formed and corresponds to expected review entities.

    Returns a tuple of parsed UserDecision objects and a list of normalized decision dicts for debugging.
    """
    snippet_entities = extract_entities(snippet_graph)
    source_by_iri = snippet_entities.by_iri()
    expected_sources = _review_source_iris(snippet_graph)
    target_by_iri = target_context.entities.by_iri()

    decision_list = list(decisions)
    seen_sources: set[str] = set()
    parsed: list[UserDecision] = []
    normalized: list[dict[str, Any]] = []
    planner = PatchPlanner(
        target_graph=target_context.graph,
        snippet_graph=snippet_graph,
    )

    for raw_decision in decision_list:
        decision_json: dict[str, Any]
        source_iri = str(raw_decision.get("source_iri") or "").strip()
        # every labeled review entity has exactly one decision
        if source_iri in seen_sources:
            raise MergeReviewError(
                f"Duplicate primary decision for source IRI {source_iri!r}."
            )
        if source_iri not in expected_sources or source_iri not in source_by_iri:
            raise MergeReviewError(f"Unknown review source IRI: {source_iri}")
        seen_sources.add(source_iri)

        operation_name = str(raw_decision.get("operation") or "")
        note = str(raw_decision.get("note") or "")
        # on add we only need source_iri and operation
        if operation_name == "add":
            operation = AddEntityOperation(source_iri=source_iri)
            decision_json = {"operation": "add", "source_iri": source_iri}

        # same on reject
        elif operation_name == "reject":
            operation = RejectEntityOperation(source_iri=source_iri)
            decision_json = {"operation": "reject", "source_iri": source_iri}

        # merge also requires an existing target entity that is type-compatible with source
        elif operation_name == "merge":
            operation, decision_json = _parse_merge_decision(
                raw_decision, source_by_iri[source_iri], target_by_iri, planner,
            )
        else:
            raise MergeReviewError(
                f"Unsupported operation {operation_name!r}; expected add, merge, or reject."
            )

        parsed.append(UserDecision(operation=operation, note=note))
        if note:
            decision_json["note"] = note
        normalized.append(decision_json)

    missing_decisions = expected_sources - seen_sources
    if missing_decisions or len(seen_sources) != len(expected_sources):
        raise MergeReviewError(
            "A primary decision is required for every review entity. Missing: "
            + ", ".join(sorted(missing_decisions))
        )

    normalized.sort(key=lambda item: item["source_iri"])
    parsed.sort(key=lambda decision: decision.operation.source_iri)
    return tuple(parsed), normalized


def _parse_merge_decision(
    raw_decision: dict[str, Any],
    source: EntityRecord,
    targets: dict[str, EntityRecord],
    planner: PatchPlanner,
) -> tuple[MergeEntityOperation, dict[str, Any]]:
    """Validate the selected target and field actions for one merge operation."""
    source_iri = source.iri
    target_iri = str(raw_decision.get("target_iri") or "").strip()
    target = targets.get(target_iri)
    if target is None:
        raise MergeReviewError(f"Unknown merge target IRI: {target_iri}")
    if not are_compatible_types(source.entity_type, target.entity_type):
        raise MergeReviewError(
            f"Incompatible merge entity types: {source.entity_type.value} -> "
            f"{target.entity_type.value}."
        )
    # validate fields and create a decision for this operation
    raw_fields = raw_decision.get("fields", {})
    if not isinstance(raw_fields, dict):
        raise MergeReviewError("Merge decisions require a fields object.")
    comparison = planner.compare_merge_fields(
        source_iri=source_iri,
        target_iri=target_iri,
    )
    field_actions = _parse_merge_field_decisions(
        raw_fields,
        same_fields=comparison.same_fields,
        different_fields=comparison.different_fields,
    )
    try:
        operation = MergeEntityOperation(
            source_iri=source_iri,
            target_iri=target_iri,
            field_actions=field_actions,
        )
    except ValueError as exc:
        raise MergeReviewError(str(exc)) from exc
    decision_json = {
        "operation": "merge",
        "source_iri": source_iri,
        "target_iri": target_iri,
        "fields": {
            field.predicate_iri: field.action.value for field in field_actions
        },
    }
    return operation, decision_json


def _review_entities(
    graph: Graph,
    entities: OntologyEntitySet,
) -> tuple[EntityRecord, ...]:
    """Filter entities to those that occur as URI subjects in the graph and have labels, as these are relevant for review."""
    subject_iris = {
        str(subject)
        for subject in graph.subjects(unique=True)
        if isinstance(subject, URIRef)
    }
    return tuple(
        entity
        for entity in entities.entities
        if entity.iri in subject_iris and entity.labels
    )


def _review_source_iris(graph: Graph) -> set[str]:
    return {entity.iri for entity in _review_entities(graph, extract_entities(graph))}


def _parse_merge_field_decisions(
    fields: dict[str, Any],
    *,
    same_fields: Iterable[str],
    different_fields: Iterable[str],
) -> tuple[MergeFieldDecision, ...]:
    """Parse and validate merge field decisions from the raw input,
    ensuring predicates are valid and actions are recognized."""
    same_predicates = set(same_fields)
    available_predicates = same_predicates | set(different_fields)
    decisions_by_predicate: dict[str, MergeFieldDecision] = {}

    for predicate_iri, raw_action in fields.items():
        predicate = str(predicate_iri).strip()
        if not predicate:
            raise MergeReviewError(
                "Merge field predicate IRIs must be non-empty strings."
            )

        # restrict rdf:type so that users cannot change the type of an entity through a merge
        # the target has already been checked for compatible entity types beforehand
        if predicate in NON_MERGE_FIELD_PREDICATES:
            raise MergeReviewError(f"Predicate {predicate!r} is not mergeable.")
        if predicate not in available_predicates:
            raise MergeReviewError(
                f"Predicate {predicate!r} is not a merge field on the source entity."
            )
        try:
            action = MergeFieldAction(str(raw_action))
        except ValueError as exc:
            raise MergeReviewError(
                "Merge field actions must be add, replace, or reject."
            ) from exc
        if predicate in same_predicates and action != MergeFieldAction.REJECT:
            raise MergeReviewError(
                f"Identical merge field {predicate!r} must use the reject action."
            )
        decisions_by_predicate[predicate] = MergeFieldDecision(
            predicate_iri=predicate,
            action=action,
        )

    # any merge fields with identical values that were not explicitly included in the
    # decisions are rejected. Functinally this is identical to use accept/replace here
    # but this is more explicit
    for predicate in same_predicates:
        decisions_by_predicate[predicate] = MergeFieldDecision(
            predicate_iri=predicate,
            action=MergeFieldAction.REJECT,
        )

    return tuple(
        sorted(decisions_by_predicate.values(), key=lambda item: item.predicate_iri)
    )
