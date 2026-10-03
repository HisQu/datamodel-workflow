"""Read-only candidate and matcher projections over already frozen model inputs."""

from dataclasses import dataclass
from typing import Any, Literal

from ontology_merging.model import (
    OntologyDocument,
    OntologyDocumentPart,
    OperationScope,
)
from ontology_merging.ontology_io import extract_document_entities

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel.design.candidate import candidate_artifacts
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.datamodel.merge.models import TargetOntologyContext
from datamodel_workflow.datamodel.merge.review import match_ontology_snippet
from datamodel_workflow.datamodel.validation.models import RdfInput, ValidationInput
from datamodel_workflow.datamodel.views.rdf import ontology_viewer_entities
from datamodel_workflow.rdf.graphs import combined_rdf_input, parse_rdf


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
    document = OntologyDocument.from_parts(
        tuple(
            OntologyDocumentPart(
                source.path, parse_rdf(source, base.policy.max_triples)
            )
            for source in base.modules
        )
    )
    scope = OperationScope(include_prefixes=edit.owned_namespaces)
    target = TargetOntologyContext(
        version=base.closure_sha256,
        document=document,
        graph=document.combined_graph,
        entities=extract_document_entities(document, operation_scope=scope),
        default_document_id=edit.target_module_path,
        operation_scope=scope,
        owned_document_ids=(edit.target_module_path,),
    )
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
