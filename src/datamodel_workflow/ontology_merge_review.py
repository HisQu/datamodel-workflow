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
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD
from rdflib.term import Node

from ontology_merging import transform_abox
from ontology_merging.apply import apply_patch, write_graph
from ontology_merging.decision_policy import DecisionPolicy
from ontology_merging.matching import (
    CandidateMatcher,
    CandidateMatcherConfig,
    are_compatible_types,
)
from ontology_merging.model import (
    EntityRecord,
    MergeSuggestion,
    OntologyDocument,
    OntologyEntitySet,
    OperationScope,
    SimilarityScore,
)
from ontology_merging.normalization import TextNormalizer
from ontology_merging.ontology_io import extract_document_entities, extract_entities
from ontology_merging.operations import (
    AddEntityOperation,
    MergeEntityOperation,
    MergeFieldAction,
    MergeFieldDecision,
    RejectEntityOperation,
    UserDecision,
)
from ontology_merging.patch import MergeFieldComparison, PatchPlanner
from ontology_merging.similarity import (
    CompositeSimilarity,
    JaroWinklerLexicalSimilarity,
)
from ontology_merging.workflow import evaluate_workflow

from .ontology_file_manifest import manifest_by_id
from .services.ontology_viewer import build_ontology_viewer_model_from_graph


NON_MERGE_FIELD_PREDICATES = {str(RDF.type)}
RGO_OPERATION_SCOPE = OperationScope(include_prefixes=("https://hisqu.de/rgo#",))


class MergeReviewError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class TargetOntologyContext:
    version: str
    document: OntologyDocument
    graph: Graph
    entities: OntologyEntitySet
    default_document_id: str


@dataclass(frozen=True, slots=True)
class MergeApplyResult:
    response: dict[str, Any]
    edited_snippet_turtle: str | None = None
    edited_abox_turtle: str | None = None


_target_cache: dict[str, TargetOntologyContext] = {}
_target_cache_lock = threading.Lock()


def clear_target_ontology_cache() -> None:
    with _target_cache_lock:
        _target_cache.clear()


def get_target_ontology_context(
    version: str,
    *,
    content_loader: Callable[[str], dict[str, str] | str],
    cache_key: str | None = None,
) -> TargetOntologyContext:
    """
    Load and parse target ontology for the given version, using caching to optimize repeated access.
    Returns a TargetOntologyContext containing the version, RDFLib graph, and extracted entities.
    """
    normalized_version = version.strip().lstrip("v")
    if not normalized_version:
        raise MergeReviewError("target_ontology_version is required.")
    target_cache_key = cache_key or normalized_version

    with _target_cache_lock:
        cached = _target_cache.get(target_cache_key)
    if cached is not None:
        return cached

    loaded_content = content_loader(normalized_version)
    ttl_contents = (
        {"target": loaded_content}
        if isinstance(loaded_content, str)
        else dict(loaded_content)
    )
    if not ttl_contents:
        raise MergeReviewError("Target ontology document set is empty.")
    document = _build_ontology_document(
        ttl_contents,
        label=f"target ontology v{normalized_version}",
    )
    context = TargetOntologyContext(
        version=normalized_version,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(
            document,
            operation_scope=RGO_OPERATION_SCOPE,
        ),
        default_document_id=document.document_ids()[0],
    )

    with _target_cache_lock:
        return _target_cache.setdefault(target_cache_key, context)


def build_merge_review(
    *,
    regest_id: str,
    version: str,
    target_ontology_version: str,
    generated_data: dict[str, Any],
    target_context: TargetOntologyContext,
    branch: str = "",
    top_k: int = 5,
) -> dict[str, Any]:
    """
    Build merge review data by comparing generated ontology snippet with target ontology context.
    For this, both TBoxes are parsed with RDFLib. The service then extracts all snippet entities for
    future conflict work but creates review rows only for package-extracted entities that occur as
    URI subjects and have labels.
    """
    normalized_target_version = target_ontology_version.strip().lstrip("v")
    if normalized_target_version != target_context.version:
        raise MergeReviewError(
            "Loaded target ontology version does not match target_ontology_version."
        )

    snippet_ttl = str(generated_data.get("tbox") or "")
    snippet_document = _build_ontology_document(
        {"snippet": snippet_ttl},
        label="generated TBox",
        base_graph=target_context.graph,
    )
    snippet_graph = snippet_document.combined_graph
    snippet_viewer_model = build_ontology_viewer_model_from_graph(
        graph=snippet_graph,
        ttl_content=snippet_ttl,
        branch=branch,
        version=f"review:{regest_id}:{version}",
    )
    broad_snippet_entities = extract_document_entities(
        snippet_document,
        operation_scope=RGO_OPERATION_SCOPE,
    )
    broad_snippet_entities = OntologyEntitySet(
        source_path=f"regest:{regest_id}:v{version}",
        entities=broad_snippet_entities.entities,
    )
    review_entities = _review_entities(
        snippet_graph,
        broad_snippet_entities,
    )
    review_entity_set = OntologyEntitySet(
        source_path=broad_snippet_entities.source_path,
        entities=review_entities,
    )

    # for each reviewable source-entity create a matcher that will return
    # the top-k most similar target entities with score and explanation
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
    planner = PatchPlanner(
        target_document=target_context.document,
        snippet_document=snippet_document,
        operation_scope=RGO_OPERATION_SCOPE,
    )

    rows = []
    for source in review_entities:
        match_result = match_by_source.get(source.iri)
        if match_result is None:
            raise MergeReviewError(
                f"Matcher returned no result for labeled source entity {source.iri!r}."
            )
        suggestion = policy.suggest(match_result)
        candidates = match_result.candidates

        rows.append(
            {
                "source": _entity_to_json(source, snippet_graph),
                "suggestion": _suggestion_to_json(suggestion),
                # for each candidate, include the entity data, the similarity score and an
                # explanation of which predicates have identical or different values compared
                # to the source entity
                "candidates": [
                    {
                        "entity": _entity_to_json(
                            candidate.target_entity, target_context.graph
                        ),
                        "confidence": _score_to_json(candidate.score),
                        **_merge_field_comparison_to_json(
                            planner.compare_merge_fields(
                                source_iri=source.iri,
                                target_iri=candidate.target_entity.iri,
                            )
                        ),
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
        "target_documents": _target_documents_to_json(target_context),
        "explanation": str(generated_data.get("explanation") or ""),
        "prompts": {
            "system": str(prompts.get("system") or ""),
            "user": str(prompts.get("user") or ""),
        },
        "promptTokenReport": generated_data.get("promptTokenReport")
        if isinstance(generated_data.get("promptTokenReport"), dict)
        else generated_data.get("prompt_token_report")
        if isinstance(generated_data.get("prompt_token_report"), dict)
        else {},
        "snippet_viewer_model": snippet_viewer_model,
        "tbox": snippet_ttl,
        "abox": str(generated_data.get("abox") or ""),
        "rows": rows,
        "review_entity_count": len(rows),
        "broad_snippet_entity_count": len(broad_snippet_entities.entities),
    }


def validate_and_write_debug_decisions(
    *,
    regest_id: str,
    version: str,
    decisions: Iterable[dict[str, Any]],
    generated_tbox: str,
    target_context: TargetOntologyContext,
    output_dir: str | Path = "debug_output",
) -> tuple[str, list[dict[str, Any]]]:
    snippet_document = _build_ontology_document(
        {"snippet": generated_tbox},
        label="generated TBox",
        base_graph=target_context.graph,
    )
    _, normalized = parse_and_validate_decisions(
        decisions=decisions,
        snippet_document=snippet_document,
        target_context=target_context,
    )
    output_path = _write_decision_json(
        regest_id=regest_id,
        version=version,
        normalized_decisions=normalized,
        output_dir=output_dir,
    )
    return os.path.relpath(output_path), normalized


def validate_generated_tbox(tbox: str) -> None:
    """Validate edited generated TBox content with the review parser."""
    _parse_turtle(tbox, label="generated TBox")


def validate_generated_abox(abox: str) -> None:
    """Validate edited generated ABox content with the review parser."""
    _parse_turtle(abox, label="generated ABox")


def evaluate_and_apply_merge(
    *,
    regest_id: str,
    version: str,
    decisions: Iterable[dict[str, Any]],
    generated_tbox: str,
    generated_abox: str,
    target_context: TargetOntologyContext,
    output_dir: str | Path = "debug_output",
) -> MergeApplyResult:
    """Evaluate user decisions for merge review, apply changes to target ontology if possible, and return results including any conflicts and a modified snippet graph."""
    snippet_document = _build_ontology_document(
        {"snippet": generated_tbox},
        label="generated TBox",
        base_graph=target_context.graph,
    )
    snippet_graph = snippet_document.combined_graph
    snippet_entities = extract_document_entities(
        snippet_document,
        operation_scope=RGO_OPERATION_SCOPE,
    )

    # validate decisions and convert to UserDecision objects, also
    # return a normalized version for debugging output
    user_decisions, normalized = parse_and_validate_decisions(
        decisions=decisions,
        snippet_document=snippet_document,
        target_context=target_context,
    )

    # return a WorkflowResult containing a patchplan (staged changes), a conflict report
    # resulting from that changes and a modified version of the snippet (source) graph
    # with potentionally modified entities (TODO: actually implement editable annotations in the UI)
    workflow_result = evaluate_workflow(
        target_document=target_context.document,
        snippet_document=snippet_document,
        decisions=user_decisions,
        operation_scope=RGO_OPERATION_SCOPE,
    )
    patch_summary = _patch_summary_to_json(workflow_result.patch_plan)
    conflicts = [
        _conflict_to_json(conflict)
        for conflict in workflow_result.conflict_report.conflicts
    ]

    if not workflow_result.can_apply:
        return MergeApplyResult(
            response={
                "success": True,
                "status": "conflicts",
                "can_apply": False,
                "patch": patch_summary,
                "conflicts": conflicts,
            }
        )

    # write the changes to the target graph and return the modified graph as an rdf graph
    application_result = apply_patch(
        target_document=target_context.document,
        patch_plan=workflow_result.patch_plan,
        conflicts=workflow_result.conflict_report.conflicts,
    )
    (
        edited_abox_turtle,
        abox_dropped_triples,
        abox_dropped_subjects,
        abox_transform_skipped,
    ) = _transform_generated_abox(
        generated_abox=generated_abox,
        patch_plan=workflow_result.patch_plan,
    )

    debug_dir = Path(output_dir)
    debug_dir.mkdir(parents=True, exist_ok=True)
    artifact_id = uuid.uuid4().hex
    # DEBUG
    decision_path = _write_decision_json(
        regest_id=regest_id,
        version=version,
        normalized_decisions=normalized,
        output_dir=debug_dir,
        artifact_id=artifact_id,
    )
    merged_path = debug_dir / (
        "ontology_merged_"
        f"{_safe_filename_part(target_context.version)}_"
        f"{_safe_filename_part(regest_id)}_"
        f"{_safe_filename_part(version)}_{artifact_id}.ttl"
    )
    # DEBUG, can be commented out if not needed
    merged_graph = _combined_graph_from_document_graphs(application_result.graphs)
    write_graph(graph=merged_graph, path=merged_path)
    merged_ontology_files = {
        document_id: _serialize_graph(graph)
        for document_id, graph in sorted(application_result.graphs.items())
    }
    default_merged_ttl = merged_ontology_files.get(
        target_context.default_document_id,
        _serialize_graph(merged_graph),
    )

    return MergeApplyResult(
        response={
            "success": True,
            "status": "applied",
            "can_apply": True,
            "patch": patch_summary,
            "conflicts": [],
            "decisions_path": os.path.relpath(decision_path),
            "merged_ontology_path": os.path.relpath(merged_path),
            "merged_ontology_ttl": default_merged_ttl,
            "merged_ontology_files": merged_ontology_files,
            "additions_applied": application_result.additions_applied,
            "removals_applied": application_result.removals_applied,
            "abox_dropped_triples": abox_dropped_triples,
            "abox_dropped_subjects": abox_dropped_subjects,
            "abox_transform_skipped": abox_transform_skipped,
        },
        # Update the snippet to reflect the new changes so that the db
        # stays in sync with the modified target graph
        edited_snippet_turtle=workflow_result.edited_snippet_turtle(),
        edited_abox_turtle=edited_abox_turtle,
    )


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
        snippet_document,
        operation_scope=RGO_OPERATION_SCOPE,
    )
    source_by_iri = snippet_entities.by_iri()
    expected_sources = {
        entity.iri for entity in _review_entities(snippet_graph, snippet_entities)
    }
    target_by_iri = target_context.entities.by_iri()

    decision_list = list(decisions)
    seen_sources: set[str] = set()
    parsed: list[UserDecision] = []
    normalized: list[dict[str, Any]] = []
    planner = PatchPlanner(
        target_document=target_context.document,
        snippet_document=snippet_document,
        operation_scope=RGO_OPERATION_SCOPE,
    )

    for raw_decision in decision_list:
        source_iri = _expand_identifier(
            raw_decision.get("source_iri"),
            snippet_graph,
            label="source_iri",
        )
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
            target_document = _resolve_target_document_id(
                raw_decision.get("target_document"),
                target_context,
            )
            operation = AddEntityOperation(
                source_iri=source_iri,
                target_document=target_document,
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
            target_iri = _expand_identifier(
                raw_decision.get("target_iri"),
                target_context.graph,
                label="target_iri",
            )
            target = target_by_iri.get(target_iri)
            if target is None:
                raise MergeReviewError(f"Unknown merge target IRI: {target_iri}")
            source = source_by_iri[source_iri]
            if not are_compatible_types(source.entity_type, target.entity_type):
                raise MergeReviewError(
                    f"Incompatible merge entity types: {source.entity_type.value} -> "
                    f"{target.entity_type.value}."
                )
            # validate fields and create a decision for this operation
            raw_fields = raw_decision.get("fields", {})
            if not isinstance(raw_fields, dict):
                raise MergeReviewError("Merge decisions require a fields object.")
            fields = {
                _expand_identifier(
                    predicate_iri,
                    snippet_graph,
                    label="field predicate",
                ): raw_action
                for predicate_iri, raw_action in raw_fields.items()
            }
            comparison = planner.compare_merge_fields(
                source_iri=source_iri,
                target_iri=target_iri,
            )
            field_actions = _parse_merge_field_decisions(
                fields,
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


def _write_decision_json(
    *,
    regest_id: str,
    version: str,
    normalized_decisions: list[dict[str, Any]],
    output_dir: str | Path,
    artifact_id: str | None = None,
) -> Path:
    """Convenience function to write decisions to a JSON file for debugging"""
    debug_dir = Path(output_dir)
    debug_dir.mkdir(parents=True, exist_ok=True)
    safe_regest = _safe_filename_part(regest_id)
    safe_version = _safe_filename_part(version)
    filename = (
        f"ontology_merge_decisions_{safe_regest}_{safe_version}_"
        f"{artifact_id or uuid.uuid4().hex}.json"
    )
    output_path = debug_dir / filename
    output_path.write_text(
        json.dumps(normalized_decisions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def _namespace_prefixes_from_graph(base_graph: Graph | None) -> dict[str, str]:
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


def _expand_identifier(raw_value: Any, graph: Graph, *, label: str) -> str:
    value = str(raw_value or "").strip()
    if not value:
        raise MergeReviewError(f"{label} must be a non-empty string.")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value) or value.startswith("urn:"):
        return value
    if ":" not in value:
        return value
    prefix, local_name = value.split(":", maxsplit=1)
    namespace = _namespace_prefixes_from_graph(graph).get(prefix)
    if namespace is None:
        raise MergeReviewError(f"Unknown prefix {prefix!r} in {label}: {value}")
    return namespace + local_name


def _resolve_target_document_id(
    raw_value: Any,
    target_context: TargetOntologyContext,
) -> str:
    value = str(raw_value or target_context.default_document_id).strip()
    if not value:
        value = target_context.default_document_id
    normalized_value = value.replace("\\", "/").strip("/")
    document_ids = tuple(target_context.document.document_ids())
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

    raise MergeReviewError(f"Unknown add target document: {value}")


def _target_documents_to_json(
    target_context: TargetOntologyContext,
) -> list[dict[str, str]]:
    manifest = manifest_by_id()
    documents = []
    for document_id in target_context.document.document_ids():
        entry = manifest.get(document_id)
        documents.append(
            {
                "id": document_id,
                "label": entry.label if entry is not None else document_id,
                "filename": entry.filename if entry is not None else document_id,
            }
        )
    return documents


def _declared_prefixes(content: str) -> set[str]:
    declared: set[str] = set()
    for line in (content or "").splitlines():
        stripped = line.strip()
        match = re.match(r"^@?prefix\s+([^:\s]*)\s*:", stripped, flags=re.IGNORECASE)
        if match:
            declared.add(match.group(1) or "")
    return declared


def _repair_missing_prefixes(content: str, *, base_graph: Graph | None = None) -> str:
    declared = _declared_prefixes(content)
    prefixes = _namespace_prefixes_from_graph(base_graph)
    missing: dict[str, str] = {}
    for prefix, iri in prefixes.items():
        if prefix in declared:
            continue
        token = f"{prefix}:" if prefix else ":"
        if token in content:
            missing[prefix] = iri
    if not missing:
        return content
    prefix_lines = [
        f"@prefix {prefix + ':' if prefix else ':'} <{iri}> ."
        for prefix, iri in sorted(
            missing.items(), key=lambda item: (item[0] != "", item[0])
        )
    ]
    return "\n".join(prefix_lines) + "\n\n" + content.strip()


def _parse_turtle(
    content: str, *, label: str, base_graph: Graph | None = None
) -> Graph:
    """Parse Turtle content into an RDFLib Graph, with error handling for empty content and invalid syntax."""
    if not content.strip():
        raise MergeReviewError(f"{label} is empty.")
    try:
        return Graph().parse(data=content, format="turtle")
    except Exception as exc:
        repaired = _repair_missing_prefixes(content, base_graph=base_graph)
        if repaired != content:
            try:
                return Graph().parse(data=repaired, format="turtle")
            except Exception:
                pass
        raise MergeReviewError(f"Invalid Turtle in {label}: {exc}") from exc


def _build_ontology_document(
    documents: dict[str, str],
    *,
    label: str,
    base_graph: Graph | None = None,
) -> OntologyDocument:
    repaired_documents: dict[str, str] = {}
    for document_id, content in documents.items():
        document_label = f"{label} ({document_id})"
        if not content.strip():
            raise MergeReviewError(f"{document_label} is empty.")
        try:
            Graph().parse(data=content, format="turtle")
            repaired_documents[document_id] = content
        except Exception as exc:
            repaired = _repair_missing_prefixes(content, base_graph=base_graph)
            if repaired != content:
                try:
                    Graph().parse(data=repaired, format="turtle")
                    repaired_documents[document_id] = repaired
                    continue
                except Exception:
                    pass
            raise MergeReviewError(f"Invalid Turtle in {document_label}: {exc}") from exc

    try:
        return OntologyDocument.from_turtle_contents(repaired_documents)
    except Exception as exc:
        raise MergeReviewError(f"Invalid ontology document for {label}: {exc}") from exc


def _combined_graph_from_document_graphs(graphs: dict[str, Graph]) -> Graph:
    combined = Graph()
    for graph in graphs.values():
        for prefix, namespace in graph.namespaces():
            combined.bind(prefix, namespace)
        for triple in graph:
            combined.add(triple)
    return combined


def _transform_generated_abox(
    *,
    generated_abox: str,
    patch_plan: Any,
) -> tuple[str, int, list[str], bool]:
    if not generated_abox.strip():
        return "", 0, [], True

    abox_graph = _parse_turtle(generated_abox, label="generated ABox")
    abox_result = transform_abox(
        abox_graph=abox_graph,
        patch_plan=patch_plan,
    )
    return (
        _serialize_graph(abox_result.graph),
        len(abox_result.dropped_triples),
        sorted(abox_result.dropped_subjects),
        False,
    )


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
    return _serialize_graph(entity_graph)


def _serialize_graph(graph: Graph) -> str:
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


def _patch_summary_to_json(patch_plan: Any) -> dict[str, Any]:
    """
    Convenience function to generate a json-summary including changes,
    decisions and mappings for debugging
    """
    staged_additions = (
        patch_plan.all_staged_additions()
        if hasattr(patch_plan, "all_staged_additions")
        else patch_plan.staged_additions
    )
    staged_removals = (
        patch_plan.all_staged_removals()
        if hasattr(patch_plan, "all_staged_removals")
        else patch_plan.staged_removals
    )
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
                getattr(patch_plan, "staged_additions_by_document", {}).items()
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
                getattr(patch_plan, "staged_removals_by_document", {}).items()
            )
        },
    }


def _conflict_to_json(conflict: Any) -> dict[str, Any]:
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


def _score_to_json(score: SimilarityScore) -> dict[str, Any]:
    return {
        "total": score.total,
        "lexical": score.lexical,
        "synonym": score.synonym,
        "structural": score.structural,
        "explanation": score.explanation,
    }


def _merge_field_comparison_to_json(
    comparison: MergeFieldComparison,
) -> dict[str, list[str]]:
    """Return a summary of merge predicates with identical values (same_fields) and different values (different_fields) for debugging."""
    return {
        "same_fields": list(comparison.same_fields),
        "different_fields": list(comparison.different_fields),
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


def _to_local_name(iri: str) -> str:
    if "#" in iri:
        return iri.rsplit("#", maxsplit=1)[-1]
    if "/" in iri:
        return iri.rsplit("/", maxsplit=1)[-1]
    return iri


def _safe_filename_part(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return normalized.strip("._") or "unknown"
