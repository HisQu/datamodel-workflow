"""Read-only candidate and matcher projections over already frozen model inputs."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
import json
from typing import Any, Literal

from ontology_merging.apply import apply_patch
from ontology_merging.model import (
    OntologyDocument,
    OntologyDocumentPart,
    OperationScope,
)
from ontology_merging.ontology_io import extract_document_entities

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.design.candidate import candidate_artifacts
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.datamodel.merge.models import TargetOntologyContext
from datamodel_workflow.datamodel.merge.review import (
    evaluate_merge,
    match_ontology_snippet,
    transform_generated_abox,
)
from datamodel_workflow.datamodel.merge.serialization import (
    merge_conflict_payload,
    merge_patch_payload,
)
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.views.rdf import ontology_viewer_entities
from datamodel_workflow.rdf.graphs import (
    canonical_rdf_input,
    combined_rdf_input,
    parse_rdf,
)
from rdflib import Graph


@dataclass(frozen=True)
class ReviewSourceFile:
    path: str
    kind: Literal["tbox", "shapes"]
    editable: bool
    before_sha256: str | None
    after_sha256: str
    before_content: str | None
    after_content: str


@dataclass(frozen=True)
class ReviewGraph:
    sha256: str
    content: str
    entities: dict[str, Any]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ReviewCandidate:
    files: tuple[ReviewSourceFile, ...]
    graph: ReviewGraph
    snippet: ReviewGraph
    rows: tuple[dict[str, Any], ...]
    tbox_additions_nt: str
    tbox_removals_nt: str
    shape_additions_nt: str
    shape_removals_nt: str


@dataclass(frozen=True)
class ModelMergePreview:
    patch: dict[str, Any]
    conflicts: tuple[dict[str, Any], ...]
    proposal: ModelProposal | None = None
    abox_dropped_triples: int = 0
    abox_dropped_subjects: tuple[str, ...] = ()
    abox_transform_skipped: bool = False


def model_review_identity(
    reference: ArtifactRef,
    snapshot: DatamodelSnapshotRef,
    *,
    base: ValidationInput,
    edit: DraftEditScope,
    shape_modules: tuple[RdfInput, ...],
) -> str:
    """Bind decisions to the exact source and frozen ownership/target inputs."""
    return json_sha256(
        {
            "reference": reference.model_dump(mode="json"),
            "snapshot": snapshot.model_dump(mode="json"),
            "edit": edit.model_dump(mode="json"),
            "policy": asdict(base.policy),
            "modules": [(source.path, source.sha256) for source in base.modules],
            "shapes": [(source.path, source.sha256) for source in shape_modules],
        }
    )


def _target_context(
    base: ValidationInput, edit: DraftEditScope
) -> TargetOntologyContext:
    document = OntologyDocument.from_parts(
        tuple(
            OntologyDocumentPart(
                source.path, parse_rdf(source, base.policy.max_triples)
            )
            for source in base.modules
        )
    )
    scope = OperationScope(include_prefixes=edit.owned_namespaces)
    return TargetOntologyContext(
        version=base.closure_sha256,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(document, operation_scope=scope),
        default_document_id=edit.target_module_path,
        operation_scope=scope,
        owned_document_ids=(edit.target_module_path,),
    )


def _graph_text(graph: Graph, *, format: Literal["turtle", "nt"]) -> str:
    return (
        canonical_rdf_input("@review/authored", graph, format=format).content.decode(
            "utf-8"
        )
        or "# Empty graph after explicit merge decisions.\n"
    )


def preview_model_merge(
    model: ModelProposal,
    decisions: Iterable[dict[str, Any]],
    *,
    base: ValidationInput,
    edit: DraftEditScope,
    shape_modules: tuple[RdfInput, ...],
) -> ModelMergePreview:
    """Translate package decisions into an owned draft for the ordinary edit checker."""
    original = candidate_artifacts(
        model,
        base_modules=base.modules,
        target_module_path=edit.target_module_path,
        owned_namespaces=edit.owned_namespaces,
        shape_modules=shape_modules,
        target_shapes_path=edit.target_shapes_path,
        schema_term_mode=edit.schema_term_mode or "extend_owned",
        max_triples=base.policy.max_triples,
    )
    selected = tuple(decisions)
    if any(
        decision.get("operation") == "add"
        and decision.get("target_document") != edit.target_module_path
        for decision in selected
    ):
        raise InvalidRequest(
            "Add decisions must name the exact writable target",
            code="result.model_merge_target",
        )
    target = _target_context(base, edit)
    workflow, _normalized = evaluate_merge(
        decisions=selected,
        generated_tbox=model.tbox,
        target_context=target,
        removals_by_document={
            edit.target_module_path: original.tbox_patch.all_staged_removals()
        },
    )
    patch = merge_patch_payload(workflow.patch_plan)
    conflicts = tuple(
        merge_conflict_payload(conflict)
        for conflict in workflow.conflict_report.conflicts
    )
    if not workflow.can_apply:
        return ModelMergePreview(patch, conflicts)
    applied = apply_patch(
        target_document=target.document, patch_plan=workflow.patch_plan
    )
    removals = Graph()
    for triple in workflow.patch_plan.all_staged_removals():
        removals.add(triple)
    abox, dropped, subjects, skipped = transform_generated_abox(
        generated_abox=model.abox, patch_plan=workflow.patch_plan
    )
    authored = ModelProposal.model_validate_json(
        json.dumps(
            {
                **model.model_dump(mode="json"),
                "tbox": _graph_text(
                    applied.graphs[edit.target_module_path], format="turtle"
                ),
                "tbox_removals_nt": _graph_text(removals, format="nt"),
                "abox": abox or "# Empty graph after explicit merge decisions.\n",
            }
        )
    )
    candidate_artifacts(
        authored,
        base_modules=base.modules,
        target_module_path=edit.target_module_path,
        owned_namespaces=edit.owned_namespaces,
        shape_modules=shape_modules,
        target_shapes_path=edit.target_shapes_path,
        schema_term_mode=edit.schema_term_mode or "extend_owned",
        max_triples=base.policy.max_triples,
    )
    return ModelMergePreview(
        patch, conflicts, authored, dropped, tuple(subjects), skipped
    )


def _files(
    before: tuple[RdfInput, ...],
    after: tuple[RdfInput, ...],
    target: str | None,
    kind: Literal["tbox", "shapes"],
) -> tuple[ReviewSourceFile, ...]:
    old = {source.path: source for source in before}
    return tuple(
        ReviewSourceFile(
            path=source.path,
            kind=kind,
            editable=source.path == target,
            before_sha256=old[source.path].sha256 if source.path in old else None,
            after_sha256=source.sha256,
            before_content=old[source.path].content.decode("utf-8")
            if source.path in old
            else None,
            after_content=source.content.decode("utf-8"),
        )
        for source in after
    )


def _graph(value: RdfInput, max_triples: int) -> ReviewGraph:
    entities, warnings = ontology_viewer_entities(parse_rdf(value, max_triples))
    return ReviewGraph(
        value.sha256,
        value.content.decode("utf-8"),
        {str(key): values for key, values in entities.items()},
        tuple(warnings),
    )


def review_candidate(
    model: ModelProposal,
    *,
    base: ValidationInput,
    edit: DraftEditScope,
    shape_modules: tuple[RdfInput, ...],
) -> ReviewCandidate:
    """Reuse candidate ownership and package matching; grant no edit authority."""
    artifacts = candidate_artifacts(
        model,
        base_modules=base.modules,
        target_module_path=edit.target_module_path,
        owned_namespaces=edit.owned_namespaces,
        shape_modules=shape_modules,
        target_shapes_path=edit.target_shapes_path,
        schema_term_mode=edit.schema_term_mode or "extend_owned",
        max_triples=base.policy.max_triples,
    )
    target = _target_context(base, edit)
    snippet = RdfInput(
        "@review/model.ttl",
        model.tbox.encode("utf-8"),
        utf8_sha256(model.tbox),
    )
    snippet_document = OntologyDocument.from_parts(
        (
            OntologyDocumentPart(
                snippet.path, parse_rdf(snippet, base.policy.max_triples)
            ),
        )
    )
    matches = match_ontology_snippet(snippet_document, target)
    combined = combined_rdf_input(
        "@review/candidate.nt",
        artifacts.modules,
        max_triples=base.policy.max_triples,
        format="nt",
    )
    return ReviewCandidate(
        files=(
            *_files(base.modules, artifacts.modules, edit.target_module_path, "tbox"),
            *_files(
                shape_modules,
                artifacts.shape_modules,
                edit.target_shapes_path,
                "shapes",
            ),
        ),
        graph=_graph(combined, base.policy.max_triples),
        snippet=_graph(snippet, base.policy.max_triples),
        rows=tuple(matches["rows"]),
        tbox_additions_nt=artifacts.tbox_additions_nt,
        tbox_removals_nt=artifacts.tbox_removals_nt,
        shape_additions_nt=artifacts.shape_additions_nt,
        shape_removals_nt=artifacts.shape_removals_nt,
    )
