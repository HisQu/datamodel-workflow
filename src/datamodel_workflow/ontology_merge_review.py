from __future__ import annotations

import json
import os
import re
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS
from rdflib.term import Node

from ontology_merging.decision_policy import DecisionPolicy
from ontology_merging.matching import (
    CandidateMatcher,
    CandidateMatcherConfig,
    are_compatible_types,
)
from ontology_merging.model import (
    EntityRecord,
    MergeSuggestion,
    OntologyEntitySet,
    OperationKind,
    SimilarityScore,
)
from ontology_merging.normalization import TextNormalizer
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
from ontology_merging.similarity import (
    CompositeSimilarity,
    JaroWinklerLexicalSimilarity,
)


NON_MERGE_FIELD_PREDICATES = {str(RDF.type)}
DECLARED_TBOX_TYPES = {
    OWL.Class,
    RDFS.Class,
    OWL.ObjectProperty,
    OWL.DatatypeProperty,
    OWL.AnnotationProperty,
    RDF.Property,
}
DECLARATION_PREDICATES = {
    RDFS.subClassOf,
    RDFS.subPropertyOf,
    RDFS.domain,
    RDFS.range,
}


class MergeReviewError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class TargetOntologyContext:
    version: str
    graph: Graph
    entities: OntologyEntitySet


_target_cache: dict[str, TargetOntologyContext] = {}
_target_cache_lock = threading.Lock()


def clear_target_ontology_cache() -> None:
    with _target_cache_lock:
        _target_cache.clear()


def get_target_ontology_context(
    version: str,
    *,
    content_loader: Callable[[str], str],
) -> TargetOntologyContext:
    normalized_version = version.strip().lstrip("v")
    if not normalized_version:
        raise MergeReviewError("target_ontology_version is required.")

    with _target_cache_lock:
        cached = _target_cache.get(normalized_version)
    if cached is not None:
        return cached

    ttl_content = content_loader(normalized_version)
    graph = _parse_turtle(ttl_content, label=f"target ontology v{normalized_version}")
    context = TargetOntologyContext(
        version=normalized_version,
        graph=graph,
        entities=extract_entities(graph, source_path=f"ontology:v{normalized_version}"),
    )

    with _target_cache_lock:
        return _target_cache.setdefault(normalized_version, context)


def build_merge_review(
    *,
    regest_id: str,
    version: str,
    target_ontology_version: str,
    generated_data: dict[str, Any],
    target_context: TargetOntologyContext,
    top_k: int = 5,
) -> dict[str, Any]:
    normalized_target_version = target_ontology_version.strip().lstrip("v")
    if normalized_target_version != target_context.version:
        raise MergeReviewError(
            "Loaded target ontology version does not match target_ontology_version."
        )

    snippet_ttl = str(generated_data.get("tbox") or "")
    snippet_graph = _parse_turtle(snippet_ttl, label="generated TBox")
    broad_snippet_entities = extract_entities(
        snippet_graph,
        source_path=f"regest:{regest_id}:v{version}",
    )
    declared_iris = _declared_tbox_subject_iris(snippet_graph)
    snippet_by_iri = broad_snippet_entities.by_iri()
    review_entities = tuple(
        snippet_by_iri[iri]
        for iri in sorted(declared_iris)
        if iri in snippet_by_iri
        and snippet_by_iri[iri].labels
    )
    review_entity_set = OntologyEntitySet(
        source_path=broad_snippet_entities.source_path,
        entities=review_entities,
    )

    matcher = CandidateMatcher(
        similarity_metric=CompositeSimilarity(
            lexical_metric=JaroWinklerLexicalSimilarity(normalizer=TextNormalizer()),
        ),
        config=CandidateMatcherConfig(
            top_k=top_k,
            min_score=0.0,
            require_compatible_types=True,
        ),
    )
    match_results = matcher.match_entity_sets(
        source_entities=review_entity_set,
        target_entities=target_context.entities,
    )
    match_by_source = {result.source_entity.iri: result for result in match_results}
    policy = DecisionPolicy()
    target_by_iri = target_context.entities.by_iri()

    rows = []
    for source in review_entities:
        match_result = match_by_source.get(source.iri)
        exact_target = target_by_iri.get(source.iri)
        if exact_target is not None:
            suggestion = _exact_iri_suggestion(source=source, target=exact_target)
            candidates = match_result.candidates if match_result is not None else ()
        elif match_result is None:
            suggestion = _fallback_unlabeled_suggestion(
                source=source,
                target_by_iri=target_by_iri,
            )
            candidates = ()
        else:
            suggestion = policy.suggest(match_result)
            candidates = match_result.candidates

        rows.append(
            {
                "source": _entity_to_json(source, snippet_graph),
                "suggestion": _suggestion_to_json(suggestion),
                "candidates": [
                    {
                        "entity": _entity_to_json(candidate.target_entity, target_context.graph),
                        "confidence": _score_to_json(candidate.score),
                    }
                    for candidate in candidates
                ],
            }
        )

    prompts = generated_data.get("prompts")
    if not isinstance(prompts, dict):
        prompts = {}

    return {
        "regest_id": regest_id,
        "version": version,
        "target_ontology_version": target_context.version,
        "explanation": str(generated_data.get("explanation") or ""),
        "prompts": {
            "system": str(prompts.get("system") or ""),
            "user": str(prompts.get("user") or ""),
        },
        "tbox": snippet_ttl,
        "abox": str(generated_data.get("abox") or ""),
        "rows": rows,
        "review_entity_count": len(rows),
        "broad_snippet_entity_count": len(broad_snippet_entities.entities),
    }


def search_merge_targets(
    *,
    source_iri: str,
    query: str,
    limit: int,
    generated_tbox: str,
    target_context: TargetOntologyContext,
) -> list[dict[str, Any]]:
    snippet_graph = _parse_turtle(generated_tbox, label="generated TBox")
    source = extract_entities(snippet_graph).by_iri().get(source_iri)
    if source is None or source_iri not in _review_source_iris(snippet_graph):
        raise MergeReviewError(f"Unknown review source IRI: {source_iri}")

    normalized_query = query.strip().casefold()
    matching_targets = [
        entity
        for entity in target_context.entities.entities
        if are_compatible_types(source.entity_type, entity.entity_type)
        and _entity_matches_query(entity, normalized_query)
    ]
    matching_targets.sort(
        key=lambda entity: (
            0 if normalized_query and entity.display_name().casefold().startswith(normalized_query) else 1,
            entity.display_name().casefold(),
            entity.iri,
        )
    )

    return [
        _entity_to_json(entity, target_context.graph)
        for entity in matching_targets[: max(1, min(limit, 100))]
    ]


def validate_and_write_debug_decisions(
    *,
    regest_id: str,
    version: str,
    decisions: Iterable[dict[str, Any]],
    generated_tbox: str,
    target_context: TargetOntologyContext,
    output_dir: str | Path = "debug_output",
) -> tuple[str, list[dict[str, Any]]]:
    snippet_graph = _parse_turtle(generated_tbox, label="generated TBox")
    snippet_entities = extract_entities(snippet_graph)
    source_by_iri = snippet_entities.by_iri()
    expected_sources = _review_source_iris(snippet_graph)
    target_by_iri = target_context.entities.by_iri()

    decision_list = list(decisions)
    seen_sources: set[str] = set()
    normalized: list[dict[str, Any]] = []

    for raw_decision in decision_list:
        source_iri = str(raw_decision.get("source_iri") or "").strip()
        if source_iri in seen_sources:
            raise MergeReviewError(f"Duplicate primary decision for source IRI {source_iri!r}.")
        if source_iri not in expected_sources or source_iri not in source_by_iri:
            raise MergeReviewError(f"Unknown review source IRI: {source_iri}")
        seen_sources.add(source_iri)

        operation_name = str(raw_decision.get("operation") or "")
        note = str(raw_decision.get("note") or "")
        if operation_name == "add":
            operation = AddEntityOperation(source_iri=source_iri)
            decision_json = {"operation": "add", "source_iri": source_iri}
        elif operation_name == "reject":
            operation = RejectEntityOperation(source_iri=source_iri)
            decision_json = {"operation": "reject", "source_iri": source_iri}
        elif operation_name == "merge":
            target_iri = str(raw_decision.get("target_iri") or "").strip()
            target = target_by_iri.get(target_iri)
            if target is None:
                raise MergeReviewError(f"Unknown merge target IRI: {target_iri}")
            source = source_by_iri[source_iri]
            if not are_compatible_types(source.entity_type, target.entity_type):
                raise MergeReviewError(
                    f"Incompatible merge entity types: {source.entity_type.value} -> "
                    f"{target.entity_type.value}."
                )

            raw_fields = raw_decision.get("fields", {})
            if not isinstance(raw_fields, dict):
                raise MergeReviewError("Merge decisions require a fields object.")
            field_actions = _parse_merge_field_decisions(raw_fields)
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
                    field.predicate_iri: field.action.value
                    for field in field_actions
                },
            }
        else:
            raise MergeReviewError(
                f"Unsupported operation {operation_name!r}; expected add, merge, or reject."
            )

        UserDecision(operation=operation, note=note)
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
    debug_dir = Path(output_dir)
    debug_dir.mkdir(parents=True, exist_ok=True)
    safe_regest = _safe_filename_part(regest_id)
    safe_version = _safe_filename_part(version)
    filename = (
        f"ontology_merge_decisions_{safe_regest}_{safe_version}_{uuid.uuid4().hex}.json"
    )
    output_path = debug_dir / filename
    output_path.write_text(
        json.dumps(normalized, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return os.path.relpath(output_path), normalized


def _parse_turtle(content: str, *, label: str) -> Graph:
    if not content.strip():
        raise MergeReviewError(f"{label} is empty.")
    try:
        return Graph().parse(data=content, format="turtle")
    except Exception as exc:
        raise MergeReviewError(f"Invalid Turtle in {label}: {exc}") from exc


def _declared_tbox_subject_iris(graph: Graph) -> set[str]:
    declared: set[str] = set()
    for subject, _, rdf_type in graph.triples((None, RDF.type, None)):
        if isinstance(subject, URIRef) and rdf_type in DECLARED_TBOX_TYPES:
            declared.add(str(subject))
    for predicate in DECLARATION_PREDICATES:
        for subject in graph.subjects(predicate, None):
            if isinstance(subject, URIRef):
                declared.add(str(subject))
    return declared


def _review_source_iris(graph: Graph) -> set[str]:
    entities_by_iri = extract_entities(graph).by_iri()
    return {
        iri
        for iri in _declared_tbox_subject_iris(graph)
        if iri in entities_by_iri and entities_by_iri[iri].labels
    }


def _parse_merge_field_decisions(fields: dict[str, Any]) -> tuple[MergeFieldDecision, ...]:
    decisions: list[MergeFieldDecision] = []
    for predicate_iri, raw_action in fields.items():
        predicate = str(predicate_iri).strip()
        if not predicate:
            raise MergeReviewError("Merge field predicate IRIs must be non-empty strings.")
        if predicate in NON_MERGE_FIELD_PREDICATES:
            raise MergeReviewError(f"Predicate {predicate!r} is not mergeable.")
        try:
            action = MergeFieldAction(str(raw_action))
        except ValueError as exc:
            raise MergeReviewError(
                "Merge field actions must be add, replace, or reject."
            ) from exc
        decisions.append(MergeFieldDecision(predicate_iri=predicate, action=action))
    return tuple(sorted(decisions, key=lambda item: item.predicate_iri))


def _fallback_unlabeled_suggestion(
    *,
    source: EntityRecord,
    target_by_iri: dict[str, EntityRecord],
) -> MergeSuggestion:
    target = target_by_iri.get(source.iri)
    if target is not None:
        return MergeSuggestion(
            source_entity=source,
            target_entity=target,
            operation=OperationKind.REJECT,
            confidence=SimilarityScore(
                total=1.0,
                lexical=0.0,
                synonym=0.0,
                structural=None,
                explanation="exact IRI match for unlabeled entity",
            ),
            rationale="Source IRI already exists in target ontology.",
        )
    return MergeSuggestion(
        source_entity=source,
        target_entity=None,
        operation=OperationKind.ADD,
        confidence=SimilarityScore(
            total=0.0,
            lexical=0.0,
            synonym=0.0,
            structural=None,
            explanation="unlabeled entity cannot be matched lexically",
        ),
        rationale="No label is available for matching; propose add.",
    )


def _exact_iri_suggestion(
    *,
    source: EntityRecord,
    target: EntityRecord,
) -> MergeSuggestion:
    return MergeSuggestion(
        source_entity=source,
        target_entity=target,
        operation=OperationKind.REJECT,
        confidence=SimilarityScore(
            total=1.0,
            lexical=1.0 if source.labels else 0.0,
            synonym=0.0,
            structural=None,
            explanation="exact source IRI already exists in target ontology",
        ),
        rationale="Source IRI already exists in target ontology.",
    )


def _entity_to_json(entity: EntityRecord, graph: Graph) -> dict[str, Any]:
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
    return str(entity_graph.serialize(format="turtle")).strip()


def _triple_to_json(triple: tuple[Node, Node, Node]) -> dict[str, Any]:
    subject, predicate, obj = triple
    return {
        "subject": _term_to_json(subject),
        "predicate": _term_to_json(predicate),
        "object": _term_to_json(obj),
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


def _score_to_json(score: SimilarityScore) -> dict[str, Any]:
    return {
        "total": score.total,
        "lexical": score.lexical,
        "synonym": score.synonym,
        "structural": score.structural,
        "explanation": score.explanation,
    }


def _suggestion_to_json(suggestion: MergeSuggestion) -> dict[str, Any]:
    return {
        "operation": suggestion.operation.value,
        "target_iri": (
            suggestion.target_entity.iri
            if suggestion.target_entity is not None
            else None
        ),
        "confidence": _score_to_json(suggestion.confidence),
        "rationale": suggestion.rationale,
    }


def _entity_matches_query(entity: EntityRecord, normalized_query: str) -> bool:
    if not normalized_query:
        return True
    values = (
        entity.iri,
        entity.display_name(),
        *entity.labels,
        *entity.alt_labels,
    )
    return any(normalized_query in value.casefold() for value in values)


def _to_local_name(iri: str) -> str:
    if "#" in iri:
        return iri.rsplit("#", maxsplit=1)[-1]
    if "/" in iri:
        return iri.rsplit("/", maxsplit=1)[-1]
    return iri


def _safe_filename_part(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return normalized.strip("._") or "unknown"
