"""Select recorded context without refreshing its facts or inheriting approval."""

from dataclasses import dataclass
from collections.abc import Mapping
import json

from pydantic import JsonValue

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.datamodel.design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.datamodel.validation.models import ValidationPolicy
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.steps.kinds.context import OntologyContext, SourcesContext


@dataclass(frozen=True)
class RecordedContext:
    reference: ArtifactRef
    snapshot: DatamodelSnapshotRef
    documents: tuple[SourceDocument, ...]
    values: Mapping[str, JsonValue]
    choice: WorkflowContextChoice | None

    def value(self, name: str) -> JsonValue:
        if name not in self.values:
            raise InvalidRequest(
                f"Recorded context has no {name}", code="pipeline.context_unavailable"
            )
        return self.values[name]

    @property
    def sources(self) -> SourcesContext:
        return SourcesContext.model_validate_json(json.dumps(self.value("sources")))

    @property
    def ontology(self) -> OntologyContext:
        return OntologyContext.model_validate_json(json.dumps(self.value("ontology")))


@dataclass(frozen=True)
class ContextCeilings:
    max_documents: int
    max_characters: int
    context_tokens: int
    interpretation_allowed: bool
    edit: DraftEditScope
    search: CorpusSearchPolicy | None
    validation: ValidationPolicy


def recorded_context_values(
    contexts: tuple[Mapping[str, JsonValue], ...],
    discovered: tuple[SourceDocument, ...],
) -> dict[str, JsonValue]:
    """Fill absent facts from the completed prefix; the selected producer wins."""
    values: dict[str, JsonValue] = {}
    for context in reversed(contexts):
        for name, value in context.items():
            if name != "instruction":
                values.setdefault(name, value)
    if "sources" in values:
        sources = SourcesContext.model_validate_json(json.dumps(values["sources"]))
        values["sources"] = sources.model_copy(
            update={"materials": merge_evidence_sources(sources.materials, discovered)}
        ).model_dump(mode="json")
    return values


def _recorded_sources(selected: RecordedContext) -> tuple[SourceDocument, ...]:
    sources = selected.sources if "sources" in selected.values else None
    return (
        *selected.documents,
        *(sources.documents if sources else ()),
        *(sources.materials if sources else ()),
    )


def require_context_selection(
    selected: RecordedContext,
    *,
    document_ids: tuple[str, ...],
    linked: tuple[DocumentRef, ...],
    choice: WorkflowContextChoice | None,
    materials: Mapping[str, DocumentRef],
) -> None:
    """A recorded selection never silently replaces an explicit source choice."""
    original = tuple(source.document for source in selected.documents)
    if (
        document_ids and document_ids != tuple(ref.document_id for ref in original)
    ) or (linked and linked != original):
        raise InvalidRequest(
            "Sources conflict with recorded context", code="pipeline.context_sources"
        )
    if choice is not None and choice != selected.choice:
        raise InvalidRequest(
            "Choices conflict with recorded context", code="pipeline.context_choices"
        )
    available = {source.document for source in _recorded_sources(selected)}
    if not set(materials.values()).issubset(available):
        raise InvalidRequest(
            "Materials conflict with recorded context",
            code="pipeline.context_materials",
        )


def require_context_ceilings(
    selected: RecordedContext, ceilings: ContextCeilings
) -> None:
    """Reject retired capabilities; never rewrite a historical checking policy."""
    ontology = selected.ontology
    policy = (
        EvidenceRequirements.model_validate_json(json.dumps(selected.value("policy")))
        if "policy" in selected.values
        else None
    )
    unique = {source.document: source for source in _recorded_sources(selected)}
    if len(unique) > ceilings.max_documents or any(
        len(source.text) > ceilings.max_characters for source in unique.values()
    ):
        raise InvalidRequest(
            "Recorded sources exceed current limits", code="pipeline.context_limits"
        )
    if policy and policy.interpretation_allowed and not ceilings.interpretation_allowed:
        raise InvalidRequest(
            "Recorded interpretation policy is unavailable",
            code="pipeline.context_policy",
        )
    old, current = ontology.edit, ceilings.edit
    if (
        (old.target_module_path, old.target_shapes_path, old.target_cqs_path)
        != (
            current.target_module_path,
            current.target_shapes_path,
            current.target_cqs_path,
        )
        or not set(old.owned_namespaces).issubset(current.owned_namespaces)
        or (
            old.schema_term_mode != "existing_only"
            and current.schema_term_mode == "existing_only"
        )
    ):
        raise InvalidRequest(
            "Recorded writable scope is unavailable", code="pipeline.context_ownership"
        )
    if (
        ontology.tool_context_budget is not None
        and ontology.tool_context_budget > ceilings.context_tokens
    ):
        raise InvalidRequest(
            "Recorded context exceeds current token limits",
            code="pipeline.context_limits",
        )
    search = ontology.corpus_search_policy
    if search is not None and (
        ceilings.search is None
        or any(
            getattr(search, name) > getattr(ceilings.search, name)
            for name in type(search).model_fields
        )
    ):
        raise InvalidRequest(
            "Recorded search policy is unavailable", code="pipeline.context_policy"
        )
    if any(
        getattr(ontology.base.policy, name) > getattr(ceilings.validation, name)
        for name in ("max_seconds", "max_results", "max_triples")
    ):
        raise InvalidRequest(
            "Recorded checker exceeds current limits", code="pipeline.context_limits"
        )
    original_policy = ontology.base.policy
    current_policy = ceilings.validation
    if (original_policy.scope, original_policy.inference) != (
        current_policy.scope,
        current_policy.inference,
    ) or any(
        getattr(current_policy, name) and not getattr(original_policy, name)
        for name in ("require_reviewed", "require_shapes", "require_robot")
    ):
        raise InvalidRequest(
            "Recorded checker does not satisfy current requirements",
            code="pipeline.context_policy",
        )
