"""Validate explicit review decisions against source and target entities."""

from __future__ import annotations
from typing import Any
from collections.abc import Iterable
import re
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, RDFS, SKOS, OWL, XSD
from ontology_merging.matching import are_compatible_types
from ontology_merging.model import EntityRecord, OntologyEntitySet, OntologyDocument
from ontology_merging.ontology_io import extract_document_entities, extract_entities
from ontology_merging.operations import (
    AddEntityOperation,
    MergeEntityOperation,
    MergeFieldAction,
    MergeFieldDecision,
    RejectEntityOperation,
    UserDecision,
)
from ontology_merging.patch import PatchPlanner
from datamodel_workflow.datamodel.merge.models import (
    MergeReviewError,
    TargetOntologyContext,
)
from datamodel_workflow.datamodel.sources.file_manifest import manifest_by_id

NON_MERGE_FIELD_PREDICATES = {str(RDF.type)}


def parse_and_validate_decisions(
    *,
    decisions: Iterable[dict[str, Any]],
    snippet_document: OntologyDocument,
    target_context: TargetOntologyContext,
) -> tuple[tuple[UserDecision, ...], list[dict[str, Any]]]:
    """
    Parse and validate user decisions for merge review, ensuring each
    decision is well-formed and corresponds to expected review entities.

    Returns a tuple of parsed UserDecision objects and a list of normalized decision dicts for debugging.
    """
    snippet_graph = snippet_document.combined_graph
    snippet_entities = extract_document_entities(
        snippet_document, operation_scope=target_context.operation_scope
    )
    source_by_iri = snippet_entities.by_iri()
    expected_sources = {
        entity.iri
        for entity in reviewable_ontology_entities(snippet_graph, snippet_entities)
    }
    target_by_iri = target_context.writable_entities().by_iri()

    decision_list = list(decisions)
    seen_sources: set[str] = set()
    parsed: list[UserDecision] = []
    normalized: list[dict[str, Any]] = []
    planner = PatchPlanner(
        target_document=target_context.document,
        snippet_document=snippet_document,
        operation_scope=target_context.operation_scope,
    )

    for raw_decision in decision_list:
        decision_json: dict[str, Any]
        source_iri = _expand_identifier(
            raw_decision.get("source_iri"), snippet_graph, label="source_iri"
        )
        # every labeled review entity has exactly one decision
        if source_iri in seen_sources:
            raise MergeReviewError(
                f"Duplicate primary decision for source IRI {source_iri!r}.",
                code="ontology.merge.source.duplicate_decision",
            )
        if source_iri not in expected_sources or source_iri not in source_by_iri:
            raise MergeReviewError(
                f"Unknown review source IRI: {source_iri}",
                code="ontology.merge.source.unknown",
            )
        seen_sources.add(source_iri)

        operation_name = str(raw_decision.get("operation") or "")
        note = str(raw_decision.get("note") or "")
        # on add we only need source_iri and operation
        if operation_name == "add":
            existing_owners = target_context.document.entity_definitions.get(
                source_iri, frozenset()
            )
            if not existing_owners <= set(target_context.writable_document_ids()):
                raise MergeReviewError(
                    "ADD cannot redefine an entity from a read-only ontology document.",
                    code="ontology.merge.add.readonly_definition",
                )
            target_document = _resolve_target_document_id(
                raw_decision.get("target_document"), target_context
            )
            operation = AddEntityOperation(
                source_iri=source_iri, target_document=target_document
            )
            decision_json = {
                "operation": "add",
                "source_iri": source_iri,
                "target_document": target_document,
            }

        # same on reject
        elif operation_name == "reject":
            operation = RejectEntityOperation(source_iri=source_iri)
            decision_json = {"operation": "reject", "source_iri": source_iri}

        # merge also requires an existing target entity that is type-compatible with source
        elif operation_name == "merge":
            operation, decision_json = _parse_merge_decision(
                raw_decision,
                source_by_iri[source_iri],
                target_by_iri,
                planner,
                target_context,
                snippet_graph,
                target_context.graph,
            )
        else:
            raise MergeReviewError(
                f"Unsupported operation {operation_name!r}; expected add, merge, or reject.",
                code="ontology.merge.operation.unsupported",
            )

        parsed.append(UserDecision(operation=operation, note=note))
        if note:
            decision_json["note"] = note
        normalized.append(decision_json)

    missing_decisions = expected_sources - seen_sources
    if missing_decisions or len(seen_sources) != len(expected_sources):
        raise MergeReviewError(
            "A primary decision is required for every review entity. Missing: "
            + ", ".join(sorted(missing_decisions)),
            code="ontology.merge.source.decision_required",
        )

    normalized.sort(key=lambda item: item["source_iri"])
    parsed.sort(key=lambda decision: decision.operation.source_iri)
    return tuple(parsed), normalized


def _parse_merge_decision(
    raw_decision: dict[str, Any],
    source: EntityRecord,
    targets: dict[str, EntityRecord],
    planner: PatchPlanner,
    target_context: TargetOntologyContext,
    snippet_graph: Graph,
    target_graph: Graph,
) -> tuple[MergeEntityOperation, dict[str, Any]]:
    """Validate the selected target and field actions for one merge operation."""
    source_iri = source.iri
    target_iri = _expand_identifier(
        raw_decision.get("target_iri"), target_graph, label="target_iri"
    )
    target = targets.get(target_iri)
    if target is None:
        raise MergeReviewError(
            f"Unknown merge target IRI: {target_iri}",
            code="ontology.merge.target.unknown",
        )
    owners = target_context.document.entity_definitions.get(target_iri, frozenset())
    if not owners or not owners <= set(target_context.writable_document_ids()):
        raise MergeReviewError(
            "Merge target is defined in a read-only ontology document.",
            code="ontology.merge.target.readonly",
        )
    if not are_compatible_types(source.entity_type, target.entity_type):
        raise MergeReviewError(
            f"Incompatible merge entity types: {source.entity_type.value} -> "
            f"{target.entity_type.value}.",
            code="ontology.merge.target.incompatible_type",
        )
    # validate fields and create a decision for this operation
    raw_fields = raw_decision.get("fields", {})
    if not isinstance(raw_fields, dict):
        raise MergeReviewError(
            "Merge decisions require a fields object.",
            code="ontology.merge.fields.object_required",
        )
    comparison = planner.compare_merge_fields(
        source_iri=source_iri,
        target_iri=target_iri,
    )
    field_actions = _parse_merge_field_decisions(
        {
            _expand_identifier(key, snippet_graph, label="field predicate"): action
            for key, action in raw_fields.items()
        },
        same_fields=comparison.same_fields,
        different_fields=comparison.different_fields,
    )
    operation = MergeEntityOperation(
        source_iri=source_iri,
        target_iri=target_iri,
        field_actions=field_actions,
    )
    decision_json = {
        "operation": "merge",
        "source_iri": source_iri,
        "target_iri": target_iri,
        "fields": {field.predicate_iri: field.action.value for field in field_actions},
    }
    return operation, decision_json


def reviewable_ontology_entities(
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
    return {
        entity.iri
        for entity in reviewable_ontology_entities(graph, extract_entities(graph))
    }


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
                "Merge field predicate IRIs must be non-empty strings.",
                code="ontology.merge.field.predicate_required",
            )

        # restrict rdf:type so that users cannot change the type of an entity through a merge
        # the target has already been checked for compatible entity types beforehand
        if predicate in NON_MERGE_FIELD_PREDICATES:
            raise MergeReviewError(
                f"Predicate {predicate!r} is not mergeable.",
                code="ontology.merge.field.predicate_forbidden",
            )
        if predicate not in available_predicates:
            raise MergeReviewError(
                f"Predicate {predicate!r} is not a merge field on the source entity.",
                code="ontology.merge.field.predicate_unknown",
            )
        try:
            action = MergeFieldAction(str(raw_action))
        except ValueError as exc:
            raise MergeReviewError(
                "Merge field actions must be add, replace, or reject.",
                code="ontology.merge.field.action_invalid",
            ) from exc
        if predicate in same_predicates and action != MergeFieldAction.REJECT:
            raise MergeReviewError(
                f"Identical merge field {predicate!r} must use the reject action.",
                code="ontology.merge.field.identical_action_invalid",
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


def _expand_identifier(raw_value: Any, graph: Graph, *, label: str) -> str:
    value = str(raw_value or "").strip()
    if not value:
        raise MergeReviewError(
            f"{label} must be a non-empty string.",
            code="ontology.merge.identifier.required",
        )
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value) or value.startswith("urn:"):
        return value
    if ":" not in value:
        return value
    prefix, local_name = value.split(":", maxsplit=1)
    namespace = ontology_namespace_prefixes(graph).get(prefix)
    if namespace is None:
        raise MergeReviewError(
            f"Unknown prefix {prefix!r} in {label}: {value}",
            code="ontology.merge.identifier.unknown_prefix",
        )
    return namespace + local_name


def _resolve_target_document_id(
    raw_value: Any,
    target_context: TargetOntologyContext,
) -> str:
    value = str(raw_value or target_context.default_document_id).strip()
    if not value:
        value = target_context.default_document_id
    normalized_value = value.replace("\\", "/").strip("/")
    document_ids = target_context.writable_document_ids()
    aliases: dict[str, str] = {}
    manifest = manifest_by_id()

    def add_alias(alias: str, document_id: str) -> None:
        normalized_alias = alias.replace("\\", "/").strip("/")
        if normalized_alias:
            aliases[normalized_alias] = document_id

    for document_id in document_ids:
        add_alias(document_id, document_id)
        default_filename = (
            document_id if document_id.endswith(".ttl") else f"{document_id}.ttl"
        )
        for alias in (
            default_filename,
            f"data/{default_filename}",
            f"files/raw/{default_filename}",
            f"files/processed/{default_filename}",
        ):
            add_alias(alias, document_id)

        entry = manifest.get(document_id)
        if entry is not None:
            for alias in (
                entry.filename,
                entry.raw_path,
                entry.processed_path,
                f"data/{entry.filename}",
            ):
                add_alias(alias, document_id)

    if normalized_value in aliases:
        return aliases[normalized_value]

    suffix_matches = {
        document_id
        for alias, document_id in aliases.items()
        if normalized_value.endswith(f"/{alias}")
    }
    if len(suffix_matches) == 1:
        return suffix_matches.pop()

    raise MergeReviewError(
        f"Unknown add target document: {value}",
        code="ontology.merge.add.target_document_unknown",
    )


def ontology_namespace_prefixes(base_graph: Graph | None) -> dict[str, str]:
    prefixes: dict[str, str] = {
        "": "https://hisqu.de/rgo#",
        "rgo": "https://hisqu.de/rgo#",
        "fco": "https://hisqu.de/fco#",
        "obo": "http://purl.obolibrary.org/obo/",
        "owl": str(OWL),
        "rdf": str(RDF),
        "rdfs": str(RDFS),
        "skos": str(SKOS),
        "xsd": str(XSD),
    }
    if base_graph is None:
        return prefixes
    for prefix, namespace in base_graph.namespace_manager.namespaces():
        prefixes[str(prefix or "")] = str(namespace)
    return prefixes
