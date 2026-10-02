from __future__ import annotations

import json
import ntpath
import re
import uuid
from os import getcwd
from os.path import relpath
from pathlib import Path, PurePath
from typing import Any
from collections.abc import Callable, Iterable

from rdflib import Graph
from rdflib.exceptions import ParserError

from ontology_merging import transform_abox
from ontology_merging.apply import apply_patch, write_graph
from ontology_merging.decision_policy import DecisionPolicy
from ontology_merging.matching import (
    CandidateMatcher,
    CandidateMatcherConfig,
)
from ontology_merging.model import (
    OntologyEntitySet,
    OntologyDocument,
    OntologyDocumentPart,
    OperationScope,
)
from ontology_merging.normalization import TextNormalizer
from ontology_merging.ontology_io import extract_document_entities
from ontology_merging.patch import PatchPlanner
from ontology_merging.similarity import (
    CompositeSimilarity,
    JaroWinklerLexicalSimilarity,
)
from ontology_merging.workflow import evaluate_workflow


from .ontology_file_manifest import manifest_by_id
from datamodel_workflow.core.errors import IntegrityViolation
from .ontology.ontology_viewer import build_ontology_viewer_model_from_graph
from .ontology_merge.models import (
    MergeReviewError as MergeReviewError,
    TargetOntologyContext as TargetOntologyContext,
    MergeApplyResult as MergeApplyResult,
)
from .ontology_merge.decisions import (
    parse_and_validate_decisions as parse_and_validate_decisions,
    reviewable_ontology_entities,
    ontology_namespace_prefixes,
)
from .ontology_merge.serialization import (
    merge_entity_payload,
    serialize_ontology_graph,
    merge_patch_payload,
    merge_conflict_payload,
    merge_field_comparison_payload,
    merge_suggestion_payload,
    merge_similarity_payload,
)


def get_target_ontology_context(
    version: str,
    *,
    content_loader: Callable[[str], dict[str, str] | str],
    cache_key: str | None = None,
    operation_scope: OperationScope | None = None,
    owned_document_ids: tuple[str, ...] | None = None,
) -> TargetOntologyContext:
    """Build caller-owned graphs; byte caches belong to the source reader."""
    normalized_version = version.strip().lstrip("v")
    if not normalized_version:
        raise MergeReviewError(
            "target_ontology_version is required.",
            code="ontology.merge.target.version_required",
        )
    loaded_content = content_loader(normalized_version)
    contents = (
        {"target": loaded_content}
        if isinstance(loaded_content, str)
        else dict(loaded_content)
    )
    document = _build_ontology_document(
        contents, label=f"target ontology v{normalized_version}"
    )
    scope = operation_scope or OperationScope()
    owners = (
        document.document_ids() if owned_document_ids is None else owned_document_ids
    )
    if not owners:
        raise MergeReviewError(
            "At least one writable target document is required.",
            code="ontology.merge.target.documents_required",
        )
    return TargetOntologyContext(
        version=normalized_version,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(document, operation_scope=scope),
        default_document_id=owners[0],
        operation_scope=scope,
        owned_document_ids=owners,
    )


def _artifact_path(path: PurePath) -> str:
    """Keep relative paths on the current drive and usable paths across drives."""
    try:
        return relpath(path)
    except ValueError:
        path_drive = ntpath.splitdrive(str(path))[0]
        cwd_drive = ntpath.splitdrive(getcwd())[0]
        if (
            ntpath.isabs(str(path))
            and path_drive
            and path_drive.casefold() != cwd_drive.casefold()
        ):
            return str(path)
        raise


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
            "Loaded target ontology version does not match target_ontology_version.",
            code="ontology.merge.target.version_mismatch",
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
        operation_scope=target_context.operation_scope,
    )
    broad_snippet_entities = OntologyEntitySet(
        source_path=f"regest:{regest_id}:v{version}",
        entities=broad_snippet_entities.entities,
    )
    review_entities = reviewable_ontology_entities(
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
        target_entities=target_context.writable_entities(),
    )
    match_by_source = {result.source_entity.iri: result for result in match_results}
    policy = DecisionPolicy()
    planner = PatchPlanner(
        target_document=target_context.document,
        snippet_document=snippet_document,
        operation_scope=target_context.operation_scope,
    )

    rows = []
    for source in review_entities:
        match_result = match_by_source.get(source.iri)
        if match_result is None:
            raise IntegrityViolation(
                f"Matcher returned no result for labeled source entity {source.iri!r}."
            )
        suggestion = policy.suggest(match_result)
        candidates = match_result.candidates

        rows.append(
            {
                "source": merge_entity_payload(source, snippet_graph),
                "suggestion": merge_suggestion_payload(suggestion),
                # for each candidate, include the entity data, the similarity score and an
                # explanation of which predicates have identical or different values compared
                # to the source entity
                "candidates": [
                    {
                        "entity": merge_entity_payload(
                            candidate.target_entity, target_context.graph
                        ),
                        "confidence": merge_similarity_payload(candidate.score),
                        **merge_field_comparison_payload(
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
    return _artifact_path(output_path), normalized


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

    # validate decisions and convert to UserDecision objects, also
    # return a normalized version for debugging output
    user_decisions, normalized = parse_and_validate_decisions(
        decisions=decisions,
        snippet_document=snippet_document,
        target_context=target_context,
    )

    # return a WorkflowResult containing a patchplan (staged changes), a conflict report
    # resulting from that changes and a modified version of the snippet (source) graph
    # with potentionally modified entities
    workflow_result = evaluate_workflow(
        target_document=target_context.document,
        snippet_document=snippet_document,
        decisions=user_decisions,
        operation_scope=target_context.operation_scope,
    )
    changed_documents = set(
        workflow_result.patch_plan.staged_additions_by_document
    ) | set(workflow_result.patch_plan.staged_removals_by_document)
    if not changed_documents <= set(target_context.writable_document_ids()):
        raise IntegrityViolation(
            "Merge patch would modify a read-only ontology document."
        )
    patch_summary = merge_patch_payload(workflow_result.patch_plan)
    conflicts = [
        merge_conflict_payload(conflict)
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
    merged_graph = OntologyDocument.from_parts(
        tuple(
            OntologyDocumentPart(document_id=document_id, graph=graph)
            for document_id, graph in application_result.graphs.items()
        )
    ).combined_graph
    write_graph(graph=merged_graph, path=merged_path)
    merged_ontology_files = {
        document_id: serialize_ontology_graph(graph)
        for document_id, graph in sorted(application_result.graphs.items())
    }
    default_merged_ttl = merged_ontology_files.get(
        target_context.default_document_id,
        serialize_ontology_graph(merged_graph),
    )

    return MergeApplyResult(
        response={
            "success": True,
            "status": "applied",
            "can_apply": True,
            "patch": patch_summary,
            "conflicts": [],
            "decisions_path": _artifact_path(decision_path),
            "merged_ontology_path": _artifact_path(merged_path),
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


def _target_documents_to_json(
    target_context: TargetOntologyContext,
) -> list[dict[str, str]]:
    manifest = manifest_by_id()
    documents = []
    for document_id in target_context.writable_document_ids():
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
    prefixes = ontology_namespace_prefixes(base_graph)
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
        raise MergeReviewError(f"{label} is empty.", code="ontology.merge.turtle.empty")
    try:
        return Graph().parse(data=content, format="turtle")
    except (SyntaxError, ValueError, ParserError, IndexError) as exc:
        repaired = _repair_missing_prefixes(content, base_graph=base_graph)
        if repaired != content:
            try:
                return Graph().parse(data=repaired, format="turtle")
            except (SyntaxError, ValueError, ParserError, IndexError):
                pass
        raise MergeReviewError(
            f"Invalid Turtle in {label}: {exc}", code="ontology.merge.turtle.syntax"
        ) from exc


def _build_ontology_document(
    documents: dict[str, str],
    *,
    label: str,
    base_graph: Graph | None = None,
) -> OntologyDocument:
    if not documents:
        raise MergeReviewError(
            f"{label} has no ontology files.", code="ontology.merge.documents.required"
        )
    return OntologyDocument.from_parts(
        tuple(
            OntologyDocumentPart(
                document_id=document_id,
                graph=_parse_turtle(
                    content,
                    label=f"{label} ({document_id})",
                    base_graph=base_graph,
                ),
            )
            for document_id, content in documents.items()
        )
    )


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
        serialize_ontology_graph(abox_result.graph),
        len(abox_result.dropped_triples),
        sorted(abox_result.dropped_subjects),
        False,
    )


def _safe_filename_part(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return normalized.strip("._") or "unknown"
