"""Frozen and checked inputs for a modelling attempt."""

from __future__ import annotations

import json
from typing import Literal, Self

from pydantic import Field, model_validator

from ..content_hash import json_sha256, utf8_sha256
from ..corpus.config import CorpusSearchPolicy
from ..datamodel_snapshots.models import SnapshotManifest
from ..knowledge.config import KnowledgeConfig
from ..projects.context import DatamodelSnapshotRef, SourcePath
from ..rdf import verify_file
from ..text_references import DocumentRef, TextSha256, require_document_text
from ..validation import RdfInput, ValidationInput
from ..validation.identity import report_identity
from .context import (
    AnnotationDraft, CompletionSelection, FrozenModel, SourceSection, ValidationReport,
    WorkflowContextChoice,
)
from .examples import AcceptedExampleGroup, Example, MAX_ACCEPTED_EXAMPLES
from .prompts import PromptSource
from .saved_artifacts import SelectedSavedArtifact
from .stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessedArtifact
from .stages.modelling import AssertionRef, CQProposal, ModelProposal, PlanProposal, SourceDocument
from .verification import VerificationArtifact

ArtifactProposal = TBoxProposal | ABoxProposal | SHACLProposal | VerificationArtifact | AssessedArtifact
StageProposal = CQProposal | PlanProposal | ModelProposal | ArtifactProposal


class AnnotationSourceInput(FrozenModel):
    """Server-selected sections and labels for one exact source revision."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    header: SourceSection
    subentries: tuple[SourceSection, ...] = ()
    allowed_labels: tuple[str, ...] = Field(min_length=1)
    category_names: tuple[str, ...] = ()

    @model_validator(mode="after")
    def labels(self) -> Self:
        if len(set(self.allowed_labels)) != len(self.allowed_labels) or any(
            not item.strip() or len(item) > 120 for item in self.allowed_labels
        ):
            raise ValueError("annotation labels must be unique, bounded and nonempty")
        return self


class PriorModellingProposal(FrozenModel):
    """Explicit reviewed draft reference and selected proposed interpretation."""

    artifact_ref: str = Field(min_length=1, max_length=500)
    cqs: CQProposal | None = Field(default=None, exclude_if=lambda value: value is None)
    plan: PlanProposal | None = None
    model: ModelProposal | None = None
    artifact_kind: Literal["tbox", "abox", "shacl", "verification", "assessment"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    artifact: ArtifactProposal | None = Field(default=None, exclude_if=lambda value: value is None)
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )

    @model_validator(mode="after")
    def exact_artifact_type(self) -> Self:
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("prior modelling evidence documents must be distinct")
        kinds = {
            "tbox": TBoxProposal, "abox": ABoxProposal, "shacl": SHACLProposal,
            "verification": VerificationArtifact, "assessment": AssessedArtifact,
        }
        if (self.artifact_kind is None) != (self.artifact is None):
            raise ValueError("prior artifact kind and proposal must be supplied together")
        if self.artifact_kind is not None and not isinstance(self.artifact, kinds[self.artifact_kind]):
            raise ValueError("prior artifact differs from its selected kind")
        return self


class SelectedCQs(FrozenModel):
    """One saved decision's exact, unassessed questions selected for a new attempt."""

    thread_id: str = Field(min_length=1, max_length=120)
    decision_item_id: str = Field(min_length=1, max_length=120)
    result_sha256: TextSha256
    proposal: CQProposal
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )

    @model_validator(mode="after")
    def exact_result(self) -> Self:
        if json_sha256(self.proposal.model_dump(mode="json")) != self.result_sha256:
            raise ValueError("selected CQ result differs from its saved decision hash")
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("selected CQ evidence documents must be distinct")
        return self


class SelectedSourceAnnotation(FrozenModel):
    """One published accepted annotation of an exact modelling source."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    document: DocumentRef
    snapshot_sha256: TextSha256
    accepted_revision: int = Field(strict=True, ge=1)
    content_sha256: TextSha256
    draft: AnnotationDraft
    report: ValidationReport
    section_spans: tuple[tuple[int, int], ...]

    @model_validator(mode="after")
    def exact_content(self) -> Self:
        if not self.report.valid or self.report.issues:
            raise ValueError("selected source annotation needs a valid accepted report")
        if json_sha256({
            "draft": self.draft.model_dump(mode="json"),
            "report": self.report.model_dump(mode="json"),
            "section_spans": [list(span) for span in self.section_spans],
        }) != self.content_sha256:
            raise ValueError("selected source annotation differs from accepted content hash")
        return self


class ModellingInput(FrozenModel):
    project_id: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16_000)
    sources: tuple[SourceDocument, ...] = Field(min_length=1, max_length=20)
    reference_materials: tuple[SourceDocument, ...] = Field(
        default=(), max_length=20, exclude_if=lambda value: not value,
    )
    corpus_search_policy: CorpusSearchPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    annotation_sources: tuple[AnnotationSourceInput, ...] = ()
    examples: tuple[Example, ...] = Field(default=(), max_length=20)
    example_groups: tuple[AcceptedExampleGroup, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )
    example_requested_count: int | None = Field(
        default=None, ge=1, le=20, strict=True, exclude_if=lambda value: value is None,
    )
    example_task: Literal["annotation"] | None = None
    knowledge_config: KnowledgeConfig | None = None
    example_selection_reason: str = Field(default="not_requested", min_length=1, max_length=500)
    example_selection_warnings: tuple[str, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    context_choice: WorkflowContextChoice | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    correction: str | None = Field(default=None, max_length=16_000)
    prior_proposal: PriorModellingProposal | None = None
    selected_cqs: SelectedCQs | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    selected_annotations: tuple[SelectedSourceAnnotation, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    configuration_sha256: TextSha256
    base: ValidationInput
    target_module_path: SourcePath
    target_module_id: str = Field(min_length=1)
    owned_namespaces: tuple[str, ...] = Field(min_length=1)
    shape_modules: tuple[RdfInput, ...] = ()
    target_shapes_path: SourcePath | None = None
    target_cqs_path: SourcePath | None = None
    guidelines: str = ""
    context_text: str = Field(min_length=1)
    index_identity_sha256: TextSha256
    interpretation_allowed: bool = False
    required_assertions: tuple[AssertionRef, ...] | None = None
    feedback_limit: int = Field(default=1, ge=0, le=3)
    max_output_tokens: int = Field(default=4096, gt=0)
    request_token_budget: int = Field(default=32_000, gt=0)
    temperature: float | None = None
    tool_mode: Literal["native", "emulated"] = "native"
    max_tool_rounds: int = Field(default=4, ge=1, le=8)
    max_tool_calls: int = Field(default=12, ge=1, le=32)
    max_provider_calls_per_stage: int = Field(default=12, ge=2, le=32)
    max_total_provider_calls: int = Field(default=16, ge=1, le=128)
    max_total_estimated_tokens: int = Field(default=120_000, ge=1, le=2_000_000)

    @model_validator(mode="after")
    def scoped_inputs(self) -> Self:
        if not self.intent.strip() or not self.branch.strip():
            raise ValueError("modelling needs explicit intent and branch")
        cited_sources = (*self.sources, *self.reference_materials)
        if len({item.source_id for item in cited_sources}) != len(cited_sources):
            raise ValueError("prepared source IDs must be unique")
        if any(item.document.project_id != self.project_id for item in cited_sources):
            raise ValueError("all selected sources must belong to the authorized project")
        if len({item.document for item in cited_sources}) != len(cited_sources):
            raise ValueError("the same source revision cannot be selected twice")
        if any(item.document.corpus_id != self.sources[0].document.corpus_id
               for item in cited_sources):
            raise ValueError("reference materials must belong to the selected corpus")
        if self.selected_cqs is not None and any(
            (document.project_id, document.corpus_id) !=
            (self.project_id, self.sources[0].document.corpus_id)
            for document in self.selected_cqs.evidence_documents
        ):
            raise ValueError("selected CQ evidence is outside the prepared corpus")
        if self.selected_annotations:
            if len(self.selected_annotations) != len(self.sources) or any(
                (annotation.source_id, annotation.document, annotation.snapshot_sha256)
                != (source.source_id, source.document, self.snapshot.closure_sha256)
                for annotation, source in zip(self.selected_annotations, self.sources, strict=True)
            ):
                raise ValueError("selected annotations must match every exact primary source")
        if len({item.alias for item in self.selected_artifacts}) != len(self.selected_artifacts):
            raise ValueError("selected saved artifact aliases must be distinct")
        if any((reference.project_id, reference.corpus_id) !=
               (self.project_id, self.sources[0].document.corpus_id)
               for item in self.selected_artifacts
               for reference in item.evidence_documents):
            raise ValueError("selected saved artifact evidence is outside the prepared corpus")
        if self.prior_proposal is not None and any(
            (document.project_id, document.corpus_id) !=
            (self.project_id, self.sources[0].document.corpus_id)
            for document in self.prior_proposal.evidence_documents
        ):
            raise ValueError("prior modelling evidence is outside the prepared corpus")
        if sum(len(item.text) for item in cited_sources) > 500_000:
            raise ValueError("selected source text exceeds 500000 characters")
        if self.example_groups and (
            self.examples or self.example_task is not None
            or self.example_requested_count is not None
            or self.example_selection_reason != "not_requested"
            or self.example_selection_warnings is not None
        ):
            raise ValueError("typed example groups cannot mix with legacy example fields")
        if len({group.task for group in self.example_groups}) != len(self.example_groups):
            raise ValueError("each accepted example task needs one group")
        if (sum(len(group.examples) for group in self.example_groups) > MAX_ACCEPTED_EXAMPLES
                or sum(group.requested_count or 0 for group in self.example_groups)
                > MAX_ACCEPTED_EXAMPLES):
            raise ValueError("accepted example groups exceed the run limit")
        for example in (example for group in effective_example_groups(self)
                        for example in group.examples):
            if any((reference.project_id, reference.corpus_id) !=
                   (self.project_id, self.sources[0].document.corpus_id)
                   for reference in example.evidence_documents):
                raise ValueError("accepted example evidence is outside the prepared corpus")
            if (example.document.project_id != self.project_id
                    or example.snapshot_sha256 != self.snapshot.closure_sha256):
                raise ValueError("accepted example is outside prepared project or snapshot")
            require_document_text(example.document, example.source_text)
            try:
                json.dumps(example.accepted_output, ensure_ascii=False)
            except (TypeError, ValueError) as error:
                raise ValueError("accepted example output must be JSON serializable") from error
        if self.annotation_sources:
            if {item.source_id for item in self.annotation_sources} != {
                item.source_id for item in self.sources
            } or len(self.annotation_sources) != len(self.sources):
                raise ValueError("annotation sections must match every selected source exactly")
            for item in self.annotation_sources:
                source = next(source for source in self.sources if source.source_id == item.source_id)
                if "\n".join(section.text for section in (item.header, *item.subentries)) != source.text:
                    raise ValueError("annotation sections must recompose exact source text")
                offset = 0
                for section in (item.header, *item.subentries):
                    if section.start != offset or source.text[section.start:section.end] != section.text:
                        raise ValueError("annotation section offsets differ from exact source")
                    offset = section.end + 1
        if self.correction is not None and not self.correction.strip():
            raise ValueError("correction must contain text")
        if self.prior_proposal is not None and self.correction is None:
            raise ValueError("prior proposal requires an explicit correction")
        if self.base.closure_sha256 != self.snapshot.closure_sha256:
            raise ValueError("base artifacts differ from the selected snapshot")
        if self.base.policy.require_reviewed:
            raise ValueError("Mode A uses a draft checking policy, never release approval")
        report_identity(self.base)
        if self.base.manifest_json is None:
            raise ValueError("modelling preparation requires the verified base manifest")
        manifest = SnapshotManifest.model_validate_json(self.base.manifest_json)
        if not any(module.module_id == self.target_module_id
                   and module.tbox.path == self.target_module_path
                   for module in manifest.modules):
            raise ValueError("writable module ID/path differs from the selected closure")
        if any(not value.strip() for value in self.owned_namespaces):
            raise ValueError("owned namespaces cannot be empty")
        for shape_input in self.shape_modules:
            verify_file(shape_input)
        expected_shapes = {
            (artifact.source.path, artifact.source.sha256)
            for module in manifest.modules for artifact in module.artifacts
            if artifact.role == "shapes"
        }
        actual_shapes = {(item.path, item.sha256) for item in self.shape_modules}
        if actual_shapes != expected_shapes or len(actual_shapes) != len(self.shape_modules):
            raise ValueError("shape inputs must match every pinned shape artifact exactly")
        if self.base.shapes is not None and self.base.shapes not in self.shape_modules:
            raise ValueError("candidate must retain the pinned base shapes")
        protected_paths = {item.path for item in self.base.modules} | {
            item.path for item in self.base.cq_catalogues.values()
        }
        if self.target_shapes_path in protected_paths:
            raise ValueError("shape target must not replace an ontology or CQ catalogue")
        target = next(module for module in manifest.modules
                      if module.module_id == self.target_module_id)
        pinned_cqs = [artifact.source.path for artifact in target.artifacts
                      if artifact.role == "cqs"]
        pinned_path = pinned_cqs[0] if len(pinned_cqs) == 1 else None
        if len(pinned_cqs) > 1:
            raise ValueError("target module has multiple CQ catalogue sources")
        cq_path = self.target_cqs_path or pinned_path
        if cq_path is None:
            raise ValueError("new target CQ catalogue needs an explicit owned path")
        if pinned_path is not None:
            if cq_path != pinned_path or self.target_module_id not in self.base.cq_catalogues:
                raise ValueError("target CQ path differs from pinned catalogue")
        elif (cq_path.startswith("@") or cq_path in protected_paths
              or cq_path in {item.path for item in self.shape_modules}):
            raise ValueError("new target CQ path conflicts with pinned sources")
        if cq_path == self.target_shapes_path:
            raise ValueError("target CQ and shape paths must differ")
        return self


def effective_example_groups(inputs: ModellingInput) -> tuple[AcceptedExampleGroup, ...]:
    """Present legacy annotation bytes through the same typed consumer contract."""
    if inputs.example_groups:
        return inputs.example_groups
    if (not inputs.examples and inputs.example_task != "annotation"
            and inputs.example_requested_count is None):
        return ()
    return (AcceptedExampleGroup(
        task="annotation", examples=inputs.examples,
        requested_count=inputs.example_requested_count,
        selection_reason=inputs.example_selection_reason,
        selection_warnings=inputs.example_selection_warnings or (),
    ),)


def evidence_sources(
    inputs: ModellingInput, discovered: tuple[SourceDocument, ...] = (),
) -> tuple[SourceDocument, ...]:
    """Offer exact primary and reference text to citation checks, never target selection."""
    from .search import merge_evidence_sources

    return merge_evidence_sources((*inputs.sources, *inputs.reference_materials), discovered)


class PreparedModellingRun(FrozenModel):
    kind: Literal["datamodel"] = "datamodel"
    inputs: ModellingInput
    input_sha256: TextSha256
    prompt_source: PromptSource
    prompt_yaml: str
    prompt_sha256: TextSha256


def require_prepared_identity(prepared: PreparedModellingRun) -> None:
    """Verify that declared hashes still identify the exact frozen inputs and prompt."""
    if (utf8_sha256(prepared.inputs.model_dump_json()) != prepared.input_sha256
            or utf8_sha256(prepared.prompt_yaml) != prepared.prompt_sha256):
        raise ValueError("prepared modelling inputs changed after preparation")
